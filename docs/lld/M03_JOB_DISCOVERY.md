# M03 - Public Job Discovery and Normalization Low-Level Design

**Status:** F01, F02, F03A and F03B are merged. M03 is **Closed for Local MVP** on the F04 branch under the owner's explicit deferrals below; branch hosted checks, independent handover review and merge remain pending. This does not authorize live source use or production deployment.
**Baseline:** `main` merge `9c55b73fa78141dad7d58c30a270bcf9cf8d1dab`, following M02 Local MVP closure.
**Requirements:** R03 permitted shared discovery; R04 normalization, provenance and freshness; R01 private-data isolation; R14 modularity and extensibility. R06 truthfulness constrains downstream use but matching and resume generation are outside M03.
**References:** [Source of Truth](../SOURCE_OF_TRUTH.md), [HLD](../HLD.md), [threat model](../security/THREAT_MODEL.md), [ADR register](../architecture_decisions/ADR_REGISTER.md), [traceability](../../planning/TRACEABILITY.md).

## 1. Scope, decisions and exclusions

The owner selected the Greenhouse Public Job Board API as the first source, limited to explicitly approved `board_token` values, `boards-api.greenhouse.io`, structured JSON and read-only job discovery. Public jobs are shared, not owned by individual candidates. Records include normalized content, source provenance and freshness. The bounded CLI is implemented; the authenticated local trigger is not implemented. Neither a scheduler nor automatic startup work is enabled. All automated tests use offline synthetic fixtures.

This source selection supersedes the general "initial job source" open item in Source of Truth section 10 for M03 planning; the particular employer board and permission remain open. It does not establish a general right to use all Greenhouse boards.

The owner approved a modular `job_catalog` backend and a separately sliced Tailwind CSS v4 plus selectively added shadcn/Radix frontend foundation. Redis/Celery remain deferred. F01 introduces fixture ingestion, schema and typed read APIs; F02 adds the actual Greenhouse adapter; F03A is the UI foundation; F03B adds job browsing; F04 is the release gate.

Not included: HTML page scraping, arbitrary URL fetching, CAPTCHA bypass, portal authentication, job application or external messaging, private saved-job state, cross-source fuzzy merging, matching/ranking, eligibility, resume generation, binary evidence, AI execution or production deployment. M03 never imports `candidate_profile` repositories and never changes candidate facts. R01-R14 and R06C product statuses remain Pending.

## 2. Boundaries and components

```mermaid
flowchart LR
  Browser[Next.js jobs UI] -->|generated typed client| API[FastAPI job_catalog routes]
  API --> Service[Catalog application service]
  CLI[Explicit local CLI] --> Service
  Trigger[Authenticated local operator trigger] --> Service
  Service --> Repo[Catalog repository]
  Repo --> DB[(PostgreSQL public catalog)]
  Service --> Adapter[Approved source adapter]
  Adapter --> Egress[Constrained HTTPS egress]
  Egress --> Greenhouse[Greenhouse Job Board API]
  Profile[Private candidate profile] -. no ingestion dependency .- Service
```

`apps/backend/src/job_catalog/` contains the F01 catalog and local F02 adapter. Domain types and normalization are framework-independent; service orchestrates a source run; repository owns SQL; routes are thin; source adapters map provider responses to bounded domain inputs. `core` retains the shared declarative `Base` and existing ownership mechanisms. `main.py` wires the router; no direct access to private profile repositories is allowed. FastAPI is the OpenAPI source; generated TypeScript files are generated, never hand-edited.

The catalog's public records are distinct from private user data even though stored in PostgreSQL. Read API access follows the existing verified-session boundary in this MVP. No catalog table contains candidate identifiers, profiles, facts, resumes, session material or personalized searches. The diagram's authenticated trigger is deferred and unimplemented; it would be an operational action, not an ordinary user's right merely because their email is verified.

### Local MVP owner decisions

1. Defer the authenticated HTTP operator trigger; `TC-M03-F02-02` remains Pending. CLI code remains available, subject to the live-source restriction below.
2. Use synthetic fixtures only for Local MVP. No live Greenhouse fetch is authorized until an employer/board permission and terms record exists. This is an operating restriction, not a new technical kill switch: the existing CLI can make a network request for a permitted, enabled source.
3. Defer live-browser M02/M03 visual, keyboard and accessibility sign-off; `TC-M03-F03A-01` remains Pending even when automated checks pass.
4. Defer unexercised F02 timing/concurrency boundary-plus-one cases and the five opt-in backend cases for Local MVP; `TC-M03-F02-04` remains Pending. Their exact scope and test results are recorded in [TEST_REPORT](../handover/TEST_REPORT.md).

