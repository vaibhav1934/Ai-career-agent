# Prioritized backlog (draft)
| Epic | Depends on | Acceptance |
|---|---|---|
| M01 foundation | none | See M01 LLD |
| M02 identity/profile | M01; separately authorized F01–F03 slices | F01–F03B merged; M02 closed for Local MVP through F04 documentation/release-gate evidence, with browser, production-policy and historical-volume residuals explicitly retained |
| M03 collection/normalization | M01, source permission before live use | F01/F02/F03A/F03B merged; Local MVP is fixture-only with the explicit F04 deferrals below. Live board use requires permission evidence. |
| M04 eligibility/matching/gaps | M02,M03 | Closed for Local MVP on the F04 branch with explicit deferrals; resume comparison remains Pending until M05 |
| M05 resume/approval | M04 | No unsupported claims, autosave, edit revokes approval |
| M06 handoff/tracking | M05 | Official link, manual outcome, no false submitted state |
| M07 desktop prototype | M01, OS decision | Mock form, isolated session, manual MFA, recovery |
| M08 later features | MVP review | Separate approved LLDs for RAG/email/learning/interview/analytics/admin |
Before each epic: write detailed LLD, API/schema, security cases, tests and acceptance; obtain review. No calendar dates are committed. The M02 person-day ranges below are planning estimates, not schedule or approval.

## M03 job discovery - Closed for Local MVP on the closure branch

The owner selected Greenhouse's public JSON Job Board API, an explicit allowlist of board tokens, bounded manually invoked ingestion, and the `job_catalog` module; see [M03 LLD](../docs/lld/M03_JOB_DISCOVERY.md). F01, F02, F03A and F03B are merged. For Local MVP, the owner defers the HTTP operator trigger, live external fetches, live-browser visual/accessibility sign-off, and unexercised timing/concurrency boundary tests plus five opt-in backend cases. The fixture-only restriction is operational; the CLI remains capable of live network fetches and must not be used for them without employer-specific permission. Retention and production egress remain open. R01-R14/R06C remain Pending.

| Slice | Scope | Status |
|---|---|---|
| M03-F01 | Public catalog registry/schema, explicit migration, offline fixture ingestion, read/list/detail API and generated contracts; negative/migration tests | Merged |
| M03-F02 | Greenhouse JSON adapter, bounded safe egress, explicit CLI, freshness and offline security tests | Merged; HTTP trigger and specified boundary tests deferred |
| M03-F03A | Tailwind v4 and selectively added shadcn/Radix primitives without M02 regressions | Merged; live-browser sign-off deferred |
| M03-F03B | Typed jobs listing/filter/detail, provenance and freshness UI without matching/resume claims | Merged |
| M03-F04 | Security, SSRF, compliance, migrations, integration, review and handover release gate | Local MVP closure branch; PR and independent handover review pending |

