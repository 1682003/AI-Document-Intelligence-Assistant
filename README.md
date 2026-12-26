# AI Document Intelligence Assistant

[![CI](https://github.com/1682003/AI-Document-Intelligence-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/1682003/AI-Document-Intelligence-Assistant/actions/workflows/ci.yml)

A local AI-powered application that lets users upload PDF documents and ask questions about their contents. It combines **FastAPI, React, ChromaDB, LangChain, LangGraph and Ollama** to demonstrate an end-to-end Retrieval-Augmented Generation (RAG) workflow.

> **Project status:** Working portfolio project with a locally tested RAG workflow. It is a learning/demo application, not a production-secure document platform.

## What it does

1. Upload a PDF through the web interface.
2. Extract its text with `pypdf`.
3. Split extracted text into overlapping chunks.
4. Index chunks in persistent ChromaDB for retrieval.
5. Ask questions about the uploaded document.
6. Retrieve relevant passages and pass them to a local Qwen model through LangChain.
7. Use a LangGraph workflow to decide whether enough context was retrieved to generate an answer or abstain.
8. Return the answer with source information and persist conversation turns in SQLite.

## Key features

- PDF upload, extraction and deletion
- Overlapping text chunking
- Persistent vector indexing with ChromaDB
- Semantic retrieval with additional lexical/phrase relevance signals
- Local LLM inference using Ollama (`qwen2.5:1.5b`)
- LangChain prompt/model integration
- LangGraph conditional RAG workflow
- Context-grounded answers with an insufficient-context path
- Conversation persistence using SQLite
- FastAPI REST endpoints and interactive API docs
- React + Vite frontend
- Automated backend tests

## Architecture

```mermaid
flowchart TD
    U[User] --> FE[React + Vite UI]
    FE --> API[FastAPI]
    API --> PDF[pypdf extraction]
    PDF --> CH[Overlapping chunking]
    CH --> VS[ChromaDB vector index]
    FE --> Q[Document question]
    Q --> API
    API --> RET[Relevant chunk retrieval]
    VS --> RET
    RET --> LG[LangGraph conditional workflow]
    LG -->|Context found| LC[LangChain prompt]
    LC --> LLM[Ollama - Qwen 2.5 1.5B]
    LG -->|No relevant context| AB[Insufficient-context response]
    LLM --> RESP[Answer + source information]
    AB --> RESP
    RESP --> FE
    API --> DB[SQLite conversation history]
```

### Request lifecycle

- **Ingestion:** PDF upload → validation → text extraction → chunking → ChromaDB indexing.
- **Question answering:** question → retrieval → conditional routing → local model generation or abstention → response with sources.
- **Conversation:** chat turns are stored using SQLite.

The current graph is a **retrieval-first conditional RAG workflow**. It should not be described as a fully autonomous agent or multi-agent system.

## Technology stack

| Area | Technology | Purpose |
|---|---|---|
| Language | Python | Backend and AI workflow |
| API | FastAPI | REST endpoints and validation |
| Frontend | React, Vite | Browser interface |
| PDF processing | pypdf | Extract text from PDFs |
| Chunking | Custom Python service | Create overlapping text sections |
| Vector store | ChromaDB | Persistent retrieval index |
| LLM runtime | Ollama | Run the model locally |
| Model | Qwen 2.5 1.5B | Local answer generation |
| LLM integration | LangChain | Prompt and model integration |
| Workflow | LangGraph | Conditional retrieval/generation routing |
| Persistence | SQLite | Conversation history |
| Tests | pytest, httpx | Backend test coverage |

**Storage accuracy:** this implementation uses ChromaDB and SQLite. PostgreSQL and pgvector are not currently implemented.

## Repository layout

```text
AI-Document-Intelligence-Assistant/
├── app/
│   ├── main.py
│   └── services/
│       ├── document_service.py
│       ├── chunking_service.py
│       ├── vector_service.py
│       ├── rag_service.py
│       ├── langgraph_rag_service.py
│       └── conversation_service.py
├── frontend/
├── tests/
├── scripts/
├── requirements.txt
├── pytest.ini
└── README.md
```

The list highlights the main areas; see the repository for the complete file tree.

## Requirements

- Windows, macOS or Linux
- Python 3.12 recommended
- Node.js and npm
- Ollama
- Enough available memory for the selected local model

The configured model is a small 1.5B-parameter model to keep local inference practical on modest hardware. Response quality and speed depend on the machine.

## Run locally (Windows PowerShell)

### 1. Clone and enter the project

```powershell
git clone https://github.com/1682003/AI-Document-Intelligence-Assistant.git
Set-Location .\AI-Document-Intelligence-Assistant
```

### 2. Create and activate a virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the virtual-environment Python executable directly in the commands below.

### 3. Install backend dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Install and start Ollama

Install Ollama from [ollama.com](https://ollama.com/), then download the configured model:

```powershell
ollama pull qwen2.5:1.5b
```

Make sure the Ollama service is running before asking questions in the application.

### 5. Start the backend

From the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Interactive API documentation: http://127.0.0.1:8000/docs

### 6. Start the frontend

Open a second terminal:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Vite normally serves the frontend at http://localhost:5173.

## API overview

The backend exposes the following documented application routes:

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | API root |
| GET | `/health` | Health check |
| POST | `/api/documents/upload` | Upload a PDF |
| GET | `/api/documents` | List documents |
| POST | `/api/documents/{document_id}/extract` | Extract document text |
| POST | `/api/documents/{document_id}/chunk` | Create chunks |
| POST | `/api/documents/{document_id}/index` | Index chunks |
| POST | `/api/documents/{document_id}/search` | Search document content |
| POST | `/api/documents/{document_id}/chat` | Ask a question |
| DELETE | `/api/documents/{document_id}` | Delete a document |
| DELETE | `/api/documents/{document_id}/sessions/{session_id}` | Delete a chat session |

For the exact request/response schemas, run the backend and open `/docs`.

## Run tests

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest .\tests -q
.\.venv\Scripts\python.exe -m compileall -q .\app
```

Frontend checks:

```powershell
Set-Location .\frontend
npm run lint
npm run build
```

### Latest recorded development checks

The local development run recorded:
- Backend: **39 tests passed**
- Python compile check: passed
- Frontend lint: 0 errors and 1 non-blocking React warning
- Frontend production build: passed
- Live RAG checks: retrieved skills/tools from a sample PDF and abstained when the document did not establish total professional experience.

These are recorded results from the development environment. GitHub Actions CI has now been configured to run backend tests/compile checks and frontend lint/build checks on pushes and pull requests; its first run must complete successfully before CI can be described as passing. These checks do not guarantee that all possible questions are answered correctly.

## Design decisions

- **Why RAG?** The model receives retrieved document passages rather than relying only on its pretrained knowledge.
- **Why chunking?** Smaller overlapping passages make retrieval more focused while retaining nearby context.
- **Why ChromaDB?** It provides a persistent local vector index without requiring a hosted database.
- **Why Ollama?** It allows local inference without requiring a paid model API key.
- **Why LangChain?** It provides reusable prompt and chat-model integration.
- **Why LangGraph?** It makes the retrieve → generate/abstain control flow explicit.
- **Why SQLite?** It provides lightweight local persistence for conversation history.

## Limitations and security notes

- Scanned/image-only PDF OCR is not implemented.
- PDF text extraction quality depends on the source PDF; complex layouts and encoding issues may affect extracted text.
- A small local model can produce inaccurate answers. Retrieval and abstention safeguards reduce some risks but do not eliminate hallucinations.
- Authentication, authorization and role-based access control are not implemented.
- Multi-tenant isolation is not implemented.
- Rate limiting and production hardening are not complete.
- No production cloud deployment is included.
- Local inference does not automatically make an application secure. Do not expose the API publicly without adding authentication, access controls, network protections and operational safeguards.
- PostgreSQL/pgvector, OCR and autonomous tool-using agents are not implemented.

## Privacy

The configured Ollama model performs inference locally. Application documents, vector data and conversation records are stored on the machine running the application. This does not by itself guarantee privacy or security: protect the computer, local files, backups and any network-accessible API.

## Documentation

- [Architecture and data flow](docs/ARCHITECTURE.md)
- [Interview preparation notes](docs/INTERVIEW_GUIDE.md)
- [Known limitations and roadmap](docs/ROADMAP.md)
- [Cloud deployment requirements and checklist](docs/DEPLOYMENT.md)

## Project purpose

This portfolio project demonstrates practical implementation of PDF ingestion, text chunking, vector retrieval, RAG, local LLM integration, REST API development, conditional workflow orchestration and automated testing.


## Container and environment configuration

The backend Docker image is defined in `Dockerfile`. Copy `.env.example` as a starting point for local configuration; do not commit real secrets. Uploaded PDFs, ChromaDB and SQLite paths can be configured for persistent-volume hosting. See [Deployment Guide](docs/DEPLOYMENT.md) for the Docker build/run commands and important security limitations. The API currently has no authentication or per-user authorization, so it must not be exposed publicly until those controls are implemented.
