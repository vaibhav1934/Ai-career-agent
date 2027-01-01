# AI Career Agent

The repository contains the approved design baseline and staged foundation implementation. The Source of Truth governs product scope; other documents are subordinate. Never upload credentials or real candidate data.

## Local development (M01 foundation and M02)

Requirements: Docker Desktop with Docker Compose, uv 0.12.3 with Python 3.13.15, and Node.js 24.19.0. pnpm 12.31.0 is invoked project-locally; do not install it globally.

From a clean checkout, install the locked host-side tools:

```powershell
uv sync --locked --all-groups
npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile
npm exec --yes --package=pnpm@12.31.0 -- pnpm check:f01
```

1. Copy `.env.example` to `.env`. Replace every `replace-with-*` value with a unique, synthetic local value; `.env` is ignored by Git. Generate the OIDC transaction-encryption key and rate-limit HMAC key with the project interpreter:

   ```powershell
   uv run --locked python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

   Put the first value in `OIDC_TRANSACTION_ENCRYPTION_KEY` and the second in `AUTH_RATE_LIMIT_HMAC_KEY`. Never use production credentials or commit `.env`.
2. Start PostgreSQL, backend, web, Keycloak and Mailpit with `docker compose up --build -d`. The web service runs a production Next.js build and Compose rebuilds it on every `up` (`pull_policy: build`), because the browser API URL (from `BACKEND_PORT`) is compiled into the bundle.
3. Apply the identity/session migration explicitly; application startup does not run migrations:

   ```powershell
   docker compose exec -T backend sh -c "cd /workspace/apps/backend && alembic -c alembic.ini upgrade head"
   ```

4. Open the web app at `http://localhost:3000`. Keycloak is loopback-only at `http://localhost:8080`; Mailpit's local inbox is at `http://localhost:8025`. Backend listens at `http://localhost:8000`. PostgreSQL has no host-published port. Keycloak uses its own database and role on the PostgreSQL service. Compose mounts a named PostgreSQL volume; this configuration is intended to retain data, not proof that existing data is unchanged. Historical preservation across the default-name clone attempt remains unverified; see [KNOWN_ISSUES](docs/handover/KNOWN_ISSUES.md).
5. Registration, email verification, and password recovery are handled by local Keycloak and Mailpit. The app stores no passwords or OIDC tokens; it uses an opaque, HttpOnly server-side session cookie. With the pinned Keycloak 26.8.4 email-first registration flow, the registration page may omit the password field and log a browser-console `addEventListener` error; this is upstream template behavior, not a local realm override. Complete registration and verify the email from Mailpit, then return to Keycloak and choose **Continue login process** if the verification page says the page has expired. Set the initial password on the provider's `Update password` screen. Do not use password reset to initialize a newly registered account.
6. Stop containers with `docker compose down`. Without `-v`, this command does not request removal of the named PostgreSQL volume; it does not verify its contents or guarantee data preservation. Do not use `down -v` for normal shutdown. Compose has a fixed default project name (`ai-career-agent`), so a second checkout on the same machine would otherwise reuse that project's named database volume. For a clean-clone or parallel checkout, set a unique project name in the invoking PowerShell session before `docker compose up`, for example `$env:COMPOSE_PROJECT_NAME = "ai-career-agent-clean"`. This separates its project-scoped containers, networks and PostgreSQL volume from the default project; do not use the default project name for an isolated clone.

F01 added local identity and session support only. F02/F03A subsequently added owner-scoped profile APIs and metadata-only evidence; F03B adds their web UI locally. Production identity-provider selection, cloud deployment, and production privacy/retention policies remain out of scope. PostgreSQL data is local development data.

## Logs and request IDs

The backend writes one JSON line to stderr (`docker compose logs backend`) for each HTTP request the application handles, with the route template, status, duration and a safe error code. Those responses carry `X-Request-Id`; error messages in the web app show it as `Reference: <id>`, so search the logs for that value. A client-supplied `X-Request-Id` is reused only if it is a UUID. Request lines never contain raw paths, query strings, request data, exception messages or tracebacks, and Uvicorn's access log is disabled.

