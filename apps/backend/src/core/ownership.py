from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from core.models import OwnedEntity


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
