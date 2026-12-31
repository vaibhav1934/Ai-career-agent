from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Security
from fastapi.security import APIKeyCookie
from identity.routes import require_verified_principal
from identity.service import SESSION_COOKIE, VerifiedPrincipal
from pydantic import BaseModel
from pydantic.json_schema import SkipJsonSchema

from job_catalog.service import CatalogRow, CatalogService

Status = Literal["active", "stale", "removed"]
Principal = Annotated[VerifiedPrincipal, Depends(require_verified_principal)]
Limit = Annotated[int, Query(ge=1, le=100)]


class JobResponse(BaseModel):
    id: UUID
    title: str
    organization: str
    location: str | None
    description: str | None
    source_id: UUID
    provider: Literal["greenhouse"]
    external_id: str
    source_url: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    source_updated_at: datetime | None
    status: Status

    @classmethod
    def from_row(cls, row: CatalogRow) -> "JobResponse":
        job, observation, source = row
        return cls.model_validate(
            {
                "id": job.id,
                "title": job.title,
                "organization": job.organization,
                "location": job.location,
                "description": job.description,
                "source_id": source.id,
                "provider": source.provider,
                "external_id": observation.external_id,
                "source_url": observation.source_url,
                "first_seen_at": observation.first_seen_at,
                "last_seen_at": observation.last_seen_at,
                "source_updated_at": observation.source_updated_at,
                "status": observation.status,
            }
        )


class JobPage(BaseModel):
    items: list[JobResponse]
    next_after: UUID | None


class CatalogErrorResponse(BaseModel):
    detail: str


def catalog_service(request: Request) -> CatalogService:
    return CatalogService(request.app.state.catalog_sessions)


Service = Annotated[CatalogService, Depends(catalog_service)]
errors: dict[int | str, dict[str, object]] = {
    code: {"model": CatalogErrorResponse} for code in (401, 403, 404, 422, 500, 503)
}
session_cookie = APIKeyCookie(name=SESSION_COOKIE, scheme_name="SessionCookie", auto_error=False)
router = APIRouter(responses=errors, dependencies=[Security(session_cookie)])


@router.get("", response_model=JobPage)
def list_jobs(
    principal: Principal,
    service: Service,
    limit: Limit = 50,
    after: UUID | SkipJsonSchema[None] = None,
    source_id: UUID | SkipJsonSchema[None] = None,
    status: Status = "active",
) -> JobPage:
    rows, next_after = service.list_jobs(
        limit=limit, after=after, source_id=source_id, status=status
    )
    return JobPage(items=[JobResponse.from_row(row) for row in rows], next_after=next_after)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: UUID, principal: Principal, service: Service) -> JobResponse:
    row = service.get_job(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    return JobResponse.from_row(row)
