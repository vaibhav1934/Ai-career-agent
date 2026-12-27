# Codebase Map

F01 established repository/toolchain metadata. F02 added container configuration and minimal backend/web startup scaffolds. F03 adds database settings, one shared engine, readiness and an explicit empty migration baseline. Existing design documents remain preserved.

Key additions:
- `.venv/` project virtual environment
- `pyproject.toml`, `.python-version`, `uv.lock`
- `package.json`, `pnpm-workspace.yaml`, `pnpm-lock.yaml`
- `compose.yaml`, `.dockerignore`, `.env.example`
- `apps/backend/Dockerfile`, `apps/backend/src/main.py`
- `apps/backend/src/core/`, `apps/backend/migrations/`, `apps/backend/tests/` (`core/_resolver_child.py` is the standard-library-only readiness DNS child)
- `apps/web/Dockerfile`, `apps/web/app/`, `apps/web/package.json`
- `.gitignore`
- `scripts/check-f01.mjs`
- `scripts/f03_acceptance.ps1`, `scripts/f03_hardening_validation.ps1`, `scripts/f03_tls_validation.ps1` and their test-only probes
- `docs/handover/`
