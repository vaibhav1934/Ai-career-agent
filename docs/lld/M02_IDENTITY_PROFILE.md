# M02 — Identity and Candidate Profile Low-Level Design

**Status:** F01–F03B merged; M02 closed for Local MVP with documented owner-approved residuals. Production readiness and R01–R14/R06C completion are not implied.
**Baseline:** M01 approved merge `22c48ec4d60e87a321c7986331f78b994b951199`, with approved M02 planning baseline `79ed1cb2b52fad5c1394a349aa51288cabba1f7b`
**Decision reference:** [ADR-11](../architecture_decisions/ADR-11-IDENTITY.md)
**Scope boundary:** F01 and F02 were separately approved. The owner authorized F03A backend/contracts, metadata-only references and local-MVP hard deletion on 2026-12-30, and separately authorized the F03B UI. Production deployment, paid services, file uploads, backend URL fetching and later features remain outside these authorizations.

Implementation evidence is recorded in [`planning/TRACEABILITY.md`](../../planning/TRACEABILITY.md) and [`docs/handover/TEST_REPORT.md`](../handover/TEST_REPORT.md). The owner approved F01's merge at `24dc83472d74d39ca608426d9d58d08b4baacca0`; its code review was AI-assisted and did not rerun the suite, not a human independent review. M02 Local MVP closure preserves Partial/Pending status for criteria with incomplete evidence and records accepted waivers separately.

## 1. Requirements and scope

### Source requirements

- **R01:** free, owner-funded multi-user service with isolated private data.
- The PRD journey starts with account creation and candidate confirmation of profile facts.
- **R14:** preserve modular boundaries and extensibility without premature services.
- Verified profile facts are consumed by later M04 matching/gap analysis and M05 truthful resume work. Those features are not part of M02.
- M03 public job ingestion must not depend on private candidate repositories.

The owner has approved the identity decisions recorded in [ADR-11](../architecture_decisions/ADR-11-IDENTITY.md): OIDC Authorization Code + PKCE, local Keycloak, self-registration, verified-email gating, provider-managed credentials/recovery, opaque PostgreSQL sessions, 30-minute idle and 12-hour absolute lifetime, and the identity/MFA constraints below. Production identity provider, hosting region, retention periods, backup obligations, exact profile fields, evidence storage, and operating budget remain open. R02 and R03-R13 behaviors owned by later milestones are out of scope here; R14 informs design but is not claimed complete.

### M02 planned scope and approved F01 boundary

M02 includes identity, authorization, candidate profiles, facts, and evidence references. The original approved M02-F01 boundary was identity and session work:

1. Authenticate through the replaceable OIDC adapter and map `(issuer, subject)` to a local user.
2. Provide provider registration/login entry points, verified-email gating, a current-user summary, CSRF support, session expiry/revocation, and local logout.
3. Keep private-resource authorization server-side; no profile/business resource is added in F01.
4. Publish explicit FastAPI schemas through OpenAPI and the generated TypeScript client.

F03A separately implemented the approved profile/fact/evidence-reference subset and was merged at `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`. F03B merged via PR #15 at `30bab4489d5b2a88022c30af9365f2775baea0d7`; production policy remains open as documented below. F01 added no password storage, matching, resume editing, job collection, RAG, email access, desktop/browser operations, outbound sends, CAPTCHA bypass, or automated applications.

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

FastAPI remains the domain/API boundary and PostgreSQL remains the authoritative store for application users and sessions. Keycloak authenticates the person; the application authorizes access to its own resources. Provider claims are untrusted until protocol validation succeeds. F01 has no profile or evidence endpoint. Keycloak uses a dedicated database and role on the local PostgreSQL service, separate from the application database; preserve the existing named volume.

Local development uses the exact browser origins `http://localhost:3000` (web) and `http://localhost:8000` (API), with Keycloak's browser-facing issuer at `http://localhost:8080/realms/ai-career-agent`. The backend callback is exactly `http://localhost:8000/api/v1/auth/oidc/callback`. Configure Keycloak's fixed frontend hostname and dynamic back-channel URLs so browser redirects use `localhost` while backend token/JWKS requests use the private Compose service address. Configure credentialed CORS only for the web origin; never use wildcard origins with cookies. Production topology is not decided.

