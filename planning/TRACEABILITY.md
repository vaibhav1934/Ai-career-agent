# Requirements traceability
Quality-tooling evidence is recorded separately in `docs/handover/TEST_REPORT.md`; adding tests does not by itself change any F01 acceptance status. The new Ruff and ESLint findings remain open in `docs/handover/KNOWN_ISSUES.md`.
Product requirement tests below remain pending; executed M01 foundation tests are recorded separately. M02-F01 implementation is owner-authorized and locally validated; the feature has not passed independent review or owner closure approval. Its acceptance status is recorded criterion-by-criterion below.
| Requirement | Epic | Test ID | Acceptance | Code/evidence | Status |
|---|---|---|---|---|---|
| R01 | M02 | TC-R01-01 | two-user isolation; no candidate charge | TBD | Pending |
| R02 | M07 | TC-R02-01 | local isolated browser mock | TBD | Pending |
| R03 | M03 | TC-R03-01 | permitted source registry | TBD | Pending |
| R04 | M03 | TC-R04-01 | duplicate ingestion and provenance | TBD | Pending |
| R05 | M04 | TC-R05-01 | unknown sponsorship; explained rank | TBD | Pending |
| R06 | M05 | TC-R06-01 | unsupported fact rejected | TBD | Pending |
| R06C | M04 | TC-R06C-01 | gap categories; learning never becomes claim | TBD | Pending |
| R07 | M05/M06 | TC-R07-01 | no send without exact approval | TBD | Pending |
| R08 | M05 | TC-R08-01 | autosave; edit revokes | TBD | Pending |
| R09 | M06/M07 | TC-R09-01 | unsupported channel manual fallback | TBD | Pending |
| R10 | M06/M08 | TC-R10-01 | manual status; authorized email later | TBD | Pending |
| R11 | M08 | TC-R11-01 | tenant-scoped retrieval | TBD | Pending |
| R12 | M08 | TC-R12-01 | no unsupported causal claim | TBD | Pending |
| R13 | M08 | TC-R13-01 | grounded interview prep | TBD | Pending |
| R14 | All | TC-R14-01 | boundary and regression tests | TBD | Pending |

## M01-F01 proposed tests
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F01-01 | Git worktree exists and has no remote | `git rev-parse --is-inside-work-tree=true`; `git remote -v` empty | Passed |
| TC-M01-F01-02 | `.venv` resolves to Python 3.13.x | `uv run python --version` printed `Python 3.13.15` | Passed |
| TC-M01-F01-03 | Python lock is present and internally consistent | `uv lock --check` passed; `uv.lock` present | Passed |
| TC-M01-F01-04 | pnpm 12.31.0 resolves and workspace lock is present | pnpm reported `12.31.0`; `pnpm-lock.yaml` present | Passed |
| TC-M01-F01-05 | No unapproved infrastructure dependency or application source is introduced | F01 diff and file inventory | Passed; no application source or infrastructure service |
| TC-M01-F01-06 | No project Docker service is started and no application source is added | Final diff and Docker activity | Passed; only disposable `hello-world` smoke test ran |

## M01-F02 acceptance
Results below reflect the executed commands and reviewed F02 records.
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F02-01 | Compose accepts valid config and rejects missing required DB password | Valid example config passed; incomplete temp env rejected naming `POSTGRES_PASSWORD` | Passed |
| TC-M01-F02-02 | DB healthy; backend and web containers running | `docker compose up --build -d`; `docker compose ps`; web HTTP 200 and backend TCP probe | Passed |
| TC-M01-F02-03 | DB accepts connections and is major version 17 | `pg_isready`; SQL reported `170012|17.12` | Passed |
| TC-M01-F02-04 | DB sentinel survives DB container recreation | SQL sentinel read after forced DB container recreation | Passed |
| TC-M01-F02-05 | `down` removes containers but preserves volume and sentinel | `down`/up retained sentinel; temporary table removed; final `down` retained volume | Passed |
| TC-M01-F02-06 | Ports, named volume, networks and deferred-service inventory match design | Rendered Compose JSON assertions passed | Passed |
| TC-M01-F02-07 | Local/build artifacts are ignored and diff is whitespace-clean | `git check-ignore` matched `.env`, `.venv`, `node_modules`, `.next`, `*.tsbuildinfo` and logs; final `git diff --check` passed | Passed |
| TC-M01-F02-08 | Progress and handover contain actual F02 results | Progress, traceability and handover updates reviewed; final diff check passed | Passed |

