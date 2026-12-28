# Codebase Map

F01 established repository/toolchain metadata. F02 added container configuration and minimal backend/web startup scaffolds. F03 adds database settings, one shared engine, readiness and an explicit empty migration baseline. F04 adds FastAPI-generated OpenAPI and a generated typed TypeScript client used by the Next.js app. F05 adds locked CI/security validation under `.github/workflows/ci.yml`.

Key additions:
- `.venv/` project virtual environment
- `pyproject.toml`, `.python-version`, `uv.lock`
- `package.json`, `pnpm-workspace.yaml`, `pnpm-lock.yaml`
- `compose.yaml`, `.dockerignore`, `.env.example`
- `apps/backend/Dockerfile`, `apps/backend/src/main.py`
- `apps/backend/src/core/`, `apps/backend/migrations/`, `apps/backend/tests/` (`core/_resolver_child.py` is the standard-library-only readiness DNS child)
- `apps/web/Dockerfile`, `apps/web/app/`, `apps/web/package.json`
- `packages/contracts/openapi.json` (generated from `apps/backend/src/main.py`)
- `packages/api-client/` (generated types and typed fetch client)
- `.gitignore`
- `.gitattributes` keeps generated OpenAPI and TypeScript contracts on LF for Windows drift checks
- `scripts/check-f01.mjs`
- `scripts/export_openapi.py`, `scripts/generate_api_types.mjs`
- `.github/workflows/ci.yml` (M01-F05 backend/frontend-contract/security automation; corrected run 2 and owner-approved head run 3 passed; see TEST_REPORT for links and evidence boundaries)
- F05 workflow uses existing `uv.lock` and `pnpm-lock.yaml`; it introduces no runtime or project dependencies
- `scripts/f03_acceptance.ps1`, `scripts/f03_hardening_validation.ps1`, `scripts/f03_tls_validation.ps1` and their test-only probes
- `docs/handover/`