Pin local Keycloak to `quay.io/keycloak/keycloak:26.8.4@sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165` and Mailpit to `docker.io/axllent/mailpit:v1.35.1@sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721` (multi-platform index digests verified with `docker buildx imagetools inspect`). Import a committed, secret-free realm/client configuration with only the exact callback URI, exact local web origin, public client, PKCE S256, self-registration, verified email and provider brute-force protection. Publish Keycloak HTTP and Mailpit UI only on loopback; do not publish SMTP or Keycloak management ports. Mailpit is the only local mail destination.

## 3. Account and session lifecycle

### Registration / first authenticated access

Registration is performed by Keycloak, with self-registration and email verification enabled. The registration entry point uses the standard OIDC `prompt=create` parameter when advertised in provider metadata (supported by the pinned Keycloak line); otherwise it enters the normal OIDC login flow, where provider self-registration remains available. It must not bypass state, browser binding, nonce, PKCE, or the callback. Login and registration use OIDC Authorization Code + PKCE (`S256`) through the provider boundary. The callback validates one-time state, browser binding, nonce, PKCE, issuer, audience, signature, and time claims before resolving/provisioning an `app_user` keyed by `(issuer, subject)`. Unverified identities receive only the restricted authentication state needed to display the verification-required outcome; full application access requires a verified email. Never use email as the stable key or automatically merge accounts.

```mermaid
sequenceDiagram
  actor U as User
  participant W as Next.js
  participant A as FastAPI
  participant I as OIDC provider
  participant D as PostgreSQL
  U->>W: Select create account / sign in
  W->>A: Start authentication with safe local return path
  A->>A: Create one-time state, nonce, PKCE verifier and browser binding
  A->>D: Store short-lived, encrypted OIDC transaction
  A-->>U: Redirect to provider (challenge only)
  U->>I: Authenticate / register if enabled
  I-->>U: Redirect with authorization code
  U->>A: Callback(code, state)
  A->>A: Consume browser-bound state; exchange code; validate issuer, audience, signature, nonce, time
  A->>D: Resolve issuer+subject; provision/update minimal local identity
  A->>D: Store only hashed opaque session identifier
  A-->>U: Set HttpOnly session cookie; redirect to safe local path
```

### Login

Login and registration use the same flow; the local Keycloak adapter adds the provider-supported registration action only for registration. For an existing `(issuer, subject)`, resolve the local user and issue a fresh session, revoking the browser's prior session when present. Email changes update display data and never create or link an identity. Reject disabled/deleted local accounts even if the provider authenticates them. Redirect destinations are allowlisted relative paths; absolute, scheme-relative, backslash, and control-character destinations are rejected.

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
    A->>D: Update sliding idle expiry without extending absolute lifetime
    A-->>U: Response; refresh cookie expiry
  else expired or revoked
    A-->>U: 401 generic unauthenticated response; clear cookie
  end
  U->>A: POST /api/v1/auth/logout (CSRF protected)
  A->>D: Revoke current session
  A-->>U: 204 and expire cookie
