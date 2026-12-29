# Architecture Decisions

- Modular monolith.
- uv-managed Python 3.13.
- pnpm workspaces with pinned pnpm 12.31.0.
- Node.js 24.19.0.
- PostgreSQL 17.12 Alpine, pinned by official image manifest digest for M01-F02.
- PostgreSQL is internal to the backend network, unexposed to the host, and persists through a named volume.
- Backend and web ports bind to loopback only.
- FastAPI owns OpenAPI schemas; `openapi-typescript` generates client types, and `openapi-fetch` provides the reusable typed client in `packages/api-client/`. Generated files are checked for drift. These tooling choices add no AI-provider dependency and do not alter the approved service architecture.
- Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform deferred.

## F06 verification note

F06 reviewed and validated the existing decisions without changing them; no new architecture decision or runtime dependency was introduced. Current checks used the isolated clean-clone baseline recorded in TEST_REPORT. Production hosting/database design and provider integrations remain outside the approved M01 scope.

## M02 identity decision and implementation

[ADR-11](../architecture_decisions/ADR-11-IDENTITY.md) is owner-approved for M02-F01 implementation only: OIDC Authorization Code + PKCE (`S256`), local Keycloak through Compose, self-registration with verified-email gating, provider-managed credentials/recovery, immutable `(issuer, subject)` mapping, and opaque PostgreSQL application sessions with 30-minute idle and 12-hour absolute limits. App logout revokes the local session; Keycloak SSO logout is separate. Standard-user MFA is optional; require MFA before adding privileged application roles.

The owner-approved F01 implementation, merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`, uses Authlib 1.10.0 for OIDC, `cryptography` 50.0.2 for Fernet-protected transient OIDC state, and `httpx2` 2.18.2 for asynchronous provider HTTP, alongside the existing SQLAlchemy/Alembic stack. These are locked project dependencies, not services. Keycloak data is logically isolated in a dedicated database/role on the local PostgreSQL service; the existing application volume was not removed, but its pre-clone state is unverified. F01 excludes profile CRUD/tables, paid services, cloud deployment, and production-provider selection. Local email testing uses Mailpit. Production provider, region, retention, backups, availability, profile/evidence policy, and privileged-role design remain open. The AI-assisted review did not rerun the test suite and was not a human independent review; approval is not production readiness. See `planning/TRACEABILITY.md` for evidence and pending criteria.
