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

No password, access token, refresh token, ID token, candidate profile, fact, evidence, job or application table is introduced. Session idle timeout is 30 minutes and absolute lifetime is 12 hours. The Keycloak database is managed separately by the Compose bootstrap script and is not an application Alembic schema.

The pytest schema fixture uses the isolated F01 test database and drops its test tables after each fixture. The default development volume must not be used for migration or test lifecycle checks.
