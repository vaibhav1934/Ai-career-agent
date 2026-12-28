# Prioritized backlog (draft)
| Epic | Depends on | Acceptance |
|---|---|---|
| M01 foundation | none | See M01 LLD |
| M02 identity/profile | M01, identity ADR | Owner isolation; evidence-backed facts |
| M03 collection/normalization | M01, source permission | One source, provenance, idempotent dedup |
| M04 eligibility/matching/gaps | M02,M03 | Explained match, unknown eligibility, gap categories |
| M05 resume/approval | M04 | No unsupported claims, autosave, edit revokes approval |
| M06 handoff/tracking | M05 | Official link, manual outcome, no false submitted state |
| M07 desktop prototype | M01, OS decision | Mock form, isolated session, manual MFA, recovery |
| M08 later features | MVP review | Separate approved LLDs for RAG/email/learning/interview/analytics/admin |
Before each epic: write detailed LLD, API/schema, security cases, tests and acceptance; obtain review. No dates estimated until capacity and feasibility known.

## M01-F01 subtask
Repository Foundation and Toolchain Configuration:
- Initialize local Git repository and baseline commit.
- Add uv-managed Python 3.13 project environment and lockfile.
- Add pnpm 12.31.0 workspace metadata and lockfile.
- Update approved architecture, traceability and handover documents.
- Run only repository/toolchain verification; do not start Docker or implement application code.
- Acceptance: all F01 conditions in `docs/lld/M01_FOUNDATION.md` pass or are explicitly reported as environment blockers.

## M01-F02 subtask
Docker Compose and Local Configuration:
- Add PostgreSQL 17.12 pinned by official image digest, isolated Compose networks and a named data volume.
- Add minimal backend and web container startup scaffolds only; no health endpoints, DB session, migrations or business logic.
- Require local DB settings through Compose variable validation; never commit `.env` or real credentials.
- Bind application ports to loopback; do not publish PostgreSQL.
- Run all eight F02 acceptance cases from `docs/lld/M01_FOUNDATION.md`, record results and stop for independent review before F03.

## M01-F04 subtask
OpenAPI Contracts and TypeScript Integration:
- Keep FastAPI as the sole API contract source; add explicit schemas and documented success/error responses to the existing health routes.
- Generate canonical OpenAPI JSON and TypeScript types reproducibly; check for stale generated artifacts without modifying them.
- Add the typed API client under `packages/api-client/` and integrate it with the Next.js app without changing Docker topology or weakening container controls.
- Add measurable F04 acceptance cases in `docs/lld/M01_FOUNDATION.md`; run contract/schema checks, strict frontend typecheck, backend regressions, Compose/frontend smoke, and the approved F03 primary timing acceptance unchanged.
- Record actual evidence and limitations; commit and push on `feature/m01-f04` for independent review. Do not merge F04 or begin F05.

Status: owner-approved for closure on 28 December 2026 at `feature/m01-f04` commit `7035bd275a63f89462809e42f836cf6124e01ef5`, following independent source review and reported runtime validation. See `planning/TRACEABILITY.md` and `docs/handover/TEST_REPORT.md`.
