import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))

from services.chunker import chunk_page, chunk_document, _split_into_paragraphs


def test_splits_into_paragraphs():
    text = "First paragraph.\n\nSecond paragraph.\n\n\nThird."
    paragraphs = _split_into_paragraphs(text)
    assert paragraphs == ["First paragraph.", "Second paragraph.", "Third."]


def test_small_page_produces_one_chunk():
    text = "This is a short page that fits in a single chunk easily."
    chunks = chunk_page(text, page_number=1, start_index=0)
    assert len(chunks) == 1
    assert chunks[0].page_number == 1
    assert chunks[0].chunk_index == 0


def test_long_page_splits_into_multiple_chunks():
    # Build text well beyond the default 1200 char chunk size
    paragraph = "Sentence about important topic. " * 50  # ~1700 chars
    text = paragraph + "\n" + paragraph
    chunks = chunk_page(text, page_number=1, start_index=0)
    assert len(chunks) > 1
    # chunk_index should increase sequentially
    indices = [c.chunk_index for c in chunks]
    assert indices == sorted(indices)


def test_overlap_carries_context_between_chunks():
    paragraph_a = "A" * 1100
    paragraph_b = "B" * 1100
    text = paragraph_a + "\n" + paragraph_b
    chunks = chunk_page(text, page_number=1, start_index=0)
    assert len(chunks) >= 2
    # The second chunk should contain some tail of the first (the overlap)
    assert chunks[0].content[-50:] in chunks[1].content


def test_single_giant_paragraph_is_hard_split():
    huge_paragraph = "X" * 5000  # one paragraph, no newlines, way over chunk size
    chunks = chunk_page(huge_paragraph, page_number=1, start_index=0)
    assert len(chunks) >= 4  # 5000 / 1200 rounds up to 5 pieces
    for c in chunks:
        assert len(c.content) <= 1200


def test_chunk_document_keeps_sequential_index_across_pages():
    pages = [
        (1, "Page one content here."),
        (2, "Page two content here."),
    ]
    chunks = chunk_document(pages)
    indices = [c.chunk_index for c in chunks]
    assert indices == list(range(len(chunks)))  # strictly sequential, no resets


def test_empty_page_produces_no_chunks():
    chunks = chunk_page("   \n\n  ", page_number=1, start_index=0)
    assert chunks == []
