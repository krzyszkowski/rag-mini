"""Answer a question using the retrieved chunks (the full RAG loop).

question -> search -> prompt with chunks -> llama3.2:3b -> answer + sources

Run from the rag-mini folder:
    python -m rag.answer "Why might Redis time out?"
"""

import sys
import time

import ollama
from opentelemetry import trace

from rag.search import Hit, search

tracer = trace.get_tracer(__name__)

CHAT_MODEL = "llama3.2:3b"
TOP_K = 3
MIN_SCORE = 0.55  # below this a chunk is treated as unrelated

# Model settings passed to Ollama with every request.
LLM_OPTIONS = {
    "temperature": 0.1,  # low = stick to the facts, less creativity
    # "num_gpu": 0,  # uncomment to force CPU, e.g. while the GPU is busy with a game
}

SYSTEM_PROMPT = """You are a technical support assistant.
Answer ONLY from the numbered context below. Do not use outside knowledge.
Some context entries may be unrelated to the question: ignore those.
After each fact, cite the context number in square brackets, e.g. [1] or [2][3].
If the context does not contain the answer, reply exactly: I don't know based on the documents.
Keep the answer short and practical."""


def build_context(hits: list[Hit]) -> str:
    """Number the chunks so the model can cite them as [1], [2], ..."""
    parts = []
    for n, hit in enumerate(hits, start=1):
        c = hit.chunk
        parts.append(f"[{n}] ({c.source} > {c.heading})\n{c.text}")
    return "\n\n".join(parts)


def answer(question: str, k: int = TOP_K) -> tuple[str, list[Hit]]:
    """Return the model's answer and the chunks it was given."""
    hits = [h for h in search(question, k) if h.score >= MIN_SCORE]
    if not hits:
        # Nothing relevant found: don't even ask the model, it would only guess.
        return "I don't know based on the documents.", []

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context:\n{build_context(hits)}\n\nQuestion: {question}"},
    ]
    with tracer.start_as_current_span("llm"):
        response = ollama.chat(model=CHAT_MODEL, messages=messages, options=LLM_OPTIONS)
    return response["message"]["content"], hits


if __name__ == "__main__":
    question = sys.argv[1] if len(sys.argv) > 1 else "Why might Redis time out?"

    start = time.perf_counter()
    text, hits = answer(question)
    seconds = time.perf_counter() - start

    print(f"Question: {question}\n")
    print(text)
    if hits:
        print("\nSources:")
        for n, hit in enumerate(hits, start=1):
            print(f"  [{n}] {hit.chunk.source} > {hit.chunk.heading}  (score {hit.score:.3f})")
    print(f"\n({seconds:.1f}s)")
