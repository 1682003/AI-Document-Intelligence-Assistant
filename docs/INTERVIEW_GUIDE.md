# Interview Preparation Guide

This guide describes the implementation that exists in this repository. Keep explanations aligned with the code; do not claim features listed under future work.

## 60-second project explanation

"I built a local AI Document Intelligence Assistant. Users upload PDFs through a React interface backed by FastAPI. The backend extracts text with pypdf, splits it into overlapping chunks, and stores searchable representations in ChromaDB. When a user asks a question, the retrieval service finds relevant chunks. A LangGraph conditional workflow sends retrieved context to a LangChain-integrated Qwen model running locally through Ollama, or returns an insufficient-context response when retrieval finds nothing useful. Chat turns are persisted in SQLite. I added Supabase email/password authentication, FastAPI JWT verification, local document ownership checks, Supabase RLS/pgvector migrations, automated backend tests and frontend lint/build checks. The current PDF/vector/chat pipeline still runs on local storage; cloud persistence is a next step."

## Explain the RAG pipeline

**RAG** means Retrieval-Augmented Generation. Instead of asking the model to answer only from its pretrained knowledge, the application retrieves relevant passages from the user's document and supplies those passages as context.

Typical pipeline:
1. Extract text from the PDF.
2. Split text into overlapping chunks.
3. Convert chunks into searchable vector representations and index them.
4. Embed/search the user's question.
5. Retrieve relevant chunks.
6. Put the chunks into the model prompt.
7. Generate an answer grounded in the supplied context, or abstain when context is insufficient.

## Common interview questions

### Why use chunking?

A complete PDF may be too large to pass to a model as one prompt. Chunking creates smaller searchable units. Overlap helps retain context across chunk boundaries. Chunk size is a trade-off: very small chunks can lose context; very large chunks can reduce retrieval precision and consume more prompt tokens.

### What is an embedding?

An embedding is a numerical representation of text that allows semantically related text to be compared. Similarity search can retrieve passages that are conceptually related even when they do not share the exact same words.

### What is a vector database?

A vector database stores vector representations and supports similarity search. This project uses ChromaDB to persist and retrieve document chunks locally.

### Why use RAG instead of fine-tuning?

RAG is a practical fit when answers must come from changing or private documents. The document can be re-indexed without retraining model weights. Fine-tuning changes model behaviour/weights and is not a substitute for a document retrieval layer.

### What does LangChain do here?

LangChain supplies reusable prompt and chat-model integration. It does not automatically build the entire RAG system; retrieval, chunking, persistence and application logic still need to be implemented.

### What does LangGraph do here?

LangGraph represents the question-answering process as nodes and conditional transitions. The current workflow retrieves first, then routes to answer generation when context exists or to an insufficient-context response otherwise.

### What security work has been implemented?

The frontend supports Supabase email/password signup and login. FastAPI verifies Supabase JWTs using the project's JWKS endpoint, and all document API routes require a bearer token. Local document operations check the owner ID stored in document metadata. Supabase migrations define owner-scoped RLS policies, a private PDF bucket and a pgvector similarity-search RPC. Important limitation: the running document pipeline still uses local files, ChromaDB and SQLite; it is not yet using Supabase Storage/PostgreSQL for actual document data.

### Is this an Agentic AI project?

Not in its current form. It is a retrieval-first conditional RAG workflow. It does not demonstrate autonomous tool selection or a multi-agent system.

### Why Ollama?

Ollama runs the configured model locally. This avoids requiring a paid hosted model API for the current development setup. Local inference still consumes machine resources and model quality is constrained by the selected model and hardware.

### Why SQLite?

SQLite is a lightweight embedded database appropriate for local conversation persistence. A multi-user production deployment would need a more deliberate database, access-control and operational design.

### How do you reduce hallucinations?

The application supplies retrieved context, instructs the model to stay within that context, provides an insufficient-context path, and includes a deterministic guard for a specific professional-experience question type. These measures reduce some failure modes; they do not guarantee factual correctness for every question.

### What are the main limitations?

- No OCR for scanned PDFs.
- PDF layout/encoding can affect extraction.
- Small local model may answer incorrectly.
- Supabase JWT authentication and local document ownership checks are implemented; production session hardening and rate limiting remain.
- Supabase RLS/pgvector schema is provisioned, but cloud document persistence and retrieval are not wired into the API.
- No production deployment or hardening.

## Be ready to discuss trade-offs

| Decision | Benefit | Trade-off |
|---|---|---|
| Local Ollama model | Local inference and no hosted API bill | Model quality and speed depend on hardware |
| ChromaDB | Easy local vector persistence | Not a complete production data architecture |
| SQLite | Simple local chat persistence | Limited fit for concurrent multi-user production systems |
| Overlapping chunks | Preserves nearby context | Increases index size and duplicate retrieval risk |
| Conditional abstention | Avoids generating when retrieval returns no useful context | Retrieval can miss relevant passages, causing false abstentions |

## Honest resume wording

**AI Document Intelligence Assistant | Python, FastAPI, React, Supabase, PostgreSQL/pgvector, ChromaDB, LangChain, LangGraph, Ollama**
- Built a PDF question-answering application using FastAPI, React, ChromaDB, LangChain, LangGraph and a locally hosted Qwen model; implemented PDF extraction, overlapping chunking, hybrid retrieval and context-aware answer/abstention.
- Integrated Supabase email/password authentication with FastAPI JWT verification using JWKS; protected document endpoints and enforced local document-owner checks.
- Designed and applied PostgreSQL schema migrations with row-level security, a private Supabase Storage bucket, 768-dimensional pgvector embeddings and a cosine-similarity search RPC.
- Added automated backend security/API tests and GitHub Actions CI for backend tests, frontend lint/build and Docker image build.

**Be precise in interviews:** Supabase auth and database schema/search RPC are implemented, but the active PDF/vector/chat pipeline still uses local files, ChromaDB and SQLite. Do not claim cloud file storage or cloud RAG is complete yet.

Only use these bullets if you can explain each part and the corresponding code during an interview.
