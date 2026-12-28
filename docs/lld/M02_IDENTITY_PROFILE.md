# M02 — Identity and Candidate Profile Low-Level Design

**Status:** Planning proposal; architecture and product approval required
**Baseline:** M01 approved merge `22c48ec4d60e87a321c7986331f78b994b951199`
**Decision reference:** [ADR-11](../architecture_decisions/ADR-11-IDENTITY.md)
**Scope boundary:** No application code, dependency, migration, provider subscription, or deployment is authorized by this document.

## 1. Requirements and scope

### Source requirements

- **R01:** free, owner-funded multi-user service with isolated private data.
- The PRD journey starts with account creation and candidate confirmation of profile facts.
- **R14:** preserve modular boundaries and extensibility without premature services.
- Verified profile facts are consumed by later M04 matching/gap analysis and M05 truthful resume work. Those features are not part of M02.
- M03 public job ingestion must not depend on private candidate repositories.

The Source of Truth does not define a provider, hosting region, self-registration policy, exact profile fields, evidence storage, session lifetime, retention/deletion, email service, or operating budget. These remain decisions, not assumed requirements. R02 and the R03-R13 behaviors owned by later milestones are out of scope here; R14 informs design but is not claimed complete.

### Proposed M02 MVP

1. Authenticate a user through an approved identity provider and associate the external immutable identity with a local user record.
2. Create and revoke an application session; return the current authenticated-user summary.
3. Enforce server-side ownership isolation for every private resource.
4. Let the authenticated user create, read, update, and remove their own approved profile facts and evidence references.
5. Preserve evidence provenance and distinguish candidate-confirmed facts from unconfirmed claims; a linked document is not automatically verified evidence.
6. Publish APIs from FastAPI's OpenAPI schema and use the generated TypeScript client.

This proposal does not add password storage, matching, resume editing, job collection, RAG, email access, desktop/browser operations, outbound sends, or automated applications.

## 2. Component and trust boundaries

```mermaid
flowchart LR
  Browser[Browser / Next.js] -->|OIDC redirect and session cookie| API[FastAPI identity and profile modules]
  API -->|Authorization Code + PKCE| IdP[Approved OIDC provider]
  API -->|SQLAlchemy, owner-scoped repositories| DB[(PostgreSQL)]
  API -->|Generated OpenAPI contract| TS[Generated TypeScript client]
  IdP -->|issuer + subject claims| API
  PublicJobs[Public M03 job data] -. no private-profile dependency .-> API
```

FastAPI remains the domain/API boundary and PostgreSQL remains the authoritative store for application users, sessions, profiles, facts, and evidence metadata. The identity provider authenticates the person; the application authorizes access to its resources. Provider claims are untrusted until protocol validation succeeds. All profile and evidence requests are tenant-private.

Exact callback placement and frontend/API origin topology must be approved before implementation. Prefer a same-site deployment; if the development setup uses separate origins, configure exact CORS origins, credentialed requests, and CSRF controls rather than wildcard CORS.

## 3. Account and session lifecycle

### Registration / first authenticated access

Registration is performed by the chosen identity provider only if self-registration is approved. The application starts an OIDC authorization request, validates the callback, then provisions a local `app_user` keyed by `(issuer, subject)` if no mapping exists. Provisioning must not use email as the stable key or silently merge accounts. If registration is invitation-only, provider/account restrictions and the invitation model need an owner-approved design.

```mermaid
sequenceDiagram
  actor U as User
  participant W as Next.js
  participant A as FastAPI
  participant I as OIDC provider
  participant D as PostgreSQL
  U->>W: Select create account / sign in
  W->>A: Start authentication
  A->>A: Create one-time state, nonce, PKCE verifier
  A-->>U: Redirect to provider (challenge only)
  U->>I: Authenticate / register if enabled
  I-->>U: Redirect with authorization code
  U->>A: Callback(code, state)
  A->>A: Validate state; exchange code; validate issuer, audience, signature, nonce, time
  A->>D: Resolve issuer+subject; create local user if allowed
  A->>D: Store hashed opaque session identifier
  A-->>U: Set HttpOnly session cookie; redirect to safe local path
```

### Login

Use the same flow as first access. For an existing `(issuer, subject)`, resolve the local user and issue a new session. Reject disabled/deleted local accounts even if the provider authenticates them. Redirect destinations must be allowlisted relative paths to prevent open redirects.

