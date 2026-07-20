"""
Knowledge-base ingestion.

Reads every .md/.txt file in data/docs/, chunks them (markdown-aware),
embeds each chunk on-device with Foundry Local, and stores text + vectors
in SQLite (with an FTS5 index for BM25).

Usage:
    python ingest.py            # incremental-style full rebuild
    python ingest.py --reset    # drop and rebuild the database
"""
import argparse
import sys
import time

import config
from core import database
from core.chunker import chunk_document
from core.foundry import FoundryEngine


def main():
    parser = argparse.ArgumentParser(description="AegisRAG ingestion")
    parser.add_argument("--reset", action="store_true",
                        help="drop and rebuild the database")
    args = parser.parse_args()

    docs = sorted(
        p for p in config.DOCS_DIR.glob("*")
        if p.suffix.lower() in (".md", ".txt")
    )
    if not docs:
        print(f"No documents found in {config.DOCS_DIR}")
        sys.exit(1)

    if args.reset:
        database.reset_db()
    else:
        database.init_db()

    print(f"Found {len(docs)} document(s). Chunking…")
    all_chunks = []
    for path in docs:
        chunks = chunk_document(path.read_text(encoding="utf-8"), path.name)
        all_chunks.extend(chunks)
        print(f"  {path.name}: {len(chunks)} chunk(s)")

    print("\nStarting Foundry Local embedding model…")
    engine = FoundryEngine()
    engine.load_embedding_model()

    print(f"Embedding {len(all_chunks)} chunk(s) on-device…")
    started = time.perf_counter()
    embeddings = engine.embed_batch([c["content"] for c in all_chunks])
    elapsed = time.perf_counter() - started
    print(f"  done in {elapsed:.1f}s "
          f"({len(embeddings[0])} dimensions per vector)")

    database.insert_chunks(all_chunks, embeddings)
    engine.shutdown()

    info = database.stats()
    print(f"\n✔ Knowledge base ready: {info['documents']} documents, "
          f"{info['chunks']} chunks → {config.DB_PATH}")


if __name__ == "__main__":
    main()
