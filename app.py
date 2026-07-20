"""
AegisRAG — FastAPI backend.

Serves the single-page web UI and a streaming /api/ask endpoint (SSE).
Everything — embedding, retrieval, generation — runs on this machine.

Run:
    python app.py
then open http://127.0.0.1:8000
"""
import asyncio
import threading
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from core import database
from core.foundry import FoundryEngine
from core.pipeline import answer_stream
from core.retrieval import HybridRetriever

state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    print("Starting Foundry Local models (first run downloads them)…")
    engine = FoundryEngine()
    engine.load_embedding_model()
    engine.load_chat_model()
    state["engine"] = engine
    state["retriever"] = HybridRetriever(engine)
    info = database.stats()
    if info["chunks"] == 0:
        print("WARNING: knowledge base is empty — run `python ingest.py` first.")
    print(f"AegisRAG ready → http://127.0.0.1:8000  "
          f"({info['chunks']} chunks indexed)")
    yield
    engine.shutdown()


app = FastAPI(title="AegisRAG", lifespan=lifespan)


class AskRequest(BaseModel):
    query: str


@app.post("/api/ask")
def ask(request: AskRequest):
    query = request.query.strip()
    generator = answer_stream(query, state["engine"], state["retriever"])
    return StreamingResponse(generator, media_type="text/event-stream")


@app.get("/api/status")
def status():
    info = database.stats()
    return {
        "online": True,
        "chat_model": state["engine"].chat_model_id,
        "embedding_model": config.EMBEDDING_MODEL,
        "documents": info["documents"],
        "chunks": info["chunks"],
    }


@app.websocket("/api/transcribe")
async def transcribe(websocket: WebSocket):
    """
    Live voice input, fully on-device.

    The browser streams raw 16 kHz mono int16 PCM chunks over this socket;
    Foundry Local's streaming ASR model transcribes them in real time and
    we push {text, is_final} events back. Audio never leaves the machine.
    """
    await websocket.accept()
    try:
        session = state["engine"].create_transcription_session()
    except Exception as exc:
        await websocket.send_json({"error": f"speech model unavailable: {exc}"})
        await websocket.close()
        return

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def read_results():
        """Bridge the SDK's blocking result stream into the event loop."""
        try:
            for result in session.get_stream():
                text = result.content[0].text if result.content else ""
                loop.call_soon_threadsafe(
                    queue.put_nowait, {"text": text, "is_final": result.is_final}
                )
        except Exception:
            pass
        loop.call_soon_threadsafe(queue.put_nowait, None)

    session.start()
    reader = threading.Thread(target=read_results, daemon=True)
    reader.start()

    async def forward_results():
        while True:
            item = await queue.get()
            if item is None:
                break
            await websocket.send_json(item)

    forwarder = asyncio.create_task(forward_results())
    try:
        while True:
            pcm = await websocket.receive_bytes()
            session.append(pcm)
    except WebSocketDisconnect:
        pass
    finally:
        try:
            session.stop()
        except Exception:
            pass
        forwarder.cancel()


@app.get("/")
def index():
    return FileResponse(config.STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