### Authenticated request and ownership

```mermaid
sequenceDiagram
  actor U as User
  participant W as Next.js
  participant A as FastAPI
  participant S as Session store
  participant R as Profile repository
  U->>W: Request profile facts
  W->>A: GET /api/v1/profile/facts + session cookie
  A->>S: Hash cookie; find active, unexpired session
  S-->>A: local user_id and session state
  A->>R: List facts scoped to user_id
  R-->>A: Only owned facts
  A-->>W: Typed response
```

The authenticated principal is a local `user_id` loaded from a valid server-side session. Never accept a client-supplied user ID as authority. Repository methods take the principal owner ID and resource ID; update/delete predicates include both. Return 404 for a foreign-owned resource to avoid confirming its existence unless product/security review selects a different policy.

```mermaid
flowchart LR
  Browser[Browser request] --> Cookie[Opaque session cookie]
  Cookie --> Auth[Validate session and account status]
  Auth --> Principal[Server-derived user_id]
  Principal --> Repo[Repository filters every operation by owner_user_id]
  Repo -->|owner A only| A[(User A profile and evidence)]
  Repo -->|owner B only| B[(User B profile and evidence)]
  Attacker[Client-supplied user_id or guessed object ID] -. never trusted .-> Repo
  Repo -->|foreign or absent resource| Safe[Same safe not-found response]
```

### Renewal, expiry, logout

```mermaid
sequenceDiagram
  actor U as User
  participant A as FastAPI
  participant D as PostgreSQL
  U->>A: Request with session cookie
  A->>D: Check digest, status, idle and absolute expiry
  alt active and within limits
    A->>D: Update activity; rotate session when due
    A-->>U: Response; refresh cookie if rotated
  else expired or revoked
    A-->>U: 401 generic unauthenticated response; clear cookie
  end
  U->>A: POST /api/v1/auth/logout (CSRF protected)
  A->>D: Revoke current session
  A-->>U: 204 and expire cookie
```

Session idle/absolute duration and renewal policy are unapproved. A provisional implementation proposal is 12-hour idle and 7-day absolute limits with rotation after authentication and periodic rotation; the owner must approve or replace these values before implementation. Session renewal must never extend past the absolute cap. Logout invalidates the application session even if the provider's SSO session remains active; provider logout behavior is a separate decision.

### Recovery and verification

```mermaid
sequenceDiagram
  actor U as User
  participant W as Next.js
  participant I as OIDC provider
  participant A as FastAPI
  U->>W: Request account recovery
  W->>I: Provider-managed recovery, if enabled and approved
  I-->>U: Generic response and out-of-band verification
  U->>I: Complete recovery using provider-controlled flow
  I-->>U: Recovery complete
  U->>A: Start new OIDC login
  A->>A: Validate OIDC response and apply local account status
```

Email verification, recovery channel, provider email delivery, enumeration-resistant wording, and recovery rate limits are not committed MVP features until the owner decides account policy and provider. If approved, delegate credential recovery to the identity provider; do not build a parallel password-reset mechanism.

## 4. Proposed database model

All tables and migration changes below are proposals. M01's empty Alembic baseline remains unchanged until implementation approval. Keep separate database migrations explicit; do not run migrations at application startup.