## M01-F03 acceptance
Historical initial independent review of `cea82b0b021653409356f9f6404036ff901da5b9` reran all six scenarios but returned **FAIL** because F03-MED-01 showed the shared engine applying the readiness statement timeout to ordinary queries. This defect was corrected and independently revalidated later; the owner approved F03 closure and it was merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`.

Corrective validation superseded the defect status, not the historical review: readiness-only transaction-local timeout, stricter-policy preservation and long ordinary queries passed; all 20 approved timing cycles passed, and isolated upgrade/downgrade and outage/recovery passed. The reports below record those historical implementation results.

The final commit-gate regression repeated both Windows and Docker backend suites: 35 passed on each, including stalled DNS and recovery; see TEST_REPORT for commands, warnings and limitations.

Evidence below applies to commit `7105ec7a50e42447e4dca592ba460a93c3bb8b9c` unless labelled otherwise. The 20-cycle primary timing run was executed on the uncommitted corrective working tree that preceded this commit; the five post-commit primary cycles were executed on a clean extract of the commit itself.

| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-01 | Liveness is independent of PostgreSQL | `scripts/f03_hardening_validation.ps1` commit-gate run: stopped DB gave live 200; backend suites returned live 200 during simulated stalled DNS | Passed |
| TC-M01-F03-02 | Ready succeeds when PostgreSQL accepts `SELECT 1` | Commit-gate Compose run: ready 200 initially and after DB restart; backend suites recovered to ready 200 after DNS and pool failures | Passed |
| TC-M01-F03-03 | Ready fails safely when PostgreSQL is unavailable | Commit-gate Compose run and backend suites returned generic 503 for stopped DB, DNS failure and stalled checks | Passed for tested failures |
| TC-M01-F03-04 | Readiness uses an end-to-end three-second timeout | Owner-authorized primary driver: 20 cold/warm Windows/Docker cycles, 80 requests each, zero over 3750 ms; maximum 3119.71 ms. Post-commit investigation: five further Windows cold cycles, maximum 3056.33 ms. Secondary HTTPX is diagnostic only: historical Windows cycles exceeded 3750 ms intermittently (see TEST_REPORT); the post-commit run had 0/5 Windows cycles over, maximum 3474.58 ms, with server-side duration at most 3004.44 ms. | Passed using authorized primary method; diagnostic limitation remains |
| TC-M01-F03-05 | Empty baseline upgrades on a clean isolated database | Commit-gate Compose run: isolated DB upgraded twice to revision `0c7a2f6b1d4e`; zero business tables | Passed |
| TC-M01-F03-06 | Explicit downgrade reaches base with no business tables | Commit-gate Compose run: downgrade to base succeeded; zero business tables | Passed |

The later pool, single-flight, timing, DNS and independent-client sections are historical records of earlier working trees; their "current" wording refers to the time each was recorded. The final open-risk investigation section applies to `7105ec7a`.

## M01-F03 closure and approval

| Gate | Evidence | Status |
|---|---|---|
| Approved branch and commit | Owner-approved F03 branch `feature/m01-f03`, commit `78a17f96aaed091a27b414af2d0d51da9a72bfb0`; branch and SHA were verified before closure. | Verified |
| Independent static review | Owner confirmed that independent static code review was completed and supports proceeding. This repository does not contain reviewer identity or a separate review artifact for the final commit; this closure does not attribute unrecorded findings or claim a new review was run. | Owner-confirmed |
| Runtime acceptance evidence | Prior implementation records report six F03 acceptance criteria passed; Windows and Docker backend suites each passed 49 tests with zero warnings; the approved primary timing run completed 1,600 requests with zero over 3,750 ms and a 3,127.18 ms maximum. See `docs/handover/TEST_REPORT.md` for commands, scope, and limitations. These results were not rerun during closure. | Previously reported; not rerun at closure |
| Owner approval | Owner approved proceeding with F04 on 28 December 2026 based on the independent review and available runtime evidence. | Approved |

Residual compatibility, DNS, CPU-starvation, historical HTTPX diagnostic, and future-production container risks remain documented; approval does not imply those limitations were eliminated. F03 acceptance evidence is historical implementation validation, not a new runtime result from the closure task.

Additional F03 regression evidence collected during F04 on `feature/m01-f04`: the current backend suite passed 50 tests on Windows and 50 in Docker; the 20-cycle primary readiness run passed all 1,600 requests with zero failures or responses above 3,750 ms, and each cycle recovered with no active operation or checked-out connection. This is a later regression check, distinct from the F03 owner approval event.

## M01-F04 OpenAPI and TypeScript integration

F04 core implementation: `feature/m01-f04` commit `5240e386977a3d0722e42b0b9d76a34715144076`; approved feature head: `7035bd275a63f89462809e42f836cf6124e01ef5`. The owner approved F04 closure on 28 December 2026 after independent source code review and reported runtime validation; the branch was merged to synchronized `main` at `aa850a851663c86b8e97af0f7b474b1ef31d724d`. The existing test evidence below was not rerun during closure.

| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F04-01 | Deterministic canonical OpenAPI generated from FastAPI with synthetic, connection-free settings | `pnpm api:generate` ran twice. OpenAPI SHA-256 was `AA7854BABBD429091ED062849C2849F5215617ED655231ED4891D2EBA857BEF4` both times; generated TypeScript SHA-256 was `3D958132E493060971DB4A611478A8A8269A81DF042F25EC73E91BCEA597A65C` both times. | Passed |
| TC-M01-F04-02 | OpenAPI schemas and existing successful/error response contracts are verified | `apps/backend/tests/test_openapi_contract.py`: 1 passed; full 50-test Windows and Docker suites passed. Isolated Compose smoke verified ready 200, and outage/recovery checks verified live 200, ready 503, then ready 200. | Passed |
| TC-M01-F04-03 | TypeScript contract types are generated from OpenAPI and include health success/error responses | `packages/api-client/src/generated.ts` was regenerated from `packages/contracts/openapi.json`; `api:check` passed and frontend strict typecheck compiled the generated paths. | Passed |
| TC-M01-F04-04 | Reusable typed client is consumed by Next.js and typechecks | `@ai-career-agent/api-client` uses generated `paths` with `openapi-fetch`; Next.js `/` uses the client for `/health/ready`. `pnpm --filter career-agent-web typecheck` exited 0; isolated web smoke rendered `Backend readiness: ok`. | Passed |
| TC-M01-F04-05 | Contract drift checks are non-mutating and reject stale outputs | `pnpm api:check` exited 0 for current files. Negative controls for stale OpenAPI and TypeScript temporary outputs each exited 1 without rewriting them; regeneration and check then exited 0. | Passed |
| TC-M01-F04-06 | Compose and restricted-container integration works without touching the development DB volume | Updated `scripts/f03_hardening_validation.ps1` exited 0: web/ready smoke, all three service hardening checks, isolated volume recreation, migration upgrade twice/downgrade, zero business tables, outage/recovery. `ai-career-agent_postgres_data` was present before and after. | Passed |
| TC-M01-F04-07 | Windows and Docker backend regressions pass and approved primary F03 acceptance remains intact | Windows pytest: 50 passed in 50.04 s. Docker harness: 50 passed in 46.78 s. `scripts/f03_acceptance.ps1`: 20 cycles × 80 requests = 1,600; zero request errors, bad responses, >3,750 ms requests or cleanup failures. Maximum end-to-end was 3,189.38 ms; maximum server time 3,051.70 ms; all 20 recovery checks had zero active/checkouts. | Passed |
| TC-M01-F04-08 | Homepage resilience: bounded native timeout; safe server-rendered fallback for unhealthy/unavailable/malformed backend and recovery | Production build passed. `test:readiness` exercised healthy 200, 503, 500, stopped backend, refused port, DNS failure, delayed response/abort, malformed JSON, unexpected JSON structure, invalid configured URL and recovery. Each homepage response was HTTP 200; failures showed only `unavailable`, recovery returned `ok`; final run timeout case finished in 2,027 ms. Isolated Compose after Dockerfile correction rendered `Backend readiness: ok` under existing filesystem/capability restrictions. | Passed |

## M01-F05 CI and security automation

Scope and measurable acceptance criteria are defined in `docs/lld/M01_FOUNDATION.md`. Implementation and local validation are complete on `feature/m01-f05`, based on verified `main` commit `0434ae78c41e42b040fa51cb9e3de20f3644262e`. The corrected hosted workflow passed on `fc6dcdbf89cc04475bb392d3417c9d2ffb5b978a` in [run 2](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918); documentation commit `7ec23983b8af086de9f12727af74d3976f22fc05` passed all three jobs in [run 3](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52240033624). Run 1's CI port collision and correction are recorded in TEST_REPORT. Results below distinguish local checks from hosted workflow evidence.

| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F05-01 | CI triggers, parallel jobs, bounded timeouts, concurrency and lockfile caching | Push triggered [run 2](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918); all three jobs ran independently and passed. Workflow configuration confirms timeouts, concurrency cancellation and lockfile-keyed caches. | Passed |
| TC-M01-F05-02 | Locked backend install, Ruff, strict mypy, complete tests with isolated PostgreSQL | [Backend job](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544845042) passed in 1m21s; 50 pytest tests passed in 38.27s. Local disposable-PostgreSQL suite also passed 50 tests. | Passed |
| TC-M01-F05-03 | Isolated Alembic upgrade twice and downgrade to base | Local disposable-database migration lifecycle passed; the same lifecycle passed in the [backend job](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544845042). | Passed |
| TC-M01-F05-04 | Frozen frontend install, strict typecheck, readiness test and production build | [Frontend/contracts job](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544844880) passed in 44s; frozen install, contract check, build, typecheck and readiness integration test all succeeded. | Passed |
| TC-M01-F05-05 | Automated non-mutating API contract drift check and stale-output negative control | `pnpm api:check` passed locally and in the [frontend/contracts job](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544844880); local stale OpenAPI and TypeScript outputs each exited 1 without modifying generated files. | Passed |
| TC-M01-F05-06 | Python and JavaScript lockfile vulnerability audits | Local `uv audit` found no known vulnerabilities/adverse statuses in 42 packages and pnpm audit found none; both audits passed in the [security job](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544845156), which completed in 34s. | Passed |
| TC-M01-F05-07 | Secret scanning without live credential verification or secret log exposure | Local scans and the network-disabled, non-verifying CI scan passed; [security job](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544845156) succeeded without exposing scanner output. Live credential verification is intentionally not performed. | Passed |
| TC-M01-F05-08 | Immutable full-SHA action pins, least token permissions, no paid service or repository policy change | All `uses:` references are 40-character commit SHAs; workflow token is `contents: read`; no project dependency or repository rule was changed | Local pass |
| TC-M01-F05-09 | Workflow syntax and hosted run evidence with per-job outcomes/durations | Pinned actionlint passed after the port-binding correction. [Hosted run 2](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918) passed in 1m24s; backend 1m21s, frontend 44s, security 34s. Run 1's backend test failure and correction are retained in TEST_REPORT. | Passed |

Owner approval and closure: on 28 December 2026 the owner approved F05 based on independent review and the reported successful hosted validation. Approved head `7ec23983b8af086de9f12727af74d3976f22fc05` passed [run 3](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52240033624) (backend, frontend/contracts and security: 74s, 33s, 39s). The approval-record commit passed [run 4](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241463576); approved F05 was merged to `main` as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`, whose post-merge [run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed backend (50 tests, 81s), frontend/contracts (44s) and security (31s). This records owner-reported review and approval, not a new independent review by this task. Local and remote `main` were synchronized at the merge; see PROGRESS for current branch/baseline state.

## M01-F06 foundation verification and handover

F06 began from verified main baseline `ee16ca52d429ebb8fec44df143823e6605b270fb`; its main-branch [run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744) passed all three jobs (backend 90s, frontend/contracts 40s, security 37s). A clean clone of that baseline was used for the fresh-clone checks. Detailed commands and output are recorded in TEST_REPORT. No application source or generated contract was changed.

| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F06-01 | F05 approval, merge, synchronized main and post-merge CI are verified | Owner-approved F05 head `7ec23983b8af086de9f12727af74d3976f22fc05`; non-fast-forward merge `e309402d7ea49536ff3c2a6426bacd7f19abb78a`; final main documentation tip `ee16ca52d429ebb8fec44df143823e6605b270fb`; runs 5 and 6 passed. Owner-reported independent review is not independently repeated here. | Passed |
| TC-M01-F06-02 | Review F01-F05 and fix only confirmed in-scope defects | Source/tests/config review found no confirmed application-code defect. README's migration instructions incorrectly selected `.env.example` after database initialization with `.env`; corrected to reuse the active Compose environment. Added explicit clean-checkout dependency installation commands. | Passed |
| TC-M01-F06-03 | Clean clone installs locked dependencies without lockfile drift | `git clone --branch main --single-branch ...` at `ee16ca52...`; `uv sync --locked --all-groups`; `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile`; `uv lock --check`; both lockfiles unchanged. | Passed |
| TC-M01-F06-04 | Clean-clone Compose, PostgreSQL, explicit migrations, health, web and volume preservation | `scripts/f03_hardening_validation.ps1`: db healthy, ready HTTP 200, web HTTP 200 with readiness `ok`; PostgreSQL `SHOW server_version` returned 17.12; isolated upgrade twice/downgrade and zero business tables; outage live 200/ready 503 and recovery ready 200; prior development volume still present. | Passed |
| TC-M01-F06-05 | Backend/frontend/contract/security/CI validation has actual outcomes | Windows backend 50 passed in 41.36s; Docker backend 50 passed in 41.26s; Ruff, mypy, frontend typecheck/build/readiness and `pnpm api:check` passed; stale OpenAPI and TS controls each exited 1; `uv audit` and `pnpm audit` reported no known vulnerabilities; hosted F05 runs 5/6 and F06 runs 7/8 passed. | Passed |
| TC-M01-F06-06 | Architecture remains within approved M01 boundaries and risks are retained | Review confirmed modular monolith, FastAPI/OpenAPI source of truth, generated TS client, PostgreSQL Compose and provider independence; no future feature/service was introduced. Residual risks remain in KNOWN_ISSUES. | Passed |
| TC-M01-F06-07 | Complete acceptance matrix maps every F01-F06 criterion and keeps product requirements pending | `docs/handover/REQUIREMENTS_TRACEABILITY.md` now maps implementation, test, actual evidence, status and limitations for all foundation acceptance IDs; R01-R13 remain Pending. | Passed |
| TC-M01-F06-08 | Handover docs, final report, diff and pushed feature branch are verified without claiming independent approval | Handover is pushed; `git diff --check` passed; F06 branch CI runs 7-10 passed; owner approval recorded; non-fast-forward merge `22c48ec4d60e87a321c7986331f78b994b951199` pushed to synchronized `main`; post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686) passed all jobs. | Passed |

