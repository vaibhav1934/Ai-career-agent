# Implementation Status

## Matching accuracy, eligibility clarity, and AGENTS.md (Fix 4A) — local branch

`fix/matching-accuracy-and-agents-md` (from `main` at `81c483c7124961a1aee05d95e370d1a8a449d8c3`) implements the owner-approved Fix 4A updates under `rubric_version = "v1"` (zero Alembic migration):

- `apps/backend/src/job_matching/scorer.py` replaces bare `"0"`/`"zero"` negation markers with contextual zero-negation phrases (preserving `"Zero experience"` and `"0 years"` while preventing false negation on `"Python 3.0"` and `"zero-downtime"` / `"zero downtime"`) and strips numeric/major.minor version suffixes on candidate fact labels (while keeping bare `"0"` and prose/negated labels uncertain).
- `apps/backend/src/job_matching/extractor.py` adds unambiguous stack skills (`cicd`, `cpp`, `csharp`, `gcp`, `go` via `"golang"`/`"go lang"`, `graphql`, `java`, `linux`, `mongodb`, `mysql`, `nextjs`, `nodejs`, `redis`, `rest` via `"rest api"`/`"rest apis"`/`"restful"`, `rust`, `terraform`, plus `"python3"` alias) with `+`/`#`-safe phrase boundaries and no bare `"c"`, `"go"`, or `"rest"`; expands mandatory/preferred headings (handling curly apostrophes); and resets priority to `"unknown"` on neutral/Markdown headings.
- `apps/backend/src/job_matches/schemas.py` updates `RequirementCode`, with `packages/contracts/openapi.json` and `packages/api-client/src/generated.ts` regenerated via `pnpm api:generate`.
- `apps/web/src/features/matches/match-view.tsx` clarifies that `unknown` eligibility reflects absent structured authorization/sponsorship metadata on the job source and is never inferred from job descriptions.
- Root `AGENTS.md` bridges `.github/copilot-instructions.md` and active engineering standards for agent sessions.

Product acceptance statuses remain unchanged; Fix 4B (per-job ingestion isolation, CLI source management, `/jobs` search/sort, match list payload/query reduction) remains deferred to a separate PR. A Stage 2 review led to a follow-up: bold headings are recognized and common offer, company and process headings now end a Requirements section; three low token findings are in [KNOWN_ISSUES](./KNOWN_ISSUES.md). No push or merge is claimed. Evidence is in [TEST_REPORT](./TEST_REPORT.md).

## Structured logging and request correlation — local branch

`fix/enterprise-logging-and-request-id` (from `main` at `f446896`) adds an allowlist-only JSON formatter (stdlib `logging` and `contextvars`), UUID-only `X-Request-Id` handling, one `http_request` line per request with the route template, safe error codes and duration, and a `Reference: <id>` on web error messages. It also disables Uvicorn's access log, hides SQL parameters and setting values in errors, routes Python warnings through the formatter, moves the body limit inside CORS and exposes `X-Request-Id` and `Retry-After`. Product acceptance statuses are unchanged. A direct Stage 2 review of `d1d28a0` led to follow-up fixes: only Uvicorn's lifecycle messages are rendered, WebSockets are disabled in the container, startup errors keep the exception class and `errno`, a mid-body disconnect is logged as 499, and the remaining authentication, session-check and conflict messages carry the reference. No owner approval or merge is claimed. Evidence is in [TEST_REPORT](./TEST_REPORT.md).

## Web container startup and match-creation deadlock fixes — local branch

`fix/web-container-and-deadlock` (from `main` at `0287455`, fix commit `38624b039f0844de4b2c54d82377a22c9d098a2e`) fixes two defects found by the repository health audit:

- The Compose `web` container returned HTTP 500 on every page: the Turbopack dev server rejected the `next-env.d.ts` symlink into `/tmp`. The image now runs `next build` and serves it with `next start`; only `/tmp` and `.next/cache` are writable tmpfs mounts, and the read-only, drop-all-capabilities, no-new-privileges, non-root settings are unchanged. CI gained a web-container startup job.
- Match creation locked `app_user` with `FOR UPDATE` and then the profile, while fact/evidence inserts locked the profile and then needed `FOR KEY SHARE` on `app_user`. It now uses `FOR NO KEY UPDATE`, which still serializes match runs per owner.
- Stage 2 review fix: `docker compose up` without `--build` reused a stale pre-change web image, which crashed under the new tmpfs layout. The web service now sets `pull_policy: build`.

