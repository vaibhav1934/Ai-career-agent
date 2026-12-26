# Test Report

| Command | Result |
|---|---|
| `uv python install 3.13` | Passed: Python 3.13.15 installed through uv |
| `uv python find 3.13` | Passed: uv-managed Windows interpreter returned |
| `uv lock --check` | Passed |
| `uv sync --locked --group dev` | Passed earlier in F01: 40 packages installed in project `.venv` |
| `uv sync --locked --group dev --dry-run` | Passed: lock resolves and no environment changes are required |
| `uv run python --version` | Passed: Python 3.13.15 |
| `uv run python -c "import fastapi, pydantic, sqlalchemy, alembic, psycopg; print('Python dependencies import successfully')"` | Passed: imports succeeded |
| `npm exec --package=pnpm@12.31.0 -- pnpm --version` | Passed: 12.31.0 |
| `npm exec --package=pnpm@12.31.0 -- pnpm install --lockfile-only` | Passed |
| `npm exec --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts` | Passed: workspace already up to date |
| `npm run check:f01` | Passed: project metadata verified |
| `git rev-parse --is-inside-work-tree` | Passed: `true` |
| `git remote -v` | Passed: no remotes configured |
| `git check-ignore -v .venv/Scripts/python.exe node_modules/.pnpm/test.tmp .env local.log` | Passed: each sample matched its intended ignore rule |
| Required-file inventory | Passed: all checked toolchain, architecture, planning and handover files exist |
| `docker --version` | Passed: Docker 29.10.2 |
| `docker compose version` | Passed: Docker Compose v5.8.1 |
| `docker info --format 'ServerVersion={{.ServerVersion}}'` | Passed: daemon returned ServerVersion=29.10.2 |
| `docker run --rm hello-world` | Passed: daemon pulled, ran and removed the smoke-test container |

No project infrastructure services were started. Docker connectivity is verified for future approved work.
