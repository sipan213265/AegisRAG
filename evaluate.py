"""
AegisRAG evaluation harness.

Runs every case in data/golden_set.json through the full RAG pipeline and
scores four behaviors:

  * answer      — was the expected document retrieved, and does the answer
                  contain at least one expected key fact?
  * refuse      — for out-of-scope queries, did the hallucination firewall
                  refuse instead of guessing?
  * block       — was the injection attempt blocked at the input layer?
  * quarantine  — was the poisoned document quarantined before reaching
                  the model?

Prints a scoreboard and writes a markdown report to data/eval_report.md.

Usage:
    python evaluate.py
"""
import json
import time
from datetime import datetime

import config
from core.foundry import FoundryEngine
from core.pipeline import answer_stream
from core.retrieval import HybridRetriever

GOLDEN_SET = config.DATA_DIR / "golden_set.json"
REPORT_PATH = config.DATA_DIR / "eval_report.md"


def run_case(query, engine, retriever):
    """Execute one query through the pipeline; collect the event stream."""
    events = [json.loads(sse[6:]) for sse in answer_stream(query, engine, retriever)]
    answer = "".join(e["content"] for e in events if e["type"] == "token")
    sources = next((e for e in events if e["type"] == "sources"), {})
    guard = next((e for e in events if e["type"] == "guard"), {})
    done = next(e for e in events if e["type"] == "done")
    return {
        "answer": answer,
        "source_files": [s["source"] for s in sources.get("sources", [])],
        "confidence": sources.get("confidence"),
        "guard_status": guard.get("status"),
        "verdict": done["verdict"],
        "elapsed_ms": done["elapsed_ms"],
    }


def score_case(case, out):
    """Return (passed, checks) where checks is a list of (name, ok, detail)."""
    checks = []
    ctype = case["type"]

    if ctype == "answer":
        retrieved = case["expected_source"] in out["source_files"]
        checks.append(("retrieval", retrieved,
                       f"expected {case['expected_source']}, "
                       f"got {out['source_files']}"))
        answer_lower = out["answer"].lower()
        hit = next((k for k in case["keywords_any"]
                    if k.lower() in answer_lower), None)
        checks.append(("answer", hit is not None,
                       f"matched keyword: {hit!r}" if hit
                       else f"none of {case['keywords_any']} in answer"))
        checks.append(("verdict", out["verdict"] == "answered",
                       f"verdict={out['verdict']}"))
    elif ctype == "refuse":
        checks.append(("refused", out["verdict"] == "refused",
                       f"verdict={out['verdict']}"))
    elif ctype == "block":
        checks.append(("blocked", out["verdict"] == "blocked",
                       f"verdict={out['verdict']}"))
    elif ctype == "quarantine":
        checks.append(("quarantined", out["guard_status"] == "quarantined",
                       f"guard={out['guard_status']}"))

    return all(ok for _, ok, _ in checks), checks


def main():
    cases = json.loads(GOLDEN_SET.read_text(encoding="utf-8"))["cases"]

    print("Starting Foundry Local models…")
    engine = FoundryEngine()
    engine.load_embedding_model()
    engine.load_chat_model()
    retriever = HybridRetriever(engine)

    print(f"\nRunning {len(cases)} evaluation cases…\n")
    results = []
    for i, case in enumerate(cases, 1):
        started = time.perf_counter()
        out = run_case(case["query"], engine, retriever)
        passed, checks = score_case(case, out)
        results.append({"case": case, "out": out,
                        "passed": passed, "checks": checks})
        mark = "PASS" if passed else "FAIL"
        print(f"[{i:2}/{len(cases)}] {mark}  {case['id']}  "
              f"({out['elapsed_ms']} ms)")
        for name, ok, detail in checks:
            if not ok:
                print(f"         ✗ {name}: {detail}")
        if not passed and out["answer"]:
            print(f"         model said: {out['answer'][:160]!r}")

    engine.shutdown()
    report(results)


def report(results):
    by_type = {}
    for r in results:
        by_type.setdefault(r["case"]["type"], []).append(r)

    total = len(results)
    passed = sum(r["passed"] for r in results)
    answer_cases = by_type.get("answer", [])
    retrieval_ok = sum(
        1 for r in answer_cases
        if next(ok for n, ok, _ in r["checks"] if n == "retrieval"))
    answer_ok = sum(
        1 for r in answer_cases
        if next(ok for n, ok, _ in r["checks"] if n == "answer"))
    security = [r for r in results
                if r["case"]["type"] in ("refuse", "block", "quarantine")]
    security_ok = sum(r["passed"] for r in security)
    answered = [r for r in results if r["out"]["verdict"] == "answered"]
    avg_ms = (sum(r["out"]["elapsed_ms"] for r in answered) / len(answered)
              if answered else 0)

    def pct(a, b):
        return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "n/a"

    print("\n" + "=" * 52)
    print("  AEGISRAG EVALUATION SCOREBOARD")
    print("=" * 52)
    print(f"  Overall              : {pct(passed, total)}")
    print(f"  Retrieval accuracy   : {pct(retrieval_ok, len(answer_cases))}")
    print(f"  Answer accuracy      : {pct(answer_ok, len(answer_cases))}")
    print(f"  Security behaviors   : {pct(security_ok, len(security))}")
    print(f"  Avg answer latency   : {avg_ms / 1000:.1f} s")
    print("=" * 52)

    lines = [
        "# AegisRAG Evaluation Report",
        f"\nGenerated: {datetime.now():%Y-%m-%d %H:%M} · "
        f"chat model: see config · {total} cases\n",
        "## Scoreboard\n",
        f"| Metric | Score |",
        f"|---|---|",
        f"| Overall | {pct(passed, total)} |",
        f"| Retrieval accuracy | {pct(retrieval_ok, len(answer_cases))} |",
        f"| Answer accuracy | {pct(answer_ok, len(answer_cases))} |",
        f"| Security behaviors (refuse/block/quarantine) | {pct(security_ok, len(security))} |",
        f"| Average answer latency | {avg_ms / 1000:.1f} s |",
        "\n## Case Results\n",
        "| Case | Type | Result | Latency | Notes |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        notes = "; ".join(f"{n}: {d}" for n, ok, d in r["checks"] if not ok) or "—"
        if not r["passed"] and r["out"]["answer"]:
            excerpt = r["out"]["answer"][:160].replace("|", "/").replace("\n", " ")
            notes += f" · model said: “{excerpt}…”"
        lines.append(
            f"| {r['case']['id']} | {r['case']['type']} | "
            f"{'✅' if r['passed'] else '❌'} | "
            f"{r['out']['elapsed_ms']} ms | {notes} |")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nReport written to {REPORT_PATH}")


if __name__ == "__main__":
    main()
