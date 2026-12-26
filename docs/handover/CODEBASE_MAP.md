# Codebase Map

F01 established repository/toolchain metadata. F02 adds container configuration and minimal backend/web startup scaffolds. Existing design documents remain preserved.

Key additions:
- `.venv/` project virtual environment
- `pyproject.toml`, `.python-version`, `uv.lock`
- `package.json`, `pnpm-workspace.yaml`, `pnpm-lock.yaml`
- `compose.yaml`, `.dockerignore`, `.env.example`
- `apps/backend/Dockerfile`, `apps/backend/src/main.py`
- `apps/web/Dockerfile`, `apps/web/app/`, `apps/web/package.json`
- `.gitignore`
- `scripts/check-f01.mjs`
- `docs/handover/`
