"""The RAG loop as a web API.

Run from the rag-mini folder:
    uvicorn api:app --reload

Then open http://localhost:8000/docs to try it.
"""

from fastapi import FastAPI
from pydantic import BaseModel

from rag.answer import answer
from rag.tracing import setup_tracing

app = FastAPI(title="rag-mini")
setup_tracing(app)


class AskRequest(BaseModel):
    question: str


class Source(BaseModel):
    source: str
    heading: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.get("/health")
def health() -> dict:
    """Cheap check that the app is up. Docker and Kubernetes will call this."""
    return {"status": "ok"}


@app.post("/ask")
def ask(request: AskRequest) -> AskResponse:
    text, hits = answer(request.question)
    sources = []
    for hit in hits:
        sources.append(Source(source=hit.chunk.source, heading=hit.chunk.heading, score=hit.score))
    return AskResponse(answer=text, sources=sources)