| Table | Key fields and constraints | Purpose |
|---|---|---|
| `app_user` | `id UUID PK`; `status CHECK` (proposed `active`/`disabled`); `created_at`; `updated_at`; optional `disabled_at` | Local authorization principal and account lifecycle. Avoid storing provider credentials; deletion status/policy remains open. |
| `external_identity` | `id UUID PK`; `user_id UUID FK`; `issuer TEXT`; `subject TEXT`; `created_at`; `UNIQUE(issuer,subject)`; index on `user_id` | Provider-independent mapping. Store the exact configured issuer identifier and validate it against the provider metadata; never key by mutable email. Account linking requires a separate authenticated owner flow. |
| `app_session` | `id UUID PK`; `user_id UUID FK`; `token_digest BYTEA UNIQUE`; `created_at`; `last_seen_at`; `idle_expires_at`; `absolute_expires_at`; `revoked_at`; index `(user_id, revoked_at)` and expiry lookup | Opaque server-side application sessions. Store only a one-way digest of a high-entropy random cookie secret. Do not retain IP/user-agent absent an approved need and retention policy. |
| `candidate_profile` | `id UUID PK`; `owner_user_id UUID NOT NULL FK app_user(id)`; timestamps; `UNIQUE(owner_user_id)`; `UNIQUE(id,owner_user_id)` | One owner profile; exact fields require product approval. |
| `candidate_fact` | `id UUID PK`; `profile_id UUID`; `owner_user_id UUID`; `fact_type`; typed value or constrained JSON; `confirmation_state` (proposed `unconfirmed`/`candidate_confirmed`); timestamps; `UNIQUE(id,owner_user_id)`; composite FK `(profile_id,owner_user_id)` to profile; index on `(owner_user_id,profile_id,fact_type)` | Candidate claims with provenance/state. Candidate confirmation is not independent evidence verification. Define `fact_type` and value validation before schema implementation. |
| `evidence_record` | `id UUID PK`; `profile_id UUID`; `owner_user_id UUID`; `evidence_type`; `storage_reference` nullable; `created_at`; `UNIQUE(id,owner_user_id)`; composite FK `(profile_id,owner_user_id)`; index on `(owner_user_id,profile_id,created_at)` | Evidence metadata/reference, not necessarily file bytes. Data location, encryption, allowed formats, size limits, retention, and malware scanning are open. |
| `fact_evidence` | `(fact_id, evidence_id) PK`; `owner_user_id`; composite FKs to fact and evidence with the same owner | Many-to-many support links; prevents linking another user's evidence to a fact. |

Use restrictive deletes or an explicit application-controlled deletion procedure; cascades must be reviewed against legal retention/export requirements before use. Add indexes for actual query shapes and expiry cleanup. Do not add a generic JSON profile or arbitrary evidence upload surface without approved field, size, content, and retention controls.

```mermaid
erDiagram
  APP_USER ||--o{ EXTERNAL_IDENTITY : maps
  APP_USER ||--o{ APP_SESSION : owns
  APP_USER ||--o| CANDIDATE_PROFILE : has
  CANDIDATE_PROFILE ||--o{ CANDIDATE_FACT : contains
  CANDIDATE_PROFILE ||--o{ EVIDENCE_RECORD : references
  CANDIDATE_FACT ||--o{ FACT_EVIDENCE : supported_by
  EVIDENCE_RECORD ||--o{ FACT_EVIDENCE : supports
  APP_USER {
    uuid id PK
    string status
  }
  EXTERNAL_IDENTITY {
    uuid id PK
    uuid user_id FK
    string issuer
    string subject
  }
  APP_SESSION {
    uuid id PK
    uuid user_id FK
    bytes token_digest
    timestamp absolute_expires_at
    timestamp revoked_at
  }
  CANDIDATE_PROFILE {
    uuid id PK
    uuid owner_user_id FK
  }
  CANDIDATE_FACT {
    uuid id PK
    uuid profile_id FK
    uuid owner_user_id FK
    string confirmation_state
  }
  EVIDENCE_RECORD {
    uuid id PK
    uuid profile_id FK
    uuid owner_user_id FK
  }
  FACT_EVIDENCE {
    uuid fact_id PK,FK
    uuid evidence_id PK,FK
    uuid owner_user_id FK
  }
```

Composite ownership foreign keys are integrity defense in depth; they do not replace API authorization. PostgreSQL row-level security is not proposed for the first slice unless the implementation design can prove transaction-local owner context is always set/reset safely with pooling.

## 5. Proposed API contract

Paths and schemas below are design proposals, not implemented routes. Final version prefix and callback routing must align with the existing contract conventions before coding.

