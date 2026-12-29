# ADR-11 — Identity, sessions, and candidate ownership

**Status:** M02-F01 owner-approved and merged to `main`; production decisions remain open
**Scope:** Identity architecture for M02. Approval authorizes only the M02-F01 implementation scope and does not approve production deployment, profile features, or M02 closure.

Local implementation and test evidence is tracked in [`planning/TRACEABILITY.md`](../../planning/TRACEABILITY.md) and [`docs/handover/TEST_REPORT.md`](../handover/TEST_REPORT.md). No production identity-provider, hosting, retention, backup, or privileged-role decision is made by this implementation.

The owner approved merging F01 at `71886c3532d113a9f0ad4186304e92fab31d0a0c`; the merge is `24dc83472d74d39ca608426d9d58d08b4baacca0`. The code review was AI-assisted and did not rerun the test suite; it was not a human independent review. Partial acceptance criteria and production gates remain open.

## Context

The approved product baseline requires a free, owner-funded multi-user service with isolated private data (R01). The PRD describes account creation and candidate confirmation of profile facts. M01 provides a FastAPI modular monolith, Next.js/TypeScript, PostgreSQL, explicit Alembic migrations, Docker Compose, OpenAPI-generated TypeScript contracts, and no business tables.

The owner approved the identity decisions below for M02-F01. The operating budget, production identity provider, hosting region, retention period, backup obligations, and production availability target remain open in `docs/SOURCE_OF_TRUTH.md`. This ADR does not change the product requirements or approve profile CRUD.

## Decision

1. Use OpenID Connect Authorization Code Flow with PKCE (`S256`) through a replaceable, standards-based identity-provider boundary.
2. Run a pinned Keycloak release locally through Docker Compose. Production provider selection remains open. Enable self-registration and require email verification before granting full application access; use a local SMTP sink for development email tests.
3. Delegate password storage, authentication, verification, and password recovery to Keycloak. The application stores no passwords and implements no parallel recovery flow.
4. Map identities by the exact immutable `(issuer, subject)` pair. Email is mutable profile/display data only; never use it as an identity key or automatically link accounts by matching email.
5. Keep application users and opaque server-side application sessions in PostgreSQL. Store only a cryptographically random session identifier's SHA-256 digest. Use `HttpOnly`, `SameSite=Lax`, and `Secure` in production cookies. Enforce a 30-minute idle timeout and 12-hour absolute lifetime, rotate on successful authentication/reauthentication, and revoke on logout. The application does not persist OIDC tokens. Identity-provider SSO logout is separate and is not implied by application logout.
6. Require CSRF protection for state-changing requests, validate Origin, bind one-time OIDC transactions to the initiating browser, use exact redirect URIs/origins, and keep provider calls bounded. Standard application users may opt into MFA; require MFA before introducing privileged application accounts/roles.
7. Keep Keycloak's data logically isolated in a dedicated database and database role on the local PostgreSQL service. Preserve the existing application database and named volume. Do not add candidate-profile tables or profile operations in F01. Future document storage remains independent.
8. Retain Docker Compose local development, no paid services, no cloud deployment, and the existing AI model/provider independence.

OIDC/provider-specific details stay behind the identity adapter. The application authorizes against a local user ID derived only from a successfully validated identity and server-side session. Do not expose access, refresh, or ID tokens to browser JavaScript or retain them for later provider API calls. Local Keycloak is a development identity service, not a production-provider commitment.

## Alternatives

| Option | Security | Effort / operations | Cost and scale | Cloud readiness | Independence / local development | Assessment |
|---|---|---|---|---|---|---|
| In-app passwords with FastAPI/PostgreSQL | The application owns password hashing, credential abuse, reset, verification, session security, CSRF, and incident response. A defect directly exposes credentials. | Lowest infrastructure footprint, but highest application security responsibility; ongoing maintenance is required. | No identity subscription; application/DB/email operating costs remain. Scale is bounded by the application's own design. | Can scale with the app and PostgreSQL, but auth operations/security remain app-owned. | No provider lock-in and straightforward local operation; not protocol interoperability by itself. | Not recommended unless the owner explicitly accepts this security and maintenance burden. |
| Self-hosted identity provider (Keycloak) over OIDC | Mature provider handles credentials and protocol endpoints; the application must still validate OIDC correctly, protect its own sessions, and enforce ownership. | More initial integration and operational work: patching, backups, monitoring, upgrades, availability, and incident response for another service. | Keycloak source is Apache License 2.0; license price is $0. Compute, database, storage, network, backup, and operator time are not free. | Can be containerized/self-hosted or moved to cloud infrastructure; production high availability and backups add cost and operations. | Strong protocol portability; PostgreSQL is supported. Containerized local use is practical; self-hosting shifts rather than removes operations. | Selected for local development only; production provider remains open. |
| Managed identity service | Provider operates credential and protocol infrastructure; application still owns authorization and tenant isolation. Data handling, provider controls, and configuration need review. | Fastest operational path; provider-specific setup, limits, and support model still need maintenance. | Free tiers and paid tiers vary by provider, geography, feature, and usage. Must not assume a free tier will meet MVP needs or remain available. | Provider-managed scaling; region, resilience, data-processing, and service limits must be validated. | Local development usually needs provider credentials or a mock/local provider. OIDC can reduce, but not eliminate, lock-in. | Not selected: paid service and data residency/vendor terms require explicit owner approval. |
| Standards-based OIDC integration | A protocol, not an identity service. Correct issuer, audience, signature, nonce, state, redirect, TLS, and key-rotation validation are required. | Adds a replaceable provider boundary; operations depend on selected provider. | Protocol itself has no license fee; provider and infrastructure costs vary. | Supports provider substitution between local and cloud-compatible OIDC deployments. | Highest interoperability and supports local Keycloak plus a future compatible provider. | Selected integration boundary; production provider remains open. |

