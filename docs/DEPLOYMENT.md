# Deployment Guide

## Current status

The application is publicly hosted as a portfolio demo: frontend `https://documind-five-ochre.vercel.app/` and backend `https://documind-api-4e9r.onrender.com`. The public single-user workflow has been exercised successfully: signup/login, PDF upload, extraction, chunking/embedding, indexing, Gemini-backed grounded chat and retrieved source chunks. GitHub Actions CI passed for commit `5af249c`. Multi-user isolation, abuse protection and production security review are still outstanding; this is not production-ready.

Supabase signup/login and JWT verification are implemented. All `/api/documents` routes require a verified bearer token, and local document operations check the authenticated owner. Supabase migrations also define owner-scoped RLS policies and a private Storage bucket. The API now supports `DOCUMIND_DATA_BACKEND=local|supabase`. Supabase mode routes PDF storage, document metadata, chunks, conversations, embeddings and retrieval through Supabase/Gemini. Local mode remains the default. In the live project, a PDF was uploaded, indexed, and queried successfully using Gemini; the UI showed retrieved source chunks and answered an unanswerable salary question by stating that the document did not contain the information. This verifies the primary single-user cloud path, not multi-user isolation, load, abuse resistance, backup/restore, or production security. Treat the hosted version as a portfolio demonstration and do not upload sensitive documents.

## Configuration

Copy `.env.example` to `.env` for local development and adjust values for the environment. Never commit real credentials or private service URLs.

- `VITE_API_BASE_URL`: frontend build-time backend origin.
- `APP_DOCUMENT_DIR`: uploaded PDFs, extracted text, chunks and metadata.
- `CHROMA_PERSIST_DIR`: ChromaDB persistent data.
- `CONVERSATION_DB_PATH`: SQLite conversation database.
- `CORS_ALLOWED_ORIGINS`: comma-separated exact frontend origins.
- `OLLAMA_BASE_URL`: backend-reachable Ollama endpoint.
- `OLLAMA_MODEL`: model name available on that endpoint.
- `MAX_FILE_SIZE_MB`: upload limit in MiB.
- `LOG_LEVEL`: backend log level.
- `SUPABASE_URL`: project URL used by the backend JWT verifier and cloud data client.
- `SUPABASE_PUBLISHABLE_KEY`: Supabase publishable/anon key used with the user's JWT (never service_role).
- `GEMINI_API_KEY`: server-side Gemini API key for embeddings and answer generation.
- `GEMINI_EMBEDDING_MODEL`: embedding model; expected to return 768 dimensions.
- `GEMINI_GENERATION_MODEL`: cloud answer-generation model.
- `DOCUMIND_DATA_BACKEND`: `local` (default) or `supabase`.

The Docker image stores all user data under `/app/data`. Mount a durable volume at that exact path. If the service filesystem is ephemeral, uploaded files, vectors and chat history can be lost on restart or redeploy.

## Cloud deployment configuration

A Render Blueprint is provided in `render.yaml`. It selects the Supabase backend and installs the lightweight `requirements-cloud.txt` runtime rather than the local ChromaDB/Ollama stack. In Render, create a new Blueprint from this repository and enter the requested secret values in the dashboard; never commit them.

Set `CORS_ALLOWED_ORIGINS` to the exact deployed Vercel HTTPS origin after the frontend project has been created. Set `VITE_API_BASE_URL` in Vercel to the Render service HTTPS origin, `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` to the Supabase project URL and publishable/anon key, and `VITE_DOCUMIND_MODE=supabase`. Set the backend `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `GEMINI_API_KEY`, and `DOCUMIND_DATA_BACKEND=supabase` in Render.

Render's free web service may sleep when idle; its filesystem is ephemeral, but cloud mode stores PDFs and application data in Supabase. Gemini free-tier access and quotas depend on Google's current project eligibility and can change; do not enable billing if maintaining a zero-cost setup is required.

## Build the backend image

```powershell
docker build -t documind-api .
```

Run it only on a trusted local network until authentication is added. The backend container must be able to reach the Ollama service; `localhost` inside a container refers to that same container, not the developer's computer.

Example local Docker run when Ollama is running on the Windows host:

```powershell
docker run --rm -p 8000:8000 `
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 `
  -e CORS_ALLOWED_ORIGINS=http://localhost:5173 `
  -v documind-data:/app/data `
  documind-api
```

The named Docker volume persists backend data between container replacements. The Ollama endpoint must be reachable from Docker Desktop and the configured model must already be available there.

## Frontend build

Build the frontend with its backend URL supplied at build time:

```powershell
Set-Location frontend
$env:VITE_API_BASE_URL = "http://localhost:8000"
npm run build
```

For a hosted frontend, use the backend's HTTPS origin as `VITE_API_BASE_URL` and add the frontend's exact HTTPS origin to `CORS_ALLOWED_ORIGINS`.

## Remaining public deployment blockers

Implemented: Supabase email/password authentication in the frontend; FastAPI bearer-token verification against Supabase JWKS; authentication required on all document API routes; local document ownership checks; Supabase schema migrations with RLS, a private Storage bucket, and a pgvector similarity-search RPC.

Still required before considering broader/public production use:

1. Complete two-user isolation tests against the actual Supabase project (single-user upload, indexing and chat have passed).
2. Replace browser-managed access tokens with a reviewed session strategy and address XSS/session risks.
3. Add rate limits, abuse protection, HTTPS, restrictive production CORS and secure backend secrets.
4. Configure hosting, monitoring, backups and tested restore.
5. Add operational safeguards for Gemini quota exhaustion, transient provider errors and large PDF processing.

A UUID document ID is not an authorization mechanism. CORS is also not authentication; it does not stop direct API requests from scripts or other servers.

## Suggested hosting topology

- Frontend: static hosting such as Vercel or Netlify.
- Backend: a container host with a durable mounted volume.
- Model inference: a separately hosted, private Ollama-compatible endpoint with enough memory/compute.
- Data: durable storage for PDFs, ChromaDB and SQLite, or a deliberate migration to managed storage/database services.

The Supabase project is provisioned and migrations 001 and 002 have been applied. Render and Vercel hosting are live; Render Free may sleep when idle.

## Deployment verification checklist

- [x] Public frontend loads over HTTPS.
- [x] Frontend reaches the backend.
- [x] CORS is configured for the deployed frontend origin.
- [x] Supabase JWT authentication is implemented for document API routes.
- [x] Local document owner checks are implemented.
- [x] Cloud document, vector and conversation API paths are implemented.
- [x] Single-user cloud upload, indexing, vector retrieval and conversation verified against live Supabase + Gemini.
- [ ] Cloud document, vector and conversation access is verified against the live Supabase project with multiple users.
- [x] Backend health endpoint returns healthy.
- [x] Gemini embedding and generation endpoints are reachable from the backend.
- [x] Single-user upload, extraction, chunking, indexing and chat work end to end.
- [x] PDFs, vectors and chat history are stored in Supabase cloud persistence.
- [ ] Persistence across a deliberate service restart/redeploy has been independently verified.
- [ ] Backup and restore have been tested.
- [ ] Logs do not expose secrets or unnecessary document contents.

Do not describe this as production-ready until the security and persistence checks are complete.
