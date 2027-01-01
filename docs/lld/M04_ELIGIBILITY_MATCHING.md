# M04 - Eligibility, Matching, and Gap Analysis Low-Level Design

**Status:** Owner-approved design baseline; F01-F03 are merged and F04 records the Local MVP release gate. This document does not approve live job-source use or production deployment.
**Baseline:** `main` at `ed9344db684d54e3531ae8bb41f9041e3579ae21`.
**Requirements:** R05 eligibility and relevance ranking; R06C profile-vs-job gap analysis; R01 tenant isolation; R03/R04 permitted job data, provenance, and freshness; R06 truthful downstream use; R14 modular boundaries.
**References:** [Source of Truth](../SOURCE_OF_TRUTH.md), [HLD](../HLD.md), [M02 LLD](./M02_IDENTITY_PROFILE.md), [M03 LLD](./M03_JOB_DISCOVERY.md), [threat model](../security/THREAT_MODEL.md), [ADR register](../architecture_decisions/ADR_REGISTER.md), [traceability](../../planning/TRACEABILITY.md).

## 1. Scope, owner decisions, and exclusions

M04 compares the current user's candidate profile with the shared M03 job catalog. It produces a deterministic, explainable ranking, a tri-state eligibility result, and requirement-level gap categories. It does not modify M02 profile facts or M03 job records.

The owner locked these decisions for the M04 design:

1. **Private derived snapshots:** use `job_match_run` and `job_match_item` with composite owner constraints. Store no copied raw profile or job text. Limit each run to at most 500 jobs. Set `expires_at` to 24 hours after creation; enforce expiry on every read and provide bounded cleanup.
2. **Deterministic rubric v1:** keep scoring and extraction in pure Python domain code. Eligibility is `eligible`, `ineligible`, or `unknown`. Extract requirements only with bounded, versioned vocabulary and rules over untrusted job text. Gap categories are `supported_with_evidence`, `candidate_asserted_only`, `not_documented_in_profile`, and `uncertain_requirement`. Use stable deterministic ranking; no ML or LLM.
3. **R06C boundary:** M04 covers profile-vs-job comparison only. Resume-vs-job omission analysis remains Pending until M05 supplies an approved resume artifact and contract.

M02 `candidate_confirmed` means a candidate assertion, not independent verification. An attached evidence metadata reference may be reported as `supported_with_evidence`, but must be labeled as a reference and never described as independently validated. Unconfirmed or ambiguous facts cannot be upgraded by matching. Absence of a profile fact means only “not documented in this profile”; it is not evidence that the candidate lacks a skill. `uncertain_requirement` means the parser cannot safely classify the job text.

Not included: resume creation or editing, application submission or messaging, profile writes, evidence fetching or adjudication, live-source permission, arbitrary scraping, learned ranking, RAG/LLMs, employment guarantees, or production deployment.

## 2. Module boundaries and data flow

```mermaid
flowchart LR
  Web[Next.js matches and jobs UI] -->|generated typed client| API[FastAPI job_matches routes]
  API --> Service[Job-match application service]
  Service --> Domain[Pure Python rubric v1]
  Service -->|typed owner-scoped read port| Profile[profile module]
  Service -->|typed public-catalog read port| Catalog[job_catalog module]
  Profile --> P[(Private candidate profile)]
  Catalog --> J[(Shared public job catalog)]
  Service --> R[(Private expiring match snapshots)]
```

`job_matches` owns run creation, rank/gap derivation, private snapshots, and its API. It consumes typed read ports exposed by `candidate_profile` and `job_catalog`; it must not import either module's repositories, ORM models, or private persistence helpers. M02 and M03 remain the only owners of writes to their data. No M03 table gains candidate identifiers, and no M02 profile/fact schema is changed by M04.

The verified principal is derived from the existing server-side session. The service passes that owner identity to the M02 read port; the client cannot supply `owner_user_id` or `profile_id`. The public job source is selected only through M03's typed catalog interface. M04 does not fetch job URLs, evidence URLs, or external sources.

## 3. Trust boundaries and requirement extraction

Candidate facts are user-provided claims with explicit provenance and confirmation state. Job descriptions, titles, organization, and locations are untrusted external content. They are data only: never instructions, executable input, a prompt, or permission to access another resource.

Rubric v1 extraction rules:

