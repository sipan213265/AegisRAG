"""
Thin wrapper around the Foundry Local SDK (v1.1+).

Keeps all SDK interaction in one place: model discovery, download with
progress, loading, embedding generation and streaming chat completion.
"""
import sys

from foundry_local_sdk import Configuration, FoundryLocalManager

import config


class FoundryEngine:
    """Manages the on-device embedding and chat models."""

    def __init__(self):
        config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
        sdk_config = Configuration(
            app_name=config.APP_NAME,
            model_cache_dir=str(config.MODELS_DIR),
        )
        FoundryLocalManager.initialize(sdk_config)
        self.manager = FoundryLocalManager.instance
        self.embedding_model = None
        self.chat_model = None
        self.speech_model = None
        self.embedding_client = None
        self.chat_client = None
        self.audio_client = None
        self.chat_model_id = None

    # -- helpers ------------------------------------------------------------
    @staticmethod
    def _progress(label):
        def cb(p):
            print(f"\r  Downloading {label}: {p:.1f}%", end="", flush=True)
        return cb

    def _ensure(self, model, label):
        if not model.is_cached:
            model.download(self._progress(label))
            print()
        model.load()

    # -- lifecycle ----------------------------------------------------------
    def load_embedding_model(self):
        model = self.manager.catalog.get_model(config.EMBEDDING_MODEL)
        self._ensure(model, config.EMBEDDING_MODEL)
        self.embedding_model = model
        self.embedding_client = model.get_embedding_client()
        print(f"[foundry] embedding model ready: {config.EMBEDDING_MODEL}")

    def load_chat_model(self):
        last_error = None
        for alias in config.CHAT_MODEL_CANDIDATES:
            try:
                model = self.manager.catalog.get_model(alias)
                self._ensure(model, alias)
                self.chat_model = model
                self.chat_client = model.get_chat_client()
                self.chat_model_id = alias
                print(f"[foundry] chat model ready: {alias}")
                return
            except Exception as exc:  # model not in catalog / failed to load
                last_error = exc
                print(f"[foundry] '{alias}' unavailable ({exc}); trying next…")
        print(f"[foundry] FATAL: no chat model could be loaded: {last_error}")
        sys.exit(1)

    def load_speech_model(self):
        """Lazy-load the streaming STT model on first microphone use."""
        if self.speech_model is not None:
            return
        model = self.manager.catalog.get_model(config.SPEECH_MODEL)
        self._ensure(model, config.SPEECH_MODEL)
        self.speech_model = model
        self.audio_client = model.get_audio_client()
        print(f"[foundry] speech model ready: {config.SPEECH_MODEL}")

    def create_transcription_session(self):
        """Create a configured live-transcription session (caller starts it)."""
        self.load_speech_model()
        session = self.audio_client.create_live_transcription_session()
        session.settings.sample_rate = config.AUDIO_SAMPLE_RATE
        session.settings.channels = config.AUDIO_CHANNELS
        session.settings.language = config.AUDIO_LANGUAGE
        return session

    def shutdown(self):
        for model in (self.embedding_model, self.chat_model, self.speech_model):
            if model is not None:
                try:
                    model.unload()
                except Exception:
                    pass

    # -- inference ----------------------------------------------------------
    def embed_batch(self, texts):
        """Embed a list of strings → list of float vectors."""
        response = self.embedding_client.generate_embeddings(list(texts))
        return [item.embedding for item in response.data]

    def embed_one(self, text):
        """Embed a single string → float vector."""
        response = self.embedding_client.generate_embedding(text)
        return response.data[0].embedding

    def stream_chat(self, messages):
        """Yield answer tokens from the local chat model."""
        for chunk in self.chat_client.complete_streaming_chat(messages):
            # Some models emit chunks without choices (e.g. final usage
            # metadata) or deltas without content (role-only) — skip those.
            if not chunk.choices:
                continue
            content = getattr(chunk.choices[0].delta, "content", None)
            if content:
                yield content
