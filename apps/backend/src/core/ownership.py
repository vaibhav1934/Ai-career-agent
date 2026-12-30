from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from core.models import CandidateProfile, EvidenceRecord, FactEvidence, OwnedEntity


class OwnerTagged(Protocol):
    owner_user_id: UUID


class OwnedResourceNotFound(Exception):
    pass


@dataclass(frozen=True)
class OwnedResourceReference:
    model: type[OwnedEntity]
    resource_id: UUID


def create_owned[T: OwnedEntity](
    session: Session,
    resource: T,
    *,
    owner_user_id: UUID,
) -> T:
    if resource.owner_user_id != owner_user_id:
        raise OwnedResourceNotFound
    session.add(resource)
    session.flush()
    return resource


def get_owned[T: OwnedEntity](
    session: Session,
    model: type[T],
    *,
    resource_id: UUID,
    owner_user_id: UUID,
) -> T:
    resource = session.scalar(
        select(model).where(
            model.id == resource_id,
            model.owner_user_id == owner_user_id,
        )
    )
    if resource is None:
        raise OwnedResourceNotFound
    return resource


def list_owned[T: OwnedEntity](
    session: Session,
    model: type[T],
    *,
    owner_user_id: UUID,
) -> list[T]:
    return list(session.scalars(select(model).where(model.owner_user_id == owner_user_id)).all())


def update_owned[T: OwnedEntity](
    session: Session,
    model: type[T],
    *,
    resource_id: UUID,
    owner_user_id: UUID,
    changes: Mapping[str, object],
) -> T:
    if {"id", "owner_user_id"} & changes.keys():
        raise ValueError("resource identity and ownership are immutable")
    if changes:
        updated_id = session.scalar(
            update(model)
            .where(
                model.id == resource_id,
                model.owner_user_id == owner_user_id,
            )
            .values(dict(changes))
            .returning(model.id)
        )
        if updated_id is None:
            raise OwnedResourceNotFound
    return get_owned(
        session,
        model,
        resource_id=resource_id,
        owner_user_id=owner_user_id,
    )


def delete_owned[T: OwnedEntity](
    session: Session,
    model: type[T],
    *,
    resource_id: UUID,
    owner_user_id: UUID,
) -> None:
    deleted_id = session.scalar(
        delete(model)
        .where(
            model.id == resource_id,
            model.owner_user_id == owner_user_id,
        )
        .returning(model.id)
    )
    if deleted_id is None:
        raise OwnedResourceNotFound
    session.flush()


def link_owned(
    session: Session,
    resource: OwnerTagged,
    *,
    owner_user_id: UUID,
    references: Sequence[OwnedResourceReference],
) -> None:
    if resource.owner_user_id != owner_user_id:
        raise OwnedResourceNotFound
    for reference in references:
        get_owned(
            session,
            reference.model,
            resource_id=reference.resource_id,
            owner_user_id=owner_user_id,
        )
    session.add(resource)
    session.flush()


def get_owned_profile(
    session: Session, *, owner_user_id: UUID, for_update: bool = False
) -> CandidateProfile:
    statement = select(CandidateProfile).where(CandidateProfile.owner_user_id == owner_user_id)
    if for_update:
        statement = statement.with_for_update()
    profile = session.scalar(statement)
    if profile is None:
        raise OwnedResourceNotFound
    return profile


def insert_owned_profile_if_absent(
    session: Session, *, owner_user_id: UUID, values: Mapping[str, object]
) -> bool:
    if {"id", "owner_user_id"} & values.keys():
        raise ValueError("resource identity and ownership are immutable")
    created = session.scalar(
        insert(CandidateProfile)
        .values(owner_user_id=owner_user_id, **values)
        .on_conflict_do_nothing(index_elements=[CandidateProfile.owner_user_id])
        .returning(CandidateProfile.id)
    )
    return created is not None


def list_owned_page[T: OwnedEntity](
    session: Session,
    model: type[T],
    *,
    owner_user_id: UUID,
    filters: Sequence[ColumnElement[bool]] = (),
    limit: int,
    offset: int,
) -> list[T]:
    statement = (
        select(model)
        .where(model.owner_user_id == owner_user_id, *filters)
        .order_by(model.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(statement).all())


def insert_owned_fact_evidence(
    session: Session, *, owner_user_id: UUID, fact_id: UUID, evidence_id: UUID
) -> None:
    session.execute(
        insert(FactEvidence)
        .values(owner_user_id=owner_user_id, fact_id=fact_id, evidence_id=evidence_id)
        .on_conflict_do_nothing(index_elements=[FactEvidence.fact_id, FactEvidence.evidence_id])
    )


def delete_owned_fact_evidence(
    session: Session,
    *,
    owner_user_id: UUID,
    fact_id: UUID | None = None,
    evidence_id: UUID | None = None,
    require_one: bool = False,
) -> None:
    if fact_id is None and evidence_id is None:
        raise ValueError("fact or evidence identifier is required")
    filters: list[ColumnElement[bool]] = [FactEvidence.owner_user_id == owner_user_id]
    if fact_id is not None:
        filters.append(FactEvidence.fact_id == fact_id)
    if evidence_id is not None:
        filters.append(FactEvidence.evidence_id == evidence_id)
    deleted = session.execute(delete(FactEvidence).where(*filters).returning(FactEvidence.fact_id))
    if require_one and deleted.first() is None:
        raise OwnedResourceNotFound


def list_owned_fact_evidence(
    session: Session, *, owner_user_id: UUID, fact_id: UUID, limit: int, offset: int
) -> list[EvidenceRecord]:
    statement = (
        select(EvidenceRecord)
        .join(FactEvidence, FactEvidence.evidence_id == EvidenceRecord.id)
        .where(
            FactEvidence.owner_user_id == owner_user_id,
            FactEvidence.fact_id == fact_id,
            EvidenceRecord.owner_user_id == owner_user_id,
        )
        .order_by(EvidenceRecord.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(statement).all())


def delete_all_owned_links(session: Session, *, owner_user_id: UUID) -> None:
    session.execute(delete(FactEvidence).where(FactEvidence.owner_user_id == owner_user_id))


def delete_all_owned[T: OwnedEntity](
    session: Session, model: type[T], *, owner_user_id: UUID
) -> None:
    session.execute(delete(model).where(model.owner_user_id == owner_user_id))
