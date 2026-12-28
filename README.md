# AI Career Agent

The repository contains the approved design baseline and staged foundation implementation. The Source of Truth governs product scope; other documents are subordinate. Never upload credentials or real candidate data.

## Local development (M01-F02 through M01-F06)

Requirements: Docker Desktop with Docker Compose, uv 0.12.3 with Python 3.13.15, and Node.js 24.19.0. pnpm 12.31.0 is invoked project-locally; do not install it globally.

From a clean checkout, install the locked host-side tools:

```powershell
uv sync --locked --all-groups
npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile
npm exec --yes --package=pnpm@12.31.0 -- pnpm check:f01
```

1. Copy `.env.example` to `.env` and replace `POSTGRES_PASSWORD` with a local-only value. `.env` is ignored by Git.
2. Start PostgreSQL, backend and web with `docker compose up --build -d`.
3. Apply the empty baseline explicitly; application startup does not run migrations:

   ```powershell
   docker compose exec -T backend sh -c "cd /workspace/apps/backend && alembic -c alembic.ini upgrade head"
   ```

4. Open the web app at `http://localhost:3000`. The backend listens at `http://localhost:8000`; database port 5432 is not published to the host.
5. Stop containers with `docker compose down`. This preserves the named PostgreSQL data volume.

F02 provides the service bootstraps. F03 adds health endpoints, database session wiring and explicit migrations. PostgreSQL data is local development data; never use production credentials.

## Local database migrations (M01-F03)

Migrations are explicit; application startup never executes them. The command in Local development runs from the backend container using the same Compose project and `.env` values as the running application. Do not substitute `.env.example` when the database was initialized with a different local password. Isolated migration lifecycle testing is available through the F03 hardening validation script and CI.

F03 exposes `GET /health/live` and `GET /health/ready`. The live endpoint does not query PostgreSQL. The ready endpoint performs `SELECT 1` and returns HTTP 503 with a generic status when PostgreSQL is unavailable.

Concurrent readiness requests share one in-flight database check per backend process. Each request waits at most three seconds. A transaction-local readiness statement timeout preserves any stricter configured timeout and is rolled back before the connection returns to the shared pool; ordinary sessions do not inherit it. A readiness-scoped driver deadline bounds tested stalled PostgreSQL I/O. For a new readiness connection, the backend plans host and `PGHOSTADDR` attempts in-process and resolves only hostnames in a short-lived, standard-library-only child (`apps/backend/src/core/_resolver_child.py`) that is killed and reaped on timeout; numeric addresses and local sockets start no child. Ordinary database connections continue using normal driver resolution. The child receives only a restricted set of OS and resolver environment variables; custom NSS configurations require validation. F03 was owner-approved and merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`; its remaining limitations are documented in `docs/handover/KNOWN_ISSUES.md`.

Psycopg is constrained to `>=3.3.11,<3.4` because the readiness deadline overrides `Connection._connect_attempt` and `Connection.wait`, which have no public equivalent. Before raising that bound, run the full backend suite on Windows and Docker, `scripts\f03_tls_validation.ps1` and `scripts\f03_acceptance.ps1`. The suite includes the Psycopg attempt-planning parity test, connect-attempt apportioning and cleanup, wait-timeout cleanup and pool reuse, and stalled-DNS tests.

## OpenAPI contracts and TypeScript client (M01-F04)

FastAPI remains the single source of truth. `pnpm api:generate` exports canonical OpenAPI JSON to `packages/contracts/openapi.json` using synthetic connection-free database settings, then generates `packages/api-client/src/generated.ts`. Do not edit either generated file by hand. The reusable `@ai-career-agent/api-client` package uses the generated `paths` types and `openapi-fetch`; the Next.js scaffold consumes it through the Compose-internal backend URL.

The server-rendered homepage readiness request uses a two-second `AbortSignal.timeout`. It renders `ok` only for a valid HTTP 200 readiness payload; upstream errors, invalid payloads, network failures and timeout render the generic `unavailable` status. Local Next.js defaults to `http://127.0.0.1:8000`; Compose supplies `http://backend:8000`.

Run deterministic generation and the non-mutating stale-contract check through the pinned project pnpm:

```powershell
npm exec --yes --package=pnpm@12.31.0 -- pnpm api:generate
npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness
```

`test:readiness` exercises the production Next.js server against a synthetic local backend, including outage and recovery cases; run it after the production build.

The generator is a development dependency only; `openapi-fetch` is the API-client package's runtime dependency. Neither introduces an AI provider or changes database infrastructure.

The default backend image contains no tests. Build the separate test stage with `docker build --target test -f apps/backend/Dockerfile -t career-agent-backend-test .`.

