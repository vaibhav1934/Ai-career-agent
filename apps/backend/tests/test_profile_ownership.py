import asyncio
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Any

import httpx
import pytest
from candidate_profile import service as profile_service
from candidate_profile.service import ProfileService
from core.config import get_settings
from core.models import CandidateFact, CandidateProfile, EvidenceRecord, FactEvidence
from fastapi import FastAPI
from identity.routes import IdentityRoutes
from identity.service import SESSION_COOKIE, IdentityStore
from sqlalchemy import event, select
from sqlalchemy.orm import Session

_API = "/api/v1/profile"
_ORIGIN = "http://localhost:3000"


def _app(identity_store: IdentityStore) -> FastAPI:
    import main

    main.app.state.identity_routes = IdentityRoutes(
        get_settings(),
        identity_store.sessions,
    )
    main.app.state.profile_sessions = identity_store.sessions
    return main.app


def _login(
    identity_store: IdentityStore,
    subject: str,
) -> tuple[str, str]:
    _, session_token, csrf_token, _, _, _ = identity_store.authenticate_identity(
        str(get_settings().oidc_issuer_url),
        subject,
        f"{subject}@local.test",
        True,
        None,
    )
    return session_token, csrf_token


def _request(
    app: FastAPI,
    method: str,
    path: str,
    *,
    token: str,
    csrf: str | None = None,
    payload: dict[str, object] | None = None,
) -> httpx.Response:
    headers: dict[str, str] = {}
    if csrf is not None:
        headers.update({"Origin": _ORIGIN, "x-csrf-token": csrf})

    async def run() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            client.cookies.set(SESSION_COOKIE, token)
            return await client.request(method, path, json=payload, headers=headers)

    return asyncio.run(run())


def _profile(subject: str) -> dict[str, object]:
    return {
        "full_name": f"Candidate {subject}",
        "headline": None,
        "location_country": "India",
        "location_city": None,
        "requires_visa_sponsorship": None,
    }


def _fact(label: str) -> dict[str, object]:
    return {
        "fact_type": "skill",
        "label": label,
        "provenance": "candidate_entered",
        "detail": None,
    }


def _evidence(title: str) -> dict[str, object]:
    return {
        "evidence_type": "certificate_ref",
        "title": title,
        "summary": None,
        "reference_url": "https://example.test/evidence",
    }


def _item_ids(response: httpx.Response) -> set[str]:
    value = response.json()
    if isinstance(value, dict):
        value = value.get("items", value.get("facts", value.get("evidence", [])))
    return {item["id"] for item in value}


def _create_owner_resources(
    app: FastAPI,
    *,
    subject: str,
    token: str,
    csrf: str,
) -> dict[str, str]:
    profile = _request(
        app,
        "PUT",
        _API,
        token=token,
        csrf=csrf,
        payload=_profile(subject),
    )
    assert profile.status_code == 201
    fact = _request(
        app,
        "POST",
        f"{_API}/facts",
        token=token,
        csrf=csrf,
        payload=_fact(f"{subject} skill"),
    )
    evidence = _request(
        app,
        "POST",
        f"{_API}/evidence",
        token=token,
        csrf=csrf,
        payload=_evidence(f"{subject} certificate"),
    )
    assert fact.status_code == evidence.status_code == 201
    fact_id = fact.json()["id"]
    evidence_id = evidence.json()["id"]
    linked = _request(
        app,
        "PUT",
        f"{_API}/facts/{fact_id}/evidence/{evidence_id}",
        token=token,
        csrf=csrf,
    )
    assert linked.status_code == 204
    return {
        "profile_id": profile.json()["id"],
        "fact_id": fact_id,
        "evidence_id": evidence_id,
    }


