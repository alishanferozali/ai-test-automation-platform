"""Build (or reuse) the vector index.   python -m rag_service.build_index [--embedder hash]"""
import argparse

from rag_service.pipeline import build_pipeline

parser = argparse.ArgumentParser()
parser.add_argument("--embedder", default="gemini", choices=["gemini", "hash"])
args = parser.parse_args()
pipeline = build_pipeline(args.embedder)
docs = sorted({c.doc for c in pipeline.store.chunks})
print(f"Index ready: {len(pipeline.store.chunks)} chunks from {len(docs)} documents ({args.embedder} embeddings)")
