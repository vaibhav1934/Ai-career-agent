import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import patch

import pytest
from core.models import AppUser, CandidateProfile
from identity.service import SESSION_COOKIE, IdentityStore, IdentitySummary, SessionContext
from job_catalog import repository
from job_catalog.domain import FixtureJob
from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation
from job_catalog.service import CatalogService
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from test_profile_api import _app, _login, _request


def _source(store: IdentityStore, *, status: str = "approved", enabled: bool = True) -> uuid.UUID:
    source_id = uuid.uuid4()
    with store.sessions.begin() as session:
        session.add(
            JobSource(
                id=source_id,
                provider="greenhouse",
                board_token="synthetic_" + source_id.hex,
                allowed_host="boards-api.greenhouse.io",
                permission_status=status,
                enabled=enabled,
                policy_reference="synthetic permission" if status == "approved" else None,
                organization="Synthetic company",
            )
        )
    return source_id


def _job(external_id: str = "post-1") -> FixtureJob:
    return FixtureJob(
        external_id=external_id,
        title="Synthetic engineer",
        organization="Synthetic company",
        source_url="https://example.test/jobs/1",
        source_updated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _counts(store: IdentityStore) -> tuple[int, int]:
    with store.sessions() as session:
        return (
            session.scalar(select(func.count()).select_from(CanonicalJob)) or 0,
            session.scalar(select(func.count()).select_from(JobSourceObservation)) or 0,
        )


def test_fixture_ingestion_is_idempotent_and_preserves_distinct_identity(
    identity_store: IdentityStore,
) -> None:
    first_source = _source(identity_store)
    second_source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(first_source, [_job()])
    with identity_store.sessions.begin() as session:
        observation = session.scalar(select(JobSourceObservation))
        assert observation is not None
        first_seen = observation.first_seen_at
        future = datetime.now(UTC) + timedelta(days=1)
        observation.last_seen_at = future
    result = service.ingest_fixture(first_source, [_job()])
    assert result.processed_count == 1
    with identity_store.sessions() as session:
        observation = session.scalar(select(JobSourceObservation))
        assert observation is not None
        assert observation.first_seen_at == first_seen
        assert observation.last_seen_at == future
        assert observation.source_url == "https://example.test/jobs/1"
        assert observation.source_updated_at == datetime(2026, 1, 1, tzinfo=UTC)
    service.ingest_fixture(second_source, [_job()])
    service.ingest_fixture(first_source, [_job("post-2")])
    assert _counts(identity_store) == (3, 3)


def test_concurrent_ingestion_creates_one_pair(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    barrier = Barrier(2)

    def run() -> None:
        barrier.wait(timeout=10)
        CatalogService(identity_store.sessions).ingest_fixture(source, [_job()])

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run) for _ in range(2)]
        for future in futures:
            future.result(timeout=30)
    assert _counts(identity_store) == (1, 1)


