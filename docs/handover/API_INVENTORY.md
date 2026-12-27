# API Inventory

The FastAPI service includes the F03 foundation health routes.

Implemented M01 health endpoints:
- `GET /health/live`: database-independent liveness.
- `GET /health/ready`: shared-pool database readiness with generic unavailable responses.
