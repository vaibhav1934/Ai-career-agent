# Project Context

The workspace is an implementation-ready design package for the AI Career Agent. M01-F01 establishes the local repository and toolchain baseline only.

Verified environment facts:
- Windows
- Git 2.55.0.windows.3
- Global Python 3.14.7
- uv-managed Python 3.13.15
- Node.js 24.19.0
- pnpm 12.31.0 pinned for project use
- Docker Desktop 4.103.0, Docker Engine 29.10.2 and Docker Compose 5.8.1
- Docker daemon connectivity verified with a disposable `hello-world` container
- F02 uses official PostgreSQL 17.12 Alpine pinned by manifest digest; PostgreSQL reported server version 17.12.
- Backend and web run in containers with loopback-only host ports; PostgreSQL is not published.

F02 added minimal service bootstraps and Compose configuration. F03 implements health endpoints, DB session wiring and explicit migrations. An owner-approved resolver subprocess bounds tested simulated DNS stalls without a second database pool. The previous independent review found an unscoped statement timeout; corrective work scopes it to readiness. The owner approved F03 closure on 28 December 2026 at `78a17f96aaed091a27b414af2d0d51da9a72bfb0`, based on independent static review and recorded runtime validation; the closure task did not rerun those tests. Historical Windows HTTPX timing failures remain a secondary diagnostic. F02-LOW-01 is corrected for the existing local Compose deployment, with separate future production verification still required. Known residual risks remain in KNOWN_ISSUES.
