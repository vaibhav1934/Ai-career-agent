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

The separate Quality E2E Lifecycle Milestone 1 does not alter this foundation's F01-F06 criteria; its isolated coordinator [acceptance record](../../planning/TRACEABILITY.md#quality-e2e-lifecycle-milestone-1-acceptance) is maintained separately.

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

## F02 Compose and local configuration
F02 adds a PostgreSQL 17.12 service, a minimal FastAPI process scaffold and a minimal Next.js process scaffold. It does not add health routes, a database session, migrations, business logic or CI. PostgreSQL is pinned to the official multi-platform image digest in ADR-09. The DB uses a named volume at `/var/lib/postgresql/data`, an internal network shared with the backend, and a `pg_isready` health check. Web/backend host ports bind to loopback; PostgreSQL has no host port. The web and backend share an application network, and only the backend joins the DB network.

Compose requires `POSTGRES_DB`, `POSTGRES_USER` and `POSTGRES_PASSWORD` with fail-fast interpolation. `.env.example` contains only a replace-me local placeholder; actual local values belong in ignored `.env`. The backend receives DB connection settings for later use but does not connect to PostgreSQL in F02.

| ID | Measurable pass condition |
|---|---|
| TC-M01-F02-01 | `docker compose config --quiet` exits 0 with the example environment; omitting `POSTGRES_PASSWORD` exits nonzero and names that variable |
| TC-M01-F02-02 | `docker compose up --build -d` starts db, backend and web; `docker compose ps` shows db healthy and app containers running |
| TC-M01-F02-03 | `pg_isready` succeeds and `SHOW server_version_num` reports major version 17 |
| TC-M01-F02-04 | A SQL sentinel survives forced DB container recreation while the named volume is retained |
| TC-M01-F02-05 | `docker compose down` stops project containers without deleting the volume; the sentinel remains after restart |
| TC-M01-F02-06 | Rendered config shows only loopback app port bindings, no DB host port, the named volume and no deferred services |
| TC-M01-F02-07 | `.env`, `.venv`, `node_modules`, `.next` and log artifacts match ignore rules; `git diff --check` exits 0 |
| TC-M01-F02-08 | Actual commands/results are recorded in progress, traceability and handover before the F02 commit |

## F03 health and migrations
F03 integrates FastAPI with PostgreSQL through SQLAlchemy, adds validated database settings and session lifecycle helpers, initializes Alembic, and exposes database-independent liveness and bounded database readiness.

Migrations are explicit operations. Application startup must not upgrade or downgrade the schema.

| ID | Measurable pass condition |
|---|---|
| TC-M01-F03-01 | `GET /health/live` returns 200 `{"status":"ok"}` while PostgreSQL is unavailable |
| TC-M01-F03-02 | `GET /health/ready` returns 200 `{"status":"ok"}` when PostgreSQL accepts `SELECT 1` |
| TC-M01-F03-03 | `GET /health/ready` returns generic 503 `{"status":"unavailable"}` when PostgreSQL is unavailable, with no credential or stack-trace disclosure |
| TC-M01-F03-04 | Database connection and readiness execution use a three-second PostgreSQL connection timeout |
| TC-M01-F03-05 | Alembic upgrades an isolated clean database to the empty F03 baseline revision |
| TC-M01-F03-06 | Alembic downgrades the isolated database to base and adds no application/business tables |

## F04 OpenAPI contracts and TypeScript integration

F04 uses the FastAPI application as the API contract source of truth. Response models and documented status codes are declared on the existing health routes; a repository-controlled generator writes canonical OpenAPI JSON under `packages/contracts/`. TypeScript types are generated from that file into `packages/api-client/` and a small typed fetch client is reusable by the Next.js app. No business endpoints, database tables, or later-feature behavior are in scope.

| ID | Measurable pass condition |
|---|---|
| TC-M01-F04-01 | From a fresh checkout with locked dependencies, the documented generator emits canonical OpenAPI JSON from `app.openapi()` using synthetic, connection-free settings; a second generation has no diff |
| TC-M01-F04-02 | OpenAPI validation and backend tests confirm `/health/live` success, `/health/ready` success and generic 503 schemas, and actual responses retain their existing status codes and JSON bodies |
| TC-M01-F04-03 | TypeScript definitions are generated only from the checked-in OpenAPI document; the generated `paths` types include the health routes and the 200/503 responses, with no manually duplicated endpoint schema |
| TC-M01-F04-04 | The reusable API client is typed against generated `paths`, is consumed by the web app, and passes the strict frontend type check |
| TC-M01-F04-05 | Contract check commands compare generated OpenAPI and TypeScript output without rewriting files and exit nonzero for deliberately stale temporary outputs; regeneration restores a passing check |
| TC-M01-F04-06 | Compose config remains valid; an isolated project starts backend and web with the existing container restrictions, web smoke test succeeds, and the existing development PostgreSQL volume is untouched |
| TC-M01-F04-07 | Windows and Docker backend regression suites pass; the repository-controlled primary F03 readiness acceptance run retains its existing 20-cycle, 1,600-request, 3,750 ms threshold |
| TC-M01-F04-08 | The server-rendered homepage uses the shared typed client with a bounded native timeout; healthy, unavailable, refused/stopped, DNS, timeout, malformed and unexpected responses all return homepage HTTP 200 with a safe readiness status, and recovery restores `ok` |

