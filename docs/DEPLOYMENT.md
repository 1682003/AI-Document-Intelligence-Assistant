# Deployment Guide

## Current status

The repository now includes a configurable backend Docker image and environment-driven service URLs and data paths. **The application is not yet publicly deployed and is not safe to expose as a multi-user public service.**

Supabase signup/login and JWT verification are implemented. All `/api/documents` routes require a verified bearer token, and local document operations check the authenticated owner. Supabase migrations also define owner-scoped RLS policies and a private Storage bucket. However, the running API still stores PDFs, vectors and conversations locally; cloud persistence is not wired in. Do not treat this as production-ready or deploy it publicly yet.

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
- `SUPABASE_URL`: project URL used by the backend JWT verifier.

The Docker image stores all user data under `/app/data`. Mount a durable volume at that exact path. If the service filesystem is ephemeral, uploaded files, vectors and chat history can be lost on restart or redeploy.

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

Still required before public deployment:

1. Wire PDF uploads/downloads/deletes to the private Supabase Storage bucket.
2. Persist document metadata, chunks, embeddings, sessions and messages in Supabase PostgreSQL; enforce ownership on every query.
3. Implement and test a cloud embedding provider and call the pgvector RPC from the application.
4. Replace browser-managed access tokens with a reviewed session strategy and address XSS/session risks.
5. Add rate limits, abuse protection, HTTPS, restrictive production CORS and secure backend secrets.
6. Configure durable hosting, monitoring, backups and tested restore.
7. Complete end-to-end tests against the actual Supabase and hosting services.

A UUID document ID is not an authorization mechanism. CORS is also not authentication; it does not stop direct API requests from scripts or other servers.

## Suggested hosting topology

- Frontend: static hosting such as Vercel or Netlify.
- Backend: a container host with a durable mounted volume.
- Model inference: a separately hosted, private Ollama-compatible endpoint with enough memory/compute.
- Data: durable storage for PDFs, ChromaDB and SQLite, or a deliberate migration to managed storage/database services.

The user has provisioned a Supabase project and applied migrations 001 and 002. No public frontend/backend deployment has been completed.

## Deployment verification checklist

- [ ] Public frontend loads over HTTPS.
- [ ] Frontend reaches the backend.
- [ ] CORS permits only the deployed frontend origin(s).
- [x] Supabase JWT authentication is implemented for document API routes.
- [x] Local document owner checks are implemented.
- [ ] Cloud document, vector and conversation access is wired to Supabase and tested with multiple users.
- [ ] Backend health endpoint returns healthy.
- [ ] Model endpoint is reachable from the backend.
- [ ] Upload, extraction, chunking, indexing and chat work end to end.
- [ ] PDFs, vectors and chat history are stored in cloud persistence and survive service restarts.
- [ ] Backup and restore have been tested.
- [ ] Logs do not expose secrets or unnecessary document contents.

Do not describe this as production-ready until the security and persistence checks are complete.
