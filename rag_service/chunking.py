"""Cutting documents into small pieces (chunks) before they are embedded.

Why chunk? A whole document mixes many topics, so its single embedding is blurry.
Small, focused chunks give sharper matches and let us show the model only the
relevant text.
"""
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    id: str      # e.g. "returns-policy#0"
    doc: str     # document id, e.g. "returns-policy"
    title: str
    text: str    # title + piece of the document


def _split_long(paragraph: str, size: int, overlap: int) -> list:
    """A paragraph longer than `size` is cut into overlapping windows."""
    step = max(size - overlap, 1)
    return [paragraph[i:i + size] for i in range(0, len(paragraph), step)]


def chunk_text(text: str, size: int = 500, overlap: int = 100) -> list:
    """Group paragraphs into chunks of about `size` characters.

    Each new chunk starts with the last `overlap` characters of the previous one,
    so a sentence cut at a boundary still appears whole in one of the chunks.
    """
    paragraphs = []
    for para in (p.strip() for p in text.split("\n\n")):
        if not para:
            continue
        paragraphs.extend(_split_long(para, size, overlap) if len(para) > size else [para])

    chunks, current = [], ""
    for para in paragraphs:
        if current and len(current) + len(para) + 2 > size:
            chunks.append(current)
            tail = current[-overlap:] if overlap > 0 else ""
            current = (tail + "\n\n" + para) if tail else para
        else:
            current = (current + "\n\n" + para) if current else para
    if current:
        chunks.append(current)
    return chunks


def load_documents(docs_dir: Path) -> list:
    """Return (doc_id, title, body) for every .md file, sorted by name."""
    documents = []
    for path in sorted(Path(docs_dir).glob("*.md")):
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        title = path.stem.replace("-", " ").title()
        if lines and lines[0].startswith("# "):
            title = lines[0][2:].strip()
            lines = lines[1:]
        documents.append((path.stem, title, "\n".join(lines).strip()))
    return documents


def make_chunks(docs_dir: Path, size: int = 500, overlap: int = 100) -> list:
    chunks = []
    for doc_id, title, body in load_documents(docs_dir):
        for i, piece in enumerate(chunk_text(body, size, overlap)):
            chunks.append(Chunk(id=f"{doc_id}#{i}", doc=doc_id, title=title, text=f"{title}\n{piece}"))
    return chunks
