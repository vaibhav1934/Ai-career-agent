# Implementation Status

M01-F01 and M01-F02 are implemented and verified. M01-F02 has owner approval.

M01-F03 is implemented and owner-approved for closure on 28 December 2026 at commit `78a17f96aaed091a27b414af2d0d51da9a72bfb0`; it was merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`. The owner confirmed independent static review and approved proceeding based on that review and recorded runtime evidence. Historical review findings and corrective evidence remain in REVIEW_REPORT and TEST_REPORT; this status update does not claim those runtime checks were rerun during closure.

M01-F04 core implementation is commit `5240e386977a3d0722e42b0b9d76a34715144076` on `feature/m01-f04`, based on the clean F03 merge. Final targeted frontend and Docker hardening is pushed commit `cac74a1fb8e34d15bbab85805ddd68c27e0bcb76`. Scope is deterministic FastAPI OpenAPI export, generated TypeScript types, a reusable `openapi-fetch` client, Next.js integration, drift detection, and the F04 acceptance matrix in the M01 LLD. It introduces no business endpoint, table, AI provider or later-feature behavior. The branch is pushed and F04 remains pending independent review and owner approval; it is not merged.

F02 implementation commit: `9bb9fa1a2a1f51718a5769a7c3477273508a1546`.

M01-F03 implementation commit: `e0bc2941b3624328ec080244ab224164834f7ef3`. Earlier corrections were committed as `9d18be5e066b8fd5ebf9898536237f6125a0d00b` on `feature/m01-f03`; subsequent single-flight, readiness I/O and security corrections build on that commit. See Git history for the current commit state.

The owner separately approved the short-lived resolver subprocess approach and the non-HTTPX primary timing driver; those design decisions were not themselves F03 closure approval. F03 closure approval is recorded above. The correction retains the existing engine, pool and single-flight guard. DNS tests force hostname resolution while separately testing numeric IPs. F02-LOW-01 is corrected for the existing local Compose deployment; any future production deployment requires its own verification. Historical Windows HTTPX failures remain documented as a secondary diagnostic; see TEST_REPORT and REVIEW_REPORT.

Final F03 engineering hardening after `7105ec7a50e42447e4dca592ba460a93c3bb8b9c` keeps that subprocess design but plans attempts in-process and resolves hostnames in a standard-library-only child, removes private Psycopg module imports from the resolver, constrains Psycopg to `>=3.3.11,<3.4`, adds override regression tests, and replaces Starlette's `TestClient` with httpx's `ASGITransport`. The owner approved proceeding; residual risks remain documented in KNOWN_ISSUES.

Implemented:
- Local Git repository initialization
- Project-local Python 3.13 environment
- Project pnpm workspace metadata
- F01 toolchain verification script
- Architecture and traceability updates
- PostgreSQL 17 Compose service and network/volume configuration
- Minimal FastAPI and Next.js container startup scaffolds

Not implemented:
- CI workflow
- Review-bundle generator
- Business modules

F03 health endpoints, DB session wiring and the empty baseline migration are implemented.

F04 core evidence: the original seven acceptance criteria passed. The OpenAPI and TypeScript outputs regenerated identically on two runs; drift checks and their stale-output negative controls behaved as expected; the schema test passed; frontend strict typecheck passed; Windows and Docker suites each passed 50 backend tests; isolated Compose/web/hardening/migration/outage-recovery checks passed; and the primary F03 acceptance passed all 1,600 requests under its unchanged 3,750 ms threshold. The final targeted resilience hardening adds TC-M01-F04-08, also validated; see TEST_REPORT and TRACEABILITY for commands, metrics and evidence boundaries.

F04 dependencies: `openapi-typescript` 7.13.0 (root development dependency) and `openapi-fetch` 0.17.0 (API-client package runtime dependency). No Python or AI-provider dependency was added.

Automatic CI invocation of contract drift checks and historical API compatibility enforcement are not included in F04; CI is in F05, and an external-consumer versioning policy remains undefined.

Final targeted hardening after the independent source review added a two-second native timeout and safe runtime response validation/fallback to the server-rendered homepage. It also corrected Next.js dev startup under the existing read-only container policy by placing its generated `next-env.d.ts` target on the existing tmpfs. Production build, fault-injection integration tests, contract drift check, typecheck and isolated Compose smoke pass; evidence is in TEST_REPORT and TRACEABILITY. These changes do not constitute independent approval.
