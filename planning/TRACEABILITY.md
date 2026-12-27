# Requirements traceability
Product requirement tests below remain pending; executed M01 foundation tests are recorded separately.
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
Independent review of `cea82b0b021653409356f9f6404036ff901da5b9` reran all six scenarios successfully. Overall review is **FAIL** due to F03-MED-01: the shared engine applies the readiness statement timeout to ordinary queries; see `docs/handover/REVIEW_REPORT.md`. These scenario passes do not constitute owner approval.

Corrective validation supersedes that defect status, not the historical review: readiness-only transaction-local timeout, stricter-policy preservation and long ordinary queries passed; all 20 approved timing cycles passed, and isolated upgrade/downgrade and outage/recovery passed. See the latest TEST_REPORT for actual results. New independent review and owner approval remain pending.

The final commit-gate regression repeated both Windows and Docker backend suites: 35 passed on each, including stalled DNS and recovery; see TEST_REPORT for commands, warnings and limitations.

| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-01 | Liveness is independent of PostgreSQL | Current stopped-DB and simulated stalled-DNS probes returned live 200 | Passed |
| TC-M01-F03-02 | Ready succeeds when PostgreSQL accepts `SELECT 1` | Current Compose, DNS restore and repeated DB outage tests returned ready 200 | Passed |
| TC-M01-F03-03 | Ready fails safely when PostgreSQL is unavailable | Current backend suites and Compose tests returned generic 503 for stopped DB, DNS failure and stalled checks | Passed for tested failures |
| TC-M01-F03-04 | Readiness uses an end-to-end three-second timeout | Owner-authorized primary driver: 20 cold/warm Windows/Docker cycles, 80 requests each, zero over 3750 ms; max 3071.75 ms. Current secondary Windows HTTPX exceeded 3750 ms in 3/5 cycles; historical failures retained in TEST_REPORT. | Passed using authorized primary method; diagnostic limitation remains |
| TC-M01-F03-05 | Empty baseline upgrades on a clean isolated database | Current isolated DB upgraded twice to revision `0c7a2f6b1d4e`; zero business tables; synthetic special-character password | Passed |
| TC-M01-F03-06 | Explicit downgrade reaches base with no business tables | Current isolated DB downgrade/upgrade/downgrade succeeded; Alembic version rows zero and no business tables after both downgrades | Passed |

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
