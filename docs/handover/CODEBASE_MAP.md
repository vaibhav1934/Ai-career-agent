# Codebase Map

Root `AGENTS.md` bridges repository guardrails from `.github/copilot-instructions.md` and active engineering standards for agent sessions.

`apps/backend/src/core/observability.py` holds the JSON formatter, the request context and the outermost request-ID/logging middleware; handlers call `record_error` instead of logging request failures. The web client keeps the response `X-Request-Id` on `ApiError` and appends it with `withReference` (`apps/web/src/lib/api.ts`).

M05 planning is documented in [M05_RESUME_GENERATION.md](../lld/M05_RESUME_GENERATION.md); its earlier docs-only branch added no runtime modules, dependencies, migrations or generated contracts. See [TRACEABILITY](../../planning/TRACEABILITY.md#m05-truthful-resume-generation-planning) for Pending criteria.

M05-F01 adds `apps/backend/src/resume_generation/`: typed frozen snapshots/selections, canonical content and provenance, deterministic assembler, independent verifier, typed ports and rubric-v1 omission analyzer. `job_matching` now exports its existing extractor. The pure F01 module does not authenticate users or enforce catalog permissions: later adapters must provide consistent owner-scoped snapshots and permitted jobs. It adds no storage, PDF, API, frontend or dependencies. `apps/backend/tests/test_resume_generation_domain.py` is included in Gate A; all M05 acceptance statuses remain Pending.

F01 established repository/toolchain metadata. F02 added container configuration and minimal backend/web startup scaffolds. F03 adds database settings, one shared engine, readiness and an explicit migration baseline. F04 adds FastAPI-generated OpenAPI and a generated typed TypeScript client used by the Next.js app. F05 adds locked CI/security validation under `.github/workflows/ci.yml`. F06 is the foundation verification/handover record. M02-F01 adds Keycloak OIDC identity, PostgreSQL-backed opaque sessions, local email testing and the minimal auth shell.

Key additions:
- `.venv/` project virtual environment
- `pyproject.toml`, `.python-version`, `uv.lock`
- `package.json`, `pnpm-workspace.yaml`, `pnpm-lock.yaml`
- `compose.yaml`, `.dockerignore`, `.env.example`
- `apps/backend/Dockerfile`, `apps/backend/src/main.py`
- `apps/backend/src/core/`, `apps/backend/src/identity/`, `apps/backend/migrations/`, `apps/backend/tests/` (`core/_resolver_child.py` is the standard-library-only readiness DNS child)
- `apps/backend/src/core/ownership.py` (framework-independent owner-scoped persistence)
- `apps/backend/src/candidate_profile/` (`domain.py`, `service.py`, `routes.py`: confirmation rules, profile service and API routes)
- `apps/backend/migrations/versions/bc68508495e5_m02_f01_identity_sessions.py` and `apps/backend/src/core/models.py` (F01 identity, session, OIDC transaction and rate-limit schema)
- `apps/backend/migrations/versions/a60f2f13d7c9_m02_f02_ownership_constraints.py` (owner-scoped profile structure) and `apps/backend/migrations/versions/f03a24c1b895_m02_f03a_profile.py` (bounded profile, fact and evidence fields)
- `apps/web/Dockerfile`, `apps/web/app/`, `apps/web/package.json`
- `apps/web/src/features/auth/` (session lifecycle and auth controls), `apps/web/src/features/profile/` (profile, facts, evidence and links), `apps/web/src/features/jobs/` (typed list/detail queries, session gate and safe presentation), `apps/web/src/lib/` (typed API, URL validation and `pagination.ts` boundary checks), `apps/web/src/components/` (shared accessible UI)
- The local `feat/enterprise-ui-polish` branch adds `apps/web/src/components/app-shell.tsx` for session-aware responsive navigation and refreshes the existing route components' presentation; no API or generated contract changed. Evidence is in `TEST_REPORT.md`.
- `apps/web/tests/` and `apps/web/vitest.config.mts` (deterministic component tests); `scripts/test_web_readiness.mjs` remains the production-server smoke
- `config/keycloak/` and `scripts/provision_keycloak_db.sql` (pinned local Keycloak image, realm/client import and separate DB role)
- Compose `keycloak` and `mailpit` services; provider/email ports bind to loopback
- `packages/contracts/openapi.json` (generated from `apps/backend/src/main.py`)
- `packages/api-client/` (generated types and typed fetch client)
- `.gitignore`
- `.gitattributes` keeps generated OpenAPI and TypeScript contracts on LF for Windows drift checks
- `scripts/check-f01.mjs`
- `scripts/export_openapi.py`, `scripts/generate_api_types.mjs`
- `.github/workflows/ci.yml` (M01-F05 backend/frontend-contract/security automation; corrected run 2, owner-approved head run 3, post-merge run 5, verified-main run 6, F06 runs 7-10 and post-merge run 11 passed; see TEST_REPORT)
- `.github/workflows/codeql.yml`, `.github/dependabot.yml`, `planning/`, `prompts/`, `docs/lld/`, `docs/architecture_decisions/` and `docs/security/`
- F05 workflow uses existing `uv.lock` and `pnpm-lock.yaml`; it introduces no runtime or project dependencies
- `scripts/f03_acceptance.ps1`, `scripts/f03_hardening_validation.ps1`, `scripts/f03_tls_validation.ps1` and their test-only probes
- `docs/handover/REQUIREMENTS_TRACEABILITY.md` (complete M01 F01-F06 acceptance matrix)
- `docs/handover/M01_FINAL_HANDOVER.md` (F06 final report; created by F06)
- `docs/handover/` (test evidence, known issues and implementation context)

M02-F01 was owner-approved and merged as `24dc83472d74d39ca608426d9d58d08b4baacca0`; Authlib is the OIDC client and `cryptography` provides authenticated encryption for short-lived OIDC transaction state. F02 adds owner-scoped profile structure; F03A adds profile/fact CRUD and metadata-only evidence references and was merged as `0977a6046bbe2fc7766fc6e77f5dd3678de14be5`. F03B and its review fixes merged via PR #15. M02 was closed for Local MVP via PR #16, with browser and production residuals recorded in `planning/TRACEABILITY.md` and `docs/handover/KNOWN_ISSUES.md`. Binary uploads and production retention remain outside these slices.

## M03 job catalog

[M03_JOB_DISCOVERY.md](../lld/M03_JOB_DISCOVERY.md) describes the catalog and its approved slices. F01 and F02 were merged; F02 adds `job_catalog/egress.py` (validated-IP egress), `greenhouse.py` and `_greenhouse_normalizer.py` (bounded normalization), `cli.py`, revision `c13d7b092efa`, and offline/isolated PostgreSQL tests. `core/database.py` shares its existing database deadline hook with ingestion. F03A's UI foundation and F03B's `app/jobs/`, `src/features/jobs/` and synthetic component tests are merged. F04 records the owner's Local MVP closure decisions on this branch; PR checks and independent handover review are pending. The HTTP trigger is unimplemented, and live ingestion is not authorized; the fixture-only restriction is operational, not a CLI kill switch. Product R01-R14/R06C remain Pending; see [TRACEABILITY](../../planning/TRACEABILITY.md#m03-job-discovery-planning).

## M04 eligibility, matching, and gap analysis

The owner-approved [M04 LLD](../lld/M04_ELIGIBILITY_MATCHING.md) locks private `job_match_run` / `job_match_item` snapshots, a 500-job run bound, 24-hour expiry, deterministic rubric v1, and the profile-vs-job-only R06C boundary. Resume-vs-job omission analysis remains Pending until M05. M04-F01 added the pure standard-library `apps/backend/src/job_matching/` domain package and offline tests.

M04-F02 adds `apps/backend/src/job_matches/` (snapshot models, schemas, bounded request middleware, cursor, service, routes and invalidator), typed read adapters in `candidate_profile/matching.py` and `job_catalog/matching.py`, transactional invalidation on profile mutations, revision `3a1cbe40f264`, and synthetic PostgreSQL API tests. Generated OpenAPI and TypeScript contracts cover the three private match routes.

The merged M04-F03 slice adds `apps/web/app/matches/`, `apps/web/src/features/matches/`, the optional match panel on `/jobs/[jobId]`, and `apps/web/tests/matches.test.tsx`. It reuses the jobs session gate and generated client, stores the current run only in user-scoped in-memory query cache, and fences callbacks against a session revision. F04 adds log-redaction and display regressions plus an owner-approved narrow v1 negation fix, and Fix 4A (`fix/matching-accuracy-and-agents-md`) updates the `v1` vocabulary, headings, versioned-fact matching, contextual zero-negation rules, `RequirementCode` contracts, and unknown-eligibility UI copy. See [TEST_REPORT](TEST_REPORT.md) for release-gate results and deferrals; full R06C remains Pending for M05.
