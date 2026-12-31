from fractions import Fraction

from job_matching.domain import (
    ALGORITHM_VERSION,
    MAX_JOBS_PER_RUN,
    CandidateFactInput,
    Coverage,
    JobEvaluation,
    JobInput,
    ProfileInput,
    RankedJob,
    RequirementFinding,
    RequirementPriority,
    evaluate_eligibility,
    profile_input_fingerprint,
)
from job_matching.extractor import (
    SKILL_VOCABULARY,
    ExtractedRequirement,
    _contains_phrase,
    _normalize,
    extract_requirements,
)

_SUPPORTED_FACT_TYPES = frozenset({"skill", "experience", "certification", "project"})
_NEGATION_MARKERS = (
    "no",
    "not",
    "never",
    "without",
    "lack",
    "lacks",
    "lacking",
    "none",
    "neither",
    "zero",
    "0",
    "cannot",
    "unable",
    "absent",
    "can't",
    "can’t",
    "don't",
    "doesn't",
    "haven't",
    "hasn't",
    "isn't",
    "aren't",
    "don’t",
    "doesn’t",
    "haven’t",
    "hasn’t",
    "isn’t",
    "aren’t",
)


def _fact_matches(fact: CandidateFactInput, term_code: str) -> bool:
    if fact.fact_type not in _SUPPORTED_FACT_TYPES:
        return False
    skill = next((item for item in SKILL_VOCABULARY if item.code == term_code), None)
    if skill is None:
        return False
    values = (fact.label,) if fact.detail is None else (fact.label, fact.detail)
    return any(
        _contains_phrase(_normalize(value), _normalize(alias))
        for value in values
        for alias in skill.aliases
    )


def _finding(
    requirement: ExtractedRequirement, facts: tuple[CandidateFactInput, ...]
) -> RequirementFinding:
    if requirement.uncertain:
        return RequirementFinding(
            requirement.term_code, requirement.priority, "uncertain_requirement"
        )
    matches = tuple(fact for fact in facts if _fact_matches(fact, requirement.term_code))
    allowed_labels = frozenset(
        _normalize(alias)
        for skill in SKILL_VOCABULARY
        if skill.code == requirement.term_code
        for alias in skill.aliases
    )
    positive = tuple(
        fact
        for fact in matches
        if _normalize(fact.label) in allowed_labels
        and not any(
            _contains_phrase(_normalize(value), marker)
            for value in (fact.label, fact.detail or "")
            for marker in _NEGATION_MARKERS
        )
    )
    evidenced = tuple(
        fact
        for fact in positive
        if fact.confirmation_state == "candidate_confirmed" and fact.evidence_ids
    )
    if evidenced:
        return RequirementFinding(
            requirement.term_code,
            requirement.priority,
            "supported_with_evidence",
            tuple(sorted((fact.fact_id for fact in evidenced), key=str)),
            tuple(sorted({item for fact in evidenced for item in fact.evidence_ids}, key=str)),
        )
    asserted = tuple(fact for fact in positive if fact.confirmation_state == "candidate_confirmed")
    if asserted:
        return RequirementFinding(
            requirement.term_code,
            requirement.priority,
            "candidate_asserted_only",
            tuple(sorted((fact.fact_id for fact in asserted), key=str)),
        )
    if matches:
        return RequirementFinding(
            requirement.term_code, requirement.priority, "uncertain_requirement"
        )
    return RequirementFinding(
        requirement.term_code, requirement.priority, "not_documented_in_profile"
    )


def _coverage(findings: tuple[RequirementFinding, ...], priority: RequirementPriority) -> Coverage:
    selected = tuple(finding for finding in findings if finding.priority == priority)
    return Coverage(
        total=sum(finding.gap_category != "uncertain_requirement" for finding in selected),
        supported_with_evidence=sum(
            finding.gap_category == "supported_with_evidence" for finding in selected
        ),
        candidate_asserted_only=sum(
            finding.gap_category == "candidate_asserted_only" for finding in selected
        ),
        not_documented_in_profile=sum(
            finding.gap_category == "not_documented_in_profile" for finding in selected
        ),
        uncertain_requirement=sum(
            finding.gap_category == "uncertain_requirement" for finding in selected
        ),
    )


def score_job(profile: ProfileInput, job: JobInput) -> JobEvaluation:
    findings: tuple[RequirementFinding, ...]
    if job.description is None:
        findings = (RequirementFinding("unrecognized", "unknown", "uncertain_requirement"),)
    else:
        extraction = extract_requirements(job.description)
        findings = tuple(
            _finding(requirement, profile.facts) for requirement in extraction.requirements
        )
    return JobEvaluation(
        algorithm_version=ALGORITHM_VERSION,
        canonical_job_id=job.canonical_job_id,
        profile_fingerprint=profile_input_fingerprint(profile),
        eligibility=evaluate_eligibility(job.eligibility),
        status=job.status,
        findings=findings,
        mandatory_coverage=_coverage(findings, "mandatory"),
        preferred_coverage=_coverage(findings, "preferred"),
        unknown_priority_count=sum(finding.priority == "unknown" for finding in findings),
    )


def _coverage_ratio(covered: int, total: int) -> Fraction:
    return Fraction(covered, total or 1)


def _eligibility_order(value: str) -> int:
    return {"eligible": 0, "unknown": 1, "ineligible": 2}[value]


def _rank_key(
    evaluation: JobEvaluation,
) -> tuple[int, Fraction, Fraction, Fraction, Fraction, int, int, str]:
    uncertain_count = sum(
        finding.gap_category == "uncertain_requirement" for finding in evaluation.findings
    )
    return (
        _eligibility_order(evaluation.eligibility),
        -_coverage_ratio(
            evaluation.mandatory_coverage.supported_with_evidence,
            evaluation.mandatory_coverage.total,
        ),
        -_coverage_ratio(
            evaluation.mandatory_coverage.candidate_asserted_only,
            evaluation.mandatory_coverage.total,
        ),
        -_coverage_ratio(
            evaluation.preferred_coverage.supported_with_evidence,
            evaluation.preferred_coverage.total,
        ),
        -_coverage_ratio(
            evaluation.preferred_coverage.candidate_asserted_only,
            evaluation.preferred_coverage.total,
        ),
        uncertain_count,
        0 if evaluation.status == "active" else 1,
        str(evaluation.canonical_job_id),
    )


def rank_jobs(profile: ProfileInput, jobs: tuple[JobInput, ...]) -> tuple[RankedJob, ...]:
    if not isinstance(jobs, tuple):
        raise TypeError("jobs must be an immutable tuple")
    if len(jobs) > MAX_JOBS_PER_RUN:
        raise ValueError("too many jobs for one run")
    job_ids = tuple(job.canonical_job_id for job in jobs)
    if len(set(job_ids)) != len(job_ids):
        raise ValueError("jobs must have unique canonical identifiers")
    evaluations = (score_job(profile, job) for job in jobs if job.status != "removed")
    ordered = sorted(evaluations, key=_rank_key)
    return tuple(RankedJob(rank=index, evaluation=item) for index, item in enumerate(ordered, 1))
