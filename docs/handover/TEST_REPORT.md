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

## M01-F02

| Test | Command/evidence | Result |
|---|---|---|
| TC-M01-F02-01 valid config | `docker compose --env-file .env.example -p ai-career-agent config --quiet` | Passed |
| TC-M01-F02-01 missing password | `docker compose --env-file <temporary env file containing POSTGRES_DB and POSTGRES_USER only> -p ai-career-agent config --quiet` | Passed: exited nonzero and named `POSTGRES_PASSWORD`; temporary file removed |
| TC-M01-F02-02 build/start | `docker compose --env-file .env.example -p ai-career-agent up --build -d` | Passed: backend/web images built; DB healthy and all three containers running |
| TC-M01-F02-02 service smoke | `Invoke-WebRequest -Uri http://127.0.0.1:3000 -UseBasicParsing -TimeoutSec 30`; `Test-NetConnection -ComputerName 127.0.0.1 -Port 8000 -InformationLevel Quiet` | Passed: web HTTP 200 and backend TCP listener reachable |
| TC-M01-F02-03 DB health | `docker compose --env-file .env.example -p ai-career-agent exec -T db pg_isready --username career_agent --dbname career_agent` | Passed: accepting connections |
| TC-M01-F02-03 DB version | `docker compose --env-file .env.example -p ai-career-agent exec -T db psql --username career_agent --dbname career_agent --no-align --tuples-only --command "SELECT current_setting('server_version_num'), current_setting('server_version');"` | Passed: `170012|17.12` |
| TC-M01-F02-04 container recreation | Create temporary `f02_volume_probe` row; `docker compose --env-file .env.example -p ai-career-agent up -d --no-deps --force-recreate db`; query row | Passed: sentinel survived |
| TC-M01-F02-05 Compose down/up | `docker compose --env-file .env.example -p ai-career-agent down`, verify named volume, restart DB, query sentinel, drop test table, final `down` | Passed: volume and sentinel survived; temporary table removed; containers stopped; volume retained |
| TC-M01-F02-06 topology | `docker compose --env-file .env.example -p ai-career-agent config --format json` plus PowerShell assertions | Passed: only db/backend/web; app host IPs are 127.0.0.1; no DB host port; internal DB network; named volume; exact PG digest |
| TC-M01-F02-07 exclusions | `git check-ignore -v .env .venv node_modules apps/web/node_modules apps/web/.next/cache/test.log apps/web/tsconfig.tsbuildinfo` | Passed: every path matched an ignore rule |
| Backend static checks | `uv run ruff check apps/backend/src/main.py`; `uv run mypy apps/backend/src/main.py` | Passed |
| Frontend type check | `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed |

The initial env rejection probe used an empty process variable alongside `.env.example`; Compose correctly fell back to the example value, so that attempt was inconclusive. It was replaced with a temporary env file omitting the variable, and the required-variable rejection passed. The first persistence script's cleanup ran a DB command after shutdown and returned nonzero despite successful assertions; the test was rerun with corrected cleanup ordering and exited 0.

## M01-F03

| Test | Command/evidence | Result |
|---|---|---|
| Unit and health tests | `uv run pytest apps/backend/tests -q` | Passed: 6 tests passed |
| Backend lint | `uv run ruff check apps/backend/src apps/backend/tests apps/backend/migrations` | Passed |
| Backend type check | `uv run mypy apps/backend/src apps/backend/tests` | Passed |
| Frontend type check | `pnpm --filter career-agent-web typecheck` | Passed |
| Python lock | `uv lock --check` | Passed |
| Container build/start | `docker compose --env-file .env.example -p ai-career-agent up --build -d` | Passed |
| Live/ready with DB up | `Invoke-RestMethod http://127.0.0.1:8000/health/live`; `Invoke-RestMethod http://127.0.0.1:8000/health/ready` | Passed: live `ok`; ready `ok` |
| Live with DB down | Stopped DB container, requested `/health/live` | Passed: HTTP 200 `{"status":"ok"}` |
| Ready timeout/down | Stopped DB container, requested `/health/ready` with a 10-second HTTP timeout | Passed: HTTP 503 `{"status":"unavailable"}`; elapsed 40 ms after the bounded rebuild |
| Isolated migration upgrade | `createdb f03_migration_test_final`; backend Alembic `upgrade head` | Passed: revision `0c7a2f6b1d4e`; 0 application/business tables |
| Isolated migration downgrade | Backend Alembic `downgrade base`; queried `alembic_version` count | Passed: count 0 |
| Isolated database cleanup | `dropdb f03_migration_test_final` | Passed |
| Final container shutdown | `docker compose down` | Passed: containers removed; named volume preserved |
