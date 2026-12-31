# Progress
Design starter kit prepared. Record task status, commit, test evidence, reviewer and blockers here. Open decisions are in Source of Truth section 10.

## M05-F01 — local implementation

The owner authorized the pure-domain F01 slice from `main` at `b2606e1726873b8b2a0089326396379a30b026ef`. The branch adds deterministic span assembly, independent verification, exact snapshot/content fingerprints and rubric-v1 omission analysis, plus synthetic tests and Gate A wiring. See [TEST_REPORT](../docs/handover/TEST_REPORT.md) for actual checks and [CODEBASE_MAP](../docs/handover/CODEBASE_MAP.md) for the module boundary. No persistence, API, PDF, frontend, dependency or approval behavior is added. All `TC-M05-*` and product R06/R06C/R07/R08 remain Pending; review and owner acceptance remain outstanding. Use `git log -1 --format=%H` and `git diff --stat main...HEAD` to identify the local commit and diff.

## M05 LLD and slice plan — documentation branch

The owner directed docs-only planning from `main` at `ef1691baffc0884270abbdd9886c54943f9a3beb`. The [M05 LLD](../docs/lld/M05_RESUME_GENERATION.md) records deterministic generation and provenance, draft/approved R06C previews, immutable versions and resume-only approval, transactional deletion, PDF export and security bounds. `docs/m05-lld` is authored; M05-F01 through F04 and all `TC-M05-*` criteria in [TRACEABILITY](./TRACEABILITY.md#m05-truthful-resume-generation-planning) remain Pending. No application, dependency, migration or contract change is included; review and separate implementation authorization remain necessary. Product R06, R06C, R07 and R08 remain Pending.

## M04-F04 — Closed for Local MVP on the closure branch

F01-F03 are merged. The owner directed Local MVP closure with resume-vs-job omission analysis (`TC-M04-F04-02` / full R06C) Pending for M05; live-browser visual/keyboard/accessibility and cross-origin `Retry-After` sign-off deferred; five opt-in backend cases unrun; and concurrent reads racing revocation/expiry untested. The owner also approved a narrow v1 negation bug-fix exception. Fresh gates and the direct bounded review are recorded in [TEST_REPORT](../docs/handover/TEST_REPORT.md) and [REVIEW_REPORT](../docs/handover/REVIEW_REPORT.md). M05 is next, subject to separate approval; production readiness and product-level requirements are not closed.

## M04-F02 — implementation branch

Historical checkpoint: F01 had merged and F02 was then local. F02 and F03 have since merged; see the F04 record above.

## M04 LLD and slice plan — historical documentation branch

The owner authorized a docs-only M04 design change from `main` at `ed9344db684d54e3531ae8bb41f9041e3579ae21`. The [M04 LLD](../docs/lld/M04_ELIGIBILITY_MATCHING.md) records the three owner-locked decisions, module/API boundaries, model, threat controls, and F01–F04 plan. `TC-M04-*` rows are all Pending. No application code, schema, generated contract, dependency, test result, or M04 implementation evidence is claimed by this planning branch. The documentation branch and PR are subject to review; M04 implementation requires separate authorization.

## M03-F04 — Closed for Local MVP on the closure branch

The owner directed closure with four explicit deferrals: the HTTP operator trigger; live external Greenhouse fetches until employer/terms permission is recorded; M02/M03 live-browser visual/keyboard/accessibility sign-off; and unexercised timing/concurrency boundary-plus-one tests and five opt-in backend cases. The CLI remains capable of live egress, so fixture-only use is an operating restriction. `TC-M03-F02-02`, `TC-M03-F02-04`, `TC-M03-F03A-01` and the full `TC-M03-F04-01` remain Pending. Product R01-R14 and R06C remain Pending.

On `feature/m03-f04` from `f8e159c5f9ceaff59812c96387ca92518c0d70ca`, the focus-listener race has a deterministic regression; ten consecutive session runs, Gate A, Gate B, dependency audits and a separate migrated-schema/M02-sentinel round trip passed. See [TEST_REPORT](../docs/handover/TEST_REPORT.md) for counts, skipped cases and commands. The closure branch has not yet been merged; its hosted checks and independent handover review remain pending. Compare the branch with `git diff --stat main...HEAD` and identify its commit with `git log main..HEAD`.

## M03-F02 local implementation — historical checkpoint

At this historical checkpoint, owner-authorized `feature/m03-f02` started at `9f2e6d78aaf2b22234554e6d2fb7325e983e1531`. The owner separately directed disabling legacy enabled sources during migration, preserving rows without invented organization data. The adapter, explicit CLI, bounded egress and reconciliation were implemented; no HTTP trigger or later slice was included in that change. F02 subsequently merged as `2d28285`; F03A and F03B also merged. See [TEST_REPORT](../docs/handover/TEST_REPORT.md) and [M03 LLD](../docs/lld/M03_JOB_DISCOVERY.md) for current evidence and residuals.

## Enterprise security CI upgrade — historical checkpoint

The owner authorized `chore/enterprise-security-ci` from `main` at `c75d168922b3113ad6f78be50733ee1fc9e678d5`. The change adds a digest-pinned, offline, Dockerfile-only Trivy gate and upgrades both pnpm setup actions to v6.1.1. The Keycloak Dockerfile explicitly retains its pinned base image's UID 1000. Local scan and validation evidence is in [TEST_REPORT](../docs/handover/TEST_REPORT.md); hosted CI, CodeQL and PR review remain pending at this checkpoint. Compose and built-image scanning remain out of scope. The diff and eventual commit are identifiable with `git diff --stat main...HEAD` and `git log main..HEAD`; R01–R14 and R06C remain Pending.

## M03-F01 local implementation — historical checkpoint

The owner authorized `feature/m03-f01` from `5be0e17be068fcb9140f10d18a785e10e0462e5b`. Catalog schema, offline fixture ingestion and verified read APIs are implemented locally; no live egress, operator trigger, UI or later slice was added. The read-only adversarial review found one low-severity OpenAPI cookie-security declaration gap; the owner authorized its remediation, push and PR creation, but not merge. Remediation tests and earlier isolated tmpfs PostgreSQL results are recorded in [TEST_REPORT](../docs/handover/TEST_REPORT.md). The remedial change has not itself received independent review; merge and owner acceptance remain pending, as do R01–R14 and R06C. The branch diff and local commit are identifiable by `git diff --stat main...HEAD` and `git log main..HEAD`.

## M03 planning - historical documentation checkpoint

The owner authorized an M03 LLD and planning PR from `main` at `9c55b73fa78141dad7d58c30a270bcf9cf8d1dab`, selecting the Greenhouse public Job Board JSON API with explicitly allowlisted board tokens, bounded ingestion and the public `job_catalog` boundary. The owner also selected the F01/F02/F03A/F03B/F04 slice breakdown and an incremental Tailwind v4/shadcn-Radix UI foundation. [M03 LLD](../docs/lld/M03_JOB_DISCOVERY.md) records detailed architecture, security and acceptance cases; [TRACEABILITY](./TRACEABILITY.md#m03-job-discovery-planning) tracks each case as Pending.

No M03 implementation, migration, contract, CI change, live employer-board request, database-container operation or local application test is performed by this planning task. The planned offline secret scan uses a network-isolated scanner container and is not an application test. No specific source token or permission evidence is approved yet. Operator authorization, numerical resource/rate/freshness limits and retention remain open implementation gates. R01-R14 and R06C remain Pending. This planning authorization does not authorize feature work or imply production readiness. The complete documentation diff and commit are identifiable with `git diff --stat main...HEAD` and `git log main..HEAD`.

## M02-F03A/F03B merged; M02 Local MVP release gate
F03A was merged with owner authorization at `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`; post-merge [CI](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52802969735) and [CodeQL](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52802969110) passed. F03B was merged via PR #15 as `30bab4489d5b2a88022c30af9365f2775baea0d7`; its PR CI and CodeQL passed, as did post-merge main [CI](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52816236383) and [CodeQL](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52816236051). F03B added the feature-sliced profile/facts/metadata-evidence UI and 44 deterministic Vitest tests. Its adversarial-review remediations were included in the merged change.

The owner approved M02 closure for the Local MVP with the evidence-sufficiency, hard-delete/retention, historical volume-snapshot waiver, and F03B concurrency/live-browser limitations recorded in the LLD and handover. Fresh Gate A passed all nine requested checks. Gate B passed on a new pinned PostgreSQL 17.12 tmpfs container with zero mounts; the full backend suite passed 193 tests with 5 skips, both migration-guard cases passed, upgrade twice/downgrade passed, and the container was removed. Exact evidence is in TEST_REPORT. Live-browser smoke against the merged F03B UI and real-Keycloak retesting were not performed and are not claimed. Product requirements R01–R14 and R06C remain Pending; production hardening is not implied.

## Quality-tooling branch
Owner authorized tooling only, with no application behavior changes or merge. Historical backend coverage and isolated real-Keycloak browser evidence belong to the preserved work branch, not the clean quality baseline below. On implementation commit `9b25c56acce05219970aa1ca2384d634940a2e06`, [CI run 31](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52475105286) failed the newly enabled Ruff and ESLint checks, while the other jobs passed; [CodeQL run 1](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52475105362) passed with zero open branch alerts. The clean baseline has a temporary, file-scoped exception for one existing auth-shell lint error; its separate Next.js navigation warning remains visible. See `docs/handover/KNOWN_ISSUES.md` and `docs/handover/TEST_REPORT.md`. Existing F01 partial criteria and production decisions remain open.

## M02-F01R clean quality baseline
The local branch `chore/m02-f01r-quality-baseline` was created from `main` at `f559bd2`. It carries only the approved tooling/backend fixes, CI/security automation without a browser job, and M02-F01R handover evidence. It excludes the preserved Gate D harness and Playwright dependency and keeps `apps/web/app/page.tsx` unchanged from `main`. Gate A passed on this branch; exact commands and outcomes are in TEST_REPORT. Gate B is historical evidence from the separate preserved branch and was not rerun here. At that time, F01 partial criteria and product requirements remained unchanged and M02-F02 had not started.

## M01-F03 closure
Status: closed with owner approval on 28 December 2026; ready for M01-F04.

Approved branch/commit: `feature/m01-f03` at `78a17f96aaed091a27b414af2d0d51da9a72bfb0`. The owner confirmed that independent static code review and available runtime evidence support proceeding. This closure records the owner's confirmation; it does not claim that the external reviewer or this closure task reran the runtime suite. The recorded implementation validation remains in `docs/handover/TEST_REPORT.md`; known residual risks remain in `docs/handover/KNOWN_ISSUES.md`.

Final engineering hardening after `7105ec7a` reduced resolver startup, constrained Psycopg to `<3.4` with override regression tests, and removed Starlette's `TestClient` warning without a new dependency. F03 closure is complete, and the approved changes were merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`. F04 was started only from that verified clean baseline.

## M01-F01
Status: implemented, verified and accepted by the owner before F02 authorization.

- Verified environment: Git 2.55.0.windows.3, Node 24.19.0, npm 11.17.0, uv 0.12.3, Docker Desktop 4.103.0, Docker Engine 29.10.2, Docker Compose 5.8.1.
- Global Python 3.14.7 is unchanged.
- uv-managed Python 3.13.15 is active in `.venv`; global Python was not modified.
- pnpm 12.31.0 is pinned and invoked through `npm exec`; pnpm is not globally installed.
- `uv lock --check`, `uv sync --locked --group dev --dry-run`, frozen pnpm install and `npm run check:f01` passed.
- `git check-ignore` confirmed `.venv/`, `node_modules/`, `.env` and `*.log` exclusions.
- Docker CLI, Compose and daemon verified; a disposable `hello-world` container exited successfully. No project infrastructure service was started.
- Local Git worktree is clean and has no remote.
- Baseline commit: `0d29f0b0630e6577b4cf5d2fe61df5f9a756fc68`
- Handover evidence commit: `ad4f3bd91e57b1e014a9cf9320a5ce9d355c3c70`
- Latest F01 commit: `f49a58876746e0ad9465a7f1fe7643abc4f5dfbf`

## M01-F02
Status: implemented, independently reviewed, owner-approved and committed before F03.

- Approved scope: minimal non-business backend and web startup scaffolds; no F03 health endpoints, DB session or migrations.
- Official PostgreSQL 17.12 Alpine multi-platform manifest verified; pinned digest is recorded in ADR-09 and `compose.yaml`.
- Node/Next peer compatibility and project package pins verified via npm metadata; host toolchain remains unchanged.
- PostgreSQL image: official `postgres:17.12-alpine`, manifest digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`.
- Compose valid-environment parsing passed; a temporary env file without `POSTGRES_PASSWORD` was rejected as required.
- All three containers built and ran. PostgreSQL reported 17.12 and healthy; web returned HTTP 200; backend TCP listener accepted connections.
- PostgreSQL sentinel survived forced container recreation and `docker compose down`/up. Test table was removed; named volume remains.
- Application port, network, volume and deferred-service config assertions passed.
- Ignore-rule assertions passed for `.env`, `.venv`, `node_modules`, `.next` and logs. No `.env` exists or is tracked.
- Compose project containers are stopped after verification; named volume is retained.
- All eight F02 tests passed and are recorded in traceability.
- F02 implementation commit: `9bb9fa1a2a1f51718a5769a7c3477273508a1546`.

## M01-F02 owner approval
Status: approved by the owner on 27 December 2026 based on the independent review report and all eight passing acceptance tests.

- Deferred task: F02-LOW-01 container security hardening.
- Scope: add production/deployment read-only root filesystems, dropped Linux capabilities and explicit security options.
- Gate: address and test before production deployment.
- Subsequent F03 security correction: implemented and tested read-only roots, capability restrictions and no-new-privileges for the existing Compose services. Future production configuration must be independently verified before deployment; see TEST_REPORT.

## M01-F03
Status: implemented, validated, independently reviewed and owner-approved for closure on 28 December 2026 at `78a17f96aaed091a27b414af2d0d51da9a72bfb0`. See the closure record above and the evidence boundaries in TRACEABILITY and TEST_REPORT.

- Added validated Pydantic database settings and SQLAlchemy engine/session lifecycle helpers.
- Added `/health/live` and bounded `/health/ready` endpoints.
- Added an empty Alembic baseline revision `0c7a2f6b1d4e`.
- Migrations are explicit and are not executed during application startup.
- PostgreSQL migration testing used isolated database `f03_migration_test_final`; the test database was removed.
- The existing named PostgreSQL volume was preserved.
- Unit tests: 6 passed.
- Ruff: passed.
- Mypy: passed.
- Frontend typecheck: passed.
- Container live/ready smoke tests: passed.
- Isolated Alembic upgrade/downgrade: passed.

F03 closure documentation was committed on `feature/m01-f03` at `655b7f57daba451e5bfb1040d4382f7855f97b8a`; the approved branch was merged to `main` as `ba280084567aa951adee8a6edd47693fe9241fa3`. The F03 branch and merged baseline were verified clean before beginning F04.

## M01-F04
Status: closed with owner approval on 28 December 2026 following independent source code review and reported runtime validation. Approved feature head: `7035bd275a63f89462809e42f836cf6124e01ef5`; merged to `main` at `aa850a851663c86b8e97af0f7b474b1ef31d724d`. The recorded F04 runtime evidence was not rerun during closure.

- Scope and measurable acceptance criteria are recorded in `docs/lld/M01_FOUNDATION.md`.
- FastAPI remains the sole source for route schemas and OpenAPI.
- Generated outputs: `packages/contracts/openapi.json` and `packages/api-client/src/generated.ts`.
- The original seven F04 acceptance criteria pass; the additional TC-M01-F04-08 frontend-resilience criterion also passes. Evidence is in TRACEABILITY and TEST_REPORT.
- Windows and Docker backend suites each passed 50 tests; the approved primary F03 acceptance passed 20 cycles / 1,600 requests without a threshold or cleanup failure.
- Core implementation commit `5240e386977a3d0722e42b0b9d76a34715144076` and targeted hardening commit `cac74a1fb8e34d15bbab85805ddd68c27e0bcb76` are included in the approved head.
- Final targeted work addresses an unbounded/uncaught readiness fetch and a Next.js dev write to the hardened read-only app root. A two-second timeout, runtime response checks, safe fallback and tmpfs-backed generated declaration are covered by production-server fault injection and isolated Compose smoke; this evidence was presented for the owner's approval and was not rerun during closure.

## M01-F05
Status: closed with owner approval on 28 December 2026. The approved feature head `7ec23983b8af086de9f12727af74d3976f22fc05` was merged non-fast-forward to `main` as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`. Local and remote `main` matched at the merge, and post-merge [GitHub Actions run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed all jobs: backend 50 tests plus lint/type/migration checks (81s), frontend/contracts (44s), and dependency/secret scans (31s). The owner reports approval following independent review; this record is not an independent review by this implementation task.

The initial hosted run exposed a CI-only PostgreSQL host-port conflict with the stalled-socket test; binding the service to `127.0.0.1` fixed it. Corrected run 2, documentation run 3, approval-record run 4 and post-merge run 5 passed. The Node.js 20 action-runtime warning, unknown branch-protection enforcement and non-verifying secret scan remain limitations; see KNOWN_ISSUES. F06 starts from verified `main` after this closure.

## M01-F06
Status: closed with owner approval. Approved F06 head `3f497ff7a0644b863445e6a1e8f39ca95eb70a95` was merged non-fast-forward to `main` as `22c48ec4d60e87a321c7986331f78b994b951199`. Post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686) passed all jobs; local and remote `main` synchronized at the merge. The owner reports approval following independent repository review, handover review and successful hosted CI; this record does not claim that this task performed the independent review. The approved M01 merge baseline is `22c48ec4d60e87a321c7986331f78b994b951199`; F06 originated from verified baseline `ee16ca52d429ebb8fec44df143823e6605b270fb`.

- Clean remote clone at the verified baseline; locked Python and pnpm installs, `uv lock --check`, F01 metadata check, Ruff, mypy and OpenAPI/TypeScript current checks passed. Lockfiles were unchanged.
- Windows backend suite: 50 passed in 41.36s against a disposable PostgreSQL 17.12 container published only on loopback; the container was removed.
- Frontend production build, strict typecheck and all 11 readiness integration scenarios passed. Each homepage response was HTTP 200; healthy and recovery returned `ok`; outage/error cases returned `unavailable`; timeout completed in 2,025ms.
- Docker isolated hardening integration: backend 50 passed in 41.26s; all three services met tested read-only, no-new-privileges, non-root and effective-capability checks. PostgreSQL was healthy at 17.12; isolated migrations upgraded twice, downgraded to base and left zero business tables; live remained 200 during outage, ready returned 503 and recovered to 200. The pre-existing `ai-career-agent_postgres_data` volume remained present.
- Current `pnpm api:check` passed; stale OpenAPI and TypeScript negative controls each exited 1. `uv audit` found no known vulnerability/adverse status in 42 packages and `pnpm audit` found none.
- Source review found no confirmed application-code defect. It found README migration instructions that could use the `.env.example` password against a database initialized from `.env`; README now reuses the active Compose environment and documents locked fresh-checkout installs.
- No application source or generated API output was changed. The clean clone was removed after validation; no temporary F06 test artifacts remain in the repository worktree.
- The complete F01-F06 acceptance matrix is in `docs/handover/REQUIREMENTS_TRACEABILITY.md`. Product requirements R01-R14 remain pending. Existing DNS/OS scheduling, Psycopg private-hook, Node action-runtime, branch-protection and secret-scan limitations remain documented.
- At M01 closure, the F06 report and evidence-update commits were verified on the remote branch, hosted runs 7-9 passed, the owner approved F06 closure, and F06 was merged as `22c48ec4d60e87a321c7986331f78b994b951199`. Post-merge run 11 passed. This supersedes the earlier branch-stage note that merge and CI were pending; M02-F01 implementation status is recorded below.

## M01-F06 owner approval

On 28 December 2026, the owner approved M01-F06 for closure following independent repository review, handover review and successful hosted CI verification. The approved feature commit is `3f497ff7a0644b863445e6a1e8f39ca95eb70a95`; [run 9](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52245088015) passed all jobs on that commit. F06 was merged as `22c48ec4d60e87a321c7986331f78b994b951199`; post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686) passed all jobs. The owner’s review is recorded as owner-reported; this task did not perform or attribute a separate independent review.

## M01-F03 external corrective review
Historical status at the corrective-review stage: commit `e0bc294` was pending further review and owner approval. This was superseded by the owner-approved F03 closure above.

- Confirmed: readiness needed an end-to-end three-second guard, pool timeout and stale/query controls.
- Confirmed: SQLAlchemy URLs and Alembic configuration required percent-safe handling.
- Confirmed: database passwords needed masked `SecretStr` handling.
- Confirmed: one session factory should be reused per engine.
- Added repeated isolated migration and pool-exhaustion regressions.
- At the time of that historical report, F03 owner approval had not yet been granted.
- Final pool-validation weakness confirmed and corrected: the prior test used a separate SQLite QueuePool engine; it was replaced with a Docker test holding all five connections in the application's `main.engine`.
- Same-engine pool cycles passed twice: 503 elapsed 3016.9 ms and 3006.1 ms; live remained 200; pool checked-out count returned 0; ready recovered 200.

## M02 identity/profile planning — initial proposal (historical)

Status at the time of this record: architecture proposal prepared for owner review. The later owner approval and F01 implementation state are recorded below.

- Planning branch: `feature/m02-planning`, created from verified `main` tip `080066e6a8aa8fbca3dc587547fa718b4d53ac27`. The approved M01 merge baseline remains `22c48ec4d60e87a321c7986331f78b994b951199`.
- Final M01 closure-doc commit `080066e6a8aa8fbca3dc587547fa718b4d53ac27` was synchronized to `origin/main`; GitHub Actions [run 12](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247477791) completed successfully.
- Initial M02 planning commit `2883b92391fba5bee6b38f37db0e1747bcf7fe4b` was pushed to `origin/feature/m02-planning`; hosted [run 13](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52248819655) passed backend (1m20s), frontend/contracts (41s), and dependency/secret scans (35s). This was repository CI on planning documents, not M02 product acceptance.
- The hosted-evidence documentation commit `5bd0bf3dded756ca49859f19fe3799a160a1ae44` also passed [run 14](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52249136141): backend 1m19s, frontend/contracts 36s, security 29s. These results validate CI on docs-only changes, not M02 feature acceptance.
- The prior planning baseline commit `1dc1077424286c10920fc472b635ecd7104bd246` passed [run 15](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52249533388). This is historical CI evidence for that commit, not validation of the current owner-approved documentation changes.
- Drafted proposed ADR-11, detailed M02 LLD/diagrams/API/schema/security/test plan, feature roadmap, estimates, and M02 planning traceability. Requirements R01-R14 remain product-pending; M02 acceptance IDs are pending implementation and execution.
- Recommendation for owner decision: standards-based OIDC Authorization Code + PKCE, replaceable provider boundary, local issuer/subject mapping, and opaque server-side app sessions. Keycloak is evaluated as a no-license-cost self-host candidate, not selected for production.
- Official Keycloak license/database, OIDC/RFC, Auth0, Clerk, Cognito, and OAuth security sources were consulted. Pricing snapshots are dated and explicitly non-binding; provider, budget, registration, recovery, session limits, profile vocabulary, evidence storage, retention, region, and availability decisions remain open.
- No dependencies, migrations, provider resources, paid services, runtime behavior, or application code were added. Planning acceptance is not feature acceptance and does not imply owner approval.

## M02-F01 owner-approved architecture (historical implementation-stage record)

The owner approved ADR-11 identity decisions for F01 only: OIDC Authorization Code + PKCE (`S256`), local Keycloak through Compose, self-registration with verified-email gating, provider-managed password and recovery, immutable issuer+subject mapping, and opaque PostgreSQL application sessions with 30-minute idle and 12-hour absolute limits. App logout revokes the local session; Keycloak SSO logout is separate. Standard-user MFA is optional; require MFA before introducing privileged application roles.

The finalized owner-approved planning commit `11374ab9e16e03665859b645dd7ce844d13d63a3` passed hosted [run 17](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52252618501) and was merged non-fast-forward to `main` as `e1d99fb50290a0d2dd0ee3e88c21b4cd7bf92737`. The synchronized main baseline `79ed1cb2b52fad5c1394a349aa51288cabba1f7b` passed post-merge [run 18](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52252988388). F01 implementation is on `feature/m02-f01` from approved M01 baseline `0fddc424266e66f198b344ef519c6bca161670c0`; implementation commit `7a57466fe8da40cf4d33b92b372505328a2ed362` and scanner-correction commit `da34ff265959f3192da8c8633cf96129186abbf0` are pushed. It adds local Keycloak/Mailpit, Authlib OIDC, issuer+subject mapping, PostgreSQL sessions, explicit identity migration, auth contracts and a minimal auth UI. The 68-test local backend suite and other local evidence are recorded in TEST_REPORT and `planning/TRACEABILITY.md`. Initial hosted run 52263001458 passed backend/frontend jobs but the secret scanner flagged a credential-free JDBC URL; Compose now uses the pinned provider's supported split DB settings. Corrected hosted [run 52263746062](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52263746062) passed all jobs, including 68 backend tests and the secret scan. Some F01 criteria remain Partial/Pending. Independent review and owner closure approval are still pending. Production identity-provider, region, retention, backups, availability, profile/evidence, account export/deletion and privileged-role decisions remain open.

## M02-F01 owner approval and CI range correction

On 29 December 2026 the owner approved merging `feature/m02-f01` at `71886c3532d113a9f0ad4186304e92fab31d0a0c`. It was merged non-fast-forward as `24dc83472d74d39ca608426d9d58d08b4baacca0`. The review was AI-assisted and did not rerun the test suite; no human independent review is claimed. The development-mode localhost check passed the three fixed auth-error messages and synthetic registration, email verification, sign-in and sign-out.

Post-merge [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed the secret scan: the unchanged full merge range included the previously confirmed credential-free JDBC false positive in `7a57466fe8da40cf4d33b92b372505328a2ed362`. The owner approved a no-exclusion range correction: fix commit `75c515679d742db6644d56a4872f6160010df1d0` passed manual branch [run 28](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471404754), then was merged as `0bf30580f87d3293a5eb083b7164d242ea068363`; main [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908) passed all jobs. A full-history scan will still report that historical finding.

F01 acceptance statuses are unchanged. Browser session-expiry coverage, the unknown pre-clone development-volume state, Keycloak's registration quirk and all production decisions remain open. At the time of this F01 record, F02 had not started and required separate authorization.