def test_failure_rolls_back_all_rows(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    original = repository.upsert_job

    def fail_second(session: object, source_id: object, item: FixtureJob, now: object) -> None:
        if item.external_id == "post-2":
            raise RuntimeError("synthetic failure")
        original(session, source_id, item, now)  # type: ignore[arg-type]

    with (
        patch.object(repository, "upsert_job", side_effect=fail_second),
        pytest.raises(RuntimeError),
    ):
        CatalogService(identity_store.sessions).ingest_fixture(source, [_job(), _job("post-2")])
    assert _counts(identity_store) == (0, 0)


def test_ingestion_reports_rejected_url(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    item = FixtureJob(
        external_id="unsafe",
        title="Engineer",
        organization="Synthetic",
        source_url="http://example.test",
    )
    result = CatalogService(identity_store.sessions).ingest_fixture(source, [item])
    assert result.rejected_url_count == 1
    with identity_store.sessions() as session:
        observation = session.scalar(select(JobSourceObservation))
        assert observation is not None
        assert observation.source_url is None


@pytest.mark.parametrize("status", ["approved", "unreviewed", "revoked"])
def test_unpermitted_sources_cannot_ingest(identity_store: IdentityStore, status: str) -> None:
    source = _source(identity_store, status=status, enabled=False)
    with pytest.raises(repository.SourceNotPermitted):
        CatalogService(identity_store.sessions).ingest_fixture(source, [_job()])
    with pytest.raises(repository.SourceNotPermitted):
        CatalogService(identity_store.sessions).ingest_fixture(uuid.uuid4(), [_job()])
    assert _counts(identity_store) == (0, 0)


def test_verified_users_share_catalog_and_api_privacy(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    app.state.catalog_sessions = identity_store.sessions
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(source, [_job(), _job("post-2")])
    token1, _ = _login(identity_store, subject="catalog-user-1")
    token2, _ = _login(identity_store, subject="catalog-user-2")
    unverified, _ = _login(identity_store, subject="catalog-unverified", verified=False)
    with identity_store.sessions.begin() as session:
        users = session.scalars(
            select(AppUser).where(
                AppUser.email.in_(["catalog-user-1@local.test", "catalog-user-2@local.test"])
            )
        ).all()
        assert len(users) == 2
        for user in users:
            session.add(CandidateProfile(owner_user_id=user.id, full_name="Private synthetic name"))
    for token, status in ((None, 401), (unverified, 403)):
        response = _request(app, "GET", "/api/v1/jobs", token=token)
        assert response.status_code == status
        assert response.headers["cache-control"] == "no-store"
    first = _request(app, "GET", "/api/v1/jobs?limit=1", token=token1)
    assert first.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    assert len(first.json()["items"]) == 1
    cursor = first.json()["next_after"]
    second = _request(app, "GET", f"/api/v1/jobs?limit=1&after={cursor}", token=token1)
    assert len(second.json()["items"]) == 1
    assert second.json()["next_after"] is None
    all_jobs = _request(app, "GET", "/api/v1/jobs", token=token2).json()["items"]
    assert {item["id"] for item in all_jobs} == {
        first.json()["items"][0]["id"],
        second.json()["items"][0]["id"],
    }
    assert (
        _request(app, "GET", f"/api/v1/jobs?source_id={uuid.uuid4()}", token=token1).json()["items"]
        == []
    )
    assert _request(app, "GET", "/api/v1/jobs?status=stale", token=token1).json()["items"] == []
    item = all_jobs[0]
    detail = _request(app, "GET", f"/api/v1/jobs/{item['id']}", token=token1)
    assert detail.json() == item
    assert "owner_user_id" not in detail.json()
    assert "Private synthetic name" not in detail.text
    with identity_store.sessions() as session:
        profiles = session.scalars(select(CandidateProfile)).all()
        assert len(profiles) == 2
        assert all(profile.full_name == "Private synthetic name" for profile in profiles)
    missing = _request(app, "GET", f"/api/v1/jobs/{uuid.uuid4()}", token=token1)
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Not found"}
    assert missing.headers["cache-control"] == "no-store"
    bad = _request(app, "GET", "/api/v1/jobs?limit=101", token=token1)
    assert bad.status_code == 422
    assert bad.json() == {"detail": "Invalid request"}
    assert bad.headers["cache-control"] == "no-store"
    with identity_store.sessions.begin() as session:
        source_row = session.get(JobSource, source)
        assert source_row is not None
        source_row.enabled = False
        source_row.permission_status = "revoked"
    assert _request(app, "GET", "/api/v1/jobs", token=token1).json()["items"] == []
    assert _request(app, "GET", f"/api/v1/jobs/{item['id']}", token=token1).status_code == 404


def test_unhandled_error_is_generic_and_no_store(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    app.state.catalog_sessions = identity_store.sessions
    token, _ = _login(identity_store)
    with patch.object(CatalogService, "list_jobs", side_effect=RuntimeError("sensitive")):
        response = _request(app, "GET", "/api/v1/jobs", token=token)
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["cache-control"] == "no-store"

    with patch.object(CatalogService, "list_jobs", side_effect=SQLAlchemyError("sensitive")):
        response = _request(app, "GET", "/api/v1/jobs", token=token, origin="http://localhost:3000")
    assert response.status_code == 503
    assert response.json() == {"detail": "Catalog unavailable"}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_catalog_openapi_contract() -> None:
    import main

    document = main.app.openapi()
    assert document["components"]["securitySchemes"]["SessionCookie"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": SESSION_COOKIE,
    }
    for path in ("/api/v1/jobs", "/api/v1/jobs/{job_id}"):
        assert {"401", "403", "404", "422", "500", "503"} <= (
            document["paths"][path]["get"]["responses"].keys()
        )
        assert document["paths"][path]["get"]["security"] == [{"SessionCookie": []}]
    assert "security" not in document["paths"]["/health/live"]["get"]
    assert "security" not in document["paths"]["/api/v1/profile"]["get"]
    parameters = document["paths"]["/api/v1/jobs"]["get"]["parameters"]
    for name in ("after", "source_id"):
        param = next(item for item in parameters if item["name"] == name)
        assert param["required"] is False
        assert param["schema"].get("type") == "string"
        assert not any(item.get("type") == "null" for item in param["schema"].get("anyOf", []))


@pytest.mark.parametrize("path", ["/api/v1/jobs", f"/api/v1/jobs/{uuid.UUID(int=0)}"])
def test_catalog_cookie_declaration_keeps_auth_enforcement(path: str) -> None:
    import main

    app = main.app
    missing = _request(app, "GET", path, token=None)
    assert missing.status_code == 401
    assert missing.json() == {"detail": "Authentication required"}

    now = datetime.now(UTC)
    context = SessionContext(
        user=IdentitySummary(
            id=uuid.uuid4(), email="synthetic@local.test", email_verified=False, status="active"
        ),
        session_id=uuid.uuid4(),
        session_token=uuid.uuid4().hex,
        csrf_token=uuid.uuid4().hex,
        idle_expires_at=now + timedelta(minutes=5),
        absolute_expires_at=now + timedelta(minutes=10),
    )
    with patch.object(app.state.identity_routes.store, "load_session", return_value=None):
        invalid = _request(app, "GET", path, token=uuid.uuid4().hex)
    assert invalid.status_code == 401

    with patch.object(app.state.identity_routes.store, "load_session", return_value=context):
        unverified = _request(app, "GET", path, token=context.session_token)
    assert unverified.status_code == 403
    assert unverified.json() == {"detail": "Email verification required"}

    verified = SessionContext(
        user=IdentitySummary(
            id=context.user.id, email=context.user.email, email_verified=True, status="active"
        ),
        session_id=context.session_id,
        session_token=context.session_token,
        csrf_token=context.csrf_token,
        idle_expires_at=context.idle_expires_at,
        absolute_expires_at=context.absolute_expires_at,
    )
    with (
        patch.object(app.state.identity_routes.store, "load_session", return_value=verified),
        patch.object(CatalogService, "list_jobs", return_value=([], None)),
        patch.object(CatalogService, "get_job", return_value=None),
    ):
        response = _request(app, "GET", path, token=verified.session_token)
    assert response.status_code == (200 if path == "/api/v1/jobs" else 404)
