from typing import Protocol
from uuid import UUID

from job_matching import JobInput

from resume_generation.domain import OmissionAnalysis, ProfileSnapshot, Resume, Selection


class AssemblerPort(Protocol):
    def __call__(
        self, snapshot: ProfileSnapshot, selection: Selection, *, owner_user_id: UUID
    ) -> Resume: ...


class VerifierPort(Protocol):
    def __call__(
        self,
        snapshot: ProfileSnapshot,
        selection: Selection,
        resume: Resume,
        *,
        owner_user_id: UUID,
    ) -> None: ...


class OmissionAnalyzerPort(Protocol):
    def __call__(
        self,
        snapshot: ProfileSnapshot,
        selection: Selection,
        resume: Resume,
        job: JobInput,
        *,
        owner_user_id: UUID,
    ) -> OmissionAnalysis: ...
