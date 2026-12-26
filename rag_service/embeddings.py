# """Embedders: turn text into lists of numbers (vectors) that capture meaning.

# Two embedders share one interface:
# - HashEmbedder: free, offline, deterministic. Counts words (bag of words). Weaker, but
#   needs no API key, so tests and CI can use it.
# - GeminiEmbedder: calls the Gemini embedding API. Better quality. Results are cached on
#   disk, so repeated evaluation runs make no new API calls.

# Three purposes: "document" (text to store), "query" (a question), "similarity"
# (compare two texts of the same kind, used for product verification).
# """
# import hashlib
# import json
# import math
# import re
# import time
# import zlib
# from pathlib import Path

# import numpy as np

# from rag_service import config

# STOP_WORDS = set(
#     "a an the is are was were be been of to in on for and or if it its my me i you your do does did "
#     "can could how what when where which who whom with at by from this that these those as after "
#     "before than then so we our us".split()
# )
# TASK_TYPES = {"document": "RETRIEVAL_DOCUMENT", "query": "RETRIEVAL_QUERY", "similarity": "SEMANTIC_SIMILARITY"}


# def normalize(matrix: np.ndarray) -> np.ndarray:
#     """Scale every row to length 1, so a dot product equals cosine similarity."""
#     norms = np.linalg.norm(matrix, axis=1, keepdims=True)
#     norms[norms == 0] = 1.0
#     return matrix / norms


# class HashEmbedder:
#     name = "hash"
#     model_id = "hash-v1"

#     def __init__(self, dim: int = 2048):
#         self.dim = dim

#     def _tokens(self, text: str) -> list:
#         words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP_WORDS]
#         words = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words]
#         return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]

#     def _embed(self, texts: list) -> np.ndarray:
#         matrix = np.zeros((len(texts), self.dim), dtype=np.float32)
#         for row, text in enumerate(texts):
#             counts = {}
#             for token in self._tokens(text):
#                 counts[token] = counts.get(token, 0) + 1
#             for token, count in counts.items():
#                 matrix[row, zlib.crc32(token.encode()) % self.dim] += 1.0 + math.log(count)
#         return normalize(matrix)

#     def embed_documents(self, texts: list) -> np.ndarray:
#         return self._embed(texts)

#     def embed_queries(self, texts: list) -> np.ndarray:
#         return self._embed(texts)

#     def embed_similarity(self, texts: list) -> np.ndarray:
#         return self._embed(texts)


# class GeminiEmbedder:
#     name = "gemini"

#     def __init__(self, model=None, batch_size: int = 50, cache_dir=None):
#         self.model = model or config.EMBED_MODEL
#         self.model_id = self.model
#         self.batch_size = batch_size
#         safe = re.sub(r"[^a-zA-Z0-9]+", "-", self.model)
#         self.cache_path = Path(cache_dir or config.CACHE_DIR) / f"embeddings-{safe}.json"
#         self._cache = None
#         self._client = None

#     @property
#     def is_v2(self) -> bool:
#         # gemini-embedding-2 expects a text prefix instead of a task_type setting.
#         return "embedding-2" in self.model

#     def _prepare(self, text: str, purpose: str) -> str:
#         if not self.is_v2:
#             return text
#         if purpose == "query":
#             return f"task: search result | query: {text}"
#         if purpose == "document":
#             return f"title: none | text: {text}"
#         return f"task: sentence similarity | query: {text}"

#     def _load_cache(self) -> dict:
#         if self._cache is None:
#             self._cache = {}
#             if self.cache_path.exists():
#                 self._cache = json.loads(self.cache_path.read_text())
#         return self._cache

#     def _save_cache(self) -> None:
#         self.cache_path.parent.mkdir(parents=True, exist_ok=True)
#         self.cache_path.write_text(json.dumps(self._cache))

#     def _call(self, batch: list, purpose: str) -> list:
#         from google.genai import errors, types

#         if self._client is None:
#             from agent.gemini_client import make_client