These guarantees do not cover everything:

- A startup crash while the application is loading (for example, invalid settings) prints an ordinary Python traceback, not JSON. Setting values are hidden.
- Requests that Uvicorn rejects itself, such as malformed HTTP, have no request ID or request line.
- Other Uvicorn messages are reduced to a fixed text or `library_log`, plus the exception class and OS error number when available.
- WebSockets are disabled in the container (`--ws none`); the application has none.

## Local database migrations (M01-F03)

Migrations are explicit; application startup never executes them. The command in Local development runs from the backend container using the same Compose project and `.env` values as the running application. Do not substitute `.env.example` when the database was initialized with a different local password. Isolated migration lifecycle testing is available through the F03 hardening validation script and CI.

F03 exposes `GET /health/live` and `GET /health/ready`. The live endpoint does not query PostgreSQL. The ready endpoint performs `SELECT 1` and returns HTTP 503 with a generic status when PostgreSQL is unavailable.

Concurrent readiness requests share one in-flight database check per backend process. Each request waits at most three seconds. A transaction-local readiness statement timeout preserves any stricter configured timeout and is rolled back before the connection returns to the shared pool; ordinary sessions do not inherit it. A readiness-scoped driver deadline bounds tested stalled PostgreSQL I/O. For a new readiness connection, the backend plans host and `PGHOSTADDR` attempts in-process and resolves only hostnames in a short-lived, standard-library-only child (`apps/backend/src/core/_resolver_child.py`) that is killed and reaped on timeout; numeric addresses and local sockets start no child. Ordinary database connections continue using normal driver resolution. The child receives only a restricted set of OS and resolver environment variables; custom NSS configurations require validation. F03 was owner-approved and merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`; its remaining limitations are documented in `docs/handover/KNOWN_ISSUES.md`.

Psycopg is constrained to `>=3.3.11,<3.4` because the readiness deadline overrides `Connection._connect_attempt` and `Connection.wait`, which have no public equivalent. Before raising that bound, run the full backend suite on Windows and Docker, `scripts\f03_tls_validation.ps1` and `scripts\f03_acceptance.ps1`. The suite includes the Psycopg attempt-planning parity test, connect-attempt apportioning and cleanup, wait-timeout cleanup and pool reuse, and stalled-DNS tests.

## OpenAPI contracts and TypeScript client (M01-F04)

FastAPI remains the single source of truth. `pnpm api:generate` exports canonical OpenAPI JSON to `packages/contracts/openapi.json` using synthetic connection-free database settings, then generates `packages/api-client/src/generated.ts`. Do not edit either generated file by hand. The reusable `@ai-career-agent/api-client` package uses the generated `paths` types and `openapi-fetch`; the F01 authentication shell consumes it through the browser-facing API base URL.

The M01 homepage readiness widget was replaced by the F01 client-side authentication shell. The current production homepage smoke test checks that the page returns HTTP 200 and renders the auth shell; backend health probes remain available separately. The shell reads `NEXT_PUBLIC_API_BASE_URL` and defaults to `http://localhost:8000`; Compose configures the browser-facing URL as `http://localhost:${BACKEND_PORT:-8000}`.

Run deterministic generation and the non-mutating stale-contract check through the pinned project pnpm:

```powershell
npm exec --yes --package=pnpm@12.31.0 -- pnpm api:generate
npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test
npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness
```

`test:readiness` checks the fixed authentication-error mappings and starts the production Next.js server to check the HTTP 200 response and server-rendered authentication loading shell; run it after the production build. It does not exercise backend outage/recovery or interactive browser authentication. Earlier M01 readiness results are historical evidence for the then-current homepage.

The generator is a development dependency only; `openapi-fetch` is the API-client package's runtime dependency. Neither introduces an AI provider or changes database infrastructure.

The default backend image contains no tests. Build the separate test stage with `docker build --target test -f apps/backend/Dockerfile -t career-agent-backend-test .`.

