# AI Career Agent — Source of Truth v1.2
**Date:** 26 December 2026 | **Status:** Consolidated draft; not yet implementation-approved

## 1. Product vision
A free, owner-funded, multi-user career assistant that discovers relevant jobs, helps candidates prepare truthful applications, assists with approved submissions, tracks outcomes and supports interview preparation. Support domestic and international searches, including candidates applying from India. Never promise employment, sponsorship or complete job coverage.

## 2. Requirements baseline
Status: C = explicitly confirmed user constraint; B = recovered prior design baseline; P = proposed implementation decision requiring validation.

| ID | Status | Requirement | Release |
|---|---|---|---|
| R01 | B | Free owner-funded service; multi-user accounts and isolated private data | MVP |
| R02 | C | Local desktop execution for user-specific browser operations | MVP |
| R03 | B | Shared discovery of accessible jobs from employer sites, startups, aggregators and permitted portals | MVP: one source; expand later |
| R04 | B | Normalize, deduplicate and retain source provenance and freshness | MVP |
| R05 | B | Filter eligibility and rank relevance using verified candidate profile; distinguish unknown visa sponsorship from confirmed eligibility | MVP |
| R06 | B | Tailor resumes using verified facts only; never fabricate experience | MVP |
| R06C | C | Compare job requirements against verified profile and resume; distinguish missing, omitted and insufficiently evidenced skills; provide prioritized learning and interview topics without inventing experience | MVP: basic analysis; advanced roadmap later |
| R07 | C | Human approval before sending resumes, messages or applications, including email and LinkedIn DM | All releases |
| R08 | C | Automatically save pending drafts; edits require renewed approval | MVP |
| R09 | B | Route to official portals, Workday, Greenhouse, Lever, Ashby, LinkedIn, Naukri, email or DM only where permitted | MVP: official handoff; later adapters |
| R10 | B | Track application status and authorized email responses | MVP: manual tracking; email later |
| R11 | B | User-scoped RAG over verified profile, history and permitted platform knowledge | Later |
| R12 | B | Learn from outcomes without inventing causal conclusions or leaking user data | Later |
| R13 | B | Generate personalized interview preparation | Later |
| R14 | C | Cover edge cases and preserve extensibility through modular enterprise design | All releases |

## 3. End-to-end workflow
```mermaid
flowchart TD
 A[Verified profile] --> B[Permitted job collection]
 B --> C[Normalize and deduplicate]
 C --> D[Eligibility and matching]
 D --> E[Truthful draft]
 E --> F[Autosave and review]
 F --> G{Exact version approved?}
 G -->|No or edited| F
 G -->|Yes| H[Permitted handoff or execution]
 H --> I[Verify outcome]
 I --> J[Track status]
 J --> K[Later: learning and interview preparation]
```

## 4. Architecture baseline (proposed)
Monorepo; modular monolith backend. Next.js/TypeScript web; Python/FastAPI/Pydantic/SQLAlchemy/Alembic backend; PostgreSQL as authoritative structured store; Redis/Celery for asynchronous work; LangGraph for workflows where durable orchestration is justified; pgvector and Ollama for later retrieval/inference; Tauri/Python desktop with Playwright for permitted operations and OS credential vault. Docker Compose initially; GitHub Actions for CI; Kubernetes/Terraform deferred. Use OpenAPI as the API contract source and generate TypeScript clients; avoid duplicate hand-maintained schemas. Version event schemas. Prefer Celery Beat for central schedules rather than adding a second scheduler without a demonstrated need.

## Approved M01 technical baseline
- Python: uv-managed Python 3.13.15 for the project; global Python 3.14.7 remains unchanged.
- JavaScript: Node.js 24.19.0 with a pinned pnpm release and pnpm workspaces.
- Python packages: FastAPI, Pydantic, SQLAlchemy 2, Alembic and a PostgreSQL DBAPI.
- JavaScript: Next.js and TypeScript under pnpm workspaces.
- Database: PostgreSQL 17 container image; F02 pins official `postgres:17.12-alpine` by manifest digest.
- Packaging: `uv.lock` and `pnpm-lock.yaml` are required.
- CI: GitHub Actions.
- Local infrastructure: Docker Compose.
- Isolation: project `.venv`, project-specific environment variables and no global dependency installation.
- Deferred: Redis, Celery, LangGraph, pgvector, Ollama, Kubernetes and Terraform until an approved module requires them.

CI workflow checks and GitHub branch protection are separate controls. CI defines executable validation; branch protection separately decides whether those checks block merge.

