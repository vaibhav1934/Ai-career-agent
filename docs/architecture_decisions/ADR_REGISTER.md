# ADR register and decision status
| ID | Decision | Rationale / alternative | Validation |
|---|---|---|---|
| ADR-01 | Modular monolith | Simpler operations than microservices | Enforce module boundaries |
| ADR-02 | OpenAPI generated client | Avoid duplicate schemas | Generation and drift check |
| ADR-03 | PostgreSQL + Alembic | Durable relational state | Fresh DB migration test |
| ADR-04 | Local browser and vault | Keep portal secrets local | Mock form and OS prototype |
| ADR-05 | Exact-version approval | Prevent unapproved sends | Edit/revoke/race tests |
| ADR-06 | Defer queues/RAG until needed | Reduce initial complexity | Revisit at feature design |
| ADR-07 | Identity/hosting/data retention | Undecided | Owner approval before affected feature |
| ADR-11 | Owner-approved OIDC identity boundary, local Keycloak for development, and server-side application sessions | Keep provider credentials outside the career-agent domain and preserve provider portability; compare in-app auth, self-hosted and managed IdPs | Approved for M02-F01 only; production provider/deployment and profile/privacy policy remain open; see [ADR-11](./ADR-11-IDENTITY.md) |

Record context, alternatives, consequences, status and approval for each ADR.

## ADR-10 — M01-F03 database and health foundation
Status: approved for M01-F03 implementation.

- Integrate FastAPI with PostgreSQL using SQLAlchemy and an explicit Alembic baseline.
- Validate required database settings; set a fixed three-second connection timeout and three-second statement timeout for readiness.
- Keep migrations explicit and prohibit automatic schema changes during application startup.
- Return generic readiness failures; never expose database credentials or exception details.
- Preserve the F02 named volume and isolate migration tests in separate databases.
- Enforce a three-second end-to-end readiness guard, SQLAlchemy pool timeout, PostgreSQL connection timeout and statement timeout.
- Use SecretStr for database passwords and SQLAlchemy URL objects for password-safe Alembic/Alembic URL handling.

Consequences: application startup remains independent of schema migration, while readiness accurately reports database connectivity and F03 introduces no business schema.

## ADR-08 — M01 toolchain and environment isolation
Status: approved for M01-F01 implementation.

- Use uv-managed Python 3.13.15 and a project `.venv`; do not modify global Python.
- Use Node.js 24.19.0 and a pinned pnpm release through project tooling; do not install pnpm globally.
- Use `uv.lock` and `pnpm-lock.yaml`.
- Use project-specific environment variables.
- Use containerized PostgreSQL and future infrastructure services.
- Defer Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform.

Consequences: setup is repeatable but Docker and the exact package lock are still environment-dependent. Validation requires actual installed and resolved tool evidence.

## ADR-09 — F02 local Compose topology
Status: approved for M01-F02.

- Pin the official `postgres:17.12-alpine` multi-platform image using manifest digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`.
- Pin the Python, Node.js and uv runtime base images by verified multi-platform manifest digests in the Dockerfiles.
- Persist database files in a Compose named volume mounted at `/var/lib/postgresql/data`.
- Keep PostgreSQL on an internal database network shared only with the backend. Publish no PostgreSQL host port.
- Bind backend and web development ports to `127.0.0.1`.
- Start the backend only after PostgreSQL reports healthy; start the web process after backend start.
- Keep F02 application scaffolds minimal. F03 adds service health endpoints, database session wiring and migrations.

The pin was checked against the official Docker Hub tag metadata and Docker's manifest index. Compose health is not a substitute for application readiness; no backend health claim is made in F02.

## ADR-11 — M02 identity, sessions, and candidate ownership

Status: owner-approved for M02-F01 implementation only.

The approved design uses OIDC Authorization Code + PKCE (`S256`), local Keycloak with self-registration and verified-email gating, provider-managed credentials/recovery, immutable `(issuer, subject)` mapping, and opaque PostgreSQL application sessions with 30-minute idle and 12-hour absolute limits. Application logout revokes the local session; provider SSO logout is separate. Standard-user MFA is optional; require MFA before introducing privileged application roles. Keycloak data uses a dedicated database/role; local email tests use Mailpit. No candidate profile tables/features, paid services, cloud deployment, or production-provider choice are included in F01. Production provider, region, retention, backups, profile/evidence policies, and production availability remain open. See [ADR-11](./ADR-11-IDENTITY.md) and [M02 LLD](../lld/M02_IDENTITY_PROFILE.md).