### Public cost snapshots

Official pricing pages checked 28 December 2026. These are indicative published entry points, not a product quote, forecast, or provider selection; feature needs and terms differ.

| Service | Published snapshot | Cost caveat |
|---|---|---|
| Keycloak | Apache License 2.0; no software license charge | Self-hosted compute, PostgreSQL capacity, backups, monitoring, upgrades, and operator time still cost money. |
| Auth0 B2C | Free up to 25,000 MAUs; Essentials lists $35/month at 500 MAUs; Professional lists $240/month at 500 MAUs | Tier features/limits and paid price scale by MAU; applicable plan must be checked against exact needs. |
| Clerk | Hobby lists $0 and up to 50,000 MRUs per app; Pro lists $25/month monthly ($20/month annual) with 50,000 MRUs included | Uses retained-user billing rather than MAU; feature limits and extra usage may change total cost. |
| Amazon Cognito | Lite/Essentials free tier lists 10,000 direct/social MAUs; OIDC/SAML-federated users have a separate 50-MAU free tier, then listed $0.015/MAU above it | Region, tier, feature use, email/SMS, and other AWS charges affect total cost; no AWS deployment is approved. |

Sources: [Keycloak license](https://github.com/keycloak/keycloak/blob/main/LICENSE.txt), [Keycloak database configuration](https://www.keycloak.org/server/db), [Auth0 pricing](https://auth0.com/pricing), [Clerk pricing](https://clerk.com/pricing), [Amazon Cognito pricing](https://aws.amazon.com/cognito/pricing/). Pricing is volatile; recheck before any owner decision or procurement.

## Security and architectural consequences

- OIDC is the authentication layer; OAuth 2.0 alone is not an authentication protocol. Follow [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [RFC 7636 PKCE](https://www.rfc-editor.org/rfc/rfc7636.html), and [RFC 9700 OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).
- The application must validate authorization responses, one-time `state`, `nonce`, PKCE verifier, exact redirect URI, issuer, audience, signature/key, and token time claims. Never accept email as an identity key or silently link two accounts by matching email.
- Application session cookies require CSRF protection for state-changing requests, explicit CORS/Origin policy where cross-origin requests exist, bounded lifetime, rotation, revocation, and redacted logs. Client-side route guards are UX only; every API operation must authorize server-side.
- Profile/evidence access uses a local user ID derived from the validated identity. Repositories scope reads and writes to that user; database constraints protect ownership relationships. A guessed foreign identifier must not reveal or mutate another user's data.
- Email verification and self-registration are approved for F01; password recovery is delegated to the provider. Account deletion/export, retention duration, evidence-file storage, production hosting/region, backup obligations, and production identity provider remain open and must not be inferred.
- F01 introduces no privileged application roles. Standard-user MFA is optional; MFA is mandatory before privileged application accounts or roles are introduced. The local Keycloak bootstrap operator credential is development-only, synthetic, stored in the ignored local environment file, and accessible only through loopback-bound local administration. This does not satisfy a production privileged-account/MFA requirement.
- Full application access requires a verified-email identity claim. An unverified identity may receive only the restricted authentication state needed to display the verification-required outcome; no profile/business resource is available in F01.
- Application logout revokes the local server-side session and clears its cookie. It does not promise to terminate Keycloak's SSO session; no ID token is retained solely to perform provider logout.
- OIDC does not authorize job-portal activity, outbound messages, or applications. Existing human-approval requirements remain unchanged.

## Risks and costs

Self-hosting reduces subscription and vendor dependency but adds an identity service that must be secured and operated. A managed provider lowers operational burden while introducing vendor/data terms and potentially nonzero, usage-sensitive cost. In-app auth avoids a new service but creates a significant credential-security responsibility. The provider decision should include a realistic MAU estimate, hosting region, backup/availability target, support capacity, and lawful data-handling review.

## Decisions explicitly deferred

- Production identity-provider selection, hosting region, retention periods, backup/restore obligations, production availability target, and production deployment/security certification.
- Candidate-profile fields, evidence types/storage, account export/deletion, and retention/deletion workflows.
- Privileged application roles do not exist in F01. Their role model and required MFA enforcement must be designed before those accounts are introduced.

These deferred decisions do not block the approved local F01 implementation. ADR-07 remains open for its broader identity/hosting/retention topics; this ADR records the approved F01 architecture and does not approve unresolved production policies.
