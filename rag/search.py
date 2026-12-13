"""Find the chunks most similar to a question.

Needs the index (run `python -m rag.ingest` first).

Run from the rag-mini folder:
    python -m rag.search "Why might Redis time out?"
    python -m rag.search "How do I roll back a release?" 5
"""

import sys
from dataclasses import dataclass

import numpy as np
import ollama
from opentelemetry import trace

from rag.ingest import EMBED_MODEL, Chunk, get_collection

tracer = trace.get_tracer(__name__)  # does nothing unless rag/tracing.py is set up


@dataclass
class Hit:
    """A search result: the chunk plus how similar it is to the question."""

    chunk: Chunk
    score: float  # cosine similarity, -1..1; higher = more similar


def embed_query(question: str) -> np.ndarray:
    """Embed the question with the SAME model as the documents.

    Questions get the "search_query: " prefix (documents got "search_document: ").
    """
    response = ollama.embed(model=EMBED_MODEL, input=f"search_query: {question}")
    return np.array(response["embeddings"][0], dtype=np.float32)


def search(question: str, k: int = 3) -> list[Hit]:
    with tracer.start_as_current_span("embed"):
        embedding = embed_query(question)

    with tracer.start_as_current_span("search"):
        result = get_collection().query(query_embeddings=[embedding.tolist()], n_results=k)

    # Chroma returns one list per query; we sent one query, so take [0].
    documents = result["documents"][0]
    metadatas = result["metadatas"][0]
    distances = result["distances"][0]

    hits = []
    for text, meta, distance in zip(documents, metadatas, distances):
        chunk = Chunk(text=text, source=meta["source"], heading=meta["heading"])
        hits.append(Hit(chunk=chunk, score=1 - distance))  # distance -> similarity
    return hits


if __name__ == "__main__":
    question = sys.argv[1] if len(sys.argv) > 1 else "Why might Redis time out?"
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 3

    print(f"Question: {question}\n")
    for rank, hit in enumerate(search(question, k), start=1):
        c = hit.chunk
        preview = c.text.replace("\n", " ")[:80]
        print(f"{rank}. {hit.score:.3f}  {c.source} > {c.heading}")
        print(f"   {preview}...\n")
