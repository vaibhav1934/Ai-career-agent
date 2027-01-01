# Test Report

## Matching accuracy, eligibility clarity, and AGENTS.md (Fix 4A)

Branch `fix/matching-accuracy-and-agents-md` from `main` at `81c483c7124961a1aee05d95e370d1a8a449d8c3`; baseline passed before branching (`Baseline clean; protected ref verified`).

| Check | Actual result |
|---|---|
| Red: `apps/backend/tests/test_job_matching_domain.py` on untouched production code | 18 failed, 57 passed (`Python 3.0` / `zero-downtime` falsely negated; `"Python 3"` / `"Python 3.13"` / `"React 18"` / `"PostgreSQL 17"` rejected by exact `allowed_labels`; `"C++ 20"` / `"C# 12"` unrecognized; new headings ignored; new skill stacks missing). |
| Red: `apps/web/tests/matches.test.tsx` on untouched production code | 1 failed, 39 passed (`shows unknown eligibility without guessing` failed expecting the clarified source-metadata and no-prose-inference explanation). |
| Green: targeted post-edit runs (`test_job_matching_domain.py`, `test_resume_generation_domain.py`, `test_openapi_contract.py`; `test_job_matches.py` schema parity/summary; `matches.test.tsx`) | 113 passed; 2 passed (30 deselected); 40 passed in `matches.test.tsx`. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: uv lock (56 packages), Ruff lint/format (76 files), Mypy (76 files), offline pytest 209 passed (1 deselected), `pnpm api:check` current, web lint/typecheck/build, Vitest 146 passed in 10 files, `test:readiness` HTTP 200. |
| `.\scripts\verify.ps1 -Mode gate-b` | Passed on disposable tmpfs PostgreSQL 17.12: 450 passed, 5 skipped (opt-in Keycloak outage & M02 migration cases), Alembic `upgrade head` twice and re-upgrade succeeded; disposable container removed and verified absent. |

No live browser session or Fix 4B ingestion/search changes were included.

### Fix 4A review follow-up (heading handling)

Baseline passed at `47f9b7a`. Both heading problems also reproduced with `main`'s extractor.

| Check | Actual result |
|---|---|
| Red: new heading tests on unchanged extractor | 13 failed, 75 passed in `test_job_matching_domain.py`: bold headings ignored or leaking, and offer, tech-stack and interview sections classified as mandatory. |
| Green | 120 passed in `test_job_matching_domain.py` and `test_resume_generation_domain.py`. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: 222 backend (1 deselected), 146 web, lint, format, Mypy, contract check, build, readiness. |
| `.\scripts\verify.ps1 -Mode gate-b` | Passed: 463 passed, 5 skipped; migrations upgraded twice and re-upgraded. No downgrade was requested. |

## Structured logging and request correlation

Branch `fix/enterprise-logging-and-request-id` from `main` at `f446896211aa627f749a1beb8e2edafdb47547bc`; baseline passed before branching.

| Check | Actual result |
|---|---|
| Red: new and updated backend tests on unchanged production code (disposable tmpfs PostgreSQL 17.12) | 39 failed (no request ID or JSON lines, plain-text Uvicorn output, secret visible in a traceback, 413 without CORS, SQL values in error text). |
| Red: `apps/web/tests/request-reference.test.tsx` on unchanged code | 7 failed, 1 passed (the malformed-header guard, which cannot fail before references exist). |
| Red: warning-message and configuration-error tests, added after the first Green | 2 failed: a warning message and a malformed encryption key were printed. |
| Guard mutation checks | Removing UUID validation failed the malformed-header test; removing the context reset failed the reset test; both restored. |
| Green | Backend new tests passed; web suite 140 passed in 10 files. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: 177 backend (1 deselected), 140 web, lint, format, Mypy, contract check, build, readiness. |
| `.\scripts\verify.tests.ps1` | All 6 mocked Gate B scenarios passed. |
| `.\scripts\verify.ps1 -Mode gate-b` | First run: 2 failures in existing foreign/absent 404 header comparisons because of the per-request ID; those comparisons now exclude only `x-request-id` and assert it is a unique UUID. Rerun: 416 passed, 5 skipped; migrations upgraded twice and re-upgraded. |
| Backend container via `compose.yaml` under a throwaway project | Read-only container served `/health/live` with `X-Request-Id`; 6 log lines, all JSON, route template only; removed. |

No live login or browser journey was run.

### Stage 2 review fixes

A direct review of `d1d28a0` reported three medium and several low findings. Tests were written first and run against the unchanged production code.

| Check | Actual result |
|---|---|
| Red: backend | 7 failed, 2 passed: WebSocket upgrade URL (and at DEBUG, headers) logged by a real Uvicorn server; busy-port error without exception class or `errno`; startup/shutdown failure messages hidden; mid-body disconnect logged as `ERROR` 500. The 2 passing cases guard that traceback and request strings stay hidden. |
| Red: web | 6 failed, 8 passed: no reference on the unavailable home, profile and jobs banners, the profile conflict, or either session-check match message. |
| Green | 47 request-logging tests and 146 web tests passed. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: 186 backend (1 deselected), 146 web, lint, format, Mypy, contract check, build, readiness. The first two attempts failed on a Ruff and a Mypy error in the new tests. |
| `.\scripts\verify.ps1 -Mode gate-b` | Passed: 425 passed, 5 skipped; migrations upgraded twice and re-upgraded. No downgrade was requested. |
| Rebuilt backend image, read-only with no capabilities | A WebSocket upgrade was handled as HTTP 401 under its route template; an aborted upload logged 499 at `INFO`; no canary or ID in the logs. Container and image removed. |

## Web container startup and match-creation deadlock fixes

Branch `fix/web-container-and-deadlock` from `main` at `0287455516bf417be321f73c485db8fa17029f6c`. Baseline passed on clean `main` before branching.

| Check | Actual result |
|---|---|
| Web image built and started through `compose.yaml` under a throwaway project (`docker compose -p fix-web-<id> up --build --no-deps web`) on random ports | `/`, `/profile`, `/jobs`, `/matches` and `/jobs/[jobId]?runId=` returned HTTP 200; 10 static assets returned 200; configured API URL present in the bundle; no panic lines; `ReadonlyRootfs=true`, `CapDrop=ALL`, `no-new-privileges`, user `node`, no mounts; root filesystem write refused. Containers, networks, volume and image removed. |
| New `web-container` CI job `run:` scripts parsed from `ci.yml` and executed locally with Git Bash | Passed: HTTP 200 on all four pages with hardening assertion. Hosted CI has not run. |
| `test_match_creation_does_not_deadlock_with_fact_insert` before the fix (disposable tmpfs PostgreSQL 17.12) | Failed with `psycopg.errors.DeadlockDetected` on the `candidate_fact` insert. |
| `apps/backend/tests/test_job_matches.py` after the fix (same disposable setup) | 30 passed, including the deadlock and owner-lock serialization tests; concurrency tests also passed on reruns. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: 139 backend tests (1 deselected), 132 web tests, Ruff, format, Mypy, contract check, lint, typecheck, build, readiness. |
| `.\scripts\verify.ps1 -Mode gate-b -DowngradeTarget c13d7b092efa` | Passed: 378 passed, 5 skipped; upgrade twice, downgrade and re-upgrade; disposable container removed. |
| `.\scripts\verify.ps1 -Mode audit` | Passed: no known vulnerabilities (uv and pnpm). |

The five skips are the opt-in Keycloak outage/recovery and dedicated M02 migration tests. No live login or browser journey was run against the rebuilt stack.

### Fail-first (Red/Green) evidence

| Regression check | Red (without fix) | Green (with fix) |
|---|---|---|
| `web-container` CI job scripts, run unchanged from the committed `ci.yml` on random ports | On an export of `main`: verify step exit 22, `curl` received HTTP 500, 31 Turbopack error log lines | `/`, `/profile`, `/jobs`, `/matches` returned 200; exit 0; no Turbopack errors |
| `test_match_creation_does_not_deadlock_with_fact_insert` | With `main`'s `job_matches/service.py`: `DeadlockDetected` | Passed |
| `test_concurrent_match_creation_waits_for_the_owner_lock` (guard; serialization already worked before the fix) | Mutation with the owner lock removed: failed | Passed |

The CI script now probes `${WEB_PORT:-3000}` so it can run beside a host dev server on port 3000; the hosted default is unchanged.

### Direct Stage 2 review

