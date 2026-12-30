# Database Schema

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
