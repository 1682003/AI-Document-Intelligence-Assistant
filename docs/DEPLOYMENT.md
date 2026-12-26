# Deployment Guide

## Current status

The repository now includes a configurable backend Docker image and environment-driven service URLs and data paths. **The application is not yet publicly deployed and is not safe to expose as a multi-user public service.**

The current API has no authentication or per-user document authorization. Anyone who can reach it can list, upload, query and delete documents. Do not deploy this API to a public internet endpoint until access control is implemented and tested.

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

## Public deployment blockers

Before exposing the service publicly, implement and verify:

1. Authentication (for example, secure session or JWT authentication).
2. Authorization that checks document ownership on every list, read, chat, index and delete request.
3. Isolation of each user's vectors, files and conversation records.
4. Request rate limits and abuse protection.
5. HTTPS, secure secrets management and restrictive CORS.
6. Durable storage and tested backup/restore.
7. A private, reachable Ollama-compatible inference endpoint with the configured model.
8. End-to-end tests on the actual hosted services.

A UUID document ID is not an authorization mechanism. CORS is also not authentication; it does not stop direct API requests from scripts or other servers.

## Suggested hosting topology

- Frontend: static hosting such as Vercel or Netlify.
- Backend: a container host with a durable mounted volume.
- Model inference: a separately hosted, private Ollama-compatible endpoint with enough memory/compute.
- Data: durable storage for PDFs, ChromaDB and SQLite, or a deliberate migration to managed storage/database services.

This is an architectural suggestion only. No hosting account, domain, paid model endpoint or cloud resource has been provisioned by this repository change.

## Deployment verification checklist

- [ ] Public frontend loads over HTTPS.
- [ ] Frontend reaches the backend.
- [ ] CORS permits only the deployed frontend origin(s).
- [ ] Authentication and per-user document authorization are implemented.
- [ ] Users cannot access or delete other users' documents.
- [ ] Backend health endpoint returns healthy.
- [ ] Model endpoint is reachable from the backend.
- [ ] Upload, extraction, chunking, indexing and chat work end to end.
- [ ] PDFs, vectors and chat history survive service restarts.
- [ ] Backup and restore have been tested.
- [ ] Logs do not expose secrets or unnecessary document contents.

Do not describe this as production-ready until the security and persistence checks are complete.