#             self._client = make_client()
#         cfg = None if self.is_v2 else types.EmbedContentConfig(task_type=TASK_TYPES[purpose])
#         for attempt in range(1, 5):
#             try:
#                 response = self._client.models.embed_content(model=self.model, contents=batch, config=cfg)
#                 break
#             except errors.APIError as exc:
#                 if getattr(exc, "code", None) in (429, 503) and attempt < 4:
#                     print(f"Embedding API busy (code {exc.code}). Waiting 30 seconds, retry {attempt}/3...")
#                     time.sleep(30)
#                     continue
#                 raise
#         vectors = [list(e.values) for e in response.embeddings]
#         if len(vectors) != len(batch):
#             # Some models merge a list into ONE embedding. Fall back to one text per call.
#             if len(batch) == 1:
#                 raise RuntimeError("Embedding API returned an unexpected number of vectors.")
#             return [self._call([text], purpose)[0] for text in batch]
#         return vectors

#     def _embed(self, texts: list, purpose: str) -> np.ndarray:
#         cache = self._load_cache()
#         prepared = [self._prepare(t, purpose) for t in texts]
#         keys = [hashlib.sha256(f"{self.model}|{purpose}|{p}".encode()).hexdigest() for p in prepared]
#         missing = [i for i, key in enumerate(keys) if key not in cache]
#         for start in range(0, len(missing), self.batch_size):
#             part = missing[start:start + self.batch_size]
#             vectors = self._call([prepared[i] for i in part], purpose)
#             for i, vec in zip(part, vectors):
#                 cache[keys[i]] = [round(float(x), 6) for x in vec]
#             self._save_cache()
#         return normalize(np.array([cache[k] for k in keys], dtype=np.float32))

#     def embed_documents(self, texts: list) -> np.ndarray:
#         return self._embed(texts, "document")

#     def embed_queries(self, texts: list) -> np.ndarray:
#         return self._embed(texts, "query")

#     def embed_similarity(self, texts: list) -> np.ndarray:
#         return self._embed(texts, "similarity")


# def get_embedder(name: str):
#     if name == "hash":
#         return HashEmbedder()
#     if name == "gemini":
#         return GeminiEmbedder()
#     raise ValueError(f"Unknown embedder '{name}'. Use 'gemini' or 'hash'.")
"""Embedders: turn text into lists of numbers (vectors) that capture meaning.

Two embedders share one interface:
- HashEmbedder: free, offline, deterministic. Counts words (bag of words). Weaker, but
  needs no API key, so tests and CI can use it.
- GeminiEmbedder: calls the Gemini embedding API. Better quality. Results are cached on
  disk, so repeated evaluation runs make no new API calls.

Three purposes: "document" (text to store), "query" (a question), "similarity"
(compare two texts of the same kind, used for product verification).
"""
import hashlib
import json
import math
import re
import time
import zlib
from pathlib import Path

import numpy as np

from rag_service import config

STOP_WORDS = set(
    "a an the is are was were be been of to in on for and or if it its my me i you your do does did "
    "can could how what when where which who whom with at by from this that these those as after "
    "before than then so we our us".split()
)
TASK_TYPES = {"document": "RETRIEVAL_DOCUMENT", "query": "RETRIEVAL_QUERY", "similarity": "SEMANTIC_SIMILARITY"}


def normalize(matrix: np.ndarray) -> np.ndarray:
    """Scale every row to length 1, so a dot product equals cosine similarity."""
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class HashEmbedder:
    name = "hash"
    model_id = "hash-v1"

    def __init__(self, dim: int = 2048):
        self.dim = dim

    def _tokens(self, text: str) -> list:
        words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP_WORDS]
        words = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words]
        return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]

    def _embed(self, texts: list) -> np.ndarray:
        matrix = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            counts = {}
            for token in self._tokens(text):
                counts[token] = counts.get(token, 0) + 1
            for token, count in counts.items():
                matrix[row, zlib.crc32(token.encode()) % self.dim] += 1.0 + math.log(count)
        return normalize(matrix)

    def embed_documents(self, texts: list) -> np.ndarray:
        return self._embed(texts)

    def embed_queries(self, texts: list) -> np.ndarray:
        return self._embed(texts)

    def embed_similarity(self, texts: list) -> np.ndarray:
        return self._embed(texts)


