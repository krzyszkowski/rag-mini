# One-command setup for rag-mini (Windows, PowerShell).
# Needs: Python 3.12+ and Ollama installed.
# Run from anywhere:  .\setup.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "1/4 Creating virtual environment (.venv)"
if (-not (Test-Path .venv)) {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create .venv. Is Python 3.12+ installed?" }
}

Write-Host "2/4 Installing Python packages"
.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Write-Host "3/4 Pulling Ollama models (skipped if already downloaded)"
ollama pull llama3.2:3b
if ($LASTEXITCODE -ne 0) { throw "ollama pull failed. Is Ollama installed and running?" }
ollama pull nomic-embed-text
if ($LASTEXITCODE -ne 0) { throw "ollama pull failed" }

Write-Host "4/4 Building the index from docs/"
.venv\Scripts\python.exe -m rag.ingest
if ($LASTEXITCODE -ne 0) { throw "Indexing failed" }

Write-Host ""
Write-Host "Done. Next:"
Write-Host "  .venv\Scripts\Activate.ps1"
Write-Host "  uvicorn api:app --reload     then open http://localhost:8000/docs"
