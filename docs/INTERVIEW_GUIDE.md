# Interview Preparation Guide

This guide describes the implementation that exists in this repository. Keep explanations aligned with the code; do not claim features listed under future work.

## 60-second project explanation

"I built a local AI Document Intelligence Assistant. Users upload PDFs through a React interface backed by FastAPI. The backend extracts text with pypdf, splits it into overlapping chunks, and stores searchable representations in ChromaDB. When a user asks a question, the retrieval service finds relevant chunks. A LangGraph conditional workflow sends retrieved context to a LangChain-integrated Qwen model running locally through Ollama, or returns an insufficient-context response when retrieval finds nothing useful. Chat turns are persisted in SQLite. I also added automated backend tests and frontend lint/build checks."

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
- No authentication or role-based access control.
- No tenant isolation or rate limiting.
- No production deployment or hardening.
- No PostgreSQL/pgvector implementation.

## Be ready to discuss trade-offs

| Decision | Benefit | Trade-off |
|---|---|---|
| Local Ollama model | Local inference and no hosted API bill | Model quality and speed depend on hardware |
| ChromaDB | Easy local vector persistence | Not a complete production data architecture |
| SQLite | Simple local chat persistence | Limited fit for concurrent multi-user production systems |
| Overlapping chunks | Preserves nearby context | Increases index size and duplicate retrieval risk |
| Conditional abstention | Avoids generating when retrieval returns no useful context | Retrieval can miss relevant passages, causing false abstentions |

## Honest resume wording

**AI Document Intelligence Assistant | Python, FastAPI, React, ChromaDB, LangChain, LangGraph, Ollama**
- Built a local PDF question-answering application using a retrieval-augmented generation pipeline with ChromaDB and a locally hosted Qwen model.
- Implemented PDF text extraction, overlapping chunking, semantic retrieval and source-grounded responses through FastAPI services.
- Orchestrated retrieval and conditional answer/abstention paths with LangGraph; persisted conversation history using SQLite.
- Added backend automated tests and validated frontend linting and production builds.

Only use these bullets if you can explain each part and the corresponding code during an interview.
