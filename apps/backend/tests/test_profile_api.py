import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlunsplit

import httpx
import pytest
from candidate_profile.routes import profile_service
from core.config import get_settings
from core.models import AppSession
from fastapi import FastAPI
from identity.routes import IdentityRoutes, require_session, require_verified_principal
from identity.service import SESSION_COOKIE, IdentityStore, VerifiedPrincipal, digest
from sqlalchemy import update

_API = "/api/v1/profile"
_ORIGIN = "http://localhost:3000"


def _userinfo_reference(username: str, password: str | None = None) -> str:
    userinfo = username if password is None else f"{username}:{password}"
    return urlunsplit(("https", f"{userinfo}@example.test", "", "", ""))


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
    *,
    subject: str = "profile-api-user",
    verified: bool = True,
) -> tuple[str, str]:
    _, session_token, csrf_token, _, _, _ = identity_store.authenticate_identity(
        str(get_settings().oidc_issuer_url),
        subject,
        f"{subject}@local.test",
        verified,
        None,
    )
    return session_token, csrf_token


def _request(
    app: FastAPI,
    method: str,
    path: str,
    *,
    token: str | None,
    csrf: str | None = None,
    origin: str | None = None,
    payload: dict[str, object] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> httpx.Response:
    headers: dict[str, str] = {}
    if origin is not None:
        headers["Origin"] = origin
    if csrf is not None:
        headers["x-csrf-token"] = csrf
    if extra_headers:
        headers.update(extra_headers)

    async def run() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost",
        ) as client:
            if token is not None:
                client.cookies.set(SESSION_COOKIE, token)
            return await client.request(method, path, json=payload, headers=headers)

    return asyncio.run(run())


def _write(
    app: FastAPI,
    method: str,
    path: str,
    token: str,
    csrf: str,
    payload: dict[str, object] | None = None,
) -> httpx.Response:
    return _request(
        app,
        method,
        path,
        token=token,
        csrf=csrf,
        origin=_ORIGIN,
        payload=payload,
    )


def _profile_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "full_name": "Synthetic Candidate",
        "headline": None,
        "location_country": "United Kingdom",
        "location_city": None,
        "requires_visa_sponsorship": False,
    }
    payload.update(overrides)
    return payload


def _fact_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "fact_type": "skill",
        "label": "Python",
        "provenance": "candidate_entered",
        "detail": None,
    }
    payload.update(overrides)
    return payload


def _evidence_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "evidence_type": "certificate_ref",
        "title": "Python certificate",
        "summary": None,
        "reference_url": None,
    }
    payload.update(overrides)
    return payload


def test_profile_get_empty_and_put_create_then_update(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)

    missing = _request(app, "GET", _API, token=token)
    assert missing.status_code == 404
    assert missing.content == b'{"detail":"Not found"}'

    created = _write(app, "PUT", _API, token, csrf, _profile_payload())
    assert created.status_code == 201
    assert created.json()["full_name"] == "Synthetic Candidate"
    assert created.json()["headline"] is None
    assert created.json()["location_country"] == "United Kingdom"
    assert created.json()["location_city"] is None
    assert created.json()["requires_visa_sponsorship"] is False

    fetched = _request(app, "GET", _API, token=token)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == created.json()["id"]
    assert {key: fetched.json()[key] for key in _profile_payload()} == _profile_payload()

    updated_fields: dict[str, object] = {
        "full_name": None,
        "headline": None,
        "location_country": None,
        "location_city": None,
        "requires_visa_sponsorship": None,
    }
    updated = _write(app, "PUT", _API, token, csrf, updated_fields)
    assert updated.status_code == 200
    assert {key: updated.json()[key] for key in updated_fields} == updated_fields