Product acceptance statuses are unchanged. Submitted for review by pull request; not merged, and no owner approval is claimed. Evidence is in [TEST_REPORT](./TEST_REPORT.md).

## Enterprise UI/UX polish — local feature branch

`feat/enterprise-ui-polish` contains a local frontend-only refinement of the existing home, profile, jobs, and matches pages. Implementation commit: `8fb5a8fee2fdd69a95215b2eed705e4ab3e652c0`. It adds the shared session-aware app shell and keeps backend routes, OpenAPI/TypeScript contracts, dependencies, and product acceptance statuses unchanged. Gate A and three consecutive full web suites passed; see [TEST_REPORT](./TEST_REPORT.md). No owner approval, push, PR, real-browser E2E, or production-readiness claim is made.

M04 is **Closed for Local MVP** on `feature/m04-f04` under the owner's explicit deferrals. F01-F03 are merged; F04 adds focused privacy/display tests and an owner-approved narrow v1 negation bug fix. Resume-vs-job omission comparison and `TC-M04-F04-02` / full R06C remain Pending for M05. Live-browser and cross-origin header sign-off, five opt-in backend cases, and concurrent revocation/expiry read boundaries remain deferred or untested. See [TEST_REPORT](./TEST_REPORT.md), [REVIEW_REPORT](./REVIEW_REPORT.md) and [KNOWN_ISSUES](./KNOWN_ISSUES.md). No production readiness or product-level requirement closure is claimed. M05 is next, subject to separate approval.

M03 is **Closed for Local MVP** on the F04 branch under the owner's explicit fixture-only, HTTP-trigger, live-browser and boundary/opt-in-test deferrals. F01/F02/F03A/F03B are merged; F04 branch hosted checks and independent handover review remain pending. The CLI is technically capable of network egress and must not be used for live boards without the required permission record. See [TRACEABILITY](../../planning/TRACEABILITY.md#m03-job-discovery-planning) and [TEST_REPORT](./TEST_REPORT.md); product requirements and production readiness remain open.

M01-F01 and M01-F02 are implemented and verified. M01-F02 has owner approval.

