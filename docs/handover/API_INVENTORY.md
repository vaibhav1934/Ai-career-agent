# API Inventory

### M04 match APIs — merged

- `POST /api/v1/job-matches` requires a verified session, CSRF token and exact Origin. It creates a bounded snapshot and returns its creation time, expiry and rubric.
- `GET /api/v1/job-matches/{run_id}/jobs` and `GET /api/v1/job-matches/{run_id}/jobs/{job_id}` require a verified owner. Reads enforce expiry and exclude revoked sources; absent, foreign and expired resources return a generic 404. Detail includes expiry but not creation time.
- Private responses are no-store. Snapshot findings and current catalog data are separate; candidate assertions and evidence references are not independently verified. CORS exposes `Retry-After` and `X-Request-Id` to the web origin (backend-tested; no live-browser check).

### M03-F01 catalog APIs — local implementation, review pending

- `GET /api/v1/jobs`: verified session; `limit` 1–100 (default 50), optional UUID `after` and `source_id`, and `status` (`active` by default, `stale`, or `removed`). Returns `{items, next_after}` in UUID order. Cursor pagination is not a snapshot under concurrent changes.
- `GET /api/v1/jobs/{job_id}`: verified session; public job text, source attribution and observation freshness, or generic 404. Unsafe source URLs are null. Disabled or revoked sources are not published.
- Both routes use no-store responses, generic validation/database/unhandled errors, and the existing credentialed CORS policy. There is no catalog mutation API, source-list API, live egress or operator trigger in F01. OpenAPI and TypeScript are generated, not manually edited.

Local test evidence is in [TEST_REPORT](TEST_REPORT.md); independent review and merge remain pending.

FastAPI remains the API contract source of truth. The canonical generated OpenAPI document is `packages/contracts/openapi.json`; generated TypeScript types are in `packages/api-client/src/generated.ts`. The reusable `@ai-career-agent/api-client` exports a typed client.

Implemented M01 health endpoints:
- `GET /health/live`: HTTP 200 `HealthOkResponse` (`{"status":"ok"}`), independent of database availability.
- `GET /health/ready`: HTTP 200 `HealthOkResponse` or generic HTTP 503 `HealthUnavailableResponse` (`{"status":"unavailable"}`); no credentials or internal details are exposed.

Generation and drift checks: `pnpm api:generate` and `pnpm api:check`. Request bodies and parameters are absent for both GET routes.

The health endpoints remain available for service probes and regression checks. The F01 homepage no longer displays backend readiness; it renders the minimal login/session experience and treats authentication API failures as a generic unavailable state. This preserves the health API contracts without coupling user authentication UI to the readiness widget.

F06 clean-clone validation confirmed the OpenAPI and TypeScript outputs are current, stale-output checks fail, and the readiness integration cases preserve the documented endpoint behavior. F06 made no API or generated-contract changes. External API compatibility/versioning policy remains undefined.

### M02-F01 identity APIs — implemented

FastAPI/Pydantic defines the auth contracts; `packages/contracts/openapi.json` and `packages/api-client/src/generated.ts` are generated outputs. The shared typed client uses credentialed requests. The implemented routes are:

| Endpoint | Authentication | Purpose / responses |
|---|---|---|
| `GET /api/v1/auth/oidc/start?mode=login\|register` | Anonymous | Begin OIDC Authorization Code + PKCE; safe local return path; `302` to provider or fixed browser-error redirect. |
| `GET /api/v1/auth/oidc/callback` | One-time browser-bound OIDC transaction | Validate provider response and verified identity; provision/reuse local user and rotate app session; `302` to application or fixed browser-error redirect. |
| `GET /api/v1/auth/me` | Application session | Return local user ID, email, verification state and status; `200`, generic `401`/`503`. |
| `GET /api/v1/auth/csrf` | Application session | Return in-memory synchronizer token for logout; `200`, generic `401`/`503`. |
| `POST /api/v1/auth/logout` | Session + CSRF + exact Origin | Revoke local session and clear cookie; `204`, generic `401`/`403`/`503`. |

Authlib validates OIDC state/nonce/PKCE and token claims through the configured issuer; the application additionally checks the issuer and required user claims. Password, email verification and password recovery remain Keycloak-controlled. App logout does not promise Keycloak SSO logout. F01 itself introduced no profile endpoints or business routes. Contract generation, stale-output checks, frontend typecheck and production build passed locally; full F01 acceptance evidence and remaining protocol/UI gaps are tracked in `planning/TRACEABILITY.md`.

Browser-error redirects target only the configured web origin with `?auth_error=invalid`, `unavailable`, or `rate_limited`; rate-limited redirects retain `Retry-After`. No provider or input detail is forwarded. A 401 for a supplied invalid session clears its cookie; unrelated JSON API errors remain unchanged.

### M02-F03A profile APIs

The F03A backend, merged at `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`, adds `/api/v1/profile`: `GET`, `PUT`, `DELETE`; `/facts` and `/evidence`: `GET`, `POST`; and `/facts/{fact_id}` and `/evidence/{evidence_id}`: `GET`, `PATCH`, `DELETE`. Fact evidence is listed by `GET /facts/{fact_id}/evidence` and linked/unlinked with `PUT`/`DELETE /facts/{fact_id}/evidence/{evidence_id}`. GET requires a verified session; writes additionally require session-bound CSRF and exact Origin. Lists are bounded. Missing and foreign-owned identifiers return the same no-store 404.

Inputs contain only the approved bounded profile/fact/evidence fields; evidence references are HTTPS metadata, never fetched or uploaded by the backend. Candidate confirmation is not independent evidence verification. Changes to fact content demote confirmation unless explicitly confirmed in that request; link changes never silently confirm. Local MVP deletion is hard delete; profile deletion removes its links, facts and evidence in one transaction. Production retention and deletion policy remain undecided.

F03B implements the local web UI against these existing typed contracts, including the owner-confirmed PUT link method. It adds no API or generated-contract changes and awaits independent review and owner approval.