### M01-F06 owner approval record

On 28 December 2026 the owner approved F06 closure, stating that independent repository review, handover review and successful hosted CI support approval. The approved F06 head is `3f497ff7a0644b863445e6a1e8f39ca95eb70a95`; [run 9](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52245088015) passed all jobs. This trace records the owner's statement; it does not claim this task performed an independent review. F06 was merged as `22c48ec4d60e87a321c7986331f78b994b951199`, with successful post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686). The approved M01 merge baseline is `22c48ec4d60e87a321c7986331f78b994b951199`.

## M02 planning and approval history

The M02 architecture was prepared on `feature/m02-planning` from approved M01 baseline `22c48ec4d60e87a321c7986331f78b994b951199` and main tip `080066e6a8aa8fbca3dc587547fa718b4d53ac27`. At the planning stage, F01 runtime acceptance was pending; the owner later approved ADR-11 for F01 implementation only, and the current implementation evidence is recorded in the dedicated F01 matrix below. R01 remains pending in the product requirements matrix. F02-F04 remain future, unapproved features.

| Acceptance ID | Parent requirement | Feature ID | Planned implementation location | Associated test/evidence | Current planning evidence | Status | Open limitation/decision |
|---|---|---|---|---|---|---|
| TC-M02-F02-01 | R01, R14 | M02-F02 | Proposed owner-scoped profile/fact/evidence repositories | Two-user direct and nested-ID read/write/delete/link negative tests | Owner-boundary design and test cases specified | Pending | No implementation or runtime evidence |
| TC-M02-F02-02 | R01, R14 | M02-F02 | Verified-principal and owner-scoped resource boundary | Unauthenticated/expired/revoked/CSRF-invalid and Origin checks across future business endpoints | Security test cases specified; F01 owns local auth-session/CSRF baseline | Pending | Production origin topology remains open; F01 local origins are approved |
| TC-M02-F02-03 | R01, R14 | M02-F02 | Proposed composite ownership foreign keys | Duplicate identity and cross-owner relationship database tests | Constraints specified in LLD; no migration created | Pending | Isolated migration tests required after approval |
| TC-M02-F03-01 | R01, R14 | M02-F03 | Proposed profile/fact services and schemas | Approved-field CRUD and provenance preservation | API/schema proposal in LLD | Pending | Profile vocabulary not approved |
| TC-M02-F03-02 | R01, R14 | M02-F03 | Proposed fact verification state | Unconfirmed/insufficient evidence never presented as confirmed | Requirement and negative tests specified | Pending | Evidence and confirmation policy not approved |
| TC-M02-F03-03 | R01, R14 | M02-F03 | Proposed evidence metadata/reference model | Type/size/retention and foreign-owner access checks | File-upload deferred; test gates specified | Pending | Evidence storage and retention decisions open |
| TC-M02-F04-01 | R01, R14 | M02-F04 | Existing FastAPI/OpenAPI and generated client pipeline | `pnpm api:check`; stale-output negative control | Existing M01 contract mechanism identified for reuse | Pending | Run after API implementation |
| TC-M02-F04-02 | R01, R14 | M02-F04 | Explicit Alembic migration workflow | Isolated `upgrade head` twice and documented rollback | M01 migration convention identified; F01 migration is authorized but not yet implemented at this planning stage | Pending | Run after F01 schema implementation |
| TC-M02-F04-03 | R01, R14 | M02-F04 | Compose/clean-clone setup | Synthetic credentials, isolated database, preserve existing volume | M01 isolation/security constraints incorporated; local Keycloak is selected for F01 | Pending | Compose implementation and volume-preservation validation remain outstanding |
| TC-M02-F04-04 | R01, R14 | M02-F04 | CI and handover | Backend/frontend, security, hosted CI, complete evidence | Existing workflow on docs-only commits `2883b92391fba5bee6b38f37db0e1747bcf7fe4b` and `5bd0bf3dded756ca49859f19fe3799a160a1ae44` passed [runs 13](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52248819655) and [14](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52249136141); neither executed M02 feature tests | Pending | No M02 implementation or feature-level CI evidence |
| TC-M02-F04-05 | R01 | M02-F04 | Billing surface/configuration review | Confirm no candidate charges, payment collection, or unapproved paid identity service | Existing owner-funded product constraint and provider cost gate documented | Pending | Verify actual implementation and service configuration after approval |

