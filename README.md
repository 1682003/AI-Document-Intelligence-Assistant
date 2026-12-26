# AI Document Intelligence Assistant

An AI-powered application for uploading PDF documents and asking questions about their content using Retrieval-Augmented Generation (RAG) and a locally running Large Language Model.

## Features

- PDF upload and text extraction
- Overlapping text chunking
- Semantic retrieval using ChromaDB
- Retrieval-Augmented Generation
- Local LLM inference using Ollama
- LangChain prompt and model integration
- LangGraph conditional workflow
- Source-grounded answers
- Conversation persistence using SQLite
- FastAPI backend
- React and Vite frontend
- Automated backend tests

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| Backend | FastAPI |
| Frontend | React, Vite |
| PDF Processing | pypdf |
| Vector Database | ChromaDB |
| LLM Runtime | Ollama |
| Local Model | Qwen 2.5 1.5B |
| LLM Integration | LangChain |
| Workflow | LangGraph |
| Conversation Storage | SQLite |
| Testing | pytest, httpx |

Note: The current implementation uses ChromaDB and SQLite. PostgreSQL and pgvector are not currently implemented.

## Architecture

1. User uploads a PDF.
2. FastAPI validates and receives the file.
3. pypdf extracts document text.
4. The chunking service creates smaller overlapping text sections.
5. ChromaDB stores searchable document representations.
6. A user submits a question.
7. The retrieval service finds relevant document chunks.
8. LangGraph conditionally routes the workflow:
   - Relevant context found: generate an answer.
   - No relevant context found: return an insufficient-context response.
9. LangChain integrates the prompt with the local Ollama model.
10. The application returns the answer and retrieved source chunks.

## Project Structure

- app/: Backend application
- app/services/: Document, chunking, retrieval, conversation and RAG services
- frontend/: React frontend
- tests/: Backend automated tests
- scripts/: Utility scripts
- requirements.txt: Python dependencies

## Prerequisites

- Python 3.12 recommended
- Node.js and npm
- Ollama installed
- Sufficient RAM for the selected local model

## Installation

### 1. Clone the repository

    git clone YOUR_REPOSITORY_URL
    cd AI-Document-Assistant

### 2. Create a virtual environment

Windows PowerShell:

    py -3.12 -m venv .venv
    .\.venv\Scripts\Activate.ps1

### 3. Install Python dependencies

    pip install -r requirements.txt

### 4. Install Ollama and download the model

Install Ollama from https://ollama.com/

Download the model:

    ollama pull qwen2.5:1.5b

Ensure Ollama is running before using document chat.

### 5. Start the backend

From the project root:

    uvicorn app.main:app --reload

Backend: http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

### 6. Start the frontend

Open another terminal:

    cd frontend
    npm install
    npm run dev

Frontend: http://localhost:5173

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | API root |
| GET | /health | Health check |
| POST | /api/documents/upload | Upload PDF |
| GET | /api/documents | List documents |
| POST | /api/documents/{document_id}/extract | Extract text |
| POST | /api/documents/{document_id}/chunk | Create chunks |
| POST | /api/documents/{document_id}/index | Index document |
| POST | /api/documents/{document_id}/search | Search document |
| POST | /api/documents/{document_id}/chat | Ask document questions |
| DELETE | /api/documents/{document_id} | Delete document |
| DELETE | /api/documents/{document_id}/sessions/{session_id} | Delete chat session |

## Running Tests

Run from the project root:

    .\.venv\Scripts\python.exe -m pytest .\tests -q

Compile-check:

    .\.venv\Scripts\python.exe -m compileall -q .\app

## Current Verification

The backend test suite passed 39 tests in the current development environment.

Live RAG verification confirmed:
- Correct retrieval of tools and libraries from a sample PDF.
- An insufficient-information response when total professional experience is not explicitly established.

These results describe the current development checks and do not guarantee production reliability.

## Limitations

- OCR for scanned PDFs is not implemented.
- Small local models can still produce incorrect answers.
- Prompt instructions and deterministic safeguards reduce certain hallucinations but cannot eliminate all errors.
- Authentication and role-based access control are not implemented.
- Multi-tenant isolation is not implemented.
- Production hardening has not been completed.
- Local files and databases require appropriate machine-level security.
- The current LangGraph workflow is retrieval-first RAG, not a fully autonomous tool-using agent.

## Privacy

The configured Ollama model runs locally. Documents, vector data and conversation records are stored locally. Local execution does not automatically guarantee security; API exposure and machine-level file permissions also matter.

## Project Purpose

This project demonstrates practical experience with document processing, vector retrieval, RAG, local LLM integration, API development and workflow orchestration.
