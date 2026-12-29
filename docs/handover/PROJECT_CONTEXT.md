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

F02 added minimal service bootstraps and Compose configuration. F03 implements health endpoints, DB session wiring and explicit migrations and was owner-approved at `78a17f96aaed091a27b414af2d0d51da9a72bfb0`, then merged to `main` at `ba280084567aa951adee8a6edd47693fe9241fa3`. F04 was owner-approved on 28 December 2026 at `feature/m01-f04` head `7035bd275a63f89462809e42f836cf6124e01ef5`, following independent source review and reported runtime validation; it was merged to `main` at `aa850a851663c86b8e97af0f7b474b1ef31d724d`. Deterministic FastAPI OpenAPI, generated TypeScript types, typed client and bounded homepage readiness are implemented. Historical Windows HTTPX timing failures remain a secondary diagnostic; custom NSS, OS real-time and Psycopg upgrade risks remain in KNOWN_ISSUES. F02-LOW-01 is corrected for local Compose; future production verification remains required.

F05 was owner-approved on 28 December 2026 following independent review and reported hosted validation; approved head `7ec23983b8af086de9f12727af74d3976f22fc05` was merged to `main` at `e309402d7ea49536ff3c2a6426bacd7f19abb78a`. Post-merge run 5 passed all CI jobs; F05's Node.js action-runtime warning, unknown branch-protection enforcement and non-verifying secret scan remain limitations. F06 performs final M01 foundation verification and handover only; it does not implement M02 product functionality or claim independent M01 approval.

F06 began on `feature/m01-f06` from synchronized main baseline `ee16ca52d429ebb8fec44df143823e6605b270fb`; that baseline's run 6 passed all jobs. A clean clone reproduced locked setup, 50-test Windows and Docker backend runs, frontend build/type/readiness, contracts, migrations, Compose health/outage/recovery and security audits. No application code or architecture changed; the README migration/configuration mismatch was corrected. The owner approved F06 closure at commit `3f497ff7a0644b863445e6a1e8f39ca95eb70a95`, reporting independent repository review, handover review and successful hosted CI; run 9 passed. F06 was merged as approved M01 baseline `22c48ec4d60e87a321c7986331f78b994b951199`; post-merge run 11 passed. The owner-reported review is not an independent review performed by this task. M01 is closed; the roadmap's next epic is M02 identity/profile.

M02 architecture was merged to `main` at `79ed1cb2b52fad5c1394a349aa51288cabba1f7b`; post-merge [run 18](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52252988388) passed. The owner approved F01 head `71886c3532d113a9f0ad4186304e92fab31d0a0c`, merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`. It adds Authlib OIDC, local Keycloak and Mailpit, verified-email gating, issuer+subject identity mapping, PostgreSQL opaque sessions, CSRF/logout, generated auth contracts, and the minimal frontend auth shell. The F01 migration is explicit and introduces no profile/business tables. The review was AI-assisted and did not rerun the test suite; no human independent review is claimed. Merge [run 27](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52468079151) failed on a historical credential-free JDBC false positive; the scan-range fix merged as `0bf30580f87d3293a5eb083b7164d242ea068363` and [run 29](https://github.com/vaibhav1934/Ai-career-agent/actions/runs/52471689908) passed. Partial UI and historical volume-preservation criteria, the registration quirk and production decisions remain open.
