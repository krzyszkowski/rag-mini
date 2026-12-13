# rag-mini

A local assistant that answers questions about technical documentation and cites its sources. Everything runs on one machine: no API keys, no cloud, no cost.

```mermaid
flowchart LR
    web["<b>Web page</b><br>React, TypeScript<br>2 pods"]
    gateway["<b>Gateway</b><br>.NET 10<br>3 pods"]
    api["<b>Search API</b><br>Python, FastAPI, Chroma<br>3 pods"]
    model["<b>Language model</b><br>Llama 3.2 in Ollama<br>one copy, outside the cluster"]
    web --> gateway -- "retries, timeouts,<br>circuit breaker" --> api --> model
    style model stroke:#c23b22,stroke-width:2px,stroke-dasharray:6
```

Built with AI agents, to learn how a system like this behaves when parts of it fail.

## The pods were back in 8 seconds. The user waited 66.

rag-mini runs on Kubernetes, and parts of it were killed on purpose to see what a user would notice. This is one request, sent just after all three API pods were killed:

![Trace of one request: attempt 2 waited 60 seconds for a connection, although new pods were ready after about 8 seconds](trace.svg)

**What went wrong:** the second attempt never got a connection, and nothing told it to stop trying. The only limit that applied was 60 seconds, set that high because model answers are slow.

**What changed:** connecting now has its own limit of 2 seconds, however long the answer takes. A unit test covers a connection that never completes.

[CHAOS.md](CHAOS.md) has the other tests, including losing a whole node, and what is still weak.

## Stack

- Python 3.12+, FastAPI, pytest
- [Ollama](https://ollama.com): `llama3.2:3b` for answers, `nomic-embed-text` for embeddings
- Chroma as the vector store (embedded, saved to `index/chroma/`, no server)
- .NET 10 gateway with retries, timeouts and a circuit breaker
- React + TypeScript UI, served by nginx
- Docker, Kubernetes (kind), OpenTelemetry + Jaeger, GitHub Actions

## Setup (Windows, PowerShell)

Needs Python 3.12+ and Ollama installed. Then:

```powershell
git clone https://github.com/krzyszkowski/rag-mini.git
cd rag-mini
.\setup.ps1
```

This creates `.venv`, installs packages, pulls both models (about 2.3 GB on first run) and builds the index.

If PowerShell refuses to run the script, allow local scripts once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Usage

Activate the environment first: `.venv\Scripts\Activate.ps1`

| What | Command |
|---|---|
| Web API | `uvicorn api:app --reload`, then open http://localhost:8000/docs |
| Ask from the command line | `python -m rag.answer "Why might Redis time out?"` |
| See which chunks a question finds | `python -m rag.search "Why might Redis time out?" 5` |
| Rebuild the index after changing docs | `python -m rag.ingest` |
| Unit tests (no Ollama needed) | `pytest` |
| Retrieval evaluation | `python -m rag.evaluate` (or `python -m rag.evaluate --k 5` for top-5) |

Example API call:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/ask -ContentType "application/json" -Body '{"question": "Why might Redis time out?"}'
```

The answer comes back with its sources (file, heading, similarity score). If no chunk is similar enough, it answers "I don't know based on the documents." without calling the LLM.

## Run everything with Docker

Needs Docker Desktop, Ollama running and the index built (see Setup).

```powershell
docker compose up --build
```

The UI is at http://localhost:3000 and the gateway at http://localhost:8080.

## Run on Kubernetes

Also needs [kind](https://kind.sigs.k8s.io) and kubectl. It uses the same ports as Docker Compose, so run `docker compose down` first.

```powershell
docker compose build
kind create cluster --config k8s/kind-cluster.yaml

# Copy the images into the two worker nodes. Don't interrupt this step.
kind load docker-image rag-mini/rag-api:dev rag-mini/gateway:dev rag-mini/web:dev --name rag-mini --nodes rag-mini-worker,rag-mini-worker2

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/config.yaml -f k8s/jaeger.yaml -f k8s/rag-api.yaml -f k8s/gateway.yaml -f k8s/web.yaml
kubectl get pods -n rag-mini
```

To see the traces, run `kubectl port-forward -n rag-mini svc/jaeger 16686:16686` and open http://localhost:16686.

[CHAOS.md](CHAOS.md) describes what happens when pods and nodes are killed, and what changed because of it.

## Project layout

```
rag-mini/
├── api.py              FastAPI app: POST /ask
├── setup.ps1           one-command setup
├── docs/               sample knowledge (runbooks)
├── rag/
│   ├── ingest.py       load, chunk, embed, save to Chroma
│   ├── search.py       similarity search
│   ├── answer.py       prompt + LLM call, answer with sources
│   ├── evaluate.py     retrieval hit rate on eval/questions.json
│   ├── tracing.py      sends traces to Jaeger
│   └── experiment.py   chunk size / top-k comparison
├── eval/questions.json questions with the chunk each should find
├── tests/              pytest unit tests
├── gateway/            .NET gateway and its tests
├── web/                React UI
├── k8s/                Kubernetes manifests
└── compose.yaml        everything in Docker, without Kubernetes
```

## Known limits

- A 3B model is small: it sometimes misreads a chunk or cites the wrong one.
- The sample docs are tiny (3 files, 14 chunks).
- The eval questions use the docs' own wording (10/10 hit rate), so they're too easy. Paraphrased questions are the next step.
- Answers take 10–20 s on a 4 GB laptop GPU. If the GPU is busy, set `"num_gpu": 0` in `LLM_OPTIONS` (rag/answer.py) to use the CPU.
