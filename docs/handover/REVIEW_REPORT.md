# M01-F01 Review Report

Task / requirement IDs: M01-F01; R14 foundation/extensibility
Branch / base / head commit: `main`; no pre-existing base commit; baseline commit `0d29f0b0630e6577b4cf5d2fe61df5f9a756fc68`; evidence commit `ad4f3bd91e57b1e014a9cf9320a5ce9d355c3c70`; latest commit before this verification `60635113cc01daf0c7e9ea624d8a66a22f3bfd37`
Files and diff: F01 contents are recorded in the baseline and evidence commits; this final verification updates the handover, progress and F01 traceability records.
Implementation and design changes:
- uv-managed Python 3.13.15 and project `.venv`
- pinned pnpm 12.31.0 workspace
- Python and pnpm lockfiles
- mandatory environment-isolation policy
- architecture, backlog and traceability updates
- F01 handover documentation
Test commands and actual results: see `docs/handover/TEST_REPORT.md`; final verification passed for required files, both lockfiles, local ignore rules and Docker daemon connectivity.
Security/privacy:
- no secrets or real personal data
- project-local environment files
- a disposable `hello-world` smoke-test container was run; no project service was started
Deviations / known issues:
- no remote was configured
- no application code or infrastructure service was implemented
Remaining work: none for F01; the owner accepted the report before authorizing F02. F01 acceptance cases TC-M01-F01-01 through TC-M01-F01-06 are recorded as passed.
Reviewer decision: owner accepted F01 report before F02.

## M01-F02 Implementation Report

Task / requirements: M01-F02; F02 acceptance IDs TC-M01-F02-01 through TC-M01-F02-08.
Status: implementation and runtime verification complete; independent review pending.
Implementation commit: `9bb9fa1a2a1f51718a5769a7c3477273508a1546` on local `main`; no remote configured.

Architecture:
- Official `postgres:17.12-alpine` pinned to manifest digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`.
- Named PostgreSQL data volume at `/var/lib/postgresql/data`; internal database network shared only with backend.
- Backend and web ports bind to `127.0.0.1`; no host-published PostgreSQL port.
- PostgreSQL `pg_isready` health gating; F02 app scaffolds have no health routes. Health endpoints, database session wiring and migrations are F03.
- No deferred infrastructure or business logic introduced.

Verification: all eight F02 acceptance tests passed. Detailed commands and results are in `docs/handover/TEST_REPORT.md` and `planning/TRACEABILITY.md`.

Security/privacy:
- No real credentials or `.env` file were created or committed; container validation used only `.env.example` placeholder values.
- Test-only SQL sentinel was removed. Named volume remains intentionally.
- Containers were stopped with `docker compose down` (never `down -v`).

Changed files: `compose.yaml`, `.dockerignore`, `.env.example`, `.gitignore`, `README.md`, backend Dockerfile/bootstrap, Next.js Dockerfile/scaffold, `pnpm-lock.yaml`, architecture/LLD/backlog/traceability and handover documents.

Remaining work: independent review and owner approval before F03. No F03 code is included.

## M01-F02 Owner Approval

Approved by the owner on 27 December 2026 based on the independent review report and all eight passing acceptance tests.

Deferred issue: F02-LOW-01 container security hardening. It remains unimplemented and must be addressed and tested before production deployment.

## M01-F03 Implementation Report

Status: implemented and tested; independent review pending; owner approval for F03 not yet granted.

Implementation:
- Validated Pydantic settings for database host, port, name, user and password.
- SQLAlchemy engine factory with a fixed three-second connection timeout and PostgreSQL statement timeout.
- Session factory and generator lifecycle helper.
- FastAPI live and ready endpoints.
- Empty Alembic baseline revision `0c7a2f6b1d4e`.
- Alembic migration files included in the backend container; startup performs no migration.

Evidence:
- 6 pytest tests passed.
- Ruff and strict mypy passed.
- Web typecheck passed.
- Live returned 200 with PostgreSQL unavailable.
- Ready returned 200 with PostgreSQL available.
- Ready returned generic 503 with PostgreSQL unavailable.
- Isolated migration upgrade reached `0c7a2f6b1d4e` with no business tables.
- Isolated migration downgrade reached base.

Outstanding issues:
- M01-F03 independent review is pending.
- F02-LOW-01 remains deferred before production deployment.
- No CI workflow or F04 contract/client work was introduced.

## M01-F03 External Corrective Review

Status: corrective review in progress; commit e0bc294 is pending independent review and owner approval.

Confirmed findings:
- Readiness timeout needed pool, connection and query controls plus an end-to-end guard.
- Alembic config must avoid percent interpolation by passing a SQLAlchemy `URL` object directly.
- Database passwords should be `SecretStr` and URL/validation representations must mask them.
- Session factories should be reused per engine.

Corrections:
- Added pool timeout, pool pre-ping, statement timeout and an asyncio three-second readiness guard.
- Added SecretStr database password handling and SQLAlchemy URL construction.
- Reused one session factory in the application lifecycle.
- Added migration, masking and pool-exhaustion regressions.

Final corrective-review verdict: PASS.

Confirmed:
- Readiness timeout: medium/high severity defect confirmed and corrected with end-to-end, pool, connection and statement timeout controls.
- Alembic special-character credentials: medium/high severity defect confirmed and corrected with direct SQLAlchemy URL objects.
- Plain-text password handling: medium/high severity defect confirmed and corrected with SecretStr masking.
- Session-factory recreation: medium severity defect confirmed and corrected by reuse.

Rejected as a separate finding:
- No database startup migration was present; startup still explicitly omits migration execution.
- No business tables or F04 functionality were introduced.

Remaining risk:
- The async readiness guard protects the HTTP response using a three-second shield; individual SQLAlchemy operations also have PostgreSQL and pool timeout controls.
- F02-LOW-01 container hardening remains deferred to production.

## M01-F03 Final Pool-Exhaustion Validation

Root cause: the earlier reported PASS exercised a separate SQLite `QueuePool`, not the PostgreSQL engine and pool used by `main.health_ready()`.

Correction:
- Added a Docker-backed integration test that holds all five connections in `main.engine`, which is the exact engine used by `/health/ready`.
- Verified live 200 while ready was exhausted.
- Verified 503 within HTTP-overhead allowance.
- Closed all held connections and verified `pool.checkedout()` returned 0 and ready recovered 200.
- Repeated the cycle twice.

Evidence:
- Cycle 1: live 200, ready 503, 3016.9 ms, checked-out 5, recovery 200, checked-out 0.
- Cycle 2: live 200, ready 503, 3006.1 ms, checked-out 5, recovery 200, checked-out 0.
- Full Docker backend suite: 11 passed.
- Unreachable host: live 200, ready 503, 3008.5 ms.
- Database shutdown: live 200, ready 503, 3053 ms.
- Database recovery: ready 200, 209 ms.

Final PASS remains subject to independent review and explicit owner approval.
