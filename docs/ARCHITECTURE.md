# Architecture and Data Flow

## System overview

The application is a local document-question-answering system. It has a React/Vite browser client, a FastAPI backend, a ChromaDB retrieval index, SQLite conversation persistence, and an Ollama-hosted language model.

## Main components

| Component | Responsibility |
|---|---|
| React + Vite | Upload documents, display document state and chat responses |
| FastAPI | HTTP API, request validation and orchestration |
| Document service | Extract PDF text using pypdf |
| Chunking service | Split text into overlapping passages |
| Vector service | Persist and retrieve document chunks in ChromaDB |
| LangGraph RAG service | Retrieve context and conditionally generate or abstain |
| LangChain | Prompt construction and chat-model integration |
| Ollama | Local Qwen 2.5 1.5B inference |
| Conversation service | Persist chat turns/history in SQLite |

## Ingestion flow

1. Browser sends a PDF to the upload endpoint.
2. API validates the upload and creates a document record.
3. PDF extraction reads text using pypdf.
4. Chunking divides text into smaller overlapping sections.
5. Vector service indexes the chunks in ChromaDB.
6. The document becomes available for retrieval-based questions.

## Question-answering flow

1. Browser submits a question for a document.
2. The API calls the LangGraph-backed RAG service.
3. Retrieval searches the indexed chunks using the vector service's semantic and additional relevance signals.
4. Conditional routing checks whether relevant context was retrieved.
5. If context exists, LangChain formats the prompt and invokes the local Ollama model.
6. If context is missing, the workflow returns an insufficient-context response instead of generating an unsupported answer.
7. The API returns the answer and source information.
8. Conversation service persists the turn.

## Workflow diagram

```mermaid
flowchart TD
    A[Question] --> B[Retrieve document chunks]
    B --> C{Relevant context?}
    C -->|Yes| D[Build grounded prompt]
    D --> E[Ollama Qwen model]
    E --> F[Answer with source information]
    C -->|No| G[Insufficient-context response]
    F --> H[Persist conversation turn]
    G --> H
    H --> I[Return API response]
```

## Why these technologies?

- **FastAPI:** type-friendly Python API framework with automatic OpenAPI documentation.
- **ChromaDB:** local persistent vector storage suited to a self-contained RAG prototype.
- **Ollama:** local model runtime, avoiding dependence on a paid hosted inference API for this setup.
- **LangChain:** reusable model and prompt integration.
- **LangGraph:** explicit stateful graph and conditional routing, rather than hiding control flow in one large function.
- **SQLite:** simple local persistence for chat history.

## Important scope boundaries

This is a conditional RAG workflow, not a fully autonomous agent. It does not currently implement multi-agent collaboration, PostgreSQL/pgvector, OCR, authentication, tenant isolation, or production deployment. Do not infer these capabilities from the architecture diagram.
