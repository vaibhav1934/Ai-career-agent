import hashlib
import json
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from job_matching import FactType, RequirementPriority

MAX_SELECTED_FACTS = 100
MAX_CANONICAL_BYTES = 65_536
MAX_PROFILE_FACTS = 1_000
MAX_EVIDENCE_LINKS = 10_000
SCHEMA_VERSION = "resume-v1"
TEMPLATE_VERSION = "text-v1"
SNAPSHOT_VERSION = "profile-snapshot-v1"

FactField = Literal["label", "detail"]
IdentityField = Literal["full_name", "headline", "location_city", "location_country"]
FindingCategory = Literal[
    "represented_in_resume", "profile_fact_omitted", "not_documented_in_profile", "uncertain"
]
EvidenceTier = Literal[
    "reference_not_independently_verified", "insufficiently_evidenced", "not_assessed"
]


@dataclass(frozen=True, slots=True)
class Identity:
    full_name: str | None = None
    headline: str | None = None
    location_city: str | None = None
    location_country: str | None = None


@dataclass(frozen=True, slots=True)
class Fact:
    id: UUID
    owner_user_id: UUID
    profile_id: UUID
    fact_type: FactType
    label: str
    detail: str | None
    provenance: Literal["candidate_entered", "resume_import", "profile_import"]
    confirmation_state: Literal["unconfirmed", "candidate_confirmed"]
    confirmed_at: datetime | None
    evidence_ids: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class ProfileSnapshot:
    owner_user_id: UUID
    profile_id: UUID
    identity: Identity
    facts: tuple[Fact, ...]


@dataclass(frozen=True, slots=True)
class FactSelection:
    fact_id: UUID
    fields: tuple[FactField, ...]


@dataclass(frozen=True, slots=True)
class Selection:
    snapshot_fingerprint: str
    facts: tuple[FactSelection, ...]
    identity_fields: tuple[IdentityField, ...] = ()


@dataclass(frozen=True, slots=True)
class Span:
    kind: Literal["template", "fact", "profile_identity_field"]
    start: int
    end: int
    text: str
    fact_id: UUID | None = None
    field: str | None = None
    source_start: int | None = None
    source_end: int | None = None
    evidence_ids: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class ResumeContent:
    schema_version: str
    template_version: str
    snapshot_fingerprint: str
    selection: Selection
    text: str
    spans: tuple[Span, ...]


@dataclass(frozen=True, slots=True)
class Resume:
    content: ResumeContent
    content_hash: str


@dataclass(frozen=True, slots=True)
class OmissionFinding:
    term_code: str
    priority: RequirementPriority
    category: FindingCategory
    evidence: EvidenceTier
    preparation: str | None


@dataclass(frozen=True, slots=True)
class OmissionAnalysis:
    rubric_version: str
    extraction_reason: str
    findings: tuple[OmissionFinding, ...]
    no_classified_requirements: bool


def _json_default(value: object) -> str:
    if isinstance(value, UUID):
        return str(value)
    raise TypeError("unsupported canonical value")


