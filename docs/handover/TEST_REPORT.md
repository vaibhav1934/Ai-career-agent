# Test Report

| Command | Result |
|---|---|
| `uv python install 3.13` | Passed: Python 3.13.15 installed through uv |
| `uv python find 3.13` | Passed: uv-managed Windows interpreter returned |
| `uv lock --check` | Passed |
| `uv sync --locked --group dev` | Passed: 40 packages installed in project `.venv` |
| `uv run python --version` | Passed: Python 3.13.15 |
| `npm exec --package=pnpm@12.31.0 -- pnpm --version` | Passed: 12.31.0 |
| `npm exec --package=pnpm@12.31.0 -- pnpm install --lockfile-only` | Passed |
| `npm exec --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts` | Passed: workspace already up to date |
| `npm run check:f01` | Passed: project metadata verified |
| `git rev-parse --is-inside-work-tree` | Passed: `true` |
| `git remote -v` | Passed: no remotes configured |

No Docker services were started. Docker CLI availability from PowerShell remains an environment blocker for F02.
