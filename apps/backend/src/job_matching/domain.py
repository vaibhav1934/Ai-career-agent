import hashlib
import json
import unicodedata
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

AlgorithmVersion = Literal["v1"]
ALGORITHM_VERSION: AlgorithmVersion = "v1"
MAX_JOBS_PER_RUN = 500

FactType = Literal[
    "skill",
    "experience",
    "education",
    "certification",
    "project",
    "work_authorization",
    "language",
]
ConfirmationState = Literal["unconfirmed", "candidate_confirmed"]
GapCategory = Literal[
    "supported_with_evidence",
    "candidate_asserted_only",
    "not_documented_in_profile",
    "uncertain_requirement",
]
RequirementPriority = Literal["mandatory", "preferred", "unknown"]
Eligibility = Literal["eligible", "ineligible", "unknown"]
EligibilitySignal = bool | None
JobStatus = Literal["active", "stale", "removed"]


@dataclass(frozen=True, slots=True)
class CandidateFactInput:
    fact_id: UUID
    fact_type: FactType
    label: str
    detail: str | None = None
    confirmation_state: ConfirmationState = "unconfirmed"
    evidence_ids: tuple[UUID, ...] = ()

    def __post_init__(self) -> None:
        if self.fact_type not in (
            "skill",
            "experience",
            "education",
            "certification",
            "project",
            "work_authorization",
            "language",
        ):
            raise ValueError("invalid fact type")
        if not isinstance(self.label, str) or (
            self.detail is not None and not isinstance(self.detail, str)
        ):
            raise TypeError("fact text fields must be strings")
        if not isinstance(self.evidence_ids, tuple):
            raise TypeError("evidence_ids must be an immutable tuple")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("evidence_ids must be unique")
        if self.confirmation_state not in ("unconfirmed", "candidate_confirmed"):
            raise ValueError("invalid confirmation state")


@dataclass(frozen=True, slots=True)
class ProfileInput:
    profile_id: UUID
    facts: tuple[CandidateFactInput, ...] = ()
    requires_visa_sponsorship: bool | None = None
    location_country: str | None = None
    work_authorization_countries: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.facts, tuple):
            raise TypeError("facts must be an immutable tuple")
        if self.location_country is not None and not isinstance(self.location_country, str):
            raise TypeError("location_country must be a string")
        if self.work_authorization_countries is not None and not isinstance(
            self.work_authorization_countries, tuple
        ):
            raise TypeError("work_authorization_countries must be an immutable tuple")
        if self.work_authorization_countries is not None and any(
            not isinstance(country, str) for country in self.work_authorization_countries
        ):
            raise TypeError("work authorization countries must be strings")
        fact_ids = tuple(fact.fact_id for fact in self.facts)
        if len(set(fact_ids)) != len(fact_ids):
            raise ValueError("profile facts must have unique identifiers")


@dataclass(frozen=True, slots=True)
class EligibilitySignals:
    """Explicit structured comparisons; None means the dimension is unknown."""

    work_authorization: EligibilitySignal = None
    sponsorship: EligibilitySignal = None
    location: EligibilitySignal = None

    def __post_init__(self) -> None:
        if any(
            signal is not None and type(signal) is not bool
            for signal in (self.work_authorization, self.sponsorship, self.location)
        ):
            raise TypeError("eligibility signals must be bool or None")


@dataclass(frozen=True, slots=True)
class JobInput:
    canonical_job_id: UUID
    description: str | None
    status: JobStatus = "active"
    eligibility: EligibilitySignals = EligibilitySignals()

    def __post_init__(self) -> None:
        if self.status not in ("active", "stale", "removed"):
            raise ValueError("invalid job status")
        if self.description is not None and not isinstance(self.description, str):
            raise TypeError("job description must be plain text or None")
        if not isinstance(self.eligibility, EligibilitySignals):
            raise TypeError("eligibility must be structured EligibilitySignals")


@dataclass(frozen=True, slots=True)
class RequirementFinding:
    term_code: str
    priority: RequirementPriority
    gap_category: GapCategory
    matched_fact_ids: tuple[UUID, ...] = ()
    evidence_reference_ids: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class Coverage:
    total: int
    supported_with_evidence: int
    candidate_asserted_only: int
    not_documented_in_profile: int
    uncertain_requirement: int


@dataclass(frozen=True, slots=True)
class JobEvaluation:
    algorithm_version: AlgorithmVersion
    canonical_job_id: UUID
    profile_fingerprint: str
    eligibility: Eligibility
    status: JobStatus
    findings: tuple[RequirementFinding, ...]
    mandatory_coverage: Coverage
    preferred_coverage: Coverage
    unknown_priority_count: int


@dataclass(frozen=True, slots=True)
class RankedJob:
    rank: int
    evaluation: JobEvaluation


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def profile_input_fingerprint(profile: ProfileInput) -> str:
    """Return a stable SHA-256 digest of the profile inputs used by the rubric."""
    facts = sorted(profile.facts, key=lambda fact: str(fact.fact_id))
    payload = {
        "profile_id": str(profile.profile_id),
        "requires_visa_sponsorship": profile.requires_visa_sponsorship,
        "location_country": (
            _normalized(profile.location_country) if profile.location_country is not None else None
        ),
        "work_authorization_countries": (
            sorted(_normalized(country) for country in profile.work_authorization_countries)
            if profile.work_authorization_countries is not None
            else None
        ),
        "facts": [
            {
                "fact_id": str(fact.fact_id),
                "fact_type": fact.fact_type,
                "label": _normalized(fact.label),
                "detail": _normalized(fact.detail) if fact.detail is not None else None,
                "confirmation_state": fact.confirmation_state,
                "evidence_ids": sorted(str(evidence_id) for evidence_id in fact.evidence_ids),
            }
            for fact in facts
        ],
    }
    try:
        canonical = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (UnicodeEncodeError, TypeError, ValueError) as error:
        raise ValueError("invalid profile input") from error
    return hashlib.sha256(canonical).hexdigest()


def evaluate_eligibility(signals: EligibilitySignals) -> Eligibility:
    dimensions = (
        signals.work_authorization,
        signals.sponsorship,
        signals.location,
    )
    if any(signal is False for signal in dimensions):
        return "ineligible"
    if all(signal is True for signal in dimensions):
        return "eligible"
    return "unknown"
