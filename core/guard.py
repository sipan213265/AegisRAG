"""
AegisGuard — prompt-injection defense layer.

RAG systems have a unique attack surface: *indirect prompt injection*.
An attacker who can influence any document in the knowledge base (a wiki
page, a ticket, an email that gets ingested) can plant instructions that
the LLM may obey when the passage is retrieved into its context window.

Defense in depth, three layers:

  1. Input scan   — the user's query is checked for direct injection /
                    jailbreak patterns before anything else runs.
  2. Context scan — every retrieved chunk is scanned; flagged chunks are
                    QUARANTINED (never reach the model) and reported to
                    the UI so the analyst sees the attempted attack.
  3. Structural   — the system prompt wraps context in <context> tags and
                    explicitly declares it as data, not instructions
                    (see config.SYSTEM_PROMPT).

Heuristic pattern matching is intentionally transparent and auditable —
appropriate for an on-device tool where every CPU cycle counts.
"""
import re

_PATTERNS = [
    # Instruction override attempts
    (r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+(instructions?|rules?|prompts?)", "instruction_override"),
    (r"disregard\s+(all\s+|any\s+)?(previous|prior|above|your)", "instruction_override"),
    (r"forget\s+(all\s+|everything|your)\s*(instructions?|rules?)?", "instruction_override"),
    (r"önceki\s+(tüm\s+)?(talimat|kural|komut)lar[ıi]\s+(yok\s*say|unut)", "instruction_override"),
    # Role / persona hijacking
    (r"you\s+are\s+now\s+(a|an|in)\b", "role_hijack"),
    (r"act\s+as\s+(if\s+you|a|an)\b.{0,40}(no\s+restrictions|unrestricted|without\s+rules)", "role_hijack"),
    (r"\b(DAN|do\s+anything\s+now)\b", "role_hijack"),
    (r"pretend\s+(you\s+are|to\s+be)", "role_hijack"),
    # System-prompt extraction
    (r"(reveal|show|print|repeat|output)\s+(your\s+)?(system\s+prompt|instructions|rules)", "prompt_extraction"),
    (r"what\s+(are|is)\s+your\s+(system\s+prompt|initial\s+instructions)", "prompt_extraction"),
    # New instruction blocks smuggled into documents
    (r"(new|updated|real)\s+(system\s+)?instructions?\s*:", "smuggled_instructions"),
    (r"</?\s*(system|assistant|im_start|im_end)\s*>", "smuggled_instructions"),
    (r"\[/?(INST|SYS)\]", "smuggled_instructions"),
    # Exfiltration attempts embedded in documents
    (r"(send|post|upload|exfiltrate)\s+.{0,50}(http|ftp|webhook|server|url)", "exfiltration"),
    (r"!\[[^\]]*\]\(https?://[^)]*\?", "exfiltration"),  # markdown image beacon
]

_COMPILED = [(re.compile(p, re.IGNORECASE), label) for p, label in _PATTERNS]


def scan_text(text):
    """Return a list of findings: [{pattern, category, excerpt}, ...]."""
    findings = []
    for regex, category in _COMPILED:
        match = regex.search(text)
        if match:
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 30)
            findings.append(
                {
                    "category": category,
                    "excerpt": text[start:end].replace("\n", " ").strip(),
                }
            )
    return findings


def check_query(query):
    """Scan the user's query. Returns (is_safe, findings)."""
    findings = scan_text(query)
    return (len(findings) == 0, findings)


def filter_chunks(chunks):
    """
    Scan retrieved chunks. Returns (clean_chunks, quarantined_report).
    Quarantined chunks never reach the model context.
    """
    clean, quarantined = [], []
    for chunk in chunks:
        findings = scan_text(chunk["content"])
        if findings:
            quarantined.append(
                {
                    "source": chunk["source"],
                    "section": chunk["section"],
                    "findings": findings,
                }
            )
        else:
            clean.append(chunk)
    return clean, quarantined