| Endpoint | Authentication | Purpose / responses |
|---|---|---|
| `GET /api/v1/auth/oidc/start` | Anonymous | Initiate provider redirect; validate local return path. `302`, `400`. |
| `GET /api/v1/auth/oidc/callback` | OIDC callback | Validate one-time protocol state, provision/resolve local user, issue session. `302`; generic `400`/`401`. Never echo tokens or provider errors. |
| `GET /api/v1/auth/me` | Session | Return local user ID, safe status, and allowed identity claims. `200`, `401`. |
| `GET /api/v1/auth/csrf` | Session | Issue/return a session-bound synchronizer CSRF token for unsafe requests. `200`, `401`. |
| `POST /api/v1/auth/logout` | Session + CSRF | Revoke current session and expire cookie. `204`, `401`, `403`. |
| `GET /api/v1/profile` | Session | Return the owner's profile. `200`, `404`, `401`. |
| `PUT /api/v1/profile` | Session + CSRF | Create/update only approved profile fields. `200`, `201`, `401`, `403`, `422`. |
| `GET /api/v1/profile/facts` | Session | List facts for current owner only. `200`, `401`. |
| `POST /api/v1/profile/facts` | Session + CSRF | Create a fact with explicit candidate-confirmation/provenance state. `201`, `401`, `422`. |
| `GET /api/v1/profile/facts/{fact_id}` | Session | Read owned fact; foreign resource is indistinguishable from absent. `200`, `404`, `401`. |
| `PATCH /api/v1/profile/facts/{fact_id}` | Session + CSRF | Update owned fact; changing confirmation state or evidence links is explicit. `200`, `404`, `401`, `422`. |
| `DELETE /api/v1/profile/facts/{fact_id}` | Session + CSRF | Remove/deactivate owned fact per retention decision. `204`, `404`, `401`. |
| `GET /api/v1/profile/evidence` | Session | List metadata references only. `200`, `401`. |
| `POST /api/v1/profile/evidence` | Session + CSRF | Add an approved evidence reference or upload only after storage policy is approved. `201`, `401`, `413`, `415`, `422`. |
| `DELETE /api/v1/profile/evidence/{evidence_id}` | Session + CSRF | Remove owned reference according to retention rules. `204`, `404`, `401`. |

Do not expose an application `register` or `password-reset` endpoint unless the selected identity provider and approved product policy require one. Every actual request/response and error schema must be defined in FastAPI/Pydantic, exported to OpenAPI, and generated into `packages/api-client/`. Never hand-maintain parallel TypeScript types.

### Error and HTTP behavior

- `401`: no valid session; generic response, no provider/database detail.
- `403`: authenticated but CSRF or explicit operation policy denied. Use `404` for foreign private resources to limit enumeration.
- `404`: absent or non-owned profile resource.
- `409`: conflict such as duplicate identity mapping or incompatible state transition; no credential claims.
- `422`: schema/field validation error with safe field-level detail only.
- `429`: rate limit, with bounded `Retry-After` where appropriate.
- `503`: identity provider unavailable for login or required dependency unavailable; generic response and redacted server logs.

Responses must not include passwords, provider tokens, session cookies, internal URLs, stack traces, SQL, or exception messages.

## 6. Frontend behavior

Proposed pages/components, subject to UX approval:

- `/login`: start OIDC authentication; generic error and retry state.
- `/auth/return`: only if a browser-visible return page is needed; do not expose authorization codes beyond the protocol callback. Prefer a backend callback followed by a safe redirect.
- `/profile`: authenticated profile shell and loading/empty/error states.
- `/profile/facts`: list and edit user-owned facts with explicit unconfirmed/confirmed/evidence-supported labels.
- `/profile/evidence`: only after storage/data policy approval.

The UI obtains current state from the authenticated `me` endpoint; client state is a convenience, never authorization. Protected navigation redirects or displays a sign-in prompt but the backend remains authoritative. A `401` clears cached user state and presents session-expired UX. Do not place bearer, ID, refresh, or session tokens in `localStorage`/`sessionStorage`. Keep requests through the generated shared API client. Mark unverified facts clearly and never silently promote them to evidence-backed facts.

```mermaid
flowchart TD
  Nav[Open protected profile page] --> Me[GET auth/me via typed client]
  Me -->|200| Data[Load owner-scoped profile]
  Me -->|401| Login[Show sign-in / session expired]
  Data -->|200| Render[Render profile and verification states]
  Data -->|404| Empty[Show empty profile]
  Data -->|network or 5xx| Retry[Safe generic error and bounded manual retry]
```

## 7. Security, privacy, and operations

### Authentication/session

