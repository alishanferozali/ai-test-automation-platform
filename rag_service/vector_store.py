"""A tiny vector database.

A vector database stores vectors and finds the ones closest to a query vector.
Real ones add indexes so this stays fast with millions of rows. With a few dozen
chunks, a plain matrix multiplication is all we need, and it shows what is going on.
"""
import json
from pathlib import Path

import numpy as np

from rag_service.chunking import Chunk
from rag_service.embeddings import normalize


class VectorStore:
    def __init__(self, vectors: np.ndarray, chunks: list):
        if len(chunks) != len(vectors):
            raise ValueError("Need exactly one vector per chunk.")
        self.vectors = normalize(np.asarray(vectors, dtype=np.float32))
        self.chunks = list(chunks)

    def search(self, query_vector, k: int = 5) -> list:
        """Return [(chunk, cosine_score)] for the k closest chunks, best first."""
        query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
        norm = np.linalg.norm(query)
        if norm:
            query = query / norm
        scores = self.vectors @ query
        order = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in order]

    def save(self, path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, vectors=self.vectors)
        meta = [{"id": c.id, "doc": c.doc, "title": c.title, "text": c.text} for c in self.chunks]
        path.with_suffix(".json").write_text(json.dumps(meta))

    @classmethod
    def load(cls, path) -> "VectorStore":
        path = Path(path)
        vectors = np.load(path)["vectors"]
        meta = json.loads(path.with_suffix(".json").read_text())
        return cls(vectors, [Chunk(**m) for m in meta])