Planning document review: `ADR-11-IDENTITY.md`, `M02_IDENTITY_PROFILE.md`, backlog and this traceability section exist on `feature/m02-planning`. This planning review does not satisfy M02 feature acceptance or independent review.

## F02-LOW-01 container hardening verification
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F02-SEC-01 | Restrict existing Compose containers without changing topology or persistent volume | `scripts/f03_hardening_validation.ps1`: read-only roots, dropped capabilities, no-new-privileges and non-root PID 1 with zero effective capabilities for all three services; DB startup permits four named capabilities. | Passed on local Docker Desktop; future production configuration requires separate validation |
| TC-M01-F02-SEC-02 | Preserve startup, volume recreation, F03 health and migrations | Same isolated harness: web and ready 200, sentinel survived DB recreation, isolated upgrade twice and downgrade to base, no business tables, outage live 200/ready 503 and recovery 200. | Passed |
| TC-M01-F02-SEC-03 | Retain F03 timing and resolver behavior under hardening | `scripts/f03_acceptance.ps1`: 20 cycles, 1,600 requests, zero above 3750 ms; hardened test-stage backend suite 21 passed, including stalled DNS and shared-pool cleanup. | Passed for tested environments |

## M01-F03 corrective pool validation
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-POOL-01 | `/health/ready` uses the running application's exhausted engine pool | Docker temp-container test held all five `main.engine` PostgreSQL connections, invoked live and ready through `TestClient`, measured 503 recovery and repeated twice | Passed |
| TC-M01-F03-POOL-02 | Ready remains bounded under exhaustion and live remains 200 | Cycles measured 3016.9 ms and 3006.1 ms for 503; live returned 200 in both cycles | Passed |
| TC-M01-F03-POOL-03 | Pool exhaustion has no leak after timed-out checks | Historical sequential test observed `pool.checkedout()` return to 0; it did not establish that background work had drained. | Superseded by concurrent validation below |

