# Workspace Rules

Follow all repository guardrails, environment rules, and fail-first testing rules below without exception:

@[Repository Guardrails](.github/copilot-instructions.md)

## Active Engineering Standards
- Source of truth: `docs/SOURCE_OF_TRUTH.md`, `planning/TRACEABILITY.md`, and `docs/handover/`.
- Always run `.\scripts\verify.ps1 -Mode baseline ...` first when instructed.
- Never read, mount, inspect, copy, or delete `ai-career-agent_postgres_data` or `ai-career-agent-postgres-backup-20261229-f01`.
- Never push or delete `preserve/quality-tooling-worktree-2026-12-29`.
- Never auto-merge PRs or weaken `.github/workflows/ci.yml`.
- For Stage 2 reviews, inspect the git diff directly without delegating to subagents.
