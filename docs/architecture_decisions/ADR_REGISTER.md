# Proposed ADRs (not approved)
| ID | Decision | Rationale / alternative | Validation |
|---|---|---|---|
| ADR-01 | Modular monolith | Simpler operations than microservices | Enforce module boundaries |
| ADR-02 | OpenAPI generated client | Avoid duplicate schemas | Generation and drift check |
| ADR-03 | PostgreSQL + Alembic | Durable relational state | Fresh DB migration test |
| ADR-04 | Local browser and vault | Keep portal secrets local | Mock form and OS prototype |
| ADR-05 | Exact-version approval | Prevent unapproved sends | Edit/revoke/race tests |
| ADR-06 | Defer queues/RAG until needed | Reduce initial complexity | Revisit at feature design |
| ADR-07 | Identity/hosting/data retention | Undecided | Owner approval before affected feature |
Record context, alternatives, consequences, status and approval for each ADR.

## ADR-08 — M01 toolchain and environment isolation
Status: approved for M01-F01 implementation.

- Use uv-managed Python 3.13.15 and a project `.venv`; do not modify global Python.
- Use Node.js 24.19.0 and a pinned pnpm release through project tooling; do not install pnpm globally.
- Use `uv.lock` and `pnpm-lock.yaml`.
- Use project-specific environment variables.
- Use containerized PostgreSQL and future infrastructure services.
- Defer Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform.

Consequences: setup is repeatable but Docker and the exact package lock are still environment-dependent. Validation requires actual installed and resolved tool evidence.
