# M01 Foundation Final Handover

## Status and scope

F01-F05 implementation work is complete; F02-F05 have owner approval, and F05 was merged to `main`. The owner approved F06 closure on 28 December 2026 at `3f497ff7a0644b863445e6a1e8f39ca95eb70a95`, reporting independent repository review, handover review and successful hosted CI. Hosted run 9 passed all jobs on that commit. F06 was merged non-fast-forward to `main` as `22c48ec4d60e87a321c7986331f78b994b951199`; post-merge run 11 passed all jobs and local/remote `main` synchronized. This merge commit is the approved M01 baseline. This record reflects the owner's approval and does not claim a new independent review by this task.

F06 baseline: synchronized `main` at `ee16ca52d429ebb8fec44df143823e6605b270fb`. The branch was created from that clean baseline after F05's successful merge and post-merge CI. F05 approval/merge evidence is in [PROGRESS.md](../../planning/PROGRESS.md); the complete acceptance matrix is in [REQUIREMENTS_TRACEABILITY.md](./REQUIREMENTS_TRACEABILITY.md).

## Architecture and responsibilities

- **Monorepo/tooling:** uv-managed Python 3.13.15, `.venv`, `uv.lock`, Node.js 24.19.0, pnpm 12.31.0 workspace and `pnpm-lock.yaml`.
- **Web:** Next.js 16.5.3 / React 19.3.1 server-rendered scaffold. The homepage calls the readiness endpoint through the shared `@ai-career-agent/api-client`, generated TypeScript types and a two-second native timeout. Only a valid HTTP 200 readiness payload is shown as `ok`; errors fall back to `unavailable`.
- **API:** FastAPI owns endpoint schemas and OpenAPI. Current routes are `GET /health/live` and `GET /health/ready`; no business endpoints are implemented.
- **Database:** PostgreSQL 17.12 runs in the pinned Compose container. SQLAlchemy manages a shared engine/session factory, Psycopg provides the driver, and Alembic's empty revision `0c7a2f6b1d4e` is applied explicitly. There are no business tables and no automatic migrations at application startup.
- **Contracts:** `scripts/export_openapi.py` generates `packages/contracts/openapi.json`; `scripts/generate_api_types.mjs` generates `packages/api-client/src/generated.ts`. Do not edit generated files by hand. `pnpm api:check` checks drift without rewriting output.
- **Local infrastructure/security:** Compose binds web/backend ports to loopback, keeps PostgreSQL off the host network, persists its data in a named volume, and applies tested read-only, capability and no-new-privileges controls. The F06 integration used a separate uniquely named project/volume; the existing `ai-career-agent_postgres_data` volume remained present.
- **CI:** `.github/workflows/ci.yml` runs parallel backend, frontend/contracts and dependency/secret jobs with full-SHA action pins, lockfile-based installs, bounded job timeouts and least-privilege token permissions.
- **Provider boundary:** no AI provider or provider-specific dependency is present. Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform remain deferred.

Locked runtime versions observed in the clean clone: uv 0.12.3, Python 3.13.15, Node.js 24.19.0, pnpm 12.31.0, FastAPI 0.168.5, Pydantic 2.14.4, SQLAlchemy 2.1.10, Psycopg 3.3.11, Alembic 1.20.1, PostgreSQL 17.12, Next.js 16.5.3, React 19.3.1, TypeScript 5.9.3, `openapi-typescript` 7.13.0 and `openapi-fetch` 0.17.0. Python package versions come from `uv.lock`; JavaScript versions come from workspace manifests and `pnpm-lock.yaml`.

## Clean setup and startup

Use the project-local toolchains; do not install pnpm globally or change global Python:

```powershell
uv sync --locked --all-groups
npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile
npm exec --yes --package=pnpm@12.31.0 -- pnpm check:f01
npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check
```

For local Compose startup, copy `.env.example` to ignored `.env`, replace the placeholder with a synthetic local-only password, then:

```powershell
docker compose up --build -d
docker compose exec -T backend sh -c "cd /workspace/apps/backend && alembic -c alembic.ini upgrade head"
```

Open the web UI at `http://localhost:3000`; backend ports are loopback-only at `http://localhost:8000`; PostgreSQL port 5432 is not published. `docker compose down` stops containers but preserves the named development volume. Never use that persistent volume for migration or outage tests; use the isolated F03 scripts or disposable CI database. Migrations are manual and explicit.

## Validation commands and results

All F06 fresh-clone checks used an isolated clone at baseline `ee16ca52d429ebb8fec44df143823e6605b270fb`, synthetic credentials, and uniquely scoped resources. The clone was removed after testing.