The complete `TC-M03-*` acceptance matrix and outstanding evidence are in [TRACEABILITY](./TRACEABILITY.md#m03-job-discovery-planning). Redis/Celery, arbitrary URLs, scraping, private saved-job state, cross-source fuzzy merging and production deployment are out of scope.

## M04 eligibility, matching, and gap analysis — Closed for Local MVP

The owner-approved [M04 LLD](../docs/lld/M04_ELIGIBILITY_MATCHING.md) defines the module/API boundary and all three locked decisions: private `job_match_run` / `job_match_item` derived snapshots with composite owner FKs, no copied raw text, a 500-job maximum and 24-hour expiry; pure Python deterministic rubric v1 with bounded extraction vocabulary, tri-state eligibility and honest gap categories; and profile-vs-job analysis only, with resume omission analysis Pending until M05. F01-F03 are merged. F04 records fresh Local MVP evidence and the owner's explicit deferrals on the closure branch; M05 is next, subject to its own approval.

| Slice | Objective and acceptance |
|---|---|
| M04-F01 | Pure, versioned deterministic domain rubric, bounded extractor, immutable typed results, profile-input fingerprint and offline adversarial tests; no persistence or framework/repository imports. |
| M04-F02 | Explicit migration for the two private snapshot tables, owner-scoped typed integration and three OpenAPI routes; CSRF/Origin on POST, no-store private responses, generic indistinguishable 404s, hard 500-job bound, 24-hour read-time expiry and bounded cleanup; generated-client drift and isolated schema/security tests. |
| M04-F03 | Verified-session-gated matches entry from `/jobs` and fit/gaps panel on `/jobs/[jobId]`; rank explanations, honest uncertainty, stable per-run pagination, safe untrusted-text/link handling and query-cache isolation. |
| M04-F04 | Gate A, isolated Gate B and migrated-schema/sentinel evidence; security/privacy review and complete handover/traceability. Do not mark unexecuted tests Passed; resume-vs-job analysis remains outside M04. |

`TC-M04-F04-02` and full R06C remain Pending in [TRACEABILITY](./TRACEABILITY.md#m04-eligibility-matching-and-gap-analysis). Live-browser and cross-origin header sign-off, five opt-in backend cases and concurrent revocation/expiry read boundaries remain deferred or untested. M04 does not authorize live source use or production deployment.

## M05 truthful resume generation — design authored

The [M05 LLD](../docs/lld/M05_RESUME_GENERATION.md) records the owner's Local MVP decisions. The `docs/m05-lld` slice authors the design and Pending criteria only; review and separate authorization are required before implementation. R06, R06C, R07 and R08 remain Pending. Resume-version approval does not authorize an external send.

| Slice | Scope | Status |
|---|---|---|
| `docs/m05-lld` | LLD, planning and traceability | Authored on documentation branch; review pending |
| M05-F01 | Offline deterministic assembler, provenance verifier and rubric-v1 omission analyzer | Pending |
| M05-F02 | Immutable versions, autosave, resume approval, secure PDF export, API/contracts and migration | Pending |
| M05-F03 | Session-isolated resume and comparison UI | Pending |
| M05-F04 | Release, security, migration, platform and handover gates | Pending |

Production/backup retention, LLM phrasing, DOCX and external-send approval remain outside this planning change. See [TRACEABILITY](./TRACEABILITY.md#m05-truthful-resume-generation-planning).

## M02 identity/profile — Local MVP closed; production gates deferred

The owner-approved F03B change merged via PR #15 as `30bab4489d5b2a88022c30af9365f2775baea0d7`; its PR and post-merge CI/CodeQL passed. The owner approved M02 closure for the Local MVP after fresh Gate A and isolated tmpfs PostgreSQL Gate B verification. `candidate_confirmed` is eligible for downstream Local MVP use only when explicitly labeled; local hard-delete satisfies M02 while production retention/soft-delete/object-storage policy remains deferred. The accepted F03B offset-pagination and non-atomic profile-write limitations, deferred live-browser smoke, and historical volume-snapshot waiver remain explicit residuals. This does not close product requirements R01–R14/R06C or authorize production deployment, binary evidence storage, or unrelated features. See `docs/lld/M02_IDENTITY_PROFILE.md` and [ADR-11](../docs/architecture_decisions/ADR-11-IDENTITY.md).

| Feature | Objective and dependencies | Proposed scope and acceptance gate | Estimate |
|---|---|---|---|
| M02-F01 — Identity and sessions | Implement owner-approved local Keycloak/OIDC identity and server-side sessions; depends on M01 and finalized ADR-11. | Authlib OIDC Authorization Code + PKCE (`S256`), provider registration/verified-email handling, immutable `(issuer, subject)` mapping, opaque app sessions, CSRF, local logout, Keycloak/Mailpit Compose, OpenAPI/client, minimal UI. No profiles. Test real local registration/verification/login/logout and negative, outage, concurrency, migration, security, and regression cases. | 8–12 engineering days |
| M02-F02 — Authorization and isolation | Enforce user ownership; depends on completed and approved F01 plus approved ownership constraints. | Verified principal derived only from validated session; owner-scoped repositories and database integrity constraints. Two-user direct/nested-ID read/write/delete and cross-owner-link negative tests pass. | 4–6 engineering days |
| M02-F03 — Candidate profile and facts | Manage approved profile facts and evidence references; depends on approved F01/F02 and approved profile/evidence/retention policy. | Owner-only profile/fact/evidence-reference CRUD with provenance and explicit verification state; no evidence file upload until its storage/security policy is approved. Typed OpenAPI and generated-client checks pass. | 7–11 engineering days |
| M02-F04 — Security, integration, and handover | Release gate; depends on F01–F03. | Gate A and isolated tmpfs PostgreSQL Gate B passed; remaining production/browser and historical-volume exceptions are documented and owner-waived or deferred for Local MVP. | 3–5 engineering days |

Core estimate: 22–34 engineering person-days; this remains a planning range and is not a schedule commitment. It excludes production provider operations, paid services, production deployment, real email delivery, data export/deletion, evidence-file storage, legal/privacy review, and production availability/backup work pending separate approval. F02 and F03A are merged; F03B merged via PR #15. M02 is closed for Local MVP with the residual items above explicitly deferred.

### M02-F01 delivery status

The owner approved F01 head `71886c3532d113a9f0ad4186304e92fab31d0a0c`, merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`. The review was AI-assisted, did not rerun the test suite, and was not a human independent review. The acceptance matrix retains its Partial/Pending items. Merge [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed on a historical credential-free JDBC false positive; the scan-range fix was merged as `0bf30580f87d3293a5eb083b7164d242ea068363` and [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908) passed. Browser session-expiry coverage, the unknown pre-clone development-volume state, the Keycloak registration quirk and production decisions remain open. At the time of F01 delivery, F02 still required separate scope approval and had not started.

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
