# Review Report

## M04-F04 Stage 2 adversarial diff review

The direct review reproduced a medium-severity ranking regression introduced by F04: affirmative mandatory bullets such as “Python with no less than 3 years of experience” and “Not only Python but also SQL is required” were marked uncertain. This removed valid requirements from coverage denominators and could change ranking. The correction exempts those two affirmative idioms while still treating independent negations in the same bullet as uncertain; focused parser and scoring tests cover both outcomes. The bounded literal scan uses no regex.

The new log test exercises successful match routes, sanitized database/unhandled errors and synthetic access-log filtering with a positive control; it is not a live-server logging certification. The UI test asserts list and detail rank, rubric, expiry, provider, source ID, external ID and freshness. M04 deferrals and the prior direct-review limitations remain as stated below. Gate results are recorded in [TEST_REPORT](TEST_REPORT.md).

## M04-F04 Local MVP release-gate review

The F04 review directly inspected the match service, owner-scoped read ports, expiry/cleanup and invalidation, private response/logging controls, bounded extraction/scoring, and the session-gated UI and safe-link rendering. This is a bounded AI-assisted review, not an independent human security certification. It does not retroactively convert the earlier delegated F02/F03 reviews into the direct reviews originally requested.

One truthfulness bug was reproduced: `Requirements:\n- Python is not needed` was classified as mandatory `not_documented_in_profile`. The owner approved a narrow exception to the LLD's later-rubric-version rule. The v1 extractor now conservatively marks recognized negative wording uncertain; regression tests cover the original case and variants. No other confirmed vulnerability was identified in this bounded inspection.

The owner directed Local MVP closure with resume-vs-job omission comparison / full R06C Pending for M05; live-browser visual/keyboard/accessibility and cross-origin `Retry-After` sign-off deferred; five opt-in backend tests unrun; and concurrent reads racing revocation/expiry recorded as untested. The historical unexplained Gate B failure remains documented. See [TEST_REPORT](TEST_REPORT.md) for actual commands and results and [KNOWN_ISSUES](KNOWN_ISSUES.md) for residuals. F04 does not establish production readiness, live-source permission, or independent human review.

The exact local commit and diff are obtainable with `git log -1 --format=%H` and `git diff --stat main...HEAD`; the final post-commit secret scan is reported separately after execution.

## M01-F01 Review Report

Task / requirement IDs: M01-F01; R14 foundation/extensibility
Branch / base / head commit: `main`; no pre-existing base commit; baseline commit `0d29f0b0630e6577b4cf5d2fe61df5f9a756fc68`; evidence commit `ad4f3bd91e57b1e014a9cf9320a5ce9d355c3c70`; latest commit before this verification `60635113cc01daf0c7e9ea624d8a66a22f3bfd37`
Files and diff: F01 contents are recorded in the baseline and evidence commits; this final verification updates the handover, progress and F01 traceability records.
Implementation and design changes:
- uv-managed Python 3.13.15 and project `.venv`
- pinned pnpm 12.31.0 workspace
- Python and pnpm lockfiles
- mandatory environment-isolation policy
- architecture, backlog and traceability updates
- F01 handover documentation
Test commands and actual results: see `docs/handover/TEST_REPORT.md`; final verification passed for required files, both lockfiles, local ignore rules and Docker daemon connectivity.
Security/privacy:
- no secrets or real personal data
- project-local environment files
- a disposable `hello-world` smoke-test container was run; no project service was started
Deviations / known issues:
- no remote was configured
- no application code or infrastructure service was implemented
Remaining work: none for F01; the owner accepted the report before authorizing F02. F01 acceptance cases TC-M01-F01-01 through TC-M01-F01-06 are recorded as passed.
Reviewer decision: owner accepted F01 report before F02.

## M01-F02 Implementation Report

Task / requirements: M01-F02; F02 acceptance IDs TC-M01-F02-01 through TC-M01-F02-08.
Status: implementation and runtime verification complete; independent review pending.
Implementation commit: `9bb9fa1a2a1f51718a5769a7c3477273508a1546` on local `main`; no remote configured.

