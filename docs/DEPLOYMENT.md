# Deployment Guide

## Current deployment status

**There is no live deployment yet.** This application currently targets a local Ollama process and local persistent storage. A cloud URL should not be advertised until the model endpoint, storage, CORS, frontend API URL and hosting services have been configured and tested.

## Why a one-click free deployment is not safe to promise

The backend currently hardcodes the Ollama endpoint as `http://localhost:11434`. In a cloud container, localhost refers to that container, not the developer's computer. The app also writes uploaded PDFs, ChromaDB data and SQLite conversation history to local paths. Many free hosting instances use ephemeral filesystems, so uploaded data can disappear after restarts or redeployments.

The frontend currently hardcodes the API URL as `http://localhost:8000`. The backend CORS allowlist is also restricted to localhost origins. These settings must be made environment-configurable before a public deployment can work correctly.

The configured Qwen 2.5 1.5B model needs an Ollama-compatible inference service reachable from the backend. A normal static frontend host does not provide that model runtime. Hosting Ollama alongside the API requires suitable compute/memory and persistent operational resources; a small free web-service tier should not be assumed to handle it.

## Required deployment changes

Before deploying, implement and verify:

1. Read the frontend API base URL from a build-time environment variable such as `VITE_API_BASE_URL`, retaining localhost as the development default.
2. Read the Ollama base URL from a server-side environment variable such as `OLLAMA_BASE_URL`; never expose it to the browser.
3. Configure CORS using an explicit environment-controlled list of allowed frontend origins.
4. Place uploads, ChromaDB persistence and SQLite data on durable storage. Confirm all three survive a service restart.
5. Add authentication and per-user document authorization before exposing document upload, chat or deletion publicly.
6. Configure request limits, HTTPS, logging, health checks and backup/restore procedures.
7. Provide a reachable Ollama-compatible model endpoint with the required model available, then test upload → extract → chunk → index → chat end to end.

## Suggested hosting topology

- **Frontend:** a static hosting service such as Vercel or Netlify.
- **Backend:** a persistent container service such as Render, Railway or another Docker-capable host.
- **Persistent data:** a mounted durable volume for uploaded PDFs, ChromaDB and SQLite, or migrate to managed storage/database services.
- **Model inference:** a separately hosted Ollama-compatible service with adequate resources, reachable privately by the backend.

This is an architectural suggestion, not a claim that any service has been provisioned or connected.

## Deployment verification checklist

- [ ] Frontend loads from its public HTTPS URL.
- [ ] Frontend can reach the backend API.
- [ ] CORS permits only the deployed frontend origin(s).
- [ ] Backend health endpoint returns healthy.
- [ ] Ollama model endpoint is reachable from the backend.
- [ ] PDF upload and extraction work.
- [ ] Chunking and ChromaDB indexing work.
- [ ] Chat returns a grounded answer and source information.
- [ ] Uploaded files, vector data and chat history survive a restart.
- [ ] Unauthorized users cannot access or delete another user's documents.
- [ ] Logs do not expose secrets or document contents unnecessarily.
- [ ] Backup and restore have been tested.

Do not call the deployment production-ready until the security and persistence items above are implemented and verified.
