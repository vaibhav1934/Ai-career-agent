# Requirements traceability
All pending; test IDs are proposed, not executed.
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
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-01 | Liveness is independent of PostgreSQL | Unit test and container DB-stop probe: live returned `{"status":"ok"}` | Passed |
| TC-M01-F03-02 | Ready succeeds when PostgreSQL accepts `SELECT 1` | Container readiness probe returned HTTP 200 `{"status":"ok"}` | Passed |
| TC-M01-F03-03 | Ready fails safely when PostgreSQL is unavailable | Container DB-stop probe returned HTTP 503 `{"status":"unavailable"}` | Passed |
| TC-M01-F03-04 | Readiness uses an end-to-end three-second timeout | SQLAlchemy pool timeout and connect/statement timeouts are set to 3 seconds; DB-down 3053 ms, unreachable-host 3008.5 ms, same-engine pool 3006.1-3016.9 ms | Passed |
| TC-M01-F03-05 | Empty baseline upgrades on a clean isolated database | Isolated DB upgraded to revision `0c7a2f6b1d4e`; no business tables existed | Passed |
| TC-M01-F03-06 | Explicit downgrade reaches base with no business tables | Isolated DB downgraded to base; Alembic version count was 0 | Passed |

## M01-F03 corrective pool validation
| Test ID | Acceptance | Evidence | Status |
|---|---|---|---|
| TC-M01-F03-POOL-01 | `/health/ready` uses the running application's exhausted engine pool | Docker temp-container test held all five `main.engine` PostgreSQL connections, invoked live and ready through `TestClient`, measured 503 recovery and repeated twice | Passed |
| TC-M01-F03-POOL-02 | Ready remains bounded under exhaustion and live remains 200 | Cycles measured 3016.9 ms and 3006.1 ms for 503; live returned 200 in both cycles | Passed |
| TC-M01-F03-POOL-03 | Pool exhaustion has no leak after timed-out checks | Each held connection closed; `pool.checkedout()` returned 0; ready recovered 200 in both cycles | Passed |
