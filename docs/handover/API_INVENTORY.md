# API Inventory

FastAPI remains the API contract source of truth. The canonical generated OpenAPI document is `packages/contracts/openapi.json`; generated TypeScript types are in `packages/api-client/src/generated.ts`. The reusable `@ai-career-agent/api-client` exports a typed client.

Implemented M01 health endpoints:
- `GET /health/live`: HTTP 200 `HealthOkResponse` (`{"status":"ok"}`), independent of database availability.
- `GET /health/ready`: HTTP 200 `HealthOkResponse` or generic HTTP 503 `HealthUnavailableResponse` (`{"status":"unavailable"}`); no credentials or internal details are exposed.

Generation and drift checks: `pnpm api:generate` and `pnpm api:check`. Request bodies and parameters are absent for both GET routes.
