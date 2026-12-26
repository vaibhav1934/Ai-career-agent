# M01 Engineering foundation — draft implementation specification
Scope: reproducible local development and CI, no business features. Dependencies: Git, Docker, supported Python/Node versions (record chosen versions and lockfiles).
## Files
apps/backend/src/main.py (app factory, health routes), core/config.py (validated settings), core/database.py (session factory), core/logging.py (redaction/correlation), migrations/ (Alembic), tests/; apps/web/ (minimal page and typed client); packages/contracts/ (generated OpenAPI); packages/api-client/; infrastructure/docker/; compose.yaml; .env.example; .gitignore; .github/workflows/ci.yml; scripts/; docs/handover/.
## Interfaces
GET /health/live -> 200 {"status":"ok"}; GET /health/ready -> 200 when DB reachable, otherwise 503 with generic status. No credentials or stack traces. Generate OpenAPI and TS client deterministically; CI detects drift. No business tables yet; initialize Alembic and test upgrade on clean DB.
## Execution
Compose starts PostgreSQL, backend and web; readiness gates dependencies. Settings fail fast for missing required values; local defaults only for non-secret dev settings. Structured logs include request ID, status and duration, not request bodies. CI runs lint, type checks, unit/integration tests, migration and contract checks, dependency/secret scan. Pin tool versions; document Windows and Linux setup.
## Tasks and acceptance
F01 scaffold and lock dependencies: fresh clone installs. F02 Compose/config: documented startup succeeds. F03 health and migrations: live works, ready fails safely when DB down, clean migration succeeds. F04 contracts/client: deterministic generation and frontend smoke test. F05 CI/security: checks run, failures block merge where configured. F06 handover: report includes actual results, changed files and baseline commit.
## Non-goals
No auth implementation, RAG, scraping, desktop production build, Kubernetes or real credentials. No requirement to start Redis until needed. Definition of done: all applicable checks pass, reviewer sees evidence, owner accepts. Repository and environment not yet inspected.

## Approved F01 baseline
- Runtime baseline: uv-managed Python 3.13.15, project `.venv`, Node.js 24.19.0, pinned pnpm 12.31.0.
- Repository baseline: local Git repository only; no remote or push.
- Project lockfiles: `uv.lock` and `pnpm-lock.yaml`.
- F01 creates repository/toolchain metadata and documentation only; it does not create application routes, database migrations or Docker services.

## F01 acceptance
| ID | Measurable pass condition |
|---|---|
| TC-M01-F01-01 | `git rev-parse --is-inside-work-tree` prints `true` and no remote exists |
| TC-M01-F01-02 | `.python-version` resolves to exactly `3.13` and `.venv` uses CPython 3.13.x |
| TC-M01-F01-03 | `uv lock --check` succeeds and `uv.lock` is present |
| TC-M01-F01-04 | pnpm is invoked at the pinned version without global installation and `pnpm-lock.yaml` is present |
| TC-M01-F01-05 | workspace metadata is valid and no Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes or Terraform dependency is included |
| TC-M01-F01-06 | no Docker service is started and no application source is added |
