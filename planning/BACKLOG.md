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
