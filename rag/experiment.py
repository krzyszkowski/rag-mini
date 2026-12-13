"""Experiment: how do chunk size and top-k change what search finds?

For each way of chunking the docs and each top-k, count how many test
questions get the chunks that contain the answer.

Uses the embedding model only (no LLM). Run from the rag-mini folder:
    python -m rag.experiment
"""

import numpy as np

from rag.ingest import Chunk, chunk_by_heading, embed_chunks, load_documents
from rag.search import embed_query

# Each question with words the found chunks must contain to count as a hit.
QUESTIONS = [
    ("How many requests per minute can a public API client make?", ["100 requests per minute"]),
    ("What happens to the API if Redis goes down?", ["fails open"]),
    ("When should I roll back a release?", ["above 2%", "p95 latency"]),
    ("My .NET app gets Redis timeouts with a high Busy thread count. How do I fix it?",
     ["thread pool is starved", "SetMinThreads"]),
    ("Can I roll back if the release changed the database schema?", ["backward compatible"]),
    ("How should a client retry after getting HTTP 429?", ["Retry-After", "exponential backoff"]),
]


def chunk_by_words(source: str, text: str, size: int, overlap: int) -> list[Chunk]:
    """Cut the text into pieces of `size` words, each sharing `overlap` words with the previous one."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        piece = " ".join(words[start:start + size])
        chunks.append(Chunk(text=piece, source=source, heading=""))
        start += size - overlap
    return chunks


def make_chunks(strategy: str) -> list[Chunk]:
    chunks = []
    for source, text in load_documents().items():
        if strategy == "heading":
            chunks += chunk_by_heading(source, text)
        elif strategy == "30 words":
            chunks += chunk_by_words(source, text, size=30, overlap=10)
        elif strategy == "80 words":
            chunks += chunk_by_words(source, text, size=80, overlap=20)
        elif strategy == "whole doc":
            chunks.append(Chunk(text=text, source=source, heading=""))
    return chunks


def cosine_similarity(matrix: np.ndarray, vector: np.ndarray) -> np.ndarray:
    """Similarity of `vector` to every row of `matrix` (1.0 = same meaning)."""
    return (matrix @ vector) / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(vector))


def is_hit(found: list[Chunk], must_contain: list[str]) -> bool:
    text = " ".join(c.text for c in found)
    return all(phrase in text for phrase in must_contain)


if __name__ == "__main__":
    question_vectors = [embed_query(q) for q, _ in QUESTIONS]

    print("strategy    chunks   k=1   k=3   k=5")
    for strategy in ["heading", "30 words", "80 words", "whole doc"]:
        chunks = make_chunks(strategy)
        vectors = embed_chunks(chunks)

        line = f"{strategy:10}  {len(chunks):6}"
        for k in [1, 3, 5]:
            hits = 0
            for (question, must_contain), q_vector in zip(QUESTIONS, question_vectors):
                scores = cosine_similarity(vectors, q_vector)
                best = np.argsort(scores)[::-1][:k]
                found = [chunks[i] for i in best]
                if is_hit(found, must_contain):
                    hits += 1
            line += f"   {hits}/{len(QUESTIONS)}"
        print(line)
