from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RequirementCode = Literal[
    "aws",
    "azure",
    "cicd",
    "cpp",
    "csharp",
    "docker",
    "fastapi",
    "gcp",
    "git",
    "go",
    "graphql",
    "java",
    "javascript",
    "kubernetes",
    "linux",
    "mongodb",
    "mysql",
    "nextjs",
    "nodejs",
    "postgresql",
    "python",
    "react",
    "redis",
    "rest",
    "rust",
    "sql",
    "terraform",
    "typescript",
    "unrecognized",
]
GapCategory = Literal[
    "supported_with_evidence",
    "candidate_asserted_only",
    "not_documented_in_profile",
    "uncertain_requirement",
]
Count = Annotated[int, Field(ge=0, le=100)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Coverage(StrictModel):
    total: Count
    supported_with_evidence: Count
    candidate_asserted_only: Count
    not_documented_in_profile: Count
    uncertain_requirement: Count


class Finding(StrictModel):
    term_code: RequirementCode
    priority: Literal["mandatory", "preferred", "unknown"]
    gap_category: GapCategory
    matched_fact_ids: list[UUID] = Field(max_length=1000)
    evidence_reference_ids: list[UUID] = Field(max_length=1000)


class MatchSummary(StrictModel):
    mandatory_coverage: Coverage
    preferred_coverage: Coverage
    unknown_priority_count: Count
    findings: list[Finding] = Field(max_length=100)


class MatchCreate(StrictModel):
    status: Literal["active", "stale"] = "active"
    source_id: UUID | None = None


class MatchCreated(StrictModel):
    run_id: UUID
    rubric_version: Literal["v1"]
    created_at: datetime
    expires_at: datetime
    count: Annotated[int, Field(ge=0, le=500)]
    next_after: str | None


class CurrentJob(StrictModel):
    id: UUID
    title: str
    organization: str
    location: str | None
    description: str | None
    updated_at: datetime
    source_id: UUID
    provider: Literal["greenhouse"]
    external_id: str
    source_url: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    source_updated_at: datetime | None
    status: Literal["active", "stale", "removed"]


class MatchItem(StrictModel):
    job_id: UUID
    rank: Annotated[int, Field(ge=1, le=500)]
    eligibility: Literal["eligible", "ineligible", "unknown"]
    snapshot_status: Literal["active", "stale"]
    current_job: CurrentJob | None
    analysis: MatchSummary


class MatchPage(StrictModel):
    items: list[MatchItem]
    next_after: str | None


class MatchDetail(StrictModel):
    run_id: UUID
    rubric_version: Literal["v1"]
    expires_at: datetime
    item: MatchItem
