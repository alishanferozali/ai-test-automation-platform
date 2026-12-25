from rag_service.chunking import chunk_text, load_documents, make_chunks
from rag_service.config import DOCS_DIR


def test_short_text_is_one_chunk():
    assert chunk_text("One paragraph.", size=500) == ["One paragraph."]


def test_paragraphs_are_grouped_up_to_the_size():
    text = "\n\n".join(["a" * 40] * 6)
    chunks = chunk_text(text, size=100, overlap=0)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)


def test_overlap_repeats_the_end_of_the_previous_chunk():
    text = "first paragraph is here\n\nsecond paragraph is here"
    first, second = chunk_text(text, size=30, overlap=10)
    assert first[-10:] in second


def test_a_very_long_paragraph_is_split():
    chunks = chunk_text("x" * 1000, size=300, overlap=50)
    assert len(chunks) >= 4


def test_blank_text_gives_no_chunks():
    assert chunk_text("  \n\n  ", size=100) == []


def test_every_document_has_a_title_and_chunks():
    docs = load_documents(DOCS_DIR)
    assert len(docs) == 10
    assert all(title and body for _, title, body in docs)
    chunks = make_chunks(DOCS_DIR, 500, 100)
    assert {c.doc for c in chunks} == {d for d, _, _ in docs}
    assert all(c.text.startswith(c.title) for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)  # ids are unique
