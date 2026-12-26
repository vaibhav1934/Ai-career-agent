# Architecture Decisions

- Modular monolith.
- uv-managed Python 3.13.
- pnpm workspaces with pinned pnpm 12.31.0.
- Node.js 24.19.0.
- PostgreSQL 17.12 Alpine, pinned by official image manifest digest for M01-F02.
- PostgreSQL is internal to the backend network, unexposed to the host, and persists through a named volume.
- Backend and web ports bind to loopback only.
- OpenAPI-generated TypeScript client for later implementation.
- Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform deferred.
