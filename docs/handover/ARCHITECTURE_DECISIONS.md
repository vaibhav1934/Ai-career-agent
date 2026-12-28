# Architecture Decisions

- Modular monolith.
- uv-managed Python 3.13.
- pnpm workspaces with pinned pnpm 12.31.0.
- Node.js 24.19.0.
- PostgreSQL 17.12 Alpine, pinned by official image manifest digest for M01-F02.
- PostgreSQL is internal to the backend network, unexposed to the host, and persists through a named volume.
- Backend and web ports bind to loopback only.
- FastAPI owns OpenAPI schemas; `openapi-typescript` generates client types, and `openapi-fetch` provides the reusable typed client in `packages/api-client/`. Generated files are checked for drift. These tooling choices add no AI-provider dependency and do not alter the approved service architecture.
- Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform deferred.

## F06 verification note

F06 reviewed and validated the existing decisions without changing them; no new architecture decision or runtime dependency was introduced. Current checks used the isolated clean-clone baseline recorded in TEST_REPORT. Production hosting/database design and provider integrations remain outside the approved M01 scope.
