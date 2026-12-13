"""Indexing: load Markdown documents, split them into chunks, embed and save.

Step 1: load + chunk (no model).
Step 2: embed each chunk with nomic-embed-text and save to Chroma (index/chroma/).

Run from the rag-mini folder:
    python -m rag.ingest
"""

import time
from dataclasses import dataclass
from pathlib import Path

import chromadb
import numpy as np
import ollama

PROJECT_DIR = Path(__file__).parent.parent
DOCS_DIR = PROJECT_DIR / "docs"
CHROMA_DIR = PROJECT_DIR / "index" / "chroma"  # generated, ignored by git
COLLECTION = "docs"
EMBED_MODEL = "nomic-embed-text"


@dataclass
class Chunk:
    """One piece of a document. Like a small C# record: data only."""

    text: str
    source: str  # file name, used later for citations
    heading: str  # nearest Markdown heading, gives the chunk context


def load_documents(folder: Path = DOCS_DIR) -> dict[str, str]:
    """Return {file name: file content} for every .md file in the folder."""
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.md"))}


def chunk_by_heading(source: str, text: str) -> list[Chunk]:
    """Split a Markdown document at headings: each section becomes one chunk.

    Simple and works well for runbook-style docs, where each section covers
    one topic. Later experiment: fixed-size chunks with overlap.
    """
    chunks: list[Chunk] = []
    heading = ""
    lines: list[str] = []

    def flush() -> None:
        body = "\n".join(lines).strip()
        if body:
            chunks.append(Chunk(text=body, source=source, heading=heading))

    for line in text.splitlines():
        if line.startswith("#"):
            flush()  # close the previous section
            heading = line.lstrip("#").strip()
            lines = []
        else:
            lines.append(line)
    flush()  # the last section
    return chunks


def load_chunks(folder: Path = DOCS_DIR) -> list[Chunk]:
    chunks: list[Chunk] = []
    for source, text in load_documents(folder).items():
        chunks.extend(chunk_by_heading(source, text))
    return chunks


# ---------------------------------------------------------------- step 2


def embedding_text(chunk: Chunk) -> str:
    """The text we actually embed for a chunk.

    - The heading is included because it often names the topic
      ("Thread pool starvation") better than the body does.
    - "search_document: " is a prefix nomic-embed-text was trained with:
      documents get this one, questions get "search_query: " (see search.py).
    """
    return f"search_document: {chunk.heading}\n\n{chunk.text}"


def embed_chunks(chunks: list[Chunk]) -> np.ndarray:
    """Return a matrix with one row (vector) per chunk: shape (chunks, 768)."""
    texts = [embedding_text(c) for c in chunks]
    response = ollama.embed(model=EMBED_MODEL, input=texts)  # one call, all chunks
    return np.array(response["embeddings"], dtype=np.float32)


def get_collection():
    """Open the Chroma collection (a table of vectors + text + metadata)."""
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    # cosine: Chroma returns distance = 1 - cosine similarity
    return client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def save_index(chunks: list[Chunk], vectors: np.ndarray) -> None:
    """Replace the collection with the given chunks. Row i of vectors belongs to chunk i."""
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(COLLECTION)  # start fresh, no stale chunks
    except Exception:
        pass  # first run: nothing to delete

    collection = get_collection()
    collection.add(
        ids=[f"chunk-{i}" for i in range(len(chunks))],
        embeddings=vectors.tolist(),
        documents=[c.text for c in chunks],
        metadatas=[{"source": c.source, "heading": c.heading} for c in chunks],
    )


if __name__ == "__main__":  # like Main(): runs only when executed directly
    chunks = load_chunks()
    for i, c in enumerate(chunks):
        preview = c.text.replace("\n", " ")[:70]
        print(f"{i:2}  {c.source:24} {c.heading:32} {preview}...")
    print(f"\n{len(chunks)} chunks from {len({c.source for c in chunks})} documents")

    start = time.perf_counter()
    vectors = embed_chunks(chunks)
    seconds = time.perf_counter() - start
    print(f"Embedded with {EMBED_MODEL} in {seconds:.1f}s -> matrix shape {vectors.shape}")
    print(f"First chunk, first 5 numbers: {np.round(vectors[0][:5], 3)}")

    save_index(chunks, vectors)
    print(f"Saved to {CHROMA_DIR}")
