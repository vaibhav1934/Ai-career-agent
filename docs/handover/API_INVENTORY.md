# API Inventory

FastAPI remains the API contract source of truth. The canonical generated OpenAPI document is `packages/contracts/openapi.json`; generated TypeScript types are in `packages/api-client/src/generated.ts`. The reusable `@ai-career-agent/api-client` exports a typed client.

Implemented M01 health endpoints:
- `GET /health/live`: HTTP 200 `HealthOkResponse` (`{"status":"ok"}`), independent of database availability.
- `GET /health/ready`: HTTP 200 `HealthOkResponse` or generic HTTP 503 `HealthUnavailableResponse` (`{"status":"unavailable"}`); no credentials or internal details are exposed.

Generation and drift checks: `pnpm api:generate` and `pnpm api:check`. Request bodies and parameters are absent for both GET routes.

The Next.js homepage consumes `/health/ready` through the shared generated-type API client, with a two-second native abort timeout. Only a validated HTTP 200 `{"status":"ok"}` is displayed as `ok`; upstream errors and invalid responses produce the fixed `unavailable` label without displaying URL or error details. Local default base URL is loopback; Compose explicitly sets `http://backend:8000`.

F06 clean-clone validation confirmed the OpenAPI and TypeScript outputs are current, stale-output checks fail, and the readiness integration cases preserve the documented endpoint behavior. F06 made no API or generated-contract changes. External API compatibility/versioning policy remains undefined.

### M02 API planning — not implemented

The proposed identity and candidate-profile endpoints, auth requirements, status codes, and ownership rules are documented in `docs/lld/M02_IDENTITY_PROFILE.md`. They are not current routes or generated contracts. If approved, implement schemas in FastAPI, regenerate OpenAPI and the TypeScript client, and retain the existing drift checks; do not hand-edit generated files. No identity API has been added to the M01 inventory.
