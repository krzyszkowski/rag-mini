# Image for the rag-mini Python API.
# The index must exist before building: run `python -m rag.ingest` first.

FROM python:3.12-slim

WORKDIR /app

# Install packages first: this layer is cached until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Then the code, docs and the ready-made index (read-only inside the container).
COPY rag/ rag/
COPY docs/ docs/
COPY index/chroma/ index/chroma/
COPY api.py .

EXPOSE 8000

# 0.0.0.0: listen on all interfaces, otherwise nothing outside the container can connect.
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
