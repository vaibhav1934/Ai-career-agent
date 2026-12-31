from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from core.models import CandidateFact, CandidateProfile, EvidenceRecord
from core.ownership import (
    create_owned,
    delete_all_owned,
    delete_all_owned_links,
    delete_owned,
    delete_owned_fact_evidence,
    get_owned,
    get_owned_profile,
    insert_owned_fact_evidence,
    insert_owned_profile_if_absent,
    list_owned_fact_evidence,
    list_owned_page,
    update_owned,
)
from sqlalchemy.orm import Session, sessionmaker

from candidate_profile.domain import CandidateConfirmedFact, confirmation_changes, require_fields
from candidate_profile.match_invalidation import MatchRunInvalidationPort


class ProfileService:
    def __init__(
        self, sessions: sessionmaker[Session], invalidator: MatchRunInvalidationPort
    ) -> None:
        self.sessions = sessions
        self.invalidator = invalidator

    def get_profile(self, *, owner_user_id: UUID) -> CandidateProfile:
        with self.sessions() as session:
            return get_owned_profile(session, owner_user_id=owner_user_id)

    def put_profile(
        self, *, owner_user_id: UUID, values: Mapping[str, object]
    ) -> tuple[CandidateProfile, bool]:
        fields = {
            "full_name",
            "headline",
            "location_country",
            "location_city",
            "requires_visa_sponsorship",
        }
        require_fields(values, allowed=fields, required=fields)
        with self.sessions.begin() as session:
            created = insert_owned_profile_if_absent(
                session, owner_user_id=owner_user_id, values=values
            )
            profile = get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            if not created:
                self.invalidator.invalidate(session, owner_user_id=owner_user_id)
                profile = update_owned(
                    session,
                    CandidateProfile,
                    owner_user_id=owner_user_id,
                    resource_id=profile.id,
                    changes={**values, "updated_at": datetime.now(UTC)},
                )
            return profile, created

    def delete_profile(self, *, owner_user_id: UUID) -> None:
        with self.sessions.begin() as session:
            profile = get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            delete_all_owned_links(session, owner_user_id=owner_user_id)
            delete_all_owned(session, CandidateFact, owner_user_id=owner_user_id)
            delete_all_owned(session, EvidenceRecord, owner_user_id=owner_user_id)
            delete_owned(
                session, CandidateProfile, resource_id=profile.id, owner_user_id=owner_user_id
            )

    def list_facts(self, *, owner_user_id: UUID, limit: int, offset: int) -> list[CandidateFact]:
        with self.sessions() as session:
            profile = get_owned_profile(session, owner_user_id=owner_user_id)
            return list_owned_page(
                session,
                CandidateFact,
                owner_user_id=owner_user_id,
                filters=(CandidateFact.profile_id == profile.id,),
                limit=limit,
                offset=offset,
            )

    def list_confirmed_facts(
        self, *, owner_user_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[CandidateConfirmedFact]:
        with self.sessions() as session:
            profile = get_owned_profile(session, owner_user_id=owner_user_id)
            facts = list_owned_page(
                session,
                CandidateFact,
                owner_user_id=owner_user_id,
                filters=(
                    CandidateFact.profile_id == profile.id,
                    CandidateFact.confirmation_state == "candidate_confirmed",
                ),
                limit=limit,
                offset=offset,
            )
            result = []
            for fact in facts:
                if fact.confirmed_at is None:
                    raise ValueError("confirmed fact has no confirmation timestamp")
                result.append(
                    CandidateConfirmedFact(
                        id=fact.id,
                        profile_id=fact.profile_id,
                        fact_type=fact.fact_type,
                        label=fact.label,
                        detail=fact.detail,
                        provenance=fact.provenance,
                        confirmed_at=fact.confirmed_at,
                    )
                )
            return result

    def create_fact(self, *, owner_user_id: UUID, values: Mapping[str, object]) -> CandidateFact:
        require_fields(
            values,
            allowed={"fact_type", "label", "detail", "provenance"},
            required={"fact_type", "label", "provenance"},
        )
        with self.sessions.begin() as session:
            profile = get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            return create_owned(
                session,
                CandidateFact(profile_id=profile.id, owner_user_id=owner_user_id, **values),
                owner_user_id=owner_user_id,
            )

    def get_fact(self, *, owner_user_id: UUID, fact_id: UUID) -> CandidateFact:
        with self.sessions() as session:
            return get_owned(
                session, CandidateFact, owner_user_id=owner_user_id, resource_id=fact_id
            )

    def patch_fact(
        self, *, owner_user_id: UUID, fact_id: UUID, values: Mapping[str, object]
    ) -> CandidateFact:
        require_fields(values, allowed={"fact_type", "label", "detail", "confirmation_state"})
        with self.sessions.begin() as session:
            get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            fact = get_owned(
                session, CandidateFact, owner_user_id=owner_user_id, resource_id=fact_id
            )
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            changes = dict(values)
            content_changed = any(
                name in changes and changes[name] != getattr(fact, name)
                for name in ("fact_type", "label", "detail")
            )
            changes.update(
                confirmation_changes(
                    current_state=fact.confirmation_state,
                    requested_state=changes.get("confirmation_state"),
                    content_changed=content_changed,
                    now=datetime.now(UTC),
                )
            )
            if changes:
                changes["updated_at"] = datetime.now(UTC)
            return update_owned(
                session,
                CandidateFact,
                owner_user_id=owner_user_id,
                resource_id=fact_id,
                changes=changes,
            )

    def delete_fact(self, *, owner_user_id: UUID, fact_id: UUID) -> None:
        with self.sessions.begin() as session:
            get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            get_owned(session, CandidateFact, owner_user_id=owner_user_id, resource_id=fact_id)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            delete_owned_fact_evidence(session, owner_user_id=owner_user_id, fact_id=fact_id)
            delete_owned(session, CandidateFact, owner_user_id=owner_user_id, resource_id=fact_id)

    def list_evidence(
        self, *, owner_user_id: UUID, limit: int, offset: int
    ) -> list[EvidenceRecord]:
        with self.sessions() as session:
            profile = get_owned_profile(session, owner_user_id=owner_user_id)
            return list_owned_page(
                session,
                EvidenceRecord,
                owner_user_id=owner_user_id,
                filters=(EvidenceRecord.profile_id == profile.id,),
                limit=limit,
                offset=offset,
            )

    def create_evidence(
        self, *, owner_user_id: UUID, values: Mapping[str, object]
    ) -> EvidenceRecord:
        require_fields(
            values,
            allowed={"evidence_type", "title", "summary", "reference_url"},
            required={"evidence_type", "title"},
        )
        with self.sessions.begin() as session:
            profile = get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            return create_owned(
                session,
                EvidenceRecord(profile_id=profile.id, owner_user_id=owner_user_id, **values),
                owner_user_id=owner_user_id,
            )

    def get_evidence(self, *, owner_user_id: UUID, evidence_id: UUID) -> EvidenceRecord:
        with self.sessions() as session:
            return get_owned(
                session, EvidenceRecord, owner_user_id=owner_user_id, resource_id=evidence_id
            )

    def patch_evidence(
        self, *, owner_user_id: UUID, evidence_id: UUID, values: Mapping[str, object]
    ) -> EvidenceRecord:
        require_fields(values, allowed={"evidence_type", "title", "summary", "reference_url"})
        with self.sessions.begin() as session:
            get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            changes = dict(values)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            if changes:
                changes["updated_at"] = datetime.now(UTC)
            return update_owned(
                session,
                EvidenceRecord,
                owner_user_id=owner_user_id,
                resource_id=evidence_id,
                changes=changes,
            )

    def delete_evidence(self, *, owner_user_id: UUID, evidence_id: UUID) -> None:
        with self.sessions.begin() as session:
            get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            get_owned(session, EvidenceRecord, owner_user_id=owner_user_id, resource_id=evidence_id)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            delete_owned_fact_evidence(
                session, owner_user_id=owner_user_id, evidence_id=evidence_id
            )
            delete_owned(
                session, EvidenceRecord, owner_user_id=owner_user_id, resource_id=evidence_id
            )

    def list_fact_evidence(
        self, *, owner_user_id: UUID, fact_id: UUID, limit: int, offset: int
    ) -> list[EvidenceRecord]:
        with self.sessions() as session:
            get_owned(session, CandidateFact, owner_user_id=owner_user_id, resource_id=fact_id)
            return list_owned_fact_evidence(
                session, owner_user_id=owner_user_id, fact_id=fact_id, limit=limit, offset=offset
            )

    def set_link(
        self, *, owner_user_id: UUID, fact_id: UUID, evidence_id: UUID, linked: bool
    ) -> None:
        with self.sessions.begin() as session:
            get_owned_profile(session, owner_user_id=owner_user_id, for_update=True)
            get_owned(session, CandidateFact, owner_user_id=owner_user_id, resource_id=fact_id)
            get_owned(session, EvidenceRecord, owner_user_id=owner_user_id, resource_id=evidence_id)
            self.invalidator.invalidate(session, owner_user_id=owner_user_id)
            if linked:
                insert_owned_fact_evidence(
                    session, owner_user_id=owner_user_id, fact_id=fact_id, evidence_id=evidence_id
                )
            else:
                delete_owned_fact_evidence(
                    session,
                    owner_user_id=owner_user_id,
                    fact_id=fact_id,
                    evidence_id=evidence_id,
                    require_one=True,
                )