def canonical_json(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
            default=_json_default,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as error:
        raise ValueError("invalid canonical content") from error


def content_bytes(content: ResumeContent) -> bytes:
    result = canonical_json(asdict(content))
    if len(result) > MAX_CANONICAL_BYTES:
        raise ValueError("resume content too large")
    return result


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def validate_text(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("invalid source text")
    for character in value:
        category = unicodedata.category(character)
        if category in ("Cc", "Cs") and character not in ("\n", "\t"):
            raise ValueError("invalid source text")
        if unicodedata.bidirectional(character) in (
            "LRE",
            "RLE",
            "LRO",
            "RLO",
            "PDF",
            "LRI",
            "RLI",
            "FSI",
            "PDI",
        ) or character in ("\u061c", "\u200e", "\u200f"):
            raise ValueError("invalid source text")


def profile_snapshot_fingerprint(snapshot: ProfileSnapshot) -> str:
    if not isinstance(snapshot.owner_user_id, UUID) or not isinstance(snapshot.profile_id, UUID):
        raise TypeError("invalid snapshot owner")
    if not isinstance(snapshot.identity, Identity) or not isinstance(snapshot.facts, tuple):
        raise TypeError("invalid snapshot")
    if len(snapshot.facts) > MAX_PROFILE_FACTS:
        raise ValueError("profile snapshot too large")
    for value in asdict(snapshot.identity).values():
        if value is not None:
            validate_text(value)
    seen: set[UUID] = set()
    facts = []
    evidence_count = 0
    for fact in snapshot.facts:
        if (
            not isinstance(fact, Fact)
            or not isinstance(fact.id, UUID)
            or fact.id in seen
            or fact.owner_user_id != snapshot.owner_user_id
            or fact.profile_id != snapshot.profile_id
            or fact.fact_type
            not in (
                "skill",
                "experience",
                "education",
                "certification",
                "project",
                "work_authorization",
                "language",
            )
            or fact.confirmation_state not in ("unconfirmed", "candidate_confirmed")
            or fact.provenance not in ("candidate_entered", "resume_import", "profile_import")
            or (fact.confirmation_state == "candidate_confirmed") != (fact.confirmed_at is not None)
            or (
                fact.confirmed_at is not None
                and (
                    not isinstance(fact.confirmed_at, datetime)
                    or fact.confirmed_at.utcoffset() is None
                )
            )
            or not isinstance(fact.evidence_ids, tuple)
            or any(not isinstance(item, UUID) for item in fact.evidence_ids)
            or len(set(fact.evidence_ids)) != len(fact.evidence_ids)
        ):
            raise ValueError("invalid snapshot fact")
        seen.add(fact.id)
        evidence_count += len(fact.evidence_ids)
        if evidence_count > MAX_EVIDENCE_LINKS:
            raise ValueError("profile snapshot too large")
        validate_text(fact.label)
        if fact.detail is not None:
            validate_text(fact.detail)
        data = asdict(fact)
        data["confirmed_at"] = fact.confirmed_at.isoformat() if fact.confirmed_at else None
        data["evidence_ids"] = sorted(fact.evidence_ids, key=str)
        facts.append(data)
    facts.sort(key=lambda item: str(item["id"]))
    return digest(
        canonical_json(
            {
                "version": SNAPSHOT_VERSION,
                "owner_user_id": snapshot.owner_user_id,
                "profile_id": snapshot.profile_id,
                "identity": asdict(snapshot.identity),
                "facts": facts,
            }
        )
    )


def validate_selection(
    snapshot: ProfileSnapshot, selection: Selection, owner_user_id: UUID
) -> dict[UUID, Fact]:
    if owner_user_id != snapshot.owner_user_id:
        raise ValueError("invalid owner")
    fingerprint = profile_snapshot_fingerprint(snapshot)
    if selection.snapshot_fingerprint != fingerprint:
        raise ValueError("stale snapshot")
    if not isinstance(selection.facts, tuple) or not isinstance(selection.identity_fields, tuple):
        raise TypeError("invalid selection")
    if len(selection.facts) > MAX_SELECTED_FACTS:
        raise ValueError("too many selected facts")
    if len(set(selection.identity_fields)) != len(selection.identity_fields) or any(
        field not in ("full_name", "headline", "location_city", "location_country")
        for field in selection.identity_fields
    ):
        raise ValueError("invalid identity selection")
    for field in selection.identity_fields:
        if getattr(snapshot.identity, field) is None:
            raise ValueError("selected identity field unavailable")
    available = {fact.id: fact for fact in snapshot.facts}
    selected: dict[UUID, Fact] = {}
    for item in selection.facts:
        if (
            not isinstance(item, FactSelection)
            or item.fact_id in selected
            or item.fact_id not in available
            or not isinstance(item.fields, tuple)
            or not item.fields
            or len(set(item.fields)) != len(item.fields)
            or any(field not in ("label", "detail") for field in item.fields)
        ):
            raise ValueError("invalid fact selection")
        fact = available[item.fact_id]
        if fact.confirmation_state != "candidate_confirmed":
            raise ValueError("unconfirmed fact")
        if "detail" in item.fields and fact.detail is None:
            raise ValueError("selected fact field unavailable")
        selected[item.fact_id] = fact
    return selected