class GeminiEmbedder:
    name = "gemini"

    def __init__(self, model=None, batch_size: int = 50, cache_dir=None):
        self.model = model or config.EMBED_MODEL
        self.model_id = self.model
        self.batch_size = batch_size
        safe = re.sub(r"[^a-zA-Z0-9]+", "-", self.model)
        self.cache_path = Path(cache_dir or config.CACHE_DIR) / f"embeddings-{safe}.json"
        self._cache = None
        self._client = None

    @property
    def is_v2(self) -> bool:
        # gemini-embedding-2 expects a text prefix instead of a task_type setting.
        return "embedding-2" in self.model

    def _prepare(self, text: str, purpose: str) -> str:
        if not self.is_v2:
            return text
        if purpose == "query":
            return f"task: search result | query: {text}"
        if purpose == "document":
            return f"title: none | text: {text}"
        return f"task: sentence similarity | query: {text}"

    def _load_cache(self) -> dict:
        if self._cache is None:
            self._cache = {}
            if self.cache_path.exists():
                self._cache = json.loads(self.cache_path.read_text())
        return self._cache

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self._cache))

    def _call(self, batch: list, purpose: str) -> list:
        import httpx
        from google.genai import errors, types

        if self._client is None:
            from agent.gemini_client import make_client

            self._client = make_client()
        cfg = None if self.is_v2 else types.EmbedContentConfig(task_type=TASK_TYPES[purpose])
        for attempt in range(1, 5):
            try:
                response = self._client.models.embed_content(model=self.model, contents=batch, config=cfg)
                break
            except httpx.TransportError as exc:  # dropped connection: wait and try again
                if attempt < 4:
                    print(f"Network hiccup ({type(exc).__name__}). Waiting 10 seconds, retry {attempt}/3...")
                    time.sleep(10)
                    continue
                raise
            except errors.APIError as exc:
                if getattr(exc, "code", None) in (429, 503) and attempt < 4:
                    print(f"Embedding API busy (code {exc.code}). Waiting 30 seconds, retry {attempt}/3...")
                    time.sleep(30)
                    continue
                raise
        vectors = [list(e.values) for e in response.embeddings]
        if len(vectors) != len(batch):
            # Some models merge a list into ONE embedding. Fall back to one text per call.
            if len(batch) == 1:
                raise RuntimeError("Embedding API returned an unexpected number of vectors.")
            return [self._call([text], purpose)[0] for text in batch]
        return vectors

    def _embed(self, texts: list, purpose: str) -> np.ndarray:
        cache = self._load_cache()
        prepared = [self._prepare(t, purpose) for t in texts]
        keys = [hashlib.sha256(f"{self.model}|{purpose}|{p}".encode()).hexdigest() for p in prepared]
        missing = [i for i, key in enumerate(keys) if key not in cache]
        for start in range(0, len(missing), self.batch_size):
            part = missing[start:start + self.batch_size]
            vectors = self._call([prepared[i] for i in part], purpose)
            for i, vec in zip(part, vectors):
                cache[keys[i]] = [round(float(x), 6) for x in vec]
            self._save_cache()
        return normalize(np.array([cache[k] for k in keys], dtype=np.float32))

    def embed_documents(self, texts: list) -> np.ndarray:
        return self._embed(texts, "document")

    def embed_queries(self, texts: list) -> np.ndarray:
        return self._embed(texts, "query")

    def embed_similarity(self, texts: list) -> np.ndarray:
        return self._embed(texts, "similarity")


def get_embedder(name: str):
    if name == "hash":
        return HashEmbedder()
    if name == "gemini":
        return GeminiEmbedder()
    raise ValueError(f"Unknown embedder '{name}'. Use 'gemini' or 'hash'.")
