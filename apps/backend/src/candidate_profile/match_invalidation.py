from typing import Protocol
from uuid import UUID

from sqlalchemy.orm import Session


class MatchRunInvalidationPort(Protocol):
    def invalidate(self, session: Session, *, owner_user_id: UUID) -> None: ...