## M01-F03 single-flight corrective validation
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-CONC-01 | At least 80 concurrent requests and repeated failures do not accumulate database operations | Synthetic test: two cycles, 80 responses each plus 80 additional cancelled callers per cycle; one submission/open connection per cycle and both connections closed. | Passed in test process |
| TC-M01-F03-CONC-02 | PostgreSQL pool contention remains bounded and recovers | Two 80-request cycles exhaust the actual test-process application engine's five-connection pool; one database check per failure cycle, zero checked out after release, and readiness 200. | Passed in test process |
| TC-M01-F03-CONC-03 | Running Compose backend remains live and recovers | Two in-network 80-request paused-database cycles returned 503; live 200, recovery 200 in 28.0/26.0 ms; stopped DB also gave live 200 and ready 503, then recovered. | Passed in-network; Windows-host timing attempt failed as recorded in TEST_REPORT |
| TC-M01-F03-CONC-04 | Late failures are observed without exposing details | Synthetic late failures logged only exception type, closed connections and produced no event-loop exception-handler events; Compose logs had no unretrieved-future event. | Passed for tested failures |

## M01-F03 timing and shutdown investigation
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-TIMING-01 | Locate latency in five 80-request runs from each client location | Current Windows cycles had 76, 16, 67, 66 and 30 requests over 3750 ms; all five Docker cycles met it. Pre-send maximum 5661.29 ms; server maximum 3003.10 ms. Full distributions in TEST_REPORT. | Measured; Windows threshold failed all five cycles |
| TC-M01-F03-TIMING-02 | Bound background checks and verify recovery | Ten paused-DB cycles: peak one check, one checked-out connection; after unpause, zero active and checked out, readiness 200. | Passed for recoverable pauses |
| TC-M01-F03-TIMING-03 | Recovery and graceful shutdown with a stalled operation | After the resolver correction, simulated stalled DNS returned generic 503, released its child and checkout, recovered and shut down in 3734.7 ms; paused-DB production-backend shutdown completed in 3201.5 ms. Both exited 0 with shutdown-complete logs. | Passed for tested stalls; OS-level and custom-NSS limits remain |
| TC-M01-F03-TIMING-04 | Bound and release readiness I/O without changing the application pool | Corrected host and test-stage suites: 14 passed each; real stalled-query regression returned 80 generic 503s, one check and zero checked-out connections. Ten raw-TCP outage cycles recovered after unpause with at most one check. | Passed for tested I/O |
| TC-M01-F03-DNS-01 | Bound a stalled resolver, release shared-pool resources and recover without a new pool | Owner-approved subprocess integrated with shared pool; 20 backend tests passed on host and in container; two 80-request stalled-DNS cycles per suite, additional three runtime cycles, shutdown and TLS tests passed. | Passed for tested cases; custom-NSS and private-driver-API risks remain |