The F03 timing acceptance harness runs from Windows with `powershell.exe -NoProfile -File scripts\f03_acceptance.ps1`. It uses a uniquely named isolated Docker network, a temporary in-memory PostgreSQL data directory and synthetic credentials; it does not mount the persistent development volume, but it does inspect whether that volume exists. Do not run it under a no-volume-access guard. It runs five 80-request cold and warm outage cycles from both Windows and the Docker network, measures from batch release, and reports failures and recovery. The instrumented endpoints are test-only and must not be deployed.

The local Compose services use read-only root filesystems, dropped capabilities and no-new-privileges. PostgreSQL retains only the startup capabilities needed by its official entrypoint; its data volume remains writable. Temporary files and the web runtime cache (`.next/cache`) use disposable tmpfs mounts; the production build itself is baked into the read-only image. Next.js automatic agent-file generation is disabled in this read-only container configuration. Run the isolated security and F03 regression with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\f03_hardening_validation.ps1`. This local development configuration is not a production deployment; any future production deployment must independently verify equivalent controls.

Run synthetic PostgreSQL TLS hostname and multi-address fallback validation with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\f03_tls_validation.ps1`. It uses a uniquely named temporary network and certificate volume, not the development database volume.

## CI and security checks (M01-F05)

`.github/workflows/ci.yml` configures independent backend, frontend/contracts, web-container startup, and security jobs on pushes to `main` and `feature/**`, and on pull requests targeting `main`. The web-container job builds and starts the Compose `web` service with its hardening settings and requires HTTP 200 on the main pages. Backend tests and migration checks use a disposable PostgreSQL service with synthetic credentials. The workflow audits the locked Python and pnpm dependencies and scans Git changes for secrets without verifying candidates against external services. It runs `pnpm api:check` without writing generated contract files. A separate CodeQL workflow analyzes Python and JavaScript/TypeScript. No browser job is enabled in this quality baseline; Gate D remains disabled and its acceptance criteria remain Partial. Workflow success does not imply branch protection is enabled; repository rules are a separate control.

