# Known Limitations and Roadmap

This document separates current implementation from possible future improvements. Roadmap items are not implemented features.

## Current limitations

- OCR is not available for scanned/image-only PDFs.
- Text extraction can be affected by PDF encoding, columns, tables and layout.
- A small local language model can still produce inaccurate or incomplete answers.
- Retrieval can miss relevant content or return weakly related chunks.
- Prompt constraints and deterministic checks reduce selected errors but cannot eliminate hallucinations.
- Supabase JWT authentication protects the document API; local document ownership checks are implemented.
- Supabase schema migrations provide owner-scoped RLS, a private Storage bucket and a pgvector search RPC. The API is not yet wired to use those cloud resources.
- Rate limiting, production session hardening and operational controls are not implemented.
- Production deployment, monitoring, backups and hardening are not included.
- The active application pipeline still uses ChromaDB and SQLite. Supabase PostgreSQL/pgvector schema is provisioned, but cloud persistence/retrieval integration remains future work.
- The current LangGraph flow is conditional RAG, not an autonomous tool-using agent.

## Suggested next steps

### Reliability
- Add evaluation questions with expected answers and source passages.
- Measure retrieval precision/recall and answer faithfulness.
- Add tests for malformed PDFs, empty documents, extraction edge cases and model timeouts.
- Improve document metadata and chunk-level source/page references.

### Document support
- Add optional OCR for scanned PDFs.
- Improve extraction for multi-column layouts and tables.
- Add configurable chunking and retrieval settings.

### Security and operations
- Complete the Supabase Storage/PostgreSQL integration and verify per-user isolation end to end.
- Review browser token/session handling and add rate limiting, monitoring, backups and production hardening.
- Add request size/rate limits and safe file handling.
- Add structured logging, monitoring, backups and deployment configuration.

### Scale and architecture
- Evaluate PostgreSQL with pgvector if relational metadata and vector search need to share a database.
- Add background jobs for large document ingestion.
- Evaluate reranking and hybrid retrieval against a measured test set.

### Advanced AI
- Add tool calling only when a concrete use case requires it.
- If adding agentic workflows, define allowed tools, state transitions, limits and tests explicitly.
- Do not label the current project Agentic AI until those capabilities are actually implemented.

## Before calling this production-ready

At minimum, implement and test authentication, document-level authorization, tenant isolation, safe file handling, rate limiting, operational monitoring, backups, deployment security and a representative RAG evaluation suite.