## F05 CI and security automation

F05 adds GitHub Actions validation for the locked backend and frontend toolchains and existing OpenAPI drift checks. Backend integration/migration checks use an isolated PostgreSQL 17 service with synthetic credentials; they do not connect to or persist data in the developer Compose volume. Dependency auditing uses the existing `uv.lock` and `pnpm-lock.yaml`; secret scanning operates on the Git history change range and disables live credential verification so candidates are not sent to external credential providers. Workflows are least-privilege, bounded, cancellable, parallel where independent, and third-party actions are pinned to full commit SHAs. CI does not write or commit generated contract outputs. A successful workflow is not by itself evidence that branch protection enforces it.

| ID | Measurable pass condition |
|---|---|
| TC-M01-F05-01 | GitHub Actions runs on pushes to `main`/`feature/**` and pull requests targeting `main`; the backend, frontend/contracts and security jobs execute independently with bounded timeouts, concurrency cancellation and lockfile-keyed dependency caching |
| TC-M01-F05-02 | Backend CI installs with `uv sync --locked --all-groups`; Ruff lint and format checks, strict mypy and the complete backend pytest suite pass against isolated PostgreSQL using synthetic credentials |
| TC-M01-F05-03 | Backend CI runs Alembic `upgrade head` twice and `downgrade base` against the isolated CI database; no application migration is triggered by app startup |
| TC-M01-F05-04 | Frontend CI installs with `pnpm install --frozen-lockfile`; existing frontend typecheck, readiness integration test and production build pass |
| TC-M01-F05-05 | CI invokes `pnpm api:check`; current OpenAPI/TypeScript outputs pass, and the check's stale-output negative control fails without modifying generated files |
| TC-M01-F05-06 | Dependency audit jobs inspect all locked Python groups and workspace dependencies and fail on reported vulnerabilities at the documented audit threshold |
| TC-M01-F05-07 | A maintained secret scanner checks pushed/PR changes and fails on detected credentials; scanning does not attempt live verification or expose credential values in workflow logs |
| TC-M01-F05-08 | Every third-party GitHub Action reference is a full immutable commit SHA; workflow token permission is limited to `contents: read`, with no paid service, repository setting, or branch-protection change |
| TC-M01-F05-09 | Workflow syntax is validated, actual GitHub Actions run URLs and per-job results/durations are recorded, and reports distinguish CI execution from merge-enforcement configuration |

## F06 foundation verification and handover

F06 closes the M01 implementation work by reviewing the F01-F05 foundation against this LLD and its governing architecture, then validating reproducibility from an isolated clean checkout. It introduces no product behavior, business schema, infrastructure service or architectural redesign. Fix only confirmed defects within the foundation scope; record unresolved or unverified requirements as pending. The F06 handover must distinguish prior evidence, newly executed checks and owner/reviewer decisions. F06 implementation does not itself constitute independent M01 approval or closure.

| ID | Measurable pass condition |
|---|---|
| TC-M01-F06-01 | F05 owner approval, approved feature head, non-fast-forward merge commit, synchronized local/remote `main` and successful post-merge CI are verified and recorded without claiming a new independent review |
| TC-M01-F06-02 | F01-F05 source, tests, configuration and documentation are reviewed against their acceptance criteria; each suspected issue is recorded as confirmed, disproved or unresolved, and only confirmed in-scope defects are changed |
| TC-M01-F06-03 | A clean clone at the verified F05-closed baseline completes documented locked Python and JavaScript dependency setup with synthetic local configuration and no lockfile drift |
| TC-M01-F06-04 | In the clean clone, Compose config/startup succeeds with isolated project resources; PostgreSQL reports 17.x and healthy, backend live/ready and web readiness are verified, explicit migrations pass on an isolated database, and the pre-existing development volume is unchanged |
| TC-M01-F06-05 | Backend tests/quality checks, frontend type/build/readiness tests, OpenAPI/TypeScript drift check, migration lifecycle, outage/recovery checks, dependency/secret scans and hosted CI have actual recorded outcomes; no unrun check is reported as passed |
| TC-M01-F06-06 | Architecture review confirms the modular monolith, FastAPI/OpenAPI source of truth, generated TypeScript client, PostgreSQL/Compose setup and provider-independent foundation remain intact; future-feature boundaries and all residual risks are documented |
| TC-M01-F06-07 | The M01 foundation acceptance matrix maps every F01-F06 acceptance ID to feature, implementation location, associated test, actual evidence, status and limitations; product requirements R01-R13 remain pending unless separately implemented and verified |
| TC-M01-F06-08 | README, progress, backlog, traceability, test/review reports, known issues, implementation status, codebase map, project context, architecture decisions and API inventory reflect actual F06 evidence; final F06 changes are diff-checked and pushed on the dedicated feature branch without merging, claiming independent approval, or starting M02 |
