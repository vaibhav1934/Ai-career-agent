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

## M02 identity/profile planning controls

The proposed identity-specific flows and tests are in `docs/lld/M02_IDENTITY_PROFILE.md`; they are not yet approved or implemented. The planning baseline requires OIDC callback validation, opaque server-side sessions, CSRF/Origin checks for state-changing requests, server-side owner scoping on every resource operation, composite ownership constraints, and redaction of tokens, codes, cookies, and evidence. Provider choice, MFA, registration/recovery, profile vocabulary, evidence storage, account deletion/export, retention, and data region remain explicit owner decisions. Do not treat successful identity-provider authentication as authorization to access another user's application data.

## F02 local container controls
- Keep the PostgreSQL credential in ignored, project-local `.env`; commit only the replace-me `.env.example`.
- Publish web/backend ports only on `127.0.0.1`; publish no PostgreSQL port.
- Place PostgreSQL on an internal network shared only with the backend; web has no direct database-network attachment.
- Persist only in the named local-development volume; do not delete it as part of normal `docker compose down`.
- Pin official base/container images by verified digest.
Verification: rendered Compose config, Git ignore checks, daemon/container smoke tests and volume recreation tests.

## F02-LOW-01 local container hardening
- The original local Compose services relied on Docker defaults for writable root filesystems and privileges. That is a defense-in-depth weakness after an initial compromise, not a demonstrated remote exploit. Loopback-only ports, the private DB network and non-root application processes reduced the original development exposure.
- Local Compose now uses read-only root filesystems, drops all capabilities and enables `no-new-privileges`. PostgreSQL adds `CHOWN`, `DAC_OVERRIDE`, `SETGID` and `SETUID` for its official root-starting entrypoint and existing-volume handling; tested steady-state PID 1 has no effective capabilities and is non-root.
- Writable mounts are deliberately limited to PostgreSQL data and disposable `/tmp`, PostgreSQL socket and web `.next` tmpfs mounts. These mounts remain writable after a compromise, and container hardening does not replace authentication, isolation, patching or host security.
- The repository-controlled `scripts/f03_hardening_validation.ps1` verifies configuration, actual runtime privileges, startup, isolated persistence, migration, outage and recovery. The local Compose correction is implemented and tested; production deployment does not yet exist and must separately verify equivalent controls, secrets, TLS and backup/restore before release.