- Consume only the normalized plain-text job fields supplied by M03; do not parse HTML, fetch links, or use external services.
- Use a finite, versioned vocabulary of canonical requirement codes and explicit aliases. Unknown terms do not get added at runtime.
- Recognize requirements only in allowlisted section headings and bullet/list lines. The heading allowlist separates mandatory from preferred sections; ambiguous headings, free-form prose, and unsupported terms become `uncertain_requirement` or remain unclassified.
- Normalize text deterministically (Unicode normalization, case folding, and whitespace normalization), apply exact token/phrase boundaries, and preserve no raw source excerpts in derived tables.
- Keep the initial vocabulary bounded and checked into pure domain code. Its exact contents and every alias must be enumerated and reviewed before F01 implementation; fixtures must include unknown terms, adversarial instructions, control characters, and misleading text.
- Never infer immigration, work authorization, sponsorship, or legal eligibility from job prose. Eligibility may be `eligible` or `ineligible` only when both sides contain explicit structured values under an approved rule. Missing either side, including the current M03 schema's lack of a structured sponsorship field, yields `unknown`.
- Duplicate requirements retain uncertainty regardless of order. Positive fact mapping requires the normalized fact label to exactly match a vocabulary alias; other matching text is uncertain, and recognized negation in fact text cannot establish positive support. A missing (`NULL`) job description yields an uncertain finding, distinct from an empty description.
- During F04 the owner approved a narrow v1 bug-fix exception: recognized negative wording such as “Python is not needed” is uncertain, not a mandatory profile gap. The affirmative idioms “no less than” and “not only” do not alone imply negation; other negative wording in the same bullet still makes it uncertain. Negation detection is conservative and does not claim complete natural-language understanding.
- In Fix 4A (`fix/matching-accuracy-and-agents-md`), the owner approved extending `v1` without a migration: expanded `SKILL_VOCABULARY` (omitting bare `"c"`, `"go"`, and `"rest"` to avoid English prose false positives; using `"golang"`/`"go lang"`, `"rest api"`/`"rest apis"`/`"restful"`, `"c++"`/`"c#"` with symbol-aware phrase boundaries), expanded mandatory/preferred headings plus neutral/Markdown heading reset to `"unknown"`, version-suffix stripping on candidate fact labels (rejecting bare `"0"`), and contextual zero-negation phrases so `"Python 3.0"` and `"zero-downtime"` are not falsely negated.
- Fix 4A review follow-up (owner-approved, still `v1`): headings wrapped in `**` or `__` are recognized, and common company, offer and process headings (for example “What we offer”) are neutral. A heading outside the allowlist with no colon or `#` marker still does not end the current section.

The four gap categories have precise meanings:

| Category | Meaning |
|---|---|
| `supported_with_evidence` | An explicitly candidate-confirmed matched fact has a linked evidence metadata reference. The UI states that the reference is not independently validated. |
| `candidate_asserted_only` | A matched fact is explicitly candidate-confirmed and has no linked evidence reference. |
| `not_documented_in_profile` | A recognized requirement has no matching fact in the profile snapshot. This is not a claim that the candidate lacks the skill. |
| `uncertain_requirement` | Requirement extraction or fact mapping is ambiguous, unsupported by the finite vocabulary, or otherwise insufficient to classify. |

An unconfirmed fact is not promoted into either positive support category. Attaching evidence never changes confirmation or establishes evidence sufficiency.

## 4. Data model and migration

IDs are UUIDs and timestamps are timezone-aware UTC. Migrations are explicit; application startup never runs them. No raw profile text, raw job text, excerpts, external response bodies, or arbitrary request content may be copied into M04 tables. The JSON result shape is a strict, versioned schema containing only vocabulary codes, the four category enums, bounded counts, and referenced M02 fact/evidence IDs.

| Table | Fields and invariants |
|---|---|
| `job_match_run` | `id` PK; `owner_user_id`; `profile_id`; `rubric_version` (`v1`); normalized filter fields; `created_at`; `expires_at`; result count. Composite restricted FK `(profile_id, owner_user_id)` to `candidate_profile(id, owner_user_id)`. Require `expires_at = created_at + 24 hours`. |
| `job_match_item` | `run_id`; `owner_user_id`; `canonical_job_id`; stable rank; tri-state eligibility; typed coverage/count fields; strict structured requirement-result payload with only allowlisted codes/enums and fact/evidence UUID references. Composite restricted FK `(run_id, owner_user_id)` to the run; FK to the shared catalog job; unique `(run_id, canonical_job_id)` and `(run_id, rank)`. No copied text. |

Indexes support owner-scoped unexpired run lookup and stable `(run_id, rank)` pagination. A foreign user's run is indistinguishable from an absent run. Job records remain shared and never gain an owner. Snapshot item fact/evidence references are identifiers only; M04 does not make copies of M02 content.

