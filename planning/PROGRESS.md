# Progress
Design starter kit prepared. Record task status, commit, test evidence, reviewer and blockers here. Open decisions are in Source of Truth section 10.

## M01-F01
Status: implemented, verified and accepted by the owner before F02 authorization.

- Verified environment: Git 2.55.0.windows.3, Node 24.19.0, npm 11.17.0, uv 0.12.3, Docker Desktop 4.103.0, Docker Engine 29.10.2, Docker Compose 5.8.1.
- Global Python 3.14.7 is unchanged.
- uv-managed Python 3.13.15 is active in `.venv`; global Python was not modified.
- pnpm 12.31.0 is pinned and invoked through `npm exec`; pnpm is not globally installed.
- `uv lock --check`, `uv sync --locked --group dev --dry-run`, frozen pnpm install and `npm run check:f01` passed.
- `git check-ignore` confirmed `.venv/`, `node_modules/`, `.env` and `*.log` exclusions.
- Docker CLI, Compose and daemon verified; a disposable `hello-world` container exited successfully. No project infrastructure service was started.
- Local Git worktree is clean and has no remote.
- Baseline commit: `f8720faa8acea8e829387c2f1ebc6804ff948a8b`
- Handover evidence commit: `ba02ff11c8caea8e0c513eb6c5a8816a4a3a8a73`
- Latest F01 commit: `1053fe10f24f46be7a4529f46817cda2909abcef`

## M01-F02
Status: implemented, verified and committed; independent review pending before F03.

- Approved scope: minimal non-business backend and web startup scaffolds; no F03 health endpoints, DB session or migrations.
- Official PostgreSQL 17.12 Alpine multi-platform manifest verified; pinned digest is recorded in ADR-09 and `compose.yaml`.
- Node/Next peer compatibility and project package pins verified via npm metadata; host toolchain remains unchanged.
- PostgreSQL image: official `postgres:17.12-alpine`, manifest digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`.
- Compose valid-environment parsing passed; a temporary env file without `POSTGRES_PASSWORD` was rejected as required.
- All three containers built and ran. PostgreSQL reported 17.12 and healthy; web returned HTTP 200; backend TCP listener accepted connections.
- PostgreSQL sentinel survived forced container recreation and `docker compose down`/up. Test table was removed; named volume remains.
- Application port, network, volume and deferred-service config assertions passed.
- Ignore-rule assertions passed for `.env`, `.venv`, `node_modules`, `.next` and logs. No `.env` exists or is tracked.
- Compose project containers are stopped after verification; named volume is retained.
- All eight F02 tests passed and are recorded in traceability.
- F02 implementation commit: `4858ecc1881bc2cbed1619740089f2710e84032f`.
