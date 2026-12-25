import pytest

np = pytest.importorskip("numpy")

from rag_service.chunking import Chunk  # noqa: E402
from rag_service.embeddings import HashEmbedder  # noqa: E402
from rag_service.vector_store import VectorStore  # noqa: E402


def make_store():
    chunks = [Chunk(f"d{i}#0", f"d{i}", f"T{i}", f"text {i}") for i in range(3)]
    vectors = np.array([[1, 0, 0], [0, 1, 0], [0.9, 0.1, 0]], dtype=np.float32)
    return VectorStore(vectors, chunks)


def test_search_returns_closest_first():
    hits = make_store().search([1, 0, 0], k=3)
    assert [c.doc for c, _ in hits] == ["d0", "d2", "d1"]
    assert hits[0][1] == pytest.approx(1.0)
    assert hits[0][1] >= hits[1][1] >= hits[2][1]


def test_search_respects_k():
    assert len(make_store().search([1, 0, 0], k=2)) == 2


def test_query_length_does_not_matter():
    a = make_store().search([1, 0, 0], k=1)[0][1]
    b = make_store().search([5, 0, 0], k=1)[0][1]
    assert a == pytest.approx(b)


def test_one_vector_per_chunk_is_required():
    with pytest.raises(ValueError):
        VectorStore(np.zeros((2, 3)), [Chunk("a", "a", "t", "x")])


def test_save_and_load_round_trip(tmp_path):
    store = make_store()
    store.save(tmp_path / "index.npz")
    loaded = VectorStore.load(tmp_path / "index.npz")
    assert [c.id for c in loaded.chunks] == [c.id for c in store.chunks]
    assert loaded.search([1, 0, 0], k=1)[0][0].doc == "d0"


def test_hash_embedder_is_deterministic_and_normalised():
    embedder = HashEmbedder()
    first = embedder.embed_queries(["How do I return an item?"])
    second = embedder.embed_queries(["How do I return an item?"])
    assert np.array_equal(first, second)
    assert np.linalg.norm(first[0]) == pytest.approx(1.0)


def test_similar_texts_score_higher_than_unrelated_ones():
    embedder = HashEmbedder()
    a, b, c = embedder.embed_queries(
        ["return an item within 30 days", "returning items within 30 days", "express shipping to Germany"])
    assert float(a @ b) > float(a @ c)
