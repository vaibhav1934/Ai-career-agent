# High-level design (draft)
Monorepo: apps/web (Next.js), apps/backend (FastAPI modular monolith), apps/desktop (Tauri/Python), packages/contracts (generated OpenAPI/event schemas), packages/api-client (generated TS), packages/ui only when shared. infrastructure/docker, deployments, scripts, tests, docs, .github/workflows. PostgreSQL owns durable data; Redis/Celery optional when background work is needed. LangGraph only for justified workflows; RAG/pgvector/Ollama deferred.
```mermaid
flowchart TD
 W[Web] --> B[FastAPI modules]
 B --> P[(PostgreSQL)]
 B --> Q[Redis queue when needed]
 Q --> C[Worker]
 D[Desktop agent] <-->|Authenticated API| B
 D --> V[OS credential vault]
 D --> A[Permitted portal adapter]
```
Modules own writes and expose application interfaces; no direct cross-module repository access. Public jobs separate from private candidate data. Approval binds draft hash, recipient, channel, answers and owner; edits revoke approval. Recheck at execution; reconcile unknown outcomes before retry. Desktop browser manager handles sessions; adapters understand forms; executor coordinates approved steps; recovery handles interruption. OpenAPI generated from backend models; CI checks drift. Deployment initially Compose; TLS and managed backups before production. See source for full inventory and unresolved decisions.

M01 toolchain and environment:
- Python 3.13 is managed by uv in a project `.venv`; global Python remains unchanged.
- JavaScript dependencies are managed by a pinned pnpm release in pnpm workspaces; no global pnpm installation is used.
- Python and JavaScript lockfiles are authoritative for repeatable setup.
- Docker services, beginning with PostgreSQL in F02, are containerized.
- F02 pins the official PostgreSQL 17.12 Alpine multi-platform image manifest by digest. The database is reachable only from the internal database network and is not published to the host.
- F02 application ports bind to loopback only. The web and backend share an application network; only the backend also joins the internal database network.
- F02 database persistence uses a named volume. Only PostgreSQL receives a health check; application HTTP health endpoints are deferred to F03.
- Local Compose hardening restricts all three service root filesystems and privileges; writable PostgreSQL data and ephemeral runtime paths are explicit. PostgreSQL's official entrypoint retains only its tested startup capabilities. Future production deployment controls require separate verification.
- M03 public ingestion has no dependency on private candidate profile repositories.
- M04 gap analysis consumes M02/M03 evidence and job data, then M05 consumes M04 output when producing a truthful draft.
- F05A review-bundle export uses an explicit allowlist, redaction and secret scanning.
