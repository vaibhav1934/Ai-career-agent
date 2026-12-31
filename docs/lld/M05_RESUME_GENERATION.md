# M05 - Truthful Resume Generation Low-Level Design

**Status:** Owner-directed design decisions recorded on `docs/m05-lld`; documentation is subject to review. Implementation of each slice requires separate authorization. No acceptance criterion is passed by this document.
**Baseline:** `main` at `ef1691baffc0884270abbdd9886c54943f9a3beb`.
**Requirements:** R01 ownership; R06 truthful resumes; R06C profile-versus-resume-versus-job analysis; R07 external-send approval boundary; R08 autosave and renewed approval; R14 modularity.
**References:** [Source of Truth](../SOURCE_OF_TRUTH.md), [HLD](../HLD.md), [M02 LLD](./M02_IDENTITY_PROFILE.md), [M04 LLD](./M04_ELIGIBILITY_MATCHING.md), [threat model](../security/THREAT_MODEL.md), [ADRs](../architecture_decisions/ADR_REGISTER.md), [traceability](../../planning/TRACEABILITY.md).

## 1. Locked scope and boundaries

The owner directs the following Local MVP decisions:

1. **F01:** a pure-Python deterministic resume assembler, span-level provenance verifier and R06C omission analyzer behind typed ports. Reuse the existing `job_matching` rubric `v1` against exact rendered fact fields. LLM phrasing is deferred.
2. Select only owner-scoped `candidate_confirmed` facts; no manual free-text resume wording. Job content is untrusted: it can suggest fact selection, never supply or change resume wording or verification. Explicit per-draft opt-in is required for profile identity fields; their provenance is `profile_identity_field`, never verified evidence.
3. **F02:** owner-scoped drafts, append-only immutable versions, bounded provenance and frozen PDF artifacts; debounced idempotent autosave with optimistic concurrency; exact-version resume approval and revocation. A new version or profile/fact/evidence change invalidates affected approvals. This resume approval is not authorization to send or apply.
4. Compare immutable draft versions and approved versions with clearly different badges. Suppress comparison and job content when the source is disabled or revoked.
5. Profile deletion transactionally hard-deletes owner resume records and artifacts. Fact/evidence edits or deletion make affected versions stale and block export and approval until regeneration. Production retention and backups remain deferred.
6. Export a fixed text-only ReportLab PDF, with frozen bytes and SHA-256 artifact hash. Review the dependency, license and advisories and verify Windows/Linux CI before locking it. No HTML, XML, images, URLs or network; `python-docx` is deferred.
7. Enforce 20 drafts and 200 versions per owner, 100 selected facts per version, 64 KiB canonical JSON and 2 MiB PDF. Use streamed body limits, separately serialized rate limits, verified sessions, CSRF, exact Origin, owner scoping, indistinguishable 404s and strict log redaction.
8. **F03:** `/resumes`, `/resumes/[draftId]` and job-detail comparison use existing Next.js, Tailwind v4, shadcn/ui primitives, TanStack Query and generated OpenAPI client. **F04:** security, migration, regression and release-gate evidence.

R06, R06C, R07 and R08 remain Pending. Resume-version approval is a narrow review of a particular resume, distinct from the future application-specific approval binding owner, application, draft/artifact, recipient, channel and answers and checked at execution. Nothing here authorizes outbound messages, submissions, live ingestion or production deployment. M04 remains profile-versus-job only; this design permits a separately labeled draft preview in M05 without asserting it is approved.

## 2. Modules and trust boundaries

```mermaid
flowchart LR
  Web[Web] -->|generated client| API[Resume API]
  API --> App[Resume application service]
  App --> Domain[Pure assembler, verifier and omission analyzer]
  App -->|typed owner-scoped read port| Profile[Candidate profile]
  App -->|typed permitted-job read port| Catalog[Job catalog]
  Domain --> Rubric[Pure job_matching v1]
  App --> Store[(Private drafts, versions and artifacts)]
```

