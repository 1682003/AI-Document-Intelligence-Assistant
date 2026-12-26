# AI Document Intelligence Assistant

[![CI](https://github.com/1682003/AI-Document-Intelligence-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/1682003/AI-Document-Intelligence-Assistant/actions/workflows/ci.yml)

A local AI-powered application that lets users upload PDF documents and ask questions about their contents. It combines **FastAPI, React, ChromaDB, LangChain, LangGraph and Ollama** to demonstrate an end-to-end Retrieval-Augmented Generation (RAG) workflow.

`DOCUMIND_DATA_BACKEND=local` keeps the local Ollama + ChromaDB + SQLite workflow. `DOCUMIND_DATA_BACKEND=supabase` selects the cloud workflow: private Supabase Storage, PostgreSQL metadata/chunks/conversations, Gemini embeddings/generation, and pgvector retrieval. Cloud mode requires server-side Supabase and Gemini configuration. The cloud routes are implemented and covered by unit tests, but a real Supabase/Gemini end-to-end run and public deployment have not yet been verified.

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
- Supabase email/password signup and login in the frontend
- FastAPI JWT verification against Supabase JWKS; document API routes require authentication
- Local document ownership checks on document operations
- Optional Supabase cloud backend with owner-scoped RLS, private Storage, PostgreSQL conversations/chunks, Gemini embeddings and generation, and pgvector similarity search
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
| Persistence (local) | SQLite | Conversation history |
| Cloud data | Supabase Storage + PostgreSQL/pgvector | Private PDFs, metadata, chunks and conversations |
| Cloud AI | Gemini API | 768-dimensional embeddings and grounded generation |
| Tests | pytest, httpx | Backend test coverage |

**Storage modes:** local mode uses ChromaDB and SQLite. Supabase mode uses the signed-in user's JWT for RLS-scoped cloud access; the backend never uses a service-role key. The cloud path has automated mocked tests, but it still needs real-provider integration testing before public launch.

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

### Latest validation

- Earlier local backend run: **41 tests passed**; Python compile check passed.
- Latest GitHub Actions run for commit `2b1a312`: backend tests/compile, frontend lint/build, and Docker image build all passed.
- Supabase signup/login was manually confirmed in the local browser by the developer.
- The pgvector migration was manually executed in Supabase SQL Editor and returned `Success. No rows returned`.

These checks validate the implemented pieces, not a complete cloud document workflow. They do not guarantee that all possible questions are answered correctly.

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
- Supabase JWT authentication is implemented for the document API, and local document operations check the authenticated owner. This is not yet a full production security review.
- Supabase tables have owner-scoped RLS policies; however, the application document pipeline does not yet use the cloud tables or Storage bucket.
- Rate limiting and production hardening are not complete.
- No production cloud deployment is included.
- Local inference does not automatically make an application secure. Do not expose the API publicly without adding authentication, access controls, network protections and operational safeguards.
- PostgreSQL/pgvector schema and vector-search RPC are provisioned, but cloud document ingestion/retrieval is not wired into the API.
- OCR and autonomous tool-using agents are not implemented.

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

The backend Docker image is defined in `Dockerfile`. Copy `.env.example` as a starting point for local configuration; do not commit real secrets. Uploaded PDFs, ChromaDB and SQLite paths can be configured for persistent-volume hosting. See [Deployment Guide](docs/DEPLOYMENT.md) for the Docker build/run commands and important security limitations. The API requires Supabase JWT authentication and checks local document ownership. However, cloud persistence, rate limiting, hardened session handling, backups, and hosted end-to-end tests are still incomplete; do not treat it as production-ready.
