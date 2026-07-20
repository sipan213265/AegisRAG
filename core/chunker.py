"""
Markdown-aware document chunker.

Splits documents along heading boundaries first (keeps semantic units
together), then falls back to size-based splitting with overlap for long
sections. Each chunk keeps its source file and section title as metadata —
that is what powers inline source citations in the UI.
"""
import re

import config

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$", re.MULTILINE)


def _split_long(text, max_chars, overlap):
    """Size-based splitting on paragraph boundaries with character overlap."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks, current = [], ""
    for para in paragraphs:
        if current and len(current) + len(para) + 2 > max_chars:
            chunks.append(current.strip())
            current = current[-overlap:] if overlap else ""
        current = f"{current}\n\n{para}" if current else para
    if current.strip():
        chunks.append(current.strip())
    return chunks


def chunk_document(text, source):
    """
    Split one markdown document into chunks.

    Returns a list of dicts: {source, section, content}.
    """
    matches = list(_HEADING_RE.finditer(text))
    sections = []

    if not matches:
        sections.append(("General", text))
    else:
        # Preamble before the first heading
        if matches[0].start() > 0:
            pre = text[: matches[0].start()].strip()
            if pre:
                sections.append(("Introduction", pre))
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            body = text[m.end():end].strip()
            if body:
                sections.append((m.group(2).strip(), body))

    chunks = []
    for section_title, body in sections:
        for piece in _split_long(
            body, config.CHUNK_MAX_CHARS, config.CHUNK_OVERLAP_CHARS
        ):
            chunks.append(
                {"source": source, "section": section_title, "content": piece}
            )
    return chunks
