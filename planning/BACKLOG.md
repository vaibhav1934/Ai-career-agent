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
- Record actual evidence and limitations; the approved F04 changes were pushed on `feature/m01-f04` and merged only after owner approval (see status below).

Status: closed with owner approval on 28 December 2026; approved `feature/m01-f04` head `7035bd275a63f89462809e42f836cf6124e01ef5` was merged to `main` at `aa850a851663c86b8e97af0f7b474b1ef31d724d`. Approval followed independent source review and reported runtime validation; see `planning/TRACEABILITY.md` and `docs/handover/TEST_REPORT.md`.

## M01-F05 subtask
CI and Security Automation:
- Add least-privilege GitHub Actions checks with immutable third-party action pins, parallel backend/frontend-contract/security jobs, lockfile-based caches, bounded timeouts and obsolete-run cancellation.
- Validate backend lint, formatting, strict typing, tests and isolated PostgreSQL migrations; validate frozen frontend install, typecheck, readiness integration and production build.
- Automate OpenAPI/TypeScript drift checks and verify stale outputs fail without being rewritten.
- Audit locked Python and JavaScript dependencies and scan secret-bearing Git changes without live credential verification.
- Record local and actual hosted results, exact run links, job durations and limits; do not infer branch protection from workflow success. Merge only after owner approval.

Status: closed with owner approval on 28 December 2026. Approved feature head `7ec23983b8af086de9f12727af74d3976f22fc05` was merged as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`; post-merge run 5 passed all three jobs. The owner reports independent review; this record documents owner approval and does not claim an independent review by this task. The Node.js 20 action-runtime warning, unknown branch-protection enforcement and non-verifying secret scan remain documented limitations. Acceptance IDs are in the M01 LLD and traceability matrix.

## M01-F06 subtask
Foundation Verification and Handover:
- Review F01-F05 implementation and evidence against the governing architecture and acceptance criteria; fix only confirmed in-scope defects.
- Verify locked setup and runtime behavior from an isolated clean clone, using synthetic credentials and uniquely scoped Docker resources; preserve the development database volume.
- Run backend/frontend/contract/migration/outage/security checks and record actual results without claiming unrun checks passed.
- Maintain the complete F01-F06 acceptance matrix and update README plus all required handover documents.
- Produce the repository-required final M01 handover report.
- Do not merge F06, claim independent M01 approval/closure, or begin M02.

Status: closed with owner approval on 28 December 2026. Approved head `3f497ff7a0644b863445e6a1e8f39ca95eb70a95` was merged non-fast-forward as `22c48ec4d60e87a321c7986331f78b994b951199`; post-merge run 11 passed all jobs and local/remote `main` are synchronized. The owner reports independent repository and handover review; this record does not claim an independent review by this task. The M01 approved merge baseline is `22c48ec4d60e87a321c7986331f78b994b951199`. F06 acceptance IDs are in `docs/lld/M01_FOUNDATION.md`.