- Use OIDC Authorization Code + PKCE (`S256`); generate high-entropy, one-use `state`, `nonce`, and verifier. Validate exact redirect URIs, issuer, audience, signature, `nonce`, `exp`, `iat`, and permitted algorithms; handle JWKS rotation with bounded cache and fail closed.
- Keep provider client secrets only server-side in project-specific secrets; no secrets in source, browser bundles, logs, or CI output. Local development uses synthetic identities/credentials.
- Use an opaque random session cookie, store only a digest, and apply `HttpOnly`, `SameSite=Lax`, `Secure` in production, narrow path/domain, explicit expiry, rotation, and revocation. No refresh token is needed in the browser. Provider logout/token revocation semantics need an ADR update if selected.
- Protect unsafe methods with synchronizer CSRF token or another reviewed mechanism plus Origin validation; SameSite alone is not the only control. Set CORS to exact approved origins with credentials only where needed; never use wildcard origins with cookies.
- Prevent open redirect, callback replay, fixation, session reuse after logout, and account-linking attacks.

### Authorization and privacy

- Derive owner ID only from validated session; require owner-scoped reads, writes, deletes, and relationship checks at every API/repository boundary.
- Add two-user negative tests for object, nested child, evidence attachment, update, delete, export, and guessed-ID paths. Do not rely on obscurity/UUIDs.
- Minimize identity claims and profile collection. Store email only if approved and necessary; treat it as mutable personal data, not identity key. Restrict evidence access; never put evidence contents in logs.
- Retention, export, deletion, backup expiration, incident response, data residency, evidence-file storage, and lawful basis require explicit policy review before handling real user data.
- Treat provider claims and user-submitted evidence as untrusted input. Validate sizes, encodings, allowed types, content, and rendering. Escape user text; use CSP and avoid unsafe HTML.

### Abuse protection and observability

- Rate limit provider-start, callback failures, profile writes, and any approved recovery path. Prefer provider protections plus deployment/edge limits; an in-process limiter alone does not protect multi-worker production. No CAPTCHA bypass or automated user-account probing.
- Registration/recovery UI and responses must not reveal whether an email/account exists if those endpoints are enabled. Apply generic timing/messages and bounded retries.
- Log correlation ID, outcome category, and local non-sensitive user/session identifiers only as policy permits. Redact codes, state, nonce, verifier, cookies, tokens, evidence, email where feasible, and provider exception payloads. Audit privileged account/status changes.
- Add dependency/audit checks through the existing CI workflow; do not print secret-scanner findings containing candidate material.

## 8. Feature roadmap and acceptance gates

Effort estimates are engineering person-days, not calendar commitments; they assume an approved OIDC provider, one web client, no evidence file upload, and the M01 foundation. Total core estimate: **22–34 person-days** including security/integration/handover. Provider operations, production deployment, email delivery, legal/privacy review, verification/recovery UX, and evidence storage are excluded until scope is approved.

| Feature | Objective and dependencies | Expected implementation areas | Acceptance / negative scenarios | Effort |
|---|---|---|---|---|
| M02-F01 — Identity and sessions | Authenticate and map OIDC identities; depends on M01 and approved ADR-11/provider/callback topology. | Backend identity adapter/routes/config; session repository/model/migration; local provider Compose only if approved; OpenAPI/generated client; login/session UX. | Registration/login (if enabled), callback success, bad state/nonce/issuer/audience/signature, replay, unknown provider failure, disabled user, session expiry/rotation/logout, cookie flags, no token in browser/logs; OIDC integration tests. | 8–12 days |
| M02-F02 — Authorization and isolation | Enforce ownership across application resources; depends on F01 and approved ownership constraints. | Auth dependency/principal; owner-scoped repositories; constraints; authorization tests; audit/redaction behavior. | Two users cannot read/update/delete/link each other's profile/fact/evidence with direct or nested IDs; absent vs foreign IDs safe; unauthenticated requests denied; concurrent session revocation honored; DB foreign keys reject cross-owner link. | 4–6 days |
| M02-F03 — Candidate profile and facts | Manage approved candidate profile fields and evidence references; depends on F01/F02 and approved field/evidence/retention policy. | Profile/fact/evidence services, schemas, migration, routes, generated TS client, web profile pages. | Valid CRUD; invalid field/type/size rejected; facts preserve provenance and verification state; unverified fact is never presented as verified; evidence belongs to same owner; delete/update semantics follow retention policy; OpenAPI drift and frontend tests. | 7–11 days |
| M02-F04 — Security, integration, and handover | Release gate across F01-F03; depends on all prior features. | CI tests and reports, dependency/secret scans, operator docs, threat-model/test-evidence updates. | Full backend/frontend suite, isolated migrations, OIDC negative suite, two-user isolation, CSRF/CORS/session abuse checks, runtime secret redaction, fresh-clone startup; complete acceptance matrix; independent review and owner approval before closure. | 3–5 days |

