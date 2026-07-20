"""
SQLite storage layer.

Two structures per knowledge base:
  * `chunks`      — regular table with text, metadata and the embedding
                    vector stored as a float32 BLOB.
  * `chunks_fts`  — FTS5 full-text index over the same content, giving us
                    BM25 keyword ranking for free (SQLite's built-in bm25()).

Together they enable hybrid retrieval (semantic + lexical) with zero
external services — everything lives in one file on disk.
"""
import re
import sqlite3

import numpy as np

import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    source    TEXT NOT NULL,
    section   TEXT NOT NULL,
    content   TEXT NOT NULL,
    embedding BLOB NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    content,
    content='chunks',
    content_rowid='id'
);
"""


def connect():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.executescript(_SCHEMA)


def reset_db():
    with connect() as con:
        con.executescript(
            "DROP TABLE IF EXISTS chunks; DROP TABLE IF EXISTS chunks_fts;"
        )
    init_db()


def insert_chunks(chunks, embeddings):
    """Persist chunks and their embeddings, and index them in FTS5."""
    with connect() as con:
        for chunk, vector in zip(chunks, embeddings):
            blob = np.asarray(vector, dtype=np.float32).tobytes()
            cur = con.execute(
                "INSERT INTO chunks (source, section, content, embedding) "
                "VALUES (?, ?, ?, ?)",
                (chunk["source"], chunk["section"], chunk["content"], blob),
            )
            con.execute(
                "INSERT INTO chunks_fts (rowid, content) VALUES (?, ?)",
                (cur.lastrowid, chunk["content"]),
            )


def load_all_embeddings():
    """Return (ids, matrix) where matrix rows are L2-normalized embeddings."""
    with connect() as con:
        rows = con.execute("SELECT id, embedding FROM chunks ORDER BY id").fetchall()
    if not rows:
        return [], np.empty((0, 0), dtype=np.float32)
    ids = [row["id"] for row in rows]
    matrix = np.vstack(
        [np.frombuffer(row["embedding"], dtype=np.float32) for row in rows]
    )
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return ids, matrix / norms


def get_chunks(ids):
    """Fetch chunk rows by id, preserving the given order."""
    if not ids:
        return []
    placeholders = ",".join("?" * len(ids))
    with connect() as con:
        rows = con.execute(
            f"SELECT id, source, section, content FROM chunks "
            f"WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
    by_id = {row["id"]: dict(row) for row in rows}
    return [by_id[i] for i in ids if i in by_id]


def bm25_search(query, limit):
    """Keyword search via FTS5; returns [(chunk_id, bm25_score), ...]."""
    # Sanitize: FTS5 has its own query syntax; quote each token to treat
    # the user's query as plain terms (also blocks FTS query injection).
    tokens = re.findall(r"\w+", query, flags=re.UNICODE)
    if not tokens:
        return []
    fts_query = " OR ".join(f'"{t}"' for t in tokens)
    with connect() as con:
        rows = con.execute(
            "SELECT rowid, bm25(chunks_fts) AS score FROM chunks_fts "
            "WHERE chunks_fts MATCH ? ORDER BY score LIMIT ?",
            (fts_query, limit),
        ).fetchall()
    # bm25() returns lower-is-better; keep raw score for transparency.
    return [(row["rowid"], row["score"]) for row in rows]


def stats():
    with connect() as con:
        n_chunks = con.execute("SELECT COUNT(*) c FROM chunks").fetchone()["c"]
        n_docs = con.execute(
            "SELECT COUNT(DISTINCT source) c FROM chunks"
        ).fetchone()["c"]
    return {"chunks": n_chunks, "documents": n_docs}