def test_each_owner_sees_only_their_profiles_facts_evidence_and_links(
    identity_store: IdentityStore,
) -> None:
    app = _app(identity_store)
    token_a, csrf_a = _login(identity_store, "profile-owner-a")
    token_b, csrf_b = _login(identity_store, "profile-owner-b")
    resources_a = _create_owner_resources(
        app,
        subject="profile-owner-a",
        token=token_a,
        csrf=csrf_a,
    )
    resources_b = _create_owner_resources(
        app,
        subject="profile-owner-b",
        token=token_b,
        csrf=csrf_b,
    )

    profile_a = _request(app, "GET", _API, token=token_a)
    profile_b = _request(app, "GET", _API, token=token_b)
    assert profile_a.status_code == profile_b.status_code == 200
    assert profile_a.json()["full_name"] == "Candidate profile-owner-a"
    assert profile_b.json()["full_name"] == "Candidate profile-owner-b"
    assert profile_a.json()["id"] == resources_a["profile_id"]
    assert profile_b.json()["id"] == resources_b["profile_id"]

    facts_a = _request(app, "GET", f"{_API}/facts", token=token_a)
    facts_b = _request(app, "GET", f"{_API}/facts", token=token_b)
    evidence_a = _request(app, "GET", f"{_API}/evidence", token=token_a)
    evidence_b = _request(app, "GET", f"{_API}/evidence", token=token_b)
    assert facts_a.status_code == facts_b.status_code == 200
    assert evidence_a.status_code == evidence_b.status_code == 200
    assert _item_ids(facts_a) == {resources_a["fact_id"]}
    assert _item_ids(facts_b) == {resources_b["fact_id"]}
    assert _item_ids(evidence_a) == {resources_a["evidence_id"]}
    assert _item_ids(evidence_b) == {resources_b["evidence_id"]}

    nested_a = _request(
        app,
        "GET",
        f"{_API}/facts/{resources_a['fact_id']}/evidence",
        token=token_a,
    )
    nested_b = _request(
        app,
        "GET",
        f"{_API}/facts/{resources_b['fact_id']}/evidence",
        token=token_b,
    )
    assert nested_a.status_code == nested_b.status_code == 200
    assert _item_ids(nested_a) == {resources_a["evidence_id"]}
    assert _item_ids(nested_b) == {resources_b["evidence_id"]}


def test_foreign_resources_match_missing_404_for_reads_and_mutations(
    identity_store: IdentityStore,
) -> None:
    app = _app(identity_store)
    token_a, csrf_a = _login(identity_store, "foreign-resource-owner-a")
    token_b, csrf_b = _login(identity_store, "foreign-resource-owner-b")
    resources_a = _create_owner_resources(
        app,
        subject="foreign-resource-owner-a",
        token=token_a,
        csrf=csrf_a,
    )
    resources_b = _create_owner_resources(
        app,
        subject="foreign-resource-owner-b",
        token=token_b,
        csrf=csrf_b,
    )
    absent_id = str(uuid.uuid4())

    comparisons: list[tuple[str, str, str, dict[str, object] | None]] = [
        (
            "GET",
            f"{_API}/facts/{resources_b['fact_id']}",
            f"{_API}/facts/{absent_id}",
            None,
        ),
        (
            "PATCH",
            f"{_API}/facts/{resources_b['fact_id']}",
            f"{_API}/facts/{absent_id}",
            {"label": "Unauthorized edit"},
        ),
        (
            "DELETE",
            f"{_API}/facts/{resources_b['fact_id']}",
            f"{_API}/facts/{absent_id}",
            None,
        ),
        (
            "GET",
            f"{_API}/evidence/{resources_b['evidence_id']}",
            f"{_API}/evidence/{absent_id}",
            None,
        ),
        (
            "PATCH",
            f"{_API}/evidence/{resources_b['evidence_id']}",
            f"{_API}/evidence/{absent_id}",
            {"title": "Unauthorized edit"},
        ),
        (
            "DELETE",
            f"{_API}/evidence/{resources_b['evidence_id']}",
            f"{_API}/evidence/{absent_id}",
            None,
        ),
        (
            "GET",
            f"{_API}/facts/{resources_b['fact_id']}/evidence",
            f"{_API}/facts/{absent_id}/evidence",
            None,
        ),
        (
            "PUT",
            f"{_API}/facts/{resources_a['fact_id']}/evidence/{resources_b['evidence_id']}",
            f"{_API}/facts/{resources_a['fact_id']}/evidence/{absent_id}",
            None,
        ),
        (
            "PUT",
            f"{_API}/facts/{resources_b['fact_id']}/evidence/{resources_a['evidence_id']}",
            f"{_API}/facts/{absent_id}/evidence/{resources_a['evidence_id']}",
            None,
        ),
        (
            "DELETE",
            f"{_API}/facts/{resources_b['fact_id']}/evidence/{resources_b['evidence_id']}",
            f"{_API}/facts/{absent_id}/evidence/{resources_b['evidence_id']}",
            None,
        ),
    ]

    for method, foreign_path, missing_path, payload in comparisons:
        foreign = _request(
            app,
            method,
            foreign_path,
            token=token_a,
            csrf=csrf_a if method in {"PATCH", "DELETE", "PUT"} else None,
            payload=payload,
        )
        missing = _request(
            app,
            method,
            missing_path,
            token=token_a,
            csrf=csrf_a if method in {"PATCH", "DELETE", "PUT"} else None,
            payload=payload,
        )
        assert foreign.status_code == missing.status_code == 404, (
            method,
            foreign_path,
        )
        assert foreign.content == missing.content, (method, foreign_path)

    # Failed foreign writes must leave the other owner's resources intact.
    assert (
        _request(app, "GET", f"{_API}/facts/{resources_b['fact_id']}", token=token_b).status_code
        == 200
    )
    assert (
        _request(
            app,
            "GET",
            f"{_API}/evidence/{resources_b['evidence_id']}",
            token=token_b,
        ).status_code
        == 200
    )
    assert _item_ids(_request(app, "GET", f"{_API}/facts", token=token_a)) == {
        resources_a["fact_id"]
    }
    assert _item_ids(_request(app, "GET", f"{_API}/evidence", token=token_a)) == {
        resources_a["evidence_id"]
    }