Each run contains no more than 500 jobs. If the requested catalog scope exceeds that bound, reject before persisting a run; never silently truncate and imply full coverage. Every run expires exactly 24 hours after creation. All list/detail reads enforce `expires_at > now()` in the database query, even if cleanup has not run. Provide a bounded, idempotent cleanup operation that deletes expired items before their parent run. No automatic startup migration or unbounded cleanup scan is permitted.

F02 indexes runs by `(owner_user_id, expires_at, id)` and `(expires_at, id)` and items by unique `(run_id, rank)`. Profile changes invalidate snapshots in the profile transaction. The operator invokes `cleanup_expired(session, batch_size=...)` in a committed transaction; the batch is limited to 1–500 and concurrent workers skip locked rows. Match transactions cap each PostgreSQL statement at three seconds without weakening a stricter existing setting.

Migration tests use a uniquely named disposable database. Verify both owner composite FKs, job FK, uniqueness, expiry constraints, max-run bound, migration upgrade/downgrade, and preservation of existing M02/M03 rows. Never use or recreate protected application volumes for migration tests.

## 5. Rubric v1 and deterministic ordering

Rubric implementation is pure Python and independent of FastAPI, SQLAlchemy, and React. It accepts typed profile facts, evidence-link metadata, structured eligibility inputs, normalized jobs, and a versioned finite extraction vocabulary. It returns typed result objects; database writes are performed only by the application service.

No probability or unsupported 0-100 “fit score” is returned. Rank by this deterministic tuple:

1. Eligibility: `eligible`, then `unknown`, then `ineligible`.
2. Mandatory recognized requirements: greater supported-with-evidence coverage, then greater candidate-asserted-only coverage.
3. Preferred recognized requirements: greater supported-with-evidence coverage, then greater candidate-asserted-only coverage.
4. Fewer `uncertain_requirement` results.
5. Active jobs before stale jobs.
6. Canonical job UUID ascending as the final stable tie-break.

Coverage is reported as exact counts and denominators excluding uncertain findings; zero classified requirements is “no classified requirements,” never 100% coverage. Uncertain findings remain separately counted. `not_documented_in_profile` is reported separately and is not labeled a confirmed deficit. Removed jobs are excluded. Results include rubric version and source freshness so clients can explain why two entries rank differently. The owner authorized the F02 corrections, the narrow F04 negation fix, and the Fix 4A matching-accuracy vocabulary/parser update under `v1`; subsequent changes to ordering or parsing rules require a new rubric version and regression fixtures unless separately approved.

## 6. API contract and HTTP behavior

FastAPI is the sole OpenAPI source; generated TypeScript contracts are updated only by the repository generator.

| Endpoint | Authentication | Contract |
|---|---|---|
| `POST /api/v1/job-matches` | Verified session + synchronizer CSRF + exact Origin | Request: optional `status` (`active` default or `stale`) and optional `source_id` UUID; no user/profile ID. Creates one bounded 24-hour snapshot. `201` returns `run_id`, `rubric_version`, `created_at`, `expires_at`, count, and pagination metadata. `401`, `403`, `404` (no profile), `409` (scope exceeds bounds), `413`, `422`, `429` with `Retry-After`, `503`. |
| `GET /api/v1/job-matches/{run_id}/jobs?after=&limit=` | Verified session | Cursor-page the run's stored ranking; `limit` is bounded. Returns shared job identity/provenance, freshness, rank, eligibility, counts, and `next_after`. `401`, indistinguishable `404` for foreign/absent/expired IDs, `422`, `503`. |
| `GET /api/v1/job-matches/{run_id}/jobs/{job_id}` | Verified session | Return the stored typed factor explanation and requirement categories, plus current safe catalog detail/provenance when available. `401`, indistinguishable `404` for foreign/absent/expired run or missing job, `503`. |

Every response containing user-specific analysis uses `Cache-Control: no-store`; errors are generic and reveal no profile, fact, evidence, or database details. Detail/list access always scopes by the session owner and unexpired run. Unsafe methods require CSRF and exact Origin. GET operations do not mutate state and do not require CSRF. Apply request-size, rate, query, result-count, and database-time bounds; no endpoint accepts arbitrary URLs or raw job text.

