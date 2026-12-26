# Supabase cloud vector retrieval setup

## Current state

The local application continues to use ChromaDB, local PDF files, SQLite conversation history, and Ollama. Supabase Auth is currently used for sign-in and the API verifies Supabase access tokens.

The cloud database schema from `001_initial_schema.sql` is already installed in the project's Supabase database. This guide describes the next database-side step; it does not claim that the application has switched document storage or retrieval to Supabase yet.

## Apply migration 002

1. Open the Supabase project.
2. Open **SQL Editor** and create a new query.
3. Copy the complete contents of `supabase/migrations/002_match_document_chunks.sql`.
4. Run it once.
5. Confirm Supabase reports success.

This migration adds a cosine HNSW index and a `match_document_chunks` RPC. The function uses `SECURITY INVOKER`, filters by the signed-in user's UUID, and remains subject to the existing row-level security policies. It grants execution to the `authenticated` role, not `anon`.

## Important limitations

- Do not put the Supabase `service_role` key in the React frontend or commit it to Git.
- The current document upload, extraction, chunking, indexing, search, and chat routes still use local disk, ChromaDB, and SQLite.
- The RPC expects embeddings with exactly 768 dimensions. A future cloud embedding integration must use the same dimension.
- Do not upload confidential PDFs to an external embedding or language-model provider unless you have reviewed its data handling terms and explicitly chosen that provider.
- Render's free filesystem is ephemeral. A cloud deployment must use private Supabase Storage and PostgreSQL before it can safely claim persistent document storage.
