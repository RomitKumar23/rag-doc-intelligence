"""
Splits page text into overlapping chunks for embedding.

Strategy: split on paragraph boundaries first (so we don't cut mid-sentence
when avoidable), then pack paragraphs into windows up to chunk_size_chars,
carrying chunk_overlap_chars of trailing text into the next chunk so an
idea spanning a boundary isn't orphaned in either chunk.
"""
from dataclasses import dataclass
from core.config import get_settings

settings = get_settings()


@dataclass
class TextChunk:
    content: str
    page_number: int
    chunk_index: int


def _split_into_paragraphs(text: str) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    return paragraphs


def chunk_page(text: str, page_number: int, start_index: int) -> list[TextChunk]:
    """Chunks a single page's text. start_index lets chunk_index stay
    globally sequential across the whole document, not reset per page."""
    paragraphs = _split_into_paragraphs(text)
    if not paragraphs:
        return []

    chunks: list[TextChunk] = []
    current = ""
    index = start_index

    for para in paragraphs:
        candidate = (current + "\n" + para).strip() if current else para

        if len(candidate) <= settings.chunk_size_chars:
            current = candidate
            continue

        # Current chunk is full — finalize it and start a new one,
        # carrying over the tail as overlap context.
        if current:
            chunks.append(TextChunk(content=current, page_number=page_number, chunk_index=index))
            index += 1
            overlap_tail = current[-settings.chunk_overlap_chars:]
            current = (overlap_tail + "\n" + para).strip()
        else:
            # Single paragraph longer than chunk_size_chars on its own —
            # hard-split it rather than producing one giant chunk.
            for i in range(0, len(para), settings.chunk_size_chars):
                piece = para[i:i + settings.chunk_size_chars]
                chunks.append(TextChunk(content=piece, page_number=page_number, chunk_index=index))
                index += 1
            current = ""

    if current:
        chunks.append(TextChunk(content=current, page_number=page_number, chunk_index=index))

    return chunks


def chunk_document(pages: list[tuple[int, str]]) -> list[TextChunk]:
    """Chunks every page of a parsed document, keeping chunk_index sequential
    across the whole document (useful for stable ordering in citations)."""
    all_chunks: list[TextChunk] = []
    next_index = 0
    for page_number, text in pages:
        page_chunks = chunk_page(text, page_number, next_index)
        all_chunks.extend(page_chunks)
        next_index += len(page_chunks)
    return all_chunks
