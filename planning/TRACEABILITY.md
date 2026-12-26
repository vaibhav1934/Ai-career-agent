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
