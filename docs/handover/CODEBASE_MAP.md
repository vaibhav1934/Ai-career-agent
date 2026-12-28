# Codebase Map

F01 established repository/toolchain metadata. F02 added container configuration and minimal backend/web startup scaffolds. F03 adds database settings, one shared engine, readiness and an explicit empty migration baseline. F04 adds FastAPI-generated OpenAPI and a generated typed TypeScript client used by the Next.js app. F05 adds locked CI/security validation under `.github/workflows/ci.yml`. F06 is the final verification/handover record; it adds no application runtime component.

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
- `.github/workflows/ci.yml` (M01-F05 backend/frontend-contract/security automation; corrected run 2, owner-approved head run 3, post-merge run 5, verified-main run 6, F06 runs 7-10 and post-merge run 11 passed; see TEST_REPORT)
- F05 workflow uses existing `uv.lock` and `pnpm-lock.yaml`; it introduces no runtime or project dependencies
- `scripts/f03_acceptance.ps1`, `scripts/f03_hardening_validation.ps1`, `scripts/f03_tls_validation.ps1` and their test-only probes
- `docs/handover/REQUIREMENTS_TRACEABILITY.md` (complete M01 F01-F06 acceptance matrix)
- `docs/handover/M01_FINAL_HANDOVER.md` (F06 final report; created by F06)
- `docs/handover/` (test evidence, known issues and implementation context)

M02-F01 identity architecture is owner-approved for implementation only; production identity/provider/privacy decisions and later M02 feature scopes remain open. The finalized ADR, LLD, backlog and acceptance traceability are planning artifacts until their merge and implementation evidence are recorded. The M01 baseline still contains no M02 runtime component, migration, or dependency at this document revision.