## M01-F03 independent client investigation
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-TIMING-01 | Locate latency in repeated 80-request runs from both client locations | Twenty non-HTTPX cold/warm Windows/Docker cycles had zero requests over 3750 ms. Five new Windows HTTPX cycles had 43/74/45/27/1 over; all five Docker HTTPX cycles had zero. Full E2E distributions and component timings in TEST_REPORT. | Measured; original Windows HTTPX criterion failed |
| TC-M01-F03-TIMING-02 | Bound background checks and verify recovery | Twenty alternate-client cycles each submitted and started one check, peak one, with zero active/checkouts after completion and ready 200 after DB restore. | Passed for tested pauses |
| TC-M01-F03-TIMING-03 | Recovery and graceful shutdown with a stalled operation | Three simulated DNS stall cycles recovered; separate DNS and PostgreSQL stall shutdowns exited 0 in 3694.77/3301.28 ms with shutdown-complete logs. | Passed for tested stalls, not a universal OS guarantee |
| TC-M01-F03-DNS-01 | Bound stalled DNS and verify cleanup | Corrected tests force a synthetic hostname and assert resolver entry; numeric-IP coverage is separate. Current numeric-host and hostname-host suites and container suite passed 21 tests each; repeated stalled DNS recovered and cleaned up. | Passed for tested cases; compatibility risks remain |

## M01-F03 open-risk investigation at `7105ec7a`
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-RISK-01 | Reproduce the historical DNS-recovery 503 from a clean commit | Clean `git archive` extract, hashes verified after runs: 30/30 focused stalled-DNS runs and 5/5 full suites (35 tests) passed; 70 recovery checks took 1718.1-2617.9 ms (minimum margin 382.1 ms). A partial write to the extract's `resolver.py` during recovery reproduced the historical signature 2/2 (child `SyntaxError`, recovery 503). Identical-byte rewrites 3/3 passed. | Not reproduced from unmodified code; consistent with concurrent-edit test interference; historical run cannot be proven retrospectively |
| TC-M01-F03-RISK-02 | Compare Windows HTTPX with server timing | Five paired Windows cycles at `7105ec7a`: primary maximum 3056.33 ms; HTTPX maximum 3474.58 ms, zero over 3750 ms; matched server maximum 3011.08 ms; HTTPX pre-send up to 2464.55 ms with no new connections, client CPU 52-78% and loop lag up to 261.84 ms. Historical failing cycles show pre-send up to 8357.28 ms and server maximum 3003.13 ms. | Excess is client-side; HTTPX/client loop components not separately quantified |
| TC-M01-F03-RISK-03 | Identify test warning source | `starlette/testclient.py:40` warns at import when `httpx2` is absent; reached through `fastapi/testclient.py:1` from `apps/backend/tests/test_health.py:17`. No project code calls a deprecated API. | Identified; test-only dependency deprecation |
| TC-M01-F03-RISK-04 | Inventory private or undocumented Psycopg use | `resolver.py:81-82` private modules; `database.py:34,43` private `_connect_attempt`; `database.py:45-58` undocumented `Connection.wait` override that calls `close()`. Tests and scripts use none. Lock pins 3.3.11, the latest PyPI release; `pyproject.toml` permits `<4`. | Located; upgrade revalidation required |