F04's full acceptance also requires actual hosted checks, source-permission evidence and independent handover review; `TC-M03-F04-01` remains Pending. These deferrals do not change R01-R14 or R06C product acceptance.

## 3. Source permission and compliance record

| Item | Decision / evidence |
|---|---|
| Provider and endpoint | Greenhouse Job Board API `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`; host is fixed, HTTPS only. |
| Source contract | [Greenhouse documentation](https://docs.greenhouse.io/job-board.html) describes public GET listing, post `id`, `updated_at`, `absolute_url` and `content=true` including the full description. `id` is the post ID; `internal_job_id` is not a substitute. Its `content` can contain HTML entities representing markup. |
| Permission | Owner selected this API type; **no specific employer/board token, source terms, permission evidence or live access has been validated in this planning task**. A public endpoint alone does not establish permission to collect, retain or redistribute each board's content. Before live use, record the exact token, employer, permitted purpose, applicable terms/permission evidence and review date, retention, per-source quota, operator and revocation procedure. Deny unreviewed/disabled sources. |
| Input | Tokens are explicit operator-managed allowlist entries, not arbitrary request URLs or discovery targets. Validate token as a single safe path segment and exact registry lookup; reject path/query delimiters and encoded traversal. |
| Behavior | No page crawling, scraping, credentials, application POST, bypass, or unsolicited messages. Enforce configured per-source and global rate/concurrency limits. On 403, 429 or outage, stop the run, report a safe operator-visible failure and offer manual source-page fallback; do not circumvent denial or retry automatically within the same invocation. |
| Data minimization | Persist only approved public fields. Do not retain raw JSON, application questions, personal data or response headers unless separately approved. Job text is untrusted and may include sensitive or malicious content. |

The API host allowlist governs **server-side requests**. A returned `absolute_url` is untrusted navigation data, not permission to fetch it. Validate it as HTTPS with a host, no credentials, controls, whitespace or backslashes and at most 2,048 characters. A valid external employer URL need not be the API host; invalid/non-HTTPS values are not links and must never be silently rewritten to HTTPS. Render safe links with `rel=\"noopener noreferrer\"` when opening a new tab.

## 4. Data model and migration

All IDs are UUIDs; timestamps are timezone-aware UTC. The proposed tables share the existing `Base` metadata. Migrations are explicit Alembic revisions; startup never executes migrations. All constraints and indexes require migrated-schema tests.

| Table | Planned fields and invariants |
|---|---|
| `job_source` | `id` PK; provider `greenhouse`; unique `(provider, board_token)`; enabled/permission state; approved host, policy reference and quota configuration. Only operator-controlled approved and enabled entries may run. No secrets. |
| `canonical_job` | `id` PK; bounded normalized title, organization, location and plain-text description; timestamps as needed. Fields may be absent only where the response contract explicitly allows it; never infer sponsorship or verification. |
| `job_source_observation` | `id` PK; `source_id` FK; `canonical_job_id` FK; bounded `external_id`; source URL; `first_seen_at`, `last_seen_at`, nullable `source_updated_at`; `status` in `active`, `stale`, `removed`; `UNIQUE(source_id, external_id)`; indexes for source, job and freshness. `first_seen_at <= last_seen_at`. A validated HTTPS URL may be null when the provider URL is unsafe. |

One `(source_id, external_id)` identifies one Greenhouse post; an atomic unique-constrained upsert links it to one canonical job. F01/F02 do not merge jobs across source identities, titles, URLs or employers. Re-ingestion changes fields and `last_seen_at` without changing `first_seen_at` or creating duplicates. A transaction/locking strategy must prevent concurrent runs from creating an orphan canonical row or rolling timestamps backwards. Malformed required records fail the run rather than being silently dropped and used to infer removals.

Alembic tests use separate disposable databases and synthetic data; upgrade head twice, verify constraints, downgrade and re-upgrade as applicable, and assert existing M02 rows remain intact. Do not touch the existing application or backup volumes. If models are split later, explicitly import each model before Alembic reads metadata.

## 5. Ingestion lifecycle, freshness and failures

```mermaid
sequenceDiagram
  actor O as Local operator
  participant T as CLI or authenticated local trigger
  participant S as Catalog service
  participant A as Greenhouse adapter
  participant D as PostgreSQL
  O->>T: Start one approved source
  T->>S: Authorized, bounded request
  S->>D: Check enabled source and acquire per-source run lock
  S->>A: Fetch exact approved board endpoint
  A-->>S: Validated complete response or explicit failure
  S->>D: Atomic upsert and complete-snapshot reconciliation
  S-->>T: Counts and safe outcome, or generic failure
```

`first_seen_at` is set once at first successful observation, `last_seen_at` is refreshed only for observed posts on a complete successful run, and `source_updated_at` is the provider's parsed timestamp or null, never a substitute for fetch time. A successful complete snapshot activates observed posts, including reappearing `stale`/`removed` posts. A previously observed post absent from a complete snapshot becomes `stale`; after a separately approved number of complete missing observations it becomes `removed`. `removed` is a local observation, not proof the employer filled a role. Failures, timeouts, 403/429, malformed records, incomplete responses, size-limit failures, or uncertain concurrent runs **must not** mark unseen jobs stale/removed. Stale/removed records retain provenance; retention and physical deletion policy require approval.

F02's owner-approved limits are recorded below; they are not provider guarantees. Retention remains an open decision. An oversized board fails safely rather than ingesting a partial snapshot as complete; do not assume undocumented pagination exists. Bound memory, decompression expansion and parser work. Use short transactions; errors before commit roll back the entire snapshot update. Prevent overlapping runs for one source across processes, and release locks on failure/crash; do not hold a database transaction open over network I/O.

### F02 owner-locked implementation bounds

- One attempt; fixed HTTPS host and port; DNS plus connection/TLS budget 3 seconds, per-read timeout 5 seconds and run deadline 20 seconds. No proxy environment or redirects. Every new connection validates all DNS answers and connects to a validated public IP with the original TLS hostname.
- At most 2 MiB raw response and 5 MiB decompressed response; gzip decoding is incremental and bounded. At most 1,000 jobs, with the F01 domain field, UTF-8 byte and control-character limits. BeautifulSoup's `html.parser` converts the single entity-decoded layer to plain text, discarding script/style/noscript; unsafe URLs are null and counted.
- At most one active live run across sources and one request per source per 60 seconds. Session advisory locks coordinate live runs with fixture writers; the rate reservation is durable. A complete snapshot alone reconciles missing observations: one miss is stale, three or more removed; reappearance resets misses and reactivates.
- Revision `c13d7b092efa` disables pre-existing enabled sources without inventing organizations, as separately approved by the owner. Operators must supply the approved organization and explicitly re-enable each source. Downgrade drops the F02 fields and does not restore prior enabled states.
- The only F02 invocation is `python -m job_catalog.cli <source_id>` using project database settings; failures produce a redacted JSON manual-fallback outcome. From the repository root in PowerShell, set `$env:PYTHONPATH = 'apps\backend\src'` and run `uv run --locked python -m job_catalog.cli $sourceId`, where `$sourceId` is the registered UUID. Supply the project-specific settings through the environment or the root `.env`; do not commit secrets. No HTTP trigger is implemented or authorized. Individual board permission, retention and production deployment remain open.

The database deadline reuses the existing Psycopg connection wait hook; the HTTP transport uses the pinned libraries' custom connection pool and `HTTPTransport._pool` integration. Both integration points require regression checks on dependency upgrades. OS scheduling and a lost database connection during commit can leave an unknown commit outcome; operators must inspect state before retrying rather than assuming a failed response proves rollback. Snapshot totals do not prove provider-side consistency.

Require a valid top-level response, unique post IDs and agreement between the returned list and `meta.total` before treating a snapshot as complete; missing or inconsistent metadata is a failure, not an empty board. This check is necessary but does not prove a provider snapshot is consistent during concurrent provider-side changes. Reconciliation thresholds and any stronger confirmation are subject to the source-specific policy; never infer filled status.

The local CLI and trigger accept only a registered source ID, never a target URL. A local trigger must be authenticated and authorized as an operator, require CSRF and exact Origin for browser state changes, be rate limited, and be unreachable through an untrusted public proxy. The current system has no privileged application roles; the operator identity/credential and trustworthy local-only deployment boundary require explicit owner/security approval **before implementing or exposing the trigger**. Loopback or an authenticated ordinary user alone is not proof of operator authority. Until then, the trigger remains disabled/unimplemented; do not introduce a privileged role as a shortcut.

## 6. API and web contracts

Proposed `/api/v1` endpoints, subject to F01/F02 detailed review:

| Method and path | Contract |
|---|---|
| `GET /jobs` | Verified session; stable deterministic order and bounded cursor pagination, with optional source ID and status filters; return public listing, freshness and source attribution. No text or location filter is implemented. |
| `GET /jobs/{job_id}` | Verified session; public job detail, plain-text description and observation/provenance; missing ID is generic 404. |
| `POST /job-sources/{source_id}/ingestions` | Planned only, unimplemented and deferred for Local MVP; requires separately approved authenticated local operator boundary, CSRF/Origin and local-only enforcement. |

The implemented read endpoints are documented in OpenAPI and use the generated TypeScript client. Return generic validation/provider errors without external response bodies, stack traces or credentials. Public catalog data must not acquire candidate-specific filters or personalization. If private request/session data is added later, explicit no-store, owner scoping and privacy review are required; existing profile-only middleware must not be assumed to cover new routes.

F03A introduces only the minimum primitives used by M03, alongside existing M02 CSS and components; review Tailwind preflight/global styling for regressions. F03B uses the existing generated `@ai-career-agent/api-client`, displays source and first/last observation/freshness, handles loading/empty/error states, and renders text escaped with no `dangerouslySetInnerHTML`. Navigation to an invalid provider URL is disabled. Browser storage must not hold session/CSRF secrets. No eligibility or match claim is shown.

## 7. Security and operations

- **Network boundary:** a validated token is interpolated into the fixed HTTPS host/path. Apply host/port/scheme checks before each request; deny cross-host redirects, and revalidate any permitted same-host redirect. No automatic redirect may bypass these checks. Do not follow job-content or navigation links from the backend.
- **Connection-time SSRF defense:** resolve through a bounded resolver and reject private, loopback, link-local, metadata, multicast, unspecified and otherwise non-public IPv4/IPv6 destinations, including IPv4-mapped IPv6. Bind the actual connection to the validated address while preserving TLS SNI and certificate verification for the approved hostname; validate every new connection and redirect. Ensure pooling/proxy/DNS behavior cannot bypass this check. Enforce network egress controls as defense in depth; fail closed if the chosen `httpx2` transport cannot enforce the invariant. The existing Compose egress topology must be reviewed before any change, not implicitly widened.
- **Untrusted content:** Greenhouse describes HTML entities in JSON content. Decode and convert to bounded plain text using a reviewed parser with networking, scripts and external entities disabled; this is parsing an API field, not HTML page scraping. Never render decoded markup as HTML. No prompt execution, tools or model instructions may be derived from job text. Test encoded markup, hostile links, malformed Unicode and injection fixtures.
- **Rate/abuse:** source-specific and global bounds apply to both entry points, including concurrent callers/processes. The trigger must not become an unauthenticated or multi-user outbound-fetch relay. No auto-retry on denial; future retry policy needs separate approval and idempotency.
- **Privacy and truthfulness:** do not log raw job text, auth data or query strings containing sensitive material. Job claims are not verified candidate facts; M02 `candidate_confirmed` is not independent verification. M03 neither reads nor updates candidate facts, and cannot use job text to fabricate resume claims.
- **Deployment:** manual fallback is a safe user-visible instruction/link, not an external send. No real candidate data or production use until privacy, retention and operational policies are approved. Preserve M02's deferred live-browser and historical-volume limitations.

## 8. Slice plan

| Slice | Scope and dependency | Status |
|---|---|---|
| M03-F01 | Public catalog foundation, registry, schema and explicit migration, offline fixture ingestion, read/list/detail API, generated contracts and negative/migration tests. | Merged |
| M03-F02 | Greenhouse JSON adapter, bounded connection-time SSRF controls, explicit CLI, freshness and denial handling, offline fixtures and network-negative tests. HTTP trigger remains separately gated. | Merged; HTTP trigger and specific boundary tests deferred |
| M03-F03A | Tailwind v4 and narrowly selected shadcn/Radix UI foundation; preserve M02 UX and existing ESLint, typecheck, `next build` and 44 Vitest tests. | Merged; live-browser sign-off deferred |
| M03-F03B | Depends on F01 and F03A: typed jobs list/filter/detail UI, provenance, freshness and safe rendering. | Merged |
| M03-F04 | Source compliance, security/SSRF, integration, migration, accessibility, regressions, handover, independent review and owner gate. | Local MVP closure branch; hosted checks and independent handover review pending |

Future implementation, live-source checks and deployment require their own applicable approvals.

## 9. Acceptance cases

Current case statuses and actual evidence are in [TRACEABILITY](../../planning/TRACEABILITY.md#m03-job-discovery-planning); automated tests use synthetic fixtures. The approved quantitative limits still require the exact boundary evidence specified below, not merely a generic timeout.

| ID | Requirements | Slice | Measurable acceptance |
|---|---|---|---|
| TC-M03-F01-01 | R03, R14 | F01 | Registry rejects unknown, disabled, malformed and unapproved source entries; synthetic approved source is accepted. |
| TC-M03-F01-02 | R04, R14 | F01 | Ingest same fixture twice and concurrently: exactly one observation and one canonical job per source/external ID; preserved first-seen and provenance. |
| TC-M03-F01-03 | R04 | F01 | Different source IDs or external IDs with identical title remain distinct; provider timestamps and URL provenance are preserved without fabricated values. |
| TC-M03-F01-04 | R01, R14 | F01 | Catalog routes require verified sessions; two synthetic users see the same public catalog without exposing or mutating either profile or private data. Foreign/private identifiers never alter access. |
| TC-M03-F01-05 | R14 | F01 | Isolated Alembic upgrade twice, constraint checks, downgrade/re-upgrade and existing M02 sentinel preservation pass; startup performs no migrations. |
| TC-M03-F01-06 | R03, R04, R14 | F01 | List/detail pagination and filters are bounded/deterministic; errors and missing IDs are generic; OpenAPI and generated TS are current and drift check passes. |
| TC-M03-F02-01 | R03 | F02 | Exact `content=true` endpoint accepts only registered approved tokens; unknown/disabled token and injected URL/path/query are rejected before network access. |
| TC-M03-F02-02 | R03, R14 | F02 | Explicit CLI and separately approved local-operator trigger enforce authorization, CSRF/Origin, rate/concurrency bounds and reject ordinary/remote/unauthenticated callers; no startup run. |
| TC-M03-F02-03 | R03, R14 | F02 | Synthetic DNS/transport tests reject private, loopback, link-local, metadata, mapped IPv6, unsafe redirects and rebinding at actual connection; verify TLS hostname and no proxy bypass. |
| TC-M03-F02-04 | R03, R14 | F02 | Exact approved connect/read/total time, compressed/decompressed byte, response count, field-size and concurrency caps are tested at boundary and boundary+1; oversized/incomplete snapshot fails without partial reconciliation. |
| TC-M03-F02-05 | R03, R04 | F02 | 403, 429, outage, invalid JSON and partial/malformed data produce safe error/manual fallback, no automatic retry and no stale/removed transitions. |
| TC-M03-F02-06 | R04 | F02 | Complete snapshots exercise active -> stale -> removed using approved missing-run threshold, reappearance -> active, first/last-seen and nullable source-update semantics; concurrent runs cannot regress state. |
| TC-M03-F02-07 | R03, R04, R14 | F02 | Synthetic Greenhouse encoded-markup content becomes bounded plain text; no page fetch, script, external entity, unsafe URL or unapproved data persistence occurs. |
| TC-M03-F03A-01 | R14 | F03A | ESLint, typecheck, `next build` and existing 44 Vitest tests pass; M02 styling/keyboard/focus regressions are assessed without weakening checks. |
| TC-M03-F03B-01 | R03, R04, R14 | F03B | Typed list/filter/detail component tests cover pagination, provenance, dates/status, loading/empty/errors and safe HTTPS link or non-link fallback. |
| TC-M03-F03B-02 | R01, R14 | F03B | Synthetic hostile job content renders as text only; logout/session changes do not expose private state, and job UI makes no matching/resume or verification claims. |
| TC-M03-F04-01 | R03, R04, R01, R14 | F04 | Full documented offline suites, isolated migration/security regressions, source permission record, dependency/secret scans, hosted checks, and independently reviewed handover are recorded with actual results and residuals. |

## 10. Open implementation gates

1. Select and document at least one approved employer `board_token` and permission/terms evidence before live requests; no token has been selected in this task.
2. Owner/security approval of operator identity, local-only enforcement and credential handling before the authenticated trigger is implemented or exposed.
3. Numeric F02 network/size/rate/freshness limits and three-miss reconciliation are owner-approved and implemented; independent review, per-source retention and production egress controls remain open.
4. Approve API pagination/filter/field schema and UI foundation/component choices per slice; review dependency licenses, lockfiles, accessibility and existing M02 visual regressions.

This document does not imply completed pending criteria, employer-specific source permission, browser sign-off, production readiness, or merge of the F04 branch.