The separate Quality E2E Lifecycle Milestone 1 is an isolated mock-only coordinator, not a change to the product M01 foundation acceptance. Its [acceptance record](../planning/TRACEABILITY.md#quality-e2e-lifecycle-milestone-1-acceptance) records the current owner-selected cleanup policy, assumptions and pending owner decision.

## 5. Module inventory and LLD order
| Module | Responsibility | Dependencies / acceptance gate |
|---|---|---|
| Foundation | Configuration, CI, database, migrations, logs | Reproducible local startup; CI passes |
| Authentication/users | Identity, account lifecycle, access | Cross-user access denied |
| Candidate profile | Verified facts and evidence | Unverified claims excluded |
| Company discovery/job collection | Source registry and permitted ingestion | One source validated; rate limits respected |
| Normalization/deduplication | Canonical jobs and provenance | Re-ingestion does not duplicate same source ID |
| Eligibility/matching | Hard rules, ranking, explanation | Unknown sponsorship remains unknown |
| Skill gap analysis | Compare mandatory/preferred requirements with evidence; suggest learning | Unknown evidence is not a confirmed absence |
| Resume optimizer | Evidence-backed draft and export | Unsupported claims rejected |
| Application management/routing | Records and allowed channel selection | Unsupported channels become manual handoff |
| Approval | Immutable approved version and revocation | Any edit invalidates approval |
| Desktop/browser manager | Local sessions, tabs, timeouts | Isolated sessions; manual MFA/CAPTCHA |
| Adapters/executor/recovery | Permitted form handling and verification | Uncertain submission never blindly retried |
| Tracking/notifications | Status history and user alerts | Distinguish submitted, uncertain and manual status |
| Knowledge base/RAG | Scoped retrieval with evidence | No cross-user retrieval |
| Email intelligence | Authorized reply classification | Least privilege; no unapproved outbound messages |
| Learning/analytics | Outcome summaries and feedback | No unsupported causal claims |
| Interview preparation | Job-specific preparation | Grounded in job and verified profile |
| Administration | Operations, quotas, support | Audited privileged access |

## 6. Core contracts and invariants
Proposed resources: User, CandidateFact, Evidence, JobSource, Job, JobMatch, Application, DraftVersion, Approval, ExecutionAttempt, StatusEvent. Each private resource has an owner; public job data is separated. Approval binds user, application, draft hash, recipient, channel and answers; enforce at execution time, with expiration/revocation and concurrency checks. Draft changes invalidate approval. External content is untrusted data, not instructions. No secrets in logs or shared job storage. Use idempotency keys for internal commands and reconcile uncertain external outcomes before any retry. Suggested application states: DRAFT, PENDING_APPROVAL, APPROVED, EXECUTING, SUBMITTED, UNKNOWN, FAILED, WITHDRAWN; separate hiring outcome from execution status.

## 7. Non-functional requirements and threat model baseline
- Security: TLS, least privilege, tenant isolation, local credential storage, audited sensitive operations; protect against IDOR, prompt injection, malicious job pages, SSRF, credential theft and replay.
- Privacy: minimize collected personal data; consent for email access; retention/deletion/export policy to be finalized; no cross-user learning from private content without explicit authorization.
- Reliability: bounded retries, dead-letter handling, checkpointed workflows where needed, backup/restore tests, graceful offline desktop behavior.
- Quality: typed contracts, unit/integration/end-to-end tests, AI factuality evaluation, dependency and secret scanning, review gates.
- Operations: structured redacted logs, correlation IDs, queue and error metrics, health checks, documented rollback.
- Accessibility, latency, capacity, availability, retention, recovery objectives and cost budgets need measurable targets before production.

## 8. MVP and acceptance
One verified profile -> one permitted job source -> deduplicated listing -> eligibility/match -> skill gap analysis -> truthful resume draft -> autosave -> explicit approval -> official portal handoff or permitted assisted execution -> recorded outcome. No automated external sending without approval. No requirement to implement all future sources, RAG, email, Kubernetes or microservices before this slice works.

## 9. Validation and development gates
1. Confirm source permissions and desktop operating system/hardware; test local model only if required for MVP.
2. Prototype Tauri/Python communication, isolated Playwright session and interrupted execution; use mock forms before real permitted portals.
3. Finalize first-slice HLD and ADRs (module boundaries, contract ownership, identity, local/cloud data placement, workflow and queue semantics).
4. Write implementation-ready LLD per module: component/sequence diagrams, schemas, APIs, classes, state transitions, failure paths, security, tests and acceptance criteria.
5. Create backlog and repository foundation in parallel; implement first slice after its relevant gates pass.
6. Stage, test, review security and privacy, deploy with rollback; expand only after evidence.

## 10. Open decisions (not blockers for repository scaffolding)
- Initial job source and its permission model; portal coverage cannot be guaranteed.
- Supported desktop OS, hardware, local inference performance and model choice.
- Production identity provider, hosting region, operating budget, capacity and availability targets. The owner has approved the M02-F01 local identity architecture recorded in ADR-11; production provider/deployment choices remain open.
- Exact cloud/local split for resumes, embeddings and application artifacts; retention and deletion rules.
- MVP resume generation provider, evaluation thresholds and human review UX.
- Production email provider/scopes, later learning policy, and production legal/privacy review. Local Mailpit is approved only for development/testing.
- Candidate-profile fields, evidence storage, account export/deletion, retention periods, backup obligations, and privileged-role design. M02-F01 approval does not decide these policies.

## 11. Change control
Store this document in docs/SOURCE_OF_TRUTH.md. Assign requirement IDs to LLDs, tests and tickets. Record changes with date, rationale, affected modules and approval; keep ADRs for architectural choices. This version consolidates available conversation evidence; no repository, integrations, benchmarks or full earlier document were independently verified. Proposed decisions are not final commitments.

## 12. Change record
R06C added at user request. The recovered baseline calls the truthfulness rule R06, not R06B; preserve R06 as canonical and treat R06B as a conversational alias pending reconciliation. Basic gap analysis in MVP and advanced roadmap later is a proposed release split.

The owner approved the M02-F01 identity/session architecture recorded in ADR-11: OIDC Authorization Code + PKCE, local Keycloak, self-registration with verified-email gating, provider-managed credentials/recovery, opaque PostgreSQL sessions (30-minute idle, 12-hour absolute), immutable issuer+subject mapping, and the stated MFA, isolation, local-email, and no-paid/no-cloud constraints. The owner later approved the F01 merge at `24dc83472d74d39ca608426d9d58d08b4baacca0`. The AI-assisted code review did not rerun the test suite and was not a human independent review. Neither approval completes product requirements, partial F01 criteria, later M02 features, or production decisions.