def _service_resources(
    identity_store: IdentityStore,
) -> tuple[ProfileService, uuid.UUID, uuid.UUID, uuid.UUID]:
    user, _, _, _, _, _ = identity_store.authenticate_identity(
        str(get_settings().oidc_issuer_url),
        f"profile-transaction-{uuid.uuid4()}",
        "synthetic-transaction@local.test",
        True,
        None,
    )
    from job_matches.invalidation import MatchRunInvalidator

    service = ProfileService(identity_store.sessions, MatchRunInvalidator())
    service.put_profile(owner_user_id=user.id, values=_profile("transaction"))
    fact = service.create_fact(owner_user_id=user.id, values=_fact("synthetic skill"))
    evidence = service.create_evidence(
        owner_user_id=user.id, values=_evidence("synthetic evidence")
    )
    return service, user.id, fact.id, evidence.id


def test_profile_lock_serializes_link_before_evidence_delete(identity_store: IdentityStore) -> None:
    service, owner_id, fact_id, evidence_id = _service_resources(identity_store)
    lock_attempted = threading.Event()
    engine = identity_store.sessions.kw["bind"]

    def observe_lock(
        _connection: Any,
        cursor: Any,
        statement: str,
        _parameters: Any,
        _context: Any,
        _executemany: bool,
    ) -> None:
        if threading.current_thread() is not threading.main_thread() and "FOR UPDATE" in statement:
            cursor.execute("SET LOCAL statement_timeout = '5s'")
            lock_attempted.set()

    def link() -> None:
        service.set_link(
            owner_user_id=owner_id,
            fact_id=fact_id,
            evidence_id=evidence_id,
            linked=True,
        )

    with ThreadPoolExecutor(max_workers=1) as executor:
        with identity_store.sessions.begin() as session:
            locked = session.scalar(
                select(CandidateProfile)
                .where(CandidateProfile.owner_user_id == owner_id)
                .with_for_update()
            )
            assert locked is not None
            event.listen(engine, "before_cursor_execute", observe_lock)
            try:
                future = executor.submit(link)
                assert lock_attempted.wait(timeout=5)
                with pytest.raises(FutureTimeoutError):
                    future.result(timeout=0.25)
            finally:
                event.remove(engine, "before_cursor_execute", observe_lock)
        future.result(timeout=5)

    with identity_store.sessions() as session:
        assert session.get(FactEvidence, (fact_id, evidence_id)) is not None
    service.delete_evidence(owner_user_id=owner_id, evidence_id=evidence_id)
    with identity_store.sessions() as session:
        assert session.get(FactEvidence, (fact_id, evidence_id)) is None
        assert session.get(EvidenceRecord, evidence_id) is None
        assert session.get(CandidateFact, fact_id) is not None


def test_profile_delete_rolls_back_children_and_links_on_failure(
    identity_store: IdentityStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, owner_id, fact_id, evidence_id = _service_resources(identity_store)
    profile_id = service.get_profile(owner_user_id=owner_id).id
    service.set_link(
        owner_user_id=owner_id,
        fact_id=fact_id,
        evidence_id=evidence_id,
        linked=True,
    )

    def fail_profile_delete(session: Session, *args: object, **kwargs: object) -> None:
        assert session.get(FactEvidence, (fact_id, evidence_id)) is None
        assert session.get(CandidateFact, fact_id) is None
        assert session.get(EvidenceRecord, evidence_id) is None
        raise RuntimeError("synthetic deletion failure")

    monkeypatch.setattr(profile_service, "delete_owned", fail_profile_delete)
    with pytest.raises(RuntimeError, match="synthetic deletion failure"):
        service.delete_profile(owner_user_id=owner_id)

    with identity_store.sessions() as session:
        assert session.get(CandidateProfile, profile_id) is not None
        assert session.get(CandidateFact, fact_id) is not None
        assert session.get(EvidenceRecord, evidence_id) is not None
        assert session.get(FactEvidence, (fact_id, evidence_id)) is not None