## M01-F03 final engineering hardening after `7105ec7a`
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-HARD-01 | Reduce resolver startup without weakening bounds | Stdlib-only child; 30/30 instrumented stalled-DNS runs; recovery check maximum 2617.9 to 1646.2 ms, minimum margin 382.1 to 1353.8 ms; child killed/reaped tests pass | Passed |
| TC-M01-F03-HARD-02 | Preserve Psycopg attempt planning, IPv4/IPv6 and TLS | Parity test vs Psycopg planner (6 cases), numeric IPv4/IPv6/`PGHOSTADDR`/socket no-child tests, mismatched `PGHOSTADDR` rejected; `scripts/f03_tls_validation.ps1` exit 0 | Passed |
| TC-M01-F03-HARD-03 | Cover retained private overrides | Connect-attempt apportioning and stalled-socket close; wait-timeout server cancellation and pool reuse of a healthy connection; both fail when the override is removed; Psycopg `>=3.3.11,<3.4` | Passed |
| TC-M01-F03-HARD-04 | Remove Starlette warning without new dependency or suppression | Tests use httpx `ASGITransport`; Windows 49 passed with 0 warnings; Docker 49 passed with 0 warnings | Passed |
| TC-M01-F03-HARD-05 | Repeat approved outage acceptance after timeout-path change | `scripts/f03_acceptance.ps1`: 1,600 requests, zero over 3750 ms, maximum 3127.18 ms, zero cleanup failures | Passed |

## M02-F01 identity and sessions