One medium issue was found and fixed: with the pre-change `ai-career-agent-web` image present, `docker compose up` without `--build` reused it, and it exited with `ENOENT mkdir .next/dev` under the new tmpfs layout (the same image returned 200 under `main`'s flags). The CI job now seeds a broken image under the service tag and starts the service without `--build`.

| Check | Actual result |
|---|---|
| Updated `web-container` CI scripts before adding `pull_policy` | Red: Compose reused the seeded image (`exec /stale-image failed`); verify step failed. |
| Same scripts after `pull_policy: build` | Green: image rebuilt; `/`, `/profile`, `/jobs`, `/matches` returned 200. |
| Built image inspection with canary secrets | No canary in image history, env or files; no `.env`, key, `test-results` or `.npmrc` files; `docker stop` in 0.3 s. |
| CI Trivy config scan on branch Dockerfiles; mutation removing `USER node` | Passed; mutation failed with `DS-0002` (HIGH), so CI catches a root web container. |
| `scripts/f03_hardening_validation.ps1` (full Compose stack) | Ready 200, web auth shell 200, backend suite in Linux 378 passed / 5 skipped, db/backend/web hardening verified, volume recreation passed; then failed on its pre-existing stale revision assertion. |
| Deadlock, owner-lock and rate-slot tests repeated 20 times | 60/60 passed. |
| `.\scripts\verify.ps1 -Mode gate-a` and `-Mode gate-b -DowngradeTarget c13d7b092efa` | Passed: Gate A 139 backend (1 deselected) and 132 web tests; Gate B 378 passed, 5 skipped, with downgrade and re-upgrade. |

## Enterprise UI/UX polish — local implementation

The local `feat/enterprise-ui-polish` slice is implementation commit `8fb5a8fee2fdd69a95215b2eed705e4ab3e652c0`. It adds a session-aware shared shell with verified-user navigation, an account/sign-out control, a skip link, and responsive navigation wrapping. It refreshes home/profile/jobs/matches hierarchy and loading, empty, source-metadata, and coverage presentation without changing APIs, contracts, dependencies, or session handling. The app-shell regression checks verified-user navigation and privacy during session revalidation. These are jsdom/component and build checks, not a real-browser E2E, screenshot, visual-regression, or manual accessibility sign-off.

| Exact command | Actual result |
|---|---|
| `$pnpm = '.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe'; & $pnpm --filter career-agent-web exec vitest run tests\app-shell.test.tsx tests\matches.test.tsx tests\jobs.test.tsx tests\profile.test.tsx tests\session.test.tsx --environment jsdom; exit $LASTEXITCODE` | Passed: 99 tests in 5 files. |
| `& '.\scripts\verify.ps1' -Mode gate-a; if (-not $?) { exit 1 }` | Passed: 139 backend tests passed, 1 deselected; 132 web tests passed in 9 files; lock, Ruff, format, Mypy (74 files), contract check, web lint/typecheck/build, and readiness HTTP 200 passed. The existing `agentUpgrade` informational build warning and Node module-type warning appeared. |
| `$pnpm = '.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe'; for ($i = 1; $i -le 3; $i++) { Write-Host "WEB_SUITE_RUN=$i"; & $pnpm --filter career-agent-web test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }` | Three consecutive runs passed, each with 132 tests in 9 files. |

No browser server, live backend, desktop/mobile browser session, screenshots, or network-console checks were run. The reviewable implementation and documentation are on the local feature branch; the owner has not approved or merged this slice. See [KNOWN_ISSUES](KNOWN_ISSUES.md) for deferred browser verification.

## M05-F01 direct Stage 2 review

The direct AI-assisted review started from clean `feature/m05-f01` at `07e413202fccc73025ec7b3f04c778e9dd2e2bce` and compared it with `main` at `b2606e1726873b8b2a0089326396379a30b026ef`. One medium-severity issue was fixed: a classified job requirement was incorrectly reported as unclassified when the profile-to-requirement mapping was uncertain. The flag now reflects extraction classification, independently of profile mapping. Synthetic tampering probes rejected overlapping/missing spans, truncated source offsets and spoofed identity provenance. Empty identity strings are rejected rather than conflated with null. This review is not owner acceptance.

| Exact command | Actual result |
|---|---|
| `& '.\scripts\verify.ps1' -Mode baseline -ExpectedBranch feature/m05-f01 -ExpectedHead 07e413202fccc73025ec7b3f04c778e9dd2e2bce -ExpectedMain b2606e1726873b8b2a0089326396379a30b026ef; if (-not $?) { exit 1 }` | Passed before review and changes. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm05_f01_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_resume_generation_domain.py -q` | Passed 32 tests after the fix. The new targeted regression failed before the fix (1 failed, 31 deselected). |
| `& '.\scripts\verify.ps1' -Mode gate-a; if (-not $?) { exit 1 }` | Passed: 139 backend tests, 1 deselected, including 32 F01 tests; 131 web tests in 8 files. Lock, Ruff, mypy (74 files), contract check, web lint/typecheck/build and readiness HTTP 200 passed. The existing Node module-type warning appeared. |
| `& '.\scripts\verify.tests.ps1'; if (-not $?) { exit 1 }` | Passed 6 mocked Gate B scenarios. The cleanup warnings were expected simulated failures, not real container cleanup events. |

No actual Gate B, hosted CI, integration security review or owner approval was performed during this review. A post-commit secret scan is required separately; no outcome is asserted before it runs. Obtain the actual commit and diff with `git log -1 --format=%H` and `git diff --stat main...HEAD`. All `TC-M05-*` statuses remain Pending.

## M05-F01 local pure-domain implementation

The branch started from clean `main` at `b2606e1726873b8b2a0089326396379a30b026ef`. Synthetic tests cover deterministic snapshots and selection order, span tampering, identity opt-in, bounds, unsafe controls, v1 omission analysis and import boundaries. Snapshot ownership and job-source permission must be enforced by future integration; no authentication, database, PDF or browser behavior is claimed.

| Exact command | Actual result |
|---|---|
| `& '.\scripts\verify.ps1' -Mode baseline -ExpectedBranch main -ExpectedHead b2606e1726873b8b2a0089326396379a30b026ef; if (-not $?) { exit 1 }` | Passed before branch creation; clean branch, HEAD and protected ref verified. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm05_f01_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_resume_generation_domain.py -q` | Passed: 31 tests after the final snapshot provenance change. An initial invocation without `DATABASE_NAME` stopped at the existing test safety guard; no tests ran in that invocation. |
| `& '.\scripts\verify.ps1' -Mode gate-a; if (-not $?) { exit 1 }` | Passed after final code changes: 138 backend tests passed and one deselected, including 31 F01 tests; 131 web tests passed in eight files. Lock, Ruff, mypy (74 files), contract drift, web lint/typecheck/build and readiness HTTP 200 passed. The existing Node module-type warning appeared. |
| `& '.\scripts\verify.tests.ps1'; if (-not $?) { exit 1 }` | Passed six mocked Gate B scenarios. The cleanup warnings are expected simulated failures, not real container cleanup events. |

At the implementation stage, no Gate B, hosted CI, integration security review or independent owner review was performed. A post-commit secrets scan was required separately. Obtain the actual commit and diff using `git log -1 --format=%H` and `git diff --stat main...HEAD`; all `TC-M05-*` rows remain Pending.

## M05 LLD planning branch

Docs-only design and Pending criteria were authored on `docs/m05-lld` from `main` at `ef1691baffc0884270abbdd9886c54943f9a3beb`; no M05 implementation, migration, dependency or generated contract was added. The LLD and planning diff require review and do not establish product acceptance.

| Exact command | Actual result |
|---|---|
| `& '.\scripts\verify.ps1' -Mode baseline -ExpectedBranch main -ExpectedHead ef1691baffc0884270abbdd9886c54943f9a3beb; if (-not $?) { exit 1 }` | Passed before branch creation: branch, HEAD, clean worktree and protected ref verified. |
| `& '.\scripts\verify.ps1' -Mode gate-a; if (-not $?) { exit 1 }` | Passed: uv lock, Ruff, mypy (67 source files), 107 backend tests with one deselected, generated-contract check, web lint/typecheck/build, 131 web tests in eight files and readiness HTTP 200. The existing Node module-type warning appeared. |

These are existing-system regression checks, not M05 acceptance tests. Report the separately executed post-commit secrets scan and PR checks independently; no such result is asserted here before execution. Inspect the final commit and full documentation diff with `git log -1 --format=%H` and `git diff --stat main...HEAD`. M05 criteria, product R06/R06C/R07/R08, M05 review and implementation remain Pending.

## M04-F04 Stage 2 direct adversarial review

The review reproduced a medium-severity regression where affirmative “no less than” and “not only” requirements became uncertain after the F04 negation fix. The correction retains those mandatory classifications and coverage while still recognizing other negative wording in the same bullet.

| Exact command | Actual result |
|---|---|
| `& '.\scripts\verify.ps1' -Mode baseline -ExpectedBranch feature/m04-f04 -ExpectedHead d4bdc2f7d4d21fe9da04f6596d6609c2f0d3f63f -ExpectedMain ca0c9ad27dc57df8ef96f5141d922cc26a3e4c00; if (-not $?) { exit 1 }` | Passed before review changes; branch, HEAD, main, clean worktree and protected ref verified. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm04_f04_review_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_job_matching_domain.py -q` | Passed: 52 focused domain tests. |
| `& '.\scripts\verify.ps1' -Mode gate-a` | Passed after correction: 107 offline backend tests passed and one deselected; 131 web tests passed; lock, lint, formatting, mypy, contract drift, web typecheck/build and readiness passed. Existing Node module-type warning remained. |
| `& '.\scripts\verify.ps1' -Mode gate-b -DowngradeTarget c13d7b092efa` | Passed after correction: 344 backend tests passed, five skipped; isolated PostgreSQL upgrade twice, downgrade and re-upgrade passed. Container `db16be09b9b440a98086ef69d801d81d639b9f8639a6cf5da5548ec8367a62ae` was removed and its absence verified. |

The earlier F04 counts below are historical, before this review correction. The same five opt-in cases and Local MVP deferrals remain; no live-browser or concurrent revocation/expiry read test was performed during this review. The post-commit secrets scan is recorded separately after execution.

## M04-F04 Local MVP release gate

Baseline: `main` at `ca0c9ad27dc57df8ef96f5141d922cc26a3e4c00`, clean, before creating `feature/m04-f04`. The owner approved a narrow rubric-v1 exception after a direct check reproduced `Python is not needed` as a mandatory profile gap. The correction marks recognized negation uncertain and adds targeted regression fixtures. F04 also adds match-request/error log-redaction and list/detail metadata assertions.

| Exact command | Actual result |
|---|---|
| `& '.\scripts\verify.ps1' -Mode baseline -ExpectedBranch main -ExpectedHead ca0c9ad27dc57df8ef96f5141d922cc26a3e4c00; if (-not $?) { exit 1 }` | Passed; branch, HEAD, clean worktree and protected ref verified. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm04_f04_offline_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_job_matching_domain.py -q` | Passed: 48 tests, including negation and zero-denominator regressions. |
| `& '.\scripts\verify.ps1' -Mode gate-a` | Passed after the v1 fix: 103 offline backend tests passed, one deselected; 131 web tests passed in eight files; uv lock, Ruff, mypy, API drift, web lint/typecheck/build and readiness HTTP 200 passed. The existing Node module-type warning appeared. |
| `& '.\scripts\verify.ps1' -Mode audit` | Passed: 55 Python packages audited with no known vulnerabilities or adverse statuses; pnpm audit found no known vulnerabilities. No dependencies changed after this audit. |
| `& '.\scripts\verify.ps1' -Mode gate-b -DowngradeTarget c13d7b092efa` | Passed after the v1 fix and log-test control: 340 backend tests passed, five skipped; isolated PostgreSQL upgrade twice, downgrade and re-upgrade passed. Disposable container `2f342fcb08f640ca5b65a340d42e33523e6f206856bd1414bac500d6aa519fee` was removed and absence verified. |
| `& "$env:USERPROFILE\.copilot\session-state\1199c10e-40c6-4573-8f55-53713c32c38b\files\m04_f02_migration_check.ps1"` | Passed after the v1 fix: one migrated-schema constraint test passed; empty mounts, tmpfs data and loopback binding verified; M02/M03 synthetic sentinels survived downgrade to `c13d7b092efa` and re-upgrade. Container `e33ab3ae56feb33adfa5b5c52b7f5c09adcf3d7e7c856243cd538918b66730fd` was removed in `finally` and absence verified. The script guarded the disposable database, upgraded to `c13d7b092efa`, inserted sentinels, upgraded head twice, set `M04_F02_TEST_MIGRATED_SCHEMA=1`, ran `uv run --locked --no-sync pytest apps\backend\tests\test_job_match_constraints.py -q`, downgraded and re-upgraded. |
| `$pnpm = '.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe'; for ($i = 1; $i -le 3; $i++) { Write-Host "WEB_SUITE_RUN=$i"; & $pnpm --filter career-agent-web test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }` | Three consecutive full web suites passed after the v1 fix: 131 tests in eight files on each run. Finite repetitions do not prove absence of all races. |
| `& '.\scripts\verify.tests.ps1'; if (-not $?) { exit 1 }` | Passed six mocked Gate B scenarios; expected cleanup warnings were from simulated failures. |

Gate B's five skips are three opt-in Keycloak outage/recovery tests and two dedicated M02 migration-database cases; none is claimed passed. Live-browser visual/keyboard/accessibility and cross-origin `Retry-After` sign-off were not performed. Concurrent reads racing revocation, expiry or cleanup remain untested, and the earlier F02 Gate B failure remains unexplained. Full R06C and `TC-M04-F04-02` remain Pending for M05. No protected volume was accessed.

The direct bounded review and owner-approved v1 exception are described in [REVIEW_REPORT](REVIEW_REPORT.md). The final post-commit secrets scan is performed separately and its result is not claimed here before execution. Use `git log -1 --format=%H` and `git diff --stat main...HEAD` for the committed head and complete diff.

## M04-F03 automated adversarial review

The review of `main..227d01a1c80890448644ad6c7da3ca8e3fe786ba` used a security-review agent despite the owner's request for a direct, non-delegated review. It inspected the diff and reported no confirmed security findings, but did not run tests itself; it is not a substitute for the requested direct review or owner approval. It did not independently verify browser behavior or live backend integration. Session revision changes on identity changes, not same-user revalidation; no exploitable impact was established for responses arriving after that revalidation.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch feature/m04-f03 -ExpectedHead 227d01a1c80890448644ad6c7da3ca8e3fe786ba -ExpectedMain e1c432af0106432f8c71f4f35f21212119051ea9` | Passed before review changes; branch, HEAD, main, clean worktree and protected ref verified. |
| `& '.\scripts\verify.ps1' -Mode gate-a; if (-not $?) { exit 1 }; $pnpm = '.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe'; for ($i = 1; $i -le 3; $i++) { Write-Host "WEB_SUITE_RUN=$i"; & $pnpm --filter career-agent-web test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }` | Gate A passed: 96 backend tests passed and one deselected, 130 web tests passed; lock, lint, formatting, mypy, contract drift, typecheck, build and readiness passed. Three further web runs each passed 130 tests in eight files. The existing Node module-type warning appeared. |
| `.\scripts\verify.ps1 -Mode secrets -BaseRef main` | Passed on `227d01a1c80890448644ad6c7da3ca8e3fe786ba`: zero records. |

Inspect the final commit and diff with `git log --oneline main..HEAD` and `git diff --stat main...HEAD`. All `TC-M04-*` rows remain Pending until F04 closure and owner acceptance.

## M04-F03 matches UI — local implementation

The local branch adds a verified-user match launcher and ranked list, optional match explanation on job detail, user-scoped in-memory run metadata, and synthetic UI tests. Snapshot findings remain distinct from current catalog data. Cross-origin `Retry-After` is not exposed by the current CORS configuration, so the UI uses a generic wait message when the browser cannot read that header. The synthetic tests do not verify browser CORS behavior. No backend, contract, or dependency change is included; all `TC-M04-*` rows remain Pending until F04 closure and owner acceptance.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch main -ExpectedHead e1c432af0106432f8c71f4f35f21212119051ea9` | Passed before branch creation; clean baseline and protected ref verified. |
| `.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe --filter career-agent-web exec vitest run tests/matches.test.tsx tests/jobs.test.tsx tests/session.test.tsx --environment jsdom` | Passed: 78 tests in three files. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: lock check, Ruff, mypy (67 source files), 96 backend tests passed and one deselected, generated-contract check, web lint/typecheck/build, 130 Vitest tests in eight files, and production readiness HTTP 200. The existing Node module-type warning appeared. |

Inspect the final commit and changed files with `git log --oneline main..HEAD` and `git diff --stat main...HEAD`. Independent review and F04 closure remain outstanding.
The first secrets scan exited 183 on a synthetic credential-shaped test URL, not a real credential. The fixture was reformulated and the owner explicitly approved amending the unpushed commit; the unsafe-URL test remains in place.

## M04-F02 automated adversarial review

The review of `main..8ce9ebf77960f43df5bfedd54aa9061e37374323` used a security-review agent despite the owner's request for a direct, non-delegated review. It found no confirmed exploitable vulnerability; it did not itself run tests. This is not a substitute for the requested direct review or owner approval. The review identified that existing tests compared 404 bodies but not all headers; the tests now compare status, body and headers for foreign, absent and expired runs and nested jobs, as well as invalid and foreign cursors.

In-flight reads racing source revocation, snapshot expiry or cleanup were not exercised concurrently. Under normal transaction semantics a read started before revocation or expiry can finish afterward; no post-revocation access by a newly started read was established. The original implementation's earlier Gate B failure remains unexplained, as recorded below. All `TC-M04-*` rows remain Pending.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch feature/m04-f02 -ExpectedHead 8ce9ebf77960f43df5bfedd54aa9061e37374323 -ExpectedMain 80a811b7a45d8509e4b5e539f5b51561848cde9b` | Passed before review changes; branch, HEAD, main, clean worktree and protected ref verified. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed after test changes: 96 backend tests passed and one deselected, 91 web tests passed, and lock, lint, formatting, mypy, generated-contract, typecheck, build and readiness checks passed. The existing Node module-type warning appeared. |
| `.\scripts\verify.ps1 -Mode gate-b -DowngradeTarget c13d7b092efa` | Passed after test changes: 332 backend tests passed, five skipped; Alembic upgrade, repeated upgrade, downgrade and re-upgrade passed. Disposable PostgreSQL was removed and its absence verified. The skips cover three opt-in Keycloak outage/restart tests and two tests requiring a dedicated disposable migration-cases database. |

## M04-F02 storage and API — local implementation under review

The local branch adds owner-scoped snapshots and authenticated APIs, explicit migration `3a1cbe40f264`, profile mutation invalidation, bounded cleanup, typed reads and generated contracts. The domain retains rubric v1 and conservatively treats duplicate ambiguous requirements and negated candidate facts as uncertain; positive fact mapping requires an exact normalized vocabulary-alias label. A missing description is distinct from an empty one, and uncertain findings are excluded from coverage denominators. No frontend or dependency change is included. All `TC-M04-*` rows remain Pending until M04-F04 and owner acceptance.

For the committed branch, inspect the exact changes and commit with `git diff --stat main...HEAD` and `git log --oneline main..HEAD`. Independent review and the five opt-in cases below remain outstanding.

The separate migrated-schema exercise used digest-pinned PostgreSQL 17.12 with a fresh generated password, an ephemeral loopback port and tmpfs data. Before starting it, the script verified `.Mounts` was empty, the data path was tmpfs and the binding was loopback-only. It guarded the disposable `m04_f02_migrated_pytest` database, applied `upgrade c13d7b092efa`, inserted synthetic M02 profile and M03 canonical-job sentinels, applied `upgrade head` twice, ran the constraint test with `M04_F02_TEST_MIGRATED_SCHEMA=1`, downgraded to `c13d7b092efa`, and re-upgraded to head. Both sentinels remained after each transition. The exact commands were:

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch main -ExpectedHead 80a811b7a45d8509e4b5e539f5b51561848cde9b` | Passed before branch creation. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: lock check, Ruff, mypy (67 source files), 96 backend tests passed and one deselected, generated-contract drift check, web lint/typecheck/build, 91 Vitest tests and production readiness HTTP 200. The existing Node module-type warning was emitted. |
| `.\scripts\verify.ps1 -Mode gate-b -DowngradeTarget c13d7b092efa` | Passed on standalone rerun: 332 backend tests passed, five skipped; isolated databases passed guards, upgrade twice, downgrade and re-upgrade. Disposable container `a8f7d6d71f4d1c902f4fc7590aafc1cf0ce7a1041cf361686d3081011dbadcf9` was removed and verified absent. See the failed intermediate invocation below. |
| `& "$env:USERPROFILE\.copilot\session-state\1199c10e-40c6-4573-8f55-53713c32c38b\files\m04_f02_migration_check.ps1"` (user-profile prefix redacted) | Passed; the script ran `uv run --locked --no-sync python apps\backend\tests\db_safety.py`, `uv run --locked --no-sync pytest apps\backend\tests\test_job_match_constraints.py -q` (1 passed), and, from `apps\backend`, `uv run --locked --no-sync alembic -c alembic.ini upgrade c13d7b092efa`, `upgrade head` twice, `downgrade c13d7b092efa`, and `upgrade head`. Container `3b39733791520a62950fa3ecbbef6afb17fb41dc83befb205a989d6dd86dcfe3` was removed in `finally` and its absence verified. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm04_f02_offline_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_job_matching_domain.py -q` | 41 passed, including duplicate ambiguity, negated label/detail, missing description and coverage regressions. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:APP_ENV = 'test'; $env:DATABASE_NAME = 'm04_f02_offline_pytest'; $env:DATABASE_USER = 'synthetic'; $env:DATABASE_PASSWORD = 'synthetic'; uv run --locked --no-sync pytest apps\backend\tests\test_job_matches.py apps\backend\tests\test_openapi_contract.py -q -k 'request_body_limit or match_contract'` | Three passed and 30 deselected; verifies streamed 4,096/4,097-byte boundaries and the private OpenAPI security/response contract without a database connection. An initial run without the required synthetic database settings failed at collection and is not counted. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm04_f02_offline_pytest'; $env:F01_KEYCLOAK_OUTAGE_TESTS = '0'; $env:F01_KEYCLOAK_RECOVERY_TESTS = '0'; $env:M02_F03A_MIGRATION_CASES = '0'; uv run --locked --no-sync pytest apps\backend\tests\test_keycloak_outage.py apps\backend\tests\test_profile_migration.py -q -rs` | Five skipped: two require the isolated local Keycloak container stopped; one requires it running after restart; two require the dedicated disposable migration-cases database. No opt-in case was claimed as passed. |
| `& "$env:USERPROFILE\.copilot\session-state\1199c10e-40c6-4573-8f55-53713c32c38b\files\m04_f02_backend_diagnostics.ps1"` (user-profile prefix redacted) | Diagnostic reproduction on a separate empty-mount, tmpfs, loopback-only PostgreSQL ran `uv run --locked --no-sync pytest apps\backend\tests -x -vv`: 332 passed, five skipped. Container `6989068b09d4389046a2b0b2b374627956e7f25eba669439748aabf328e7de69` was removed in `finally` and its absence verified. |

An earlier exercise passed its test and sentinel checks but failed its `finally` cleanup because of Docker template quoting; container `5844ce8714405ce734001b4ef2963ebefd19ba2f9e2821ab199ce59b1964efcf` was subsequently identified by its exact label, removed and verified absent. A second attempt failed its pre-start isolation assertion and removed its container in `finally`. Neither failed attempt is counted as a pass. No protected PostgreSQL volume was accessed.

An intermediate `.\scripts\verify.ps1 -Mode gate-b -DowngradeTarget c13d7b092efa` failed during the backend suite, whose output the verification script withheld. Its disposable container `cb2cc3010046144c8ced3237e2be489a6025177977c97a3bdb30fb9ead58c54e` was removed and verified absent; this invocation is not counted as a pass. The isolated diagnostic rerun passed, so the original failure was not reproduced and its cause remains unknown. Three initial diagnostic container attempts failed their pre-start isolation assertion due to the diagnostic script's inspection parsing and were removed in `finally`.

## M04-F01 pure domain engine — historical implementation checkpoint

The local `feature/m04-f01` implementation adds only the standard-library `job_matching` domain package and offline unit tests. It provides bounded literal extraction, tri-state structured eligibility, candidate-assertion/evidence distinctions, a canonical profile fingerprint, and deterministic ranking. No schema, migration, API route, repository integration, frontend, or dependency change is included. All `TC-M04-*` rows remain Pending until the M04-F04 release gate and owner acceptance.

| Exact command | Actual result |
|---|---|
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm04_domain_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_job_matching_domain.py -q` | Passed: 25 tests. Uses synthetic fixtures and does not connect to a database. |
| `& '.\scripts\verify.tests.ps1'; exit $LASTEXITCODE` | Passed all verification-script tests, including Gate B mock scenarios `none`, `isolation`, `start`, `pytest`, `cleanup`, and `still-exists`. The cleanup and still-exists scenarios deliberately printed their expected simulated cleanup warnings; no real PostgreSQL container was created. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: lock check; Ruff lint/format; mypy (54 source files); 80 backend tests passed and one deselected; OpenAPI/TypeScript contract drift; web ESLint/typecheck/production build; 91 Vitest tests in seven files; production readiness returned HTTP 200. Node emitted the existing module-type warning for `auth-error.ts`. |

## M04-F01 adversarial review follow-up

The review found that several common negative requirement phrasings were absent from the ambiguity markers, so a bullet such as “Python isn't required” could be reported as a confident mandatory requirement. Rubric v1 now marks covered negation forms uncertain. The scan-line guard now uses the same Unicode-aware `splitlines()` boundaries as the parser, preventing Unicode line separators from bypassing the 512-line cap. No dependency, API, migration, or framework integration was added; all `TC-M04-*` rows remain Pending.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch feature/m04-f01 -ExpectedHead 92095b8b9cc3bf91f7cf5eafe40ed5968efe3ede -ExpectedMain d5672a100d2eb6755593efa023c58a38a4ae43f8` | Passed; branch, HEAD, main, protected ref, and clean baseline verified before review changes. |
| `$env:PYTHONPATH = Join-Path (Get-Location) 'apps\backend\src'; $env:UV_OFFLINE = '1'; $env:UV_NO_SYNC = '1'; $env:DATABASE_NAME = 'm04_domain_pytest'; uv run --locked --no-sync pytest apps\backend\tests\test_job_matching_domain.py -q` | Passed: 32 focused tests, including negation and Unicode line-boundary regressions. |
| `& '.\scripts\verify.ps1' -Mode gate-a; exit $LASTEXITCODE` | Passed: 87 backend tests passed and one deselected; Ruff, mypy (54 source files), API drift, web lint/typecheck/build, 91 Vitest tests, and readiness HTTP 200 passed. Node emitted the existing `auth-error.ts` module-type warning. |
| `& '.\scripts\verify.tests.ps1'; exit $LASTEXITCODE` | Passed all verification-script mock scenarios (`none`, `isolation`, `start`, `pytest`, `cleanup`, `still-exists`); simulated cleanup warnings were expected. |

## M03-F04 CI jobs-test follow-up

[Frontend CI job 163943943154](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52952071951/job/163943943154) failed `M03-F03B jobs > shows loading, then an empty page using a no-store request with a signal`: `tests/jobs.test.tsx:82:22` expected one recorded request but found zero (90 passed, one failed). The test assumed that seeing the pending UI meant the mock had already recorded the request. A controlled test-only dispatch gate reproduced the same assertion failure; the test now waits for exactly one recorded request before checking its options. The original hosted log does not reveal the precise scheduling interleaving, and this result does not establish an application defect.

| Exact command | Actual result |
|---|---|
| `gh run view 52952071951 --repo vaibhav1934/Ai-career-agent --job 163943943154 --log-failed` | Inspected the complete failed step, assertion diff and reported stack location. |
| `.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe --filter career-agent-web exec vitest run tests\jobs.test.tsx --environment jsdom -t 'shows loading, then an empty page using a no-store request with a signal'` | With controlled dispatch and the original synchronous count assertion: one failed, 30 skipped; expected one request, received zero. With `waitFor`: one passed, 30 skipped. |
| `for ($i = 1; $i -le 5; $i++) { & '.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe' --filter career-agent-web test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }` | Five consecutive complete suites passed, each 91 tests in seven files. Finite repetitions do not prove absence of all races. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed after the five suites: lock check, Ruff lint/format, mypy (49 files), 55 backend tests (one deselected), API contract drift, web lint/typecheck/build, 91 web tests and readiness HTTP 200. Readiness emitted the existing Node module-type warning. An earlier Gate A invocation was stopped shortly after launch while the five-suite loop was still running; it is not counted as a pass. |

## M03-F04 Local MVP closure branch

The owner directed Local MVP closure with these explicit deferrals: (1) the unimplemented HTTP operator trigger; (2) live Greenhouse fetches until employer/board permission and terms are recorded; (3) M02/M03 live-browser visual, keyboard and accessibility sign-off; and (4) unexercised F02 timing/concurrency boundary-plus-one cases and the five opt-in backend cases below. The existing CLI remains capable of network egress: fixture-only is an operating restriction, not a technical kill switch. `TC-M03-F02-02`, `TC-M03-F02-04`, `TC-M03-F03A-01` and the full `TC-M03-F04-01` remain Pending. Product R01-R14/R06C remain Pending.

The post-merge [frontend CI failure](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52950203983/job/163937704805) was 89 passed and one failed: the session revalidation test observed the old identity still visible. The prior authenticated-only focus listener was registered in a passive effect after the authenticated DOM commit; focus in that interval could be lost. A deterministic layout-effect regression reproduced this race before the fix (one fetch rather than the expected two). The mounted listener now checks the synchronous authenticated ref, and the expiry timer remains conditional on authenticated state. The uninstrumented CI log does not prove which scheduling interleaving occurred in that particular run.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch main -ExpectedHead f8e159c5f9ceaff59812c96387ca92518c0d70ca` | Passed; clean main and protected ref verified. |
| `gh run view 52950203983 --repo vaibhav1934/Ai-career-agent --job 163937704805 --log-failed` | Inspected the failing assertion; the job skipped readiness and ESLint after the failure. |
| `.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe --filter career-agent-web exec vitest run tests\session.test.tsx --environment jsdom -t 'revalidates when focus arrives as the authenticated view is committed'` | Before the fix, failed with one fetch instead of two. |
| `for ($i = 1; $i -le 10; $i++) { & '.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe' --filter career-agent-web exec vitest run tests\session.test.tsx --environment jsdom; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }` | Ten consecutive runs passed, eight tests per run. These finite runs do not prove the absence of all scheduling races. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: uv lock, Ruff, format, mypy (49 files), 55 offline backend tests (one deselected), API drift, web lint/typecheck, Next production/CSS build, 91 web tests in seven files, and production readiness HTTP 200. Readiness emitted the existing Node module-type warning. |
| `.\scripts\verify.ps1 -Mode audit` | Passed: 55 Python packages with no known vulnerabilities or adverse statuses; pnpm audit found no known vulnerabilities. |
| `.\scripts\verify.ps1 -Mode gate-b -DowngradeTarget 4d7b8e3f012a` | Passed: 262 backend tests, five skipped; isolated database guards, upgrade twice, downgrade and re-upgrade passed. Pinned PostgreSQL 17.12 container `04b21e78eb3f45a99268c65d2c73f7a2ab680c19795c8a278ce5edddde63e6ea` passed the script's empty-mount, tmpfs and loopback checks, was removed, and its absence was verified. |
| `uv run --locked --no-sync pytest apps\backend\tests\test_keycloak_outage.py apps\backend\tests\test_profile_migration.py -q -rs` | Five skipped with the reasons below; the three opt-in flags were set to `0`, `PYTHONPATH` to `apps\backend\src`, and `DATABASE_NAME` to `verify_offline_pytest`. |
| `uv run --locked --no-sync python -` with the synthetic script below, `PYTHONPATH=apps\backend\src`, `UV_OFFLINE=1`, `UV_NO_SYNC=1` | Passed: four invalid URL/path/query tokens were rejected before transport; a synthetic external entity was not fetched or expanded, and an unapproved input field was excluded from normalized output. File, socket and URL opens were mocked to fail. |

The five opt-in cases were: `test_token_exchange_fails_generically_while_local_keycloak_is_down` and `test_jwks_fetch_fails_generically_while_local_keycloak_is_down` (each requires the isolated Keycloak container stopped); `test_keycloak_discovery_recovers_after_restart` (requires it running after restart); and the two `test_nonempty_structural_rows_abort_without_modification` parameters `candidate_fact` and `evidence_record` (require the dedicated disposable migration-cases database). These cases were not run during this gate. Historical M02 evidence does not make them fresh F04 passes.

The separate migrated-schema exercise used the same digest-pinned PostgreSQL 17.12 image as Gate B, with a unique random name/label, fresh random temporary password, no image pull, `--tmpfs /var/lib/postgresql/data:rw,size=256m`, and an ephemeral loopback-only port. Before startup, `docker inspect` verified `.Mounts=[]`, the data tmpfs and loopback binding. It used the disposable database `m03_f04_migrated_pytest`, project test settings and the database safety guard. The exact test and migration commands were:

- `uv run --locked --no-sync python apps\backend\tests\db_safety.py`
- From `apps\backend`: `uv run --locked --no-sync alembic -c alembic.ini upgrade f03a24c1b895`; insert a synthetic M02 user/profile sentinel via parameter-free `docker exec ... psql`; `uv run --locked --no-sync alembic -c alembic.ini upgrade head` twice.
- From the repository root with `M03_F01_TEST_MIGRATED_SCHEMA=1`: `uv run --locked --no-sync pytest apps\backend\tests\test_job_catalog_constraints.py -q` — **1 passed** against the migrated schema.
- From `apps\backend`: `uv run --locked --no-sync alembic -c alembic.ini downgrade f03a24c1b895`, then `upgrade head`; `psql` confirmed the synthetic M02 profile sentinel after both operations.

The SQL executed through `docker exec $id psql -U verify -d m03_f04_migrated_pytest -v ON_ERROR_STOP=1 -c $insert` was:

```sql
INSERT INTO app_user (id,email,email_verified,status) VALUES ('00000000-0000-0000-0000-000000000001','synthetic@local.test',true,'active');
INSERT INTO candidate_profile (id,owner_user_id,full_name) VALUES ('00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001','Synthetic');
```

After both downgrade and re-upgrade, `docker exec $id psql -U verify -d m03_f04_migrated_pytest -At -v ON_ERROR_STOP=1 -c $check` ran `SELECT count(*) FROM candidate_profile WHERE id='00000000-0000-0000-0000-000000000002' AND full_name='Synthetic'` and returned `1`.

The supplemental offline script passed to `uv run --locked --no-sync python -` was:

```python
import builtins
import html
import json
import socket
import urllib.request
from dataclasses import asdict
from time import monotonic
from unittest.mock import patch
from job_catalog import egress, greenhouse

for token in ('https://example.invalid/jobs', '../bad', 'board%2fother', 'board?content=false'):
    with patch.object(egress, 'ValidatedTransport') as transport:
        try:
            egress.fetch_board(token, monotonic() + 10)
        except egress.EgressFailure:
            pass
        else:
            raise AssertionError('invalid token accepted')
        transport.assert_not_called()

markup = '<!DOCTYPE x [<!ENTITY xxe SYSTEM "https://example.invalid/fixture">]><p>&xxe; visible</p>'
record = {'id': 1, 'title': 'Synthetic', 'location': {'name': None}, 'content': html.escape(markup), 'absolute_url': 'https://example.invalid/job', 'updated_at': '2026-01-01T00:00:00Z', 'application_questions': 'SENTINEL_NOT_JOB_CONTENT'}
payload = json.dumps({'jobs': [record], 'meta': {'total': 1}}).encode()
with patch.object(builtins, 'open', side_effect=AssertionError('unexpected file access')), patch.object(socket.socket, 'connect', side_effect=AssertionError('unexpected connection')), patch.object(socket, 'create_connection', side_effect=AssertionError('unexpected connection')), patch.object(urllib.request, 'urlopen', side_effect=AssertionError('unexpected URL open')):
    result = greenhouse.normalize_response(payload, 'Synthetic', monotonic() + 10)
assert len(result.jobs) == 1
assert 'SENTINEL_NOT_JOB_CONTENT' not in str(asdict(result.jobs[0]))
assert 'https://example.invalid/fixture' not in (result.jobs[0].description or '')
assert 'visible' in (result.jobs[0].description or '')
print('PASS: four invalid URL/path/query tokens rejected before transport; external entity not fetched or expanded; unapproved input field excluded')
```

Container `2b4fc093093c5ed6bbdd55a1179284884b1d94b05d176c899c61eecef9499052` was removed in `finally` and its absence verified. No protected PostgreSQL volume was accessed. The initial focused Vitest invocation omitted `--environment jsdom` and failed during setup because `HTMLDialogElement` was undefined; the correctly configured command above was then used. The committed-range secret scan and F04 PR hosted checks are post-commit actions; their actual outcomes must be reported separately. Independent handover review, employer-specific permission and live-browser sign-off are not claimed.

The sections below are historical checkpoints, not current branch or acceptance status. Use [TRACEABILITY](../../planning/TRACEABILITY.md#m03-job-discovery-planning) for current case status.

## M03-F03B targeted review and pagination remediation

The requested direct review identified a pagination race: two clicks batched before the disabled state rendered could start two next-page requests, with the second cancelling the first. The list now requests the next page with `cancelRefetch: false`, so an already-running request is reused. The focused synthetic regression initially observed three total requests instead of two; after the fix it passed with one next-page request.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch feature/m03-f03b -ExpectedHead 26080ebdad663ba036adcd9b4470e8de247d6b51 -ExpectedMain e707cfe2e8bf1ab68cfb9e99e3e291bf09e07d62` | Passed; clean branch, HEAD, main and protected ref verified. |
| `.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe --filter career-agent-web exec vitest run tests\jobs.test.tsx --environment jsdom -t 'does not issue duplicate next-page requests'` | Initially failed: three requests rather than two. After the fix, one test passed and 30 were skipped by the selector. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: 55 offline backend tests passed and one deselected; 90 web tests passed; lock, Ruff, mypy, API drift, web lint, typecheck, production build and readiness passed. Readiness emitted the existing Node module-type warning. |

This focused review and synthetic test evidence do not establish full live-browser accessibility, production readiness or owner acceptance. `TC-M03-F03B-01` and `TC-M03-F03B-02` remain Pending. The committed-range secret scan is a post-commit check; inspect the final branch commit and diff with `git log main..HEAD` and `git diff --stat main...HEAD`.

## M03-F03B typed jobs UI — local implementation

The owner authorized local implementation from clean `main` at `e707cfe2e8bf1ab68cfb9e99e3e291bf09e07d62`. The jobs list and detail use the generated client with user-keyed, no-store queries, abort signals and no automatic retries. Revalidation hides results; a synchronous session-identity check fences denial side effects. A 403 triggers session revalidation and blocks automatic refetch until the user retries. A silent refresh that supersedes a visible refresh now completes the revalidation gate. The UI shows the single observation exposed by the API, validates source UUID input and HTTPS navigation, and renders job text as text. No backend, OpenAPI, dependency or lockfile changes were made.

| Exact command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch main -ExpectedHead e707cfe2e8bf1ab68cfb9e99e3e291bf09e07d62` | Passed; branch, HEAD, clean worktree and protected ref verified. |
| `.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe --filter career-agent-web exec vitest run tests\jobs.test.tsx tests\session.test.tsx tests\query-provider.test.tsx tests\profile.test.tsx --environment jsdom` | Passed: 60 tests in four files at that point. |
| `.\node_modules\.verify-tools\node_modules\pnpm\pnpm.exe --filter career-agent-web exec vitest run tests\jobs.test.tsx --environment jsdom` | Latest focused run passed: 30 tests. An earlier run passed 28 tests. |
| `.\scripts\verify.ps1 -Mode gate-a` | Final run passed: 55 offline backend tests passed and one deselected; 89 web tests passed in seven files; uv lock, Ruff, mypy, API contract drift, web lint, typecheck, production build and readiness passed. Readiness returned HTTP 200 and emitted the existing Node module-type warning. Earlier Gate A runs also passed. |

The first focused jobs run had one failing test because its accessible-name assertion normalized multiline hostile text incorrectly; the assertion was corrected. An initial lint run identified a render-prop/ref rule violation and a later run reported an unused test import; both were corrected before Gate A. The first `.\scripts\verify.ps1 -Mode secrets -BaseRef main` returned scanner exit 183: one URI-detector finding in a synthetic unsafe-URL test fixture, confirmed using redacted metadata only. The owner authorized amending the unpushed commit; the test constructs the same synthetic URL without a credential-shaped literal. The required post-amend scan result is reported separately.

Tests use synthetic responses and jsdom; they do not establish full live-browser accessibility or visual regression coverage. Independent review, owner acceptance, source permission and F04 remain pending; `TC-M03-F03B-01`, `TC-M03-F03B-02` and product requirement statuses remain Pending. Inspect the final commit and diff with `git log main..HEAD` and `git diff --stat main...HEAD`.

## M03-F03A targeted session and visibility remediation

The targeted check found that an authenticated `refresh(false)` retained its prior session and cache on an HTTP/network failure or when the returned identity or verification state changed. It now transitions to unavailable and clears the cache in those cases; a successful same-identity silent refresh and an already-anonymous silent refresh retain their previous behavior. Separately, a browser reproduction showed that existing unlayered input CSS and utility display classes could expose primitives marked `hidden`. The fix scopes hidden-attribute rules to the new primitives and preserves `hidden="until-found"`; it also restores the `hidden` utility for the new Input within a label.

| Command / check | Actual result |
|---|---|
| Project-local `pnpm --filter career-agent-web exec vitest run tests\ui-foundation.test.tsx --environment jsdom` | The regression initially failed with a hidden button displayed as `inline-flex`; passed after the scoped CSS change. |
| Project-local `pnpm --filter career-agent-web exec vitest run tests\query-provider.test.tsx --environment jsdom` | The initial silent HTTP-failure and changed-user cases failed against the earlier code. |
| Project-local `pnpm --filter career-agent-web exec vitest run tests\query-provider.test.tsx tests\ui-foundation.test.tsx tests\session.test.tsx --environment jsdom` | Passed 20 tests after the fixes; further expiry and disabled-asChild tests are included in Gate A below. |
| Browser computed-style check using synthetic markup and the scoped selectors | All eight tested hidden button, link, badge, input and container cases computed to `display: none`. This was a targeted check, not a complete M02 visual/accessibility assessment. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: 55 backend tests passed and one deselected; 59 web tests passed; lock, lint, formatting, types, API contract, Next build and readiness passed. Readiness emitted the existing Node module-type warning. |

This targeted work does not establish a complete adversarial review or owner acceptance. Running mutations and arbitrary side effects cannot be cancelled by `cancelQueries`; future query/mutation consumers must prevent stale completions from publishing data across session changes. No audit was rerun because dependencies did not change. The committed-range secret scan is a post-commit check.

## M03-F03A frontend foundation — local implementation

The owner authorized the foundation and subsequently approved the minimal session-provider change needed to cancel and clear query data **before** an identity or verification-state change is published. A real `useQuery` observer test exposed stale data during an earlier provider-only design; that test passed after the session change. Existing M02 CSS rules and other M02 components remain unchanged. No jobs route or navigation was added.

| Command | Actual result |
|---|---|
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: lock check (56 packages), Ruff (49 formatted files), mypy (49 files), 55 backend tests passed and one database-backed test deselected, API contract check, web lint/typecheck/build, 51 web tests, and readiness HTTP 200. |
| `.\scripts\verify.ps1 -Mode audit` | Passed: 55 Python packages with no known vulnerabilities or adverse statuses; pnpm audit found no known vulnerabilities. |
| Project-local `pnpm --filter career-agent-web exec vitest run tests\query-provider.test.tsx tests\ui-foundation.test.tsx tests\session.test.tsx --environment jsdom` | Passed: 14 tests covering the foundation and existing session behavior. An earlier isolation test failed against the discarded provider-only design. |

The generated production CSS was inspected: design-token, button, solid-border and accent-utility markers were present; selected Preflight reset sentinels were absent. An initial check for `--color-ui-accent` failed because `@theme inline` emits the underlying `--ui-accent` reference instead; the corrected check passed. The pnpm add initially inserted a release-age exception for Lucide 1.98.0; it was removed, and age-eligible 1.97.0 was installed without exceptions. pnpm reported the pre-existing ESLint 9.39.3 package as deprecated. Readiness emitted the existing Node module-type warning. Browser visual/accessibility assessment, independent review and owner acceptance remain pending; `TC-M03-F03A-01` and product requirement statuses are not marked passed. The committed-range secret scan is a post-commit check.

## Verification script tooling

The `chore/verify-script` change adds explicit baseline, offline Gate A, disposable-database Gate B, online audit, and committed-range secret-scan modes. It does not change product acceptance or authorize use of protected volumes. Compare the branch with `git diff --stat main...HEAD`; the commit and post-commit results are reported with the PR.

| Command | Actual result |
|---|---|
| `.\scripts\verify.tests.ps1` | Passed six mocked Gate B scenarios: success, unsafe mount, start failure, pytest failure, removal failure, and container still present. These mocks do not validate Docker isolation. |
| `.\scripts\verify.ps1 -Mode gate-a` | Passed: lock check (56 packages), Ruff (49 formatted files), mypy (49 files), 55 backend tests passed and one database-backed test deselected, API contract check, web lint/typecheck/build, 44 web tests, and readiness HTTP 200. |
| `.\scripts\verify.ps1 -Mode baseline -ExpectedBranch chore/verify-script` | Passed on the first tooling commit; clean branch and protected ref verified. |
| `.\scripts\verify.ps1 -Mode gate-b -DowngradeTarget 4d7b8e3f012a` | Passed: 262 backend tests, five skipped; isolated database guards and Alembic upgrade twice, downgrade and re-upgrade passed. The inspected tmpfs-only container was removed and its absence verified. |
| `.\scripts\verify.ps1 -Mode secrets` | Passed on the first tooling commit `8c9c8e6098b203171826f96c9cc5b650864f5575`: zero records. The final committed range requires a fresh scan. |

The first Gate A invocation failed because the pinned project-local pnpm was absent; pnpm 12.31.0 was explicitly installed from the npm cache into ignored `node_modules\.verify-tools`. Two subsequent runs failed because the offline test selection included a database-backed case; the final selection excludes it. The offline flags do not provide an OS-level network sandbox. An initial baseline check using an abbreviated expected HEAD failed because the script compares full hashes; the full-hash check passed. The online audit was not run for this tooling task.

On Windows, if the pinned tool is absent and already cached, explicitly provision it with `npm install --prefix node_modules\.verify-tools --no-save --package-lock=false --offline --no-audit --no-fund pnpm@12.31.0`; the verifier does not install it or pull container images. Gate A requires the existing Python and workspace dependencies. Gate B and secret scanning require their pinned images to be present locally.

## M03-F02 deadline review remediation

The owner authorized shared subprocess supervision for normalization and DNS resolution. Startup and communication run in a daemon worker; a deadline cancellation schedules child termination and pipe cleanup without blocking the caller, with a 0.25-second child wait. The service preserves an existing ingestion error if advisory-lock cleanup fails, invalidating the connection. The rate reservation remains durable; a failed fetch does not reconcile jobs. Daemon workers or pipe closers can remain until a stalled operating-system call returns, and termination failures are logged; this is not a guarantee of an absolute end-to-end deadline or immediate resource reclamation.

| Command | Actual result |
|---|---|
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Passed; 49 files. |
| `uv run --locked mypy apps/backend/src` | Passed; 27 files. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; 49 files. |
| `uv lock --check` | Passed; 56 packages resolved. |
| `uv audit --locked --preview-features audit-command` | Passed; 55 packages, no known vulnerabilities or adverse statuses. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; contracts current. |
| `uv run --locked pytest apps/backend/tests/test_greenhouse.py -q` | Passed; 35 tests offline, with a synthetic test database name and `PYTHONPATH` set. |
| `uv run --locked pytest apps/backend/tests` | Passed against disposable PostgreSQL: 262 passed, 5 skipped in 82.02 seconds. |
| `uv run --locked python apps/backend/tests/db_safety.py` | Exit 0 against the isolated database. |
| `uv run --locked alembic -c alembic.ini upgrade head`, `downgrade 4d7b8e3f012a`, `upgrade head` | All exited 0 from `apps/backend`. |

PostgreSQL used pinned image `postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, loopback port 55747, and disposable container `cdd9ad66666f7c1e2c5d1601e40e447351ab94890c9e2fb23b3485590e5607fc`. Before tests, `.Mounts` was `[]` and the data directory was tmpfs. The exact container was removed and its absence verified; no named PostgreSQL volume was accessed.

The first full suite produced 7 failures because existing tests patched the old subprocess location; these were corrected and the suite rerun. That first run included existing `.invalid` hostname-resolution tests which may have queried the configured DNS resolver; subsequent runs simulate those failures without a live DNS lookup. An initial targeted run failed from missing `PYTHONPATH`; static-check iterations also caught formatting, lint and test-type issues, all corrected before the final passes above. Independent review, owner acceptance, the HTTP trigger and production gates remain pending. The committed-range secret scan and PR are post-commit actions; see the task handover for their actual results.

## M03-F02 local implementation — independent review pending

Baseline: clean `main` at `9f2e6d78aaf2b22234554e6d2fb7325e983e1531`; preserved branch was `d770046e4a98e08d6b216acc4d94d2afcf218ac9`. The owner approved disabling pre-existing enabled sources during migration, without inventing organizations. No existing or backup PostgreSQL volume was accessed, no live Greenhouse request was made by automated tests, and no F03/F04 or HTTP trigger was added. Changes and eventual local commit are inspectable using `git diff --stat main...HEAD` and `git log main..HEAD`.

| Exact command | Actual result |
|---|---|
| `uv lock --check` | Passed; 56 packages resolved. |
| `uv audit --locked --preview-features audit-command` | Passed; no known vulnerabilities or adverse statuses in 55 audited packages. |
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Passed; 48 files. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; 48 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; OpenAPI and TypeScript contracts current, without regeneration. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test` | Passed; 44 tests in 4 files. |
| `uv run --locked python apps/backend/tests/db_safety.py` | Exit 0 against `m03f02_pytest`. |
| `uv run --locked pytest apps/backend/tests -q` | 254 passed, 5 skipped in 86.03 s; the existing opt-in Keycloak and migration cases were not enabled. |
| `M03_F01_TEST_MIGRATED_SCHEMA=1 uv run --locked pytest apps/backend/tests/test_job_catalog_constraints.py -q` | 1 passed against the migrated schema. |
| `$env:PYTHONPATH='apps\backend\src'; uv run --locked python -m job_catalog.cli --help` | Exit 0 from the repository root. Without `PYTHONPATH`, the initial root invocation failed with `ModuleNotFoundError`; the project is not installed as a package. |

Gate B used PostgreSQL 17.12 from digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325` in disposable container `ec3fec7aa8a416f3803c76eaa82d51435cfbd8af580fb35a6ea2fdc593cbbd16`. Before database operations `.Mounts=[]` and `/var/lib/postgresql/data` appeared in `.HostConfig.Tmpfs`; PostgreSQL was published only on loopback. `uv run --project ../.. --locked alembic -c alembic.ini upgrade 4d7b8e3f012a` (from `apps/backend`) preceded synthetic M02/M03-F01 sentinel inserts. `upgrade head` twice, `downgrade 4d7b8e3f012a`, `upgrade head` and `downgrade base` all passed; sentinel SQL confirmed the approved source disablement, M02 profile and F01 source/observation preservation, and F02 defaults. Zero non-Alembic public tables remained. The exact container was removed and its absence verified.

An earlier migration exercise also passed through re-upgrade, but its first re-upgrade sentinel query failed because of PowerShell dollar-quote escaping; a corrected query passed. The first container's removal succeeded, although its initial absence check exited 1 because PowerShell treated Docker's expected not-found stderr as an error; a filtered container listing verified absence. Both issues were corrected in the final exercise above.

The offline transport tests use synthetic responses and a mocked `httpcore2.NetworkBackend`; they exercise DNS/validated IP, TLS hostname/configuration, redirects and denial, no proxy, size and gzip limits, bounded normalization and stale/removed/reactivation. PostgreSQL tests exercise rate reservation, concurrent locks, connection loss, rollback, source revocation and no transaction during fetch. Independent review, owner acceptance, individual board permission, production egress and retention remain open; the HTTP portion of TC-M03-F02-02 remains Pending. Dependency integration relies on a private HTTP transport pool field and the existing Psycopg wait hook. A connection loss during commit can leave an unknown outcome, requiring inspection before retry. The requested pinned offline committed-range secret scan is a post-commit check and its result is reported separately.

## Enterprise security CI upgrade — local validation

The owner authorized `chore/enterprise-security-ci` from `main` at `c75d168922b3113ad6f78be50733ee1fc9e678d5`. The workflow keeps the existing audits, secret scanning and quality checks, updates both pnpm setup actions to v6.1.1, and adds a Dockerfile-only Trivy gate. The scanner uses its image's embedded checks with `--skip-check-update`, no network, a read-only filesystem, unprivileged UID, dropped capabilities, and only the three Dockerfiles mounted read-only. Trivy logs an expected cache-missing error before falling back to the embedded checks; these checks are updated only when the pinned image changes. Compose and built images are not scanned.

The first local scan detected one HIGH `DS-0002` in the Keycloak Dockerfile because it did not declare `USER`. This was a static false positive: `docker image inspect quay.io/keycloak/keycloak:26.8.4@sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165 --format '{{.Config.User}}'` returned `1000`. The Dockerfile now explicitly retains that same user.

| Check | Result |
|---|---|
| Pinned Trivy container, `config --skip-check-update --misconfig-scanners dockerfile --severity HIGH,CRITICAL --exit-code 1 /scan` | Final run exited 0; detected exactly 3 Dockerfiles and reported 0 HIGH/CRITICAL findings. The earlier unmodified Keycloak Dockerfile caused exit 1 and one HIGH finding. |
| Pinned actionlint image against `.github/workflows/ci.yml` | Exit 0; no diagnostics. |
| `git diff --check` | Passed before the documentation update; final check required before commit. |

Hosted CI, CodeQL, the committed-range offline secret scan and PR review are pending at this local-validation checkpoint. No protected PostgreSQL volume was accessed. The branch diff and commit can be inspected with `git diff --stat main...HEAD` and `git log main..HEAD`; no product requirement or production-acceptance status changes.

## M03-F01 OpenAPI review remediation

The read-only adversarial review identified one low-severity contract issue: the job endpoints required verified sessions at runtime but did not declare the cookie requirement in OpenAPI. The owner authorized remediation. FastAPI's `APIKeyCookie` now declares the existing session-cookie name only on the two job routes; `require_verified_principal` remains the runtime enforcement. The generated OpenAPI was regenerated with `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:generate`; the regenerated TypeScript file had no changes.

| Exact command | Result |
|---|---|
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Passed; 42 files. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; 42 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; generated contracts current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test` | Passed; 44 tests in 4 files. |
| `uv run --locked pytest apps/backend/tests/test_openapi_contract.py apps/backend/tests/test_job_catalog.py::test_catalog_openapi_contract apps/backend/tests/test_job_catalog.py::test_catalog_cookie_declaration_keeps_auth_enforcement -q` | Passed; 8 tests, using synthetic offline database settings and mocked session loading. |

Both job endpoints were tested for missing/invalid-session 401, unverified-session 403, and verified-session access; unrelated health/profile OpenAPI operations remain unchanged. The targeted tests did not connect to a database. An initial Ruff run reported three S106 findings for literal synthetic test tokens; the tests were changed to generate them dynamically, and the final check passed. The full backend suite and migration gates below are prior implementation evidence, not reruns for this remediation. Owner acceptance and merge remain pending; the committed-range offline scan and hosted checks are recorded separately after the commit and push.

## M03-F01 local implementation — review pending

Baseline `main` was clean at `5be0e17be068fcb9140f10d18a785e10e0462e5b`; the preserved branch remained at `d770046e4a98e08d6b216acc4d94d2afcf218ac9`. No existing or backup PostgreSQL volume was accessed. The implementation uses synthetic fixtures only; no live source, UI, CLI or operator trigger was implemented.

### Gate A — final source

| Exact command | Result |
|---|---|
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Passed; 42 files. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; 42 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; OpenAPI and generated TypeScript current after `pnpm api:generate`. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test` | Passed: 44 tests, 4 files. |

### Gate B — disposable PostgreSQL

Container `831c290f2c63b6cad15240fa1e2cc553702bf9249544f664a7828a67ae355bbb` used pinned `postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, loopback port `49673` and `--tmpfs /var/lib/postgresql/data:rw,size=256m`. Before database operations, `.Mounts=[]` and `.HostConfig.Tmpfs` contained that data path. The container was removed by its exact ID and verified absent. Synthetic database settings and `PYTHONPATH=apps/backend/src;apps/backend/tests` were set only in command processes.

After migration-environment lint identified an unnecessary assertion, it was replaced with an explicit registration check. Migration verification was repeated on a second disposable container `79d608465cd75633250dab56f715a14c81d06fd26155e86e750d7786ed540ed2`, with the same pinned image and tmpfs configuration, `.Mounts=[]`, loopback port `58138`, and the same isolated migration database name. That container was also removed and verified absent. Migration-environment and revision Ruff lint/format checks passed afterward; the full backend suite above used the first container and the same application/test source.

| Exact command / check | Result |
|---|---|
| `uv run --locked pytest apps/backend/tests -q` | **213 passed, 5 skipped** in 80.50 s. Three skips require real Keycloak; two are opt-in M02 migration cases. |
| `uv run --locked python apps/backend/tests/db_safety.py` | Exit 0 against the separately created `m03_f01_migration_pytest` database. |
| `uv run --locked alembic -c alembic.ini upgrade head` (from `apps/backend`, twice) | Both passed. |
| `M03_F01_TEST_MIGRATED_SCHEMA=1 uv run --locked pytest tests/test_job_catalog_constraints.py -q` (from `apps/backend`) | 1 passed against the migrated schema. |
| `uv run --locked alembic -c alembic.ini downgrade f03a24c1b895` | Passed; all 9 M02 tables and a synthetic profile sentinel remained. Re-upgrade and repeat downgrade preserved the sentinel. |
| `uv run --locked alembic -c alembic.ini downgrade base` | Passed; 0 non-Alembic public tables remained. |

An initial targeted test invocation lacked `PYTHONPATH` and failed import; a subsequent targeted run found one test-data sizing error, corrected before the final passes. The 64 KiB description-byte check was tested at its direct boundary and boundary+1; the 16,000-character limit makes 64 KiB unreachable through a valid Unicode description (maximum 64,000 UTF-8 bytes). Fixture-batch bytes are measured as compact UTF-8 JSON, including field names and nulls; the exact 5 MiB boundary and boundary+1 were tested. A source scan found no Alembic or metadata create/drop calls in backend application source.

Independent review, owner acceptance, push and PR remain outstanding. No live-browser, real-Keycloak, live Greenhouse, SSRF transport, production-retention or F02 freshness verification is claimed. The pinned offline committed-range scan is a post-commit action and its result is reported separately.

## M02-F04 Local MVP release-gate verification

The owner approved M02 closure for Local MVP. F03B had already merged via PR #15 as `30bab4489d5b2a88022c30af9365f2775baea0d7`; PR CI and CodeQL passed, as did post-merge main [CI run 52816236383](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52816236383) and [CodeQL run 52816236051](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52816236051). F03B includes 44 deterministic Vitest tests. Manual live-browser smoke of the merged UI and a real-Keycloak manual retest were not performed during this gate.

### Gate A

Each command below exited 0:

| Exact command | Actual result |
|---|---|
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | All checks passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | 32 files already formatted. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | No issues found in 32 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | OpenAPI contract and generated TypeScript contract current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test` | **44 tests passed** in 4 files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Production build passed. It changed `apps/web/next-env.d.ts`; the tracked pre-build content was restored and verified. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Fixed auth-error mapping and HTTP 200 production auth shell passed. Node emitted the existing module-type warning. |

### Gate B

Used disposable container `m02-f04-gateb-2926de0001cf` from `docker.io/library/postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, published only at `127.0.0.1:55312`, with `--tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,size=512m`. Before any database operation, inspection showed `.Mounts=[]` and `.HostConfig.Tmpfs={"/var/lib/postgresql/data":"rw,noexec,nosuid,size=512m"}`. Three uniquely named `_pytest` databases were created inside this container. No existing or backup PostgreSQL volume was accessed.

| Exact command/check | Actual result |
|---|---|
| `uv run --locked pytest apps/backend/tests -q` | **193 passed, 5 skipped** in 69.96 s. The skips are 3 opt-in Keycloak cases and 2 dedicated migration cases, run separately below. |
| `uv run --locked python apps/backend/tests/db_safety.py` | Exit 0 against `m02_f04_migration_pytest`. |
| `uv run --locked alembic -c alembic.ini upgrade head` (from `apps/backend`, twice) | Both runs exited 0. |
| `uv run --locked alembic -c alembic.ini downgrade base` (from `apps/backend`) | Exit 0; a query found **0 non-Alembic public tables** afterward. |
| `M02_F03A_MIGRATION_CASES=1 uv run --locked pytest apps/backend/tests/test_profile_migration.py -q` | **2 passed** in 13.33 s against `m02_f03a_migration_cases_pytest`. |

The container was stopped with exit 0 and an ID-specific inspect verified it was absent. All session-only synthetic environment variables were cleared. No Compose startup, fresh-clone run, live-browser smoke, or real-Keycloak retest was performed as part of this gate.

### Owner-approved Local MVP decisions and residuals

- `TC-M02-F03-02`: `candidate_confirmed` facts may be used downstream for Local MVP only when clearly labeled as candidate-confirmed and distinct from independent verification; formal evidence-sufficiency rules are deferred to M04/M06.
- `TC-M02-F03-03`: local hard-delete satisfies M02 MVP. Production retention, soft-delete, and object-storage policy are deferred to pre-production hardening.
- `TC-M02-F01-16`/`-21`: the owner accepts the missing historical pre-start volume snapshot as a residual waiver. This does not prove historical data state; the protected volumes were not accessed. Isolated tmpfs/fresh-project validation is the baseline going forward.
- F03B offset pagination with frontend drift detection/deduplication and non-atomic profile PUTs are accepted for single-user Local MVP. Manual live-browser smoke against merged F03B remains deferred and unclaimed.

### Hosted PR #16 checks

On the initial documentation commit `4d930323a8f525bcb229dc7aeead60bc323fd208`, hosted [CI run 52819533491](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52819533491) passed all three jobs: backend quality/tests/migrations; frontend/API contracts; and dependency/secret scans. The frontend job passed API drift, production build, typecheck, component tests, readiness integration, and ESLint. Hosted [CodeQL run 52819533472](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52819533472) passed JavaScript/TypeScript and Python analysis. The initial committed-range offline TruffleHog scan exited 0 with 0 metadata records. Final scan and workflow results for subsequent documentation-only commits are reported with the PR outcome.

M02 is closed for Local MVP only. `TC-M02-F01-14`, `-16`, `-21`, and `TC-M02-F04-03` retain Partial status where evidence is incomplete; product requirements R01–R14 and R06C remain Pending. The fresh Compose/clean-checkout gate was not run here. Production readiness is not implied. The acceptance matrix is in [TRACEABILITY](../../planning/TRACEABILITY.md).

All earlier implementation and validation sections below are historical checkpoints. Their then-current local, pending, or partial statuses were accurate at those checkpoints and are superseded where applicable by PR #15 and the M02-F04 evidence above; their command results remain historical rather than fresh reruns.

## M02-F03B adversarial-review remediation — historical pre-merge checkpoint

The AI-assisted source review of `feature/m02-f03b` at `10da63a84f0095c651ebe99de4a3096ac50abce4` against `main` at `0977a6046bbe2fc7766fc6e77f5dd3678de14be5` returned **FIX BEFORE PUSH** with two high and six medium findings. The owner selected fixes for all findings and chose a frontend-only pagination mitigation. Changes bind profile writes to the displayed session's CSRF token, mask private UI during session revalidation, provide explicit logout retry, separate committed writes from reload failures, guard uncertain outcomes, detect common pagination drift, refresh linked evidence, preserve conflicting profile drafts and show deletion errors inside the dialog.

| Command | Actual result |
|---|---|
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; generated OpenAPI and TypeScript contracts remain current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | Passed without warnings. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test` | Passed: **44 tests in 4 files**, none skipped. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Passed; build-generated changes to `apps/web/next-env.d.ts` were reverted to their pre-build content. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Passed: fixed auth-error mapping and HTTP 200 production auth shell. Node emitted the existing module-type warning. |
| `git diff --check` | Passed. |

These are synthetic, browser-free tests; native dialog focus and keyboard behavior, real identity/provider and PostgreSQL integration, Docker, hosted CI and CodeQL were not run for this remediation. No Docker or protected volume was accessed, and no new commit or push was made. `git diff HEAD` plus `git ls-files --others --exclude-standard` identifies the tracked and untracked changes. Offset paging and profile writes still lack atomic backend consistency guarantees; uncertain creates are not idempotent. See [KNOWN_ISSUES](KNOWN_ISSUES.md). Fresh review and owner approval remain outstanding; no acceptance or product-requirement status changed.

## M02-F03B local implementation — Gate A (historical pre-merge checkpoint)

Branch `feature/m02-f03b` starts at `main` merge `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`. The owner approved the existing PUT/DELETE evidence-link contract after the requested POST conflicted with F03A. The change adds feature-sliced session and profile UI, safe HTTPS rendering, CSRF/session handling, accessible deletion confirmation, component tests and one frontend CI test step. It changes neither backend APIs nor generated contracts. For the complete file-level diff after the local commit, use `git diff --stat 0977a6046bbe2fc7766fc6e77f5dd3678de14be5..HEAD`.

| Command | Actual result |
|---|---|
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; OpenAPI and TypeScript contracts current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | Passed. An earlier run reported two effect-related lint errors; both were corrected without a rule override. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Passed; generated `apps/web/next-env.d.ts` was restored. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test` | Passed: **26 tests in 4 files**, none skipped. An initial run had 14 failures caused by the test setup returning a mock as a cleanup callback; that setup was corrected and the suite rerun. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Passed: fixed auth-error mapping and HTTP 200 production auth shell. Node emitted a module-type warning. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm audit --recursive --audit-level=low` | Passed; no known vulnerabilities found. |

These are synthetic, browser-free tests; no live-browser, backend PostgreSQL, migration, Docker Compose, hosted CI or CodeQL run was performed for F03B. The pinned offline secret scan is to be performed on the final local commit and reported separately. The existing and backup PostgreSQL volumes were not accessed. Independent review, owner approval, F04, production retention and evidence-sufficiency policies remain open. `TC-M02-F03-02` and `TC-M02-F03-03` remain Partial; R01–R14 and R06C remain Pending.

## M02-F03A hosted CI diagnosis and local follow-up

The synthetic userinfo URL is now constructed at runtime; separate username-only and username-plus-password cases still assert rejection. The readiness pool test accepts only the expected PostgreSQL resolution-deadline `OperationalError` in addition to its existing pool timeout. A deterministic SQLAlchemy pre-ping invalidation/reconnect test checks the generic readiness 503 and the expected exception; a negative test ensures other operational errors are not hidden. Production `/health/ready` already catches `SQLAlchemyError`, so no production change was needed.

| Command or check | Actual result |
|---|---|
| `uv run --locked ruff check` | **Failed**, exit 1: three existing findings in `scripts/f03_acceptance_server.py` and `scripts/f03_tls_probe.py`; both files are unchanged from `main`. |
| `uv run --locked ruff format --check` | **Failed**, exit 1: one historical Python code block in this report would be reformatted; the block is unchanged from `main`. |
| `uv run --locked ruff check apps\backend\src apps\backend\tests` | Passed. |
| `uv run --locked ruff format --check apps\backend\src apps\backend\tests` | Passed: 32 files already formatted. |
| `uv run --locked mypy apps\backend\src apps\backend\tests` | Passed: 32 source files checked. An initial invocation using only the two test files failed to resolve project imports; the repository-scoped invocation passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | Passed with one pre-existing Next.js navigation warning. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Passed; the generated `apps/web/next-env.d.ts` was restored if changed. |
| Pinned TruffleHog, offline, read-only, `--no-verification --json`, `main..HEAD` | Squashed code snapshot before this handover update: exit 0, zero metadata records. Final commit must be rescanned. |
| `uv run --locked pytest apps\backend\tests -q` | Final isolated rerun: **193 passed, 5 skipped** in 66.29 s. Three skips require opt-in Keycloak outage/recovery tests; two migration-guard cases were run separately. |
| `uv run --locked python apps\backend\tests\db_safety.py` | Passed against `m02_f03a_migration_pytest`. |
| `uv run --locked alembic upgrade head` twice, from `apps\backend` | Both passed. |
| `M02_F03A_TEST_MIGRATED_SCHEMA=1 uv run --locked pytest apps\backend\tests\test_profile_constraints.py -q` | **1 passed** against the migrated schema. |
| `uv run --locked alembic downgrade a60f2f13d7c9`, from `apps\backend` | Passed; revision and all four F02 profile tables verified. |
| `M02_F02_TEST_MIGRATED_SCHEMA=1 uv run --locked pytest apps\backend\tests\test_ownership_constraints.py -q` | **1 passed** against the downgraded schema. |
| `uv run --locked alembic downgrade base`, from `apps\backend` | Passed; zero non-Alembic public tables remain. |
| `M02_F03A_MIGRATION_CASES=1 uv run --locked pytest apps\backend\tests\test_profile_migration.py -q` | **2 passed** against the dedicated migration-cases database. |

Both database runs used disposable pinned PostgreSQL 17.12 containers, verified `.Mounts=[]` and the data directory as tmpfs, and were removed. The first run's tests and migrations passed (193 passed, 5 skipped), but its wrapper exited 1 because PowerShell treated the expected post-removal `docker inspect` error as terminating; a separate ID-filtered check confirmed removal. The second complete run and its cleanup verification exited 0. No existing or backup PostgreSQL volume was accessed.

The unscoped Ruff failures mean the requested repository-wide Gate A is **not fully passing**, despite the backend-scoped checks passing. Hosted CI and CodeQL were not yet rerun for the final commit at the time of this record. `TC-M02-F01-14`, `-16`, `-21`, `TC-M02-F03-02` and `-03` remain Partial; R01-R14 and R06C remain Pending. No owner approval or merge is implied.

## M02-F03A adversarial-review fixes

The local follow-up aligns the five optional non-null PATCH fields with OpenAPI and generated TypeScript, gives unhandled private API failures a generic no-store 500 with exact-origin CORS, and extracts the confirmation transition into a pure domain function. The prior review also noted that candidate confirmation is not evidence sufficiency and production retention is unresolved; those limitations remain.

Gate A exited 0 for each requested command: `uv lock --check`; `uv run --locked ruff check apps\backend\src apps\backend\tests`; `uv run --locked ruff format --check apps\backend\src apps\backend\tests`; `uv run --locked mypy apps\backend\src apps\backend\tests`; and, using `npm exec --yes --package=pnpm@12.31.0 -- pnpm`, `api:generate`, `api:check`, `--filter career-agent-web lint`, `--filter career-agent-web typecheck`, `--filter career-agent-web exec next build`, and `--filter career-agent-web test:readiness`. The build-generated `apps/web/next-env.d.ts` was restored. The existing Next.js navigation and Node module-type warnings remained.

Gate B ran `uv run --locked pytest apps\backend\tests -q` on disposable PostgreSQL 17.12 at the pinned digest, bound only to loopback, with `.Mounts=[]` and `/var/lib/postgresql/data` on verified tmpfs. The result was **190 passed, 5 skipped** in 86.42 seconds; the three opt-in Keycloak cases and two dedicated migration cases were skipped. Synthetic session keys were cleared and the uniquely named container was removed and checked absent. The protected existing and backup volumes were not accessed. This follow-up did not rerun the separate migration tests recorded below.

The earlier independent review and its two findings were addressed locally; that does not constitute a new independent review or owner approval. `TC-M02-F01-14`, `-16`, `-21`, `TC-M02-F03-02`, and `-03` remain Partial; R01-R14 and R06C remain Pending.

## M02-F03A local implementation and validation

The owner authorized the backend/contracts slice on `feature/m02-f03a` from `main` at `b0b4a78`, including local hard deletion, metadata-only references, the migration guard, exact-origin CORS methods and the `candidate_profile` package name. Independent review and owner approval of F03A are pending. F03B, binary uploads, backend URL fetching and F04 were not implemented.

### Gate A

The following commands ran from the repository root and each exited 0:

| Command | Result |
|---|---|
| `uv lock --check` | Passed. |
| `uv run --locked ruff check apps\backend\src apps\backend\tests` | Passed. |
| `uv run --locked ruff format --check apps\backend\src apps\backend\tests` | Passed; 32 files already formatted. |
| `uv run --locked mypy apps\backend\src apps\backend\tests` | Passed; 32 source files checked. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:generate` | Passed; regenerated OpenAPI and TypeScript from source. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; generated contracts current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | Passed with one pre-existing Next.js navigation warning. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Passed; generated `apps/web/next-env.d.ts` was restored. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Passed; Node emitted a module-type warning. |

### Gate B

The final wrapper exited 0 using a uniquely named disposable PostgreSQL 17.12 container with image `docker.io/library/postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, loopback ephemeral port and `--tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,size=512m`. Before database operations, container inspection showed `.Mounts=[]` and the specified tmpfs. The wrapper created three `_pytest` databases and synthetic session-only keys, set `PYTHONPATH` to `apps\backend\src`, and removed the captured container and cleared session variables in `finally`; an ID-filtered check found no remaining container.

| Command / check | Actual final result |
|---|---|
| `uv run --locked pytest apps\backend\tests -q` | **171 passed, 5 skipped** in 69.81 s. Three skips require opt-in Keycloak outage/recovery tests; two require the dedicated migration-cases database and were run separately below. |
| `uv run --locked python apps\backend\tests\db_safety.py` | Exit 0 against `m02_f03a_migration_pytest`. |
| `uv run --locked alembic upgrade head` twice, from `apps\backend` | Both exit 0. |
| `M02_F03A_TEST_MIGRATED_SCHEMA=1 uv run --locked pytest apps\backend\tests\test_profile_constraints.py -q` | **1 passed** on the Alembic-migrated schema. |
| `uv run --locked alembic downgrade a60f2f13d7c9`, from `apps\backend` | Exit 0; revision `a60f2f13d7c9` and all four F02 profile tables verified. |
| `M02_F02_TEST_MIGRATED_SCHEMA=1 uv run --locked pytest apps\backend\tests\test_ownership_constraints.py -q` | **1 passed** on the downgraded F02 schema. |
| `uv run --locked alembic downgrade base`, from `apps\backend` | Exit 0; non-Alembic public table count 0. |
| `M02_F03A_MIGRATION_CASES=1 uv run --locked pytest apps\backend\tests\test_profile_migration.py -q` | **2 passed** on `m02_f03a_migration_cases_pytest`; nonempty fact/evidence guard and rollback cases. |

The inline `NAME=1` notation above describes process environment variables; on Windows PowerShell they were set with `$env:NAME='1'`. The named existing application and backup volumes were not read or mounted.

An earlier Gate B run before the last changes reported 168 passed and 5 skipped, with individual migration checks passing, but its wrapper exited 1 despite confirming cleanup. A subsequent attempt exited 4 before tests because the backend Python path was omitted; its disposable container was removed. The next full run reported **170 passed, 5 skipped, 1 failed**: `test_application_pool_exhaustion_recovery_is_repeatable` raised a readiness-resolution deadline exception during recovery; its disposable container was removed. The final rerun above passed without changing that existing readiness test. This intermittent result remains a limitation, not proof of a root cause.

`TC-M02-F03-01` is Passed for the observed backend scope; `TC-M02-F03-02` remains Partial pending evidence sufficiency and `TC-M02-F03-03` remains Partial pending production storage/retention policy. The local test pass does not establish hosted CI, real-provider behavior, production deletion policy or independent review. `TC-M02-F01-14`, `-16`, `-21` remain Partial and R01-R14/R06C remain Pending. See [TRACEABILITY](../../planning/TRACEABILITY.md) and [IMPLEMENTATION_STATUS](./IMPLEMENTATION_STATUS.md) for status.

## Previous lifecycle documentation correction

The authoritative Quality E2E Lifecycle Milestone 1 acceptance matrix, superseded retry decision and scheduler assumptions are in [planning/TRACEABILITY.md](../../planning/TRACEABILITY.md#quality-e2e-lifecycle-milestone-1-acceptance). The previously authorized mock-only result was **88 passed, 0 failed, 0 skipped, 0 cancelled**. The documentation audit did not independently inspect the raw output; neither the audit nor this correction reran tests or independently verified the result. Owner approval remains pending.

The previous documentation-only update changed [TRACEABILITY.md](../../planning/TRACEABILITY.md), [TEST_REPORT.md](./TEST_REPORT.md), [KNOWN_ISSUES.md](./KNOWN_ISSUES.md), [SOURCE_OF_TRUTH.md](../SOURCE_OF_TRUTH.md) and [M01_FOUNDATION.md](../lld/M01_FOUNDATION.md). This correction changes [TRACEABILITY.md](../../planning/TRACEABILITY.md), [TEST_REPORT.md](./TEST_REPORT.md) and [KNOWN_ISSUES.md](./KNOWN_ISSUES.md). Coordinator implementation, tests and guards were not edited. No tests, integration operations or Git commands were run; no diff or commit was generated. Scheduler behavior and external finality remain unverified as described in the acceptance record. Documentation readiness does not authorize harness activation, integration or Quality E2E Lifecycle Milestone 2.

## Lifecycle coordinator: start invocation boundary remediation

The independent review found that an injected getter could replace `Reflect.apply` and advance the clock after the final deadline check but before the start callback. Follow-up regression tests also reproduced the same boundary problem through a replaced array method and a replaced numeric validator after the clock read. The coordinator now uses module-captured invocation and number-validation intrinsics, checks the final lifecycle state without an overridable array method, and rejects directly proxied start callbacks before the final clock read. Rejected callbacks settle unknown; cleanup remains blocked by unresolved reporting.

Four deterministic tests exercise these cases for both host and daemon operations. They restore any modified built-ins synchronously within the test process and do not perform external operations. An adapter, bound wrapper or proxy reached inside an adapter can still perform side effects or delay its target after invocation; an OS pause, dishonest clock, or intrinsics already compromised before module initialization are not controlled. External adapters must enforce their own safety and deadline checks immediately before their mutations.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | Historical implementation report: **88 passed**: 87 coordinator cases and one guard case; 0 failed, cancelled or skipped; 72.2094 ms. Before the fix, three new cases failed and the prior 84 passed; after the first changes, the added numeric-validator case failed with 87 passing. The raw output was not independently inspected in the documentation audit or correction. |

No other validation command was run in this follow-up. Changed: `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, this report, `docs/handover/KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The coordinator files were already untracked and the documents already modified. No commit, staging or branch change was made.

`CLEANUP_INCOMPLETE` remains terminal and non-retryable, without reconciliation. No started operation has independently established finality; cancellation does not prove termination. Mocks do not establish OS containment, timer delivery, daemon reconciliation or safe adapter behavior. The unconditional harness guard remains unchanged; no harness, Docker, Compose, Playwright, browser, database, volume, test-created subprocess, socket, listener or real signal operation was run. A subsequent mock-only review and acceptance assessment did not constitute Milestone 1 owner approval.

## Lifecycle coordinator: deadline and timer-disposal review follow-up (historical)

At this historical checkpoint the independent review identified two additional medium-severity findings and another review was pending. A later mock-only review and acceptance assessment did not establish real integration safety or owner approval:

- After capturing a host or daemon start callback and its arguments, the coordinator reads the clock again and rechecks the deadline, lifecycle and cancellation before invoking it. At or after the deadline, the operation settles unknown and requests cancellation without invoking the start callback. This is not a hard real-time guarantee against scheduler pauses after the check or side effects inside injected getters or callbacks.
- Timer disposers are required to complete synchronously. A throw or an object/function return, including a fulfilled, rejected or pending promise, marks disposal unverified and blocks subsequent cleanup validation and mutation for that coordinator. A failure detected after a mutation callback has been entered cannot undo it. The operation record exposes `timerDisposalUnverified`; rejection after terminalization is contained and reported separately without changing terminal evidence. A primitive return is not independent proof of timer removal or delivery. The coordinator does not wait indefinitely for an asynchronous disposer.

The new deterministic tests cover host and daemon start getters at and beyond the deadline, reentrant shutdown during the final clock check, and rejected, resolved and pending disposer promises for both operation and cleanup-revalidation timers. Pending disposers are tested with late rejection and resolution; cleanup mutation and retries remain blocked, and terminal snapshots remain stable.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | **84 passed**: 83 coordinator cases and one guard case; 0 failed, cancelled or skipped; 270.5363 ms. Before the fixes, the initial two new tests failed and the previous 81 passed. |
| `node --check scripts\quality_e2e_coordinator.mjs` | Exit 0; no output. |
| `node --check scripts\quality_e2e_coordinator.test.mjs` | Exit 0; no output. |
| `$env:GIT_OPTIONAL_LOCKS='0'; git -c core.fsmonitor=false diff --check` | Exit 0; no output. This does not cover the untracked coordinator files. |

Changed in this follow-up: `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, this report, `docs/handover/KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The JavaScript files were already untracked and the documents already modified. Branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit, staging or branch change.

`CLEANUP_INCOMPLETE` remains terminal and non-retryable, with no reconciliation verifier. Started operations still lack independently established finality; cancellation is not termination, and an external cleanup adapter must independently check ownership and cancellation before its own side effects. Mock results do not prove containment, daemon reconciliation, timer delivery or safe external behavior. The unconditional startup guard is unchanged; no harness, Docker, Compose, Playwright, browser, database, volume, test-created subprocess, socket, listener or real signal operation was run. Independent review was pending at that historical checkpoint; lifecycle Milestone 1 owner approval remains pending.

## Lifecycle coordinator: terminal evidence and cancellation remediation (historical)

At this historical checkpoint the preceding independent review had identified four outstanding coordinator findings, and another review of the isolated remediation was pending:

- Deadline callbacks settle started-operation promises as unknown, dispose their timer once, contain synchronous and rejected disposer failures, and record a failed cancellation request. The failure path latches timeout and requests cancellation of other outstanding work without changing a committed outcome.
- Before incomplete cleanup is committed, potentially live started host and daemon operations receive idempotent cancellation requests. Further cancellation requests after either terminal state do not reopen cleanup, change the committed reason or exit code, or establish termination. Never-started registered operations are retired before cleanup validation; this does not verify ownership of any resource.
- Cleanup adapter methods must be own data properties on a non-proxy object, and proxy callbacks are rejected. Accessors are not executed. Captured validation and mutation callbacks are each gated on cancellation, lifecycle, reporting and resource-version checks immediately before invocation. Once entered, the adapter is responsible for checking ownership and cancellation immediately before external mutations; the coordinator cannot enforce that behavior.
- Terminal state, exit code, cancellation reason and redacted operation records are committed in an immutable `terminalSnapshot`. Late reports, cancellation failures, deadlines and results are exposed separately as redacted `lateObservations`, not used to rewrite the snapshot.

`CLEANUP_INCOMPLETE` remains terminal and non-retryable, and there is no reconciliation verifier. Started operations still lack independently verified reporting closure or termination and cannot reach cleanup-complete or exit 0. Only an empty no-work cleanup completes. Late observations are in-memory and currently unbounded; exact resource IDs remain private, and this is not an external ownership or recovery interface. A future real evidence and retention contract requires separate design and approval.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | **81 passed**: 80 coordinator cases and one guard case; 0 failed, cancelled or skipped; 333.9142 ms. The pre-change baseline was 72 passed. |
| `node --check scripts\quality_e2e_coordinator.mjs` | Exit 0; no output. |
| `node --check scripts\quality_e2e_coordinator.test.mjs` | Exit 0; no output. |
| `git diff --check` with `GIT_OPTIONAL_LOCKS=0` | Exit 0; no output. The coordinator and test files are untracked, so this check does not cover them. |

New deterministic cases cover terminal-before-deadline settlement, repeated and synchronously fired timer callbacks, a rejected timer disposer, failed cancellation requests, live host and daemon cancellation, late results and rejection, accessor and proxy rejection, reentrant validation, cancellation before mutation, resource reporting before cleanup, and stable terminal snapshots. Existing cases were retained; expectations and the cleanup fixture were updated where the approved immutable-snapshot and no-latched-cancellation semantics conflict with the prior behavior. The resource-change case is blocked by unresolved reporting before adapter invocation; the current contract cannot exercise a reporting change during an otherwise eligible cleanup because no started operation can establish reporting finality.

Changed: `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, `docs/handover/TEST_REPORT.md`, `docs/handover/KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The two JavaScript files were already untracked and the documents already modified. Branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit or staging. The startup guard is unchanged and unconditional. No Docker, Compose, Playwright, browser, database, volume, test-created subprocess, socket, listener or real signal operation was performed. Mocks do not establish OS containment, daemon reconciliation, timer delivery, external-operation termination or safe real adapter behavior. Milestone 1 is not approved and Milestone 2 has not started.

## Lifecycle coordinator: terminal cleanup remediation (historical)

The following section predates the terminal-evidence remediation and the subsequent independent review; its invocation-boundary and terminal-evidence claims are superseded by the current section.

The owner selected terminal `CLEANUP_INCOMPLETE` and deferred any real reconciliation contract. The coordinator rejects further cleanup and verification once either cleanup terminal state is committed, before reading injected options or clocks. Started daemon operations are sent cancellation on a latched cancellation even when resource verification is `VERIFIED`; that request does not prove termination.

The cleanup invocation boundary reads the adapter property and prepares its arguments before the final cancellation, reporting and resource-version checks, then enters the captured adapter via the captured `Reflect.apply` intrinsic. A callback's custom `call` getter is not evaluated. These coordinator checks do not prove external ownership. Once entered, a real adapter must independently check ownership, cancellation and deadlines immediately before external mutations; already-started effects cannot be undone. No real adapter is supplied or validated.

Cleanup records distinguish `NO_WORK` (no registered operations and no adapter calls), `NOT_SUBMITTED` (no cleanup adapter callback entered), and `UNKNOWN` (an injected cleanup callback was entered, so external effects cannot be excluded). `cleanupMutationInvoked` separately records whether the coordinator entered the mutation adapter. An observed `true` result is recorded as observed success, not independently confirmed external completion; an invoked adapter remains incomplete. The only cleanup-complete path is the empty no-work case. All incomplete cases, including proven pre-callback failure, reject retries. No reconciliation or independently confirmed external-completion API exists; a separately approved real-world evidence contract is required before either can be implemented.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | **72 passed**: 71 coordinator cases and one guard case; 0 failed, cancelled or skipped; 68.8472 ms. An intermediate run after introducing terminal/no-work semantics had 47 passed and 19 failures from prior retry and adapter-call expectations; those cases were updated, and a later intermediate run passed 66. |
| `node --check .\scripts\quality_e2e_coordinator.mjs` and `node --check .\scripts\quality_e2e_coordinator.test.mjs` | Both exited 0 with no output. |
| `$env:GIT_OPTIONAL_LOCKS='0'; git -c core.fsmonitor=false diff --check` | Exited 0 with no output. This covers tracked changes, not the untracked coordinator files. |

Regression tests cover cancellation from an adapter getter, an adversarial function `call` getter, revalidation and mutation-adapter rejection, failure before any adapter callback, repeated rejected retries, verified resources with both unknown and observed-success daemon outcomes, and repeated terminal calls with a broken clock. Existing timeout tests verify that late settlement does not enable retry. No mock result proves process-tree termination, daemon quiescence, ownership or actual cleanup.

Changed in this task: `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, this report, `KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The coordinator files were already untracked and the documentation already modified. Branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit or staging. The unconditional harness guard remains unchanged; no harness integration or Docker, Compose, Playwright, browser, database, volume, test-created subprocess, socket, listener or real signal operation was performed. Independent review remains required; Milestone 1 is not approved.

## Lifecycle coordinator: four-finding remediation (historical)

The following section predates the terminal cleanup remediation. Its references to retryable incomplete cleanup and adapter-call expectations are superseded by the current section.

The isolated coordinator reserves and tracks registration before injected clocks or schedulers run; an entry cannot start while registration is in progress. Adapter startup rechecks cancellation after obtaining its injected callback. Cleanup reserves its setup before injected callbacks, rejects conflicting concurrent requests, and checks available lifecycle, reporting, resource-version and cancellation state before mock revalidation and again before a mock mutation. These checks do not establish external ownership. `OPEN` and `CLOSED_UNVERIFIED` reporting prevent both cleanup adapter calls. A clock failure permanently latches failure, including across nested clock reads, requests cancellation of potentially live work, leaves uncertain results unknown, and blocks further admission even if the clock recovers. Cancellation callback rejections are contained and redacted.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | **66 passed**: 65 coordinator cases and one guard case; 0 failed, cancelled or skipped; 60.0872 ms. An intermediate run had 50 passed and seven failures because prior assertions expected cleanup calls despite unresolved reporting; those assertions were updated. |
| `node --check .\scripts\quality_e2e_coordinator.mjs` and `node --check .\scripts\quality_e2e_coordinator.test.mjs` | Both exited 0 with no output. |
| `$env:GIT_OPTIONAL_LOCKS='0'; git -c core.fsmonitor=false diff --check` | Exited 0 with no output. This command covers tracked changes, not the untracked coordinator files; a separate trailing-whitespace check of those files also passed. |

Regression cases cover scheduler and clock reentrancy during registration, cancellation from the adapter-start getter, cleanup-clock reentrancy, cleanup blocked before adapter invocation, cancellation before mutation, clock failure during fulfillment, rejection, startup admission, nested reads, timeout and cancellation, clock recovery, and rejected asynchronous cancellation callbacks. Existing cases retain conflicting-cleanup, resource-reporting, late-settlement and exit-precedence coverage. Mock adapters and clocks cannot establish actual containment, ownership or quiescence. No started host or daemon operation can attain cleanup-complete or exit 0 without a future independently verified finalization contract; unknown daemon outcomes remain unresolved. Side effects already started cannot be rolled back.

This remediation changes `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, this report, `KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The coordinator files were already untracked and the documentation already modified. Branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit or staging. The unconditional harness guard remains unchanged; no harness integration, Docker, Compose, Playwright, browser, database, volume, test-created subprocess, socket, listener or real signal operation was performed. Independent review remains required; Milestone 1 is not approved and Milestone 2 has not started.

## Lifecycle coordinator: second remediation (historical)

The following section predates the four-finding and terminal-cleanup remediations. Its retry, cleanup-completion and post-terminal-cancellation descriptions are historical and superseded, as is its statement that a mock cleanup adapter may run with reporting open. The current coordinator blocks unresolved reporting, permits no cleanup retry or mock reconciliation verifier, and completes only empty no-work cleanup. Valid post-terminal cancellation requests may be observed and dispatched without changing terminal evidence. A real reconciliation contract requires separate design and approval.

The coordinator remains isolated and the harness startup guard is unchanged. Before an injected cleanup run starts, it checks that the resource version and cleanup cancellation state still match the revalidation evidence; a resource report invalidates verification and cancels an active cleanup attempt. At that historical checkpoint a retry required fresh revalidation; that behavior is superseded and no retry is available now. A report during an already-started cleanup cannot undo its side effects. An actual future cleanup adapter must independently verify ownership, cancellation and deadlines immediately before each external mutation; these mock-only checks do not make an external daemon operation atomic.

Resource reporting is `NOT_OPENED` before an adapter starts, `OPEN` after it starts, and `CLOSED_UNVERIFIED` when explicitly closed after settlement. An open callback accepts validated IDs even after timeout; a closed callback rejects a report, marks resource IDs unknown and invalidates verification. Closure, adapter settlement and boolean verification do not prove external quiescence. Consequently, any started operation prevents `CLEANUP_COMPLETE` and exit 0 in this milestone, even after reporting is closed. The historical report allowed a mock adapter call with verified evidence and said cleanup with no started operation could complete and later cancellation requests were rejected. Those claims are superseded: the current only-complete case has no registered work or adapter calls, and valid post-terminal requests do not rewrite the snapshot. Unknown daemon operations remain unresolved and block cleanup.

Settlement at or past a deadline requests timeout cancellation for both success and error paths; the operation remains unknown. Registration rechecks admission after resource validation and scheduler registration, disposing its timer on failure. Start rechecks admission after its injected clock call. A synchronously delivered bounded timer is disposed once. Host/daemon records, redacted public IDs and historical cleanup failure remain separate.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | Final run: **57 passed**: 56 coordinator cases and one guard case; 0 failed, cancelled or skipped; 84.8272 ms. An intermediate run had 45 passed and four failures from old success expectations before those assertions were updated for the intentional fail-closed behavior. |

New tests exercise scheduler-time resource reporting between validation and execution; open and closed reporting, including closure during a getter; terminal-success stability; rejected, malformed and successful settlement at and after deadlines with delayed timers; cancellation during registration and start; and synchronous timer disposal. Existing tests were adjusted only where their prior success expectations conflict with unverified reporting finality. These are deterministic mocks, not evidence of real process containment, IPC, external ownership, Docker reconciliation, sockets, signals or browser execution. No integration commands or full suite were run. No dependency, lockfile, environment, guard or harness changes were made by this remediation.

Changed files: `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, this report, `KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The coordinator files were already untracked and the documentation already modified. Branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit or staging. Independent review and owner approval remain pending; Milestone 2 has not started.

## Earlier lifecycle coordinator remediation (historical)

The following section records the prior remediation. The subsequent independent review found cleanup-finality, deadline, reentrancy and timer-disposal defects; its statements about all findings being addressed and completed cleanup being reversible do not describe the current behavior. Any historical retry or reconciliation references below do not authorize a retry or establish a mock reconciliation verifier under the current terminal policy.

The seven findings from the Milestone 1 review were addressed only in the isolated coordinator. Failed or unknown unverified operations receive idempotent cancellation; cancellation and an observed completion are tracked separately. Unknown daemon outcomes block cleanup even if a verification adapter returns true. Result/clock/validation exceptions are redacted and leave uncertain work unknown. Concurrent cleanup calls must have identical valid deadlines and retry flags or are rejected; a failed registration cannot activate a retained timer callback.

The injected `start(record, reportIds)` adapter can report exact 64-character lowercase hexadecimal resource IDs through `reportIds` or in its result's `resourceIds`, including after timeout or cancellation. IDs are deduplicated and bounded to 128 per operation. Public operation snapshots redact them; only trusted injected adapters receive exact IDs. Invalid reports make identity uncertain and block cleanup. New IDs invalidate prior verification; a report during cleanup requests cancellation and prevents a complete outcome, while a report after completion changes cleanup to incomplete and requires revalidation. A late report cannot undo side effects already performed by a cleanup adapter. ID syntax is not ownership proof and cannot distinguish an ID from a secret supplied incorrectly by a caller.

There is deliberately **no resolution API for an unknown daemon outcome** in this milestone. A future, separately reviewed adapter must establish the same daemon identity and exact operation/request identity, independently prove that no associated daemon work can still start or run, and establish a complete, ownership-verified inventory of resulting resources. Immediately before cleanup, exact IDs and ownership must be revalidated; if any operation, identity or resource is uncertain, retain resources. A boolean verification or cleanup result alone cannot establish that evidence.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | **49 passed**: 48 coordinator cases and the existing mock guard case; 0 failed, cancelled or skipped. |
| `$env:GIT_OPTIONAL_LOCKS='0'; git -c core.fsmonitor=false diff --check` | Passed after documentation updates. |

New deterministic cases cover each review finding, clock and getter exceptions, repeated cancellation, late ID attachment and settlement, ID redaction, reporting during verification and both cleanup phases, cleanup retry, conflicting concurrent requests, and retained scheduler callbacks. The original cases remain passing. The mock guard is not an OS sandbox.

No harness integration, real process containment, real signals, socket/listener, Docker/Compose, database, volume or Playwright test was performed. No dependencies or lockfiles were changed. The unconditional startup guard remains unchanged. Real platform containment, IPC, daemon reconciliation, and separately authorized integration validation remain deferred. The remediation awaits a new independent review and is not owner-approved.

Changed in this remediation: `scripts/quality_e2e_coordinator.mjs`, `scripts/quality_e2e_coordinator.test.mjs`, this report, `KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. The two coordinator files were already untracked; existing work was preserved. Branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit or staging.

## Earlier Milestone 1 implementation report (pre-review)

The following section is historical. The independent review found that its claim that unknown operations always blocked cleanup was not true for the earlier implementation. Its retry and reconciliation descriptions are superseded: the current coordinator has no retry or mock reconciliation verifier, and a real reconciliation contract requires separate design and approval.

The standalone `scripts/quality_e2e_coordinator.mjs` implements lifecycle transitions, separate host/daemon/cleanup operation records, injected monotonic clock and scheduler, cancellation callbacks, bounded observation, cleanup revalidation and exit-result precedence. Records contain validated IDs and statuses, not command output, SQL, environment data or exception details. Callers must provide actual resource IDs rather than secrets; the syntax check alone cannot establish that an ID is not a secret.

The coordinator is not imported by the E2E harness. No real process, daemon, cleanup or signal adapter is supplied. Host exit is distinct from verified termination, daemon completion is independent of host completion, and timeouts/missing responses remain unknown. Unknown or still-in-flight operations block cleanup. The historical implementation serialized cleanup and described an explicit revalidated retry and failure retention even after retry; those retry semantics are superseded and do not apply now. The historical report also described signal effects during cleanup.

This evidence is limited to injected mocks and deterministic timers. Injected adapters must not block the event loop; neither a timer nor a mock is proof that an external operation stopped. Async Docker execution, worker IPC, platform containment, daemon reconciliation, real OS-process tests and separately approved live Docker/Playwright validation remain deferred. The startup guard is unchanged and the harness remains disabled on every platform.

| Command | Actual result |
|---|---|
| `node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none scripts\quality_e2e_coordinator.test.mjs scripts\quality_e2e_mock_guard.test.mjs` | **33 passed**: 32 coordinator cases and the existing mock guard case. No skipped or failed cases. |
| `node --check .\scripts\quality_e2e_coordinator.mjs`; `node --check .\scripts\quality_e2e_coordinator.test.mjs` | Both passed. |
| `$env:GIT_OPTIONAL_LOCKS='0'; git -c core.fsmonitor=false diff --check` | Passed after documentation updates. This checks tracked changes; the new JavaScript files were separately syntax-checked and tested. |

The cases exercise valid/invalid transitions; explicit reconciliation; duplicate/failed registration; operation completion; cancellation before/during execution and repeatedly; deadline, delayed timer and late-completion handling; unresolved start/cancel callbacks; unverified termination; independent host/daemon outcomes; ambiguous responses; verification timeout and cancellation race; cleanup success/failure, serialized cleanup, authorized retry and deadline races; exit precedence; admission rejection; and redaction. The existing mock guard's own rejection test also passed. The preload blocks common Node process, signal, network and DNS APIs but is not an OS sandbox.

The full existing safety suite, real process containment, real signals, sockets, Docker/Compose, databases, volumes and Playwright were **not run**. No real child process or network operation was created by the tests. No dependencies or lockfiles were changed.

This milestone adds the two untracked coordinator files and updates this report, `KNOWN_ISSUES.md` and `planning/TRACEABILITY.md`. Existing work was retained. Branch: `feature/quality-tooling`; HEAD: `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit was created. Independent review and owner approval remain pending.

## Mock-only test isolation: earlier Phase 1 blocker

At this earlier checkpoint the lifecycle coordinator, operation registry and narrow worker IPC were **not implemented**. The existing worker guard and harness still call synchronous `captureProcess`, which blocks the coordinator's event loop. Safely meeting the requested operation deadlines and interruption behavior in the harness requires an asynchronous owner-side operation path; wrapping the current calls in a timer would not establish those guarantees. The existing startup guard remains unchanged and the harness remains disabled.

The safety suite was classified before execution. The following PowerShell command selects only the 19 existing mock-only cases and one new guard test. The preload blocks common Node process, signal, network and DNS entry points; it is not an OS sandbox and does not prove containment against native or deliberately bypassing code. The Playwright configuration import is now deferred to its own test so selecting these cases does not load it.

```powershell
node --require .\scripts\quality_e2e_mock_guard.cjs --test --test-isolation=none --test-name-pattern='^(Mock-only guard|Windows and unknown|POSIX harness|POSIX mocked normal|POSIX mocked timeout|POSIX mocked cleanup|Compose context|Database container|Database target|Runtime mounts|Compose and runtime|Image metadata|Local Docker host|Project cleanup|Partial startup|Browser guard requires|Browser routing disables|Browser routing denies|Reporter never|A redaction assertion)' scripts\quality_e2e_mock_guard.test.mjs scripts\quality_e2e_safety.test.mjs
```

Result: **20 passed** (19 existing cases plus the guard test). The complete 26-case suite was **not run**. POSIX behavior in these selected cases uses injected process/signal mocks; database and Docker operations use fabricated fixtures and callbacks.

| Existing case | Classification |
|---|---|
| Windows and unknown platforms fail closed before spawning | Mock-only; rejects before spawning |
| POSIX harness remains disabled until Docker CLI containment is implemented | Mock-only; guard check |
| POSIX mocked normal completion reaps the group after a grace period | Mock-only; injected process and signal callbacks |
| POSIX mocked timeout and interruption terminate descendants only once | Mock-only; injected process and signal callbacks |
| POSIX mocked cleanup and supervisor failures fail closed | Mock-only; injected process and signal callbacks |
| Compose context and model fail closed for unsafe volumes or database targets | Mock-only; in-memory model |
| Database container labels, runtime mount and SQL identity are required | Mock-only; in-memory metadata |
| Database target is inspected before the identity query | Mock-only; injected Docker callback |
| Runtime mounts match explicit service allowlists without conflicting configuration | Mock-only; in-memory metadata |
| Compose and runtime reject weakened host security properties | Mock-only; in-memory metadata |
| Image metadata and pinned ID come from a single inspection per reference | Mock-only; injected image inspection |
| Local Docker host, proxy namespace and cleanup snapshots fail closed | Mock-only; injected resource inspection |
| Project cleanup is ownership-checked and runs only once | Mock-only; injected removal callbacks |
| Partial startup, changed ownership and cleanup errors fail without retrying | Mock-only; injected removal callbacks |
| Proxy verifies challenge without revealing the per-run secret | Deferred; loopback listener and HTTP request |
| Proxy forwards traffic only to its supplied synthetic tunnel | Deferred; loopback listeners and HTTP requests |
| A failed forwarder callback closes its temporary listener | Deferred; temporary loopback listener |
| A client proof cannot be replayed on another proxy connection | Deferred; loopback listener and TCP connections |
| A forged proxy proof receives no browser request or run secret | Deferred; loopback listener and TCP connections |
| Browser guard requires verified resources and proxy proof before database access | Mock-only; injected Docker, file-read and fetch callbacks |
| Browser routing disables automatic redirects and rejects unverified destinations | Mock-only; in-memory route and forwarder |
| Browser routing denies non-local URLs before forwarding | Mock-only; in-memory route |
| Failed child output and exception details never reach caller logs | Deferred; starts synthetic Node subprocesses |
| Reporter never prints synthetic titles, errors, stacks or unknown statuses | Mock-only; in-memory reporter |
| A redaction assertion failure does not disclose captured output | Mock-only; in-memory assertions |
| Browser configuration keeps localhost on IPv4 and disables recorded artifacts | Deferred; loads Playwright configuration/package, although it does not start a browser |

Other validation: `node --check` passed for `scripts\quality_e2e_mock_guard.cjs`, `scripts\quality_e2e_mock_guard.test.mjs` and `scripts\quality_e2e_safety.test.mjs`; `git -c core.fsmonitor=false diff --check` passed with `GIT_OPTIONAL_LOCKS=0`. Two initial `node --import .\scripts\quality_e2e_mock_guard.mjs` attempts failed before tests because Node did not accept the Windows path as an ESM specifier; the documented CommonJS preload was then used. No Docker, Compose, Playwright command, database, volume, test-created subprocess, listener or real signal was used.

## Process-containment follow-up: uncommitted, incomplete

The POSIX browser-child runner uses a dedicated session and a supervisor that remains the group leader through a bounded SIGTERM grace period and SIGKILL escalation. It checks group absence and the supervisor's close event; inability to confirm cleanup causes a fixed error and retains project resources. Signal handlers and interruption checkpoints are added around the harness lifecycle, and cleanup now revalidates ownership through an idempotent helper. The harness still fails before startup on every platform: Docker CLI children are not covered, Windows Job Object containment is not implemented, and no real POSIX validation was available on this Windows host. This is not authorization for live execution.

| Command | Observed result |
|---|---|
| `node --test --test-isolation=none scripts\quality_e2e_safety.test.mjs`, launched with a 60-second timeout | 26 passed. POSIX process-group behavior, signals, descendants and cleanup failures were mocked; Windows and unknown-platform rejection was tested. Synthetic loopback listeners and child processes used bounded timeouts. |
| `node --check` on `scripts\quality_e2e.mjs`, `scripts\quality_e2e_proxy.mjs`, `scripts\quality_e2e_process_supervisor.mjs`, `scripts\quality_e2e_safety.mjs` and `scripts\quality_e2e_safety.test.mjs`, each with a 30-second timeout | Passed. |
| `git -c core.fsmonitor=false diff --check` with `GIT_OPTIONAL_LOCKS=0` | Passed. |

No Docker, Compose, Playwright, database or volume operation, dependency change, commit, push or merge was performed. Process-group escape, real POSIX signal delivery, Windows Job Objects, synchronous Docker interruption, live ownership checks and browser behavior remain unverified. A suspended-create, assign-before-resume Windows Job Object helper with kill-on-close and checked termination is a possible future solution.

This follow-up changes `scripts/quality_e2e.mjs`, `scripts/quality_e2e_proxy.mjs`, `scripts/quality_e2e_safety.mjs`, `scripts/quality_e2e_safety.test.mjs`, `README.md`, `docs/handover/KNOWN_ISSUES.md`, this report and `planning/TRACEABILITY.md`, and adds untracked `scripts/quality_e2e_process_supervisor.mjs`. Earlier uncommitted changes are retained. The branch remains `feature/quality-tooling` at `7211a67ec27faa6d3e4a57b9ebef26114753714e`; no commit was created.

## Security-review follow-up: uncommitted, incomplete

The browser harness now fails before creating temporary files or accessing Docker because verified process-tree containment is not implemented. Per-request forwarding verifies a challenge and sends the request on the same connection; synthetic tests also exercise a forged proof and temporary-listener failure cleanup. Compose and runtime security-property checks cover privilege, capabilities, device access, writable roots and host namespace settings. Browser HTTP routing remains best-effort filtering, not a network-egress boundary. No owner approval or product acceptance criterion is implied.

| Command | Observed result |
|---|---|
| `node --test --test-isolation=none scripts\quality_e2e_safety.test.mjs`, launched with a 60-second process timeout | 20 passed. Listeners used synthetic data on random IPv4 loopback ports; child-process tests used bounded timeouts. |
| `node --check` on `scripts\quality_e2e.mjs`, `scripts\quality_e2e_safety.mjs`, `scripts\quality_e2e_proxy.mjs`, `scripts\quality_e2e_browser_guard.mjs`, `scripts\quality_e2e_safety.test.mjs` and `tests\browser\auth.spec.mjs`, each with a 30-second process timeout | Passed. |
| `git -c core.fsmonitor=false diff --check` with `GIT_OPTIONAL_LOCKS=0` | Passed. |

These are synthetic checks only. The new forwarding has not been exercised with Playwright, cookies or redirects in a browser; actual Docker Compose model/runtime representations, cleanup, process containment and non-HTTP browser networking remain unverified. No Docker or Playwright command, database access, container or volume operation, commit, push or merge was performed.

The follow-up changes `scripts/quality_e2e.mjs`, `scripts/quality_e2e_safety.mjs`, `scripts/quality_e2e_proxy.mjs`, `scripts/quality_e2e_browser_guard.mjs`, `scripts/quality_e2e_safety.test.mjs`, `tests/browser/auth.spec.mjs`, `README.md`, `docs/handover/KNOWN_ISSUES.md`, this report and `planning/TRACEABILITY.md`. The four `quality_e2e_*` helper files were already untracked. All work remains uncommitted on `feature/quality-tooling` at `7211a67ec27faa6d3e4a57b9ebef26114753714e`; unrelated pre-existing changes remain in the diff.

## Second quality-tooling remediation: uncommitted, awaiting review

Following owner selection of the loopback-proxy design, the runner is implemented but is not approved for browser or Docker execution. It uses one inspection per image reference, per-service mount allowlists, an unpublished Compose topology with authenticated loopback proxies, per-test context/resource/proxy verification, snapshot-based cleanup, fixed redaction failure messages and an independent password URL expectation. Containers are intended to be created and inspected before the initializer starts. These are implementation claims, not live Docker or browser evidence.

| Command | Observed result |
|---|---|
| `node --check scripts\quality_e2e.mjs`; `node --check scripts\quality_e2e_safety.mjs`; `node --check scripts\quality_e2e_proxy.mjs`; `node --check scripts\quality_e2e_browser_guard.mjs`; `node --check scripts\quality_e2e_safety.test.mjs`; `node --check tests\browser\auth.spec.mjs`; `node --check tests\browser\playwright.config.mjs` | Passed. |
| `node --test scripts\quality_e2e_safety.test.mjs` | 14 passed: mocked image inspection, mount, port, resource, guard, redirect and redaction cases, plus ephemeral-loopback synthetic proxy tests; no Docker or Playwright. |
| `$env:RUFF_NO_CACHE='true'; .\.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests`; `.\.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests` | Passed; 19 files already formatted. No pytest was run. |
| From `apps\web`: `.\node_modules\.bin\eslint.cmd .`; `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` | Passed. An initial attempt using the root `node_modules\.bin` path failed because ESLint was not present there; TypeScript was not run in that attempt. |
| `git -c core.fsmonitor=false diff --check` with `GIT_OPTIONAL_LOCKS=0` | Passed. |

These are synthetic/static checks, not proof of endpoint ownership, actual Compose configuration or startup, live mount representations, network namespaces, cleanup, redirects or browser safety. No Docker command, container lifecycle operation, volume operation, Playwright run, pytest, commit, push or PR was performed in this work.

## Quality-tooling remediation: uncommitted working tree

Starting branch `feature/quality-tooling`, HEAD `7211a67ec27faa6d3e4a57b9ebef26114753714e` and a clean worktree were verified. No commit, push, merge, Docker container start/stop, Docker volume modification or Playwright run occurred. No dependency manifest or lockfile changed. This is not owner review or approval.

| Command or operation | Actual result |
|---|---|
| `.\.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests`; `.\.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests` with `RUFF_NO_CACHE=true` | Passed; 19 files already formatted. Three specific `S603` exceptions remain, with comments. |
| `.\node_modules\.bin\eslint.cmd .`; `.\node_modules\.bin\tsc.cmd --noEmit` from `apps\web` | Both passed. |
| `.\.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests --cache-dir <session-specific-cache>` | Passed: 19 source files. An earlier attempt with `--cache-dir NUL` failed with a Mypy internal error; the isolated cache retry succeeded. |
| `.venv` pytest with `DATABASE_NAME=quality_remediation_pytest`, synthetic connection settings and targeted configuration/resolver/database-guard tests | 14 passed; no database connection or migration. The exact test nodes are listed below. |
| `node --test scripts\quality_e2e_safety.test.mjs` | 6 passed, including synthetic child-output and reporter redaction sentinels, fail-closed configuration/container tests and browser artifact/IPv4 configuration. |
| Generated override piped into `docker compose --project-name quality-e2e-aaaaaaaaaaaaaaaaaaaaaaaa --env-file .env.example -f compose.yaml -f - config --format json`, then checked by `validateComposeModel` | Passed: six pinned-image references, both PostgreSQL-image data mounts tmpfs, no declared named volumes and isolated database network. Image metadata inspection showed the PostgreSQL data path is an image-declared volume. No container was started. |
| `next build` in isolated session copy using dependency junctions | Failed: Turbopack could not resolve Next outside its workspace root. `next build --webpack` in that copy passed. |
| `npm exec --offline --yes --package=pnpm@12.31.0 -- pnpm install --offline --frozen-lockfile` in a fresh isolated session copy, then `next build` | Passed; all 369 packages reused from cache and default Turbopack build succeeded. The existing project `.next` directory was not used. |
| Isolated production Next server and HTTP probes | Homepage and all three auth-error query URLs returned HTTP 200 with the server-rendered loading shell. This is not an interactive browser test. The specific local server process was stopped. |
| Node auth-error mapping assertions | Four cases passed; Node emitted its existing module-type warning. |
| `node --check scripts\quality_e2e.mjs`; `node --check tests\browser\auth.spec.mjs`; `git diff --check` | Passed. |

Targeted pytest invocation, after setting `PYTHONPATH=apps\backend\src`, `DATABASE_NAME=quality_remediation_pytest`, a synthetic unreachable database host/port and synthetic credentials:

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q apps\backend\tests\test_config_database.py::test_database_url_quotes_credentials apps\backend\tests\test_config_database.py::test_percent_and_special_character_password_url_is_safe apps\backend\tests\test_config_database.py::test_readiness_resolver_starts_no_child_without_hostname_lookup apps\backend\tests\test_config_database.py::test_readiness_resolver_child_imports_no_database_driver apps\backend\tests\test_config_database.py::test_readiness_resolver_preserves_hostname_and_system_addresses apps\backend\tests\test_config_database.py::test_readiness_resolver_kills_timed_out_child apps\backend\tests\test_database_safety.py
```

The working diff covers browser harness/safety tests, CI safety-test invocation, synthetic/backend lint fixes, the authentication page, browser reporter/spec and these handover/traceability records. Database-dependent health/OIDC tests, live Compose safety, Playwright flows and CI remain unrun. See KNOWN_ISSUES for remaining risks.

## Quality-tooling branch: initial local evidence

All commands below use the locked project environment. No application findings were fixed or suppressed.

| Command | Observed result |
|---|---|
| `uv sync --all-groups`; `uv lock --check` | Passed; pytest-cov 7.1.0 installed into the project environment. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --no-frozen-lockfile`; `pnpm install --frozen-lockfile --lockfile-only` | Passed; pnpm flagged ESLint 9.39.3 as deprecated. |
| `uv run --locked ruff check apps/backend/src apps/backend/tests --output-format concise` | Failed with eight S-rule findings; locations and assessment in KNOWN_ISSUES. |
| `pnpm --filter career-agent-web lint` | Failed: one React Hooks error and one Next.js warning; details in KNOWN_ISSUES. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests`; `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; 19 files checked by each. |
| `uv run --locked pytest apps/backend/tests -q --cov=apps/backend/src --cov-report=term` | Passed against a disposable PostgreSQL container and `_pytest` database: 102 passed, 3 skipped, 90% reported coverage; child-process instrumentation limitation in KNOWN_ISSUES. |
| `pnpm api:check`; `pnpm --filter career-agent-web typecheck`; `pnpm --filter career-agent-web exec next build`; `pnpm --filter career-agent-web test:readiness` | Passed. Build emitted the existing Next experimental-setting notice; readiness emitted a Node module-type warning. |
| `uv audit --locked --preview-features audit-command`; `pnpm audit --recursive --audit-level=low` | Passed: no known vulnerabilities or adverse project statuses reported. |
| `pnpm exec playwright install chromium` | Passed with browser binaries under project-local `node_modules/.cache/ms-playwright`. |
| First `pnpm test:e2e` | Failed: three auth-error tests failed; registration, email verification, sign-in/out and accelerated session-expiry test passed with real local Keycloak and Mailpit. The isolated project and its volume were removed. |
| Final `pnpm test:e2e` | Passed: 4 tests, including all three error messages and the complete synthetic-user flow with real Keycloak and Mailpit. The test selector was narrowed to the requested alert text; no application code changed. The isolated project and its volume were removed. |
| Pinned TruffleHog, feature range `f559bd29..9b25c56` | Passed locally with verification disabled and output withheld. |

Hosted [CI run 31](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52475105286) on `9b25c56acce05219970aa1ca2384d634940a2e06` failed only its newly enabled Ruff and ESLint checks. Backend tests passed 102 with 3 skipped and 88% reported coverage; browser tests passed 4; migrations, contracts, build, typecheck, readiness, dependency audits and secret scan passed. The browser job took 102 seconds; the backend job took 93 seconds. The previous main run's backend job took 88 seconds; durations vary and do not isolate instrumentation overhead.

[CodeQL run 1](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52475105362) passed for Python and JavaScript/TypeScript in parallel (48 and 43 seconds respectively); the GitHub code-scanning API returned zero open alerts for the feature branch. Dependabot is configured, but no scheduled update run has yet been observed. Existing F01 partial criteria are not upgraded by this tooling record.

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

## M01-F03 External Corrective Review

| Test | Command/evidence | Result |
|---|---|---|
| Unit suite | `uv run pytest apps/backend/tests -q` | Passed: 10 tests passed before Docker rerun |
| Pool timeout regression | SQLAlchemy pool with one held connection and a second checkout | Passed: timeout between 2.9 and 3.5 seconds |
| Database shutdown | Stop DB, request live and ready | Passed: live 181 ms/200; ready 3037 ms/503 |
| Database recovery | Wait for `pg_isready`, retry ready | Passed: ready 125 ms/200 |
| Special-character migration | Isolated role/database and synthetic password containing `%@/!` | Upgrade twice, downgrade, upgrade, downgrade: passed |

## Final Corrective Review Validation

| Check | Actual command/result | Exit code |
|---|---|---|
| Pytest | `uv run pytest apps/backend/tests -q` | 0, 11 passed |
| Ruff | `uv run ruff check apps/backend/src apps/backend/tests apps/backend/migrations` | 0 |
| Mypy | `uv run mypy apps/backend/src apps/backend/tests` | 0 |
| Frontend | `pnpm --filter career-agent-web typecheck` | 0 |
| Python lock | `uv lock --check` | 0 |
| pnpm lock | `pnpm install --frozen-lockfile --ignore-scripts` | 0 |
| Compose | `docker compose --env-file .env.example -p ai-career-agent config --quiet` | 0 |
| Diff | `git diff --check` | 0 |
| Docker shutdown | Live 181 ms/200; ready 3037 ms/503 | 0 |
| Docker recovery | Ready 125 ms/200 after `pg_isready` | 0 |
| Docker healthy | Live 94 ms/200; ready 7 ms/200 | 0 |
| Isolated migrations | Two upgrade cycles and repeated downgrade/upgrade/downgrade; Alembic version count 0 after final downgrade | 0 |

## M01-F03 Final Pool-Exhaustion Validation

| Test | Actual command/evidence | Exit code/result |
|---|---|---|
| Same-engine pool test | Temporary Docker container attached to application/database networks; imports `main`; holds `main.engine.pool.size()` PostgreSQL connections; invokes live and ready through `TestClient`; repeats twice | 0, 1 passed |
| Repeat run | Repeated the same-engine focused pytest test twice across separate Docker runs | 0, 1 passed each |
| Full Docker backend suite | `uv run --locked --group dev pytest apps/backend/tests -q` inside temporary Docker container with database-network PostgreSQL | 0, 11 passed |
| Pool cycle 1 | Live 200; ready 503; 3016.9 ms; 5 checked out; close; ready 200; 0 checked out | Passed |
| Pool cycle 2 | Live 200; ready 503; 3006.1 ms; 5 checked out; close; ready 200; 0 checked out | Passed |
| Unreachable host | Synthetic `DATABASE_HOST=192.0.2.1`; live 200; ready 503; 3008.5 ms | Passed |
| Database shutdown | Stop DB; live 200 at 28 ms; ready 503 at 3053 ms | Passed |
| Database recovery | Wait for `pg_isready`; ready 200 at 209 ms | Passed |
| Standard migrations | Repeated upgrade/downgrade/upgrade in isolated database; final Alembic version count 0 | 0 |
| Special-character migrations | Synthetic password containing `%@/!`; repeated upgrade/downgrade/upgrade; version `0c7a2f6b1d4e` | 0 |

## M01-F03 single-flight corrective validation

Baseline `9d18be5e066b8fd5ebf9898536237f6125a0d00b`; results below apply to the uncommitted corrective diff. All database credentials and data used for these tests were synthetic. Isolated PostgreSQL containers and uniquely named Compose projects were used; their temporary volumes were removed and the pre-existing `ai-career-agent_postgres_data` volume was retained.

| Check | Actual command / evidence | Result |
|---|---|---|
| Host backend suite | `.venv\Scripts\python.exe -m pytest apps\backend\tests -q -s -p no:cacheprovider` with project `PYTHONPATH` and isolated PostgreSQL settings | Exit 0; 12 passed; 1 FastAPI/Starlette httpx deprecation warning |
| Synthetic single-flight | Included in host pytest above: two cycles of 80 timed-out requests, then 80 extra cancelled requests while each check remained blocked | 3180.2 and 3106.1 ms; one submitted check per cycle; opened/closed 1/1 then 2/2; no unretrieved event-loop exceptions; recovery 200 |
| Real PostgreSQL pool | Included in host pytest above: two cycles of 80 requests with all five connections of `main.engine` held | 3020.8 and 3019.2 ms; one check in each failure cycle, zero checked-out connections after release; recovery 200 twice |
| Test image | `docker build --target test -f apps\backend\Dockerfile -t f03-corrective-test:local .` | Exit 0 |
| Container backend suite | `docker run --rm --network <isolated-project>_database -e DATABASE_HOST=db -e DATABASE_PORT=5432 -e DATABASE_NAME=<synthetic-db> -e DATABASE_USER=<synthetic-user> -e DATABASE_PASSWORD=<synthetic-password> -e PYTHONPATH=/workspace/apps/backend/src f03-corrective-test:local python -m pytest apps/backend/tests -q -s -p no:cacheprovider` | Exit 0; 12 passed, 1 warning. Synthetic cycles 3024.5/3036.6 ms; PostgreSQL pool cycles 3010.8/3008.5 ms. |
| Runtime image | `docker compose --env-file .env.example -p <isolated-project> exec -T backend sh -c 'test ! -d /workspace/apps/backend/tests'` | Exit 0; test directory absent |
| Lint | `.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0 after correcting an initial BLE001 violation |
| Formatting | `.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0; 8 files already formatted; initial run failed on one line |
| Strict types | `.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit 0; 6 source files |
| Frontend types | `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0 |
| Python lock | `uv lock --check --offline` | Exit 0 |
| pnpm lock | `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts --offline` | Exit 0; lock up to date |
| Compose config | `docker compose --env-file .env.example -p f03-config-check config --quiet` | Exit 0 |
| Compose integration | `docker compose --env-file .env.example -p <isolated-project> up --build -d`, HTTP probes, `pause db`, `unpause db`, `stop db`, `start db`, then `down` | Exit 0 for final in-network run: web/healthy ready 200; two 80-request batches during DB pause returned generic 503, live 200, max request 3282.0/3234.5 ms, batch 3368.6/3315.6 ms; recovery 200 in 28.0/26.0 ms; stopped DB live 200/ready 503 and restart recovered 200. No unretrieved-future event in backend logs. |
| Isolated migrations | `.venv\Scripts\alembic.exe -c alembic.ini` with `upgrade head` twice, `downgrade base`, `upgrade head`, `downgrade base`, plus PostgreSQL schema queries | Every operation exited 0 with a synthetic special-character password; revision `0c7a2f6b1d4e`, zero business tables and zero version rows after each downgrade |
| Compose migrations | Backend container Alembic `upgrade head` twice and `downgrade base` against the temporary Compose database | Exit 0 |
| Repeat host suite | Same host pytest command against a fresh isolated PostgreSQL container | Exit 0; 12 passed. Synthetic cycles 3130.7/3089.5 ms, one submission per cycle; PostgreSQL pool cycles 3022.8/3014.7 ms, zero checked out after release. |
| Diff | `git diff --check` | Exit 0 |

HTTP timing caveat: an initial Windows-host HTTP stress run passed its first batch at 3449.5 ms, but its second batch took 4318.9 ms, exceeding the provisional 4000 ms batch limit. A subsequent warmed-connection Windows-host run measured a maximum individual request of 3852.6 ms and failed the 3750 ms limit. Another retry failed before testing because the backend was not yet accepting connections; the next retry included bounded startup polling. The final in-network result does not erase the host failures or establish where their overhead occurred.

The three-second limit bounds the HTTP handler's wait, not the lifetime of a blocking driver call. The single-flight slot may remain occupied until the driver call returns; this can delay recovery or shutdown. F03 remains pending independent review and owner approval.

## M01-F03 timing and shutdown investigation

The existing uncommitted application diff was preserved. A session-only ASGI wrapper measured the actual readiness handler, worker entry/exit and server event-loop scheduling; a test-only HTTPX driver recorded its own event-loop lag and HTTP transport trace events. Both used synthetic data and a unique Compose project and database volume. The wrapper and driver are not production code. Percentiles use the nearest-rank method; each row contains 80 requests and p99 is therefore the maximum.

| Origin/run | Client latency ms: min / median / p95 / p99 / max | Client pre-send ms: min / median / p95 / p99 / max | Server request ms: min / median / p95 / p99 / max |
|---|---|---|---|
| Windows 1 | 3503.85 / 4917.55 / 5849.12 / 6062.79 / 6062.79 | 497.34 / 1912.98 / 2843.69 / 3059.05 / 3059.05 | 2999.74 / 3000.64 / 3001.53 / 3001.79 / 3001.79 |
| Windows 2 | 3228.39 / 4100.86 / 4856.11 / 4959.42 / 4959.42 | 223.13 / 1094.94 / 1848.37 / 1954.31 / 1954.31 | 2999.86 / 3000.84 / 3001.65 / 3002.69 / 3002.69 |
| Windows 3 | 3271.68 / 4225.55 / 5062.28 / 5180.33 / 5180.33 | 267.50 / 1219.93 / 2057.22 / 2176.07 / 2176.07 | 2999.98 / 3000.73 / 3001.41 / 3001.79 / 3001.79 |
| Windows 4 | 3241.25 / 4164.23 / 5062.63 / 5193.80 / 5193.80 | 235.16 / 1157.40 / 2054.02 / 2185.16 / 2185.16 | 3000.20 / 3001.04 / 3001.83 / 3002.00 / 3002.00 |
| Windows 5 | 3586.27 / 5172.85 / 6420.36 / 6686.94 / 6686.94 | 552.90 / 2164.81 / 3414.01 / 3678.15 / 3678.15 | 2999.92 / 3000.90 / 3001.75 / 3001.93 / 3001.93 |
| Docker 1 | 3230.69 / 3705.15 / 4073.20 / 4179.31 / 4179.31 | 228.40 / 701.34 / 1070.35 / 1177.20 / 1177.20 | 2999.72 / 3000.75 / 3001.54 / 3001.85 / 3001.85 |
| Docker 2 | 3183.32 / 3684.25 / 4000.70 / 4084.28 / 4084.28 | 181.83 / 680.48 / 998.50 / 1082.98 / 1082.98 | 2999.69 / 3000.63 / 3001.49 / 3002.04 / 3002.04 |
| Docker 3 | 3159.51 / 3618.90 / 3941.83 / 4009.75 / 4009.75 | 156.49 / 614.81 / 937.91 / 1005.98 / 1005.98 | 2999.65 / 3000.83 / 3001.54 / 3002.17 / 3002.17 |
| Docker 4 | 3196.32 / 3859.40 / 4256.77 / 4339.72 / 4339.72 | 193.07 / 855.82 / 1253.67 / 1336.44 / 1336.44 | 2999.67 / 3000.86 / 3001.58 / 3002.00 / 3002.00 |
| Docker 5 | 3179.90 / 3687.31 / 3999.59 / 4069.37 / 4069.37 | 176.69 / 683.59 / 995.68 / 1066.34 / 1066.34 | 2999.67 / 3000.87 / 3001.62 / 3001.67 / 3001.67 |

All outage responses were generic 503; live was 200. Client pre-send is measured from request coroutine start to the HTTPX `http11.send_request_headers.started` trace event. It includes client pool assignment and scheduling, not merely network time. Server request duration runs from ASGI entry until response completion. Server event-loop watchdog p95 was 0.74-0.96 ms and maximum 1.46 ms over these runs. Windows client-loop watchdog p95 was 36.57-61.50 ms, with a maximum 533.24 ms; Docker client-loop p95 was 17.81-26.51 ms, maximum 208.69 ms. Watchdog samples are not independent per-request measurements.

Control evidence:
- Warm raw TCP, Windows: maximum 3012.93 and 3017.79 ms in two 80-request outage cycles; Docker: 3011.94 and 3010.95 ms. Each had one active check and one checked-out connection while the DB was paused.
- Additional matched raw TCP run: Windows readiness client-minus-server residual min/median/p95/p99/max 1.88/10.13/12.69/14.48/14.48 ms; Docker 0.59/4.22/5.54/5.67/5.67 ms. These are round-trip residuals including scheduling and instrumentation, not isolated wire or Docker-only latencies.
- HTTPX warm fast-endpoint control without DB work: Windows client latency min/median/p95/p99/max 405.94/1097.28/1863.81/1993.98/1993.98 ms; Docker 264.37/593.54/1016.35/1110.80/1110.80 ms. HTTPX pre-send medians were 1034.91 and 533.89 ms respectively.
- `cProfile` of 80 warm HTTPX requests to a synthetic Windows loopback server without Docker or PostgreSQL: exit 0; 3620.95 ms profiled wall time, with 2865 ms cumulative in httpcore `AsyncConnectionPool._assign_requests_to_connections`. Profiling changes timings, but independently identifies the client-pool hot path.
- The normal three-second response deadline was not increased. HTTPX runs exceeded the unchanged 3750 ms limit; raw controls passed. Instrumentation and different clients prevent treating their distributions as identical test conditions.

Database and shutdown:
- Across the ten HTTPX outages the single-flight peak was one active operation and one checked-out connection; all ten recovered to ready 200, active 0 and checked out 0 after PostgreSQL was unpaused. Their blocked-check durations had min/median/p95/p99/max 4250.38/4734.95/6328.33/6328.33/6328.33 ms. The check remains active after the HTTP response and until its operation returns.
- A test-only artificial indefinitely blocked check gave two successive 503 responses while `pg_isready` succeeded against the real healthy database; one check remained active. Releasing it restored readiness.
- With the real database container paused, readiness returned 503 with one active and one checked-out connection. `docker stop -t 5 <instrumented-container-id>` returned after 5521.8 ms; `docker inspect` reported exit 137, demonstrating forced rather than graceful shutdown.
- `connect_timeout=3` bounds connection establishment, the pool timeout bounds waiting for a checkout, and server-side `statement_timeout=3000` requires the server to execute it. None bounded the observed paused-server read. TCP keepalives or `tcp_user_timeout` can detect some broken connections but do not guarantee a deadline when the TCP peer continues acknowledging traffic. See PostgreSQL 17 [connection parameters](https://www.postgresql.org/docs/17/libpq-connect.html#LIBPQ-PARAMKEYWORDS) and [statement timeout](https://www.postgresql.org/docs/17/runtime-config-client.html#GUC-STATEMENT-TIMEOUT).

Commands: uniquely named `docker compose --env-file .env.example -p <project> up --build -d db backend`; `docker pause <isolated-db-id>` / `docker unpause <isolated-db-id>`; project `.venv\Scripts\python.exe <session-files>\f03_measure.py <loopback-url> outage <cycle>` for five Windows cycles; `docker run --rm --network <project>_database ... f03-corrective-test:local python /tmp/measure.py http://instrumented:8000 outage <cycle>` for five Docker cycles; analogous `f03_raw_measure.py` controls; the local-only cProfile command; and `docker stop -t 5 <instrumented-container-id>`. Measurement suite and raw-control runs exited 0; a preliminary raw-control setup exited 1 because the instrumented container had only an internal network attached, then succeeded after attaching the isolated application network. All temporary containers and their newly created volumes were removed; `ai-career-agent_postgres_data` remained present.

At this point no further application-code correction had been made and the verdict was FAIL. The subsequent correction and validation follow.

## M01-F03 scoped driver deadline correction

The owner selected the shared-pool approach. The readiness check now supplies a three-second context deadline to a Psycopg connection subclass using the existing SQLAlchemy engine and pool. Driver `wait()` calls use the remaining deadline; an operational error closes the connection. Ordinary session operations do not inherit the deadline. The response timeout, generic 503, pool limit and per-process single-flight behavior are unchanged. This bounds the tested stalled driver I/O, not synchronous DNS or arbitrary blocking outside `wait()`.

| Check | Actual command / evidence | Result |
|---|---|---|
| Host backend suite | `.venv\Scripts\python.exe -m pytest apps\backend\tests -q -s -p no:cacheprovider` with project `PYTHONPATH` and isolated PostgreSQL settings | Exit 0; 14 passed, one Starlette/httpx deprecation warning. The real stalled-query regression returned 80 generic 503s in 3012.4 ms, one check, zero checked out. |
| Test-stage backend suite | `docker build --target test -f apps\backend\Dockerfile -t f03-corrective-test:local .`, then `docker run --rm --network <isolated-project>_database ... f03-corrective-test:local python -m pytest apps/backend/tests -q -s -p no:cacheprovider` | Build and test exited 0; 14 passed, one warning. Real stalled-query regression: 3020.1 ms, one check, zero checked out. |
| Ruff lint | `.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0 after correcting an initial import-sort failure. |
| Ruff format | `.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0 after formatting an initial failure. |
| Strict mypy | `.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit 0. |
| Frontend types | `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| Python lock | `uv lock --check --offline` | Exit 0. |
| pnpm lock | `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts --offline` | Exit 0. |
| Compose runtime | Isolated `docker compose --env-file .env.example -p <project> up --build -d`, HTTP probes, DB pause/unpause and stop/start | Healthy ready 200; stopped DB live 200 and ready 503; restart recovered ready 200. Runtime image had no `/workspace/apps/backend/tests` directory. |
| Isolated migrations | `.venv\Scripts\alembic.exe -c alembic.ini` with `upgrade head` twice, `downgrade base`, `upgrade head`, `downgrade base`; SQL schema checks | Every operation exited 0; synthetic special-character password; revision `0c7a2f6b1d4e`; zero business tables and zero version rows after downgrade. |
| Raw TCP outage cycles | `f03_raw_measure.py` against an isolated instrumented Compose backend, five Windows and five Docker-network 80-request cycles; DB paused during each | All batches had generic 503s, one started/peak check, zero active and checked out while DB remained paused, and recovery 200 after unpause. Windows maxima 3013.87-3016.88 ms; Docker maxima 3004.61-3007.07 ms. Driver check durations approximately 3000.32-3001.43 ms. |
| Paused-DB graceful shutdown | `docker stop -t 5 <isolated-compose-backend>` while its PostgreSQL container was paused | In-flight ready 503; 2893.6 ms; Uvicorn logged application shutdown complete and server process finished; container exit 143 on SIGTERM. After DB health recovered and backend restart, ready 200. |
| Stalled resolver | A session-only wrapper patched `socket.getaddrinfo` for the database host to wait indefinitely, then invoked two ready requests and `docker stop -t 5 <instrumented-container>` | Reproduction command exit 0: both ready responses 503 while real PostgreSQL `pg_isready` exited 0; one active check and one checked-out pool slot persisted. Stop took 5721.8 ms and container exit was 137. This simulates a stuck resolver; it does not assert an actual resolver failed. |

The original larger shutdown harness exited 1 because it expected exit 0 rather than Uvicorn's SIGTERM-derived exit 143. A first targeted rerun verified the graceful shutdown but failed its restart check because PostgreSQL was still unhealthy immediately after unpause. The final rerun waited for database health and passed; neither failure was silently treated as a pass.

All six original acceptance scenarios were exercised again. The liveness, healthy readiness, safe unavailable response and isolated migration scenarios passed for tested conditions. The server response guard held at three seconds in instrumented tests, but the original HTTPX client timing exceeded the unchanged 3750 ms limit and indefinitely stalled resolver recovery/shutdown remains unbounded. Thus the overall recommendation remains **FAIL**, not owner approval. Temporary isolated resources were removed; `ai-career-agent_postgres_data` was retained.

### Post-correction HTTPX repeat

The same session-only HTTPX instrumented outage driver was rerun for five 80-request cycles from Windows and five from the Docker network. Each cycle used a paused PostgreSQL container, followed by unpause and verified readiness recovery. Results below are milliseconds, nearest-rank percentiles. The driver reports but does not assert the 3750 ms threshold; its exit 0 means the status, body, liveness and recovery assertions passed, not that every timing met the threshold.

| Origin/run | Client latency: min / median / p95 / p99 / max | Requests over 3750 ms |
|---|---|---|
| Windows 1 | 3113.29 / 3321.18 / 3468.99 / 3548.14 / 3548.14 | 0 |
| Windows 2 | 3113.72 / 3256.62 / 3381.07 / 3432.44 / 3432.44 | 0 |
| Windows 3 | 3123.16 / 3265.76 / 3384.10 / 3463.93 / 3463.93 | 0 |
| Windows 4 | 3140.12 / 3262.58 / 3356.63 / 3466.17 / 3466.17 | 0 |
| Windows 5 | 3257.75 / 3636.18 / 6403.01 / 6612.93 / 6612.93 | 25 |
| Docker 1 | 3079.07 / 3222.25 / 3319.43 / 3415.61 / 3415.61 | 0 |
| Docker 2 | 3048.83 / 3141.70 / 3200.12 / 3264.63 / 3264.63 | 0 |
| Docker 3 | 3034.16 / 3098.17 / 3145.55 / 3178.09 / 3178.09 | 0 |
| Docker 4 | 3048.96 / 3112.82 / 3165.26 / 3173.39 / 3173.39 | 0 |
| Docker 5 | 3186.22 / 3302.54 / 3462.86 / 3569.86 / 3569.86 | 0 |

Across these runs the maximum server request duration was 3002.49 ms; later requests shared an already-running check and therefore often returned sooner. The Windows fifth run had pre-send median 2208.52 ms and maximum 4191.39 ms, demonstrating substantial client-side delay. Server loop-lag p95 ranged from 0.55 to 0.98 ms; its largest individual sample was 56.04 ms. Windows client-loop p95 ranged from 41.19 to 67.68 ms, maximum 537.41 ms; Docker client-loop p95 ranged from 15.68 to 45.77 ms, maximum 268.56 ms. Watchdog samples are not independent per-request measurements. The earlier matched raw-TCP residual estimates include scheduling and instrumentation and are not pure Docker wire latency.

All responses were generic 503, live returned 200, and all cycles recovered to ready 200 with zero active checks and zero checkouts. Peak concurrent checks were one in every cycle. Nine cycles started one check; Windows cycle 5 started two **sequential** checks because late arrivals came after the first timed-out operation completed. Observed check durations were 3000.32-3008.76 ms. The Windows fifth cycle remains a timing failure despite the successful functional assertions.

Commands: unique-project `docker compose --env-file .env.example -p <project> up -d db backend`; `docker pause <isolated-db-id>`; `.venv\Scripts\python.exe <session-files>\f03_measure.py <loopback-url> outage <cycle>` for Windows, and `docker run --rm --network <project>_database ... f03-corrective-test:local python /tmp/f03_measure.py <instrumented-url> outage <cycle>` for Docker; then `docker unpause <isolated-db-id>` and readiness/checkout checks. Final harness exited 0 with the timing exception above. An initial harness invocation was interrupted after its client mode was found incorrect; it produced no valid timing evidence. The uniquely named temporary containers, image and volume were removed.

Final worktree verification: `git diff --check` exited 0; `docker volume inspect ai-career-agent_postgres_data --format '{{.Name}}'` exited 0. Branch `feature/m01-f03` retains the uncommitted corrective diff; no commit, push or merge was performed.

## M01-F03 bounded DNS investigation — decision pending

The current Psycopg 3.3.11 `Connection.connect()` uses synchronous `socket.getaddrinfo()` before `_connect_attempt`. Its async resolver uses `asyncio` `getaddrinfo`, which delegates to `run_in_executor`; a cancelled future does not terminate an already-running resolver thread. The installed driver's `_connect_attempt` is timed per address, not globally across all resolved addresses. Inspection command: `.venv\Scripts\python.exe -c "import inspect, psycopg._conninfo_attempts, psycopg.connection; print(inspect.getsource(psycopg._conninfo_attempts)); print(inspect.getsource(psycopg.connection.Connection.connect))"`; exit 0. Async resolver and loop implementation were inspected using `inspect.getsource`; exit 0.

The session-only `f03_resolver_isolation_probe.py` spawned independent Python child processes. Each healthy child ran `socket.getaddrinfo('localhost', 5432)`; the stalled child replaced `getaddrinfo` with a 60-second sleep. The parent used a one-second timeout, explicitly killed the stalled child and waited for its exit, then started another healthy resolver. This is a feasibility probe, **not** an integrated readiness, genuine network-DNS, security, or shutdown test.

| Environment | Command | Result |
|---|---|---|
| Windows | `.venv\Scripts\python.exe <session-only-probe>` | Exit 0; healthy 231.0 ms; stalled child killed/reaped at 1025.5 ms, child exit 1; fresh healthy child 161.7 ms. |
| Container | `docker run --rm --network none --mount type=bind,source=<session-only-probe>,target=/tmp/f03_resolver_probe.py,readonly f03-corrective-test:local python /tmp/f03_resolver_probe.py` | Exit 0; healthy 215.8 ms; stalled child killed/reaped at 1002.4 ms, child exit -9; fresh healthy child 215.3 ms. |

No application implementation was changed. Subprocess isolation changes the runtime process model and needs owner approval and further validation before integration. Notably, the prototype does not establish preservation of NSS/search-domain behavior, TLS hostname verification, multi-address fallback, secret handling, shared-pool cleanup or the complete three-second connection budget. Prior acceptance and 80-request timing results above are historical; they were **not rerun** in this investigation.

Current quality checks:

| Command | Result |
|---|---|
| `.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0. |
| `.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0; 8 files formatted. |
| `.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit 0; 6 source files. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `uv lock --check --offline` | Exit 0. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts --offline` | Exit 0. |
| `docker volume inspect ai-career-agent_postgres_data --format '{{.Name}}'` | Exit 0; existing volume retained. |

Current verdict remains **FAIL**. Backend pytest, six acceptance scenarios, new 80-request cycles, Compose integration and migration checks have not been rerun in this investigation; the previous results must not be presented as new passes. No commit, push, merge, or F04 work was performed.

## M01-F03 owner-approved resolver subprocess correction

The preceding investigation was a historical decision point. The owner subsequently approved the resolver subprocess approach, not F03 itself. At that stage, the implementation kept the original SQLAlchemy engine, pool and single-flight guard. For a new readiness connection, a short-lived child used the installed Psycopg/system resolver; hostnames were retained alongside resolved addresses. The child received a resolver-specific environment allowlist, not database passwords or arbitrary API-key variables. A timed-out child was killed and reaped; ordinary database connections retained the original driver path. The remaining deadline was apportioned among multiple connection attempts so fallback could not multiply the readiness deadline. This could shorten the time available to an individual address.

Psycopg 3.3.11 private resolution and connection-attempt internals are used and must be revalidated when upgrading. The child environment may not cover unusual NSS modules requiring other environment variables. OS process creation/termination and arbitrary blocking outside the timed driver waits do not have a universal hard real-time guarantee.

| Check | Command / evidence | Result |
|---|---|---|
| Host backend suite | `.venv\Scripts\python.exe -m pytest apps\backend\tests -q -s -p no:cacheprovider` with project `PYTHONPATH` and a temporary PostgreSQL container | Exit 0; **20 passed**, one Starlette/httpx deprecation warning. The two 80-request stalled-DNS cycles took 3032.0/3040.3 ms; each reaped its resolver, released the actual pool slot and recovered. Actual pool-exhaustion cycles took 3029.6/3024.5 ms. |
| Container backend suite | `docker run --rm --network <isolated-project>_database ... f03-dns-test:local python -m pytest apps/backend/tests -q -s -p no:cacheprovider` with current source/tests bind-mounted read-only | Exit 0; **20 passed**, one warning. Stalled-DNS cycles took 3026.4/3041.7 ms; pool-exhaustion cycles took 3027.8/3009.7 ms. |
| DNS cases | Backend tests exercise an actual failed `.invalid` lookup, a delayed `getaddrinfo`, a deliberately blocked `getaddrinfo` inside the resolver child, child reaping, liveness, repeated recovery and normal database operations without the readiness resolver | Passed on host and in container as part of the suites above. Synthetic blocking is not a real system DNS outage. |
| Repeated DNS resource check | Session-only `f03_dns_cycles.ps1` against an isolated PostgreSQL container and instrumented backend | Exit 0; three cycles each returned 503 and recovered to 200; child counts 1/2/3 cumulative with zero alive, zero active checks and zero checkouts after each. Application thread count remained 3, initially `MainThread`, `uvloop_0` and `AnyIO worker thread`. No unretrieved-future event in the logs. |
| DNS shutdown | Session-only instrumented production-image backend; simulated blocked child; `docker stop -t 5 <backend>` | In-flight ready 503; shutdown 3734.7 ms, container exit 0 and shutdown-complete logs. Separate preceding outage check observed one child, then zero live children/active checks/checkouts and recovery 200. |
| PostgreSQL shutdown | Session-only `f03_pg_shutdown.ps1` with a paused isolated database and production backend | Exit 0; in-flight ready 503; backend shutdown 3201.5 ms, container exit 0 and shutdown-complete logs; no unretrieved-future event. |
| TLS and host behavior | Synthetic one-day TLS certificate and isolated PostgreSQL; `PGSSLMODE=verify-full` in `f03_tls_probe.py` | Exit 0: correct hostname connected with TLS; incorrect hostname rejected; inherited `PGHOSTADDR` and `prefer-standby` primary fallback succeeded. Synthetic key and certificate were removed afterwards. |
| Compose | `docker compose --env-file .env.example -p <isolated-project> up --build -d` and `docker compose --env-file .env.example -p f03-config-check config --quiet` | Compose config exit 0; web and healthy ready 200; runtime image had no test directory. Stopped DB gave live 200, ready 503 in 3022 ms; restart recovered ready 200. |
| Isolated Alembic | Synthetic special-character password; isolated DB; Alembic `upgrade head` twice, `downgrade base`, `upgrade head`, `downgrade base`, querying revision and schema after each | Final harness exit 0; every migration exit 0; each upgrade reached `0c7a2f6b1d4e`; each downgrade had zero revision rows; zero business tables throughout. |
| Ruff | `.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests apps\backend\migrations`; `.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests apps\backend\migrations` | Both exit 0; 9 files formatted. |
| Strict mypy | `.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit 0; 7 source files. |
| Frontend | `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| Locks | `uv lock --check --offline`; `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts --offline` | Both exit 0. |

### Strict final HTTPX concurrency results

Each row is an 80-request outage cycle; values are milliseconds, nearest-rank percentiles. The driver now asserts the unchanged 3750 ms limit and exits 2 when any request exceeds it. All statuses were generic 503, liveness was 200, peak concurrent database checks were one, and every cycle recovered to 200 with zero active checks and checkouts.

| Origin/run | Client latency: min / median / p95 / p99 / max | Over 3750 ms | Pre-send median / max | Max server duration |
|---|---|---:|---|---:|
| Windows 1 | 3370.62 / 6205.08 / 6878.57 / 6945.32 / 6945.32 | 76 | 3736.31 / 5599.71 | 3002.50 |
| Windows 2 | 3222.95 / 3470.29 / 6308.27 / 6448.97 / 6448.97 | 16 | 1996.31 / 4005.38 | 3001.32 |
| Windows 3 | 3440.77 / 4076.21 / 6774.21 / 7079.72 / 7079.72 | 67 | 2885.43 / 5566.33 | 3003.10 |
| Windows 4 | 3456.27 / 4111.42 / 6714.58 / 6851.66 / 6851.66 | 66 | 3035.60 / 5661.29 | 3001.54 |
| Windows 5 | 3339.21 / 3591.29 / 6404.30 / 6485.42 / 6485.42 | 30 | 2334.40 / 4640.56 | 3001.67 |
| Docker 1 | 3087.10 / 3154.40 / 3232.40 / 3297.26 / 3297.26 | 0 | 681.86 / 1063.82 | 3001.84 |
| Docker 2 | 3074.13 / 3189.84 / 3293.80 / 3395.30 / 3395.30 | 0 | 963.92 / 1574.24 | 3002.47 |
| Docker 3 | 3050.93 / 3160.49 / 3238.80 / 3309.31 / 3309.31 | 0 | 843.84 / 1348.10 | 3000.40 |
| Docker 4 | 3042.13 / 3181.24 / 3278.62 / 3331.30 / 3331.30 | 0 | 786.37 / 1259.24 | 3000.71 |
| Docker 5 | 3050.55 / 3140.62 / 3198.86 / 3266.82 / 3266.82 | 0 | 721.82 / 1143.68 | 3000.69 |

Windows server event-loop p95 was 0.75-0.83 ms and maximum sample 96.50 ms; Windows client-loop p95 was 78.23-137.19 ms and maximum 835.50 ms. Docker server-loop p95 was 0.61-0.71 ms and maximum 6.50 ms; Docker client-loop p95 was 22.46-35.49 ms and maximum 254.59 ms. Watchdog samples are not independent per-request measurements. Observed database-check durations were 3000.33-3001.55 ms. Five Windows cycles each started two **sequential** checks because requests arrived after the first ended; peak concurrent work remained one.

Commands: unique-project `docker compose --env-file .env.example -p <project> up --build -d`; pause/unpause the isolated database; `.venv\Scripts\python.exe <session-files>\f03_measure.py <loopback-url> outage <cycle>` for Windows and `docker run --rm --network <project>_database ... f03-dns-test:local python /tmp/f03_measure.py <instrumented-url> outage <cycle>` for Docker. Five Windows threshold assertions exited 2; five Docker assertions exited 0. The complete integration harness exited 2 because of the five Windows timing failures, not because functional assertions were treated as passes.

Earlier attempts are retained as evidence: an initial host suite exited 1 with 16 passed/2 failed because slow resolution plus an IPv6-first attempt exhausted the budget before IPv4 fallback; allocating the remaining budget across attempts corrected the retest. A probe also found that an inherited `PGHOSTADDR` initially produced an empty child result; it was corrected and regression-tested. A preliminary integration run recorded Windows cycle 2 at 6456.06 ms with 17 over threshold and cycle 3 at 6411.20 ms with 9 over; its other Windows and all Docker cycles met the limit, but the harness exited 1 because PowerShell had not loaded `System.Net.Http`. Two preliminary migration harnesses exited 1 after successful downgrade because they attempted `.Trim()` on an empty result; the corrected harness above passed. Initial Ruff import/format and mypy errors were corrected before the final checks.

Overall recommendation: **FAIL** because the mandatory Windows HTTPX threshold failed. The existing PostgreSQL volume was retained. No F03 owner approval, commit, push, merge, or F04 work occurred.

Final worktree: `git diff --check` exited 0 for tracked changes; `git status --short --branch` showed `feature/m01-f03`, 12 modified tracked files and the new untracked `apps/backend/src/core/resolver.py`. The untracked file was included in Ruff, mypy, host tests and container tests, but not in `git diff --check`. The temporary `f03-dns-test:local` image was removed; the pre-existing PostgreSQL volume was verified present.

## M01-F03 independent client investigation

This section reports a new investigation, not a replacement for the failed HTTPX results above. No production code was changed. The existing resolver, shared SQLAlchemy engine/pool and single-flight implementation were retained. All test databases and synthetic TLS certificates were isolated; the existing `ai-career-agent_postgres_data` volume was not modified and its final inspection exited 0.

### Methods and limitations

The independent driver uses Python standard-library asyncio streams and HTTP/1.1, not HTTPX. Each request owns a dedicated TCP connection, so there is no client connection-pool acquisition or queue: pool wait is **not applicable**, not a measured zero-duration HTTPX wait. Cold runs opened 80 new connections after the batch barrier. Warm runs pre-established 80 connections and issued liveness requests before the barrier. Client DNS was resolved once before the measured burst. The server was the existing production-image application wrapped by session-only ASGI timing and database-check instrumentation; it used the actual application engine and pool. The isolated PostgreSQL container was paused for each outage and unpaused for each recovery.

The table gives milliseconds, in **minimum / median / p95 / p99 / maximum** order for the 80 completed requests; percentiles use nearest rank. E2E starts when each request task begins and ends when its complete response is read, matching the original client's start convention. Scheduling is barrier release to task start; its maximum is listed separately and is not included in that task's E2E. Connect is cold TCP establishment or zero during an already-warm burst. Write is `writer.write` plus `drain` into the local transport, **not** measured one-way wire transmission. Server is ASGI invocation to completion; DB is the one observed `_query` duration. Residual is client E2E minus matched server duration; it combines local scheduling, connection setup, buffering, network and instrumentation, and is not pure network latency. Host/container clocks were not subtracted. One-way wire time and Docker networking alone cannot be isolated with these probes.

| Origin / mode / cycle | E2E min / med / p95 / p99 / max | Scheduling max | Connect max | Write max | Server max | DB check | Residual max | Over 3750 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Windows cold 1 | 3034.50 / 3053.93 / 3068.21 / 3070.07 / 3070.07 | 52.28 | 65.00 | 1.08 | 3001.10 | 3000.63 | 71.70 | 0 |
| Windows cold 2 | 3050.38 / 3061.79 / 3067.76 / 3071.72 / 3071.72 | 53.19 | 61.81 | 0.32 | 3018.97 | 3002.05 | 72.45 | 0 |
| Windows cold 3 | 3043.35 / 3059.34 / 3069.95 / 3072.27 / 3072.27 | 54.39 | 65.18 | 0.35 | 3010.79 | 3000.73 | 70.67 | 0 |
| Windows cold 4 | 3031.81 / 3043.09 / 3051.91 / 3052.95 / 3052.95 | 38.15 | 46.04 | 0.14 | 3009.23 | 3000.49 | 52.87 | 0 |
| Windows cold 5 | 3031.53 / 3051.64 / 3067.45 / 3068.77 / 3068.77 | 52.26 | 61.28 | 0.33 | 3003.96 | 3000.95 | 69.91 | 0 |
| Docker cold 1 | 3011.56 / 3027.91 / 3029.44 / 3029.60 / 3029.60 | 23.20 | 27.06 | 0.22 | 3001.20 | 3000.84 | 30.96 | 0 |
| Docker cold 2 | 3011.22 / 3034.99 / 3038.63 / 3038.81 / 3038.81 | 33.75 | 37.28 | 0.12 | 3000.45 | 3000.41 | 42.30 | 0 |
| Docker cold 3 | 3017.15 / 3039.87 / 3042.64 / 3042.75 / 3042.75 | 32.79 | 40.30 | 0.25 | 3000.76 | 3000.39 | 43.47 | 0 |
| Docker cold 4 | 3010.35 / 3031.82 / 3032.54 / 3032.81 / 3032.81 | 27.22 | 30.39 | 0.13 | 3000.99 | 3001.06 | 33.00 | 0 |
| Docker cold 5 | 3013.74 / 3031.24 / 3032.81 / 3032.91 / 3032.91 | 24.26 | 30.61 | 0.17 | 3001.78 | 3000.55 | 34.75 | 0 |
| Windows warm 1 | 3003.98 / 3006.93 / 3008.30 / 3008.87 / 3008.87 | 9.09 | 0 | 0.19 | 3002.31 | 3000.44 | 12.56 | 0 |
| Windows warm 2 | 3003.95 / 3008.44 / 3013.27 / 3013.68 / 3013.68 | 4.76 | 0 | 0.22 | 3001.80 | 3001.46 | 14.96 | 0 |
| Windows warm 3 | 3003.52 / 3008.94 / 3010.55 / 3010.75 / 3010.75 | 6.84 | 0 | 0.24 | 3001.57 | 3001.14 | 10.86 | 0 |
| Windows warm 4 | 3002.46 / 3007.38 / 3009.50 / 3009.95 / 3009.95 | 4.74 | 0 | 0.26 | 3000.94 | 3000.31 | 13.63 | 0 |
| Windows warm 5 | 3001.65 / 3005.95 / 3007.74 / 3008.14 / 3008.14 | 3.10 | 0 | 0.12 | 3001.78 | 3000.50 | 7.59 | 0 |
| Docker warm 1 | 3002.11 / 3005.79 / 3007.23 / 3007.30 / 3007.30 | 2.13 | 0 | 0.07 | 3001.78 | 3000.46 | 11.47 | 0 |
| Docker warm 2 | 3002.72 / 3007.89 / 3012.77 / 3013.25 / 3013.25 | 3.75 | 0 | 0.39 | 3001.81 | 3000.57 | 14.35 | 0 |
| Docker warm 3 | 3001.65 / 3005.64 / 3007.50 / 3007.56 / 3007.56 | 2.73 | 0 | 0.11 | 3001.14 | 3000.40 | 19.80 | 0 |
| Docker warm 4 | 3001.59 / 3002.93 / 3004.19 / 3004.26 / 3004.26 | 1.89 | 0 | 0.05 | 3001.31 | 3000.39 | 7.68 | 0 |
| Docker warm 5 | 2998.15 / 2999.67 / 3001.48 / 3001.62 / 3001.62 | 7.66 | 0 | 0.26 | 3000.76 | 3000.71 | 9.96 | 0 |

Across warm setup, per-cycle TCP connection maxima were Windows 44.16/54.44/51.30/45.70/30.96 ms and Docker 25.52/38.03/40.17/30.00/25.62 ms. Including barrier-to-task scheduling, the largest batch-release-to-response times were 3103.57 ms for Windows cold, 3049.96 ms Docker cold, 3017.79 ms Windows warm and 3017.00 ms Docker warm. Client event-loop watchdog maximum was 46.03 ms Windows cold, 18.10 ms Windows warm, 19.08 ms Docker cold and 2.19 ms Docker warm; server watchdog maximum was 59.39/9.93/59.14/8.40 ms respectively. Watchdog samples are not independent per-request measurements.

Every alternative-client cycle returned 80 generic 503s, live 200, peak one check, one submitted/started check, zero active checks and zero checkouts after completion, followed by ready 200 after PostgreSQL unpause. Live probes took 4.41-86.23 ms on Windows and 1.74-64.28 ms in Docker. No unretrieved-future event appeared in the instrumented backend logs.

### Repeated original HTTPX driver, same environment

Five additional warm 80-request outage cycles per location used the original HTTPX driver and unchanged 3750 ms assertion. Every Windows cycle exited 2; every Docker cycle exited 0. All 30 alternative/HTTPX cycles recovered and returned generic 503s while paused. The following latency distributions are ms, min / median / p95 / p99 / max:

| Origin / cycle | E2E | Requests over 3750 ms | Pre-send median / max | Server max |
|---|---|---:|---|---:|
| Windows 1 | 3518.64 / 3805.43 / 6481.05 / 6577.84 / 6577.84 | 43 | 2431.19 / 5378.01 | 3001.82 |
| Windows 2 | 3516.22 / 6271.40 / 6921.33 / 7216.84 / 7216.84 | 74 | 3789.44 / 5814.63 | 3000.61 |
| Windows 3 | 3390.06 / 3851.19 / 6522.45 / 6636.25 / 6636.25 | 45 | 2880.04 / 5116.00 | 3001.04 |
| Windows 4 | 3345.65 / 3620.88 / 6369.54 / 6567.07 / 6567.07 | 27 | 2152.12 / 4309.70 | 3003.13 |
| Windows 5 | 3202.25 / 3415.80 / 3607.60 / 3767.51 / 3767.51 | 1 | 1968.44 / 3378.53 | 3002.12 |
| Docker 1 | 3040.08 / 3118.11 / 3183.90 / 3194.09 / 3194.09 | 0 | 684.38 / 1038.21 | 3000.77 |
| Docker 2 | 3066.57 / 3146.53 / 3215.34 / 3286.37 / 3286.37 | 0 | 642.74 / 1005.50 | 3001.38 |
| Docker 3 | 3080.77 / 3257.71 / 3371.38 / 3498.17 / 3498.17 | 0 | 1157.58 / 1846.08 | 3002.63 |
| Docker 4 | 3093.41 / 3292.84 / 3420.50 / 3564.37 / 3564.37 | 0 | 1254.02 / 1923.45 | 3002.28 |
| Docker 5 | 3048.88 / 3161.84 / 3234.32 / 3308.97 / 3308.97 | 0 | 932.75 / 1393.39 | 3000.25 |

A separate two-cycle-per-origin HTTPX pool probe, which adds timing hooks and whose four cycles happened to meet the threshold, measured 808-819 readiness assignment attempts for 80 requests. The synchronous httpcore assignment calls after reset totaled 1338.17-1747.08 ms on Windows and 834.00-1268.04 ms in Docker; this total also includes liveness/metrics pool calls. Explicit `wait_for_connection` await durations were at most 0.01 ms; most observed delay occurred before assignment, including repeated assignment attempts and client scheduling. The 808-819 observations are retry attempts, not independent HTTP requests. Instrumentation has overhead. The controls and fresh traces support client-side HTTPX/httpcore pool churn and Windows scheduling as major contributors, rather than a demonstrated application-processing defect. They do not separately quantify Windows scheduling versus HTTPX computation or prove the exact cause of every HTTPX failure.

### Regression commands and actual outcomes

For these session-only probes, `<session>` means `$env:USERPROFILE\.copilot\session-state\1199c10e-40c6-4573-8f55-53713c32c38b\files`. The scripts and complete raw JSON distributions are session artifacts, not versioned project tests; reproduction requires retaining those files. They use unique container/network names, synthetic credentials and project-local tools; the Compose override publishes only the isolated test DB on loopback.

| Command | Actual result |
|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_alt_integration.ps1` | Corrected harness: exit **1**, because the numeric-host backend suite failed and five Windows HTTPX cycles exited 2. Compose startup/config, web/ready 200, test-free production image, migration sequence, 20 alternative-client cycles, ten HTTPX cycles, repeated DNS cleanup and DNS shutdown were executed. An initial harness run also exited 1: the internal-only Docker network made host ports unavailable, causing six host failures and preventing concurrency tests; its harness network attachment was corrected, not hidden. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_extra_validation.ps1` | With `DATABASE_HOST=localhost`: exit 0; host backend **20 passed**, one Starlette/httpx deprecation warning; three focused stalled-DNS repeats each **1 passed**. Paused-DB graceful shutdown: ready 503, 3301.28 ms, exit 0 and shutdown-complete logs. Synthetic TLS `verify-full` accepted the correct name over TLS, rejected the wrong name, and passed inherited `PGHOSTADDR` and `prefer-standby` fallback. |
| Same extra validation with `DATABASE_HOST=127.0.0.1` | Exit **1**; host suite **18 passed, 2 failed**, and three focused stalled-DNS tests each failed. Diagnostic: all 80 responses were 200 and the resolver child exited 0, rather than stalling. Psycopg's `_resolve_hostnames` explicitly skips `getaddrinfo` for numeric IPs, so this test injection is not triggered; the slow-DNS test can also pass spuriously when process startup alone takes 600 ms. The preceding corrected Compose harness with numeric host had **19 passed, 1 failed**. These are configuration-dependent test defects, not evidence that a numeric IP needs DNS. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_pool_probe.ps1` | Exit 0; two additional instrumented HTTPX cycles per location happened to meet 3750 ms; see pool timing explanation above. |
| Container: `python -m pytest apps/backend/tests -q -s -p no:cacheprovider` in isolated test-stage image | Exit 0; **20 passed**, one warning. Two real application-pool exhaustion cycles 3010.4/3010.7 ms; stalled PostgreSQL query 3016.7 ms; two stalled-DNS cycles 3025.2/3029.0 ms; each released checkouts and recovered. |
| Host: `.venv\Scripts\python.exe -m pytest apps\backend\tests -q -s -p no:cacheprovider -p f03_pytest_debug` with isolated PostgreSQL and `DATABASE_HOST=localhost` | Exit 0; **20 passed**, one warning. Actual-pool cycles 3036.0/3034.9 ms; stalled query 3016.3 ms; stalled DNS 3033.5/3022.0 ms. The session-only plugin reports assertion context without modifying application/test code. |
| `.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0. |
| `.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0; 9 files. |
| `.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit 0; strict mode, 7 source files. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `uv lock --check --offline` | Exit 0. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --lockfile-only --frozen-lockfile --ignore-scripts --offline` | Exit 0; lock-only validation, no dependency install. |
| Isolated `alembic -c alembic.ini upgrade head` twice, `downgrade base`, `upgrade head`, `downgrade base` in Compose backend | Every step exited 0 with a synthetic special-character password; each upgrade reached `0c7a2f6b1d4e`, each downgrade had zero revision rows, and no business tables existed at any step. |
| Isolated Compose outage and shutdown probes in the harnesses | Stopped DB: live 200, ready 503 in 3027.31 ms, restart ready 200. Three blocked-DNS cycles: 503 then 200, zero live children/checks/checkouts, unchanged two application threads. A separate blocked-DNS shutdown: live 200, ready 503, 3694.77 ms, exit 0 and shutdown-complete logs. No unretrieved-future event was observed. |
| `git diff --check` | Exit 0 for tracked changes; the pre-existing untracked resolver is not included. |
| `git diff --no-index --check -- NUL apps\backend\src\core\resolver.py` | Exit 1 for the new-file difference; no whitespace diagnostics were emitted. |

**Current recommendation: FAIL.** The original Windows HTTPX timing assertion failed in all five repeated cycles, despite all independent-client cycles passing; the numeric-host DNS test failures are also unresolved. The six acceptance results and remaining limitations are in TRACEABILITY and REVIEW_REPORT. No F03 owner approval, commit, push, merge, or F04 work occurred.

This investigation modified `docs/handover/TEST_REPORT.md`, `REVIEW_REPORT.md`, `IMPLEMENTATION_STATUS.md`, `KNOWN_ISSUES.md`, `PROJECT_CONTEXT.md` and `planning/TRACEABILITY.md`. The already-dirty worktree also contains prior changes to `README.md`, `apps/backend/Dockerfile`, `apps/backend/src/main.py`, `apps/backend/src/core/database.py`, `apps/backend/tests/test_config_database.py` and `apps/backend/tests/test_health.py`, plus untracked `apps/backend/src/core/resolver.py`; those pre-existing application and test changes were preserved.

## M01-F03 final corrective validation

The preceding FAIL and its results are historical, not erased. The owner subsequently authorized the independent non-HTTPX driver as the primary timing method, retaining the 3750 ms limit, three-second readiness deadline and 80-request concurrency. The DNS tests now select a synthetic hostname independently of ambient configuration and assert the child reached the injected lookup; separate numeric-IP coverage was added. No production code was changed during this validation.

### Primary timing measurements

Command: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_acceptance.ps1` (exit 0). The repository-controlled harness used isolated tmpfs PostgreSQL, synthetic credentials, no retries and dedicated client connections. It measured all 80 requests from batch release to response completion; cold connection establishment and scheduling are included. Warm connections were established beforehand and timed separately. Every cycle had zero errors and zero requests above 3750 ms, generic 503, live 200, one submitted/started check and peak one, no active check or checked-out connection afterwards, and ready 200 after DB recovery. The diagnostic wrapper is test-only and must not be deployed.

All values below are milliseconds, nearest-rank percentiles, 80 requests per cycle:

| Origin / mode / cycle | Min | Median | P95 | P99 | Max | DB check | Max server |
|---|---:|---:|---:|---:|---:|---:|---:|
| Windows cold 1 | 3047.31 | 3056.63 | 3062.46 | 3063.99 | 3063.99 | 3001.80 | 3006.30 |
| Windows cold 2 | 3046.37 | 3053.23 | 3058.52 | 3059.57 | 3059.57 | 3002.39 | 3001.94 |
| Windows cold 3 | 3033.75 | 3040.82 | 3046.44 | 3047.25 | 3047.25 | 3001.07 | 3003.31 |
| Windows cold 4 | 3037.18 | 3044.39 | 3050.12 | 3050.36 | 3050.36 | 3000.56 | 3001.66 |
| Windows cold 5 | 3055.92 | 3064.18 | 3071.62 | 3071.75 | 3071.75 | 3001.03 | 3001.35 |
| Docker cold 1 | 3032.99 | 3035.36 | 3036.91 | 3037.15 | 3037.15 | 3000.39 | 3000.62 |
| Docker cold 2 | 3030.47 | 3033.74 | 3035.45 | 3035.70 | 3035.70 | 3000.80 | 3000.82 |
| Docker cold 3 | 3040.13 | 3042.95 | 3045.26 | 3045.40 | 3045.40 | 3000.67 | 3000.58 |
| Docker cold 4 | 3039.68 | 3043.03 | 3043.98 | 3044.09 | 3044.09 | 3000.76 | 3001.04 |
| Docker cold 5 | 3028.57 | 3031.58 | 3033.19 | 3033.37 | 3033.37 | 3000.77 | 3000.66 |
| Windows warm 1 | 3004.10 | 3013.79 | 3020.89 | 3021.03 | 3021.03 | 3000.45 | 3001.23 |
| Windows warm 2 | 3003.49 | 3010.17 | 3017.70 | 3018.50 | 3018.50 | 3001.45 | 3002.18 |
| Windows warm 3 | 3003.32 | 3009.30 | 3013.41 | 3013.53 | 3013.53 | 3000.64 | 3001.00 |
| Windows warm 4 | 3004.05 | 3009.80 | 3013.71 | 3017.04 | 3017.04 | 3000.53 | 3001.83 |
| Windows warm 5 | 3004.58 | 3011.19 | 3018.99 | 3019.17 | 3019.17 | 3000.40 | 3001.76 |
| Docker warm 1 | 3001.71 | 3004.84 | 3007.07 | 3007.44 | 3007.44 | 3000.90 | 3001.15 |
| Docker warm 2 | 3001.58 | 3005.03 | 3006.52 | 3006.94 | 3006.94 | 3000.37 | 3001.14 |
| Docker warm 3 | 3001.21 | 3004.36 | 3005.80 | 3006.06 | 3006.06 | 3001.24 | 3000.79 |
| Docker warm 4 | 3001.78 | 3005.38 | 3008.15 | 3008.38 | 3008.38 | 3000.89 | 3000.86 |
| Docker warm 5 | 3001.65 | 3004.35 | 3006.07 | 3006.26 | 3006.26 | 3000.46 | 3001.24 |

Across cycles, task scheduling ranged 0.05-43.83 ms, cold connection setup up to 52.16 ms, warm setup 4.31-51.29 ms before release, and local transport write/drain 0.01-0.29 ms. Dedicated connections have no client pool wait. The write measurement is not one-way transmission latency, which was not isolated; the timing components overlap and cannot be summed as an exact network decomposition. Instrumented server processing ranged 2993.61-3006.30 ms; database-check duration ranged 3000.37-3002.39 ms.

### Secondary HTTPX and regression evidence

`<session>` below is `$env:USERPROFILE\.copilot\session-state\1199c10e-40c6-4573-8f55-53713c32c38b\files`; these supplementary orchestration scripts and raw logs are session artifacts, not tracked standalone tests.

| Command | Actual outcome |
|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_alt_integration.ps1` | Exit **2**, zero functional failures and three secondary Windows HTTPX timing failures. Numeric-host Windows suite 21 passed; container suite 21 passed; each had one Starlette/httpx deprecation warning. The harness also performed the migration, outage, recovery and DNS probes below. |
| Same integration: Windows HTTPX cycles 1-5 | Requests over 3750 ms: **22 / 30 / 0 / 0 / 35**; maxima **6499.05 / 6415.80 / 3412.28 / 3550.20 / 6659.11 ms**. Docker cycles all had zero over; maxima **3267.23 / 3160.57 / 3183.47 / 3324.98 / 3374.48 ms**. These secondary results are not primary acceptance passes and earlier HTTPX failures remain above. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_extra_validation.ps1` | Exit 0; hostname-host suite 21 passed, one warning; three focused stalled-DNS repeats each 1 passed. Focused cycles 3033.5/3031.1, 3024.3/3019.5 and 3016.4/3015.0 ms; checked out 0 after each. |
| Isolated Alembic `upgrade head` twice, `downgrade base`, `upgrade head`, `downgrade base` in integration harness | Each exit 0. Upgrades reached `0c7a2f6b1d4e`; downgrades had zero revision rows; no business tables; synthetic special-character password. |
| Isolated outage and DNS probes in integration harness | Stopped DB: live 200, generic ready 503 in 3010.6 ms, then ready 200. Three blocked-DNS cycles each 503 then recovered 200; no running children, active checks or checkouts; two application threads before and after. DNS shutdown: live 200, ready 503, 3598.49 ms, exit 0 with clean logs and no unretrieved-future event. |
| Paused PostgreSQL shutdown and synthetic TLS probe in extra harness | Shutdown ready 503, 3327.31 ms, exit 0, clean logs, no unretrieved future. TLS `verify-full` accepted the correct hostname over encryption and rejected the wrong hostname; inherited host address and `prefer-standby` fallback succeeded. |
| `.\.venv\Scripts\ruff.exe check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py` | Exit 0. Initial check found BLE001 in the new harness; corrected before this rerun. |
| `.\.venv\Scripts\ruff.exe format --check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py` | Exit 0; 11 files. Initial formatting check failed and was corrected. |
| `.\.venv\Scripts\mypy.exe --strict apps\backend\src apps\backend\tests` | Exit 0; 7 source files. Initial strict mypy found one test typing error; corrected before rerun. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `uv lock --check --offline` | Exit 0. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --lockfile-only --frozen-lockfile --ignore-scripts --offline` | Exit 0, no installation. |
| `docker compose --env-file .env.example config --quiet` | Exit 0. |
| `git diff --check` | Exit 0 for tracked changes; untracked files require separate review. |
| `docker volume inspect ai-career-agent_postgres_data --format '{{.Name}}'` | Exit 0 after isolated runs. The existing named volume was not deleted or intentionally modified; inspect confirms existence, not a byte-for-byte data comparison. |

The corrected host DNS test runs demonstrate injected resolver entry and recovery, rather than relying on startup time. Current acceptance results TC-M01-F03-01 through -06 are PASS with the authorized primary method. This is not owner approval. The **closure/push gate is FAIL** because unresolved F02-LOW-01 remains a security issue under the owner's explicit no-unresolved-security-issue condition. Resolver private Psycopg APIs, restricted-environment custom NSS behavior, OS hard-real-time guarantees and intermittent HTTPX overhead remain limitations.

Final local Git checks: `git diff --check` exited 0; `git diff --no-index --check -- NUL <file>` for each of the four untracked files returned 1 for the new-file difference with no whitespace diagnostics. `git diff --cached --name-only` returned no staged files. `git check-ignore .env .venv\test node_modules\test .next\test output.log build.tsbuildinfo` matched all examples. A local pattern scan of all 16 modified/untracked files found zero private-key markers or GitHub, AWS, Google or JWT token patterns; this limited scan does not establish absence of other credentials or personal data. F02-LOW-01 remains unresolved. The resolver and three harness files remain untracked because the conditional commit/push is blocked.

## F02-LOW-01 security correction and hardened F03 rerun

The preceding F02 blocker is historical. The current local Compose configuration adds read-only root filesystems, `cap_drop: ALL` and `no-new-privileges`; PostgreSQL explicitly adds `CHOWN`, `DAC_OVERRIDE`, `SETGID` and `SETUID` for the official entrypoint and existing-volume ownership traversal. `/tmp`, the PostgreSQL socket directory and web `.next` cache use disposable tmpfs; PostgreSQL data retains its named volume. The changes do not establish security of an undefined production deployment.

| Command | Actual outcome |
|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_hardening_validation.ps1` | Exit 0. Isolated Compose startup: web 200, ready 200. Inspected all three containers: read-only roots, expected capability configuration and no-new-privileges; `/proc/1/status` showed non-root, zero effective capabilities and NoNewPrivs=1. Root writes failed and `/tmp` writes succeeded. Isolated sentinel survived DB recreation. A separate clean DB upgraded twice to `0c7a2f6b1d4e`, downgraded to base and contained zero business tables. DB stop yielded live 200/ready 503, followed by ready 200 on restart. Hardened test-stage backend: **21 passed**, one Starlette/httpx warning; stalled-DNS cycles 3010.9/3012.0 ms, zero checkouts. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_acceptance.ps1` | Exit 0 under matching read-only/capability/security settings: 20 cycles of 80 requests, zero errors and zero over 3750 ms. Each cycle used one peak check and recovered. No unretrieved-future event observed. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_extra_validation.ps1` | Exit 0 after adding equivalent runtime restrictions to the session-only probe. Windows backend **21 passed**, one warning; three focused DNS repeats each passed. Paused-DB graceful shutdown: ready 503, 3136.05 ms, exit 0, clean logs, no unretrieved event. TLS `verify-full` accepted the correct name over encryption, rejected the wrong name, and passed inherited hostaddr and standby fallback cases. |
| `.\.venv\Scripts\ruff.exe check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py` | Exit 0. |
| `.\.venv\Scripts\ruff.exe format --check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py` | Exit 0; 11 files. |
| `.\.venv\Scripts\mypy.exe --strict apps\backend\src apps\backend\tests` | Exit 0; 7 source files. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `uv lock --check --offline`; `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --lockfile-only --frozen-lockfile --ignore-scripts --offline` | Each exit 0; no package installation. |
| `docker compose --env-file .env.example config --quiet` | Exit 0. |

Five per-cycle maximum batch-release latencies in milliseconds:

| Origin / mode | Cycle 1 | Cycle 2 | Cycle 3 | Cycle 4 | Cycle 5 |
|---|---:|---:|---:|---:|---:|
| Windows cold | 3064.49 | 3082.40 | 3061.81 | 3065.99 | 3085.55 |
| Docker cold | 3056.51 | 3107.80 | 3080.35 | 3051.94 | 3036.27 |
| Windows warm | 3020.47 | 3020.88 | 3023.74 | 3044.46 | 3050.96 |
| Docker warm | 3008.55 | 3010.60 | 3007.08 | 3009.38 | 3009.49 |

Initial isolated hardening attempts failed because Next.js attempted to rewrite `tsconfig.json`, then generate `AGENTS.md` on the read-only root. The required Next TypeScript settings were made explicit and automatic agent-file generation disabled. A subsequent test harness attempt failed because Windows shell quoting truncated an SQL command; the harness was corrected. A later DB recreation attempt failed with only `CHOWN`, `SETGID` and `SETUID`; adding `DAC_OVERRIDE` allowed the official entrypoint to traverse the existing owned data directory, and isolated recreation passed. These failed attempts are not acceptance passes.

The original persistent `ai-career-agent_postgres_data` volume was not mounted, deleted or modified by these isolated tests; inspection confirmed it still exists, but no byte-for-byte comparison was performed. F03 remains pending independent review and owner approval. Prior HTTPX diagnostic failures and Psycopg private-API/custom-NSS risks remain documented above.

Pre-commit review covered the tracked diff and intended new resolver and test harnesses. Local scans for common private-key, GitHub, AWS, Google, Slack and JWT patterns and for suspicious literal assignments reported no matches; these heuristic scans do not prove absence of all secrets or personal data. `.env`, `.venv`, `node_modules`, `.next`, logs and TypeScript build metadata matched Git ignore rules. `.dockerignore` now excludes TypeScript build metadata. `git diff --check` exited 0; each new-file no-index whitespace check reported no diagnostics. See Git history for the resulting commit rather than treating an earlier historical status as current.

## Independent review of commit `cea82b0b021653409356f9f6404036ff901da5b9`

The initial worktree was clean on `feature/m01-f03`; the tested HEAD and remote branch both matched the SHA above. All infrastructure used for these tests was isolated with synthetic credentials. The existing `ai-career-agent_postgres_data` volume was not mounted or modified and existed after testing; no content comparison was performed. The versioned harness uses dedicated connections, releases 80 requests together, and measures batch release through complete response, including cold connection and client scheduling. Warm connections are established before release. Percentiles use nearest rank; p99 is therefore the maximum of 80 samples.

| Origin / mode / cycle | Min / median / p95 / p99 / max (ms) | Max server (ms) | DB check (ms) | Over 3750 ms |
|---|---|---:|---:|---:|
| Windows cold 1 | 3091.54 / 3116.95 / 3137.86 / 3143.64 / 3143.64 | 3027.03 | 3005.85 | 0 |
| Windows cold 2 | 3082.23 / 3098.70 / 3106.36 / 3110.04 / 3110.04 | 3001.29 | 3001.57 | 0 |
| Windows cold 3 | 3067.02 / 3081.90 / 3092.20 / 3096.27 / 3096.27 | 3001.47 | 3002.07 | 0 |
| Windows cold 4 | 3059.13 / 3081.10 / 3096.79 / 3096.96 / 3096.96 | 3014.03 | 3000.88 | 0 |
| Windows cold 5 | 3082.22 / 3096.68 / 3105.92 / 3107.17 / 3107.17 | 3002.17 | 3001.60 | 0 |
| Docker cold 1 | 3050.84 / 3064.62 / 3073.85 / 3074.24 / 3074.24 | 3005.51 | 3001.84 | 0 |
| Docker cold 2 | 3043.60 / 3049.22 / 3055.99 / 3056.41 / 3056.41 | 3002.45 | 3000.80 | 0 |
| Docker cold 3 | 3046.13 / 3058.24 / 3062.80 / 3063.06 / 3063.06 | 3003.55 | 3001.03 | 0 |
| Docker cold 4 | 3032.66 / 3038.53 / 3042.37 / 3042.79 / 3042.79 | 3001.18 | 3000.80 | 0 |
| Docker cold 5 | 3025.68 / 3030.52 / 3033.71 / 3034.08 / 3034.08 | 3001.86 | 3000.42 | 0 |
| Windows warm 1 | 3006.44 / 3017.14 / 3026.63 / 3030.95 / 3030.95 | 3003.37 | 3000.51 | 0 |
| Windows warm 2 | 3004.99 / 3013.06 / 3020.44 / 3020.62 / 3020.62 | 3001.94 | 3001.09 | 0 |
| Windows warm 3 | 3003.95 / 3013.12 / 3022.71 / 3023.83 / 3023.83 | 3002.80 | 3001.98 | 0 |
| Windows warm 4 | 3003.46 / 3012.28 / 3016.98 / 3017.61 / 3017.61 | 3001.24 | 3000.81 | 0 |
| Windows warm 5 | 3003.30 / 3015.02 / 3020.06 / 3022.35 / 3022.35 | 3007.97 | 3001.51 | 0 |
| Docker warm 1 | 3001.21 / 3007.76 / 3011.38 / 3011.81 / 3011.81 | 3000.48 | 3000.32 | 0 |
| Docker warm 2 | 3004.67 / 3013.54 / 3024.95 / 3025.27 / 3025.27 | 3002.51 | 3001.81 | 0 |
| Docker warm 3 | 3001.22 / 3006.54 / 3012.50 / 3012.65 / 3012.65 | 3000.58 | 3000.62 | 0 |
| Docker warm 4 | 3001.75 / 3010.60 / 3014.58 / 3014.78 / 3014.78 | 3001.95 | 3001.14 | 0 |
| Docker warm 5 | 3001.68 / 3006.57 / 3010.42 / 3010.49 / 3010.49 | 3001.11 | 3001.55 | 0 |

Each primary cycle returned 80 generic 503 responses, live 200, no errors, peak one check, zero active checks and checkouts, and ready 200 after PostgreSQL unpause. A server maximum above 3000 ms reflects scheduling around the asynchronous deadline, not a changed timeout.

Maximum measured scheduling / cold connection / local write-drain times in ms were Windows cold 69.24 / 83.35 / 0.85, Docker cold 40.49 / 48.82 / 0.52, Windows warm 8.34 / not applicable / 0.35 and Docker warm 6.28 / not applicable / 1.40. Warm connections were established before the batch. Dedicated connections have no client pool wait. The write measurement is not a one-way network measurement, and components overlap; Docker network and Windows scheduling costs cannot be independently apportioned from these observations.

| Actual command | Result |
|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_acceptance.ps1` | Exit 0; all 1,600 requests in the table passed. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_hardening_validation.ps1` | Exit 0; hardened Docker suite 21 passed, one warning; read-only roots, capabilities, no-new-privileges, non-root/zero-effective-capability PID 1, isolated volume recreation, upgrade twice, downgrade, zero business tables, outage and recovery passed. Pool-exhaustion cycles 3018.0/3020.1 ms; stalled-query cycle 3016.0 ms; stalled-DNS cycles 3021.0/3021.9 ms, all with zero checked-out connections afterward. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_extra_validation.ps1` | Exit 0; Windows suite 21 passed, one warning; three focused DNS tests passed; PostgreSQL-stall shutdown 3344.69 ms, ready 503, exit 0 with clean shutdown logs and no unretrieved-future event. Session-only TLS probe verified encrypted `verify-full` success for the correct hostname, rejection of an incorrect hostname, inherited host address and `prefer-standby` fallback. `<session>` is the session-artifact directory defined in the preceding section, not a versioned test. |
| `.\.venv\Scripts\ruff.exe check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0. |
| `.\.venv\Scripts\ruff.exe format --check apps\backend\src apps\backend\tests apps\backend\migrations` | Exit 0; 9 files. |
| `.\.venv\Scripts\ruff.exe check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py` | Exit 0. |
| `.\.venv\Scripts\ruff.exe format --check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py` | Exit 0; 11 files. |
| `.\.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit 0; strict mode from `pyproject.toml`, 7 source files. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `uv lock --check --offline` | Exit 0. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts --offline` | Exit 0; lock up to date. |
| `docker compose --env-file .env.example config --quiet` | Exit 0. |
| `git diff --check`; `git diff --check cea82b0b021653409356f9f6404036ff901da5b9^ cea82b0b021653409356f9f6404036ff901da5b9` | Both exit 0 before review documentation edits. |
| `git check-ignore .env .venv\review-probe node_modules\review-probe .next\review-probe review-probe.log review-probe.tsbuildinfo` | Exit 0; all six examples matched ignore rules. |

### Ordinary-session timeout reproduction

An additional isolated synthetic PostgreSQL container used the same pinned image as Compose and a disposable anonymous volume. With `DATABASE_HOST=127.0.0.1`, its allocated port, synthetic database/user/password, and `PYTHONPATH` pointing to `apps/backend/src`, the following was piped to `.\.venv\Scripts\python.exe -`:

```python
import time
from sqlalchemy.exc import DBAPIError
from core.config import get_settings
from core.database import create_database_engine
engine = create_database_engine(get_settings())
try:
    with engine.connect() as c:
        print('ordinary_statement_timeout=' + c.exec_driver_sql('SHOW statement_timeout').scalar_one())
        start = time.monotonic()
        try:
            c.exec_driver_sql('SELECT pg_sleep(3.2)')
            print('ordinary_sleep=completed')
        except DBAPIError as e:
            print(f'ordinary_sleep={type(e.orig).__name__} elapsed_ms={(time.monotonic()-start)*1000:.1f}')
finally:
    engine.dispose()
```

Exit 0; output was `ordinary_statement_timeout=3s` and `ordinary_sleep=QueryCanceled elapsed_ms=3002.2`. This is a demonstrated ordinary-session behavioral limitation, not an acceptance test failure for the six health/migration scenarios. See F03-MED-01 in REVIEW_REPORT. The container was stopped and removed. An initial attempt to decode the timing log as UTF-16 failed; the actual log was UTF-8 and was successfully parsed without rerunning or excluding results.

### Independent secondary HTTPX repeat

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_alt_integration.ps1` exited **2**: one Windows HTTPX cycle exceeded the diagnostic threshold, with zero functional failures. The same run repeated 20 alternative-client cycles successfully, ran Windows and container backend suites successfully, verified the runtime image excluded tests, and exercised isolated migrations and outage recovery. The HTTPX client starts timing at each task's start, not at a shared batch barrier; these are secondary diagnostic results, not a substitute for the primary acceptance measurements above.

| Origin / cycle | Min / median / p95 / p99 / max (ms) | Over 3750 ms | Pre-send median / max (ms) | Matched server max (ms) |
|---|---|---:|---|---:|
| Windows 1 | 3128.73 / 3325.04 / 3411.74 / 3490.47 / 3490.47 | 0 | 1334.83 / 2355.17 | 3001.66 |
| Windows 2 | 3121.08 / 3223.25 / 3342.16 / 3411.82 / 3411.82 | 0 | 1255.73 / 2129.46 | 3001.50 |
| Windows 3 | 3180.84 / 3333.61 / 3507.92 / 3625.75 / 3625.75 | 0 | 1361.23 / 2650.09 | 3001.12 |
| Windows 4 | 3605.44 / 4223.39 / 9790.14 / 9882.45 / 9882.45 | 74 | 2969.46 / 8357.28 | 3002.18 |
| Windows 5 | 3170.99 / 3391.99 / 3637.17 / 3730.52 / 3730.52 | 0 | 1655.30 / 2972.29 | 3000.23 |
| Docker 1 | 3050.14 / 3127.34 / 3188.48 / 3249.55 / 3249.55 | 0 | 616.39 / 968.41 | 3002.07 |
| Docker 2 | 3056.03 / 3132.48 / 3191.33 / 3251.17 / 3251.17 | 0 | 663.88 / 1112.87 | 3001.48 |
| Docker 3 | 3032.17 / 3106.93 / 3166.67 / 3207.79 / 3207.79 | 0 | 593.22 / 949.13 | 3000.39 |
| Docker 4 | 3041.25 / 3111.40 / 3155.12 / 3176.40 / 3176.40 | 0 | 573.55 / 871.12 | 3001.56 |
| Docker 5 | 3050.24 / 3126.47 / 3185.62 / 3250.72 / 3250.72 | 0 | 657.47 / 1053.41 | 3002.31 |

Pre-send includes client scheduling and connection-pool assignment and cannot apportion those costs separately. Results support substantial client-side delay in the failed Windows cycle but do not prove the separate contribution of HTTPX, Windows scheduling or Docker networking. The five Docker cycles had no requests above the limit. Previous failed results above are retained.

In the same integration run three forced DNS-stall cycles each returned 503, recovered to 200, and ended with zero running resolver children, active checks and checkouts; process thread count remained two. A further shutdown during the DNS stall returned live 200 and ready 503, completed in 3543.82 ms, exited 0 with clean logs and no unretrieved-future event. The existing named volume was present after cleanup. The probe tests simulated failures; arbitrary OS-level termination latency and custom NSS environments remain unverified.

The independent review's overall verdict is **FAIL** due to F03-MED-01, despite all six acceptance scenarios passing. F03 owner approval remains pending.

## M01-F01 through F03 repository audit and corrective validation

Baseline: branch `feature/m01-f03`, HEAD and remote `cea82b0b021653409356f9f6404036ff901da5b9`; the initial worktree contained six prior review-document changes and no untracked source. Those changes were preserved. All current test databases were synthetic isolated containers; the existing development volume was not mounted or modified.

### Red/green and focused regressions

| Actual command or probe | Result |
|---|---|
| `.venv\Scripts\python.exe -m pytest apps\backend\tests\test_health.py::test_normal_database_operation_does_not_inherit_readiness_deadline -q -p no:cacheprovider --tb=short` against isolated DB | Before correction: exit **1**, `QueryCanceled` after three seconds on ordinary `SELECT pg_sleep(3.2)`. |
| Same long-query test plus `test_readiness_statement_timeout_is_local_and_preserves_stricter_settings` | After correction: exit **0**, 4 passed. Ordinary 3.2-second statements completed before and after successful and failed readiness on the same backend PID; transaction-local limits retained stricter 2-second settings and restored 0/2/5-second session settings after reuse. |
| `python -m pytest apps\backend\tests\test_config_database.py::test_readiness_resolver_preserves_numeric_ipv6 apps\backend\tests\test_config_database.py::test_migration_engine_disposes_after_connection_failure ...` | Initial IPv6 expectation failed: host `::1` produced an empty host address; migration connection-failure test passed. A real IPv6 readiness connection also succeeded before normalization, so the observed issue was a missing explicit numeric `hostaddr`, not a demonstrated connection outage. After normalization both focused tests passed. The migration test was subsequently expanded to cover execution failure too. |
| Full Windows suite: `.\.venv\Scripts\python.exe -m pytest apps\backend\tests -q -s -p no:cacheprovider` with loopback synthetic DB | Final run after all test adjustments: exit **0**, 35 passed and one Starlette/httpx deprecation warning. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_hardening_validation.ps1` | Final rerun exit **0**, 35 Docker tests passed, one warning. Real pool-exhaustion cycles 3010.3/3007.8 ms, stalled query 3012.4 ms, stalled DNS 3016.8/3016.1 ms; zero checkouts after each. Local Compose web/ready 200, hardening, isolated persistence, upgrade twice, downgrade, zero business tables and outage/recovery passed. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_tls_validation.ps1` | Exit **0** using synthetic certificates and an isolated network: encrypted correct-hostname `verify-full` succeeded; incorrect hostname rejected; inherited hostaddr, `prefer-standby` fallback and multi-address fallback succeeded. |
| Isolated `psql -h ::1` and a production-image readiness query using `DATABASE_HOST=::1` | Both exit **0** before normalization. The new focused resolver test independently checks explicit numeric hostaddr preservation on Windows and Docker. |
| Missing settings probe using `Settings(_env_file=None)` after removing synthetic process-local DB variables | Exit **0**; missing name, user and password rejected. Blank, malformed and boundary values are covered by backend tests; invalid DNS hostname returns generic unavailable in the suite. |
| `docker compose --env-file <session>\f03-missing-password.env -p f03missing config --quiet` | Expected exit **1** naming `POSTGRES_PASSWORD`. Rendered Compose JSON topology assertions exit **0**: DB unexposed/internal, backend and web loopback-only, expected networks and named data volume. |
| `.venv\Scripts\ruff.exe check apps\backend scripts\f03_acceptance_client.py scripts\f03_acceptance_server.py scripts\f03_tls_probe.py`; corresponding `ruff format --check` | Both exit **0**, 12 Python files formatted. |
| `.\.venv\Scripts\mypy.exe apps\backend\src apps\backend\tests` | Exit **0**, strict mode, 7 source files. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck`; `npm run check:f01`; `docker compose --env-file .env.example config --quiet` | Each exit **0**. |
| `uv lock --check --offline`; `npm exec --offline --package=pnpm@12.31.0 -- pnpm install --lockfile-only --frozen-lockfile --ignore-scripts --offline` | Each exit **0**. The project constraint and `uv.lock` were updated with `uv lock --upgrade-package pytest` and `uv sync --locked --group dev` (both exit 0); no global Python installation changed. |
| `uvx --from pip-audit==2.9.0 pip-audit --path .\.venv\Lib\site-packages --progress-spinner off --desc on` | Initial exit **1**: development pytest 8.4.2, PYSEC-2026-1845, fixed in 9.0.3. After upgrading the project lock to pytest 9.2.0, repeated scan exit **0**, no known vulnerabilities in installed packages. The scanner runs in an isolated uv tool environment; this does not prove all transitive configurations or future advisories are safe. |
| `npm exec --offline --package=pnpm@12.31.0 -- pnpm audit --offline` | Exit **0**, no known vulnerabilities reported. Despite the flag, a negative control with `--registry http://127.0.0.1:9` failed exit **1** trying the advisory endpoint; this audit requires a reachable registry and must not be described as offline. |
| Local heuristic scan of 64 tracked/untracked files for common private-key, GitHub, AWS, Slack and Google key patterns | Exit **0**, no matches. This limited pattern scan does not establish absence of other secrets or personal data. |

Failed attempts retained: the initial numeric IPv6 resolver assertion and baseline long-query test failed as above. Strict mypy initially rejected the new resolver helper's overly narrow parameter type (exit 1); using Psycopg's `ConnDict` fixed it. A later mypy run rejected calling `close()` on the session provider's `Iterator` annotation; the test now uses `contextmanager(get_session)`, and its focused test and strict mypy passed. One full Windows suite run exited 1 because a stalled-DNS recovery returned 503; a standalone repeat passed, and the later full suite passed. Source edits overlapped the failed run; the precise cause was not independently established. An offline `uvx pip-audit` attempt failed because the tool was not cached; the pinned tool was then run from an isolated uv environment. A first missing-settings probe accidentally opened an interactive Python process instead of passing stdin; it was stopped, its temporary output removed, and the corrected probe passed. No failure was converted into a pass by changing a timing threshold.

### Approved primary timing run

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_acceptance.ps1` exited **0**. Each row is 80 requests, milliseconds, nearest-rank percentiles. All 1,600 requests returned generic 503 during the pause, zero exceeded 3750 ms, no request errors occurred, peak in-flight check was one, no active checks or checked-out connections remained, and readiness returned 200 after recovery. No unretrieved-future event or cleanup failure was observed.

| Origin / mode / cycle | Min / median / p95 / p99 / maximum (ms) |
|---|---|
| Windows cold 1 | 3068.17 / 3091.95 / 3115.26 / 3119.71 / 3119.71 |
| Windows cold 2 | 3083.03 / 3097.77 / 3113.24 / 3113.43 / 3113.43 |
| Windows cold 3 | 3059.90 / 3071.27 / 3080.05 / 3081.27 / 3081.27 |
| Windows cold 4 | 3044.27 / 3051.80 / 3061.28 / 3062.32 / 3062.32 |
| Windows cold 5 | 3046.09 / 3056.99 / 3065.39 / 3067.16 / 3067.16 |
| Docker cold 1 | 3036.97 / 3047.72 / 3058.66 / 3060.05 / 3060.05 |
| Docker cold 2 | 3040.06 / 3050.96 / 3060.81 / 3061.02 / 3061.02 |
| Docker cold 3 | 3030.29 / 3057.57 / 3073.71 / 3074.56 / 3074.56 |
| Docker cold 4 | 3041.02 / 3046.34 / 3049.49 / 3049.99 / 3049.99 |
| Docker cold 5 | 3025.07 / 3027.67 / 3029.78 / 3030.45 / 3030.45 |
| Windows warm 1 | 3006.14 / 3019.63 / 3026.79 / 3027.06 / 3027.06 |
| Windows warm 2 | 3004.62 / 3016.95 / 3026.85 / 3030.87 / 3030.87 |
| Windows warm 3 | 3006.46 / 3016.67 / 3025.98 / 3026.64 / 3026.64 |
| Windows warm 4 | 3005.42 / 3014.32 / 3022.04 / 3023.47 / 3023.47 |
| Windows warm 5 | 3003.72 / 3012.19 / 3016.93 / 3019.72 / 3019.72 |
| Docker warm 1 | 3000.54 / 3004.44 / 3006.47 / 3006.55 / 3006.55 |
| Docker warm 2 | 3000.75 / 3004.17 / 3006.14 / 3006.32 / 3006.32 |
| Docker warm 3 | 3001.15 / 3005.01 / 3006.64 / 3006.82 / 3006.82 |
| Docker warm 4 | 3002.05 / 3005.40 / 3008.79 / 3009.28 / 3009.28 |
| Docker warm 5 | 3002.35 / 3005.42 / 3008.01 / 3008.16 / 3008.16 |

Maximum scheduling / connection / local write-drain / server / database-check durations (ms) were Windows cold 62.34 / 77.06 / 1.82 / 3019.63 / 3001.77; Docker cold 33.15 / 38.07 / 1.09 / 3028.54 / 3002.94; Windows warm 9.70 / already established / 0.66 / 3008.40 / 3002.77; Docker warm 2.72 / already established / 0.09 / 3001.60 / 3001.21. Dedicated connections have no client pool wait. The write measurement is not a one-way network measurement, components overlap, and OS scheduling means the response guard is not a hard real-time guarantee.

### Secondary HTTPX and DNS-shutdown diagnostics

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_alt_integration.ps1` exited **0**, with zero functional or timing failures. It used the session-only diagnostic client, not the primary acceptance client. Each cycle below contains 80 requests; per-task timing is not batch-release timing. Earlier HTTPX failures remain documented above.

| Origin / cycle | Min / median / p95 / p99 / maximum (ms) | Over 3750 ms | Pre-send median / maximum (ms) | Server maximum (ms) |
|---|---|---:|---|---:|
| Windows 1 | 3071.63 / 3212.30 / 3320.77 / 3375.65 / 3375.65 | 0 | 1163.16 / 2072.99 | 3001.79 |
| Windows 2 | 3097.85 / 3209.37 / 3316.57 / 3379.67 / 3379.67 | 0 | 1190.11 / 1960.98 | 3001.99 |
| Windows 3 | 3091.16 / 3203.72 / 3298.90 / 3371.79 / 3371.79 | 0 | 993.09 / 1719.54 | 3000.99 |
| Windows 4 | 3105.38 / 3248.51 / 3374.93 / 3454.31 / 3454.31 | 0 | 1341.18 / 2404.67 | 3001.34 |
| Windows 5 | 3118.57 / 3234.70 / 3353.74 / 3417.27 / 3417.27 | 0 | 1345.59 / 2318.18 | 3000.51 |
| Docker 1 | 3033.42 / 3111.05 / 3151.68 / 3184.75 / 3184.75 | 0 | 533.83 / 817.89 | 3000.83 |
| Docker 2 | 3040.24 / 3114.07 / 3160.00 / 3173.10 / 3173.10 | 0 | 488.08 / 703.93 | 3001.58 |
| Docker 3 | 3051.10 / 3104.61 / 3155.78 / 3179.66 / 3179.66 | 0 | 449.30 / 676.42 | 3001.46 |
| Docker 4 | 3039.62 / 3095.76 / 3136.63 / 3150.36 / 3150.36 | 0 | 508.68 / 863.21 | 3000.85 |
| Docker 5 | 3038.79 / 3103.55 / 3158.07 / 3184.00 / 3184.00 | 0 | 559.78 / 821.70 | 3000.29 |

Pre-send combines client scheduling and pool assignment; it does not separate HTTPX, Windows scheduling and Docker networking costs. In three forced DNS-stall cycles the application returned generic 503 and recovered to 200, with zero running child processes, active checks and checkouts, and unchanged two-thread count. Shutdown during a DNS stall returned live 200 and ready 503, exited 0 in 3580.49 ms with clean logs and no unretrieved-future event. Simulated failures do not establish an OS-level hard real-time guarantee.

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_extra_validation.ps1` exited **0** after the final test adjustment: Windows backend **35 passed**, three additional stalled-DNS repeats each passed, and paused-PostgreSQL shutdown returned 503 and exited 0 in 3333.46 ms with shutdown-complete logs and no unretrieved future. This supplementary script and its debug plugin are session-only; the TLS validation and primary acceptance drivers are repository-controlled. PowerShell's built-in parser reported zero errors for the three repository-controlled F03 PowerShell scripts.

Corrective validation verdict: **PASS — ready for independent review**, subject to the recorded unexplained earlier DNS-recovery failure and other limitations in KNOWN_ISSUES. This is not independent review or owner approval.

### Final F03 commit-gate regression

- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_hardening_validation.ps1`: exit 0; Docker backend **35 passed, 1 warning in 41.70s**. Two 80-request stalled-DNS cycles completed in 3014.7 ms each with zero checked-out connections. Isolated migrations, container hardening, outage and recovery passed; the existing development volume remained present.
- `.\.venv\Scripts\python.exe -m pytest apps\backend\tests -q -s -p no:cacheprovider`: exit 0 against a separately created loopback-only temporary PostgreSQL container with synthetic credentials; **35 passed, 1 warning in 67.89s**. Two 80-request stalled-DNS cycles completed in 3032.9 and 3031.4 ms with zero checked-out connections. The temporary container was stopped successfully.
- Both suites emitted the existing Starlette/httpx deprecation warning. Neither run establishes the cause of the earlier intermittent DNS-recovery failure.
- A local heuristic scan of the 22 changed files found no common private-key, GitHub, AWS, Slack, Google or JWT token patterns and no non-placeholder literal credential candidates. The scan does not establish absence of other secrets, personal information or confidential data.

These are commit-gate regressions, not a new independent review or owner approval. For the earlier 1,600-request acceptance run and its timing distribution, see the preceding section; it was not rerun at this gate.

## M01-F03 open-risk investigation at `7105ec7a50e42447e4dca592ba460a93c3bb8b9c`

Read-only with respect to application code. Every experiment ran against a temporary `git archive` extract of the commit, isolated tmpfs PostgreSQL containers and synthetic credentials. Hashes of `resolver.py`, `database.py`, `main.py` and `test_health.py` matched the commit after the clean runs. Session-only instrumentation (`f03_dns_diag.py` pytest plugin) logged timestamped resolver, child-process and readiness events and redirected only real resolver children's stderr to files; it is not tracked. `ai-career-agent_postgres_data` remained present and unmounted.

### DNS-recovery failure

Historical evidence: the earlier failing log shows both 80-request stalled-DNS cycles completed (3026.7 and 3061.9 ms), then the post-restoration recovery request returned 503 at `test_health.py:603`. No resolver or child diagnostics existed for that run, and the session store records only first-edit times, so concurrent edit timing cannot be correlated retrospectively.

| Command | Result |
|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_dns_repro.ps1 -FocusedRuns 30 -FullRuns 5` | Exit 0. Focused stalled-DNS test **30/30 passed**; full Windows suite **5/5 passed, 35 tests each, 1 warning**. No failure reproduced. |
| Event analysis of the same run (110 real resolver children) | Child communicate 369.8 / 573.8 / 1163.4 / 1721.6 / 2003.8 ms (min/median/p95/p99/max). 70 recovery checks: 1718.1 / 1829.7 / 2227.4 / 2617.9 / 2617.9 ms; minimum remaining budget 382.1 ms. The only non-empty child stderr files were the five expected `nonexistent.invalid` resolution failures. |
| Recovery decomposition | `localhost` resolved to `::1,127.0.0.1`; the isolated container publishes IPv4 only. Native Windows refused connects took 2035.5-2060.8 ms. Check time minus resolver time was 574.4 / 1247.7 / 1343.7 ms (min/median/max), consistent with the first address consuming its apportioned half of the remaining budget before IPv4 succeeded. Bare `python -I` startup took 62.6-72.9 ms; importing Psycopg's conninfo helpers took 480.7-705.8 ms. |
| `<session>\f03_dns_interference.ps1`, identical-byte rewrite of the extract's `resolver.py` when the stall ended | 3/3 passed; recovery children 461.9-582.6 ms. |
| Same harness, partial write of the extract's `resolver.py` during recovery, restored after the child exited | **2/2 failed with the historical signature**: stall cycle 503 in 3035.8/3027.1 ms, recovery child exit 1 with `SyntaxError` in its stderr, recovery 503 at the same assertion. Restored file hash matched the commit. |
| Same harness, all 14 logical CPUs saturated by busy-loop processes | 3/3 failed with a different signature: the stalled child never reached the DNS marker within 3 s (`FileNotFoundError` on the marker). |
| First interference attempt | The harness itself hung because it read pytest output only after exit; the pipe filled after the expected partial-write failure. It was stopped, its container and extract removed, and the harness corrected to stream output to a file before the reported runs. |

Conclusion: the failure was not reproduced from unmodified code. The resolver child executes `resolver.py` from disk for each readiness check, so a concurrent edit of that file reproduces the exact historical symptom; that is consistent with the recorded overlapping edits but cannot be proven for the uninstrumented historical run. No product defect was confirmed. In Compose the backend root filesystem is read-only and source is not bind-mounted. The Windows-host recovery margin (minimum 382.1 ms) depends on resolver-child startup and on `localhost` including an unreachable IPv6 address; extreme CPU starvation can produce false 503s.

### Windows HTTPX versus server timing

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File <session>\f03_httpx_compare.ps1 -Cycles 5` exited 0. Each cycle paused PostgreSQL, ran the repository primary client (`cold`, Windows), restored, then ran the session-only HTTPX client against the same instrumented server (`scripts/f03_acceptance_server.py`), both timed from batch release. The HTTPX pool was pre-warmed; no new connections were opened during any batch.

| Cycle | Primary max (ms) | HTTPX min / median / p95 / max (ms) | Matched server max (ms) | HTTPX pre-send max (ms) | Send-to-headers minus server, max (ms) | Client CPU / loop-lag max |
|---|---:|---|---:|---:|---:|---|
| 1 | 3052.63 | 3241.91 / 3342.25 / 3435.77 / 3443.11 | 3000.54 | 2464.55 | 129.34 | 77.6% / 214.76 ms |
| 2 | 3052.81 | 3271.03 / 3371.34 / 3462.69 / 3474.58 | 3001.02 | 2235.25 | 135.37 | 68.4% / 240.77 ms |
| 3 | 3056.33 | 3265.27 / 3377.52 / 3441.41 / 3447.85 | 3004.44 | 2088.07 | 84.00 | 64.8% / 230.83 ms |
| 4 | 3050.02 | 3228.85 / 3301.63 / 3349.16 / 3353.86 | 3001.06 | 1717.60 | 46.61 | 51.7% / 199.78 ms |
| 5 | 3050.63 | 3287.33 / 3379.16 / 3432.18 / 3438.05 | 3001.22 | 1978.51 | 57.17 | 60.9% / 261.84 ms |

Primary server maximum was 3011.08 ms. Historical HTTPX logs in the session (45 cycles) show the same pattern: failing Windows cycles reached 9882.45 ms end to end with pre-send up to 8357.28 ms, while matched server duration never exceeded 3003.13 ms. The excess occurs before HTTP request headers are sent, in the client process. HTTPX pool assignment and client event-loop scheduling were not separately instrumented, so their individual shares remain unquantified. No HTTPX cycle exceeded 3750 ms in this run.

### Test warning and Psycopg API inventory

- Warning: `.venv/Lib/site-packages/starlette/testclient.py:40-44` issues `StarletteDeprecationWarning` at import when `httpx2` is not installed and Starlette falls back to `httpx` (installed: Starlette 1.11.2, FastAPI 0.168.5, httpx 0.29.0, httpx2 absent). It is reached via `fastapi/testclient.py:1` from `apps/backend/tests/test_health.py:17`. No project code calls a deprecated API; removing it requires a new development dependency.
- Private Psycopg modules: `apps/backend/src/core/resolver.py:81` (`psycopg._conninfo_attempts.conninfo_attempts`) and `:82` (`psycopg._conninfo_utils.get_param`).
- Private method: `apps/backend/src/core/database.py:34` overrides and `:43` calls `Connection._connect_attempt`; in 3.3.11 `Connection.connect` calls it.
- Undocumented method: `database.py:45-58` overrides `Connection.wait` and calls `close()` after a timeout. `wait` is absent from the published Connection API documentation. That documentation describes a Psycopg 3.4 change in which `close()` cancels a running query and waits for release; this was not tested.
- Public imports: `psycopg.abc.PQGen` (`database.py:9`) and `psycopg.abc.ConnDict` (`resolver.py:83`). Tests and scripts use no private Psycopg API.
- The lock pins 3.3.11, which PyPI reported as the latest release; `pyproject.toml:9` permits `>=3.2,<4`.

No confirmed defect required a correction; no application code or tests were changed.

## M01-F03 final engineering hardening after `7105ec7a`

Bounded to the open risks above. All runs used isolated tmpfs PostgreSQL containers and synthetic credentials; `ai-career-agent_postgres_data` remained present and unmounted. Session-only tooling is under `<session>` and is not tracked.

### Evidence that drove the changes

| Command or probe | Result |
|---|---|
| `python -I -X importtime -c "import psycopg._conninfo_attempts, psycopg._conninfo_utils"` | 476.3 ms cumulative, almost entirely `psycopg/__init__` (pq 288.6 ms, binary/version and asyncio about 90 ms each). The old child ran `resolver.py` as a script, whose top-level `from psycopg import OperationalError` also loaded the driver. |
| 10 timed child launches each | Psycopg-importing child median 780.4 ms (max 830.1); stdlib-only `getaddrinfo` child with `-I` median 107.8 ms (max 142.3). Adding `-S` was not faster (137.8 ms), so it was not adopted. |
| Psycopg 3.3.11 source (`_conninfo_attempts.py`, `_conninfo_utils.py`, `connection.py`, `waiting.py`) | `is_ip_address` is `ipaddress.ip_address`; host/hostaddr planning reads only the parameters and `PGHOSTADDR`; `Connection.connect` calls `_connect_attempt`; `wait_connect_gen` finishes the libpq connection on timeout. No public API bounds a single attempt below the 2 s minimum integer `connect_timeout` or bounds client-side I/O waits. |
| Current resolver with `PGTARGETSESSIONATTRS=prefer-standby` | Child returned 2 hosts; `connect` planned 4 attempts. Hypothesised duplicate expansion was **not** present (the child does not inherit that variable). |
| Starlette/FastAPI metadata | Starlette 1.11.2 states `TestClient` requires `httpx2`; its `full` extra allows `httpx>=0.27,<0.29`. Installed httpx is 0.29.0. FastAPI's `standard` extra lists both `httpx<1` and `httpx2`. |
| Refused loopback connect, three tries | Windows host: about 2.04 s for both `::1` and `127.0.0.1`. Linux container (pinned Python base image, `--network none`): 0.01-1.6 ms. |

### Changes and focused validation

| Command | Result |
|---|---|
| `F03_PYTEST_ARGS=<config tests + new and resolver-related health tests> -W error::DeprecationWarning`, run by `<session>\f03_windows_pytest.ps1` against an isolated database | Exit 0, **39 passed**, no warnings. |
| Same runner with session plugin `f03_disable_override` deleting `_ReadinessConnection._connect_attempt`, then `wait` | Negative controls failed as intended: without `_connect_attempt`, readiness returned 503 (the unanswered first address used the full 3 s); without `wait`, the pool reused stalled backend PID 76. |
| `<session>\f03_dns_repro.ps1 -FocusedRuns 30 -FullRuns 0 -Worktree` | Exit 0, 30/30 focused stalled-DNS runs passed. |

Before/after recovery after the stalled-DNS cycles (Windows host, `DATABASE_HOST=localhost`, first 30 focused sessions; 60 recovery checks each; min / median / p95 / max, ms):

| Measure | Before (`7105ec7a`) | After |
|---|---|---|
| Resolver child | 369.8 / 569.7 / 1278.1 / 2003.8 | 79.6 / 98.5 / 138.4 / 168.3 |
| Total resolution | 375.6 / 577.9 / 1301.0 / 2043.5 | 88.3 / 109.2 / 148.9 / 186.3 |
| Connect and SQL | 574.4 / 1247.9 / 1337.4 / 1343.7 | 1454.0 / 1475.8 / 1489.0 / 1495.8 |
| Full readiness check | 1718.1 / 1824.8 / 2227.4 / 2617.9 | 1565.1 / 1588.5 / 1616.1 / 1646.2 |
| Minimum remaining budget | 382.1 | 1353.8 |

The connect phase grew because the refused `::1` attempt receives its share of a larger remaining budget; it is bounded by the existing apportioning and is Windows-host specific.

### Regression validation

| Command | Result |
|---|---|
| `F03_PYTEST_ARGS='apps/backend/tests -q -s -p no:cacheprovider'` via `<session>\f03_windows_pytest.ps1` | Exit 0, **49 passed in 73.26 s, 0 warnings**. Stalled DNS 3019.5/3028.4 ms, stalled query 3023.5 ms, pool cycles 3020.7/3014.9 ms; zero checkouts. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_hardening_validation.ps1` | Exit 0. Hardened read-only Docker test stage **49 passed in 45.87 s, 0 warnings**; stalled DNS 3035.5/3052.2 ms. Hardening of all three services, isolated volume recreation, upgrade twice, downgrade to base, zero business tables, outage live 200/ready 503 and recovery 200 passed. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_tls_validation.ps1` | Exit 0: encrypted `verify-full` correct hostname, inherited hostaddr, `prefer-standby` fallback and multi-address fallback succeeded; wrong hostname rejected. |
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\f03_acceptance.ps1` | Exit 0. 20 cycles x 80 requests = **1,600**, zero over 3750 ms, zero errors or bad responses, peak one check, zero active/checked out, ready 200 after each recovery, no unretrieved future, zero cleanup failures. Maximum 3127.18 ms (previous run 3119.71 ms); maximum server 3040.41 ms. |
| `ruff check`, `ruff format --check` (13 files), strict `mypy` (8 files), `uv lock --check --offline`, `docker compose --env-file .env.example config --quiet`, pinned-pnpm web typecheck | Each exit 0. `uv lock --offline` changed only the Psycopg specifier; 3.3.11 remains resolved. |

Acceptance per cycle (ms; min / median / p95 / p99 / max; max server; max DB check; over 3750):

| Cycle | Batch end-to-end | Server | DB check | Over |
|---|---|---:|---:|---:|
| Windows cold 1-5 | maxima 3092.81 / 3127.18 / 3121.10 / 3121.55 / 3092.25 | 3029.08 | 3004.19 | 0 |
| Docker cold 1-5 | maxima 3052.96 / 3071.75 / 3050.51 / 3047.30 / 3065.77 | 3018.97 | 3015.23 | 0 |
| Windows warm 1-5 | maxima 3036.59 / 3035.12 / 3047.58 / 3064.95 / 3050.61 | 3040.41 | 3008.40 | 0 |
| Docker warm 1-5 | maxima 3021.91 / 3022.06 / 3021.52 / 3014.49 / 3025.45 | 3007.85 | 3002.96 | 0 |

Medians ranged 3072.35-3107.78 (Windows cold), 3039.14-3059.54 (Docker cold), 3023.04-3034.99 (Windows warm) and 3007.56-3017.44 ms (Docker warm). Full per-cycle rows are in the session log `hardening_acceptance.log`.

Not rerun: the secondary HTTPX diagnostic (production code was not changed for client scheduling), the dependency advisory scan (no package version changed), and CPU-saturation interference.

These validation results apply to the implementation worktree before commit preparation. Commit preparation changed only the status wording in documentation; no runtime code changed after these tests.

## M01-F03 closure evidence boundary

The owner approved F03 closure on 28 December 2026 for `feature/m01-f03` at `78a17f96aaed091a27b414af2d0d51da9a72bfb0`, based on independent static review and the available runtime evidence. The independent review completion is owner-confirmed; the final reviewer artifact is not stored in this repository. The validation tables above are prior implementation runs, not tests rerun during closure. The known limitations remain in KNOWN_ISSUES.

## M01-F04 implementation validation

Validation was run on `feature/m01-f04`, implementation commit `5240e386977a3d0722e42b0b9d76a34715144076`, based on the F03 merge `ba280084567aa951adee8a6edd47693fe9241fa3`. The existing development PostgreSQL volume was inspected before and after the isolated test runs and remained present. No business endpoint, table or migration was added.

### OpenAPI and TypeScript contracts

| Command / check | Actual result |
|---|---|
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:generate` (two consecutive runs) | Both exit 0. OpenAPI SHA-256 was identical across runs: `AA7854BABBD429091ED062849C2849F5215617ED655231ED4891D2EBA857BEF4`; TypeScript SHA-256 was identical: `3D958132E493060971DB4A611478A8A8269A81DF042F25EC73E91BCEA597A65C`. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Exit 0; FastAPI-derived OpenAPI and generated TypeScript matched the checked-in outputs. |
| Drift negative controls | Stale OpenAPI and stale TypeScript temporary outputs each returned exit 1 without rewriting the stale file; regeneration restored a passing `api:check`. |
| `$env:PYTHONPATH='apps/backend/src'; ...; uv run --locked pytest apps/backend/tests/test_openapi_contract.py -q` with synthetic DB settings | Exit 0, **1 passed in 4.46 s**. Asserts OpenAPI 3.1.0, `/health/live` 200, `/health/ready` 200/503 and literal `ok`/`unavailable` schemas. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0 (`tsc --noEmit`). |
| Frozen frontend dependency check | `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile --ignore-scripts`: exit 0; lockfile current. |

FastAPI remains the source of truth. `openapi-typescript` 7.13.0 is pinned as a root development dependency; `openapi-fetch` 0.17.0 is a runtime dependency of `@ai-career-agent/api-client`. Neither is an AI-provider dependency. At F04, the API client consumed generated `paths` types, and the then-current web app called `/health/ready` through that client.

### Backend, Compose and container validation

| Command / environment | Actual result |
|---|---|
| Windows: `uv run --locked pytest apps/backend/tests -q`; loopback PostgreSQL 17.12 in a uniquely named container with synthetic credentials and tmpfs data | Exit 0, **50 passed in 50.04 s**. The database container was removed; the pre-existing named development volume was present both before and after. |
| `.\scripts\f03_hardening_validation.ps1` | Exit 0. Docker backend suite **50 passed in 46.78 s**. The isolated web smoke returned HTTP 200 and rendered `Backend readiness: ok`; backend readiness was 200, then live 200 / ready 503 during DB outage, then ready 200 after recovery. |
| Same isolated hardening script | Read-only root filesystems, expected dropped/added capabilities, non-root processes, no-new-privileges and writable tmpfs passed for DB/backend/web. A database sentinel survived container recreation; isolated migration upgrade twice and downgrade to base passed; zero business tables remained. `ai-career-agent_postgres_data` was present after cleanup. |
| `uv run --locked ruff check apps/backend/src apps/backend/tests apps/backend/migrations scripts` and `uv run --locked ruff format --check apps/backend/src apps/backend/tests apps/backend/migrations scripts` | Both exit 0; all 15 files formatted. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` with synthetic DB settings | Exit 0; no issues in 9 source/test files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `uv lock --check --offline`; `docker compose --env-file .env.example config --quiet`; `git diff --check` | Each exit 0. |

The first run of the newly added web smoke assertion returned a false negative: HTTP 200 and backend readiness 200 were logged, but React's server-rendered HTML inserted a comment boundary between adjacent text nodes, so the assertion's plain substring did not match. The assertion was corrected to strip HTML/comment boundaries and rerun against a fresh isolated Compose project; the complete hardening, tests, migrations and outage/recovery then passed. No production code was changed for this test-harness issue.

### Preserved primary F03 readiness acceptance

`.\scripts\f03_acceptance.ps1` exited 0. It ran the unchanged 20 cycles × 80 requests (1,600 total), split evenly across Windows/Docker clients and cold/warm modes. All returned the expected outage response, with zero request errors, bad responses, requests above 3,750 ms, nonzero cleanup counts, unretrieved-future events, active checks or checked-out connections after recovery.

| Client / mode | Requests | Minimum request ms | Median of five cycle medians ms | Range of per-cycle p95 ms | Range of per-cycle p99 ms | Maximum request ms | Over 3,750 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Windows / cold | 400 | 3,108.06 | 3,153.02 | 3,139.28–3,189.21 | 3,139.75–3,189.38 | 3,189.38 | 0 |
| Windows / warm | 400 | 3,005.67 | 3,032.37 | 3,047.01–3,081.46 | 3,047.57–3,081.73 | 3,081.73 | 0 |
| Docker / cold | 400 | 3,035.21 | 3,060.37 | 3,051.92–3,074.82 | 3,052.02–3,075.16 | 3,075.16 | 0 |
| Docker / warm | 400 | 3,002.46 | 3,015.10 | 3,022.30–3,036.78 | 3,022.82–3,038.77 | 3,038.77 | 0 |

The median and percentile columns summarize the five individual 80-request cycle reports in each group; they are not recomputed from raw pooled request samples. Maximum observed server duration was 3,051.70 ms. All 20 recovery checks returned ready 200 with zero active/checked-out resources. The approved acceptance client was retained unchanged.

## M01-F04 frontend resilience hardening (historical)

The independent source review identified that the original server-rendered homepage awaited the backend readiness route without a request deadline or exception handling. Connection errors, DNS errors, invalid response JSON or a timeout could therefore fail the homepage render instead of showing the scaffold. At F04, `apps/web/app/page.tsx` was changed to use the existing generated-type API client, a native two-second `AbortSignal.timeout`, an HTTP 200 and runtime payload check, and a fixed generic `unavailable` fallback. It did not render the backend URL, response body details or exception text, and performed no retries. This targeted hardening was committed and pushed as `cac74a1fb8e34d15bbab85805ddd68c27e0bcb76` on `feature/m01-f04`. F01 later replaced this homepage with the authentication shell; the current smoke test does not cover the historical outage/recovery scenarios below.

| Command / scenario | Actual result |
|---|---|
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0 (`tsc --noEmit`). |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Exit 0; production build completed and `/` remained dynamically server-rendered. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Exit 0. Production Next.js server with synthetic local backend: healthy 200 -> homepage HTTP 200/`ok`; backend 503 -> HTTP 200/`unavailable`; unexpected 500 -> HTTP 200/`unavailable`; malformed JSON -> HTTP 200/`unavailable`; unexpected JSON status -> HTTP 200/`unavailable`; stopped backend -> HTTP 200/`unavailable`; connection-refused port -> HTTP 200/`unavailable`; `.invalid` DNS failure -> HTTP 200/`unavailable`; invalid configured base URL -> HTTP 200/`unavailable`; delayed backend -> aborted request and HTTP 200/`unavailable` in 2,027 ms; backend recovery -> HTTP 200/`ok`. The rendered page assertions reject internal loopback/DNS hostnames, stack/transport errors and synthetic backend error text. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Exit 0; OpenAPI and generated TypeScript remain current. |
| `node --check scripts/test_web_readiness.mjs` | Exit 0. |
| Isolated `docker compose --progress quiet --env-file .env.example -p <unique> up --build -d`, HTTP readiness checks and `down --volumes` | Initial run before the container correction logged `EROFS` writing `/workspace/apps/web/next-env.d.ts`; a homepage request timed out. Next.js 16.5.3's type setup writes that file during dev startup, conflicting with the existing read-only root. The Dockerfile now symlinks that generated declaration into the already-writable `/tmp` tmpfs; no read-only/capability controls were weakened. Rebuilt Compose smoke exited 0: backend ready and homepage HTTP 200 rendered `Backend readiness: ok`; isolated containers/networks/volume were removed; `ai-career-agent_postgres_data` remained present. |

The historical F04 readiness integration runner used only Node's built-in HTTP, process and assertion modules. It started and stopped its Next.js and mock backend processes in `finally`; the timeout scenario verified that the delayed backend response was aborted. No dependency or generated contract change was needed for that historical run.

The first post-correction Compose wrapper had exit code 1 after the homepage and backend checks had passed: PowerShell treated the expected nonzero `docker volume inspect` for an already-removed isolated volume as a terminating native-command error. The check was corrected to use `docker volume ls`; the repeated end-to-end Compose smoke and cleanup then exited 0. No application or data test was skipped as a result.

### Remaining evidence boundary

The recorded F04 acceptance and regression checks passed at the time. On 28 December 2026 the owner approved F04 closure after independent source code review and reported runtime validation, for head `feature/m01-f04` at `7035bd275a63f89462809e42f836cf6124e01ef5`; merge commit on `main` is `aa850a851663c86b8e97af0f7b474b1ef31d724d`. This records owner-confirmed review and approval; it is not a new independent review or a rerun of the historical test runs. The existing F03 risks (custom NSS behavior, OS scheduling/CPU starvation, Psycopg private API upgrade constraints, secondary HTTPX timing history, and future production deployment hardening) remain in KNOWN_ISSUES. Current contract drift detection does not enforce backward compatibility against historical published specifications; no such versioning policy is defined in the current F04 requirements.

## M01-F05 local validation (before hosted CI)

Branch `feature/m01-f05` is based on verified `main` commit `0434ae78c41e42b040fa51cb9e3de20f3644262e`. The following local checks were executed on Windows; hosted GitHub Actions results are not yet available.

| Command/check | Result |
|---|---|
| `uv sync --locked --all-groups` | Passed; checked 41 packages |
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Passed |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Passed; 9 files already formatted |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; no issues in 9 source files |
| From `apps/backend`: `uv run --project ../.. --locked alembic -c alembic.ini upgrade head` twice, then `... downgrade base` | All three operations exited 0 against disposable PostgreSQL 17.12 using the Compose-pinned image digest; container had no volume and was removed |
| From `apps/backend`: `uv run --project ../.. --locked pytest tests -q` | 50 passed in 40.16 seconds against the disposable PostgreSQL service |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile` | Passed; lockfile unchanged |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed after canonical generated-file line endings were enforced |
| `uv run --locked python scripts/export_openapi.py --check --output <stale-temp-file>` and `node scripts/generate_api_types.mjs --check --output <stale-temp-file>` | Both negative controls exited 1; temp files removed; committed generated contract bytes remained unchanged |
| `pnpm --filter career-agent-web exec next build`, then `pnpm --filter career-agent-web typecheck` | Passed; build compiled successfully and subsequent strict TypeScript check exited 0 |
| `pnpm --filter career-agent-web test:readiness` | All healthy, 503/500, malformed/unexpected payload, timeout, stopped/refused/DNS, invalid URL and recovery cases passed; timeout case completed in 2,030 ms |
| `uv audit --locked --preview-features audit-command` | Passed; no vulnerabilities or adverse statuses in 42 packages |
| `pnpm audit --recursive --audit-level=low` | Passed; no known vulnerabilities |
| Pinned TruffleHog image `ghcr.io/trufflesecurity/trufflehog@sha256:690ced359cf0dbb746e191ec3e418e0624aeb7af919944128137ce5220e0bdbf`, run with `--network none --no-verification --fail --fail-on-scan-errors` | Full-history and commit-range scans exited 0; output was redirected to a temporary file and removed without printing findings |
| Pinned actionlint image `rhysd/actionlint@sha256:887a259a5a534f3c4f36cb02dca341673c6089431057242cdc931e9f133147e9` against `.github/workflows/ci.yml` | Passed with no diagnostics |
| `git diff --check` | Passed |

Two local harness issues were corrected without changing application behavior: the first PostgreSQL migration attempt raced the Windows host-port forward, so the passing rerun waited for both container readiness and host TCP readiness; the first Windows API drift check saw a CRLF/LF mismatch on the generated TypeScript file. `.gitattributes` now pins LF for only the generated OpenAPI and TypeScript paths; the generator rewrote identical committed bytes and both current and stale-output checks then behaved as expected. The production build updates tracked Next.js `next-env.d.ts`; a subsequent dev-mode generation restored its original development references. No generated API file or lockfile change is intended.

The local Next.js build emitted an informational advisory for the already-disabled `agentUpgrade` experimental setting; build and tests passed. No standalone frontend lint command exists in the package scripts, so no lint dependency was added. No branch protection or merge-blocking configuration has been established.

## M01-F05 hosted GitHub Actions validation

The first hosted run was triggered by the push of `290ccf4546f691b3798235eb677488c86e3f27fa`: [run 1](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52238782446). The frontend/contracts job passed in 48s and the dependency/secret job passed in 33s. The backend job failed in 1m18s: 49 tests passed, while `test_connect_attempt_deadline_is_apportioned_and_stalled_socket_closed` failed at `listener.bind(("127.0.0.2", 5432))` with `OSError: [Errno 98] Address already in use`.

The cause was the CI PostgreSQL service's `5432:5432` host publish colliding with that regression test's intentional stalled listener on `127.0.0.2:5432`. This was a CI service-port conflict, not a readiness implementation failure. `.github/workflows/ci.yml` now binds the service to `127.0.0.1:5432:5432`, preserving the test's separate loopback address. Against a disposable PostgreSQL container published only on `127.0.0.1` at an ephemeral host port, the targeted regression command `uv run --project ../.. --locked pytest tests/test_health.py::test_connect_attempt_deadline_is_apportioned_and_stalled_socket_closed -q` passed (1 test in 4.06s). The pinned actionlint check and `git diff --check` also passed after the workflow change.

The corrected workflow passed on commit `fc6dcdbf89cc04475bb392d3417c9d2ffb5b978a`: [run 2](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918). The run completed successfully in 1m24s.

| Hosted job | Result and evidence | Duration |
|---|---|---:|
| [Backend quality, tests and migrations](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544845042) | Passed; locked install, Ruff lint/format, strict mypy and isolated Alembic upgrade twice/downgrade passed; pytest: 50 passed in 38.27s | 1m21s |
| [Frontend and API contracts](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544844880) | Passed; frozen install, `pnpm api:check`, production build, strict typecheck and readiness integration tests passed | 44s |
| [Dependency and secret scans](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52239297918/job/161544845156) | Passed; locked Python and pnpm audits and the network-disabled, non-verifying TruffleHog scan completed successfully | 34s |

Runs 1 and 2 emitted a non-blocking GitHub Actions warning that the pinned `pnpm/action-setup` action targets Node.js 20 and is being run under Node.js 24. No job failed because of this warning; action pins remain immutable. The secret scan intentionally does not live-verify candidates or print scanner output. Workflow success does not establish that branch protection enforces these checks. At the time of those runs F05 was still awaiting owner approval; the later approval is recorded below.

### F05 owner approval and closure

On 28 December 2026 the owner approved F05 for closure and merge following independent review and the reported successful hosted validation. The owner-approved feature head is `7ec23983b8af086de9f12727af74d3976f22fc05`. [Run 3](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52240033624) passed all three jobs on that commit: backend 74s, frontend/contracts 33s and dependency/secret scans 39s. Approval-record commit `601f91bda24b9843c7f381389e92d4fbde83b11c` passed [run 4](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241463576), with backend 78s, frontend/contracts 33s and security 35s. This records the owner's review/approval statement and Actions evidence; it is not an independent review or a local rerun by this task.

The approved branch was merged non-fast-forward to `main` at `e309402d7ea49536ff3c2a6426bacd7f19abb78a`. Local and remote `main` were synchronized at that merge. Post-merge [run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed: backend lint/format/mypy, isolated migrations and 50 pytest tests (37.77s; job 81s); frontend/contracts (44s); and dependency/secret scans (31s). The Node.js action-runtime warning, unknown branch-protection enforcement and non-verifying secret-scan limitation remain in force.

## M01-F06 fresh-clone verification

F05 closure and baseline:

- Owner approval was recorded on `feature/m01-f05` at `601f91bda24b9843c7f381389e92d4fbde83b11c`; its [run 4](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241463576) passed all jobs.
- Approved F05 head `7ec23983b8af086de9f12727af74d3976f22fc05` was merged non-fast-forward as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`.
- Local and remote `main` were synchronized at the merge. Post-merge [run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed all jobs, including 50 backend tests. The closure documentation main tip `ee16ca52d429ebb8fec44df143823e6605b270fb` passed all jobs in [run 6](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52242092744): backend 90s, frontend/contracts 40s and dependency/secret scan 37s.
- `feature/m01-f06` was created cleanly from `ee16ca52d429ebb8fec44df143823e6605b270fb`. A separate clean clone of that baseline was checked out under the system temp directory and removed after validation.

Fresh-clone setup and static checks:

| Command/check | Result |
|---|---|
| `uv sync --locked --all-groups` | Passed; created project-local `.venv` with Python 3.13.15 and installed 41 locked packages |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile` | Passed with pnpm 12.31.0; lockfile current |
| `uv lock --check` | Passed |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm check:f01` | Passed; project metadata verified |
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Passed |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Passed; 9 files already formatted |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Passed; no issues in 9 source files |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Passed; generated OpenAPI and TypeScript contracts current |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Passed; production build completed; Next.js printed the known informational `agentUpgrade` advisory |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Passed |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Passed all 11 scenarios: healthy, 503, 500, malformed JSON, unexpected shape, timeout, stopped backend, refused port, DNS failure, invalid URL and recovery. Each homepage response was HTTP 200; failures rendered `unavailable`, recovery rendered `ok`; timeout case completed in 2,025ms. |
| `uv run --locked python scripts/export_openapi.py --check --output <stale-temp-file>` | Expected negative control: exit 1; temporary output removed |
| `node scripts/generate_api_types.mjs --check --output <stale-temp-file>` | Expected negative control: exit 1; temporary output removed |
| `uv audit --locked --preview-features audit-command` | Passed; no known vulnerabilities or adverse statuses in 42 packages |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm audit --recursive --audit-level=low` | Passed; no known vulnerabilities |

Backend, Docker and migration validation:

- Windows backend command `uv run --locked pytest apps/backend/tests -q`, against a disposable PostgreSQL 17.12 container published only on loopback with synthetic credentials: **50 passed in 41.36s**. The test container had no persistent volume and was removed.
- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\f03_hardening_validation.ps1`, run from the clean clone: **50 passed in 41.26s** in the hardened Docker test image. It started an isolated Compose project and checked db health, backend readiness HTTP 200, homepage HTTP 200 with readiness `ok`, all three services' read-only/no-new-privileges/non-root/effective-capability controls, forced DB recreation with an isolated sentinel, and explicit migration upgrade twice/downgrade to base with zero business tables. During DB outage live remained 200 and ready returned 503; recovery returned ready 200.
- A disposable container from the pinned PostgreSQL digest initialized successfully; `SHOW server_version` returned `17.12`.
- The existing `ai-career-agent_postgres_data` volume was present before and after the isolated test. The F06 script used and removed its uniquely named project volume and containers; no F06 container or volume remained.
- `git diff --exit-code -- uv.lock pnpm-lock.yaml` passed. The production build changed only generated `apps/web/next-env.d.ts` in the disposable clone; that clone was removed. The main worktree had no generated contract, lockfile, environment, test or temp-file changes from validation.

Source-review finding: no confirmed F01-F05 application-code defect was found. README migration instructions selected `.env.example` even when an existing Compose database may have been initialized using `.env`, causing credentials to diverge; README now applies the migration using the already-running Compose project and its active `.env`. README also now includes explicit locked fresh-checkout Python and pnpm setup commands. This is a documentation correction, not an application behavior change.

## M01-F06 hosted GitHub Actions validation

F06 documentation commit `db3a123a4e379a70be46a217a55198b10fbf8aaa` was pushed to `feature/m01-f06`. [Run 7](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244243334) completed successfully on that commit: backend quality/tests/migrations (1m20s; 50 tests passed in 38.09s), frontend/API contracts (40s), and dependency/secret scans (30s). Contract drift, production frontend build, strict typecheck, readiness integration, Ruff, mypy, migration lifecycle and dependency/secret scanning steps all passed.

Run 7 validates the pushed F06 documentation and existing workflows; it is not an independent M01 review or owner closure approval. Branch protection remains unverified.

The follow-up evidence update commit `2a1f13a05358df7f46d375bc53b88157a97306bc` was pushed to the same branch. [Run 8](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244645332) also completed successfully: backend quality/tests/migrations (1m19s), frontend/API contracts (32s), and dependency/secret scans (35s). All jobs passed on the updated documentation; no application code changed.

## M01-F06 owner approval and merge closure

On 28 December 2026 the owner approved F06 closure, reporting independent repository review, handover review and successful hosted CI. The approved feature head `3f497ff7a0644b863445e6a1e8f39ca95eb70a95` passed [run 9](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52245088015); the owner-reported review is not attributed to this task.

The approved branch was merged non-fast-forward to `main` as `22c48ec4d60e87a321c7986331f78b994b951199`. Post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686) passed all jobs: backend quality/tests/migrations (1m17s), frontend/contracts (39s), and dependency/secret scans (33s). Local and remote `main` matched the merge commit. This is the approved M01 merge baseline; documented technical debt and production limitations remain unchanged.

## M01 closure-documentation CI and M02 planning baseline

The final M01 closure-documentation commit `080066e6a8aa8fbca3dc587547fa718b4d53ac27` is synchronized to `origin/main`. Post-closure [run 12](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247477791) completed successfully: backend quality/tests/migrations (1m18s), frontend/contracts (40s), and dependency/secret scans (31s). Backend tests and isolated migration validation passed; the generated contract check, production frontend build, strict typecheck, readiness tests, dependency scans, and secret scan all passed. This verified `main` before creating `feature/m02-planning`.

M02 planning is documentation-only. `git diff --check` passed on the final pre-commit planning change set on 28 December 2026. No application tests, migrations, provider, or container startup were run for the planning documents. The initial pushed planning commit `2883b92391fba5bee6b38f37db0e1747bcf7fe4b` passed [hosted run 13](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52248819655): backend quality/tests/migrations (1m20s), frontend/contracts (41s), and dependency/secret scans (35s). The evidence-recording commit `5bd0bf3dded756ca49859f19fe3799a160a1ae44` passed [hosted run 14](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52249136141): backend quality/tests/migrations (1m19s), frontend/contracts (36s), and dependency/secret scans (29s). These runs validate repository CI and docs-only changes; they are not M02 feature acceptance.

## M02-F01 architecture finalization evidence

The owner approved ADR-11 for F01 implementation only. The planning documents now record the approved protocol, local Keycloak, verified self-registration, provider-managed credentials/recovery, issuer+subject mapping, session limits, MFA boundary, isolated Keycloak database, and deferred production/privacy decisions. The current planning-branch documentation changes passed `git diff --check`; this does not validate application behavior.

Container pin evidence: `docker buildx imagetools inspect quay.io/keycloak/keycloak:26.8.4` returned multi-platform index digest `sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165`; `docker buildx imagetools inspect docker.io/axllent/mailpit:v1.35.1` returned multi-platform index digest `sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721`. These are manifest inspections only; no provider or application container was started and no application tests/migrations were run during architecture finalization. Historical [run 15](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52249533388) passed on predecessor planning commit `1dc1077424286c10920fc472b635ecd7104bd246`, not on the owner-approved documentation changes. The hosted result for commit `3adb70d962f5f32b475c14ea2c9f42914f749531` is recorded below.

The finalized owner-approved documentation commit `3adb70d962f5f32b475c14ea2c9f42914f749531` passed hosted [run 16](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52252288564): backend quality/tests/migrations (1m19s), frontend/contracts (33s), and dependency/secret scans (39s); all three jobs succeeded. This is repository CI evidence, not F01 runtime acceptance. A subsequent documentation clarification uses OIDC `prompt=create` for the supported Keycloak registration entry point and is validated separately.

The finalized planning branch commit `11374ab9e16e03665859b645dd7ce844d13d63a3`, including the registration-entry clarification, passed hosted [run 17](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52252618501): backend quality/tests/migrations (1m23s), frontend/contracts (33s), and dependency/secret scans (31s); all jobs succeeded. This confirms repository CI on the planning documents only. The branch was merged locally into `main` as `e1d99fb50290a0d2dd0ee3e88c21b4cd7bf92737`; remote synchronization and post-merge CI remain pending.

The planning merge and evidence commit `79ed1cb2b52fad5c1394a349aa51288cabba1f7b` is synchronized to `origin/main`. Post-merge [run 18](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52252988388) passed all jobs: backend quality/tests/migrations (1m17s), frontend/contracts (40s), and dependency/secret scans (40s). This validates the approved documentation merge and existing M01 checks; it does not represent F01 implementation or acceptance. The F01 feature branch is to be created from the subsequently verified main head.

## M02-F01 implementation and local validation — 28 December 2026

Branch `feature/m02-f01` was created from approved M01 baseline `0fddc424266e66f198b344ef519c6bca161670c0`. Implementation commit `7a57466fe8da40cf4d33b92b372505328a2ed362` added F01; follow-up commit `da34ff265959f3192da8c8633cf96129186abbf0` replaced the scanner-triggering JDBC URL with supported split settings and recorded the correction. Corrected hosted run 52263746062 passed on the follow-up commit. This is implementation evidence only; no independent review or owner F01 closure approval is claimed here.

### Dependency and backend checks

- Initial `uv audit --locked --preview-features audit-command` found seven advisories in locked `cryptography 46.0.7`. The direct project constraint was upgraded from `cryptography>=46,<47` to `cryptography>=50,<51`; `uv add "cryptography>=50,<51"` resolved and installed `50.0.2`. No unrelated runtime dependency was intentionally changed.
- `uv audit --locked --preview-features audit-command`: passed; no known vulnerabilities or adverse statuses in 51 packages.
- `uv lock --check`: passed.
- `uv run --locked ruff check apps/backend/src apps/backend/tests apps/backend/migrations`: passed.
- `uv run --locked ruff format --check apps/backend/src apps/backend/tests apps/backend/migrations`: passed (18 files already formatted).
- `uv run --locked mypy apps/backend/src apps/backend/tests`: passed (15 source files).
- Built test stage with `docker build --target test -f apps/backend/Dockerfile -t m02-f01-test-backend .`.
- Ran `python -m pytest apps/backend/tests -q -s -p no:cacheprovider` in the patched test image against isolated database `m02_f01_pytest` on the `m02-f01-test` PostgreSQL network: **68 passed in 42.02s**. It includes existing M01 health/database tests and F01 identity/session tests, including invalid provider-claim and absolute-session-bound tests. Test setup did not use the persistent `ai-career-agent_postgres_data` volume.
- During the reruns, tests exposed and corrected four test-harness issues: identity-count expectations contradicted the deliberate different-subject/same-email test; one callback request used a closed HTTP client; the callback test needed the schema fixture; and the new absolute-expiry fixture initially violated the database's idle-before-absolute check constraint. The final complete run above passed.

### Migration, contract, frontend, and dependency checks

- Against the isolated F01 test database, ran `alembic -c alembic.ini upgrade head` twice, then `alembic -c alembic.ini downgrade base` and `alembic -c alembic.ini current`: all exited successfully. A post-downgrade query counted **0 non-Alembic tables**.
- `corepack pnpm api:generate`: passed and wrote canonical OpenAPI plus TypeScript output.
- `corepack pnpm api:check`: passed; both generated outputs were current.
- `corepack pnpm --filter career-agent-web typecheck`: passed.
- `corepack pnpm --filter career-agent-web exec next build`: passed.
- `corepack pnpm --filter career-agent-web test:readiness`: passed; production homepage returned HTTP 200 with the auth shell.
- `corepack pnpm audit --recursive --audit-level=low`: passed; no known vulnerabilities.
- The production build rewrote tracked `apps/web/next-env.d.ts` from `.next/dev/types` to `.next/types`; that generated-only change was restored to its prior tracked content.

### Compose and runtime evidence

- Current local discovery document returned issuer `http://localhost:8080/realms/ai-career-agent`; backend `/health/ready`, web `/`, and Mailpit `/api/v1/info` each returned HTTP 200.
- Runtime inspection showed web, backend, Keycloak and Mailpit ports bound only to `127.0.0.1`; PostgreSQL had no host mapping. All five containers had read-only roots, dropped capabilities, and `no-new-privileges`; the application and Keycloak database networks are separated as defined in Compose.
- Initial hosted run [52263001458](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52263001458) passed backend and frontend/contracts but its secret-scan step failed with exit 183. A local rerun of the pinned scanner emitted a JDBC detector result for the credential-free Keycloak database URL in `compose.yaml`; raw scanner output remains withheld. The pinned Keycloak 26.8.4 CLI confirms separate database host/port/name settings are supported. Compose now uses those settings; only the isolated `m02-f01-test` Keycloak container was recreated, and OIDC discovery returned HTTP 200 with the expected issuer.
- Corrected hosted run [52263746062](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52263746062) passed all three jobs: backend quality/tests/migrations (68 tests passed in 39.84s; job 1m26s), frontend/contracts (29s), and dependency/secret scans (35s). The Python audit found no known vulnerabilities or adverse statuses in 51 packages, pnpm audit found none, and the secret scan completed without findings. The workflow and scanner were not disabled or weakened.
- The F01 test project uses volume `m02-f01-test_postgres_data`; the pre-existing `ai-career-agent_postgres_data` is a distinct volume and was not removed. PostgreSQL data writes during this work were confined to the test project.
- Earlier in the local F01 implementation session, real browser-mediated synthetic Keycloak registration, Mailpit email verification, provider-managed password setup, explicit login, `/api/v1/auth/me`, app logout, and generic rejection of the old session were observed. This was a real local-provider flow, not a mock. Access/ID/refresh tokens were not returned by `/me`. Keycloak's registration page also emitted a browser-console `addEventListener` null error and showed no password field; registration/verification completed and password setup used the provider flow. That provider-page behavior is unresolved.
- Earlier isolated outage/recovery testing observed `/health/live` 200, `/health/ready` generic 503, authenticated `/me` generic 503 in about 3.16 seconds, and `/me` recovery to 200 after PostgreSQL restart. A 50-lookup run with Keycloak stopped measured median 10.69 ms and p95 15.13 ms. An OIDC-start request while Keycloak was stopped redirected in 487 ms because provider metadata was cached; this does not prove callback-time provider outage behavior.

### Evidence limits and gates

The local run does not cover every protocol-negative case (notably audience, signature, time-claim and signing-algorithm cases), all unverified-user restrictions, full UI interaction/expiry states, or end-to-end callback failure/recovery under Keycloak outage. It is not a clean-clone reproduction. Hosted run 52263746062 passes all jobs, including dependency audits and secret scanning; clean-clone F01 setup and the other criterion gaps remain. The criterion-by-criterion disposition is in `planning/TRACEABILITY.md`. F01 is not independently reviewed or owner-approved for closure.

## M02-F01 bounded hardening evidence

This section records follow-up implementation validation on the still-unapproved F01 branch. It does not constitute independent review, owner approval, merge authorization, or production security certification. All protocol tokens, users, passwords and email addresses below were synthetic. The Keycloak evidence used only the local Compose provider and Mailpit; protocol-negative token evidence used locally generated signing keys and Authlib's real callback validation path, not Keycloak-signed tokens.

### Protocol, authorization and session tests

- Rebuilt the dedicated test image with `docker build --target test -f apps/backend/Dockerfile -t m02-f01-hardening-backend-test .`.
- Ran the full backend suite in that test image against the isolated `m02-f01-test` PostgreSQL network: `pytest -q -p no:cacheprovider apps/backend/tests` — **91 passed, 3 skipped in 45.09s**. The three skipped cases require explicit real-provider stop/restart sequencing and were run separately below. The prior F01 baseline was 68 passing tests; net suite count is now 91 passed plus 3 opt-in skips.
- `apps/backend/tests/test_oidc_validation.py` generates local RSA keys and calls the actual Authlib callback path. It covers wrong issuer and audience; invalid signature and unknown provider key; expired, future-not-before and unreasonably future-issued-at tokens; nonce mismatch/missing nonce; `none` and HMAC/public-key algorithm confusion; wrong PKCE verifier; redirect URI mismatch; and authorization-code/state replay. The bad-token cases return the same generic invalid-request response and do not create a user/session. They are synthetic-key tests, not live-Keycloak token-signature tests.
- `apps/backend/tests/test_identity_service.py` tests idle renewal, the absolute-lifetime cap, rejection exactly at both expiry boundaries, session rotation and old-session rejection. A test-only protected route proves that an unverified session is denied by `require_verified_principal`; `/me` remains available, `/csrf` is denied and logout remains available and revokes the session.
- Rate-limit boundary tests passed: OIDC start accepted 10 requests and rejected request 11; callback accepted 20 and rejected request 21. Rejections include `Retry-After`; persisted peer keys are HMAC-derived.
- Explicit isolated migration sentinel: wrote synthetic row `(1, 'f01-synthetic-sentinel')` into `migration_sentinel`, ran `alembic stamp base` and `alembic upgrade head`, then read the row back unchanged at revision `bc68508495e5`. This was an isolated test database, not the persistent development volume. Earlier F01 evidence covers explicit upgrade-twice/downgrade checks. No startup migration was enabled.

### Real local Keycloak outage and recovery

- With Keycloak running, primed backend discovery metadata; then stopped only `m02-f01-test-keycloak-1`. Against the rebuilt, running backend, `/api/v1/auth/oidc/start?mode=login` returned 302 to `localhost`, because the provider metadata had already been cached. The callback using a synthetic code then returned HTTP 503 `{"detail":"Authentication unavailable"}` in **3035.2 ms**. Restarting Keycloak restored discovery; the end-to-end restart probe observed recovery in **9106.5 ms**, including container startup. The dedicated post-restart discovery test succeeded in **95.8 ms** after the service was available. No access token or local user/session was created by the failing callback. The redirect on start is expected with cached metadata: start uses the cached authorization endpoint and does not exchange a code or create a session; callback is where the network failure is surfaced generically.
- Ran the opt-in outage tests while the actual local Keycloak container was stopped: `test_token_exchange_fails_generically_while_local_keycloak_is_down` — generic 503 in **37.9 ms**; `test_jwks_fetch_fails_generically_while_local_keycloak_is_down` — generic 503 in **18.4 ms**. Both asserted zero users and sessions. These exercise real network connection failure to the stopped local provider; the JWKS response itself uses a locally signed synthetic ID token to force key retrieval.
- After restarting Keycloak, `test_keycloak_discovery_recovers_after_restart` passed (1 test), and the real discovery endpoint returned 200. The isolated application/test database and test project were used; the development PostgreSQL volume was not removed.

### Live brute-force, browser and redaction evidence

- A live Keycloak brute-force test used a temporary synthetic verified user and temporary test-only public client. A valid password worked before the test; five spaced invalid password grants produced failure counters `1,2,3,4,5`; the correct password was rejected while locked (HTTP 400), then succeeded after resetting that synthetic user's brute-force counter (HTTP 200). The temporary user and client were deleted. The production application client configuration was not changed.
- Real browser-mediated local Keycloak registration, Mailpit email verification, provider password setup, login, identity display and logout were observed. Browser local storage and session storage contained no token entries/values after login. A captured backend-log scan over the real synthetic login, failed callback and logout checked 19 relevant log lines; no full synthetic email, token, authorization code, cookie, CSRF value, state, nonce or verifier matched. The scan also checked common JWT/Bearer formats and opaque secret-shaped values.
- Keycloak registration root cause: the pinned 26.8.4 email-first registration template omits the password input, but its inline script unconditionally calls `addEventListener` on the `password` element. The default realm authentication flow and user-profile settings did not add a local password-field override; this is provider template behavior, not a local realm customization. Supported workaround: complete email verification, choose **Continue login process** if Keycloak says the page expired, then set the initial password on the provider-managed **Update password** screen. This requires no password-reset flow and is documented in README.

### Quality checks, remaining evidence and limitations

- Passed `uv run --locked ruff check apps/backend/src apps/backend/tests`, `uv run --locked ruff format --check apps/backend/src apps/backend/tests`, and `uv run --locked mypy apps/backend/src apps/backend/tests`.
- Passed locked pnpm installation, `pnpm api:generate`, `pnpm api:check`, frontend typecheck, production Next.js build, readiness smoke test and `pnpm audit --recursive --audit-level=low`. Generation followed by check left the canonical OpenAPI and TypeScript outputs current. Python `uv audit --locked --preview-features audit-command` passed with no known vulnerabilities/adverse statuses.
- The CI-pinned TruffleHog image scanned changed Git history from starting commit `2b4ed8a6c90a690ce54bdd8fc931acaa0c02f192` through the committed hardening changes with `--network none`, `--no-verification` and scanner output withheld; exit 0, no findings.
- Fresh-clone validation at commit `67d6c3974b9f80fc2e39a03229e76763f3a9e822` followed README's locked Python and pnpm setup commands, `pnpm check:f01`, synthetic `.env` generation, `docker compose up --build -d`, the documented explicit Alembic migration command, API generation/check, and probes of backend live/ready, frontend, Keycloak discovery and Mailpit. All setup steps passed on retry; every endpoint returned HTTP 200.
- **Medium operational data-isolation risk:** the first clean-clone `docker compose up --build -d` attempt failed at `keycloak-db-init`: the Compose file's fixed top-level `name: ai-career-agent` reused the existing `ai-career-agent_postgres_data` volume, which was initialized with different credentials than the clone's synthetic `.env`. PostgreSQL rejected the connection, and no migration ran. The stack was stopped using `docker compose down` (no `-v`); the existing volume remained present. README now documents a unique `COMPOSE_PROJECT_NAME` for parallel/fresh clones. The successful retry used `m02-f01-clean-67d6c39` and created the isolated volume `m02-f01-clean-67d6c39_postgres_data`; the pre-existing volume was not deleted or migrated. No row-level before/after comparison of the pre-existing data volume was available.
- In that clean clone, stale-output negative controls appended one space to OpenAPI, then TypeScript output. Each `pnpm api:check` exited 1, the intentionally stale file hash remained unchanged, both files were restored, and the final check passed.
- Hosted [GitHub Actions run 23](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52333228614) passed all three jobs on `a055590c9527d17b8e22db755d8a52139ac27624`: backend quality/migrations/tests (91 passed, 3 skipped in 41.96s), frontend/contracts, and dependency/secret scans. The hosted secret scan completed successfully. Browser-driven session-expiration and every UI failure/unavailable interaction remain incomplete; no independent review, owner approval, closure or production readiness is claimed.

## M02-F01 test-database safety and development-volume inspection

Starting branch `feature/m02-f01`, commit `bc43ce6252c7d8f2c80197af2aa825a9c2313792`, and a clean worktree were verified. Hosted [run 24](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52333922416) succeeded on that starting commit. This follow-up does not constitute independent review or owner approval.

### Guard and validation

- The three identical identity-store fixtures previously called `drop_all`/`create_all` and `drop_all` again; they now use one fixture. The Alembic failure unit test mocks migration execution. CI and `scripts/f03_hardening_validation.ps1` also execute real isolated migrations; their test database names now end in `_pytest`, and each invokes the shared name guard before migration. The script preflights its three database names before Compose startup and uses separate app, pytest and migration databases in its uniquely named isolated Compose project.
- `apps/backend/tests/db_safety.py` requires an explicit process `DATABASE_NAME` ending in `_pytest`; pytest calls it before test collection, without `.env` fallback. The shared destructive fixture also compares the resolved name and actual PostgreSQL `current_database()` against the explicit name. CI and the migration harness invoke the same check before test migrations. The name check alone is not isolation and does not change ordinary Alembic behavior.
- An ephemeral PostgreSQL container with an in-memory data directory hosted `safety_pytest` and separate `safety_control`. With a synthetic sentinel in `safety_control`, `uv run --locked pytest apps/backend/tests/test_identity_service.py::test_concurrent_first_login_creates_one_identity -q -p no:cacheprovider` exited **4** with `DATABASE_NAME=safety_control`. A before/after schema dump and sentinel count/digest matched. With `DATABASE_NAME` absent, the same command also exited **4**. No real development database was used.
- `uv run --locked pytest apps/backend/tests -q -p no:cacheprovider` against `safety_pytest`: **96 passed, 3 skipped in 58.20s**; the three skips are opt-in live-provider outage tests. The earlier baseline was 91 passed, 3 skipped. Five added guard cases account for the difference.
- `uv run --locked ruff check apps/backend/src apps/backend/tests`: passed. `uv run --locked ruff format --check apps/backend/src apps/backend/tests`: passed (19 files). `uv run --locked mypy apps/backend/src apps/backend/tests`: passed (19 source files).
- From `apps/backend`, the shared guard followed by explicit `alembic -c alembic.ini upgrade head` twice and `downgrade base` succeeded on `safety_pytest` using synthetic configuration. The first attempted migration command failed before connecting because the two required synthetic identity settings were absent; it passed after supplying them. The updated PowerShell harness parsed successfully; its full Compose run was not repeated.
- `docker build --target test -f apps/backend/Dockerfile -t m02f01-dbguard-bc43ce:local .` passed; the guard accepted the suffixed name and rejected `safety_control` inside that image with networking disabled.
- The CI-pinned TruffleHog image scanned the modified and new files locally with `filesystem --fail --fail-on-scan-errors --no-update --no-verification`, networking disabled and scanner output withheld: exit **0**, no findings. This was a non-verifying scan, not proof that credentials are inactive.

### Existing volume snapshot

No container was attached to `ai-career-agent_postgres_data`. It was mounted read-only in a network-disabled copy container and copied to retained backup `ai-career-agent-postgres-backup-20261229-f01`; `diff -qr` found no differences. The backup was mounted read-only to create a second inspection copy, also checked with `diff -qr`. Only the inspection copy was started in a temporary PostgreSQL 17 container with no network or published ports; its temporary local socket authentication change and any PostgreSQL recovery affected only that copy. Read-only queries produced the following inventory without printing row contents or secrets:

- Databases: `career_agent`, `postgres`, `template0`, `template1`. In each connectable database (`career_agent`, `postgres`, `template1`), there were **zero non-system ordinary or partitioned tables**, hence no table row counts and no Alembic revision. `template0` disallows connections and was not inspected.
- Non-system role: `career_agent`. System roles: `pg_checkpoint`, `pg_create_subscription`, `pg_database_owner`, `pg_execute_server_program`, `pg_maintain`, `pg_monitor`, `pg_read_all_data`, `pg_read_all_settings`, `pg_read_all_stats`, `pg_read_server_files`, `pg_signal_backend`, `pg_stat_scan_tables`, `pg_use_reserved_connections`, `pg_write_all_data`, `pg_write_server_files`.
- The inspection container and copy were removed. The original and retained backup remain. This is a snapshot after the prior clean-clone attempt, not a before/after comparison: it cannot establish whether that earlier startup changed data. The earlier attempt failed authentication and ran no migration, as recorded above.

## M02-F01 three review-finding fixes

The starting branch `feature/m02-f01`, commit `7d2aaf6825b62116b37b0cac0ea19ae94e987170`, and clean worktree were verified. These changes do not constitute independent review, owner approval, or a merge.

- `powershell.exe -NoProfile -File scripts/f03_hardening_validation.ps1` completed with exit **0**, project `f03hard4a886e459f`. It generated ephemeral synthetic Fernet and rate-limit keys without printing them, used the project-specific `f03hard4a886e459f_postgres_data` volume and separate app, pytest and migration databases, and did not inspect, mount or start the original development or backup volumes. It reported web auth shell/ready 200, **101 passed and 3 skipped** in the Docker backend suite, hardened db/backend/web settings, sentinel survival across isolated DB recreation, revision `bc68508495e5` on two upgrades, successful downgrade, no remaining business tables, live 200/ready 503 on outage and ready 200 on recovery. Isolated resources were cleaned up by the harness. This run preceded the additional OpenAPI contract assertion.
- Existing synthetic-key callback-negative and replay tests now assert an empty-body 302 with the fixed invalid code and retain all user/session-count assertions. Rate boundary tests verify fixed rate-limited redirects and `Retry-After`, and assert zero users/sessions. Two additional mocked provider-failure cases verify the unavailable redirect without provider details or user/session creation.
- `F01_KEYCLOAK_OUTAGE_TESTS=1` with a closed synthetic loopback discovery endpoint and the disposable `reviewfix_pytest` database: `uv run --locked pytest apps/backend/tests/test_keycloak_outage.py -q -s -p no:cacheprovider` returned **2 passed, 1 skipped**, with token exchange at **2098.0 ms** and JWKS fetch at **2106.1 ms**. These are real loopback connection failures, not a new stopped-Keycloak/restart integration run.
- Three invalid-session tests assert `/me`, `/csrf`, and `/logout` return generic 401 with `Set-Cookie` expiring the cookie, and the HTTP client removes it. OIDC start also rejects missing/invalid mode and unsafe return paths with the fixed invalid redirect.
- With `DATABASE_NAME=reviewfix_pytest` on the separate disposable PostgreSQL container, `uv run --locked pytest apps/backend/tests -q -p no:cacheprovider` returned **102 passed, 3 skipped in 104.20s**. The added test checks the OpenAPI 302 response headers and absence of the old OIDC JSON error responses.
- `uv run --locked ruff check apps/backend/src apps/backend/tests`, `uv run --locked ruff format --check apps/backend/src apps/backend/tests`, and `uv run --locked mypy apps/backend/src apps/backend/tests` passed. `npm exec --no --package=pnpm@12.31.0 -- pnpm api:generate` and `... pnpm api:check` passed; OpenAPI and generated TypeScript now describe redirects. The pinned pnpm frontend production build, typecheck and `test:readiness` passed. The readiness test also checked the three fixed messages and an untrusted code; Node emitted a non-fatal module-type warning for the imported TypeScript helper.
- The pinned TruffleHog image scanned all 18 changed and new files locally with `filesystem --fail --fail-on-scan-errors --no-update --no-verification`, networking disabled and output withheld: exit **0**, no findings. Verification of detected credentials was intentionally disabled.
- A production Next.js server on loopback was exercised in the integrated browser: `invalid`, `unavailable`, and `rate_limited` each displayed the fixed message and retry button; a synthetic untrusted value was not rendered. A separate integrated-browser attempt against the isolated development server showed an HMR WebSocket failure and remained on the loading shell; its cause was not established.
- Scoped files: identity routes and related backend tests; the frontend auth-error mapping and page; generated OpenAPI/TypeScript outputs; the hardening and readiness scripts; README, the M02 LLD, API inventory, traceability, known issues and handover reports.

## M02-F01 owner-approved merge and scan-range correction

- At `71886c3532d113a9f0ad4186304e92fab31d0a0c`, the isolated Compose development stack used `http://localhost`, a unique project and volume, and an explicit migration. Browser checks passed for all three `auth_error` messages and retry buttons without stuck loading; a synthetic registration, Mailpit email verification, initial password setup, sign-in and sign-out also passed. Console observations were anonymous `/me` 401 responses and Keycloak's known registration-template `addEventListener` null error. The isolated containers and volume were removed; the original development and backup volumes were not touched. Browser session expiry was not tested.
- The owner approved that F01 head and it was merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`. The code review was AI-assisted and did not rerun the test suite; no human independent review is claimed. The separately triggered hosted CI jobs did run their configured checks.
- Main [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed its changed-history secret scan while backend and frontend jobs passed. Reproducing the pinned TruffleHog invocation from `0fddc424266e66f198b344ef519c6bca161670c0` to `24dc83472d74d39ca608426d9d58d08b4baacca0` with `git file:///repo --branch <head> --fail --fail-on-scan-errors --no-update --no-verification --since-commit <base>` exited **183**. One JDBC finding referred to `compose.yaml` line 110 in `7a57466fe8da40cf4d33b92b372505328a2ed362`: the earlier credential-free URL false positive, absent from the current file. The literal contained no password or token. Scanner output was withheld.
- Fix `75c515679d742db6644d56a4872f6160010df1d0` changes only range selection for a non-main push or manual branch run without a base, using `git merge-base origin/main <head>`; other cases, detectors and scanner flags are unchanged. Git Bash exercised new-branch, manual-branch, existing-base push, pull-request and main-without-base selection; all five passed. `git diff --check` passed.
- The pinned scanner with the same network-disabled, read-only container options and CI arguments scanned `24dc83472d74d39ca608426d9d58d08b4baacca0..75c515679d742db6644d56a4872f6160010df1d0`: exit **0**. In a separate throwaway clone, an unpushed synthetic fake credential was committed and scanned from the same merge base: exit **183**, with the synthetic value, file and commit detected. Raw output and the fixture value were not printed; the clone was removed.
- The `fix/*` branch is not selected by the push trigger, so existing `workflow_dispatch` ran branch [run 28](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471404754), which passed all three jobs. Fix merge `0bf30580f87d3293a5eb083b7164d242ea068363` passed main [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908). No exclusions or result filters were added. A full-history scan will still report the historical JDBC finding; a full-history scan was not rerun during this correction.

## Architecture-review documentation consistency correction

This documentation-only correction updates [README](../../README.md), [M02 LLD](../lld/M02_IDENTITY_PROFILE.md), [TRACEABILITY](../../planning/TRACEABILITY.md), [IMPLEMENTATION_STATUS](./IMPLEMENTATION_STATUS.md), [KNOWN_ISSUES](./KNOWN_ISSUES.md) and this report. It aligns the current web smoke-test description with static inspection, labels the earlier F04 homepage coverage as historical, consolidates the duplicate future profile row, and distinguishes F01 implementation and historical test evidence from its owner-approved merge and separate closure decisions. Earlier evidence above remains historical.

No tests or integration operations were run, and no Git command, diff or commit was produced. F01 acceptance criteria remain as recorded in traceability; the merge does not establish a separate F01 closure decision or M02 milestone closure.

## Documentation consistency correction (no test execution)

This documentation-only correction updates [README](../../README.md), [KNOWN_ISSUES](./KNOWN_ISSUES.md), [M02 LLD](../lld/M02_IDENTITY_PROFILE.md), [TRACEABILITY](../../planning/TRACEABILITY.md), [IMPLEMENTATION_STATUS](./IMPLEMENTATION_STATUS.md) and this report. It clarifies volume-preservation limits, the configured but startup-blocked browser CI job, historical lint and F04 evidence, the current frontend API address, the future profile API proposals, and the F01-20 regression evidence boundary. Historical results, criterion statuses and approval records are retained; F01 merge approval does not establish a separate F01 closure decision or M02 milestone closure.

No tests, Git commands or integration operations were run, and current hosted CI status was not checked. The changes are documentation only; no implementation, test, configuration or guard was changed, and no commit was made.

## Corrected M02-F01R Gate A validation (2026-12-29)

Gate A only was run against the current worktree with the locked project Python environment and pinned pnpm. `DATABASE_NAME` was initially unset; the DB-free pytest invocation below set a synthetic `gate_a_synthetic_pytest` name and synthetic connection settings. No PostgreSQL, Docker/Compose, Alembic, provider, Playwright, or live-browser operation was run.

| Exact command | Result |
|---|---|
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | Exit 0; all checks passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | Exit 0; 19 files already formatted. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | Exit 0; no issues found in 19 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | Exit 0; OpenAPI and generated TypeScript contracts current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | Exit 0. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | Exit 0. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | Exit 0; production build and type validation completed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | Exit 0; fixed auth-error mapping and homepage HTTP 200 smoke checks passed. Node emitted a non-fatal module-type warning for `auth-error.ts`. |
| `node --test scripts/quality_e2e_safety.test.mjs` | Exit 0; 26 passed, 0 failed, 0 skipped. Synthetic safety tests only; not browser, Docker, or containment-runtime evidence. |

The DB-free pytest selection used:

```powershell
$env:DATABASE_NAME = 'gate_a_synthetic_pytest'
$env:DATABASE_HOST = '127.0.0.1'
$env:DATABASE_PORT = '65432'
$env:DATABASE_USER = 'gate_a_synthetic'
$env:DATABASE_PASSWORD = 'gate-a-synthetic-only'
$env:PYTHONPATH = 'apps\backend\src'
uv run --locked pytest -q -p no:cacheprovider apps/backend/tests/test_config_database.py::test_database_url_quotes_credentials apps/backend/tests/test_config_database.py::test_database_settings_reject_blank_required_values apps/backend/tests/test_config_database.py::test_database_settings_reject_invalid_values apps/backend/tests/test_config_database.py::test_database_password_is_secret_in_settings_validation_error apps/backend/tests/test_config_database.py::test_percent_and_special_character_password_url_is_safe apps/backend/tests/test_config_database.py::test_database_engine_and_session_factory apps/backend/tests/test_config_database.py::test_get_session_reuses_supplied_factory apps/backend/tests/test_database_safety.py apps/backend/tests/test_health.py::test_live_is_available_without_database apps/backend/tests/test_health.py::test_ready_is_ok_when_database_is_available apps/backend/tests/test_health.py::test_ready_is_generic_503_when_database_is_unavailable apps/backend/tests/test_health.py::test_ready_maps_pool_timeout_to_generic_503 apps/backend/tests/test_openapi_contract.py
```

Result: exit 0; 24 passed in 8.71 seconds. These selected cases use synthetic settings, mocked readiness connections, contract inspection, or the database-name guard; none required a PostgreSQL connection. This does not validate the excluded database-backed identity/provider suite or migrations.

Next.js regenerated `apps/web/next-env.d.ts` during the build. That generated diff was restored to its pre-validation tracked content; no pre-existing work in that file was present. No Gate B, branch, commit, or CI change was made.

## M02-F01R — Gate A & Gate B validation (2026-12-29)

Validation was run on local branch `preserve/quality-tooling-worktree-2026-12-29` at `e421c9d`, preserving `feature/quality-tooling` at `7211a67` and its worktree changes. No push was made.

**Gate A — static and database-free validation: passed.** Ruff check and format, Mypy, `pnpm api:check`, web lint/typecheck/build/`test:readiness`, `node --test scripts/quality_e2e_safety.test.mjs` (26/26), and the selected DB-free pytest set (24/24) all exited 0. The unstaged `apps/web/app/page.tsx` diff was source-audited: native GET forms retain fixed login/register modes and `next=/`; the auth-error banner is hydration-gated. No obvious security issue or contract regression was identified by source inspection; live browser behavior remains unverified. The build-generated `apps/web/next-env.d.ts` diff was restored.

**Gate B — isolated tmpfs PostgreSQL 17.12 validation: passed.** Container `gate-b-pg-9a271d57d63c` used `docker.io/library/postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, loopback port `127.0.0.1:54691`, `.Mounts = []`, and `.HostConfig.Tmpfs = {"/var/lib/postgresql/data":"rw,noexec,nosuid,size=512m"}`. The `.Mounts` result confirms no volume or bind mount; the data path was configured as tmpfs.

| Exact command | Exit | Result |
|---|---:|---|
| `uv run --locked pytest apps/backend/tests -q` | 0 | `102 passed, 3 skipped in 51.50s`. |
| From `apps/backend`: `uv run --project ../.. --locked python tests/db_safety.py` | 0 | `DATABASE_NAME=gate_b_pytest` accepted. |
| From `apps/backend`: `uv run --project ../.. --locked alembic -c alembic.ini upgrade head` | 0 | First upgrade completed. |
| Same `upgrade head` command | 0 | Second upgrade completed (idempotence check). |
| From `apps/backend`: `uv run --project ../.. --locked alembic -c alembic.ini downgrade base` | 0 | Downgrade completed. |
| `docker exec gate-b-pg-9a271d57d63c psql -U gate_b_user -d gate_b_pytest -v ON_ERROR_STOP=1 -Atqc "SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version';"` | 0 | Non-Alembic public table count: `0`. |
| `docker rm -f gate-b-pg-9a271d57d63c` | 0 | Disposable container removed; final `docker ps -a --filter name=gate-b-pg- --format {{.Names}}` returned no containers. |

The three skipped tests were `test_token_exchange_fails_generically_while_local_keycloak_is_down` and `test_jwks_fetch_fails_generically_while_local_keycloak_is_down` (each requires the isolated local Keycloak container to be stopped), plus `test_keycloak_discovery_recovers_after_restart` (requires it to be running after restart). `F01_KEYCLOAK_OUTAGE_TESTS` and `F01_KEYCLOAK_RECOVERY_TESTS` were unset. No live Keycloak outage/recovery test or Gate D browser validation was run; `requireHarnessContainment` was unchanged and Gate D remains disabled.

No existing or backup PostgreSQL volume was accessed. This isolated run does not resolve the historical pre-clone snapshot gap and does not change `TC-M02-F01-14`, `TC-M02-F01-16`, or `TC-M02-F01-21` from `Partial`.

## M02-F01R clean quality baseline — Gate A (2026-12-29)

The local branch `chore/m02-f01r-quality-baseline` was created directly from `main` at `f559bd2`. It carries the approved backend lint fixes, Python/web quality tooling, CI/security automation without a browser job, and this M02-F01R documentation. It excludes the Playwright dependency and browser harness; `apps/web/app/page.tsx` remains identical to `main`. Gate B was not rerun on this branch; its successful isolated tmpfs PostgreSQL evidence above remains associated with `preserve/quality-tooling-worktree-2026-12-29` at `e421c9d`.

The lock was refreshed with pinned pnpm 12.31.0. `@playwright/test` is absent from both package manifests and has no resolved package entry in `pnpm-lock.yaml`; the lock retains only Next.js 16.5.3's optional peer metadata for that name. The owner accepted this upstream metadata; the lockfile was not hand-edited and Next.js was not changed.

| Exact command | Exit | Result |
|---|---:|---|
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm install` | 0 | Lockfile passed supply-chain policies; pnpm removed the Playwright development package (`Packages: +17 -19`). |
| `uv lock --check` | 0 | Resolved 54 packages; lock is current. |
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | 0 | All checks passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | 0 | 19 files already formatted. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | 0 | No issues in 19 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm install --frozen-lockfile` | 0 | Lockfile current; resolution skipped; pnpm 12.31.0. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | 0 | OpenAPI and generated TypeScript contracts current. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web lint` | 0 | 0 errors, 1 visible `@next/next/no-location-assign-relative-destination` warning. A temporary file-scoped override disables only `react-hooks/set-state-in-effect` for the unchanged `app/page.tsx`; it is documented in KNOWN_ISSUES and must be revisited after the preserved page refactor receives separate review and browser testing. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web typecheck` | 0 | TypeScript check passed. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web exec next build` | 0 | Production build compiled and generated routes. Next.js rewrote `apps/web/next-env.d.ts`; the generated change was restored and verified absent. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm --filter career-agent-web test:readiness` | 0 | Fixed auth-error mappings passed; production homepage returned HTTP 200 with auth shell present. Node emitted a non-fatal module-type warning for `auth-error.ts`. |
| `git diff --check` | 0 | No whitespace errors. |

The initial ESLint run exited 1 on the unchanged `main` page; after the owner-approved, single-rule file-scoped override, the exact lint command above exited 0. No browser tests, Docker, database, migrations, or existing/backup volumes were accessed during this Gate A run. At that time, product/acceptance statuses were unchanged: `TC-M02-F01-14`, `TC-M02-F01-16`, and `TC-M02-F01-21` remained Partial; R01-R14 and R06C remained Pending; M02-F02 had not started.

## M02-F02 — Authorization and Two-User Isolation (2026-12-29)

Implemented locally on branch `feature/m02-f02`, created from `main` at `7d3a83f`. No push was made. No existing/backup PostgreSQL volume was read, mounted, inspected, hashed, copied, or deleted. The only PostgreSQL service used for Gate B was the disposable tmpfs-only container below.

### Gate A

| Exact command | Exit | Result |
|---|---:|---|
| `uv lock --check` | 0 | Resolved 54 packages; lockfile current. |
| `uv run --locked ruff check apps/backend/src apps/backend/tests` | 0 | All checks passed. |
| `uv run --locked ruff format --check apps/backend/src apps/backend/tests` | 0 | 23 files already formatted. |
| `uv run --locked mypy apps/backend/src apps/backend/tests` | 0 | No issues in 23 source files. |
| `npm exec --yes --package=pnpm@12.31.0 -- pnpm api:check` | 0 | OpenAPI and generated TypeScript contract current; no F01 contract drift. |

`uv.lock`, `pnpm-lock.yaml`, `.github/workflows/ci.yml`, frontend files, and generated API contracts were not modified.

### Gate B — isolated PostgreSQL 17.12

Container: `m02-f02-gateb-376793e1`, image `docker.io/library/postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, published at `127.0.0.1:59556`. The `docker run` command used `--detach --rm --publish 127.0.0.1::5432 --tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,size=512m` and synthetic database credentials.

| Exact check/command | Exit | Result |
|---|---:|---|
| `docker inspect --format '{{json .Mounts}}' m02-f02-gateb-376793e1` | 0 | `[]` |
| `docker inspect --format '{{json .HostConfig.Tmpfs}}' m02-f02-gateb-376793e1` | 0 | `{"/var/lib/postgresql/data":"rw,noexec,nosuid,size=512m"}` |
| `docker port m02-f02-gateb-376793e1 5432/tcp` | 0 | `127.0.0.1:59556` |
| `docker exec m02-f02-gateb-376793e1 pg_isready -q -U <synthetic-user> -d m02_f02_pytest` | 0 | PostgreSQL ready. |
| Fernet/HMAC generation using `uv run --locked python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and `uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"` | 0 | Captured only in process environment; no key values printed. HMAC key length: 43 UTF-8 bytes. |
| `uv run --locked pytest apps/backend/tests -q` (`DATABASE_NAME=m02_f02_pytest`) | 0 | `118 passed, 3 skipped in 109.58s`. |
| `uv run --project ../.. --locked python tests/db_safety.py` from `apps/backend` (`DATABASE_NAME=m02_f02_migration_pytest`) | 0 | Migration test database name accepted. |
| `uv run --project ../.. --locked alembic -c alembic.ini upgrade head` from `apps/backend` (first run) | 0 | Upgrade completed. |
| Same `alembic ... upgrade head` command (second run) | 0 | Upgrade completed idempotently. |
| `uv run --locked pytest apps/backend/tests/test_ownership_constraints.py -q` with `M02_F02_TEST_MIGRATED_SCHEMA=1` | 0 | `1 passed in 0.37s`; ran against the Alembic-migrated schema without `create_all`. |
| `uv run --project ../.. --locked alembic -c alembic.ini downgrade base` from `apps/backend` | 0 | Downgrade completed. |
| `docker exec m02-f02-gateb-376793e1 psql -U <synthetic-user> -d m02_f02_migration_pytest -v ON_ERROR_STOP=1 -Atqc "SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version';"` | 0 | Non-Alembic public table count: `0`. |
| Container cleanup and `docker ps -a --filter name=m02-f02-gateb- --format {{.Names}}` | 0 | `LEFTOVER_GATEB_CONTAINERS=0`; cleanup confirmed. |

The three skipped tests were `test_token_exchange_fails_generically_while_local_keycloak_is_down` and `test_jwks_fetch_fails_generically_while_local_keycloak_is_down` (require isolated Keycloak to be stopped), plus `test_keycloak_discovery_recovers_after_restart` (requires Keycloak after restart). The opt-in flags `F01_KEYCLOAK_OUTAGE_TESTS` and `F01_KEYCLOAK_RECOVERY_TESTS` were unset; no live Keycloak outage/recovery test was run.

### Implementation and acceptance status

`VerifiedPrincipal` contains only the session-derived user UUID. Existing `/me`, `/csrf`, and `/logout` behavior and the F01 OpenAPI contract remain unchanged; logout remains available to an authenticated unverified user. Owner-scoped repository primitives require `owner_user_id` for create/read/list/update/delete/link; updates and deletes include owner and resource ID in their SQL predicates. The exception boundary returns the same `404 {"detail":"Not found"}` with `Cache-Control: no-store` for absent and foreign-owned resources.

Alembic revision `a60f2f13d7c9` adds only structural ownership columns and composite constraints for `candidate_profile`, `candidate_fact`, `evidence_record`, and `fact_evidence`. No F03 CRUD routes, profile/fact/evidence content vocabulary, uploads, frontend, CI, lockfile, or generated contract changes were introduced.

`TC-M02-F02-01`, `TC-M02-F02-02`, and `TC-M02-F02-03` are recorded as Passed in TRACEABILITY based on the test results above. `TC-M02-F01-14`, `TC-M02-F01-16`, and `TC-M02-F01-21` remain Partial; R01-R14 and R06C remain Pending. F02 awaits independent review and owner approval; nothing was pushed.
