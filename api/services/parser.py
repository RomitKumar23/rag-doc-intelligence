"""
Parses uploaded files into plain text, page by page where pages exist.

Returns a list of (page_number, text) tuples. For plain text files with no
real concept of "pages", we treat the whole file as page 1 — page_number
is still useful elsewhere (citations), so we keep the shape consistent.
"""
from pypdf import PdfReader
from docx import Document as DocxDocument
from io import BytesIO

from core.logging import logger


def parse_pdf(file_bytes: bytes) -> list[tuple[int, str]]:
    reader = PdfReader(BytesIO(file_bytes))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((i, text))
    return pages


def parse_docx(file_bytes: bytes) -> list[tuple[int, str]]:
    doc = DocxDocument(BytesIO(file_bytes))
    # Word docs have no native page concept in the XML — paragraphs only.
    # We treat the whole document as a single logical "page" (page 1).
    full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [(1, full_text)] if full_text.strip() else []


def parse_txt(file_bytes: bytes) -> list[tuple[int, str]]:
    text = file_bytes.decode("utf-8", errors="replace")
    return [(1, text)] if text.strip() else []


def parse_document(filename: str, file_bytes: bytes) -> tuple[list[tuple[int, str]], str]:
    """
    Dispatches to the right parser based on file extension.
    Returns (pages, file_type).
    """
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if ext == "pdf":
        pages = parse_pdf(file_bytes)
        file_type = "pdf"
    elif ext == "docx":
        pages = parse_docx(file_bytes)
        file_type = "docx"
    elif ext == "txt":
        pages = parse_txt(file_bytes)
        file_type = "txt"
    else:
        raise ValueError(f"Unsupported file type: .{ext}")

    logger.info("parser.document_parsed", filename=filename, file_type=file_type, pages=len(pages))
    return pages, file_type
