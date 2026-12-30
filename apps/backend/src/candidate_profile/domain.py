from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

FactType = Literal[
    "skill",
    "experience",
    "education",
    "certification",
    "project",
    "work_authorization",
    "language",
]
Provenance = Literal["candidate_entered", "resume_import", "profile_import"]
ConfirmationState = Literal["unconfirmed", "candidate_confirmed"]
EvidenceType = Literal[
    "resume_excerpt",
    "certificate_ref",
    "portfolio_url",
    "employment_record",
    "project_ref",
    "education_record",
]


@dataclass(frozen=True)
class CandidateConfirmedFact:
    id: UUID
    profile_id: UUID
    fact_type: str
    label: str
    detail: str | None
    provenance: str
    confirmed_at: datetime


def confirmation_changes(
    *,
    current_state: str,
    requested_state: object,
    content_changed: bool,
    now: datetime,
) -> dict[str, object]:
    if requested_state == "candidate_confirmed":
        if current_state != requested_state or content_changed:
            return {"confirmed_at": now}
    elif requested_state == "unconfirmed" or (content_changed and requested_state is None):
        return {"confirmation_state": "unconfirmed", "confirmed_at": None}
    return {}


def require_fields(
    values: Mapping[str, object],
    *,
    allowed: AbstractSet[str],
    required: AbstractSet[str] = frozenset(),
) -> None:
    if values.keys() - allowed or required - values.keys():
        raise ValueError("invalid profile fields")