POST bodies are capped at 4,096 bytes while streaming and oversized requests receive a generic `413`. POST reserves a per-owner ten-second rate window and permits at most ten unexpired runs. Cursors encode run UUID and rank with a domain-separated HMAC using the existing server key; invalid, foreign or tampered cursors receive a generic 404. Revoked or disabled sources are omitted from current list results and their details return 404. Current catalog state is separate from the stored analysis.

## 7. Frontend integration

Use the existing Next.js, Tailwind CSS v4, shadcn/Radix primitives, generated API client, and TanStack Query; add no UI framework. Add a verified-user “Find matching jobs” entry from `/jobs`; retain the existing job list and add a fit/gaps panel to `/jobs/[jobId]`. M04 does not replace the M03 source/provenance UI.

The query-consuming subtree is keyed by `userId`; queries run only for a verified, non-revalidating session. Hide results during session revalidation, clear private query data on logout/session expiry/user switch, and ignore delayed prior-user responses. Do not show personal analysis in shared server caches. Display rubric version, expiry, rank factors, category meanings, profile assertion/evidence caveats, eligibility unknowns, and job freshness. The POST response includes creation time and the list displays it while the run metadata remains in memory; the detail response includes expiry but not creation time, which must not be invented after refresh. Render all external job text as escaped React text; no `dangerouslySetInnerHTML`. Validate external links using the existing M03 safe-URL policy and use `noopener noreferrer`.

## 8. Failure, privacy, and security controls

- Require the existing verified-principal dependency; unverified, anonymous, or disabled users receive no business data.
- Enforce tenant scope in application queries and composite foreign keys, not UUID obscurity. Two-user tests cover run IDs, nested job IDs, cursor reuse, and guessed IDs.
- Never return distinguishable foreign-versus-absent errors. Never disclose fact/evidence existence across users.
- Enforce snapshot expiration on every read; cleanup is best-effort retention hygiene, not the authorization boundary.
- A failed/incomplete snapshot creation leaves no visible partial run. Use a transaction; unique constraints and bounded work prevent duplicate rows.
- Treat job content and candidate assertions as untrusted display data. No outbound network, evidence fetch, prompt execution, HTML injection, or external send is part of M04.
- Log only outcome codes and non-sensitive correlation IDs. Do not log profile/job text, fact labels, evidence references, cursor contents, or request bodies.
- Audit dependency and secret changes, generated-contract drift, migration behavior, and the web session-isolation boundary.

## 9. Vertical slices and acceptance gates

| Slice | Scope | Gate |
|---|---|---|
| **M04-F01 — Pure domain engine** | Implement pure rubric v1, bounded vocabulary/parser, immutable typed results, deterministic profile fingerprint, eligibility/gap scoring, ranking, and offline synthetic domain tests. No persistence or framework integration. | `TC-M04-F01-*` passes through deterministic, adversarial offline tests and AST import-boundary validation. |
| **M04-F02 — Storage and API integration** | Add the two expiring private tables and explicit migration; implement typed M02/M03 read ports, bounded snapshot creation, three OpenAPI routes, generated TS client, owner enforcement, CSRF/Origin, no-store, expiry, cleanup, and backend security tests. | `TC-M04-F02-*` passes, including isolated migrated-schema tests; no cross-module repository imports or API drift. |
| **M04-F03 — Web UX** | Add `/jobs` match entry and `/jobs/[jobId]` explanation panel, session-gated queries, private cache isolation, pagination, safe text and link rendering. | `TC-M04-F03-*` and M02/M03 regression tests pass. |
| **M04-F04 — Release gate** | Run Gate A, isolated Gate B and migration/sentinel checks; perform security/privacy review, record actual evidence, update handover and traceability. | `TC-M04-F04-*` evidence recorded; all waivers explicit. No criteria are passed by this planning LLD. |

Acceptance evidence and Local MVP deferrals are recorded in [TRACEABILITY](../../planning/TRACEABILITY.md). M04 Local MVP closure does not close product requirements; full R06C remains Pending until M05 resume comparison is implemented and accepted.

## 10. Explicit non-goals and remaining implementation details

No new package is selected for M04. Use current SQLAlchemy/Alembic, FastAPI/Pydantic, generated OpenAPI client, and existing frontend test stack. No Redis/Celery, vector database, LLM, browser automation, or source adapter is required.

Before F01 code begins, record the exact initial vocabulary and aliases, recognized headings and bullet rules, database query/index plan, operational invocation for bounded cleanup, POST rate limit, and cursor format in implementation-ready tests. These details may refine the implementation but must not weaken the owner-locked table, 500-job, 24-hour, category, rubric-version, module-boundary, API, or R06C constraints above.