```

Use a 30-minute sliding idle timeout and 12-hour absolute lifetime. Renew idle expiry on authenticated requests without extending the absolute limit. Rotate to a new random identifier on successful authentication/reauthentication; do not accept or upgrade a pre-authentication session identifier. Logout revokes the application session and clears the cookie; it does not promise to terminate Keycloak's SSO session. Do not persist ID/access/refresh tokens to support provider logout.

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

Keycloak enforces email verification and owns recovery/password changes. Use Mailpit for local email inspection/testing; never send test email to a paid/external provider. The application must not reveal provider errors or account-existence details. Keycloak brute-force defenses and bounded application auth endpoints protect credential abuse; production edge rate limiting remains a deployment prerequisite.

## 4. Database model

The F01 identity/session tables below are approved for implementation. Keep application and Keycloak data in separate databases/roles on the local PostgreSQL service. Migrations remain explicit; application startup must never run them. Candidate-profile tables are not part of F01.

| Table | Key fields and constraints | Purpose |
|---|---|---|
| `app_user` | `id UUID PK`; `email TEXT`; `email_verified BOOLEAN`; `status CHECK` (`active`/`disabled`); `created_at`; `updated_at`; optional `disabled_at` | Minimal local principal and mutable display email. Email is not unique and is never an identity key. No credentials are stored. |
| `external_identity` | `id UUID PK`; `user_id UUID FK`; `issuer TEXT`; `subject TEXT`; `created_at`; `UNIQUE(issuer,subject)`; index on `user_id` | Provider-independent mapping. Store the exact configured issuer and immutable subject; account linking by email is prohibited. |
| `app_session` | `id UUID PK`; `user_id UUID FK`; `token_digest BYTEA UNIQUE`; `csrf_digest BYTEA`; `created_at`; `last_seen_at`; `idle_expires_at`; `absolute_expires_at`; `revoked_at`; indexes on `(user_id, revoked_at)` and expiry | Opaque server-side application session. Store only a SHA-256 digest of a high-entropy random cookie secret and CSRF token. Enforce 30-minute idle and 12-hour absolute expiry. Do not store IP/user-agent or provider tokens. |
| `oidc_login_transaction` | `id UUID PK`; `state_digest BYTEA UNIQUE`; `browser_binding_digest BYTEA`; `encrypted_session_data BYTEA`; `return_path TEXT`; `created_at`; `expires_at`; expiry index | Single-use, browser-bound OIDC state/nonce/PKCE transaction; the short-lived Authlib session data containing the verifier is authenticated-encrypted and removed atomically before exchange. No token response is persisted. |
| `auth_rate_limit_window` | `key_digest BYTEA PK`; `window_started_at`; `request_count`; expiry index | Short-lived hashed keys for bounded application auth-start/callback rate limiting; no raw client IP is stored; stale rows are purged opportunistically. |
| `candidate_profile` | `id UUID PK`; `owner_user_id UUID NOT NULL FK app_user(id)`; nullable `full_name`, `headline`, `location_country`, `location_city`, `requires_visa_sponsorship`; timestamps; `UNIQUE(owner_user_id)`; `UNIQUE(id,owner_user_id)` | One owner profile; null sponsorship means unknown. Fields are bounded and were excluded from F01. |
| `candidate_fact` | `id UUID PK`; `profile_id`, `owner_user_id`; allowlisted `fact_type`; `label`, nullable `detail`; immutable `provenance`; `confirmation_state`, nullable `confirmed_at`; timestamps; `UNIQUE(id,owner_user_id)`; composite owner/profile FK | Candidate claims with explicit provenance and confirmation; no arbitrary JSON. Candidate confirmation is not independent evidence verification. |
| `evidence_record` | `id UUID PK`; `profile_id`, `owner_user_id`; allowlisted `evidence_type`; `title`, nullable `summary` and HTTPS-only `reference_url`; timestamps; `UNIQUE(id,owner_user_id)`; composite owner/profile FK | Bounded metadata references only, never fetched. Binary storage, malware scanning and production retention remain open. |
| `fact_evidence` | `(fact_id, evidence_id) PK`; `owner_user_id`; composite FKs to fact and evidence with the same owner | Many-to-many support links; prevents linking another user's evidence to a fact. |

M02-F02 added a structural-only migration for the four profile tables, containing IDs, owner/profile/relationship keys, `created_at`, constraints and indexes only. F03A separately extends these tables as described below. The F01 `UNIQUE(issuer, subject)` remains unchanged.

Use restrictive deletes for application users/sessions. Expired OIDC transactions, sessions, and rate-limit windows are removed through bounded cleanup; expiration is enforced at lookup even if cleanup has not yet run. Do not add a generic JSON profile or arbitrary evidence upload surface without separately approved field, size, content, and retention controls.

```mermaid
erDiagram
  APP_USER ||--o{ EXTERNAL_IDENTITY : maps
  APP_USER ||--o{ APP_SESSION : owns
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
    bytes csrf_digest
    timestamp absolute_expires_at
    timestamp revoked_at
  }
  OIDC_LOGIN_TRANSACTION {
    uuid id PK
    bytes state_digest
    bytes browser_binding_digest
    bytes encrypted_session_data
    timestamp expires_at
  }
  AUTH_RATE_LIMIT_WINDOW {
    bytes key_digest PK
    timestamp window_started_at
    integer request_count
  }
```

The F01 uniqueness constraint on `(issuer, subject)` is the concurrency boundary that prevents duplicate local identities.

F03A extends the F02 structural tables with approved bounded profile fields, fact type/label/detail/provenance and confirmation, and evidence type/title/summary/HTTPS reference. Revision `f03a24c1b895` refuses migration if existing structural facts or evidence lack required values; it never invents them. The backend never fetches a reference URL. Candidate confirmation is a user assertion, not independent evidence verification; evidence sufficiency remains undecided. Local-MVP deletion hard-deletes owner-scoped joins and records transactionally; production retention/soft-delete remains open.

## 5. F01 API contract

F01 implements only the identity/session endpoints in the following table. FastAPI/Pydantic defines the concrete schemas and status codes, OpenAPI is regenerated, and the shared TypeScript client remains the only frontend API contract.

| Endpoint | Authentication | Purpose / responses |
|---|---|---|
| `GET /api/v1/auth/oidc/start?mode=login\|register` | Anonymous | Initiate provider redirect; bind a one-use transaction to the browser and validate the safe return path. `302` to provider or fixed browser-error redirect. |
| `GET /api/v1/auth/oidc/callback` | OIDC callback + transaction cookie | Atomically consume browser-bound state, validate the OIDC response, resolve/provision identity and set the application session. `302` to application or fixed browser-error redirect. Never echo provider errors or tokens. |
| `GET /api/v1/auth/me` | Session | Return local user ID, mutable email, email-verification state, and account status only. `200`, `401`, `503`. |
| `GET /api/v1/auth/csrf` | Session | Return a session-bound synchronizer CSRF token for unsafe requests. `200`, `401`, `503`. |
| `POST /api/v1/auth/logout` | Session + CSRF + exact Origin | Revoke current session and expire cookie. `204`, `401`, `403`, `503`. |

Registration and password recovery are provider-controlled; the application exposes neither password nor account-recovery endpoints. The registration query option only starts Keycloak's configured self-registration flow.

For browser navigation errors, the fixed redirect targets the configured web origin with only `auth_error=invalid`, `unavailable`, or `rate_limited`. Rate-limited redirects retain `Retry-After`. The homepage maps these codes to fixed messages and a retry action; unknown values are ignored.

### Candidate-profile API

The following F03A profile, fact and evidence routes are separate from F01. All reads require a verified principal; all writes additionally require session CSRF and exact Origin. The generated OpenAPI contract is authoritative.

| Endpoint | Authentication | Purpose / responses |
|---|---|---|
| `GET /api/v1/profile` | Session | Return the owner's profile. `200`, `404`, `401`. |
| `PUT /api/v1/profile` | Session + CSRF | Create/update only approved profile fields. `200`, `201`, `401`, `403`, `422`. |
| `GET /api/v1/profile/facts` | Session | List facts for current owner only. `200`, `401`. |
| `POST /api/v1/profile/facts` | Session + CSRF | Create a fact with provenance and default unconfirmed state. `201`, `401`, `403`, `404`, `422`. |
| `GET /api/v1/profile/facts/{fact_id}` | Session | Read owned fact; foreign resource is indistinguishable from absent. `200`, `404`, `401`. |
| `PATCH /api/v1/profile/facts/{fact_id}` | Session + CSRF | Update owned fact; changing confirmation state or evidence links is explicit. `200`, `404`, `401`, `422`. |
| `DELETE /api/v1/profile/facts/{fact_id}` | Session + CSRF | Hard-delete owned fact and its links for local MVP. `204`, `404`, `401`, `403`. |
| `GET /api/v1/profile/evidence` | Session | List metadata references only. `200`, `401`. |
| `POST /api/v1/profile/evidence` | Session + CSRF | Add bounded metadata only; no upload. `201`, `401`, `403`, `404`, `422`. |
| `DELETE /api/v1/profile/evidence/{evidence_id}` | Session + CSRF | Hard-delete owned reference and its links for local MVP. `204`, `404`, `401`, `403`. |

F03A also adds `DELETE /api/v1/profile`, `GET`/`PATCH /api/v1/profile/evidence/{evidence_id}`, `GET /api/v1/profile/facts/{fact_id}/evidence`, and `PUT`/`DELETE /api/v1/profile/facts/{fact_id}/evidence/{evidence_id}`. Writes are CSRF/Origin protected; links are idempotent on PUT. All private responses use `Cache-Control: no-store`; missing and foreign-owned IDs have identical 404 bodies. No upload endpoint is implemented.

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

F01 frontend scope:

- Login and registration entry points that redirect to the backend-start endpoint.
- Authenticated-user display using `/api/v1/auth/me`; show a verification-required state for unverified email.
- Logout using the generated client and in-memory CSRF token; never invoke provider logout implicitly.
- Loading, generic unavailable, and safe authentication-error states. Do not display provider exception text.

The UI obtains current state from the authenticated `me` endpoint; client state is a convenience, never authorization. A `401` clears in-memory user/CSRF state and presents session-expired UX. Do not place bearer, ID, refresh, session, or CSRF tokens in `localStorage`/`sessionStorage`. Keep API requests through the generated shared API client with credentialed requests only to the configured API origin.

```mermaid
flowchart TD
  Nav[Open application] --> Me[GET auth/me via typed client]
  Me -->|200 and verified| Render[Render authenticated identity]
  Me -->|200 and unverified| Verify[Show email verification required]
  Me -->|401| Login[Show sign-in / session expired]
  Me -->|network or 5xx| Retry[Safe generic unavailable state]
```

## 7. Security, privacy, and operations

### Authentication/session

- Use maintained Authlib OIDC client support for Authorization Code + PKCE (`S256`); generate high-entropy, one-use `state`, `nonce`, and verifier. Validate exact redirect URI, issuer, audience, signature, nonce, `exp`, `iat`, and allowed signing algorithms; fail closed on invalid claims or key metadata.
- The public OIDC client has no client secret. Store only short-lived Authlib authorization state, including the PKCE verifier, in an authenticated-encrypted database transaction bound to a separate one-use browser cookie; atomically consume it before token exchange. Do not persist ID/access/refresh tokens. Keep the encryption key in the ignored local environment and production secrets manager if production is later approved.
- Bound provider metadata, key, and token network calls to three seconds. Cache provider metadata/JWKS as supported by Authlib; ordinary session lookup must not call Keycloak.
- Use an opaque random session cookie; store only its digest and a session-bound CSRF digest. Set `HttpOnly`, `SameSite=Lax`, no broad Domain, and `Secure` in production. Enforce 30-minute idle and 12-hour absolute expiry; rotate on successful authentication/reauthentication; revoke on logout and clear the cookie.
- Require a session-bound synchronizer CSRF token and exact `Origin` for state-changing requests; SameSite alone is not the only control. Set credentialed CORS only for the exact local web origin and never use wildcard origins with cookies.
- Prevent open redirect, callback replay, login CSRF, fixation, session reuse after logout, and account-linking attacks. The state cookie binds a callback to the browser that initiated it.
- Require verified email for full application access. A restricted authentication state may show verification status and permit logout only; every future business endpoint must use the verified-principal guard.

### Authorization and privacy

- Derive owner ID only from validated session; require owner-scoped reads, writes, deletes, and relationship checks at every API/repository boundary.
- Add two-user negative tests for object, nested child, evidence attachment, update, delete, export, and guessed-ID paths. Do not rely on obscurity/UUIDs.
- Minimize identity claims and profile collection. Store only the mutable email needed for the current-user display and its verified flag; it is not unique and is never the identity key. F01 creates no profile/evidence tables. Never put evidence contents in logs.
- Retention, export, deletion, backup expiration, incident response, data residency, evidence-file storage, and lawful basis require explicit policy review before handling real user data.
- Treat provider claims and user-submitted evidence as untrusted input. Validate sizes, encodings, allowed types, content, and rendering. Escape user text; use CSP and avoid unsafe HTML.

### Abuse protection and observability

- Enable Keycloak brute-force protection. Limit auth-start to 10 requests/minute per direct peer IP, callbacks to 20 requests/minute per direct peer IP, and active OIDC transactions to 3 per browser binding. Use a 60-second fixed window, keep only HMAC-derived client keys (never raw IP addresses), purge counters after 10 minutes, and return a bounded `Retry-After`. Ignore forwarded-IP headers unless an explicitly trusted proxy is configured. Production still requires independently configured edge rate limiting and trusted-proxy rules. No CAPTCHA bypass or automated user-account probing.
- Registration/recovery UI and responses must not reveal whether an email/account exists if those endpoints are enabled. Apply generic timing/messages and bounded retries.
- Log only outcome categories and non-sensitive correlation IDs. Do not log request query strings on auth callbacks or provider exception payloads; redact codes, state, nonce, verifier, cookies, tokens, email, and evidence. Disable or explicitly redact ASGI access logging for auth callback URLs. No privileged application roles are introduced in F01; require MFA before adding such roles.
- Add dependency/audit checks through the existing CI workflow; do not print secret-scanner findings containing candidate material.

## 8. Feature roadmap and acceptance gates

Effort estimates are engineering person-days, not calendar commitments; they assume an approved OIDC provider, one web client, no evidence file upload, and the M01 foundation. Total core estimate: **22–34 person-days** including security/integration/handover. Provider operations, production deployment, email delivery, legal/privacy review, verification/recovery UX, and evidence storage are excluded until scope is approved.

| Feature | Objective and dependencies | Expected implementation areas | Acceptance / negative scenarios | Effort |
|---|---|---|---|---|
| M02-F01 — Identity and sessions | Implement the owner-approved local Keycloak/OIDC identity boundary and server-side sessions; depends on M01 and ADR-11. | Backend Authlib adapter, validated config, identity/session/transaction/rate-limit schema and migration, Keycloak/Mailpit Compose configuration, OpenAPI/generated client, login/register/me/logout UI. No profile endpoints/tables. | Real local registration, email verification, login, mapping/concurrency, session expiry/rotation/revocation/logout, CSRF/Origin, rate limits, provider/DB outage and recovery, redaction, generated contract, and M01 regression checks. Mock and real-provider evidence must be reported separately. | 8–12 days |
| M02-F02 — Authorization and isolation | Enforce ownership across application resources; depends on F01 and approved ownership constraints. | Auth dependency/principal; owner-scoped repositories; constraints; authorization tests; audit/redaction behavior. | Two users cannot read/update/delete/link each other's profile/fact/evidence with direct or nested IDs; absent vs foreign IDs safe; unauthenticated requests denied; concurrent session revocation honored; DB foreign keys reject cross-owner link. | 4–6 days |
| M02-F03 — Candidate profile and facts | Manage approved candidate profile fields and evidence references; depends on F01/F02 and approved field/evidence/retention policy. | Profile/fact/evidence services, schemas, migration, routes, generated TS client, web profile pages. | Valid CRUD; invalid field/type/size rejected; facts preserve provenance and verification state; unverified fact is never presented as verified; evidence belongs to same owner; delete/update semantics follow retention policy; OpenAPI drift and frontend tests. | 7–11 days |
| M02-F04 — Security, integration, and handover | Release gate across F01-F03; depends on all prior features. | CI tests and reports, dependency/secret scans, operator docs, threat-model/test-evidence updates. | Full backend/frontend suite, isolated migrations, OIDC negative suite, two-user isolation, CSRF/CORS/session abuse checks, runtime secret redaction, fresh-clone startup; complete Local MVP acceptance matrix; owner approval with residuals explicitly recorded. Production readiness remains separately gated. | 3–5 days |

Definition of done for every feature: owner-approved criteria; migration tested on an isolated database and rollback behavior documented; typed FastAPI/OpenAPI contract synchronized; no generated file manually edited; positive and negative tests; security/privacy review for changed boundaries; lockfiles reproducible; docs/traceability updated with actual commands and evidence; no unapproved product behavior.

## 9. Acceptance/test strategy

The IDs below define acceptance checks. For recorded evidence and criterion-by-criterion statuses, including partial criteria, see [TRACEABILITY](../../planning/TRACEABILITY.md#m02-planning-and-approval-history). F02 and F03A are merged; F03B merged via PR #15. M02 is closed for Local MVP with the owner-approved exceptions below. CI evidence must distinguish mocked/unit, isolated PostgreSQL, real local Keycloak end-to-end, fresh-clone, Docker, performance, and hosted results.

| Test ID | Acceptance |
|---|---|
| TC-M02-F01-01 | Real local Keycloak registration/login with verified email provisions one local user keyed by exact issuer+subject; repeat login reuses it; email changes never link or duplicate identities. |
| TC-M02-F01-02 | Missing/replayed/browser-unbound state, nonce, PKCE verifier, issuer, audience, signature, expiry/time claims, redirect URI, or disallowed algorithm fails closed with generic output. |
| TC-M02-F01-03 | Unverified email cannot access full application functionality; the restricted state displays verification-required and permits only authentication status/logout. |
| TC-M02-F01-04 | Concurrent first-login callbacks for one issuer+subject create exactly one local user and identity mapping. |
| TC-M02-F01-05 | Session cookie is random/opaque, HttpOnly, SameSite=Lax, Secure in production, host-only, bounded, and absent from URLs/browser storage/logs; DB stores only its digest. |
| TC-M02-F01-06 | Successful login/reauth rotates the session; idle expiry is 30 minutes, absolute lifetime is 12 hours, revocation/logout invalidate immediately, and renewal never extends the absolute limit. |
| TC-M02-F01-07 | Authenticated `/me` returns only the safe local identity summary; missing/expired/revoked sessions receive generic 401 and database failure receives generic 503. |
| TC-M02-F01-08 | Unsafe requests reject missing/invalid CSRF token and incorrect/missing Origin; exact credentialed CORS accepts only the configured web origin. |
| TC-M02-F01-09 | Keycloak unavailable during login produces a bounded generic failure; existing local sessions do not call Keycloak; service recovery restores new login. |
| TC-M02-F01-10 | Application database outage fails authentication safely and recovers after service restoration; `/health/live` stays independent. |
| TC-M02-F01-11 | Registration and verification email are captured by local Mailpit only; password recovery remains provider-managed and no paid/external email is used. |
| TC-M02-F01-12 | Keycloak brute-force protection and short-lived application auth-start/callback rate limits enforce documented limits without storing raw client IP. |
| TC-M02-F01-13 | Callback codes/state, verifier, cookies, tokens, email, provider error payloads, and database exceptions do not appear in application or access logs/responses. |
| TC-M02-F01-14 | Browser UI covers login, registration, authenticated identity, unverified status, logout, session expiry, loading, generic failure and unavailable states without browser token storage. |
| TC-M02-F01-15 | OpenAPI and generated TypeScript client include explicit auth success/error contracts; deterministic generation and stale-contract checks pass. |
| TC-M02-F01-16 | Explicit isolated migration upgrade twice and downgrade pass; startup never migrates; Keycloak database is separate and the existing application volume/data remains unchanged. |
| TC-M02-F01-17 | Expired OIDC transactions, app sessions and rate-limit windows are enforced at lookup and removed by bounded cleanup. |
| TC-M02-F01-18 | Session lookup overhead and request latency are measured; ordinary authenticated requests make no provider network call and provider calls have bounded timeouts. |
| TC-M02-F01-19 | Real local browser-mediated Keycloak registration, Mailpit verification, login, `/me`, logout, and post-logout rejection pass with synthetic credentials; mocked tests are not reported as this evidence. |
| TC-M02-F01-20 | Existing M01 backend, frontend, readiness, contract, health, migration and Compose regression coverage remains passing. |
| TC-M02-F01-21 | Compose starts backend, web, PostgreSQL, Keycloak and Mailpit with exact loopback-only host ports, internal-only SMTP/management ports, separate Keycloak database/role, read-only roots, least capabilities, no-new-privileges, and no committed secrets; the pre-existing PostgreSQL volume/data remains unchanged. |
| TC-M02-F01-22 | Clean-checkout locked Python/pnpm setup, deterministic OpenAPI generation, dependency audits, secret scanning and documented startup instructions succeed without lockfile drift or global installs. |
| TC-M02-F02-01 | Two independent users cannot read/write/delete one another's profile, fact, evidence, or links through any API identifier; direct and nested-ID attacks return safe results. |
| TC-M02-F02-02 | Unauthenticated, expired, revoked, and CSRF-invalid requests are rejected; changing Origin/CORS and cookie credentials follows exact configured policy. |
| TC-M02-F02-03 | Database unique/composite foreign keys reject duplicate `(issuer, subject)` and cross-owner evidence/fact relationships. |
| TC-M02-F03-01 | Profile/fact CRUD accepts only approved fields and preserves owner, provenance, and explicit candidate-confirmation state. |
| TC-M02-F03-02 | For Local MVP, `candidate_confirmed` facts may be used downstream only when clearly labeled as candidate-confirmed and distinct from independent verification; attaching evidence never silently changes confirmation. Formal evidence-sufficiency rules are deferred to M04/M06. |
| TC-M02-F03-03 | Local hard-delete satisfies M02 MVP; foreign-owner evidence is never enumerable or linkable. Production retention, soft-delete, and object-storage policy are deferred to pre-production hardening. |
| TC-M02-F04-01 | `pnpm api:check` passes for current generated contracts; stale OpenAPI or TypeScript outputs fail CI without automatic rewriting. |
| TC-M02-F04-02 | Isolated `alembic upgrade head` twice and documented downgrade/rollback checks pass; startup does not execute migrations. |
| TC-M02-F04-03 | Fresh isolated Compose and clean-checkout setup use synthetic secrets, preserve existing development volume, and satisfy tested container controls. |
| TC-M02-F04-04 | Dependency audit, secret scan, backend quality/tests, frontend type/build/tests, and review/handover evidence pass; production readiness remains separately gated. |
| TC-M02-F04-05 | No candidate payment collection, candidate charge path, or unapproved paid identity service is introduced; owner-funded R01 behavior remains intact. |

Avoid tests that use real candidate data or live provider accounts. Prefer a disposable local provider/test realm and synthetic identities; isolate databases and preserve existing Docker volumes.

## 10. Decision log and explicit exclusions

### M02 Local MVP closure decisions

The owner approved M02 closure for the Local MVP after the final Gate A and isolated PostgreSQL Gate B checks recorded in [TEST_REPORT](../handover/TEST_REPORT.md). This closure does not claim production readiness, complete browser validation, real-Keycloak retesting during F04, or completion of product requirements R01–R14/R06C.

- `TC-M02-F03-02`: `candidate_confirmed` facts are eligible for downstream Local MVP use only when explicitly labeled as candidate-confirmed and distinguished from independent verification. Formal evidence-sufficiency rules are deferred to M04/M06.
- `TC-M02-F03-03`: local hard-delete satisfies M02 MVP. Production retention, soft-delete, and object-storage policy remain pre-production hardening decisions.
- `TC-M02-F01-16` and `TC-M02-F01-21`: the owner accepts the historical absence of a pre-start volume snapshot as a documented residual waiver. No protected volume was accessed for this gate; isolated tmpfs/fresh-project verification is the baseline going forward. The historical data state is not asserted as proven.
- F03B offset pagination with frontend deduplication/drift detection and non-atomic profile PUTs are accepted for single-user Local MVP. Manual live-browser smoke against the merged F03B UI remains deferred and was not performed or claimed by this gate.

Owner-approved for F01: OIDC Authorization Code + PKCE (`S256`); local Keycloak with self-registration and verified-email gating; provider-managed passwords/recovery; opaque server-side PostgreSQL sessions with a hashed random identifier, 30-minute idle and 12-hour absolute lifetime; session rotation/revocation; `(issuer, subject)` identity mapping without email linking; optional standard-user MFA and mandatory MFA before privileged application roles; local-only Mailpit; isolated Keycloak database/role; Docker Compose; no paid/cloud services.

Explicitly deferred: production identity provider, hosting region, retention periods, backup/restore obligations, production availability target, binary evidence storage, account export/deletion, and privileged-role design. The owner later approved the bounded F03A vocabulary and local profile hard deletion; this is not a production retention policy. No privileged application roles or candidate-profile features were implemented in F01. Require separate approval before production deployment or later M02 features.

Not included in F01: authorization/profile CRUD, candidate facts/evidence, matching or job eligibility, job ingestion, resume tailoring, application approval/submission, RAG, learning, interview preparation, email reading/sending, desktop automation, paid provider setup, or production deployment. F02/F03A migrations were separately authorized later. M04 remains dependent on M02 and M03; M03 public collection must not read private candidate profile repositories.