M01-F03 is implemented and owner-approved for closure on 28 December 2026 at commit `78a17f96aaed091a27b414af2d0d51da9a72bfb0`; it was merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`. The owner confirmed independent static review and approved proceeding based on that review and recorded runtime evidence. Historical review findings and corrective evidence remain in REVIEW_REPORT and TEST_REPORT; this status update does not claim those runtime checks were rerun during closure.

M01-F04 was owner-approved for closure on 28 December 2026, following independent source code review and reported runtime validation. Approved feature head: `feature/m01-f04` at `7035bd275a63f89462809e42f836cf6124e01ef5`; merge commit on synchronized `main`: `aa850a851663c86b8e97af0f7b474b1ef31d724d`. F04 provided deterministic FastAPI OpenAPI export, generated TypeScript types, a reusable `openapi-fetch` client, Next.js integration, drift detection and resilience for the then-current homepage. F01 later replaced that homepage with an authentication shell. F04 introduced no business endpoint, table, AI provider or later-feature behavior. The prior runtime evidence was not rerun during closure.

F02 implementation commit: `9bb9fa1a2a1f51718a5769a7c3477273508a1546`.

M01-F03 implementation commit: `e0bc2941b3624328ec080244ab224164834f7ef3`. Earlier corrections were committed as `9d18be5e066b8fd5ebf9898536237f6125a0d00b` on `feature/m01-f03`; subsequent single-flight, readiness I/O and security corrections build on that commit. See Git history for the current commit state.

The owner separately approved the short-lived resolver subprocess approach and the non-HTTPX primary timing driver; those design decisions were not themselves F03 closure approval. F03 closure approval is recorded above. The correction retains the existing engine, pool and single-flight guard. DNS tests force hostname resolution while separately testing numeric IPs. F02-LOW-01 is corrected for the existing local Compose deployment; any future production deployment requires its own verification. Historical Windows HTTPX failures remain documented as a secondary diagnostic; see TEST_REPORT and REVIEW_REPORT.

Final F03 engineering hardening after `7105ec7a50e42447e4dca592ba460a93c3bb8b9c` keeps that subprocess design but plans attempts in-process and resolves hostnames in a standard-library-only child, removes private Psycopg module imports from the resolver, constrains Psycopg to `>=3.3.11,<3.4`, adds override regression tests, and replaces Starlette's `TestClient` with httpx's `ASGITransport`. The owner approved proceeding; residual risks remain documented in KNOWN_ISSUES.

At M01-F02, the historical implementation snapshot included:
- Local Git repository initialization
- Project-local Python 3.13 environment
- Project pnpm workspace metadata
- F01 toolchain verification script
- Architecture and traceability updates
- PostgreSQL 17 Compose service and network/volume configuration
- Minimal FastAPI and Next.js container startup scaffolds

Not implemented at M01-F02:
- CI workflow
- Review-bundle generator
- Business modules

F05 subsequently added a CI workflow. The current workflow has backend, frontend/contracts and security jobs, but no browser job. Historical hosted F05 results are recorded below. The separate preserved browser harness has a rejecting startup guard and is not current CI evidence.

F03 health endpoints, DB session wiring and the empty baseline migration are implemented.

F04 core evidence: the original seven acceptance criteria passed. The OpenAPI and TypeScript outputs regenerated identically on two runs; drift checks and their stale-output negative controls behaved as expected; the schema test passed; frontend strict typecheck passed; Windows and Docker suites each passed 50 backend tests; isolated Compose/web/hardening/migration/outage-recovery checks passed; and the primary F03 acceptance passed all 1,600 requests under its unchanged 3,750 ms threshold. The final targeted resilience hardening adds TC-M01-F04-08, also validated; see TEST_REPORT and TRACEABILITY for commands, metrics and evidence boundaries.

F04 dependencies: `openapi-typescript` 7.13.0 (root development dependency) and `openapi-fetch` 0.17.0 (API-client package runtime dependency). No Python or AI-provider dependency was added.

Automatic CI invocation of contract drift checks and historical API compatibility enforcement are not included in F04; CI is in F05, and an external-consumer versioning policy remains undefined.

M01-F05 was owner-approved for closure on 28 December 2026 and merged from approved `feature/m01-f05` head `7ec23983b8af086de9f12727af74d3976f22fc05` to `main` as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`. Post-merge run 5 passed all jobs, including 50 backend tests. The initial hosted run exposed a collision between the PostgreSQL host-port publish and the backend stalled-socket regression test; the service is now bound to `127.0.0.1` only. The owner reports independent review; this implementation status records the owner's approval and does not claim a new independent review. Detailed run evidence and residual limitations are in TEST_REPORT, TRACEABILITY and KNOWN_ISSUES.

M01-F06 was started on `feature/m01-f06` from synchronized main baseline `ee16ca52d429ebb8fec44df143823e6605b270fb`, whose hosted run 6 passed all jobs. The F01-F05 source review found no confirmed application-code defect; it corrected a README migration/environment mismatch and added explicit locked clean-checkout setup steps. Clean-clone Windows and Docker backend suites each passed 50 tests; frontend, contract, migration, Compose, outage/recovery, audit and handover-matrix evidence is recorded in TEST_REPORT, TRACEABILITY and REQUIREMENTS_TRACEABILITY. The owner approved F06 closure on 28 December 2026 at `3f497ff7a0644b863445e6a1e8f39ca95eb70a95`, reporting independent repository and handover review; hosted run 9 passed all jobs. F06 was merged non-fast-forward as `22c48ec4d60e87a321c7986331f78b994b951199`, and post-merge run 11 passed all jobs. This merge commit is the approved M01 baseline. This status records owner approval but does not claim a new independent review.