M05 owns its writes and data. Composition injects profile and catalog adapters through typed ports; M05 must not import their repositories, ORM models or private persistence helpers. The existing profile matching port supplies facts and evidence IDs but not identity fields: add an explicit owner-scoped typed identity read port instead of accessing its tables. The current catalog port enforces permission; match runs expire and are invalidated, so they are not durable resume dependencies. Keep pure domain code free of database, web, renderer and other module persistence imports. F01 tests can use synthetic typed inputs without a database.

The authenticated owner comes solely from the server session, never a request-supplied owner or profile ID. Candidate claims and job text are data, not instructions. Neither facts nor evidence references are independently verified: `candidate_confirmed` means candidate-asserted; an attached evidence metadata reference is not proof of sufficiency. No evidence URL is fetched.

## 3. Assembly and span provenance

The input is an immutable ordered selection of up to 100 distinct owned confirmed fact IDs, approved field selections and explicit identity-field opt-ins. The server reads one consistent owner-scoped profile snapshot and rejects absent, foreign, unconfirmed, stale or duplicate references rather than substituting. Identity fields are separately labeled `profile_identity_field` and are never labeled confirmed facts or evidence; missing opted-in fields are reported, not invented.

Use fixed section labels and exact candidate-provided field text; no model, free-text editing, inferred employers, dates, metrics, skills, endorsements or cross-fact phrasing. Do not silently truncate facts or combine fragments in a way that changes their meaning. Every candidate-derived output span records the exact source fact ID, source field and character offsets or an identity-field identifier, together with the linked evidence IDs at generation time. Fixed structural labels are marked as template text, not factual claims. The verifier reconstructs each span from the same authorized snapshot, checks provenance and field boundaries, rejects orphaned, changed or unconfirmed sources and ensures every non-template span is covered. Immutable typed inputs and a versioned template yield identical canonical content and provenance for identical ordered inputs.

Job-derived suggestions are separate from assembly and cannot supply text, change confirmation, opt in identity fields or approve a version. Hostile job text remains data. The PDF renderer consumes verified canonical content only. Unsupported text, a failed verifier or unsupported characters fail explicitly; no invented fallback. Candidate-controlled text can itself be misleading: determinism verifies provenance, not objective truth.

## 4. R06C omission analysis

For the owner's exact immutable version, read the current authorized profile and permitted target job through their ports. Reuse `job_matching` `v1` and its bounded vocabulary, extraction limits, ambiguity, negation and priority rules. Compare job findings for the full profile with a second view built only from the actual rendered fact fields, not every field of a referenced fact. If v1 requires a label that was not rendered, or field-level support cannot be established conservatively, return uncertainty rather than inventing support. Preserve v1 behavior; changes to its parsing/scoring require the M04 versioning/approval rule.

| Finding | Interpretation |
|---|---|
| Represented in resume | A recognized requirement is supported by rendered, candidate-confirmed fact text. |
| Profile fact omitted | A recognized requirement is supported by a confirmed profile fact but the supporting field is absent from this resume. |
| Not documented in profile | No matching fact in the profile snapshot; not a claim that the person lacks a skill. |
| Candidate asserted / insufficiently evidenced | A matching confirmed claim has no linked evidence reference; even a linked reference is not independently validated or a sufficiency determination. |
| Uncertain requirement or mapping | Unsupported, ambiguous, unconfirmed, negated, scan-limited or unclassifiable input; never upgraded to a positive or omission claim. |

Do not treat an unrecognized or empty extraction as complete job coverage; zero classified requirements is not 100%. Order recognized mandatory before preferred, then unknown, with deterministic tie-breaks. Basic static learning and interview topics can be suggested from requirement codes, clearly labeled as preparation, never as candidate facts. Show rubric version and job provenance/freshness, and distinguish the analyzed snapshot from current job data.

Draft versions show **Draft preview — not approved**; versions with a currently valid exact-version approval show **Approved version**. A stale version is labeled stale, is not presented as currently approved, and cannot export or be approved. A missing, foreign, deleted, revoked or disabled job produces a generic unavailable result; no stored snapshot or error may leak current job content. Recheck source permission at read time and define/test concurrent revocation behavior in F02; never rely solely on a past match run.

## 5. Storage, lifecycle and concurrency

