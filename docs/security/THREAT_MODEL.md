# Threat model (draft)
Assets: profile, resume, tokens, approvals, job provenance. Boundaries: web/API, API/database, desktop/API, desktop/portal, AI/external content.
| Threat | Control | Verification |
|---|---|---|
| Cross-tenant IDOR | Server-side owner checks | Two-user negative tests |
| Prompt injection | Treat external content as data; tool allowlists | Malicious fixture |
| SSRF | Approved source hosts, block private addresses and unsafe redirects | Network tests |
| Credential leakage | OS vault, redaction, secret scanning | Synthetic secret scan |
| Replay or stale approval | Hash, expiry, revocation, atomic execution claim | Race/replay tests |
| Duplicate external send | Reconcile uncertain result, no blind retry | Timeout simulation |
| Unauthorized scraping | Source permission registry, manual fallback | Adapter approval gate |
Privacy retention/deletion/export, hosting region and incident policy pending; do not use real user data until reviewed.

## M02-F01 owner-approved identity controls

F01 is authorized to implement the OIDC Authorization Code + PKCE (`S256`) flow through local Keycloak and a replaceable provider boundary. Validate state, browser binding, nonce, PKCE verifier, exact issuer/audience/redirect URI, signature and time claims. Require verified email for full application access; never link identities by email. Store only issuer+subject mapping and opaque server-side PostgreSQL sessions; hash session IDs, enforce 30-minute idle/12-hour absolute expiry, rotate on authentication, revoke on logout, and do not persist provider tokens.

Protect state-changing requests with synchronizer CSRF and exact Origin checks. Use exact credentialed CORS, local-only Mailpit, Keycloak brute-force controls, bounded application auth rate limits, short-lived encrypted OIDC transactions, and redacted/no-query-string auth access logs. Keycloak uses a dedicated database/role without changing the existing application volume. Standard-user MFA is optional; do not introduce privileged application roles in F01, and require MFA before adding them. Production identity provider, region, retention, backup, production rate-limit edge, and availability decisions remain open; no real user data or production deployment is approved.

## F02 local container controls
- Keep the PostgreSQL credential in ignored, project-local `.env`; commit only the replace-me `.env.example`.
- Publish web/backend/Keycloak/Mailpit UI ports only on `127.0.0.1`; publish no PostgreSQL, SMTP or Keycloak management port.
- Place PostgreSQL on the internal database network attached only to backend, Keycloak and its one-shot DB bootstrap; web has no direct database-network attachment.
- Persist only in the named local-development volume; do not delete it as part of normal `docker compose down`.
- Pin official base/container images by verified digest.
Verification: rendered Compose config, Git ignore checks, daemon/container smoke tests and volume recreation tests.

## F02-LOW-01 local container hardening
- The original local Compose services relied on Docker defaults for writable root filesystems and privileges. That is a defense-in-depth weakness after an initial compromise, not a demonstrated remote exploit. Loopback-only ports, the private DB network and non-root application processes reduced the original development exposure.
- Local Compose now uses read-only root filesystems, drops all capabilities and enables `no-new-privileges`. PostgreSQL adds `CHOWN`, `DAC_OVERRIDE`, `SETGID` and `SETUID` for its official root-starting entrypoint and existing-volume handling; tested steady-state PID 1 has no effective capabilities and is non-root.
- Writable mounts are deliberately limited to PostgreSQL data and disposable `/tmp`, PostgreSQL socket and web `.next` tmpfs mounts. These mounts remain writable after a compromise, and container hardening does not replace authentication, isolation, patching or host security.
- The repository-controlled `scripts/f03_hardening_validation.ps1` verifies configuration, actual runtime privileges, startup, isolated persistence, migration, outage and recovery. The local Compose correction is implemented and tested; production deployment does not yet exist and must separately verify equivalent controls, secrets, TLS and backup/restore before release.

## M02-F01 implementation evidence and residual risk

The F01 implementation adds Authlib OIDC, a public Keycloak client using PKCE S256, one-use browser-bound encrypted transactions, exact issuer+subject identity mapping, verified-email claims, opaque PostgreSQL application sessions, digest-only session/CSRF persistence, exact Origin/CSRF checks, auth rate limits and auth access-log filtering. The local realm requires verified email, enables brute-force protection and sends mail only to loopback-hosted Mailpit. No password, OIDC token, profile or evidence data is stored by the application.

Local test evidence includes 64 backend tests, isolated migration upgrade/downgrade, cookie and CSRF tests, generic database failures, real synthetic registration/verification/login/logout, PostgreSQL outage/recovery, runtime container inspection, and clean Python/JavaScript dependency audits. These results do not complete the acceptance matrix: issuer/audience/signature/time/algorithm negative cases, full callback log capture, Keycloak callback outage behavior, all unverified-user restrictions, exhaustive UI flows, fresh-clone reproducibility and hosted secret scanning remain partial or pending. See `planning/TRACEABILITY.md` and `docs/handover/KNOWN_ISSUES.md`.

The real registration flow succeeded, but the pinned Keycloak registration page emitted an `addEventListener` null browser-console error and displayed no password field; password setup used the provider-managed recovery flow. The error remains unresolved and should be reviewed before F01 closure. F01 has not received independent review or owner closure approval, and these local checks are not production security certification.
