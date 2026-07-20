"""
Hybrid retrieval: semantic vector search + BM25 keyword search,
fused with Reciprocal Rank Fusion (RRF).

Why hybrid? Pure vector search misses exact identifiers that matter in
security work (CVE numbers, event IDs like 4625, tool names). Pure keyword
search misses paraphrases ("someone guessing passwords" → brute force).
RRF combines both rankings robustly without any score-scale tuning:

    rrf(d) = Σ_r  1 / (RRF_K + rank_r(d))
"""
import numpy as np

import config
from core import database


class HybridRetriever:
    def __init__(self, engine):
        self.engine = engine
        self.ids = []
        self.matrix = None
        self.refresh()

    def refresh(self):
        """(Re)load the embedding matrix from SQLite into memory."""
        self.ids, self.matrix = database.load_all_embeddings()

    # -- individual rankers --------------------------------------------------
    def _vector_rank(self, query_vec):
        """Cosine similarity against all chunks → [(chunk_id, sim), ...]."""
        if self.matrix is None or len(self.ids) == 0:
            return []
        q = np.asarray(query_vec, dtype=np.float32)
        norm = np.linalg.norm(q)
        if norm == 0:
            return []
        sims = self.matrix @ (q / norm)
        order = np.argsort(-sims)[: config.VECTOR_CANDIDATES]
        return [(self.ids[i], float(sims[i])) for i in order]

    # -- public API ----------------------------------------------------------
    def search(self, query):
        """
        Returns dict with:
          results   — top-K chunks with per-ranker scores and RRF score
          top_sim   — best cosine similarity (drives the confidence badge)
        """
        query_vec = self.engine.embed_one(query)
        vec_ranked = self._vector_rank(query_vec)
        bm25_ranked = database.bm25_search(query, config.BM25_CANDIDATES)

        vec_sim = dict(vec_ranked)
        rrf = {}
        for rank, (cid, _) in enumerate(vec_ranked):
            rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (config.RRF_K + rank + 1)
        for rank, (cid, _) in enumerate(bm25_ranked):
            rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (config.RRF_K + rank + 1)

        fused = sorted(rrf.items(), key=lambda kv: kv[1], reverse=True)
        top_ids = [cid for cid, _ in fused[: config.TOP_K]]
        chunks = database.get_chunks(top_ids)

        bm25_ids = {cid for cid, _ in bm25_ranked}
        results = []
        for chunk in chunks:
            cid = chunk["id"]
            results.append(
                {
                    **chunk,
                    "rrf_score": round(rrf[cid], 5),
                    "cosine": round(vec_sim.get(cid, 0.0), 4),
                    "matched_bm25": cid in bm25_ids,
                }
            )

        top_sim = max((r["cosine"] for r in results), default=0.0)
        return {"results": results, "top_sim": top_sim}


def confidence_label(top_sim):
    if top_sim >= config.CONFIDENCE_HIGH:
        return "high"
    if top_sim >= config.CONFIDENCE_MEDIUM:
        return "medium"
    return "low"