| Validation | Command/evidence | Result |
|---|---|---|
| Locked setup | `uv sync --locked --all-groups`; `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile` | Passed; 41 Python packages installed; frozen JS install passed; both lockfiles unchanged |
| Python quality | `uv lock --check`; Ruff check/format; `uv run --locked mypy apps/backend/src apps/backend/tests` | All passed; 9 Python files already formatted; no mypy issues |
| Backend on Windows | `uv run --locked pytest apps/backend/tests -q` against disposable PostgreSQL 17.12 on loopback | 50 passed in 41.36s |
| Backend in Docker | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\f03_hardening_validation.ps1` | 50 passed in 41.26s; all three services met tested container controls |
| Frontend | `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build`; `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck`; `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Build and strict typecheck passed; 11 readiness cases passed. Homepage stayed HTTP 200 in healthy, unavailable, stopped, refused, DNS, timeout, malformed, unexpected-shape and recovery cases; timeout case 2,025ms |
| API contracts | `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check`; generator `--check` with stale temp output | Current contracts passed; stale OpenAPI and TypeScript negative controls each exited 1; temporary files removed |
| Migrations/schema | Isolated DB `upgrade head` twice, `downgrade base`, then schema query | Passed; baseline revision observed; zero business tables |
| Health/outage | Isolated Compose outage/recovery harness | Initially ready 200 and web 200/readiness `ok`; during DB stop live 200/ready 503; recovery ready 200 |
| PostgreSQL startup | Pinned image, `pg_isready`, `SHOW server_version` | Initialized and healthy; version 17.12 |
| Dependency audits | `uv audit --locked --preview-features audit-command`; `pnpm audit --recursive --audit-level=low` | No known vulnerabilities/adverse statuses in 42 Python packages; no known JS vulnerabilities |
| Hosted F05 validation | [Post-merge run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481); [verified-main run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744) | Both runs passed backend, frontend/contracts and dependency/secret jobs. Run 5 recorded 50 backend tests; run 6 durations: backend 90s, frontend 40s, security 37s. |
| Hosted F06 validation | [Run 7](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244243334) on `db3a123a4e379a70be46a217a55198b10fbf8aaa` | All three jobs passed; backend 50 tests in 38.09s (job 1m20s), frontend/contracts 40s, dependency/secret scans 30s. |
| F06 evidence-update validation | [Run 8](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244645332) on `2a1f13a05358df7f46d375bc53b88157a97306bc` | All three jobs passed; backend 1m19s, frontend/contracts 32s, dependency/secret scans 35s. |

## Review findings and changes

No confirmed F01-F05 application-code defect was found. One confirmed documentation defect was corrected: README's migration instructions forced `.env.example`, which could select a password different from the one used to initialize a local database through `.env`. The instructions now use the active Compose project and environment. README also documents the locked Python and pnpm setup commands needed from a clean checkout.

No application code, business table, generated contract, runtime dependency, or infrastructure service was added or changed by F06. The only build-generated `apps/web/next-env.d.ts` change occurred in the disposable clone and was discarded with it.

## Changed files

- `README.md`
- `docs/lld/M01_FOUNDATION.md`
- `docs/handover/ARCHITECTURE_DECISIONS.md`
- `docs/handover/API_INVENTORY.md`
- `docs/handover/CODEBASE_MAP.md`
- `docs/handover/DATABASE_SCHEMA.md`
- `docs/handover/IMPLEMENTATION_STATUS.md`
- `docs/handover/KNOWN_ISSUES.md`
- `docs/handover/M01_FINAL_HANDOVER.md`
- `docs/handover/PROJECT_CONTEXT.md`
- `docs/handover/REQUIREMENTS_TRACEABILITY.md`
- `docs/handover/REVIEW_REPORT.md`
- `docs/handover/TEST_REPORT.md`
- `planning/BACKLOG.md`
- `planning/PROGRESS.md`
- `planning/TRACEABILITY.md`

## Residual risks and technical debt

Severity reflects current foundation impact, not a production risk assessment.

| Severity | Risk | Required follow-up |
|---|---|---|
| Medium | Readiness uses Psycopg 3.3 private hooks `_connect_attempt` and `wait`; dependency is constrained to `>=3.3.11,<3.4`. Custom NSS environment requirements and hard real-time guarantees under OS scheduling/CPU saturation remain unverified. | Before raising the Psycopg upper bound, run the full backend suite on Windows and Docker, TLS validation and the primary F03 acceptance; inspect API compatibility and pool cleanup. Validate any custom resolver environment. |
| Medium | Local container hardening is tested, but no production deployment image, hosting configuration or security certification exists. | Independently assess production runtime, secrets, network, backup/restore and deployment controls before release. |
| Medium | GitHub Actions success does not prove branch protection enforces required checks. | Owner/repository administrator must inspect rules before relying on merge blocking; no settings were changed here. |
| Low | Pinned `pnpm/action-setup` emits a Node.js 20 deprecation warning; `uv audit` is a preview command. | Validate supported action and audit-tool updates deliberately; retain immutable pins and lock checks. |
| Low | TruffleHog is network-disabled and does not live-verify candidates; frontend has no standalone lint script; Next.js prints an informational disabled `agentUpgrade` advisory. | Preserve no-exfiltration behavior; add tooling only when separately justified. |
| Medium | No compatibility/versioning policy exists for external API consumers. Historical Windows HTTPX client timing showed scheduling overhead; full CPU saturation was not retested. | Define compatibility policy before external consumers; retain the HTTPX result as secondary diagnostic, not a production timing defect claim. |

Full details and other historical risks remain in [KNOWN_ISSUES.md](./KNOWN_ISSUES.md).

## M01 acceptance and next milestone

The foundation acceptance matrix maps every TC-M01-F01 through TC-M01-F06 ID to implementation, test, actual evidence, status and remaining limitations. Product requirements R01-R13 remain pending and are not represented as delivered by M01. F02-LOW-01 is corrected for the tested local Compose configuration; any production deployment still requires separate verification.

The repository backlog names **M02 identity/profile** as the next planned epic. The owner has approved ADR-11 identity decisions for M02-F01 only: OIDC Authorization Code + PKCE, local Keycloak, verified self-registration, provider-managed credentials/recovery, immutable issuer+subject mapping, and opaque PostgreSQL sessions. The finalized [ADR-11](../architecture_decisions/ADR-11-IDENTITY.md), [M02 LLD](../lld/M02_IDENTITY_PROFILE.md), feature roadmap and [acceptance traceability](../../planning/TRACEABILITY.md) preserve the scope boundary and unresolved production/profile/privacy decisions. The planning-document merge and F01 implementation are separate gates; this M01 handover does not assert F01 implementation, independent review, M02 closure, or production readiness. Preserve verified-fact/evidence and tenant-isolation constraints.
