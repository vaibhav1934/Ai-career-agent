from typing import Protocol

from job_catalog.domain import FixtureJob


class SourceAdapter(Protocol):
    def jobs(self) -> list[FixtureJob]: ...