Historical F04 targeted hardening after the independent source review added a two-second native timeout and safe runtime response validation/fallback to the then-current server-rendered homepage. It also corrected Next.js dev startup under the existing read-only container policy by placing its generated `next-env.d.ts` target on the existing tmpfs. The recorded F04 production build, fault-injection integration tests, contract drift check, typecheck and isolated Compose smoke passed; evidence is in TEST_REPORT and TRACEABILITY. F01 replaced that homepage, and the current smoke does not exercise those former outage/recovery scenarios. These changes did not themselves constitute independent approval.

## M02-F01 implementation status

The owner approved ADR-11 identity decisions and later approved merging M02-F01 only: OIDC Authorization Code + PKCE, local Keycloak, self-registration with verified-email gating, provider-managed password/recovery, immutable issuer+subject mapping, and opaque PostgreSQL sessions with 30-minute idle and 12-hour absolute lifetimes. The planning documents preserve production/provider/privacy open items; approval does not imply production readiness.

F01 implementation and its historical local/hosted test evidence are recorded below; some acceptance criteria remain partial. The approved merge does not establish a separate F01 closure decision or M02 milestone closure. The review was AI-assisted without rerunning tests; no human independent review is claimed. See the [criterion-by-criterion record](../../planning/TRACEABILITY.md#m02-f01-identity-and-sessions).

Owner-approved F01 architecture documents were validated on `feature/m02-planning` commit `11374ab9e16e03665859b645dd7ce844d13d63a3`; hosted run 17 passed all jobs. The documents were merged non-fast-forward as `e1d99fb50290a0d2dd0ee3e88c21b4cd7bf92737`; post-merge run 18 passed. F01 was implemented from baseline `0fddc424266e66f198b344ef519c6bca161670c0` and its owner-approved head `71886c3532d113a9f0ad4186304e92fab31d0a0c` was merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`.

- Implemented local Keycloak 26.8.4 and Mailpit 1.35.1, Authlib OIDC, verified-email gating, issuer+subject identity mapping, PostgreSQL opaque sessions, CSRF/logout, rate limiting, generated API contracts and minimal auth UI.
- Added Alembic revision `bc68508495e5` for five identity/session/security tables; no profile/business tables or automatic startup migration.
- Locked `cryptography` is now 50.0.2 under `>=50,<51`; the prior seven-advisory finding on 46.0.7 is corrected and the repeat Python audit is clean.
- Bounded hardening validation: full backend suite 91 passed, 3 opt-in provider tests skipped in the ordinary full-suite run and separately exercised; Ruff, format, Mypy, deterministic API generate/check, frontend typecheck/build/readiness and both dependency audits passed. Synthetic-key Authlib callback negatives, unverified-principal guard, exact session boundaries, app rate-limit thresholds, real local Keycloak outage/recovery, live synthetic-user brute-force lockout, log/browser-storage redaction and isolated migration sentinel evidence are recorded in TEST_REPORT and TRACEABILITY.
- Fresh-clone README setup and stale OpenAPI/TypeScript negative controls passed at commit `67d6c3974b9f80fc2e39a03229e76763f3a9e822`; the first clone startup exposed the fixed Compose project-name collision and README now documents unique project naming for isolated clones. Hosted [run 23](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52333228614) passed backend quality/migrations/tests (91 passed, 3 skipped), frontend/contracts, and dependency/secret scans on hardening commit `a055590c9527d17b8e22db755d8a52139ac27624`. Remaining partial criteria include browser verification of session expiration, all UI failure/unavailable states, and historical volume preservation. See `planning/TRACEABILITY.md` and `docs/handover/KNOWN_ISSUES.md`.
- The owner approved the merge after an AI-assisted code review that did not rerun the test suite; no human independent review is claimed. Merge [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed on a historical JDBC false positive; scan-range fix merge `0bf30580f87d3293a5eb083b7164d242ea068363` passed main [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908). This F01 approval itself did not authorize F02, product/profile CRUD, or production deployment.
- **M02-F01R validation (historical):** Gate A and isolated tmpfs PostgreSQL 17.12 Gate B passed on local branch `preserve/quality-tooling-worktree-2026-12-29` at `e421c9d`; see TEST_REPORT for commands and evidence. At that time, M02-F02 had not started and awaited separate approval.

## M02-F01R clean quality baseline

The local branch `chore/m02-f01r-quality-baseline` was created from `main` at `f559bd2` and contains only the approved tooling, backend lint fixes, CI/security automation without a browser job, and the M02-F01R documentation. It excludes the Playwright/browser harness and keeps `apps/web/app/page.tsx` unchanged from `main`. Gate A passed on this branch; exact commands and results are in TEST_REPORT. Gate B evidence remains the earlier isolated run on the preserved branch and was not repeated here. A temporary file-scoped ESLint exception is recorded in KNOWN_ISSUES; the Next.js navigation warning remains visible. The branch was ready for owner review; nothing was pushed. `TC-M02-F01-14`, `TC-M02-F01-16`, and `TC-M02-F01-21` remain Partial; R01-R14 and R06C remain Pending. M02-F02 had not started at the time of that validation.

## M02-F02 implementation status

M02-F02 was implemented on `feature/m02-f02` from `main` baseline `7d3a83f`. Gate A and isolated Gate B passed with 118 backend tests passed and 3 opt-in Keycloak tests skipped. The owner approved and merged PR #13 as `b0b4a7843d4302ee13f20c360e55ac9b7db92a02`; post-merge [CI](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52738701701) and [CodeQL](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52738701764) passed. This records the owner's approval and does not claim an independent review was performed. F01 partial criteria and product requirements remain unchanged.

## M02-F03A implementation

The owner authorized the backend/contracts slice on `feature/m02-f03a` from `b0b4a78`, including a migration guard, exact-origin CORS methods and local-MVP hard deletion. F03A uses the `candidate_profile` Python package rather than `profile` with explicit owner approval, avoiding a collision with the standard-library `profile` module. Evidence is metadata only; candidate confirmation is not independent verification. Evidence sufficiency, production retention and soft-delete policy remain open. F03B was separately authorized; uploads, URL fetching, M03-M08 functionality and production deployment remain outside these slices.

F03A added the profile domain, service and routes, owner-scoped schema, revision `f03a24c1b895`, generated contracts and tests. The final isolated PostgreSQL rerun passed 193 tests with 5 skips and separate migration cases; see [TEST_REPORT](./TEST_REPORT.md). The owner authorized its merge as `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`; post-merge [CI](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52802969735) and [CodeQL](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52802969110) passed. This is not a production or M02 closure decision.

## M02-F03B merged implementation

The owner-approved `feature/m02-f03b` change merged via PR #15 as `30bab4489d5b2a88022c30af9365f2775baea0d7`. It adds session handling, profile/fact/evidence forms, confirmation and metadata-link controls, safe URL rendering, and 44 deterministic Vitest component tests. It uses existing PUT/DELETE link APIs; generated contracts are unchanged. PR CI and CodeQL passed, as did post-merge main [CI](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52816236383) and [CodeQL](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52816236051). F03B review remediation is merged. Manual live-browser smoke of this merged UI remains deferred and was not performed for M02-F04.

## M02-F04 Local MVP closure

The owner approved M02 closure for Local MVP. Fresh Gate A passed all nine requested checks; isolated Gate B passed with PostgreSQL 17.12 at the pinned digest, `.Mounts=[]`, and its data directory on tmpfs. The full backend suite passed 193 tests with 5 skipped; db safety, Alembic upgrade twice/downgrade base, zero remaining non-Alembic public tables, and both dedicated migration cases passed. The disposable container was removed and verified absent. Exact command output and the owner-approved evidence, retention, historical-volume, pagination, profile-write, and live-browser boundaries are in [TEST_REPORT](./TEST_REPORT.md), [KNOWN_ISSUES](./KNOWN_ISSUES.md), and [TRACEABILITY](../../planning/TRACEABILITY.md).

M02 closure is Local MVP only. The historical pre-start volume snapshot gap remains an accepted residual waiver, not proof of data preservation. The live-browser smoke and real-Keycloak manual retest were not run during this gate. `TC-M02-F01-14`, `-16`, `-21`, and `TC-M02-F04-03` retain Partial status where evidence is incomplete; product requirements R01–R14 and R06C remain Pending. Production retention, soft-delete, object storage, production deployment, and other production-readiness items remain deferred.
