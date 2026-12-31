# Database Schema

## M04-F02 private match snapshots — implementation under review

Explicit revision `3a1cbe40f264` follows `c13d7b092efa`; application startup does not run it. `job_match_run` references the owner's profile through `(profile_id, owner_user_id)` and records rubric v1, filters, a profile fingerprint, count, creation time and a database-checked 24-hour expiry. `job_match_item` references `(run_id, owner_user_id)` and the canonical job with restricted foreign keys; run/job and run/rank are unique. Rank, status, eligibility, count, fingerprint and JSONB object/size bounds are checked in PostgreSQL. The application additionally validates structured summaries against an allowlist of requirement codes, categories, counts and UUIDs before storage; no raw profile or job text is stored in summaries.

Profile mutations invalidate that owner's snapshots within the same transaction. Reads enforce expiry, and an operator can call `job_matches.service.cleanup_expired(session, batch_size=...)` in a committed transaction for batches of 1–500; cleanup is not automatic. Match transactions set a three-second per-statement database timeout while preserving a stricter existing timeout. Downgrade drops only the two snapshot tables. M04 acceptance and independent review remain pending; consult [TEST_REPORT](TEST_REPORT.md) for verified evidence.

## M03-F02 ingestion state — merged

Explicit revision `c13d7b092efa` follows `4d7b8e3f012a`. It adds nullable `job_source.organization` and `last_request_at`, requires nonblank organization for enabled sources, and adds nonnegative `job_source_observation.consecutive_misses` with default zero. Existing enabled sources are disabled during upgrade under the owner's explicit direction; rows and other fields are preserved and no organization is invented. Supply an approved organization and re-enable deliberately. Downgrade removes only F02 fields/checks and does not restore enabled states or removed F02 values.

Ingestion uses session advisory locks and short transactions, with a durable 60-second reservation. Reconciliation is atomic only for a complete validated snapshot. The isolated migration round trip retained synthetic M02 and M03-F01 rows; see [TEST_REPORT](TEST_REPORT.md). A lost connection during commit can leave the outcome unknown and must be investigated before retrying.

## M03-F01 catalog — historical implementation checkpoint

Revision `4d7b8e3f012a` follows `f03a24c1b895` and adds shared `job_source`, `canonical_job`, and `job_source_observation` tables. Sources have an approved/enabled permission boundary, a fixed provider/host and unique provider/board token. Observations have restricted FKs, unique `(source_id, external_id)` and canonical-job IDs, bounded freshness/status checks and source/status and freshness indexes. No candidate identifier or private profile is stored in these tables.

Fixture batches are validated before a per-source row lock and atomic transaction; repeat runs retain first-seen and do not duplicate jobs. Invalid navigation URLs become null and are counted. There is no live ingestion or staleness reconciliation in F01. Downgrading this revision **deletes catalog data**, but drops only the three catalog tables; M02 is preserved. Migrations remain explicit.

The historical isolated tmpfs migration exercise upgraded twice, tested migrated constraints, preserved nine M02 tables and a synthetic profile sentinel across downgrade and re-upgrade, and found zero non-Alembic tables after downgrade to base. F01 was merged. See [TEST_REPORT](TEST_REPORT.md) for historical and fresh F04 evidence.

PostgreSQL 17.12 runs in Docker Compose with the existing named `postgres_data` volume mounted at `/var/lib/postgresql/data`; the database port is not published to the host. F01 preserves the application database and provisions a separate Keycloak database and role within the PostgreSQL service. The logical databases and roles are isolated; they share the local PostgreSQL container and volume.

## Application migrations

Alembic revision `0c7a2f6b1d4e` is the empty M01 baseline. M02-F01 adds explicit revision `bc68508495e5` (`apps/backend/migrations/versions/bc68508495e5_m02_f01_identity_sessions.py`). Startup does not execute migrations. The migration was exercised on an isolated `m02_f01_pytest` database with `upgrade head` twice, `downgrade base`, and a post-downgrade check that found zero non-Alembic tables. The persistent `ai-career-agent_postgres_data` volume was not used or removed.

F01 creates only these tables:

| Table | Purpose and constraints |
|---|---|
| `app_user` | Local UUID principal, mutable email, email-verification state and active/disabled lifecycle. No unique email constraint. |
| `external_identity` | Foreign key to local user; unique `(issuer, subject)` is the permanent identity key. Indexed by user. |
| `app_session` | Foreign key to user; unique 32-byte SHA-256 session digest and 32-byte CSRF digest; idle/absolute expiry, revocation timestamps and expiry/user indexes. |
| `oidc_login_transaction` | One-use state and browser-binding digests, encrypted Authlib transaction state (including PKCE verifier/nonce), safe return path, expiry index. |
| `auth_rate_limit_window` | HMAC-derived key digest, window count and expiry; no raw client IP is persisted. |

F01 introduces no password, access token, refresh token, ID token, candidate profile, fact, evidence, job or application table. Session idle timeout is 30 minutes and absolute lifetime is 12 hours. The Keycloak database is managed separately by the Compose bootstrap script and is not an application Alembic schema.

The pytest schema fixture uses the isolated F01 test database and drops its test tables after each fixture. The default development volume must not be used for migration or test lifecycle checks.

## M02-F02 structural ownership migration

Revision `a60f2f13d7c9` (`apps/backend/migrations/versions/a60f2f13d7c9_m02_f02_ownership_constraints.py`) follows F01 revision `bc68508495e5`. It adds the following structural-only tables; no profile/fact/evidence content fields or APIs are included.

| Table | Structural columns and constraints |
|---|---|
| `candidate_profile` | UUID `id` primary key; `owner_user_id` restricted FK to `app_user`; `created_at`; unique `owner_user_id` and `(id, owner_user_id)`. |
| `candidate_fact` | UUID `id` primary key; `profile_id`, `owner_user_id`, `created_at`; unique `(id, owner_user_id)`; composite restricted FK `(profile_id, owner_user_id)` to `candidate_profile`; index `(owner_user_id, profile_id)`. |
| `evidence_record` | UUID `id` primary key; `profile_id`, `owner_user_id`, `created_at`; unique `(id, owner_user_id)`; composite restricted FK `(profile_id, owner_user_id)` to `candidate_profile`; index `(owner_user_id, profile_id)`. |
| `fact_evidence` | Composite primary key `(fact_id, evidence_id)`; `owner_user_id`, `created_at`; composite restricted FKs to fact and evidence with the same owner. |

The migration leaves the F01 `(issuer, subject)` unique constraint intact and downgrades only these four tables. Gate B applied the migration twice to an isolated tmpfs PostgreSQL database; the migrated-schema PostgreSQL tests verified duplicate identity/profile-owner rejection and cross-owner composite-FK rejection before a successful downgrade. The existing and backup volumes were not accessed.

## M02-F03A profile extension

Revision `f03a24c1b895` follows `a60f2f13d7c9`. It adds bounded, nullable profile fields and timestamps; required allowlisted fact type, label and provenance, nullable detail, explicit confirmation state/timestamp; and required allowlisted evidence type/title with nullable summary/HTTPS metadata reference. The F02 owner and composite-key constraints remain in place. `requires_visa_sponsorship = NULL` means unknown. Candidate confirmation does not assert independent evidence sufficiency.

Before adding required fields, the migration locks the profile, fact and evidence tables and aborts if either fact or evidence has structural rows; it does not invent data. Existing empty structural profiles remain valid. Downgrade to `a60f2f13d7c9` removes the F03A columns and their contents, checks and indexes, preserving the F02 tables. Migrations remain explicit and require a separately authorized, isolated database.
