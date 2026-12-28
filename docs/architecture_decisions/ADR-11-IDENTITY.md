# ADR-11 — Identity, sessions, and candidate ownership

**Status:** Proposed; owner architecture approval required
**Date:** 28 December 2026
**Scope:** M02 identity/profile planning only. This ADR does not authorize implementation, a provider subscription, deployment, or a migration.

## Context

The approved product baseline requires a free, owner-funded multi-user service with isolated private data (R01). The PRD describes account creation and candidate confirmation of profile facts. M01 provides a FastAPI modular monolith, Next.js/TypeScript, PostgreSQL, explicit Alembic migrations, Docker Compose, OpenAPI-generated TypeScript contracts, and no business tables.

The product must not charge candidates or expose one user's private profile to another. The operating budget, hosting region, registration policy, retention/deletion policy, email provider, and identity provider remain undecided in `docs/SOURCE_OF_TRUTH.md`. The ADR must therefore distinguish protocol guidance from an unapproved provider choice.

## Proposed recommendation

Use OpenID Connect (OIDC) Authorization Code flow with PKCE and a replaceable identity-provider adapter. Do not implement password verification in the career-agent domain. As a no-license-cost development/initial self-host option, evaluate Keycloak; it is Apache-2.0 licensed and supports PostgreSQL. This is a proposal, not a decision to deploy Keycloak or use it in production.

After a successful OIDC callback, map the immutable `(issuer, subject)` pair to a local `app_user`. Keep candidate profile facts and ownership in the application database. Give the browser only a cryptographically random opaque application-session cookie (`HttpOnly`, `SameSite=Lax`, `Secure` in production); store only its digest in the application database. Do not put access, refresh, or ID tokens in browser storage. The exact callback placement, cookie topology, provider, session store, and session durations require owner approval and an implementation LLD.

Keep OIDC/provider-specific details in the identity adapter. The modular-monolith domain and profile repositories consume a verified local user ID, not provider tokens or provider SDK types. The local development provider, if approved, must run in a container and use an isolated database/schema and credentials; it must not reuse or alter the M01 development volume without explicit design and tests.

## Alternatives

| Option | Security | Effort / operations | Cost and scale | Cloud readiness | Independence / local development | Assessment |
|---|---|---|---|---|---|---|
| In-app passwords with FastAPI/PostgreSQL | The application owns password hashing, credential abuse, reset, verification, session security, CSRF, and incident response. A defect directly exposes credentials. | Lowest infrastructure footprint, but highest application security responsibility; ongoing maintenance is required. | No identity subscription; application/DB/email operating costs remain. Scale is bounded by the application's own design. | Can scale with the app and PostgreSQL, but auth operations/security remain app-owned. | No provider lock-in and straightforward local operation; not protocol interoperability by itself. | Not recommended unless the owner explicitly accepts this security and maintenance burden. |
| Self-hosted identity provider (Keycloak) over OIDC | Mature provider handles credentials and protocol endpoints; the application must still validate OIDC correctly, protect its own sessions, and enforce ownership. | More initial integration and operational work: patching, backups, monitoring, upgrades, availability, and incident response for another service. | Keycloak source is Apache License 2.0; license price is $0. Compute, database, storage, network, backup, and operator time are not free. | Can be containerized/self-hosted or moved to cloud infrastructure; production high availability and backups add cost and operations. | Strong protocol portability; PostgreSQL is supported. Containerized local use is practical; self-hosting shifts rather than removes operations. | Preferred provider candidate if no paid service is approved and the owner accepts operations. |
| Managed identity service | Provider operates credential and protocol infrastructure; application still owns authorization and tenant isolation. Data handling, provider controls, and configuration need review. | Fastest operational path; provider-specific setup, limits, and support model still need maintenance. | Free tiers and paid tiers vary by provider, geography, feature, and usage. Must not assume a free tier will meet MVP needs or remain available. | Provider-managed scaling; region, resilience, data-processing, and service limits must be validated. | Local development usually needs provider credentials or a mock/local provider. OIDC can reduce, but not eliminate, lock-in. | Not selected: paid service and data residency/vendor terms require explicit owner approval. |
| Standards-based OIDC integration | A protocol, not an identity service. Correct issuer, audience, signature, nonce, state, redirect, TLS, and key-rotation validation are required. | Adds a replaceable provider boundary; operations depend on selected provider. | Protocol itself has no license fee; provider and infrastructure costs vary. | Supports provider substitution between local and cloud-compatible OIDC deployments. | Highest interoperability and supports local Keycloak plus a future compatible provider. | Recommended integration boundary; provider choice remains an owner decision. |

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
- Email verification, password reset, account deletion/export, retention duration, self-registration/invitations, MFA policy, and evidence-file storage are unresolved product/privacy decisions. Do not implement them by inference.
- OIDC does not authorize job-portal activity, outbound messages, or applications. Existing human-approval requirements remain unchanged.

## Risks and costs

Self-hosting reduces subscription and vendor dependency but adds an identity service that must be secured and operated. A managed provider lowers operational burden while introducing vendor/data terms and potentially nonzero, usage-sensitive cost. In-app auth avoids a new service but creates a significant credential-security responsibility. The provider decision should include a realistic MAU estimate, hosting region, backup/availability target, support capacity, and lawful data-handling review.

## Owner decisions required before implementation

1. Approve or reject OIDC Authorization Code + PKCE and server-side opaque application sessions.
2. Select the local-development and initial/production identity provider (including whether Keycloak operations are acceptable); explicitly approve any paid provider.
3. Decide open registration versus invitation-only, required email verification, and account-recovery responsibility.
4. Decide session idle/absolute limits, renewal, logout/revocation semantics, and MFA expectations.
5. Approve account export/deletion/retention policy, profile fields, evidence types/storage, and hosting/data region.
6. Approve expected operating budget and the production availability/backup obligations.

Until these choices are approved, ADR-07 remains open and this proposal must not be treated as an implementation authorization.