The historical F05 workflow validation for code commit `fc6dcdbf89cc04475bb392d3417c9d2ffb5b978a` passed all three then-configured jobs: [GitHub Actions run 2](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918). Owner-approved feature head `7ec23983b8af086de9f12727af74d3976f22fc05` passed all jobs in [run 3](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52240033624), and the branch was merged to `main` as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`. Post-merge [run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed all jobs, including 50 backend tests; verified-main [run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744) also passed. These historical runs do not validate the current quality baseline. The initial run and corrected PostgreSQL port-binding conflict are documented in `docs/handover/TEST_REPORT.md`. GitHub Actions emitted a non-blocking Node.js 20 deprecation warning for the pinned pnpm setup action; this does not imply branch protection. Residual limitations remain in KNOWN_ISSUES.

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

Backend pytest and Alembic migration checks require a separately isolated, disposable PostgreSQL database configured with `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USER` and `DATABASE_PASSWORD`; do not point them at the persistent development volume. Tests drop and recreate tables. Explicitly set `DATABASE_NAME` in the process environment to a name ending in `_pytest` (for example, `career_agent_pytest`); a value only in `.env` is not accepted. The suffix is a safety check, not isolation: use a disposable database and restricted credentials.

From the repository root, set `$env:PYTHONPATH = "apps/backend/src"` and `$env:DATABASE_NAME = "career_agent_pytest"` (plus the other connection variables) before running `uv run --locked pytest apps/backend/tests -q --cov=apps/backend/src --cov-report=term`. For isolated migration checks, from `apps/backend` first run `uv run --project ../.. --locked python tests/db_safety.py`, then `uv run --project ../.. --locked alembic -c alembic.ini upgrade head` (repeat upgrade to verify idempotence) and `... downgrade base`. The guard does not change ordinary Alembic commands, so always run it before test migrations.

## Quality tooling

The quality baseline adds Ruff security rules (test-file `S101` is ignored; three fixed subprocess calls have individually documented `S603` exceptions), pytest-cov 7.1.0 without a coverage threshold, and ESLint 9.39.3 with Next.js 16.5.3 and React Hooks 7.1.0 rules. Ruff is pinned to 0.17.8. A separate CodeQL workflow analyzes Python and JavaScript/TypeScript with job-scoped permissions; weekly Dependabot updates group minor and patch releases. F03B removes the former page-specific `react-hooks/set-state-in-effect` exception and adds deterministic component tests. Gate D and live-browser validation remain deferred to M02-F04; see [KNOWN_ISSUES](docs/handover/KNOWN_ISSUES.md).

Run frontend lint with `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint`.

The browser harness and Playwright files remain on the separate preserved work branch, not in this quality baseline. Do not run Gate D until its scope and implementation are explicitly approved.

## M02-F01 identity and sessions

The app uses Authlib for OIDC Authorization Code + PKCE (`S256`) with local Keycloak. PostgreSQL stores the immutable `(issuer, subject)` mapping and opaque application sessions; only session and CSRF digests are persisted. Sessions have a 30-minute idle timeout and 12-hour absolute lifetime. `POST /api/v1/auth/logout` revokes the app session; it does not promise to end Keycloak SSO. Password and recovery endpoints are provider-managed. Profile CRUD was added separately in F03A.

## M02-F03 candidate profile

F03A was merged as `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`. F03B is implemented locally on `feature/m02-f03b`, pending independent review and owner approval. Its profile page provides profile/fact/evidence CRUD, explicit candidate-confirmation transitions and metadata links; evidence is not uploaded or fetched. Profile deletion permanently removes associated facts, evidence and links. Candidate confirmation is not independent verification. Production retention, evidence sufficiency and live-browser validation remain open.

OIDC browser failures redirect to the configured web origin with only `auth_error=invalid`, `unavailable`, or `rate_limited`. The page displays a fixed message and sign-in retry; it never displays provider-supplied error text. Invalid or expired session cookies are cleared on the generic 401 response.

The locked Python environment currently resolves Authlib 1.10.0 for OIDC, `cryptography` 50.0.2 for Fernet-encrypted transient OIDC transactions, and `httpx2` 2.18.2 for asynchronous provider HTTP. Their supported ranges are recorded in `pyproject.toml`; `uv.lock` is authoritative for exact versions.

M02-F01 was implemented from M01 baseline `0fddc424266e66f198b344ef519c6bca161670c0`, and the owner approved its merge as `24dc83472d74d39ca608426d9d58d08b4baacca0`. Historical local and hosted test evidence is recorded in [TEST_REPORT](docs/handover/TEST_REPORT.md) and [TRACEABILITY](planning/TRACEABILITY.md); some F01 criteria remain partial. The review was AI-assisted and did not rerun tests; no human independent review is claimed. Merge approval does not establish a separate F01 closure decision or M02 milestone closure, or imply production readiness.

## M01 foundation handover

The F05-approved merge baseline is `main` at `e309402d7ea49536ff3c2a6426bacd7f19abb78a`; final synchronized main documentation commit `ee16ca52d429ebb8fec44df143823e6605b270fb` passed [run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744). Owner-approved F06 head `3f497ff7a0644b863445e6a1e8f39ca95eb70a95` was merged as approved M01 baseline `22c48ec4d60e87a321c7986331f78b994b951199`; post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686) passed all jobs. The [M01 final handover](docs/handover/M01_FINAL_HANDOVER.md) consolidates architecture, setup, tests, limitations and next steps; the complete feature acceptance matrix is in [REQUIREMENTS_TRACEABILITY.md](docs/handover/REQUIREMENTS_TRACEABILITY.md), with actual commands and results in [TEST_REPORT.md](docs/handover/TEST_REPORT.md). M01 is closed with owner approval. ADR-11's identity decisions and the F01 merge are owner-approved; the F01 evidence limitations and separate closure status are described above. Production identity/privacy choices and later M02 features remain open.
