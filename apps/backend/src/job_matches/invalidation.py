from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from job_matches.models import JobMatchItem, JobMatchRun


class MatchRunInvalidator:
    def invalidate(self, session: Session, *, owner_user_id: UUID) -> None:
        run_ids = select(JobMatchRun.id).where(JobMatchRun.owner_user_id == owner_user_id)
        session.execute(
            delete(JobMatchItem).where(
                JobMatchItem.owner_user_id == owner_user_id,
                JobMatchItem.run_id.in_(run_ids),
            )
        )
        session.execute(delete(JobMatchRun).where(JobMatchRun.owner_user_id == owner_user_id))