Definition of done for every feature: owner-approved criteria; migration tested on an isolated database and rollback behavior documented; typed FastAPI/OpenAPI contract synchronized; no generated file manually edited; positive and negative tests; security/privacy review for changed boundaries; lockfiles reproducible; docs/traceability updated with actual commands and evidence; no unapproved product behavior.

## 9. Acceptance/test strategy

All IDs below are planning checks, **Pending** until implementation and execution. CI evidence must distinguish unit, integration, fresh-clone, Docker, and hosted results.

| Test ID | Acceptance |
|---|---|
| TC-M02-F01-01 | Approved OIDC success flow provisions one local account keyed by issuer+subject; repeat login reuses that account; mutable email changes do not create a second identity. |
| TC-M02-F01-02 | Invalid/missing/replayed state, nonce, PKCE verifier, issuer, audience, signature, expiry, redirect URI, or disallowed algorithm fails closed with generic client output. |
| TC-M02-F01-03 | Session cookie is opaque, HttpOnly, SameSite, Secure in production, scoped, rotated, and absent from URL/client storage/logs; stored session contains only a digest. |
| TC-M02-F01-04 | Idle/absolute expiry, revocation, logout, disabled account, provider outage, and recovery behavior match approved policy; session cannot be renewed past absolute expiry. |
| TC-M02-F02-01 | Two independent users cannot read/write/delete one another's profile, fact, evidence, or links through any API identifier; direct and nested-ID attacks return safe results. |
| TC-M02-F02-02 | Unauthenticated, expired, revoked, and CSRF-invalid requests are rejected; changing Origin/CORS and cookie credentials follows exact configured policy. |
| TC-M02-F02-03 | Database unique/composite foreign keys reject duplicate `(issuer, subject)` and cross-owner evidence/fact relationships. |
| TC-M02-F03-01 | Profile/fact CRUD accepts only approved fields and preserves owner, provenance, and explicit candidate-confirmation state. |
| TC-M02-F03-02 | Unconfirmed or insufficiently evidenced facts remain labeled and cannot be returned as confirmed facts to downstream interfaces; attaching evidence never silently marks it verified. |
| TC-M02-F03-03 | Evidence type/size/storage limits and delete/retention behavior are enforced; foreign-owner evidence is never enumerable or linkable. |
| TC-M02-F04-01 | `pnpm api:check` passes for current generated contracts; stale OpenAPI or TypeScript outputs fail CI without automatic rewriting. |
| TC-M02-F04-02 | Isolated `alembic upgrade head` twice and documented downgrade/rollback checks pass; startup does not execute migrations. |
| TC-M02-F04-03 | Fresh isolated Compose and clean-checkout setup use synthetic secrets, preserve existing development volume, and satisfy tested container controls. |
| TC-M02-F04-04 | Dependency audit, secret scan, backend quality/tests, frontend type/build/tests, and review/handover evidence pass; production readiness remains separately gated. |
| TC-M02-F04-05 | No candidate payment collection, candidate charge path, or unapproved paid identity service is introduced; owner-funded R01 behavior remains intact. |

Avoid tests that use real candidate data or live provider accounts. Prefer a disposable local provider/test realm and synthetic identities; isolate databases and preserve existing Docker volumes.

## 10. Decision log and explicit exclusions

Owner approval is required for: identity provider (including local Keycloak and production provider), OIDC/session recommendation, callback and same-site topology, registration vs invitations, session limits and MFA, email verification/recovery, profile field vocabulary, evidence content/storage, account linking, account deletion/export/retention, hosting/data region, and operating budget/availability target.

Not included in M02: matching or job eligibility, job ingestion, resume tailoring, application approval/submission, RAG, learning, interview preparation, email reading/sending, desktop automation, paid provider setup, production deployment, and any new database migration before implementation approval. M04 remains dependent on M02 and M03; M03 public collection must not read private candidate profile repositories.
