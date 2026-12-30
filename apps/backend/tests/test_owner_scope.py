import asyncio
import uuid
from datetime import datetime
from typing import Annotated

import httpx
from core.config import get_settings
from core.models import CandidateFact, CandidateProfile, EvidenceRecord, FactEvidence
from core.ownership import (
    OwnedResourceNotFound,
    OwnedResourceReference,
    create_owned,
    delete_owned,
    get_owned,
    link_owned,
    list_owned,
    update_owned,
)
from fastapi import Depends, FastAPI, Response
from identity.routes import IdentityRoutes, require_csrf_and_origin, require_verified_principal
from identity.service import IdentityStore, VerifiedPrincipal
from main import owned_resource_not_found
from pydantic import BaseModel, ConfigDict


class OwnerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_user_id: uuid.UUID | None = None


class OwnerUpdateInput(OwnerInput):
    created_at: datetime | None = None


class LinkInput(OwnerInput):
    fact_id: uuid.UUID
    evidence_id: uuid.UUID


def _test_app(identity_store: IdentityStore) -> FastAPI:
    app = FastAPI()
    app.state.identity_routes = IdentityRoutes(
        get_settings(),
        identity_store.sessions,
    )
    app.add_exception_handler(OwnedResourceNotFound, owned_resource_not_found)

    @app.post("/profiles")
    def create_profile(
        body: OwnerInput,
        principal: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> dict[str, str]:
        del body
        with identity_store.sessions.begin() as session:
            profile = create_owned(
                session,
                CandidateProfile(owner_user_id=principal.user_id),
                owner_user_id=principal.user_id,
            )
            return {
                "id": str(profile.id),
                "owner_user_id": str(profile.owner_user_id),
            }

    @app.post("/profiles/{profile_id}/facts")
    def create_fact(
        profile_id: uuid.UUID,
        body: OwnerInput,
        principal: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> dict[str, str]:
        del body
        with identity_store.sessions.begin() as session:
            profile = get_owned(
                session,
                CandidateProfile,
                resource_id=profile_id,
                owner_user_id=principal.user_id,
            )
            fact = create_owned(
                session,
                CandidateFact(
                    profile_id=profile.id,
                    owner_user_id=principal.user_id,
                    fact_type="skill",
                    label="Synthetic skill",
                    provenance="candidate_entered",
                ),
                owner_user_id=principal.user_id,
            )
            return {"id": str(fact.id)}

    @app.post("/profiles/{profile_id}/evidence")
    def create_evidence(
        profile_id: uuid.UUID,
        body: OwnerInput,
        principal: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> dict[str, str]:
        del body
        with identity_store.sessions.begin() as session:
            profile = get_owned(
                session,
                CandidateProfile,
                resource_id=profile_id,
                owner_user_id=principal.user_id,
            )
            evidence = create_owned(
                session,
                EvidenceRecord(
                    profile_id=profile.id,
                    owner_user_id=principal.user_id,
                    evidence_type="project_ref",
                    title="Synthetic project reference",
                ),
                owner_user_id=principal.user_id,
            )
            return {"id": str(evidence.id)}

    @app.get("/profiles/{profile_id}")
    def read_profile(
        profile_id: uuid.UUID,
        principal: Annotated[VerifiedPrincipal, Depends(require_verified_principal)],
    ) -> dict[str, str]:
        with identity_store.sessions() as session:
            profile = get_owned(
                session,
                CandidateProfile,
                resource_id=profile_id,
                owner_user_id=principal.user_id,
            )
            return {"id": str(profile.id)}

    @app.get("/profiles/{profile_id}/facts")
    def list_facts(
        profile_id: uuid.UUID,
        principal: Annotated[VerifiedPrincipal, Depends(require_verified_principal)],
    ) -> dict[str, list[str]]:
        with identity_store.sessions() as session:
            get_owned(
                session,
                CandidateProfile,
                resource_id=profile_id,
                owner_user_id=principal.user_id,
            )
            facts = list_owned(
                session,
                CandidateFact,
                owner_user_id=principal.user_id,
            )
            return {"ids": [str(fact.id) for fact in facts if fact.profile_id == profile_id]}

    @app.get("/profiles/{profile_id}/facts/{fact_id}")
    def read_nested_fact(
        profile_id: uuid.UUID,
        fact_id: uuid.UUID,
        principal: Annotated[VerifiedPrincipal, Depends(require_verified_principal)],
    ) -> dict[str, str]:
        with identity_store.sessions() as session:
            profile = get_owned(
                session,
                CandidateProfile,
                resource_id=profile_id,
                owner_user_id=principal.user_id,
            )
            fact = get_owned(
                session,
                CandidateFact,
                resource_id=fact_id,
                owner_user_id=principal.user_id,
            )
            if fact.profile_id != profile.id:
                raise OwnedResourceNotFound
            return {"id": str(fact.id)}

    @app.patch("/facts/{fact_id}")
    def update_fact(
        fact_id: uuid.UUID,
        body: OwnerUpdateInput,
        principal: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> dict[str, str]:
        changes = {} if body.created_at is None else {"created_at": body.created_at}
        with identity_store.sessions.begin() as session:
            fact = update_owned(
                session,
                CandidateFact,
                resource_id=fact_id,
                owner_user_id=principal.user_id,
                changes=changes,
            )
            return {"id": str(fact.id)}

    @app.delete("/evidence/{evidence_id}", status_code=204)
    def delete_evidence(
        evidence_id: uuid.UUID,
        principal: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> Response:
        with identity_store.sessions.begin() as session:
            delete_owned(
                session,
                EvidenceRecord,
                resource_id=evidence_id,
                owner_user_id=principal.user_id,
            )
        return Response(status_code=204)

    @app.post("/links", status_code=204)
    def link_fact_evidence(
        body: LinkInput,
        principal: Annotated[VerifiedPrincipal, Depends(require_csrf_and_origin)],
    ) -> Response:
        with identity_store.sessions.begin() as session:
            link_owned(
                session,
                FactEvidence(
                    fact_id=body.fact_id,
                    evidence_id=body.evidence_id,
                    owner_user_id=principal.user_id,
                ),
                owner_user_id=principal.user_id,
                references=[
                    OwnedResourceReference(CandidateFact, body.fact_id),
                    OwnedResourceReference(EvidenceRecord, body.evidence_id),
                ],
            )
        return Response(status_code=204)

    return app


def _create_identity(
    identity_store: IdentityStore,
    subject: str,
) -> tuple[uuid.UUID, str, str]:
    user, token, csrf_token, _, _, _ = identity_store.authenticate_identity(
        "http://localhost:8080/realms/ai-career-agent",
        subject,
        f"{subject}@local.test",
        True,
        None,
    )
    return user.id, token, csrf_token


def test_owner_scoped_test_router_blocks_direct_nested_and_link_attacks(
    identity_store: IdentityStore,
) -> None:
    app = _test_app(identity_store)
    owner_a, token_a, csrf_a = _create_identity(identity_store, "owner-scope-a")
    owner_b, token_b, csrf_b = _create_identity(identity_store, "owner-scope-b")
    absent_id = uuid.uuid4()

    async def run() -> None:
        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://localhost",
            ) as client_a,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://localhost",
            ) as client_b,
        ):
            client_a.cookies.set("career_agent_session", token_a)
            client_b.cookies.set("career_agent_session", token_b)
            csrf_headers_a = {
                "Origin": "http://localhost:3000",
                "x-csrf-token": csrf_a,
            }
            csrf_headers_b = {
                "Origin": "http://localhost:3000",
                "x-csrf-token": csrf_b,
            }
            profile_a_response = await client_a.post(
                "/profiles",
                headers=csrf_headers_a,
                json={"owner_user_id": str(owner_b)},
            )
            profile_b_response = await client_b.post(
                "/profiles",
                headers=csrf_headers_b,
                json={},
            )
            profile_a = uuid.UUID(profile_a_response.json()["id"])
            profile_b = uuid.UUID(profile_b_response.json()["id"])
            assert profile_a_response.json()["owner_user_id"] == str(owner_a)
            assert profile_b_response.json()["owner_user_id"] == str(owner_b)

            fact_a_response = await client_a.post(
                f"/profiles/{profile_a}/facts",
                headers=csrf_headers_a,
                json={},
            )
            fact_b_response = await client_b.post(
                f"/profiles/{profile_b}/facts",
                headers=csrf_headers_b,
                json={},
            )
            evidence_a_response = await client_a.post(
                f"/profiles/{profile_a}/evidence",
                headers=csrf_headers_a,
                json={},
            )
            evidence_b_response = await client_b.post(
                f"/profiles/{profile_b}/evidence",
                headers=csrf_headers_b,
                json={},
            )
            fact_a = uuid.UUID(fact_a_response.json()["id"])
            fact_b = uuid.UUID(fact_b_response.json()["id"])
            evidence_a = uuid.UUID(evidence_a_response.json()["id"])
            evidence_b = uuid.UUID(evidence_b_response.json()["id"])

            foreign_profile = await client_a.get(f"/profiles/{profile_b}")
            absent_profile = await client_a.get(f"/profiles/{absent_id}")
            foreign_fact = await client_a.get(f"/profiles/{profile_a}/facts/{fact_b}")
            absent_fact = await client_a.get(f"/profiles/{profile_a}/facts/{absent_id}")
            assert foreign_profile.status_code == absent_profile.status_code == 404
            assert foreign_profile.content == absent_profile.content == b'{"detail":"Not found"}'
            assert foreign_fact.status_code == absent_fact.status_code == 404
            assert foreign_fact.content == absent_fact.content == b'{"detail":"Not found"}'
            assert foreign_profile.headers["cache-control"] == "no-store"

            listed = await client_a.get(f"/profiles/{profile_a}/facts")
            assert listed.json() == {"ids": [str(fact_a)]}
            foreign_update = await client_a.patch(
                f"/facts/{fact_b}",
                headers=csrf_headers_a,
                json={"owner_user_id": str(owner_b), "created_at": "2030-01-01T00:00:00Z"},
            )
            foreign_delete = await client_a.delete(
                f"/evidence/{evidence_b}",
                headers=csrf_headers_a,
            )
            assert foreign_update.status_code == foreign_delete.status_code == 404
            assert foreign_update.content == foreign_delete.content == b'{"detail":"Not found"}'

            cross_owner_link = await client_a.post(
                "/links",
                headers=csrf_headers_a,
                json={
                    "fact_id": str(fact_a),
                    "evidence_id": str(evidence_b),
                    "owner_user_id": str(owner_b),
                },
            )
            assert cross_owner_link.status_code == 404
            assert cross_owner_link.content == b'{"detail":"Not found"}'

            valid_link = await client_a.post(
                "/links",
                headers=csrf_headers_a,
                json={"fact_id": str(fact_a), "evidence_id": str(evidence_a)},
            )
            own_update = await client_a.patch(
                f"/facts/{fact_a}",
                headers=csrf_headers_a,
                json={"created_at": "2030-01-01T00:00:00Z"},
            )
            extra_evidence_response = await client_a.post(
                f"/profiles/{profile_a}/evidence",
                headers=csrf_headers_a,
                json={},
            )
            extra_evidence = uuid.UUID(extra_evidence_response.json()["id"])
            own_delete = await client_a.delete(
                f"/evidence/{extra_evidence}",
                headers=csrf_headers_a,
            )
            assert valid_link.status_code == 204
            assert own_update.status_code == 200
            assert own_delete.status_code == 204

    asyncio.run(run())
