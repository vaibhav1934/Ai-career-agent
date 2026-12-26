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
