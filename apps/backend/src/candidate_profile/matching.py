from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from core.models import CandidateFact, FactEvidence
from core.ownership import OwnedResourceNotFound, get_owned_profile
from sqlalchemy import select
from sqlalchemy.orm import Session

MAX_PROFILE_FACTS = 1000
MAX_EVIDENCE_LINKS = 10000


@dataclass(frozen=True, slots=True)
class MatchingFact:
    id: UUID
    fact_type: str
    label: str
    detail: str | None
    confirmation_state: str
    evidence_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class MatchingProfile:
    id: UUID
    location_country: str | None
    requires_visa_sponsorship: bool | None
    facts: tuple[MatchingFact, ...]


class ProfileReadPort(Protocol):
    def read_matching_profile(self, *, owner_user_id: UUID) -> MatchingProfile | None: ...


class ProfileSnapshotTooLarge(Exception):
    pass


class ProfileMatchingReader:
    def __init__(self, session: Session) -> None:
        self.session = session

    def read_matching_profile(self, *, owner_user_id: UUID) -> MatchingProfile | None:
        try:
            profile = get_owned_profile(self.session, owner_user_id=owner_user_id, for_update=True)
        except OwnedResourceNotFound:
            return None
        facts = self.session.scalars(
            select(CandidateFact)
            .where(
                CandidateFact.owner_user_id == owner_user_id,
                CandidateFact.profile_id == profile.id,
            )
            .order_by(CandidateFact.id)
            .limit(MAX_PROFILE_FACTS + 1)
        ).all()
        if len(facts) > MAX_PROFILE_FACTS:
            raise ProfileSnapshotTooLarge
        links = self.session.execute(
            select(FactEvidence.fact_id, FactEvidence.evidence_id)
            .join(CandidateFact, CandidateFact.id == FactEvidence.fact_id)
            .where(
                FactEvidence.owner_user_id == owner_user_id,
                CandidateFact.owner_user_id == owner_user_id,
                CandidateFact.profile_id == profile.id,
            )
            .order_by(FactEvidence.fact_id, FactEvidence.evidence_id)
            .limit(MAX_EVIDENCE_LINKS + 1)
        ).all()
        if len(links) > MAX_EVIDENCE_LINKS:
            raise ProfileSnapshotTooLarge
        evidence_by_fact: dict[UUID, list[UUID]] = {}
        for fact_id, evidence_id in links:
            evidence_by_fact.setdefault(fact_id, []).append(evidence_id)
        return MatchingProfile(
            id=profile.id,
            location_country=profile.location_country,
            requires_visa_sponsorship=profile.requires_visa_sponsorship,
            facts=tuple(
                MatchingFact(
                    id=fact.id,
                    fact_type=fact.fact_type,
                    label=fact.label,
                    detail=fact.detail,
                    confirmation_state=fact.confirmation_state,
                    evidence_ids=tuple(evidence_by_fact.get(fact.id, [])),
                )
                for fact in facts
            ),
        )
