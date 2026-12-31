import unicodedata
from datetime import datetime
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from identity.routes import require_csrf_and_origin, require_verified_principal
from identity.service import VerifiedPrincipal
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema

from candidate_profile.domain import ConfirmationState, EvidenceType, FactType, Provenance
from candidate_profile.service import ProfileService

Text120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Text160 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text4000 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
URLText = Annotated[str, StringConstraints(min_length=1, max_length=2048)]
Principal = Annotated[VerifiedPrincipal, Depends(require_verified_principal)]
Writer = Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2_147_483_647)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def reject_nul(cls, value: object) -> object:
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("text contains a NUL character")
        return value


class ProfileWrite(StrictInput):
    full_name: Text160 | None
    headline: Text200 | None
    location_country: Text120 | None
    location_city: Text120 | None
    requires_visa_sponsorship: StrictBool | None


class FactCreate(StrictInput):
    fact_type: FactType
    label: Text200
    detail: Text4000 | None = None
    provenance: Provenance


class FactPatch(StrictInput):
    fact_type: FactType | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    label: Text200 | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    detail: Text4000 | None = None
    confirmation_state: ConfirmationState | SkipJsonSchema[None] = Field(
        default_factory=lambda: None
    )

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "FactPatch":
        for field in ("fact_type", "label", "confirmation_state"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class EvidenceFields(StrictInput):
    @field_validator("reference_url", mode="before", check_fields=False)
    @classmethod
    def validate_reference_url(cls, value: object) -> object:
        if value is None or not isinstance(value, str):
            return value
        if (
            not value.startswith("https://")
            or "\\" in value
            or any(
                character.isspace() or unicodedata.category(character).startswith("C")
                for character in value
            )
        ):
            raise ValueError("reference URL must be a valid HTTPS URL")
        try:
            parsed = urlsplit(value)
            if not parsed.hostname or parsed.username is not None or parsed.password is not None:
                raise ValueError("reference URL must have a host and no userinfo")
            _ = parsed.port
            TypeAdapter(AnyHttpUrl).validate_python(value)
        except (ValueError, ValidationError) as error:
            raise ValueError("reference URL must be a valid HTTPS URL") from error
        return value


class EvidenceCreate(EvidenceFields):
    evidence_type: EvidenceType
    title: Text200
    summary: Text4000 | None = None
    reference_url: URLText | None = None


class EvidencePatch(EvidenceFields):
    evidence_type: EvidenceType | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    title: Text200 | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    summary: Text4000 | None = None
    reference_url: URLText | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "EvidencePatch":
        for field in ("evidence_type", "title"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProfileResponse(ResponseModel):
    id: UUID
    full_name: str | None
    headline: str | None
    location_country: str | None
    location_city: str | None
    requires_visa_sponsorship: bool | None
    created_at: datetime
    updated_at: datetime


class FactResponse(ResponseModel):
    id: UUID
    profile_id: UUID
    fact_type: FactType
    label: str
    detail: str | None
    provenance: Provenance
    confirmation_state: ConfirmationState
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class EvidenceResponse(ResponseModel):
    id: UUID
    profile_id: UUID
    evidence_type: EvidenceType
    title: str
    summary: str | None
    reference_url: str | None
    created_at: datetime
    updated_at: datetime


class ErrorResponse(BaseModel):
    detail: str


def profile_service(request: Request) -> ProfileService:
    return ProfileService(request.app.state.profile_sessions, request.app.state.match_invalidator)


Service = Annotated[ProfileService, Depends(profile_service)]
errors: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}
router = APIRouter(responses=errors)


@router.get("", response_model=ProfileResponse)
def get_profile(principal: Principal, service: Service) -> ProfileResponse:
    return ProfileResponse.model_validate(service.get_profile(owner_user_id=principal.user_id))


@router.put("", response_model=ProfileResponse, responses={201: {"model": ProfileResponse}})
def put_profile(
    body: ProfileWrite, response: Response, principal: Writer, service: Service
) -> ProfileResponse:
    profile, created = service.put_profile(
        owner_user_id=principal.user_id, values=body.model_dump()
    )
    response.status_code = 201 if created else 200
    return ProfileResponse.model_validate(profile)


@router.delete("", status_code=204)
def delete_profile(principal: Writer, service: Service) -> Response:
    service.delete_profile(owner_user_id=principal.user_id)
    return Response(status_code=204)


@router.get("/facts", response_model=list[FactResponse])
def list_facts(
    principal: Principal, service: Service, limit: Limit = 50, offset: Offset = 0
) -> list[FactResponse]:
    return [
        FactResponse.model_validate(fact)
        for fact in service.list_facts(owner_user_id=principal.user_id, limit=limit, offset=offset)
    ]


@router.post("/facts", response_model=FactResponse, status_code=201)
def create_fact(body: FactCreate, principal: Writer, service: Service) -> FactResponse:
    return FactResponse.model_validate(
        service.create_fact(owner_user_id=principal.user_id, values=body.model_dump())
    )


@router.get("/facts/{fact_id}", response_model=FactResponse)
def get_fact(fact_id: UUID, principal: Principal, service: Service) -> FactResponse:
    return FactResponse.model_validate(
        service.get_fact(owner_user_id=principal.user_id, fact_id=fact_id)
    )


@router.patch("/facts/{fact_id}", response_model=FactResponse)
def patch_fact(fact_id: UUID, body: FactPatch, principal: Writer, service: Service) -> FactResponse:
    return FactResponse.model_validate(
        service.patch_fact(
            owner_user_id=principal.user_id,
            fact_id=fact_id,
            values=body.model_dump(exclude_unset=True),
        )
    )


@router.delete("/facts/{fact_id}", status_code=204)
def delete_fact(fact_id: UUID, principal: Writer, service: Service) -> Response:
    service.delete_fact(owner_user_id=principal.user_id, fact_id=fact_id)
    return Response(status_code=204)


@router.get("/evidence", response_model=list[EvidenceResponse])
def list_evidence(
    principal: Principal, service: Service, limit: Limit = 50, offset: Offset = 0
) -> list[EvidenceResponse]:
    return [
        EvidenceResponse.model_validate(evidence)
        for evidence in service.list_evidence(
            owner_user_id=principal.user_id, limit=limit, offset=offset
        )
    ]


@router.post("/evidence", response_model=EvidenceResponse, status_code=201)
def create_evidence(body: EvidenceCreate, principal: Writer, service: Service) -> EvidenceResponse:
    return EvidenceResponse.model_validate(
        service.create_evidence(owner_user_id=principal.user_id, values=body.model_dump())
    )


@router.get("/evidence/{evidence_id}", response_model=EvidenceResponse)
def get_evidence(evidence_id: UUID, principal: Principal, service: Service) -> EvidenceResponse:
    return EvidenceResponse.model_validate(
        service.get_evidence(owner_user_id=principal.user_id, evidence_id=evidence_id)
    )


@router.patch("/evidence/{evidence_id}", response_model=EvidenceResponse)
def patch_evidence(
    evidence_id: UUID, body: EvidencePatch, principal: Writer, service: Service
) -> EvidenceResponse:
    return EvidenceResponse.model_validate(
        service.patch_evidence(
            owner_user_id=principal.user_id,
            evidence_id=evidence_id,
            values=body.model_dump(exclude_unset=True),
        )
    )


@router.delete("/evidence/{evidence_id}", status_code=204)
def delete_evidence(evidence_id: UUID, principal: Writer, service: Service) -> Response:
    service.delete_evidence(owner_user_id=principal.user_id, evidence_id=evidence_id)
    return Response(status_code=204)


@router.get("/facts/{fact_id}/evidence", response_model=list[EvidenceResponse])
def list_fact_evidence(
    fact_id: UUID, principal: Principal, service: Service, limit: Limit = 50, offset: Offset = 0
) -> list[EvidenceResponse]:
    return [
        EvidenceResponse.model_validate(evidence)
        for evidence in service.list_fact_evidence(
            owner_user_id=principal.user_id, fact_id=fact_id, limit=limit, offset=offset
        )
    ]


@router.put("/facts/{fact_id}/evidence/{evidence_id}", status_code=204)
def link_evidence(
    fact_id: UUID, evidence_id: UUID, principal: Writer, service: Service
) -> Response:
    service.set_link(
        owner_user_id=principal.user_id, fact_id=fact_id, evidence_id=evidence_id, linked=True
    )
    return Response(status_code=204)


@router.delete("/facts/{fact_id}/evidence/{evidence_id}", status_code=204)
def unlink_evidence(
    fact_id: UUID, evidence_id: UUID, principal: Writer, service: Service
) -> Response:
    service.set_link(
        owner_user_id=principal.user_id, fact_id=fact_id, evidence_id=evidence_id, linked=False
    )
    return Response(status_code=204)