The F03 timing acceptance harness runs from Windows with `powershell.exe -NoProfile -File scripts\f03_acceptance.ps1`. It uses a uniquely named isolated Docker network, a temporary in-memory PostgreSQL data directory and synthetic credentials; it does not use the persistent development volume. It runs five 80-request cold and warm outage cycles from both Windows and the Docker network, measures from batch release, and reports failures and recovery. The instrumented endpoints are test-only and must not be deployed.

The local Compose services use read-only root filesystems, dropped capabilities and no-new-privileges. PostgreSQL retains only the startup capabilities needed by its official entrypoint; its data volume remains writable. Temporary files and the web `.next` cache use disposable tmpfs mounts, so the web cache is rebuilt after container recreation. Next.js automatic agent-file generation is disabled in this read-only container configuration. Run the isolated security and F03 regression with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\f03_hardening_validation.ps1`. This local development configuration is not a production deployment; any future production deployment must independently verify equivalent controls.

Run synthetic PostgreSQL TLS hostname and multi-address fallback validation with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\f03_tls_validation.ps1`. It uses a uniquely named temporary network and certificate volume, not the development database volume.

## CI and security checks (M01-F05)

`.github/workflows/ci.yml` runs independent backend, frontend/contracts and security jobs on pushes to `main` and `feature/**`, and on pull requests targeting `main`. Backend tests and migration checks use a disposable PostgreSQL service with synthetic credentials. The workflow audits the locked Python and pnpm dependencies and scans Git changes for secrets without verifying candidates against external services. It runs `pnpm api:check` without writing generated contract files. Workflow success does not imply branch protection is enabled; repository rules are a separate control.

The corrected workflow validation for code commit `fc6dcdbf89cc04475bb392d3417c9d2ffb5b978a` passed all three jobs: [GitHub Actions run 2](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918). Owner-approved feature head `7ec23983b8af086de9f12727af74d3976f22fc05` passed all jobs in [run 3](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52240033624), and the branch was merged to `main` as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`. Post-merge [run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed all jobs, including 50 backend tests; verified-main [run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744) also passed. The initial run and corrected PostgreSQL port-binding conflict are documented in `docs/handover/TEST_REPORT.md`. GitHub Actions emitted a non-blocking Node.js 20 deprecation warning for the pinned pnpm setup action; this does not imply branch protection. Residual limitations remain in KNOWN_ISSUES.

Local checks use the locked project dependencies and pinned pnpm toolchain:

```powershell
uv sync --locked --all-groups
uv run --locked ruff check apps/backend/src apps/backend/tests
uv run --locked ruff format --check apps/backend/src apps/backend/tests
uv run --locked mypy apps/backend/src apps/backend/tests
uv audit --locked --preview-features audit-command
npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile
npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness
npm exec --yes --package=pnpm@12.31.0 -- pnpm audit --recursive --audit-level=low
```

Backend pytest and Alembic migration checks require a separately isolated PostgreSQL database configured with `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USER` and `DATABASE_PASSWORD`; do not point them at the persistent development volume. From the repository root, set `$env:PYTHONPATH = "apps/backend/src"` before running `uv run --locked pytest apps/backend/tests -q`. Run Alembic commands from `apps/backend` with `uv run --project ../.. --locked alembic -c alembic.ini upgrade head` (repeat upgrade to verify idempotence) and `... downgrade base`. The frontend package has no standalone lint script; CI runs its existing strict typecheck, readiness integration test and production build rather than introducing a new lint dependency.

## M01 foundation handover

The F05-approved merge baseline is `main` at `e309402d7ea49536ff3c2a6426bacd7f19abb78a`; final synchronized main documentation commit `ee16ca52d429ebb8fec44df143823e6605b270fb` passed [run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744). F06 handover commit `db3a123a4e379a70be46a217a55198b10fbf8aaa` passed all jobs in [run 7](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244243334); evidence update `2a1f13a05358df7f46d375bc53b88157a97306bc` passed all jobs in [run 8](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244645332). F06 performs verification and documentation only unless a confirmed in-scope defect is found. The [M01 final handover](docs/handover/M01_FINAL_HANDOVER.md) consolidates architecture, setup, tests, limitations and next steps; the complete feature acceptance matrix is in [REQUIREMENTS_TRACEABILITY.md](docs/handover/REQUIREMENTS_TRACEABILITY.md), with actual commands and results in [TEST_REPORT.md](docs/handover/TEST_REPORT.md). F06 remains on its feature branch for independent review; M01 is not independently approved or closed. The next planned epic is M02 identity/profile, which has not started.