UUIDs and timezone-aware UTC timestamps are used throughout. PostgreSQL stores private content and frozen artifact bytes; it is not public catalog data. Explicit Alembic migrations only, never on startup. Owner-scoped reads and composite owner `RESTRICT` foreign keys protect every parent-child relation; database constraints and transactions supplement application checks.

| Entity | Required shape and invariants |
|---|---|
| `resume_draft` | UUID, owner, profile, creation/update timestamps, current-version pointer and revision; composite owner/profile FK; at most 20 per owner. The pointer must reference a version of this same owner and draft. |
| `resume_version` | UUID, owner, draft, monotonic version number, immutable canonical structured JSON, `content_hash`, schema and renderer versions, profile snapshot fingerprint and creation time; unique owner/draft/version; canonical UTF-8 JSON at most 64 KiB. No in-place content mutation. |
| Version provenance | Bounded ordered rows mapping rendered spans to owned fact IDs/fields and evidence IDs or explicitly opted-in identity-field identifiers; template spans are separate. Composite ownership must be validated; evidence IDs are metadata, not content. |
| Frozen artifact | Owner/version-scoped immutable PDF bytes, length at most 2 MiB, `artifact_sha256`, renderer version; generated and hashed before approval. Its hash is distinct from canonical `content_hash`. |
| Version state and resume approval | Mutable state separate from immutable version content stores stale status and the current/revoked approval. Approval binds owner, draft, `resume_version_id`, `content_hash`, `artifact_sha256` and approval time; only a current, non-stale, verified version with its frozen artifact may be approved. |

At most 200 stored versions per owner. Serialize quota and write decisions per owner/draft; reject over-limit operations without partial records or silent eviction. Serialize creation, regeneration, approval, revocation and profile invalidation with a documented lock order. A new version atomically invalidates the draft's earlier resume approval. Profile/fact/evidence mutations atomically mark affected versions stale and invalidate their approvals through a profile-owned typed invalidation port; conservative invalidation of all that owner's versions is acceptable. Identity field changes and fact/evidence-link changes are included. Staleness is mutable metadata, not a rewrite of the immutable content or frozen bytes.

The UI debounces selection/identity changes and sends an idempotency key and expected draft revision. In one transaction check the key and request digest, compare revision, verify snapshot and write a version, artifact and provenance, advance revision and revoke prior approval. An identical retry returns the original outcome; key reuse with different input is rejected. Conflicting revisions return `409 Conflict` without partial writes. Rate-limit autosave separately from generation/export and approval actions; serialize each owner/operation bucket so concurrent requests cannot bypass it. Numerical request byte caps, time windows and retention for idempotency records must be specified and tested before F02 implementation; they must not weaken the locked storage bounds.

The content hash is SHA-256 over explicitly versioned canonical UTF-8 JSON, including ordering, exact text, provenance and template/schema versions; never use a normalized profile fingerprint as a substitute for exact content. Hash frozen PDF bytes separately. Check hashes, current version, stale state and owner atomically when approving or exporting; never regenerate different bytes under an existing artifact hash. A later external-send feature must independently bind and recheck all R07/R08 context and artifact bytes.

On profile deletion, the profile service invokes the resume invalidation/deletion port in the same transaction, removing approvals, provenance, artifacts, versions and drafts in FK-safe order before deleting profile records. Fact/evidence edits or deletion mark affected versions stale and revoke approval; their composite relationships must not prevent the existing M02 hard-delete behavior. A provenance representation may retain historical identifiers as non-FK references only if ownership was checked at creation and stale versions cannot be mistaken for currently verified; no dangling cross-owner association is allowed. Explicit owner deletion of drafts follows the same ordered hard-delete and quota accounting. Restores/backups, production retention, physical erasure and account deletion remain separate policy decisions; Local MVP database deletion is not a claim about backups.

## 6. API, export and failure behavior

FastAPI generates the authoritative typed OpenAPI contract and TypeScript client. Proposed owner-scoped operations: create/list/get/delete drafts; autosave selections with idempotency key and expected revision; list/get immutable versions; approve/revoke a version; download its frozen PDF; and compare a version to a permitted job. Exact route schemas are finalized in F02 before generation; no client-supplied owner or arbitrary job text/URL is accepted.