The owner approved F01 head `71886c3532d113a9f0ad4186304e92fab31d0a0c`, merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`. The review was AI-assisted and did not rerun the test suite; no human independent review is claimed. `Passed` means the listed criterion's evidence was observed; `Partial` means a stated acceptance element is still unverified. Approval does not change individual criterion statuses. Product requirements R01-R14 remain Pending.

Merge [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed on the historical credential-free JDBC false positive in `7a57466fe8da40cf4d33b92b372505328a2ed362`. Scan-range fix `75c515679d742db6644d56a4872f6160010df1d0` passed branch [run 28](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471404754) and was merged as `0bf30580f87d3293a5eb083b7164d242ea068363`; main [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908) passed. Full-history scanning still reports that historical finding; see TEST_REPORT.

| Test ID | Requirement | Actual implementation/evidence | Status |
|---|---|---|---|
| TC-M02-F01-01 | Verified registration/login maps a user by exact issuer+subject; repeated login reuses identity and email changes do not link accounts. | Identity mapping test confirms same-subject reuse after email change and a distinct user for a different subject using the same email; real synthetic Keycloak registration/login observed. | Passed |
| TC-M02-F01-02 | State, browser binding, nonce, PKCE, issuer, audience, signature, time claims, redirect URI and algorithm failures reject generically; replay is rejected. | `test_oidc_validation.py` exercises the real Authlib callback path with generated synthetic signing keys for the stated negative cases. Each failed callback now returns 302 to the configured web origin with only `auth_error=invalid`, and creates no additional user/session; provider/JWKS outages were separately exercised against stopped local Keycloak in the earlier run. These protocol-negative tokens use local synthetic keys, not Keycloak-signed tokens. | Passed |
| TC-M02-F01-03 | Unverified email is restricted to auth status/logout and cannot access full application functionality. | `test_unverified_session_only_reaches_current_user_and_logout` adds a throwaway `/test-only` route protected by `require_verified_principal`; unverified access is 403, `/me` is allowed, `/csrf` is refused and logout succeeds and revokes the session. No business/profile route was added. | Passed |
| TC-M02-F01-04 | Concurrent first login creates exactly one local user and `(issuer,subject)` identity. | PostgreSQL concurrency test runs two first logins and confirms one user/identity mapping. | Passed |
| TC-M02-F01-05 | Opaque cookie attributes, digest-only storage, token-free URLs/browser/logs, and production Secure behavior are verified. | Cookie test verifies HttpOnly, SameSite, host-only and production Secure; session/CSRF digests are checked. Captured backend logs across a real synthetic login, failed callback and logout (19 relevant lines) contained no full synthetic email, token, code, cookie, CSRF, state, nonce or verifier; browser local/session storage had no token values after login. | Passed |
| TC-M02-F01-06 | Authentication rotates session; 30-minute idle/12-hour absolute expiry, revocation, logout and no absolute extension are enforced. | Tests verify idle renewal, absolute-cap preservation, rejection exactly at idle and absolute expiry, rotation on new login, old-session rejection, revocation and logout. | Passed |
| TC-M02-F01-07 | `/auth/me` returns minimal identity claims; anonymous/expired/revoked are generic 401 and DB outage is generic 503. | `/me` returns only local ID/email/verified/status; anonymous is generic 401; DB failure/outage returns generic 503 and recovered DB returns 200. Invalid-cookie tests for `/me`, `/csrf`, and `/logout` assert the 401 contains a deleting `Set-Cookie`. | Passed |
| TC-M02-F01-08 | Unsafe requests reject invalid CSRF/Origin; credentialed CORS accepts only configured web origin. | Logout tests reject bad CSRF and Origin and revoke on valid request; CORS test checks configured-origin allow/deny. | Passed |
| TC-M02-F01-09 | Provider failure is bounded/generic; active local session lookup does not call Keycloak; provider recovery restores login. | Earlier stopped-Keycloak tests and recovery measurements are retained in TEST_REPORT. After the browser-error change, synthetic provider failures and closed-loopback token/JWKS requests redirect with only `auth_error=unavailable`, create no user/session and remain within the 3.5-second test tolerance. | Passed |
| TC-M02-F01-10 | DB outage/recovery remains safe and `/health/live` stays independent. | Isolated outage: live 200, ready generic 503, authenticated `/me` generic 503 in about 3.16 seconds; `/me` recovered to 200 after DB restart. | Passed |
| TC-M02-F01-11 | Registration/verification mail is local Mailpit-only; password recovery remains provider-managed. | Real synthetic local registration and Mailpit verification observed; password setup/recovery remained provider-managed; realm SMTP points to Mailpit. | Passed |
| TC-M02-F01-12 | Keycloak brute-force controls and bounded application auth rate limits work without raw-IP persistence. | Tests verify application start accepts 10 and rejects 11, callback accepts 20 and rejects 21; rejected browser requests now redirect with `auth_error=rate_limited` and `Retry-After`. HMAC-derived peer storage and the earlier live Keycloak lockout evidence remain recorded in TEST_REPORT. | Passed |
| TC-M02-F01-13 | Callback secrets, tokens, cookies, email, exception/provider payloads are absent from responses and logs. | Auth access filter drops auth URLs; generic provider/database errors do not echo exception detail. Captured backend logs across real synthetic login, failed callback and logout (19 relevant lines) had no matches for full email or token/code/cookie/CSRF/state/nonce/verifier material; `/me` returns no provider tokens. | Passed |
| TC-M02-F01-14 | UI supports login, registration, identity, unverified, logout, expiry, loading, failure and unavailable states without browser token storage. | Earlier real local Keycloak flow covered registration through logout and token-free browser storage. A production-browser check observed all three fixed authentication error messages and retry buttons; an untrusted error value was not rendered. Frontend typecheck/build/readiness smoke passed. | Partial: browser-driven session-expiration and all UI failure/unavailable interactions are not automated. |
| TC-M02-F01-15 | FastAPI contracts and generated TypeScript remain deterministic; stale outputs fail without mutation. | Fresh-clone `pnpm api:generate` and `pnpm api:check` passed. Separate stale OpenAPI and TypeScript controls each exited 1, left the stale file unchanged, and passed after restoration. | Passed |
| TC-M02-F01-16 | Explicit isolated migration upgrade twice/downgrade; no startup migration; Keycloak DB is isolated; existing app volume/data persists. | Isolated migration upgrade twice/downgrade passed again on `safety_pytest`; an earlier synthetic sentinel survived F01 migration. The existing volume remains present and was copied read-only for inspection, but the prior default-name clone started it and no pre-start data baseline exists. | Partial: historical data preservation across that clone attempt cannot be established. |
| TC-M02-F01-17 | Expired OIDC transactions, sessions and rate windows are rejected and removed by bounded cleanup. | Cleanup tests remove expired OIDC transactions/rate windows and expired sessions. | Passed |
| TC-M02-F01-18 | Session lookup overhead is measured and has no IdP request; provider network calls are time-bounded. | Prior 50-lookup measurement with Keycloak stopped: median 10.69 ms/p95 15.13 ms. Stopped-provider token and JWKS failures completed in 37.9 ms and 18.4 ms; real backend callback failed generically in 3035.2 ms, within the 3.5-second test tolerance. Restart recovery was observed. | Passed |
| TC-M02-F01-19 | Real browser flow covers registration, Mailpit verification, login, `/me`, logout and rejection after logout with synthetic credentials. | Manual local browser flow completed registration, Mailpit verification, provider password setup, login, `/me`, logout and generic rejection of old session. | Passed; manual evidence, not an automated browser suite. |
| TC-M02-F01-20 | Existing M01 backend, frontend, readiness, contract, migration and Compose regressions pass. | Latest isolated backend suite: 102 passed, 3 provider-dependent tests skipped; Ruff, format, Mypy, API generation/check, frontend typecheck/build/readiness and complete isolated Compose hardening harness passed. The harness ran 101 tests before the additional contract assertion; earlier dependency audits remain recorded. | Passed |
| TC-M02-F01-21 | Compose topology, container hardening, loopback-only ports, internal SMTP/management ports, separate Keycloak DB/role, secrets and existing volume/data preservation are verified. | Earlier runtime inspection and isolated sentinel evidence remain recorded. A subsequent read-only copy of the existing volume was inspected: its connectable databases contained no user tables or Alembic revision. A separate verified backup was retained; the original was not started or mounted read-write in this task. | Partial: the default-name clone attempt previously started PostgreSQL with mismatched credentials, and no pre-attempt snapshot exists to prove whether data changed. |
| TC-M02-F01-22 | Clean-checkout locked Python/pnpm setup, deterministic contract generation, dependency/secret scans and documented startup work without global installs or lock drift. | Fresh clone at `67d6c3974b9f80fc2e39a03229e76763f3a9e822`: README locked Python/pnpm setup, `pnpm check:f01`, isolated synthetic Compose startup, explicit migration, API generation/check and service probes passed. Python/pnpm audits and CI-pinned TruffleHog changed-history scan passed locally; hosted run 23 passed dependency audits and secret scan. Lockfiles remained unchanged. | Passed |

Database-safety follow-up: pytest requires an explicit `DATABASE_NAME` ending in `_pytest` before collection; the shared destructive fixture also compares resolved and connected names. Against a separate `safety_control` database containing a synthetic sentinel, pytest exited 4 and its schema and sentinel fingerprint were unchanged. A missing name also exited 4. The full isolated backend suite passed 96 tests with 3 opt-in skips; details and the retained backup inventory are in TEST_REPORT. This guard does not replace database isolation, restrict ordinary Alembic commands, or prove historical volume contents.
