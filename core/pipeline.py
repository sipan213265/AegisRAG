"""
RAG orchestration pipeline.

answer_stream() is a generator of Server-Sent-Event payloads (dicts).
Event flow for one question:

    guard  →  sources  →  token* →  done
                (or)   →  refused / blocked

The frontend renders each event type as it arrives, so the analyst sees
retrieval results and the security verdict *before* the first token.
"""
import json
import time

import config
from core import guard
from core.retrieval import confidence_label

REFUSAL_TEXT = (
    "I don't have that information in my knowledge base. "
    "My retrieval confidence was too low to answer safely."
)

BLOCKED_TEXT = (
    "Query blocked by AegisGuard: the input matches known prompt-injection "
    "patterns. If this is a false positive, rephrase your question."
)


def _sse(payload):
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def answer_stream(query, engine, retriever):
    started = time.perf_counter()

    # -- Layer 1: input guard ------------------------------------------------
    is_safe, findings = guard.check_query(query)
    if not is_safe:
        yield _sse({"type": "guard", "status": "blocked", "findings": findings})
        yield _sse({"type": "token", "content": BLOCKED_TEXT})
        yield _sse({"type": "done", "verdict": "blocked",
                    "elapsed_ms": _elapsed(started)})
        return

    # -- Retrieval (hybrid: vector + BM25 → RRF) -----------------------------
    search = retriever.search(query)
    results, top_sim = search["results"], search["top_sim"]

    # -- Layer 2: context guard (quarantine poisoned chunks) -----------------
    clean_chunks, quarantined = guard.filter_chunks(results)
    yield _sse({
        "type": "guard",
        "status": "quarantined" if quarantined else "clean",
        "quarantined": quarantined,
    })

    # -- Hallucination firewall ----------------------------------------------
    if not clean_chunks or top_sim < config.MIN_SIMILARITY:
        yield _sse({"type": "sources", "sources": [], "confidence": "none",
                    "top_similarity": top_sim})
        yield _sse({"type": "token", "content": REFUSAL_TEXT})
        yield _sse({"type": "done", "verdict": "refused",
                    "elapsed_ms": _elapsed(started)})
        return

    # -- Announce sources before generation ----------------------------------
    sources_payload = [
        {
            "n": i + 1,
            "source": c["source"],
            "section": c["section"],
            "cosine": c["cosine"],
            "rrf_score": c["rrf_score"],
            "matched_bm25": c["matched_bm25"],
            "preview": c["content"][:180],
        }
        for i, c in enumerate(clean_chunks)
    ]
    yield _sse({
        "type": "sources",
        "sources": sources_payload,
        "confidence": confidence_label(top_sim),
        "top_similarity": round(top_sim, 4),
    })

    # -- Layer 3: structural defense + generation ----------------------------
    context = "\n\n".join(
        f"[{i + 1}] ({c['source']} › {c['section']})\n{c['content']}"
        for i, c in enumerate(clean_chunks)
    )
    messages = [
        {"role": "system",
         "content": f"{config.SYSTEM_PROMPT}\n<context>\n{context}\n</context>"},
        {"role": "user", "content": query},
    ]

    for token in engine.stream_chat(messages):
        yield _sse({"type": "token", "content": token})

    yield _sse({"type": "done", "verdict": "answered",
                "elapsed_ms": _elapsed(started)})


def _elapsed(started):
    return round((time.perf_counter() - started) * 1000)