All reads require a verified active session; all state-changing operations require synchronizer CSRF and exact Origin. Absent and foreign IDs (including nested resources) return identical generic 404 status, body and headers. Return `409` for revision conflicts, stale/invalid state or limits with safe distinguishable codes where appropriate, `413` for streaming size limits, `422` for validation, `429` for rate limits and generic `503` for unavailable storage. Never expose database exceptions, profile facts, job text or request bodies in errors. Apply `Cache-Control: no-store` to every private response, including validation, 404, 413, 429, 500 and 503.

The fixed ReportLab template uses text only: no HTML/XML parsing, untrusted templates, images, URLs, network fetches, external links or caller-selected font paths. Bundle only reviewed, licensed fonts with explicit Unicode coverage; fail safely on unsupported glyphs rather than altering names. Bound time, memory, pages and bytes; verify text extraction and visual output on Windows and Linux. Review ReportLab's exact release, license, transitives, advisories and compatible Python 3.13 wheels before manifest/`uv.lock` changes; locked reproducible CI and audit are mandatory. No library is installed by this planning task.

Download frozen bytes with `Content-Disposition: attachment` and a fixed safe filename, `Content-Type: application/pdf`, `X-Content-Type-Options: nosniff`, and `Cache-Control: no-store`. Validate ownership, freshness and hash before returning bytes. Do not log request/response bodies, profile or resume text, job text, evidence metadata/URLs, cookies, CSRF tokens, hashes containing private material or database errors; use only safe outcome categories and correlation IDs.

## 7. Frontend and security tests

`/resumes` lists/creates drafts; `/resumes/[draftId]` selects confirmed facts and opted-in identity fields, shows provenance, autosave status, immutable history, staleness, exact-version approval/revocation and download. Job detail provides the comparison panel with explicit draft/approved badge, rubric version, freshness and uncertainty. Display evidence as candidate-asserted and references as unverified. Do not state that an undocumented skill is absent or guarantee fit.

Use session-gated, user-ID/session-revision-keyed TanStack Query subtrees; no requests or private rendering while unverified or revalidating. Clear private caches on logout/user switch; fence delayed successes and 401/403 callbacks by originating session identity. Guard rapid actions synchronously; do not blindly retry uncertain mutations. Display conflict, stale, revoked, quota, network and autosave failures without success-shaped fallback. Render untrusted data as escaped React text only; use existing safe URL handling for separately displayed job links, never in the PDF.

Synthetic tests must cover tenant IDOR and nested IDs, cookie/CSRF/origin failures, streamed oversize and concurrent quota/rate boundaries, idempotency and concurrent edit/approval/invalidation races, provenance tampering, malicious job text, deterministic output, exact-field omissions, deleted facts/evidence, revoked sources, no-store including error paths, log redaction and session-switch races. Migration tests use an isolated disposable database, verify restrictive owner FKs and M02/M03/M04 sentinels, upgrade twice, downgrade and re-upgrade; preserve protected volumes.

## 8. Slice plan and acceptance

| Slice | Scope | Acceptance |
|---|---|---|
| M05-F01 | Pure deterministic assembler, span verifier, typed port and R06C analyzer using rubric v1; no framework or persistence imports. | `TC-M05-F01-*` |
| M05-F02 | Explicit migration, private storage, invalidation, autosave, exact resume-version approval, ReportLab export, typed API and generated contracts. | `TC-M05-F02-*` |
| M05-F03 | Session-isolated resumes UI, version approval/export and job-detail comparison. | `TC-M05-F03-*` |
| M05-F04 | Fresh quality/security/migration/platform gates, independent review and handover with actual results and deferrals. | `TC-M05-F04-*` |

The complete criteria and Pending statuses are in [TRACEABILITY](../../planning/TRACEABILITY.md#m05-truthful-resume-generation-planning). F01-F04, hosted checks and owner acceptance have not occurred. Do not upgrade `TC-M04-F04-02` or product requirements without separate evidence and acceptance. Live-browser accessibility, production policy, backup/retention, external-send approvals and LLM phrasing are not implicitly resolved by this design.