@pytest.mark.parametrize(
    "omitted",
    [
        "full_name",
        "headline",
        "location_country",
        "location_city",
        "requires_visa_sponsorship",
    ],
)
def test_profile_put_requires_every_field_even_when_nullable(
    identity_store: IdentityStore,
    omitted: str,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    payload = _profile_payload()
    del payload[omitted]

    response = _write(app, "PUT", _API, token, csrf, payload)

    assert response.status_code == 422
    assert _request(app, "GET", _API, token=token).status_code == 404


@pytest.mark.parametrize(
    ("payload", "expected_status"),
    [
        (_profile_payload(full_name=" "), 422),
        (_profile_payload(full_name="Synthetic\x00Candidate"), 422),
        (_profile_payload(full_name="A" * 10000), 422),
        (_profile_payload(owner_user_id=str(uuid.uuid4())), 422),
    ],
)
def test_profile_put_rejects_blank_oversized_and_owner_fields(
    identity_store: IdentityStore,
    payload: dict[str, object],
    expected_status: int,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)

    response = _write(app, "PUT", _API, token, csrf, payload)

    assert response.status_code == expected_status
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": "Invalid request"}


def test_fact_crud_requires_explicit_confirmation_and_edits_demote(
    identity_store: IdentityStore,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    assert _write(app, "PUT", _API, token, csrf, _profile_payload()).status_code == 201

    created = _write(app, "POST", f"{_API}/facts", token, csrf, _fact_payload())
    assert created.status_code == 201
    fact_id = created.json()["id"]
    assert created.json()["confirmation_state"] == "unconfirmed"
    assert created.json()["confirmed_at"] is None

    fetched = _request(app, "GET", f"{_API}/facts/{fact_id}", token=token)
    assert fetched.status_code == 200
    assert fetched.json()["label"] == "Python"
    listed = _request(app, "GET", f"{_API}/facts", token=token)
    assert listed.status_code == 200
    assert fact_id in {fact["id"] for fact in listed.json()}

    confirmed = _write(
        app,
        "PATCH",
        f"{_API}/facts/{fact_id}",
        token,
        csrf,
        {"confirmation_state": "candidate_confirmed"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["confirmation_state"] == "candidate_confirmed"
    assert confirmed.json()["confirmed_at"] is not None
    first_confirmation = confirmed.json()["confirmed_at"]

    change_provenance = _write(
        app,
        "PATCH",
        f"{_API}/facts/{fact_id}",
        token,
        csrf,
        {"provenance": "profile_import"},
    )
    assert change_provenance.status_code == 422

    edited = _write(
        app,
        "PATCH",
        f"{_API}/facts/{fact_id}",
        token,
        csrf,
        {"label": "Python 3"},
    )
    assert edited.status_code == 200
    assert edited.json()["label"] == "Python 3"
    assert edited.json()["confirmation_state"] == "unconfirmed"
    assert edited.json()["confirmed_at"] is None

    edited_and_confirmed = _write(
        app,
        "PATCH",
        f"{_API}/facts/{fact_id}",
        token,
        csrf,
        {
            "detail": "Used in production projects",
            "confirmation_state": "candidate_confirmed",
        },
    )
    assert edited_and_confirmed.status_code == 200
    assert edited_and_confirmed.json()["confirmation_state"] == "candidate_confirmed"
    assert edited_and_confirmed.json()["confirmed_at"] is not None
    assert edited_and_confirmed.json()["confirmed_at"] != first_confirmation

    deleted = _write(app, "DELETE", f"{_API}/facts/{fact_id}", token, csrf)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert _request(app, "GET", f"{_API}/facts/{fact_id}", token=token).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"label": "Python"},
        _fact_payload(label=" "),
        _fact_payload(provenance=""),
        _fact_payload(owner_user_id=str(uuid.uuid4())),
        _fact_payload(detail="d" * 10000),
    ],
)
def test_fact_create_rejects_invalid_schema_and_bounds(
    identity_store: IdentityStore,
    payload: dict[str, object],
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    assert _write(app, "PUT", _API, token, csrf, _profile_payload()).status_code == 201

    response = _write(app, "POST", f"{_API}/facts", token, csrf, payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("resource", "field"),
    [
        ("facts", "fact_type"),
        ("facts", "label"),
        ("facts", "confirmation_state"),
        ("evidence", "evidence_type"),
        ("evidence", "title"),
    ],
)
def test_patch_rejects_explicit_null_for_nonnullable_fields(
    identity_store: IdentityStore, resource: str, field: str
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    response = _write(app, "PATCH", f"{_API}/{resource}/{uuid.uuid4()}", token, csrf, {field: None})
    assert response.status_code == 422


def test_patch_preserves_omission_and_clears_nullable_fields(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    assert _write(app, "PUT", _API, token, csrf, _profile_payload()).status_code == 201
    fact = _write(app, "POST", f"{_API}/facts", token, csrf, _fact_payload(detail="Details"))
    evidence = _write(
        app,
        "POST",
        f"{_API}/evidence",
        token,
        csrf,
        _evidence_payload(summary="Summary", reference_url="https://example.test/record"),
    )
    assert fact.status_code == evidence.status_code == 201
    fact_path = f"{_API}/facts/{fact.json()['id']}"
    evidence_path = f"{_API}/evidence/{evidence.json()['id']}"
    assert _write(app, "PATCH", fact_path, token, csrf, {}).status_code == 200
    assert _write(app, "PATCH", evidence_path, token, csrf, {}).status_code == 200
    cleared_fact = _write(app, "PATCH", fact_path, token, csrf, {"detail": None})
    cleared_evidence = _write(
        app, "PATCH", evidence_path, token, csrf, {"summary": None, "reference_url": None}
    )
    assert cleared_fact.status_code == cleared_evidence.status_code == 200
    assert cleared_fact.json()["detail"] is None
    assert cleared_evidence.json()["summary"] is None
    assert cleared_evidence.json()["reference_url"] is None


def test_evidence_crud_accepts_https_reference(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    assert _write(app, "PUT", _API, token, csrf, _profile_payload()).status_code == 201
    payload = _evidence_payload(reference_url="https://example.test/certificates/123")

    created = _write(app, "POST", f"{_API}/evidence", token, csrf, payload)
    assert created.status_code == 201
    evidence_id = created.json()["id"]
    assert created.json()["reference_url"] == payload["reference_url"]
    assert _request(app, "GET", f"{_API}/evidence/{evidence_id}", token=token).status_code == 200
    listed = _request(app, "GET", f"{_API}/evidence", token=token)
    assert listed.status_code == 200
    assert evidence_id in {evidence["id"] for evidence in listed.json()}

    updated = _write(
        app,
        "PATCH",
        f"{_API}/evidence/{evidence_id}",
        token,
        csrf,
        {
            "title": "Verified Python certificate",
            "summary": "Issued after assessment",
            "reference_url": "https://issuer.example.test/records/123",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Verified Python certificate"
    assert updated.json()["summary"] == "Issued after assessment"

    deleted = _write(app, "DELETE", f"{_API}/evidence/{evidence_id}", token, csrf)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert _request(app, "GET", f"{_API}/evidence/{evidence_id}", token=token).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"evidence_type": "certificate"},
        _evidence_payload(title=" "),
        _evidence_payload(owner_user_id=str(uuid.uuid4())),
        _evidence_payload(reference_url=_userinfo_reference("candidate")),
        _evidence_payload(reference_url="javascript:alert(1)"),
        _evidence_payload(reference_url="data:text/plain,not-a-reference"),
        _evidence_payload(reference_url="file:///etc/passwd"),
        _evidence_payload(reference_url=_userinfo_reference("candidate", "fixture")),
        _evidence_payload(reference_url="https://example.test/a\nb"),
        _evidence_payload(reference_url="https://example.test/" + "x" * 5000),
    ],
)
def test_evidence_create_rejects_invalid_schema_and_urls(
    identity_store: IdentityStore,
    payload: dict[str, object],
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    assert _write(app, "PUT", _API, token, csrf, _profile_payload()).status_code == 201

    response = _write(app, "POST", f"{_API}/evidence", token, csrf, payload)

    assert response.status_code == 422


def test_linking_does_not_confirm_and_deletes_are_atomic(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    assert _write(app, "PUT", _API, token, csrf, _profile_payload()).status_code == 201
    fact = _write(app, "POST", f"{_API}/facts", token, csrf, _fact_payload())
    evidence = _write(app, "POST", f"{_API}/evidence", token, csrf, _evidence_payload())
    assert fact.status_code == evidence.status_code == 201
    fact_id = fact.json()["id"]
    evidence_id = evidence.json()["id"]

    linked = _write(
        app,
        "PUT",
        f"{_API}/facts/{fact_id}/evidence/{evidence_id}",
        token,
        csrf,
    )
    assert linked.status_code == 204
    assert linked.content == b""
    assert (
        _write(
            app, "PUT", f"{_API}/facts/{fact_id}/evidence/{evidence_id}", token, csrf
        ).status_code
        == 204
    )
    attached = _request(app, "GET", f"{_API}/facts/{fact_id}/evidence", token=token)
    assert attached.status_code == 200
    assert evidence_id in {item["id"] for item in attached.json()}
    still_unconfirmed = _request(app, "GET", f"{_API}/facts/{fact_id}", token=token)
    assert still_unconfirmed.json()["confirmation_state"] == "unconfirmed"
    assert still_unconfirmed.json()["confirmed_at"] is None

    unlinked = _write(
        app,
        "DELETE",
        f"{_API}/facts/{fact_id}/evidence/{evidence_id}",
        token,
        csrf,
    )
    assert unlinked.status_code == 204
    assert unlinked.content == b""
    assert (
        _write(
            app, "DELETE", f"{_API}/facts/{fact_id}/evidence/{evidence_id}", token, csrf
        ).status_code
        == 404
    )
    assert _request(app, "GET", f"{_API}/facts/{fact_id}/evidence", token=token).json() == []
    after_unlink = _request(app, "GET", f"{_API}/facts/{fact_id}", token=token)
    assert after_unlink.json()["confirmation_state"] == "unconfirmed"
    assert after_unlink.json()["confirmed_at"] is None

    assert (
        _write(
            app,
            "PUT",
            f"{_API}/facts/{fact_id}/evidence/{evidence_id}",
            token,
            csrf,
        ).status_code
        == 204
    )
    evidence_deleted = _write(app, "DELETE", f"{_API}/evidence/{evidence_id}", token, csrf)
    assert evidence_deleted.status_code == 204
    assert _request(app, "GET", f"{_API}/facts/{fact_id}/evidence", token=token).json() == []
    assert (
        _request(app, "GET", f"{_API}/facts/{fact_id}", token=token).json()["confirmation_state"]
        == "unconfirmed"
    )

    second_evidence = _write(
        app,
        "POST",
        f"{_API}/evidence",
        token,
        csrf,
        _evidence_payload(title="Second certificate"),
    )
    second_evidence_id = second_evidence.json()["id"]
    assert (
        _write(
            app,
            "PUT",
            f"{_API}/facts/{fact_id}/evidence/{second_evidence_id}",
            token,
            csrf,
        ).status_code
        == 204
    )
    profile_deleted = _write(app, "DELETE", _API, token, csrf)
    assert profile_deleted.status_code == 204
    assert _request(app, "GET", _API, token=token).status_code == 404
    assert _request(app, "GET", f"{_API}/facts/{fact_id}", token=token).status_code == 404
    assert (
        _request(
            app,
            "GET",
            f"{_API}/evidence/{second_evidence_id}",
            token=token,
        ).status_code
        == 404
    )


@pytest.mark.parametrize(
    ("method", "path_suffix", "payload"),
    [
        ("PUT", "", _profile_payload()),
        ("POST", "/facts", _fact_payload()),
        ("PATCH", "/facts/00000000-0000-0000-0000-000000000001", {"label": "Other"}),
        ("DELETE", "/facts/00000000-0000-0000-0000-000000000001", None),
        ("POST", "/evidence", _evidence_payload()),
        ("PATCH", "/evidence/00000000-0000-0000-0000-000000000001", {"title": "Other"}),
        ("DELETE", "/evidence/00000000-0000-0000-0000-000000000001", None),
        ("DELETE", "", None),
        (
            "PUT",
            (
                "/facts/00000000-0000-0000-0000-000000000001/evidence/"
                "00000000-0000-0000-0000-000000000002"
            ),
            None,
        ),
        (
            "DELETE",
            (
                "/facts/00000000-0000-0000-0000-000000000001/evidence/"
                "00000000-0000-0000-0000-000000000002"
            ),
            None,
        ),
    ],
)
def test_every_profile_mutation_requires_csrf_and_exact_origin(
    identity_store: IdentityStore,
    method: str,
    path_suffix: str,
    payload: dict[str, object] | None,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store)
    invalid_csrf = _request(
        app,
        method,
        f"{_API}{path_suffix}",
        token=token,
        csrf="invalid",
        origin=_ORIGIN,
        payload=payload,
    )
    invalid_origin = _request(
        app,
        method,
        f"{_API}{path_suffix}",
        token=token,
        csrf=csrf,
        origin="https://attacker.invalid",
        payload=payload,
    )
    assert invalid_csrf.status_code == 403
    assert invalid_origin.status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", _API, None),
        ("GET", f"{_API}/facts", None),
        ("GET", f"{_API}/evidence", None),
        ("POST", f"{_API}/facts", _fact_payload()),
    ],
)
def test_profile_endpoints_reject_anonymous_and_unverified_sessions(
    identity_store: IdentityStore,
    method: str,
    path: str,
    payload: dict[str, object] | None,
) -> None:
    app = _app(identity_store)
    unverified_token, unverified_csrf = _login(
        identity_store,
        subject=f"unverified-profile-{method}-{path}",
        verified=False,
    )

    anonymous = _request(app, method, path, token=None, payload=payload)
    unverified = _request(
        app,
        method,
        path,
        token=unverified_token,
        csrf=unverified_csrf,
        origin=_ORIGIN,
        payload=payload,
    )
    assert anonymous.status_code == 401
    assert unverified.status_code == 403


@pytest.mark.parametrize("state", ["expired", "revoked"])
def test_invalid_profile_session_returns_401_and_clears_cookie(
    identity_store: IdentityStore, state: str
) -> None:
    app = _app(identity_store)
    token, _ = _login(identity_store, subject=f"profile-session-{state}")
    if state == "revoked":
        identity_store.revoke_session(token)
    else:
        with identity_store.sessions.begin() as session:
            session.execute(
                update(AppSession)
                .where(AppSession.token_digest == digest(token))
                .values(idle_expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
    response = _request(app, "GET", _API, token=token)
    assert response.status_code == 401
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", [_API, "/api/v1/auth/me"])
@pytest.mark.parametrize("origin", [_ORIGIN, "https://attacker.invalid", None])
def test_unhandled_private_api_error_has_safe_headers(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, path: str, origin: str | None
) -> None:
    import main

    def fail() -> None:
        raise RuntimeError("synthetic-private-error-detail")

    monkeypatch.setitem(
        main.app.dependency_overrides,
        require_verified_principal,
        lambda: VerifiedPrincipal(user_id=uuid.uuid4()),
    )
    monkeypatch.setitem(main.app.dependency_overrides, profile_service, fail)
    monkeypatch.setitem(main.app.dependency_overrides, require_session, fail)
    response = _request(main.app, "GET", path, token=None, origin=origin)
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"
    if origin == _ORIGIN:
        assert response.headers["access-control-allow-origin"] == _ORIGIN
        assert response.headers["access-control-allow-credentials"] == "true"
    else:
        assert "access-control-allow-origin" not in response.headers
    assert "synthetic-private-error-detail" not in response.text
    assert "synthetic-private-error-detail" not in caplog.text


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("PUT", _API),
        ("PATCH", f"{_API}/facts/00000000-0000-0000-0000-000000000001"),
        ("DELETE", _API),
    ],
)
def test_profile_cors_preflight_allows_exact_web_origin_and_mutation_method(
    identity_store: IdentityStore,
    method: str,
    path: str,
) -> None:
    app = _app(identity_store)

    allowed = _request(
        app,
        "OPTIONS",
        path,
        token=None,
        origin=_ORIGIN,
        extra_headers={
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )
    denied = _request(
        app,
        "OPTIONS",
        path,
        token=None,
        origin="https://attacker.invalid",
        extra_headers={
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == _ORIGIN
    assert method in allowed.headers["access-control-allow-methods"]
    assert "x-csrf-token" in allowed.headers["access-control-allow-headers"].lower()
    assert allowed.headers["cache-control"] == "no-store"
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers
    assert denied.headers["cache-control"] == "no-store"
