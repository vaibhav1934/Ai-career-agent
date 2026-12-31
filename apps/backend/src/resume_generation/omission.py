from uuid import UUID

from job_matching import (
    CandidateFactInput,
    JobInput,
    ProfileInput,
    extract_requirements,
    score_job,
)

from resume_generation.domain import (
    EvidenceTier,
    Fact,
    FindingCategory,
    OmissionAnalysis,
    OmissionFinding,
    ProfileSnapshot,
    Resume,
    Selection,
)
from resume_generation.verifier import verify

_POSITIVE = frozenset({"supported_with_evidence", "candidate_asserted_only"})


def _input(fact: Fact, label: str, detail: str | None) -> CandidateFactInput:
    return CandidateFactInput(
        fact_id=fact.id,
        fact_type=fact.fact_type,
        label=label,
        detail=detail,
        confirmation_state=fact.confirmation_state,
        evidence_ids=fact.evidence_ids,
    )


def analyze(
    snapshot: ProfileSnapshot,
    selection: Selection,
    resume: Resume,
    job: JobInput,
    *,
    owner_user_id: UUID,
) -> OmissionAnalysis:
    verify(snapshot, selection, resume, owner_user_id=owner_user_id)
    if job.status == "removed":
        raise ValueError("job unavailable")
    full = ProfileInput(
        profile_id=snapshot.profile_id,
        facts=tuple(_input(fact, fact.label, fact.detail) for fact in snapshot.facts),
    )
    full_result = score_job(full, job)
    by_id = {fact.id: fact for fact in snapshot.facts}
    rendered: dict[UUID, dict[str, str]] = {}
    for span in resume.content.spans:
        if span.kind == "fact" and span.fact_id is not None and span.field is not None:
            rendered.setdefault(span.fact_id, {})[span.field] = span.text

    individual = {}
    projected = {}
    for fact_id, fields in rendered.items():
        fact = by_id[fact_id]
        individual[fact_id] = score_job(
            ProfileInput(snapshot.profile_id, (_input(fact, fact.label, fact.detail),)), job
        )
        if "label" in fields:
            projected[fact_id] = score_job(
                ProfileInput(
                    snapshot.profile_id, (_input(fact, fields["label"], fields.get("detail")),)
                ),
                job,
            )

    findings = []
    for index, finding in enumerate(full_result.findings):
        category: FindingCategory
        evidence: EvidenceTier = "not_assessed"
        if finding.gap_category == "uncertain_requirement":
            category = "uncertain"
        elif finding.gap_category == "not_documented_in_profile":
            category = "not_documented_in_profile"
        else:
            represented: list[Fact] = []
            ambiguous = False
            for fact_id in rendered:
                full_fact = individual[fact_id].findings[index]
                projected_result = projected.get(fact_id)
                if projected_result is None:
                    if full_fact.gap_category != "not_documented_in_profile":
                        ambiguous = True
                    continue
                visible = projected_result.findings[index]
                if full_fact.gap_category in _POSITIVE and visible.gap_category in _POSITIVE:
                    represented.append(by_id[fact_id])
                elif (
                    full_fact.gap_category == "uncertain_requirement"
                    or visible.gap_category == "uncertain_requirement"
                    or (
                        full_fact.gap_category in _POSITIVE
                        and visible.gap_category == "not_documented_in_profile"
                    )
                ):
                    ambiguous = True
            if represented:
                category = "represented_in_resume"
                evidence = (
                    "reference_not_independently_verified"
                    if any(fact.evidence_ids for fact in represented)
                    else "insufficiently_evidenced"
                )
            elif ambiguous:
                category = "uncertain"
            else:
                category = "profile_fact_omitted"
                evidence = (
                    "reference_not_independently_verified"
                    if finding.gap_category == "supported_with_evidence"
                    else "insufficiently_evidenced"
                )
        preparation = (
            f"Preparation topic: review {finding.term_code}."
            if finding.term_code != "unrecognized" and category != "uncertain"
            else None
        )
        findings.append(
            OmissionFinding(finding.term_code, finding.priority, category, evidence, preparation)
        )
    findings.sort(
        key=lambda item: (
            {"mandatory": 0, "preferred": 1, "unknown": 2}[item.priority],
            item.term_code,
        )
    )
    if job.description is None:
        reason = "missing_description"
        no_classified_requirements = True
    else:
        extraction = extract_requirements(job.description)
        reason = extraction.uncertainty_reason
        no_classified_requirements = not any(
            not requirement.uncertain for requirement in extraction.requirements
        )
    return OmissionAnalysis(
        full_result.algorithm_version,
        reason,
        tuple(findings),
        no_classified_requirements,
    )
