from typing import Annotated
from uuid import UUID

from candidate_profile.matching import ProfileMatchingReader
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Security
from fastapi.security import APIKeyCookie
from identity.routes import require_csrf_and_origin, require_verified_principal
from identity.service import SESSION_COOKIE, VerifiedPrincipal
from job_catalog.matching import CatalogMatchingReader
from pydantic import BaseModel
from pydantic.json_schema import SkipJsonSchema

from job_matches.schemas import MatchCreate, MatchCreated, MatchDetail, MatchPage
from job_matches.service import MatchNotFound, MatchRateLimited, MatchScopeTooLarge, MatchService

Principal = Annotated[VerifiedPrincipal, Depends(require_verified_principal)]
Writer = Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)]
Limit = Annotated[int, Query(ge=1, le=100)]


class ErrorResponse(BaseModel):
    detail: str


def match_service(request: Request) -> MatchService:
    settings = request.app.state.identity_routes.settings
    key = settings.auth_rate_limit_hmac_key.get_secret_value().encode()
    return MatchService(
        request.app.state.profile_sessions,
        key,
        profile_reader=ProfileMatchingReader,
        catalog_reader=CatalogMatchingReader,
    )


Service = Annotated[MatchService, Depends(match_service)]
errors: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 413, 422, 429, 500, 503)
}
errors[429] = {
    "model": ErrorResponse,
    "headers": {
        "Retry-After": {
            "description": "Seconds until another run can be requested.",
            "schema": {"type": "integer", "minimum": 1},
        }
    },
}
session_cookie = APIKeyCookie(name=SESSION_COOKIE, scheme_name="SessionCookie", auto_error=False)
router = APIRouter(responses=errors, dependencies=[Security(session_cookie)])


@router.post("", response_model=MatchCreated, status_code=201)
def create_match(body: MatchCreate, principal: Writer, service: Service) -> MatchCreated:
    try:
        return service.create(
            owner_user_id=principal.user_id, status=body.status, source_id=body.source_id
        )
    except MatchNotFound as error:
        raise HTTPException(status_code=404, detail="Not found") from error
    except MatchScopeTooLarge as error:
        raise HTTPException(status_code=409, detail="Match scope too large") from error
    except MatchRateLimited as error:
        raise HTTPException(
            status_code=429,
            detail="Too many requests",
            headers={"Retry-After": str(error.retry_after)},
        ) from error


@router.get("/{run_id}/jobs", response_model=MatchPage)
def list_matches(
    run_id: UUID,
    principal: Principal,
    service: Service,
    limit: Limit = 50,
    after: str | SkipJsonSchema[None] = None,
) -> MatchPage:
    try:
        return service.list_items(
            owner_user_id=principal.user_id, run_id=run_id, after=after, limit=limit
        )
    except MatchNotFound as error:
        raise HTTPException(status_code=404, detail="Not found") from error


@router.get("/{run_id}/jobs/{job_id}", response_model=MatchDetail)
def get_match(run_id: UUID, job_id: UUID, principal: Principal, service: Service) -> MatchDetail:
    try:
        return service.detail(owner_user_id=principal.user_id, run_id=run_id, job_id=job_id)
    except MatchNotFound as error:
        raise HTTPException(status_code=404, detail="Not found") from error
