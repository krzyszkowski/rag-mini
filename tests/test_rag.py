"""Unit tests: no Ollama, no GPU. Run from the rag-mini folder:
    pytest
"""

import rag.answer
from rag.answer import answer, build_context
from rag.ingest import Chunk, chunk_by_heading
from rag.search import Hit

DOC = """# Redis timeouts

## Symptoms

Clients report timeouts.

## Common causes

### Slow commands

KEYS * blocks Redis.
"""


# ---------------------------------------------------------- chunk_by_heading


def test_each_section_becomes_a_chunk():
    chunks = chunk_by_heading("redis.md", DOC)
    headings = [c.heading for c in chunks]
    assert headings == ["Symptoms", "Slow commands"]


def test_heading_without_text_is_skipped():
    # "# Redis timeouts" and "## Common causes" have no text of their own.
    chunks = chunk_by_heading("redis.md", DOC)
    assert "Redis timeouts" not in [c.heading for c in chunks]
    assert "Common causes" not in [c.heading for c in chunks]


def test_chunk_keeps_text_and_source():
    chunk = chunk_by_heading("redis.md", DOC)[0]
    assert chunk.text == "Clients report timeouts."
    assert chunk.source == "redis.md"


def test_text_before_first_heading_is_kept():
    chunks = chunk_by_heading("notes.md", "Intro line\n\n# Title\n\nBody")
    assert chunks[0].heading == ""
    assert chunks[0].text == "Intro line"


# ------------------------------------------------------------- build_context


def test_context_is_numbered_with_sources():
    hits = [
        Hit(Chunk(text="first", source="a.md", heading="One"), score=0.9),
        Hit(Chunk(text="second", source="b.md", heading="Two"), score=0.8),
    ]
    context = build_context(hits)
    assert "[1] (a.md > One)\nfirst" in context
    assert "[2] (b.md > Two)\nsecond" in context


# -------------------------------------------------------------------- answer


def test_answer_says_dont_know_without_calling_llm(monkeypatch):
    # Replace search with a fake that only finds an unrelated chunk.
    weak_hit = Hit(Chunk(text="x", source="a.md", heading="A"), score=0.2)
    monkeypatch.setattr(rag.answer, "search", lambda question, k: [weak_hit])

    # If the LLM gets called anyway, fail the test.
    def fail_if_called(**kwargs):
        raise AssertionError("LLM should not be called")

    monkeypatch.setattr(rag.answer.ollama, "chat", fail_if_called)

    text, hits = answer("What is the capital of France?")
    assert text == "I don't know based on the documents."
    assert hits == []


def test_answer_passes_chunks_to_llm(monkeypatch):
    strong_hit = Hit(Chunk(text="Use SCAN.", source="redis.md", heading="Fixes"), score=0.8)
    monkeypatch.setattr(rag.answer, "search", lambda question, k: [strong_hit])

    sent = {}

    def fake_chat(model, messages, options):
        sent["prompt"] = messages[1]["content"]  # remember what we were sent
        return {"message": {"content": "Replace KEYS with SCAN [1]."}}

    monkeypatch.setattr(rag.answer.ollama, "chat", fake_chat)

    text, hits = answer("How do I fix slow KEYS?")
    assert text == "Replace KEYS with SCAN [1]."
    assert hits == [strong_hit]
    assert "[1] (redis.md > Fixes)\nUse SCAN." in sent["prompt"]