Architecture:
- Official `postgres:17.12-alpine` pinned to manifest digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`.
- Named PostgreSQL data volume at `/var/lib/postgresql/data`; internal database network shared only with backend.
- Backend and web ports bind to `127.0.0.1`; no host-published PostgreSQL port.
- PostgreSQL `pg_isready` health gating; F02 app scaffolds have no health routes. Health endpoints, database session wiring and migrations are F03.
- No deferred infrastructure or business logic introduced.

Verification: all eight F02 acceptance tests passed. Detailed commands and results are in `docs/handover/TEST_REPORT.md` and `planning/TRACEABILITY.md`.

Security/privacy:
- No real credentials or `.env` file were created or committed; container validation used only `.env.example` placeholder values.
- Test-only SQL sentinel was removed. Named volume remains intentionally.
- Containers were stopped with `docker compose down` (never `down -v`).

Changed files: `compose.yaml`, `.dockerignore`, `.env.example`, `.gitignore`, `README.md`, backend Dockerfile/bootstrap, Next.js Dockerfile/scaffold, `pnpm-lock.yaml`, architecture/LLD/backlog/traceability and handover documents.

Remaining work: independent review and owner approval before F03. No F03 code is included.

## M01-F02 Owner Approval

Approved by the owner on 27 December 2026 based on the independent review report and all eight passing acceptance tests.

Deferred issue: F02-LOW-01 container security hardening. It remains unimplemented and must be addressed and tested before production deployment.

## M01-F03 Implementation Report

Status: implemented and tested; independent review pending; owner approval for F03 not yet granted.

Implementation:
- Validated Pydantic settings for database host, port, name, user and password.
- SQLAlchemy engine factory with a fixed three-second connection timeout and PostgreSQL statement timeout.
- Session factory and generator lifecycle helper.
- FastAPI live and ready endpoints.
- Empty Alembic baseline revision `0c7a2f6b1d4e`.
- Alembic migration files included in the backend container; startup performs no migration.

Evidence:
- 6 pytest tests passed.
- Ruff and strict mypy passed.
- Web typecheck passed.
- Live returned 200 with PostgreSQL unavailable.
- Ready returned 200 with PostgreSQL available.
- Ready returned generic 503 with PostgreSQL unavailable.
- Isolated migration upgrade reached `0c7a2f6b1d4e` with no business tables.
- Isolated migration downgrade reached base.

Outstanding issues:
- M01-F03 independent review is pending.
- F02-LOW-01 remains deferred before production deployment.
- No CI workflow or F04 contract/client work was introduced.

## M01-F03 External Corrective Review

Historical status at that review: commit `e0bc294` was pending independent review and owner approval. Its verdict was superseded by the later pre-merge review.

Confirmed findings:
- Readiness timeout needed pool, connection and query controls plus an end-to-end guard.
- Alembic config must avoid percent interpolation by passing a SQLAlchemy `URL` object directly.
- Database passwords should be `SecretStr` and URL/validation representations must mask them.
- Session factories should be reused per engine.

Corrections:
- Added pool timeout, pool pre-ping, statement timeout and an asyncio three-second readiness guard.
- Added SecretStr database password handling and SQLAlchemy URL construction.
- Reused one session factory in the application lifecycle.
- Added migration, masking and pool-exhaustion regressions.

Historical corrective-review verdict: PASS, superseded by the failed pre-merge review below.

Confirmed:
- Readiness timeout: medium/high severity defect confirmed and corrected with end-to-end, pool, connection and statement timeout controls.
- Alembic special-character credentials: medium/high severity defect confirmed and corrected with direct SQLAlchemy URL objects.
- Plain-text password handling: medium/high severity defect confirmed and corrected with SecretStr masking.
- Session-factory recreation: medium severity defect confirmed and corrected by reuse.

Rejected as a separate finding:
- No database startup migration was present; startup still explicitly omits migration execution.
- No business tables or F04 functionality were introduced.

Remaining risk:
- The async readiness guard protects the HTTP response using a three-second shield; individual SQLAlchemy operations also have PostgreSQL and pool timeout controls.
- F02-LOW-01 container hardening remains deferred to production.

## M01-F03 Final Pool-Exhaustion Validation

Root cause: the earlier reported PASS exercised a separate SQLite `QueuePool`, not the PostgreSQL engine and pool used by `main.health_ready()`.

Correction:
- Added a Docker-backed integration test that holds all five connections in `main.engine`, which is the exact engine used by `/health/ready`.
- Verified live 200 while ready was exhausted.
- Verified 503 within HTTP-overhead allowance.
- Closed all held connections and verified `pool.checkedout()` returned 0 and ready recovered 200.
- Repeated the cycle twice.

Evidence:
- Cycle 1: live 200, ready 503, 3016.9 ms, checked-out 5, recovery 200, checked-out 0.
- Cycle 2: live 200, ready 503, 3006.1 ms, checked-out 5, recovery 200, checked-out 0.
- Full Docker backend suite: 11 passed.
- Unreachable host: live 200, ready 503, 3008.5 ms.
- Database shutdown: live 200, ready 503, 3053 ms.
- Database recovery: ready 200, 209 ms.

The earlier PASS was superseded by the failed pre-merge review of `9d18be5`: sequential pool checks did not test executor backlog or concurrent recovery.

## M01-F03 single-flight corrective implementation

- Baseline: `9d18be5e066b8fd5ebf9898536237f6125a0d00b`; corrections are uncommitted on `feature/m01-f03`.
- Root cause: each readiness request submitted a shielded executor operation; timed-out operations remained running or queued and late failures were unobserved.
- Correction: each application process shares at most one submitted in-flight check among readiness callers. The three-second deadline applies to each response; a completed check is replaced on the next request. Completion observes exceptions and unexpected errors are logged by type only. The connection context closes when the operation completes.
- Trade-offs: the bound is per process, not deployment-wide. A driver/network operation that never returns occupies the single slot, delays readiness recovery and can delay executor shutdown; Python cannot safely cancel a running blocking thread. Liveness remains independent. The tests do not establish an upper bound on driver-thread duration in a network blackhole.
- Image: production excludes tests; an explicitly selected test stage contains test dependencies and fixtures.
- Changed files: `README.md`, `apps/backend/Dockerfile`, `apps/backend/src/main.py`, `apps/backend/tests/test_health.py`, `docs/handover/IMPLEMENTATION_STATUS.md`, `docs/handover/KNOWN_ISSUES.md`, `docs/handover/PROJECT_CONTEXT.md`, `docs/handover/REVIEW_REPORT.md`, `docs/handover/TEST_REPORT.md`, and `planning/TRACEABILITY.md`.
- Validation and actual command results are recorded in TEST_REPORT and TRACEABILITY. Two in-network HTTP stress cycles passed. A Windows-host 80-request timing attempt exceeded the 3750 ms test threshold; do not treat it as a pass or as proof of the source of the overhead.
- The previous recommendation was FAIL pending investigation of the Windows-host timing result; see the subsequent investigation below.

## M01-F03 readiness timing and shutdown investigation

- The 80-request HTTPX timing excess was predominantly client-side, before request headers were sent. Instrumented server request durations were 2999.65-3002.69 ms; warm raw-TCP controls were 3007-3019 ms maximum. The measured residual also includes client/OS scheduling and cannot isolate pure Docker network latency.
- Independent local-only HTTPX profiling attributed 2.865 s of a 3.621 s profiled run to cumulative httpcore pool assignment, without Docker or PostgreSQL. Profiling adds overhead and is not a production latency measurement.
- A separate application defect was confirmed: a stalled single-flight operation prevents readiness recovery even when the DB is healthy, and a real paused DB caused the instrumented container to need SIGKILL after its five-second stop grace period. Connection, pool and server-side statement timeouts do not bound this read stall.
- At this point no further application correction had been made. The subsequent correction and its remaining limitation are recorded below.

## M01-F03 readiness I/O correction and residual risk

- The owner selected the shared-pool approach. A readiness-scoped Psycopg deadline bounds the driver's `wait()` calls and closes a connection on an operational error. Normal session operations do not inherit that deadline. Single-flight continues to limit work to one submitted check per process; the HTTP timeout and generic 503 remain unchanged.
- In the tested paused-PostgreSQL scenario, 80 concurrent requests returned 503, the driver check ended around three seconds, the checkout was released, and readiness recovered after unpause. A production Compose backend shut down cleanly in 2893.6 ms during the pause; Uvicorn logged shutdown completion and exited 143 on SIGTERM.
- The deadline is not a universal thread cancellation mechanism. Psycopg performs synchronous DNS resolution outside `Connection.wait()`. An instrumented DNS lookup held indefinitely while the real database was healthy left one check active and one connection checked out after two 503 responses, and the container was killed after its five-second shutdown grace period (exit 137). This is a confirmed residual high-severity limitation of the current design; an actual indefinitely hung system resolver was not observed.
- Raw TCP controls met the unchanged 3750 ms limit. In post-correction HTTPX repeats, one of five Windows cycles still exceeded it (25/80 requests, max 6612.93 ms); the other four Windows and all five Docker cycles did not. Their dominant pre-send client delay and local-only pool-assignment profile are documented in TEST_REPORT. Do not conflate client and server latency or treat different clients as identical tests.
- Current files and validation evidence are in TEST_REPORT and TRACEABILITY. Final recommendation: **FAIL** pending a reviewed solution for the stalled-resolver risk and resolution of the original client timing criterion. F03 is not owner-approved.

## M01-F03 bounded DNS investigation — owner decision required

Historical decision point: the owner subsequently approved the resolver subprocess approach, not F03 itself.

- The installed Psycopg 3.3.11 synchronous connection path calls `socket.getaddrinfo()` before its timed connection attempts. The asynchronous resolver also calls `asyncio`'s executor-backed `getaddrinfo()`, so cancelling its future alone does not stop a blocked resolver thread. A switch to a separate asynchronous pool would also violate the required shared-pool constraint.
- A session-only experiment demonstrated that an independently spawned Python process executing a simulated indefinitely blocked resolver can be killed and reaped, and that a subsequent process can resolve `localhost` on Windows and inside a container. This was not an application integration, real DNS outage, TLS verification test, or evidence that all OS-level process termination is instantaneous.
- A potential design is a short-lived resolver process per single-flight connection attempt, passing resolved addresses back to the existing pool while retaining the original hostname for authentication and TLS. It would add subprocess lifecycle and interprocess communication to the runtime. Safe support still requires proving DNS/NSS behavior, multiple addresses, timeout budgeting, child cleanup, least-privilege environment handling and certificate hostname verification. Psycopg's existing connect path retries resolved addresses with a timeout per attempt, so merely resolving in a process does not establish a total connection deadline.
- Alternatives: a custom asynchronous DNS client may bypass OS hostname-resolution rules and add a dependency; caching or pinning addresses can become stale and change routing or security semantics; a separate pool or worker redesign conflicts with the current constraint. Simply cancelling a future is insufficient.
- No application code was changed in this investigation. This process-isolation design is a material runtime change and has not been approved or validated as a complete solution. Owner approval is requested before implementing it. Until then the stalled-resolver risk and inconsistent HTTPX timing remain open; recommendation **FAIL**, F03 not owner-approved.

## M01-F03 owner-approved DNS correction and final validation

- The owner approved a short-lived DNS resolver subprocess. The existing SQLAlchemy engine, pool and per-process single-flight check remain in use. The subprocess performs the installed Psycopg system hostname resolution without database credentials and is killed and reaped on timeout. Resolved addresses are passed with the original hostnames to preserve libpq identity checks. Ordinary database connections do not use this subprocess.
- The remaining deadline is apportioned among multiple connection attempts to allow fallback without extending the total budget. This can fail an individual slow address earlier than three seconds; normal non-readiness connections are unchanged. The implementation uses Psycopg private internals and a resolver environment allowlist, so dependency upgrades and custom NSS environments require review.
- In isolated tests, nonexistent, delayed and deliberately stalled resolver paths returned the expected safe results, released the actual pool slot and recovered. Repeated stall cycles maintained three application threads and zero live resolver children after each failure. A synthetic TLS `verify-full` test accepted the correct hostname, rejected an incorrect hostname, and passed inherited `PGHOSTADDR` and `prefer-standby` fallback cases.
- Simulated stalled-DNS shutdown completed without forced termination in 3734.7 ms; production-backend shutdown during a paused PostgreSQL connection completed in 3201.5 ms. Test logs showed no unretrieved-future event. These are tested scenarios, not a universal OS-level hard real-time guarantee.
- Final strict HTTPX 80-request outage tests: **all five Windows cycles failed** the unchanged 3750 ms threshold; 76, 16, 67, 66 and 30 requests respectively exceeded it. All five Docker cycles met the threshold. Server handling peaked at 3003.10 ms, while Windows pre-send delay peaked at 5661.29 ms. The full distributions, earlier failed harnesses, quality checks and migration evidence are in TEST_REPORT.
- Final recommendation: **FAIL** due to the Windows client timing criterion. Independent review and explicit F03 owner approval remain pending; approval of the subprocess design is not approval of F03.

## M01-F03 independent non-HTTPX investigation

- Baseline: `feature/m01-f03` at `9d18be5`; existing application and test corrections remain uncommitted. This investigation changes handover and traceability documentation only; session-only measurement scripts are not production code.
- **High — unresolved timing criterion:** five new Windows HTTPX 80-request cycles each failed the unchanged 3750 ms limit, with 43/74/45/27/1 requests over it and maximum 7216.84 ms. All five matching Docker HTTPX cycles passed. Pre-send delay reached 5814.63 ms, while matched server processing peaked at 3003.13 ms. This repeats rather than erases the prior failures.
- Independent standard-library TCP client: five Windows and five Docker cycles each for cold and pre-established connections, 80 requests per cycle, all returned generic 503 below the unchanged limit. Maxima were Windows cold 3072.27 ms, Windows warm 3013.68 ms, Docker cold 3042.75 ms and Docker warm 3013.25 ms. Each cycle used one submitted and active database check at peak, released its checkout, remained live and recovered. Its dedicated connections have no client pool, so it is a useful control, not a substitute pass for HTTPX.
- Fresh instrumented HTTPX runs observed hundreds of repeated httpcore pool assignment attempts and substantial synchronous assignment time. Combined with the matched non-HTTPX control, this supports client-side pool churn and Windows scheduling as major contributors; the exact division between those factors and all sources of Docker networking delay remains unquantified. No new production defect was established and no production code was changed.
- **Medium — DNS regression test portability:** with a legitimate numeric `DATABASE_HOST`, the slow/stalled-DNS tests patch `getaddrinfo` even though Psycopg intentionally skips DNS for IP literals. A host suite returned 18 passed/2 failed; three focused stalled-DNS repeats also failed with 80 healthy 200 responses and a successfully exited child. A preceding numeric-host run returned 19 passed/1 failed: process startup can satisfy the slow test's elapsed-time assertion without exercising DNS. With a resolvable `localhost` hostname, the full host suite passed 20 tests and the focused test passed three times. The tests remain unmodified and the numeric-host test weakness remains open.
- Current container suite passed 20 tests; isolated migrations, TLS hostname verification, shutdown, recovery, lint, formatting, strict mypy, frontend typecheck and lock checks passed as detailed in TEST_REPORT. A first harness attempt also failed because it attached published test ports only to an internal Docker network; this was corrected in the session harness and recorded.
- Verdict remains **FAIL**: the original HTTPX threshold still fails and DNS test portability is unresolved. The separate subprocess design approval is not F03 approval. Independent review and explicit owner approval remain pending; no commit, push, merge, or F04 work occurred.

## M01-F03 final corrective validation

- DNS test defect confirmed: Psycopg bypasses DNS for numeric IPs; the old injection could fail to run or accidentally pass from process startup latency. Tests now force a synthetic hostname and verify resolver entry, and test numeric IPs separately. No production code was changed in this validation.
- The owner authorized the non-HTTPX primary timing driver without changing 3750 ms, the three-second server guard, or 80-request concurrency. The repository-controlled harness passed all 20 Windows/Docker cold/warm cycles (1,600 requests, maximum 3071.75 ms); the historical and current HTTPX failures are retained in TEST_REPORT. HTTPX pool churn and scheduling are supported contributors, not a fully apportioned root cause.
- The same application engine and pool, single-flight mechanism, liveness independence, generic 503, resolver termination and TLS hostname verification were exercised. Tests showed recovery and no remaining children, active checks or checked-out connections in the simulated failures. The resolver uses private Psycopg internals; upgrades and custom NSS environments require revalidation.
- All six F03 acceptance scenarios passed with the authorized method; actual commands, timings and limitations are in TEST_REPORT and TRACEABILITY. This is implementation validation, not independent review or owner approval.
- **Closure/push verdict: FAIL.** F02-LOW-01 remains an unresolved security hardening issue, expressly deferred until before production; the current instruction prohibits commit or push while any security issue remains unresolved. It was not silently waived or expanded into this F03 task. No commit, push, merge or F04 work occurred.

## F02-LOW-01 correction during F03

- The previous closure block above is superseded for the existing local Compose configuration. The finding concerned missing explicit read-only root filesystems, capability dropping and no-new-privileges. These controls limit post-compromise modification and privilege escalation; no direct exploit was demonstrated. It was classified LOW; the available record does not state the severity rationale. The loopback-only, internal-DB, non-root development context reduces exposure but does not imply production exposure would be harmless.
- Compose now applies those restrictions to DB, backend and web. PostgreSQL's official root-starting entrypoint needs `CHOWN`, `DAC_OVERRIDE`, `SETGID` and `SETUID`; tested steady-state PID 1 for every service is non-root with zero effective capabilities. The database data volume and explicit ephemeral writable mounts remain available.
- The web development process originally failed on read-only `tsconfig.json` and `AGENTS.md` writes. Next's required TypeScript defaults were applied and automatic agent-file generation disabled; `.next` is a disposable writable cache. Initial failures and subsequent passing checks are recorded in TEST_REPORT. The container rebuilds that cache after recreation.
- Hardened Docker and Windows tests passed 21 each, and 20 primary timing cycles passed. Isolated volume recreation, migrations, outage/recovery, TLS hostname verification and PostgreSQL-stall shutdown also passed. No readiness implementation change was made. Existing named-volume existence was verified; no byte-for-byte data comparison was performed.
- The existing local finding is corrected, not a blanket production-security approval: production infrastructure is not defined and must verify its own controls, TLS, backups and secrets. F03 independent review and owner approval remain pending.

## Independent review of M01-F03 at `cea82b0b`

**Verdict: FAIL.** The six measured acceptance scenarios passed, but F03-MED-01 violates the approved readiness-scoped statement-timeout decision and the requirement to preserve normal database behavior. No application correction was made during review. Owner approval remains pending; do not begin F04.

### Findings

- **Medium — F03-MED-01: readiness timeout is applied to every application connection.** `apps/backend/src/core/database.py:75-84` passes `options="-c statement_timeout=3000"` unconditionally to the shared engine's connection creator. ADR-10 (`docs/architecture_decisions/ADR_REGISTER.md:17`) specifies a three-second statement timeout for readiness. Against isolated PostgreSQL, an ordinary connection outside `readiness_deadline()` reported `SHOW statement_timeout = 3s`, and `SELECT pg_sleep(3.2)` raised `QueryCanceled` after 3002.2 ms. Legitimate ordinary statements exceeding three seconds therefore fail. The normal-operation test at `apps/backend/tests/test_health.py:355-367` explicitly executes `SET LOCAL statement_timeout = 0`, so its success establishes that the Python driver deadline is scoped, not that default application behavior is unaffected. This timeout was introduced in initial F03 commit `e0bc294`, not by the latest resolver correction. Resolution requires owner authorization before changing code.
- **Low — F03-LOW-01: TLS security regressions are not repository-controlled.** The resolver preserves the original hostname (`apps/backend/src/core/resolver.py:78-92`) and the independent synthetic `verify-full` probe accepted the correct hostname over TLS and rejected an incorrect one. However, that probe is a session-only artifact, not a tracked regression; `apps/backend/tests/test_config_database.py:118-148` checks returned host/address values, not certificate verification. The versioned scripts do not run the TLS probe. A future upgrade could regress hostname verification without the committed suite detecting it.
- **Low — F03-LOW-02: stale status wording.** Before this review, `docs/handover/IMPLEMENTATION_STATUS.md:5` described the correction as being in the current worktree although it was already committed and the initial worktree was clean. This review corrects the documentation only.

No critical or high-severity issue was established in the reviewed scope. This is not a comprehensive penetration test or a production security certification.

### Six acceptance scenarios

| Requirement | Independent result | Evidence |
|---|---|---|
| TC-M01-F03-01 — live during database outage | PASS | Isolated DB stop and stalled-DNS tests: live 200. |
| TC-M01-F03-02 — healthy readiness | PASS | Isolated Compose and restored DB: ready 200. |
| TC-M01-F03-03 — generic unavailable response | PASS | Stopped DB, paused DB and DNS tests returned generic 503 without credentials. |
| TC-M01-F03-04 — three-second readiness timeout | PASS for authorized test method | 20 Windows/Docker cold/warm cycles, 80 requests each; zero over 3750 ms, maximum 3143.64 ms; server guard remains three seconds. Historical secondary HTTPX failures remain documented. |
| TC-M01-F03-05 — isolated empty baseline upgrade | PASS | Clean isolated DB reached baseline `0c7a2f6b1d4e` twice, with no business tables. |
| TC-M01-F03-06 — downgrade to base | PASS | Isolated downgrade completed with no revision rows or business tables. |

These six passes do not resolve F03-MED-01 or constitute F03 owner approval.

### Architecture and security assessment

- The application creates one SQLAlchemy engine with a five-slot pool and no overflow; session factory and readiness use that engine. Readiness is single-flight per process, not deployment-wide. Tested pool exhaustion, stalled queries and stalled resolver operations released resources and recovered. Liveness remained available.
- The HTTP guard and scoped Psycopg wait deadline are three seconds, but OS scheduling and process creation/termination have no universal hard real-time guarantee. Child termination and reaping were verified for simulated DNS stalls. Exceptions are converted to generic 503 responses, with unexpected errors logged by type rather than details in the tested paths.
- Resolver code relies on private Psycopg `_conninfo_attempts` and `_conninfo_utils`; the connection subclass also overrides private `_connect_attempt`. `uv.lock` pins the reviewed Psycopg version 3.3.11, but `pyproject.toml` permits `>=3.2,<4`: upgrades require explicit regression testing. Custom NSS environments outside the subprocess environment allowlist are unverified. Address ordering was checked against system resolution; the TLS probe tested hostname and `prefer-standby` fallback, not every possible multi-address/network failure.
- Local Compose checks verified read-only roots, no-new-privileges, expected capability restrictions and non-root PID 1 with zero effective capabilities. PostgreSQL retains four entrypoint capabilities in container configuration. Tests are excluded from the runtime image and copied into a separate test stage. These controls do not certify an undefined production deployment.
- Generic failure bodies and redacted unexpected-error logging were checked in tests. A local heuristic scan of the tracked F03 diff found no private-key headers or common GitHub, AWS and Slack token patterns. This limited pattern scan is not proof that all secrets or personal data are absent.
- The isolated migration database reached the empty baseline twice and downgraded to base without business tables. Migrations remain explicit. The pre-existing development PostgreSQL volume was not mounted, deleted or intentionally modified; its continued existence was inspected, not its contents compared.
- Independent results agree with the prior acceptance and regression claims for tested paths. They add F03-MED-01, which previous normal-operation evidence did not establish, and F03-LOW-01, a reproducibility gap. Complete commands, timing results, and HTTPX limitations are recorded in TEST_REPORT.
- The secondary HTTPX diagnostic independently reproduced the intermittent Windows problem: one of five cycles had 74 requests over 3750 ms, maximum 9882.45 ms, with pre-send maximum 8357.28 ms and matched server maximum 3002.18 ms. All five Docker HTTPX cycles passed the threshold. Prior HTTPX and client-pool evidence remains historical; pre-send includes client assignment and scheduling and does not isolate their individual costs.

## M01-F01 through F03 repository audit and correction

The preceding independent review's FAIL is historical and has not been erased. The corrective changes require a **new independent review and owner approval**. At the time of this audit no F04 functionality, commit, push or merge had been performed.

### Findings and dispositions

| ID / severity | Classification, cause and impact | Correction and evidence |
|---|---|---|
| F03-MED-01 / Medium | Confirmed defect: `apps/backend/src/core/database.py` previously supplied `statement_timeout=3000` to every connection, so ordinary queries over three seconds were cancelled, contrary to ADR-10's readiness scope. | Removed the connection option; `apps/backend/src/main.py:30-38` sets a transaction-local readiness timeout, preserving stricter configured settings. The long-query test at `apps/backend/tests/test_health.py:357` failed before and passed after the correction before/after successful and failed readiness with the same pooled backend PID. A separate test checks 0/2/5-second policies and rollback. Remaining limit: arbitrary OS scheduling is not hard real time. |
| F03-SEC-01 / Medium | Confirmed advisory: installed development-only pytest 8.4.2 matched PYSEC-2026-1845, concerning predictable UNIX pytest temporary directories and local denial of service or possible privilege escalation. No exploit was demonstrated. | `pyproject.toml:20` and `uv.lock` now resolve pytest 9.2.0. `pip-audit` initially exited 1, then reported no known vulnerabilities in the installed project environment; Windows and Docker backend suites passed. Advisory scans are snapshots, not proof of security. |
| F03-MED-02 / Medium | Confirmed code-path gap: `apps/backend/migrations/env.py:34` did not explicitly set the approved connection timeout and skipped engine disposal if connection or migration execution raised. A real hanging migration was not demonstrated. | The online engine now receives `connect_timeout=3` and is disposed in `finally`. `apps/backend/tests/test_config_database.py:181` checks both connection and migration exceptions; isolated upgrade/downgrade passed. Migration DNS resolution is not proven to have a universal hard deadline. |
| F03-LOW-01 / Low | Confirmed test coverage gap: TLS hostname checks existed only in session artifacts. | `scripts/f03_tls_validation.ps1:1` and `scripts/f03_tls_probe.py:1` exercise real synthetic TLS, correct/incorrect hostnames, inherited hostaddr and multi-address/standby fallback; exit 0. They are test-only and not in the runtime image. |
| F03-LOW-03 / Low | Confirmed resolver-output gap and potential risk: Psycopg's attempt planner returned an empty hostaddr for numeric `::1`; this could fall back to libpq host resolution outside the explicit child resolver. A real IPv6 connection succeeded, so no outage or DNS hang was demonstrated. | `apps/backend/src/core/resolver.py:88` explicitly preserves a numeric address when the planner returns none. The new IPv6 resolver test failed before and passed after; Windows and container suites passed. Other address and custom NSS cases still require revalidation. |
| F03-LOW-04 / Low | Confirmed test-infrastructure gap: `scripts/f03_acceptance.ps1:107` previously ignored Docker cleanup return codes, allowing a successful exit despite a cleanup failure. | Cleanup errors are now counted and return exit 1; the 20-cycle run completed with zero cleanup failures. Deliberate cleanup-failure fault injection was not performed. |
| F03-LOW-05 / Low | Confirmed test-quality gap: `apps/backend/tests/test_config_database.py:130` discarded the session-provider generator and used `Session.is_active`, which does not establish that generator cleanup closed an active transaction. | The test now retains and closes the provider and checks transaction cleanup and engine binding. The focused host test and Docker suite passed. |

### Readiness, security and compatibility assessment

- One SQLAlchemy engine/pool and one in-flight check per process remain. The three-second request guard and scoped driver deadline are unchanged. Tested caller cancellations, pool exhaustion, DNS and SQL stalls, recovery and shutdown did not accumulate checks or checkouts. Shutdown disposes the engine while a checked-out operation may still be completing; SQLAlchemy does not close checked-out connections on dispose. Tested operations subsequently completed, but no universal bound is established for OS process creation/termination, uninterruptible kernel operations or arbitrary blocking outside driver waits.
- The private Psycopg attempt planner, conninfo helper and connection override are exercised by numeric IPv4/IPv6, hostname, DNS-stall, TLS and multi-address tests. `uv.lock` pins the reviewed version; `pyproject.toml` permits later Psycopg 3.x releases. Public conninfo parsing alone does not provide equivalent bounded DNS plus inherited hostaddr, multi-address, TLS hostname and standby semantics. No safe drop-in replacement was established; replacing it would require reproducing and validating those semantics.
- The resolver allowlist includes dynamic-loader variables such as `LD_PRELOAD` and `LD_LIBRARY_PATH`. They can affect code loaded by the child and must not be sourced from untrusted input. Existing routes do not provide such input, and removing them without testing could break custom loader/NSS environments; no exploit was demonstrated. Deployment must control the environment and revalidate custom NSS behavior.
- Hardened local containers and isolated migrations passed; the persistent development volume was not mounted, deleted or modified. The local controls and limited dependency/secret scans are not a production security certification.

### Review coverage inventory

`git ls-files` enumerated all tracked files; `git ls-files --others --exclude-standard` initially reported no untracked source. Review covered the implemented backend source, migrations, tests, Dockerfiles and Compose; web scaffold source/configuration; project manifests and lockfiles; `.env.example`, ignore files and toolchain metadata; all tracked scripts and the new TLS scripts; README, source of truth, HLD, PRD, SOW, historical baseline, LLD, ADR register, threat model, planning and every handover document. Lockfiles were checked by their package managers and advisory scans rather than by manually auditing every dependency's source code.

Exclusions: ignored `.venv`, `node_modules`, generated caches and local `.env` contents; external dependency source and container base-image source; production infrastructure that does not yet exist; exhaustive history-wide personal-data detection; and unimplemented F04/later modules. The secrets scan was heuristic. These exclusions prevent a claim that the entire supply chain or repository is completely secure.

### Corrective validation verdict

**PASS — ready for independent review.** Current six F03 acceptance scenarios, the approved 1,600-request timing run, current Windows and Docker backend suites, isolated migrations, TLS and listed quality checks passed. The earlier DNS-recovery 503 during an overlapping-edit run remains unexplained, despite subsequent focused and complete passing runs; it is recorded as a limitation, not assigned an unproven cause. The acceptance cleanup-failure path was not fault-injected. The prior independent review was of the earlier commit, not approval of these changes. F03 owner approval remains pending.

The final commit-gate diff inspection and repeated Windows and Docker backend suites are recorded in TEST_REPORT. They do not replace independent review of the corrective changes.

### Audit working-tree handover (historical snapshot)

At the end of the audit, branch `feature/m01-f03` was at HEAD `cea82b0b021653409356f9f6404036ff901da5b9`; no commit, push or merge had occurred. Two new TLS scripts were staged; all other changes were unstaged. The pre-existing six review-document changes were preserved and integrated. No other untracked files remained.

- Runtime and migrations: `apps/backend/src/main.py`, `apps/backend/src/core/database.py`, `apps/backend/src/core/resolver.py`, `apps/backend/migrations/env.py`.
- Tests and scripts: `apps/backend/tests/test_health.py`, `apps/backend/tests/test_config_database.py`, `scripts/f03_acceptance.ps1`, `scripts/f03_tls_probe.py`, `scripts/f03_tls_validation.ps1`.
- Dependency advisory fix: `pyproject.toml`, `uv.lock`.
- Usage and handover: `README.md`, `docs/handover/API_INVENTORY.md`, `CODEBASE_MAP.md`, `IMPLEMENTATION_STATUS.md`, `KNOWN_ISSUES.md`, `PROJECT_CONTEXT.md`, `REQUIREMENTS_TRACEABILITY.md`, `REVIEW_REPORT.md`, `TEST_REPORT.md`, `planning/PROGRESS.md`, `planning/TRACEABILITY.md`.

## M01-F03 final engineering hardening review notes

Scope: open risks from the `7105ec7a` investigation only; no F04 work, merge or architecture redesign. The owner-approved resolver-subprocess design, shared engine/pool, single-flight check, 3 s deadline and 3750 ms acceptance threshold are unchanged. These notes are implementation evidence, not independent review or owner approval.

| Item | Classification | Evidence and action |
|---|---|---|
| Resolver child startup | Confirmed performance limitation (not a functional defect) | About 476 ms of child startup was Psycopg package import. `core/_resolver_child.py` now uses only `json`, `socket` and `sys`; `core/resolver.py` plans host/`PGHOSTADDR` attempts in-process and starts no child when no hostname needs DNS. Recovery check maximum fell from 2617.9 to 1646.2 ms on the Windows host. |
| Private Psycopg modules in resolver | Removed | `_conninfo_attempts`/`_conninfo_utils` are no longer imported by production code. A parity test compares the plan with Psycopg's own planner for hostnames, multiple hosts, failed hosts, local sockets and `PGHOSTADDR`; numeric IPv6 intentionally differs as before. |
| `_connect_attempt` and `wait` overrides | Retained; no public alternative | Public `connect_timeout` is per attempt, integer seconds with a 2 s minimum, and cannot bound a shared deadline or client I/O waits. Psycopg constrained to `>=3.3.11,<3.4`; behavioral tests fail when either override is removed. |
| `prefer-standby` duplicate expansion | Hypothesis rejected | Measured four attempts for two addresses: one expansion. |
| Windows `localhost` delay | Environment behavior, not a defect | Windows refuses loopback connections after about 2.04 s; Linux in under 2 ms. Bounded by deadline apportioning. |
| Starlette warning | Confirmed unsupported combination; resolved without new dependency | Starlette 1.11.2 requires `httpx2` for `TestClient` and supports `httpx<0.29` in `full`; httpx is 0.29.0. Tests use httpx's own `ASGITransport` plus the app lifespan; no suppression. |
| HTTPX diagnostic | Unchanged | Primary acceptance client retained; no production change for client scheduling. |

Remaining risks: Psycopg upgrades beyond 3.3 require the README validation; parent-side planning must stay aligned with libpq/Psycopg (parity test); custom NSS environments and OS-level hard real-time guarantees remain unverified; CPU starvation can still cause false 503s (not retested); the historical DNS failure cause remains unproven.

## M01-F03 owner-approved closure

- **Approved baseline:** `feature/m01-f03` at `78a17f96aaed091a27b414af2d0d51da9a72bfb0`, verified before closure.
- **Independent static review:** the owner confirmed on 28 December 2026 that independent code review was completed and supports proceeding. No reviewer identity or separate final-commit review artifact was available in this repository, so no unrecorded reviewer comments or additional review actions are asserted here.
- **Owner decision:** F03 is approved to close and proceed to F04, based on the independent review and available runtime validation evidence.
- **Runtime evidence boundary:** this closure session did not rerun the F03 acceptance scripts or backend suites. The latest recorded implementation results are six acceptance criteria passed, Windows and Docker backend suites each 49 passed with zero warnings, and 1,600 primary timing requests with zero over 3,750 ms (maximum 3,127.18 ms); detailed commands, contexts and limitations remain in TEST_REPORT.
- **Disposition:** historical FAIL findings below describe earlier revisions and remain for audit history; they are superseded by their documented corrections and this owner approval. Known technical and production-deployment risks remain open as listed in KNOWN_ISSUES.

## M01-F04 implementation handoff

F04 core implementation is commit `5240e386977a3d0722e42b0b9d76a34715144076`; its final targeted frontend/Docker hardening is pushed commit `cac74a1fb8e34d15bbab85805ddd68c27e0bcb76` on `feature/m01-f04`, from the owner-approved F03 merge baseline `ba280084567aa951adee8a6edd47693fe9241fa3`. FastAPI remains the single OpenAPI source; the checked-in OpenAPI document and TypeScript path types are deterministic generated outputs, and the web scaffold consumes a typed workspace API client. No business endpoint, table, migration or later-feature behavior was added.

The F04 validation recorded in TEST_REPORT and TRACEABILITY passed: two-pass generation was hash-identical; current and deliberately stale contract checks behaved as expected; the schema test passed; frontend strict typecheck passed; Windows and Docker backend suites each passed 50 tests; isolated Compose startup, web contract smoke, container hardening, migration and outage/recovery checks passed; and the unchanged primary F03 acceptance passed all 1,600 requests under 3,750 ms with zero failures or cleanup leaks.

The owner approved F04 closure on 28 December 2026 after independent source code review and reported runtime validation, for feature head `7035bd275a63f89462809e42f836cf6124e01ef5`. It was merged to synchronized `main` at `aa850a851663c86b8e97af0f7b474b1ef31d724d`. This status records the owner's confirmation; this implementation session did not perform a new independent review or rerun the previously reported F04 runtime suite. Residual F03 risks remain in KNOWN_ISSUES; F04 drift checks do not compare previous published API versions, and automatic CI validation is in F05.

### Targeted F04 frontend hardening

The independent source review correctly identified an unbounded, uncaught readiness request in the homepage. This could reject server rendering when the backend was unavailable or returned malformed JSON. The page now bounds its typed-client request to two seconds, validates the runtime success status and uses a generic unavailable label for all failure cases. Test output confirms homepage HTTP 200 for backend 200/503/500, stopped/refused/DNS endpoints, timeout, malformed JSON, unexpected JSON shape and invalid base URL; recovery renders `ok`, and the two-second timeout case completed at 2,027 ms. The response checks verify that loopback/DNS hostnames, stack/transport details and synthetic backend error text are absent.

Docker validation also exposed Next.js dev startup attempting to write `next-env.d.ts` under the read-only app root (`EROFS`), after which the homepage smoke timed out. The exact Next.js type setup writer was confirmed; the Dockerfile now redirects that generated path to the already writable `/tmp` tmpfs. The hardened isolated Compose rebuild/smoke passed with backend ready and homepage rendering `ok`, and the existing development volume remained present. This correction did not weaken container security. Production build, frontend typecheck, contract drift check, and the new production-server integration test passed. See the latest TEST_REPORT section for the failed initial attempt and successful reruns.

F04 closure is approved by the owner and merged to `main`; the historical implementation and test evidence above is retained. F05 begins from the verified merge baseline.

## M01-F05 owner approval and closure handoff

On 28 December 2026 the owner approved F05 for closure and merge, reporting that approval followed independent source review and the available hosted validation. The approved feature head is `feature/m01-f05` at `7ec23983b8af086de9f12727af74d3976f22fc05`. Latest [run 3](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52240033624) passed all jobs; earlier run 1 exposed the PostgreSQL host-port conflict with the stalled-socket test, corrected by loopback-only service binding, and run 2 passed on the code correction. The approval and review conclusion here are owner-reported; this record is not an independent review conducted by this task. URLs, actual outcomes, durations and the non-blocking Node.js 20 action warning are in TEST_REPORT and TRACEABILITY.

F05 was merged non-fast-forward to `main` as `e309402d7ea49536ff3c2a6426bacd7f19abb78a`; local and remote `main` were synchronized, and post-merge [run 5](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52241741481) passed all three jobs. Residual considerations remain: `uv audit` is a pinned preview command; TruffleHog candidates are not live-verified to avoid sending credentials to external services; no standalone frontend lint script exists; the pinned pnpm setup action emits a non-blocking Node.js 20 deprecation warning; and the repository's branch-protection state is not being changed or represented as a workflow result.

## M01-F06 foundation source review

Scope: final review of F01-F05 source, tests, configuration and handover requirements plus reproducibility from clean main baseline `ee16ca52d429ebb8fec44df143823e6605b270fb`. This is implementation validation, not an independent M01 review or approval.

Review result:

- F01 lockfiles, local toolchain configuration and ignored project environments align with the approved toolchain baseline.
- F02 Compose retains PostgreSQL 17.12 in a named volume, no DB host port, loopback-only app ports, separate internal DB network and the previously validated container restrictions.
- F03 continues to use validated settings, a shared SQLAlchemy engine/session factory, an explicit empty Alembic baseline, database-independent liveness, bounded readiness and generic errors. The documented Psycopg 3.3 private hooks and resolver OS/NSS scheduling limits remain open risks, not newly discovered defects.
- F04 FastAPI remains the contract source; TypeScript is generated from checked-in OpenAPI and the homepage uses the shared typed client with bounded timeout and safe fallback. No contract drift or frontend resilience defect was found.
- F05 uses least-privilege permissions, immutable action pins, isolated DB credentials, lockfile-based checks and a non-verifying secret scan. Node runtime warning, unknown branch protection and scanner limitations remain documented.
- No confirmed in-scope application-code defect was found. A confirmed README discrepancy was fixed: migration commands previously forced `.env.example`, potentially mismatching an existing database initialized with `.env`; the instructions now use the active Compose project/configuration. Explicit locked clean-checkout installation commands were also added.

Fresh-clone, Windows/Docker, frontend, migration, contract, audit and hosted CI evidence is in TEST_REPORT and the acceptance-level matrix in REQUIREMENTS_TRACEABILITY. F06 introduces no future product feature, business table, provider, service or architecture change. The documentation and evidence update commits were pushed on `feature/m01-f06`; hosted [runs 7](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244243334) and [8](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52244645332) passed all jobs. M01 remains pending independent review and owner closure approval.

### M01-F06 owner approval

On 28 December 2026 the owner approved F06 closure, reporting independent repository review, handover review and successful hosted CI. Approved feature head: `3f497ff7a0644b863445e6a1e8f39ca95eb70a95`; [run 9](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52245088015) passed all jobs on that commit. This records the owner's review statement, not an independent review conducted by this task. F06 was merged as `22c48ec4d60e87a321c7986331f78b994b951199`; post-merge [run 11](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52247115686) passed. This merge commit is the approved M01 baseline.

## M02-F01 implementation handoff — historical, not an independent review

F01 is implemented on `feature/m02-f01` from approved M01 baseline `0fddc424266e66f198b344ef519c6bca161670c0`. This section records implementation evidence and outstanding acceptance coverage only; it is not an independent review, security certification, owner approval, or closure verdict.

### Confirmed implementation and local validation

- Added Authlib OIDC Authorization Code + PKCE, local Keycloak 26.8.4 and Mailpit 1.35.1, verified-email registration, issuer+subject identity mapping, PostgreSQL opaque sessions, CSRF/logout, rate limiting, OpenAPI/client updates and a minimal auth UI.
- Added Alembic revision `bc68508495e5` for five identity/session/security tables; no profile/business schema or automatic migration-on-startup.
- Upgraded direct `cryptography` constraint to `>=50,<51` (locked 50.0.2) after the prior locked version reported seven advisories. Repeat `uv audit` found no known vulnerabilities.
- Backend suite: 68 passed; Ruff, formatting, Mypy, lock check, migration upgrade-twice/downgrade, API generation/drift, frontend typecheck/build/readiness and pnpm audit passed. See TEST_REPORT for commands/results and evidence boundaries.
- Real local synthetic browser/provider registration, Mailpit verification, login, `/me`, logout and old-session rejection were observed. Compose runtime inspection confirmed local-only published ports, hardened container settings, isolated Keycloak database and a separate test volume; the existing development volume was not removed.
- Initial hosted run 52263001458 passed backend/frontend jobs but the secret scanner flagged the credential-free Keycloak JDBC URL. Compose now uses the pinned provider's supported split DB settings; the isolated Keycloak service restarted successfully and discovery returned HTTP 200. Corrected hosted [run 52263746062](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52263746062) passed all three jobs, including 68 backend tests and dependency/secret scans.

### Outstanding review items

- **Medium — protocol acceptance coverage:** tests cover browser-bound/single-use transactions, generic invalid-state rejection, invalid issuer and malformed required identity claims, but the complete negative matrix for audience, signature, time claims and signing algorithms has not been run.
- **Medium — outage and recovery evidence:** PostgreSQL outage/recovery is recorded; explicit callback-time Keycloak outage/failure and recovery are not fully verified. A cached-metadata start request redirected while Keycloak was stopped, so it is not evidence of provider failure handling.
- **Medium — acceptance completeness:** full unverified-user authorization behavior, exhaustive UI interaction/session-expiry states and clean-clone reproduction remain open or partial in TRACEABILITY. Hosted CI and dependency/secret scans passed in run 52263746062; this does not replace independent review.
- **Low — Keycloak registration UI:** the pinned provider's registration page emitted an `addEventListener` null browser-console error and displayed no password field during the successful synthetic registration/verification flow. Password setup used Keycloak's provider-managed recovery flow; the console error remains unexplained.

No confirmed exploitable vulnerability is asserted by this implementation handoff. The prior Python dependency advisory finding was corrected before the final local suite. Independent review and owner closure approval remain required before any later M02 feature starts.

## M02-F01 bounded hardening handoff — implementation evidence only

The authorized hardening pass added focused callback-validation, session-boundary, verified-principal and provider-outage tests and updated generated contracts. The full backend suite now reports **91 passed, 3 opt-in provider tests skipped**; the three real-Keycloak outage/recovery tests were separately executed with the local provider stopped/restarted. Ruff, formatting, Mypy, API generation/drift, frontend typecheck/build/readiness, Python and pnpm audits passed. Detailed commands and measurements are in TEST_REPORT; criterion status is in TRACEABILITY.

Key evidence completed:

- Synthetic locally generated RSA tokens exercised Authlib callback validation for the requested issuer/audience, key/signature, time, nonce, algorithm, PKCE, redirect URI and replay failures. The tests use generated keys, not real Keycloak-signed tokens.
- A real stopped local Keycloak produced generic callback HTTP 503; the warmed-metadata start still returned a provider redirect (expected; it performs no token exchange or session creation). Token-exchange and JWKS stopped-provider tests completed in 37.9 ms and 18.4 ms; restart recovery was observed.
- The unverified-principal guard was exercised on a test-only route; session exact-boundary, renewal/cap and rotation tests passed. Rate-limit boundary tests and a live synthetic Keycloak five-failure lockout test passed.
- Captured logs over real synthetic login/failure/logout showed no tested credential/token/session secret leakage; browser local/session storage contained no tokens after login. A migration sentinel row survived the explicit F01 migration in the isolated test DB.
- Keycloak 26.8.4's password-less email-first registration display is upstream template behavior. README now explains email verification followed by **Continue login process** and provider **Update password** as the supported initial-password route.

Clean-clone README setup and stale-generated-output negative controls are now complete at `67d6c3974b9f80fc2e39a03229e76763f3a9e822`; the first clone attempt exposed a **Medium operational data-isolation risk**: Compose's fixed project name could reuse an existing database volume. README now documents a unique project name for isolated clones, and the retry verified a separate volume. No migration ran on the first attempt and the existing volume remains present. Hosted [run 23](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52333228614) passed all jobs on hardening commit `a055590c9527d17b8e22db755d8a52139ac27624`. Remaining evidence is exhaustive browser interaction for session expiration and all UI failure/unavailable states. No confirmed exploitable vulnerability was established by this bounded validation; the provider UI issue is a low-severity usability defect with a documented workaround. This section is not an independent review, security certification, F01 closure verdict, or owner approval. Do not start F02 until the independent review and explicit owner approval gates are satisfied.

## M02-F01 review-finding fixes — implementation evidence only

The three requested fixes update the isolated hardening harness, replace expected OIDC browser JSON failures with fixed-code redirects, and send the deleting session cookie on 401. The harness completed in its own Compose project; tests retained the no-user/no-session assertions. Production-browser checks observed all three fixed messages and a retry action. Detailed commands and limitations are in TEST_REPORT and KNOWN_ISSUES. This is not a new independent review or owner approval.

## M02-F01 owner approval and merge

On 29 December 2026 the owner approved merging F01 head `71886c3532d113a9f0ad4186304e92fab31d0a0c`; its non-fast-forward merge is `24dc83472d74d39ca608426d9d58d08b4baacca0`. The code review was AI-assisted and did not rerun the test suite. No human independent review or production certification is claimed. The later CI runs executed their own checks separately from that review.

Merge [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed its history scan on the previously identified credential-free JDBC value in `7a57466fe8da40cf4d33b92b372505328a2ed362`. The owner approved a range-selection fix, not an exclusion or result filter. Fix commit `75c515679d742db6644d56a4872f6160010df1d0` passed branch [run 28](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471404754); fix merge `0bf30580f87d3293a5eb083b7164d242ea068363` passed main [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908). A full-history scan will still report the historical finding. See TEST_REPORT for the exact local checks.

The approval does not upgrade partial acceptance criteria or resolve browser session-expiry coverage, the unknown pre-clone development-volume state, the Keycloak registration quirk or production decisions. No M02-F02 work is authorized by this record.
