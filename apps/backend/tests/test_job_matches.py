import ast
import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier, Event
from time import monotonic, sleep
from typing import get_args
from unittest.mock import patch

import httpx
import main
import pytest
from candidate_profile.matching import MatchingProfile, ProfileMatchingReader
from candidate_profile.service import ProfileService
from core.models import AppUser, CandidateFact, CandidateProfile
from identity.service import IdentityStore
from job_catalog.matching import CatalogMatchingReader
from job_catalog.models import CanonicalJob, JobSource, JobSourceObservation
from job_matches.cursor import InvalidCursor, decode_cursor, encode_cursor
from job_matches.invalidation import MatchRunInvalidator
from job_matches.models import JobMatchItem, JobMatchRun
from job_matches.schemas import MatchSummary, RequirementCode
from job_matches.service import MatchRateLimited, MatchService, _bound_statements, cleanup_expired
from job_matching.extractor import SKILL_VOCABULARY
from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from test_job_catalog import _source
from test_profile_api import _app, _login, _profile_payload, _request, _write

_PATH = "/api/v1/job-matches"


@pytest.mark.parametrize(("size", "status"), [(4096, 401), (4097, 413)])
def test_match_request_body_limit_counts_streamed_bytes(size: int, status: int) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        body = b"{}" + b" " * (size - 2)
        yield body[:2048]
        yield body[2048:]

    async def request() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app),
            base_url="http://localhost",
        ) as client:
            return await client.post(
                _PATH, content=chunks(), headers={"content-type": "application/json"}
            )

    response = asyncio.run(request())
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"


def test_match_integration_does_not_import_other_modules_repositories() -> None:
    package = Path(__file__).resolve().parents[1] / "src" / "job_matches"
    for path in package.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module not in ("candidate_profile.repository", "job_catalog.repository")
            elif isinstance(node, ast.Import):
                assert all(
                    alias.name not in ("candidate_profile.repository", "job_catalog.repository")
                    for alias in node.names
                )


def _profile(store: IdentityStore, subject: str) -> uuid.UUID:
    with store.sessions.begin() as session:
        user = session.scalar(select(AppUser).where(AppUser.email == f"{subject}@local.test"))
        assert user is not None
        profile = CandidateProfile(owner_user_id=user.id)
        session.add(profile)
        session.flush()
        return user.id


def _jobs(store: IdentityStore, source_id: uuid.UUID, count: int) -> list[uuid.UUID]:
    now = datetime.now(UTC)
    ids = [uuid.uuid4() for _ in range(count)]
    with store.sessions.begin() as session:
        session.add_all(
            CanonicalJob(id=job_id, title="Synthetic", organization="Synthetic") for job_id in ids
        )
        session.flush()
        session.add_all(
            JobSourceObservation(
                id=uuid.uuid4(),
                source_id=source_id,
                canonical_job_id=job_id,
                external_id=str(index),
                first_seen_at=now,
                last_seen_at=now,
                status="active",
            )
            for index, job_id in enumerate(ids)
        )
    return ids


def _comparable_headers(*responses: httpx.Response) -> list[dict[str, str]]:
    # Each response carries its own random correlation ID; everything else must be identical.
    request_ids = [str(uuid.UUID(response.headers["x-request-id"])) for response in responses]
    assert len(set(request_ids)) == len(responses)
    return [
        {key: value for key, value in response.headers.items() if key != "x-request-id"}
        for response in responses
    ]


def _all_equal(headers: list[dict[str, str]]) -> bool:
    return all(item == headers[0] for item in headers)


def test_cursor_is_bound_and_tamper_evident() -> None:
    run = uuid.uuid4()
    key = b"synthetic test key"
    cursor = encode_cursor(run, 10, key)
    assert decode_cursor(cursor, run, key) == 10
    with pytest.raises(InvalidCursor):
        decode_cursor(cursor, uuid.uuid4(), key)
    with pytest.raises(InvalidCursor):
        decode_cursor(cursor[:-2] + "AA", run, key)


def test_summary_rejects_raw_text_and_extra_fields() -> None:
    coverage = {
        "total": 0,
        "supported_with_evidence": 0,
        "candidate_asserted_only": 0,
        "not_documented_in_profile": 0,
        "uncertain_requirement": 0,
    }
    summary = {
        "mandatory_coverage": coverage,
        "preferred_coverage": coverage,
        "unknown_priority_count": 0,
        "findings": [],
    }
    MatchSummary.model_validate(summary)
    with pytest.raises(ValidationError):
        MatchSummary.model_validate({**summary, "description": "synthetic raw text"})
    with pytest.raises(ValidationError):
        MatchSummary.model_validate(
            {
                **summary,
                "findings": [
                    {
                        "term_code": "synthetic raw text",
                        "priority": "mandatory",
                        "gap_category": "candidate_asserted_only",
                        "matched_fact_ids": [],
                        "evidence_reference_ids": [],
                    }
                ],
            }
        )


def test_requirement_code_schema_matches_skill_vocabulary() -> None:
    schema_codes = set(get_args(RequirementCode))
    vocab_codes = {term.code for term in SKILL_VOCABULARY}
    assert schema_codes == vocab_codes | {"unrecognized"}
    coverage = {
        "total": 1,
        "supported_with_evidence": 0,
        "candidate_asserted_only": 1,
        "not_documented_in_profile": 0,
        "uncertain_requirement": 0,
    }
    empty = {
        "total": 0,
        "supported_with_evidence": 0,
        "candidate_asserted_only": 0,
        "not_documented_in_profile": 0,
        "uncertain_requirement": 0,
    }
    for term in SKILL_VOCABULARY:
        MatchSummary.model_validate(
            {
                "mandatory_coverage": coverage,
                "preferred_coverage": empty,
                "unknown_priority_count": 0,
                "findings": [
                    {
                        "term_code": term.code,
                        "priority": "mandatory",
                        "gap_category": "candidate_asserted_only",
                        "matched_fact_ids": [],
                        "evidence_reference_ids": [],
                    }
                ],
            }
        )


@pytest.mark.parametrize(("configured", "expected"), [("0", "3000"), ("1000", "1000")])
def test_database_statement_bounds_preserve_stricter_settings(
    identity_store: IdentityStore, configured: str, expected: str
) -> None:
    with identity_store.sessions.begin() as session:
        session.execute(
            text("SELECT set_config('statement_timeout', :configured, true)"),
            {"configured": configured},
        )
        _bound_statements(session)
        actual = session.scalar(
            text("SELECT setting FROM pg_settings WHERE name = 'statement_timeout'")
        )
        assert actual == expected


def test_authentication_origin_and_missing_profile(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    verified, csrf = _login(identity_store, subject="match-missing")
    unverified, _ = _login(identity_store, subject="match-unverified", verified=False)
    for token, status in ((None, 401), (unverified, 403)):
        response = _request(app, "POST", _PATH, token=token, payload={})
        assert response.status_code == status
        assert response.headers["cache-control"] == "no-store"
    wrong_origin = _request(
        app, "POST", _PATH, token=verified, csrf=csrf, origin="https://other.invalid", payload={}
    )
    assert wrong_origin.status_code == 403
    missing = _write(app, "POST", _PATH, verified, csrf, {})
    assert missing.status_code == 404
    assert missing.headers["cache-control"] == "no-store"
    assert _write(app, "POST", _PATH, verified, csrf, {}).status_code == 429


def test_create_session_csrf_pagination_and_invalidation(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-one")
    other, other_csrf = _login(identity_store, subject="match-two")
    _profile(identity_store, "match-one")
    _profile(identity_store, "match-two")
    source_id = _source(identity_store)
    jobs = _jobs(identity_store, source_id, 2)

    denied = _request(app, "POST", _PATH, token=token, payload={})
    assert denied.status_code == 403
    assert denied.headers["cache-control"] == "no-store"
    created = _write(app, "POST", _PATH, token, csrf, {})
    assert created.status_code == 201
    assert created.headers["cache-control"] == "no-store"
    run = created.json()["run_id"]
    first = _request(app, "GET", f"{_PATH}/{run}/jobs?limit=1", token=token)
    assert first.status_code == 200
    assert len(first.json()["items"]) == 1
    cursor = first.json()["next_after"]
    assert cursor
    second = _request(app, "GET", f"{_PATH}/{run}/jobs?limit=1&after={cursor}", token=token)
    assert len(second.json()["items"]) == 1
    assert second.json()["next_after"] is None
    assert {first.json()["items"][0]["job_id"], second.json()["items"][0]["job_id"]} == {
        str(job) for job in jobs
    }
    bad = _request(app, "GET", f"{_PATH}/{run}/jobs?after=invalid", token=token)
    foreign = _request(app, "GET", f"{_PATH}/{run}/jobs", token=other)
    absent = _request(app, "GET", f"{_PATH}/{uuid.uuid4()}/jobs", token=other)
    assert bad.status_code == foreign.status_code == absent.status_code == 404
    assert foreign.content == absent.content == bad.content
    assert _all_equal(_comparable_headers(foreign, absent, bad))
    foreign_detail = _request(app, "GET", f"{_PATH}/{run}/jobs/{jobs[0]}", token=other)
    guessed_detail = _request(app, "GET", f"{_PATH}/{run}/jobs/{uuid.uuid4()}", token=token)
    assert foreign_detail.status_code == guessed_detail.status_code == 404
    assert foreign_detail.content == guessed_detail.content == absent.content
    assert _all_equal(_comparable_headers(foreign_detail, guessed_detail, absent))
    other_run = _write(app, "POST", _PATH, other, other_csrf, {}).json()["run_id"]
    foreign_cursor = _request(app, "GET", f"{_PATH}/{other_run}/jobs?after={cursor}", token=other)
    assert foreign_cursor.status_code == 404
    assert foreign_cursor.content == absent.content
    assert _all_equal(_comparable_headers(foreign_cursor, absent))
    limited = _write(app, "POST", _PATH, token, csrf, {})
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0
    updated = _write(app, "PUT", "/api/v1/profile", token, csrf, _profile_payload())
    assert updated.status_code == 200
    assert _request(app, "GET", f"{_PATH}/{run}/jobs", token=token).status_code == 404


def test_current_catalog_revocation_and_error_headers(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-current")
    _profile(identity_store, "match-current")
    source_id = _source(identity_store)
    job = _jobs(identity_store, source_id, 1)[0]
    run = _write(app, "POST", _PATH, token, csrf, {}).json()["run_id"]
    with identity_store.sessions.begin() as session:
        current = session.get(CanonicalJob, job)
        assert current is not None
        current.title = "Updated synthetic title"
    detail = _request(app, "GET", f"{_PATH}/{run}/jobs/{job}", token=token)
    assert detail.json()["item"]["current_job"]["title"] == "Updated synthetic title"
    with identity_store.sessions.begin() as session:
        source = session.get(JobSource, source_id)
        assert source is not None
        source.enabled = False
        source.permission_status = "revoked"
    detail = _request(app, "GET", f"{_PATH}/{run}/jobs/{job}", token=token)
    assert detail.status_code == 404
    listing = _request(app, "GET", f"{_PATH}/{run}/jobs", token=token)
    assert listing.json()["items"] == []
    invalid = _request(app, "GET", f"{_PATH}/{run}/jobs?limit=101", token=token)
    assert invalid.status_code == 422
    assert invalid.headers["cache-control"] == "no-store"
    with patch.object(MatchService, "detail", side_effect=RuntimeError("secret")):
        response = _request(app, "GET", f"{_PATH}/{run}/jobs/{job}", token=token)
    assert response.status_code == 500
    assert "secret" not in response.text
    assert response.headers["cache-control"] == "no-store"
    with patch.object(MatchService, "detail", side_effect=SQLAlchemyError("secret")):
        response = _request(app, "GET", f"{_PATH}/{run}/jobs/{job}", token=token)
    assert response.status_code == 503
    assert "secret" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_match_requests_and_errors_redact_private_logs(
    identity_store: IdentityStore, capsys: pytest.CaptureFixture[str]
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-log")
    _profile(identity_store, "match-log")
    fact_text = "synthetic-private-fact-marker"
    job_text = "synthetic-private-job-description-marker"
    fact = _write(
        app,
        "POST",
        "/api/v1/profile/facts",
        token,
        csrf,
        {
            "fact_type": "skill",
            "label": "Python",
            "detail": fact_text,
            "provenance": "candidate_entered",
        },
    )
    assert fact.status_code == 201
    job = _jobs(identity_store, _source(identity_store), 1)[0]
    with identity_store.sessions.begin() as session:
        record = session.get(CanonicalJob, job)
        assert record is not None
        record.description = f"Requirements:\n- Python\n{job_text}"

    capsys.readouterr()
    created = _write(app, "POST", _PATH, token, csrf, {})
    assert created.status_code == 201
    run = created.json()["run_id"]
    listing = f"{_PATH}/{run}/jobs"
    detail = f"{listing}/{job}"
    assert _request(app, "GET", listing, token=token).status_code == 200
    response = _request(app, "GET", detail, token=token)
    assert response.status_code == 200
    assert job_text in response.json()["item"]["current_job"]["description"]

    sensitive = (fact_text, job_text, token, csrf, "match-log@local.test")
    for method, path, service_method in (
        ("POST", _PATH, "create"),
        ("GET", listing, "list_items"),
        ("GET", detail, "detail"),
    ):
        for error_type, status in ((SQLAlchemyError, 503), (RuntimeError, 500)):
            with patch.object(
                MatchService, service_method, side_effect=error_type(" ".join(sensitive))
            ):
                response = _request(
                    app,
                    method,
                    path,
                    token=token,
                    csrf=csrf,
                    origin="http://localhost:3000",
                    payload={} if method == "POST" else None,
                )
            assert response.status_code == status
            assert all(value not in response.text for value in sensitive)

    captured = capsys.readouterr()
    output = captured.out + captured.err
    events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    requests = [event for event in events if event["event"] == "http_request"]
    assert [(event["route"], event["status_code"]) for event in requests] == [
        (_PATH, 201),
        (_PATH + "/{run_id}/jobs", 200),
        (_PATH + "/{run_id}/jobs/{job_id}", 200),
        (_PATH, 503),
        (_PATH, 500),
        (_PATH + "/{run_id}/jobs", 503),
        (_PATH + "/{run_id}/jobs", 500),
        (_PATH + "/{run_id}/jobs/{job_id}", 503),
        (_PATH + "/{run_id}/jobs/{job_id}", 500),
    ]
    assert all(value not in output for value in (*sensitive, str(run), str(job)))


def test_pagination_skips_revoked_source_without_losing_visible_jobs(
    identity_store: IdentityStore,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-revoked-page")
    _profile(identity_store, "match-revoked-page")
    revoked_source = _source(identity_store)
    visible_source = _source(identity_store)
    _jobs(identity_store, revoked_source, 1)
    expected = _jobs(identity_store, visible_source, 2)
    run = _write(app, "POST", _PATH, token, csrf, {}).json()["run_id"]
    with identity_store.sessions.begin() as session:
        source = session.get(JobSource, revoked_source)
        assert source is not None
        source.enabled = False
        source.permission_status = "revoked"
    first = _request(app, "GET", f"{_PATH}/{run}/jobs?limit=1", token=token).json()
    cursor = first["next_after"]
    assert cursor
    second = _request(app, "GET", f"{_PATH}/{run}/jobs?limit=1&after={cursor}", token=token).json()
    assert second["next_after"] is None
    assert {first["items"][0]["job_id"], second["items"][0]["job_id"]} == {
        str(job) for job in expected
    }


@pytest.mark.parametrize(("count", "expected"), [(0, 201), (500, 201), (501, 409)])
def test_job_count_boundary(identity_store: IdentityStore, count: int, expected: int) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-bound")
    _profile(identity_store, "match-bound")
    _jobs(identity_store, _source(identity_store), count)
    response = _write(app, "POST", _PATH, token, csrf, {})
    assert response.status_code == expected
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(JobMatchRun)) == int(expected == 201)
        assert session.scalar(select(func.count()).select_from(JobMatchItem)) == (
            count if expected == 201 else 0
        )


def test_expiry_and_bounded_cleanup(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-expiry")
    owner = _profile(identity_store, "match-expiry")
    job = _jobs(identity_store, _source(identity_store), 1)[0]
    run = uuid.UUID(_write(app, "POST", _PATH, token, csrf, {}).json()["run_id"])
    live_run = uuid.uuid4()
    with identity_store.sessions.begin() as session:
        record = session.get(JobMatchRun, run)
        assert record is not None
        session.add(
            JobMatchRun(
                id=live_run,
                owner_user_id=owner,
                profile_id=record.profile_id,
                rubric_version="v1",
                filter_status="active",
                created_at=record.created_at,
                expires_at=record.expires_at,
                result_count=0,
                profile_fingerprint=record.profile_fingerprint,
            )
        )
        record.created_at = datetime.now(UTC) - timedelta(hours=25)
        record.expires_at = record.created_at + timedelta(hours=24)
    expired = _request(app, "GET", f"{_PATH}/{run}/jobs", token=token)
    missing = _request(app, "GET", f"{_PATH}/{uuid.uuid4()}/jobs", token=token)
    expired_detail = _request(app, "GET", f"{_PATH}/{run}/jobs/{job}", token=token)
    missing_detail = _request(app, "GET", f"{_PATH}/{uuid.uuid4()}/jobs/{job}", token=token)
    assert expired.status_code == missing.status_code == expired_detail.status_code == 404
    assert missing_detail.status_code == 404
    assert expired.content == missing.content == expired_detail.content == missing_detail.content
    assert _all_equal(_comparable_headers(expired, missing, expired_detail, missing_detail))
    with identity_store.sessions.begin() as session:
        assert cleanup_expired(session, batch_size=1) == 1
        assert cleanup_expired(session, batch_size=1) == 0
        assert (
            session.scalar(
                select(func.count())
                .select_from(JobMatchRun)
                .where(JobMatchRun.owner_user_id == owner)
            )
            == 1
        )
        assert session.get(JobMatchRun, live_run) is not None
        assert session.scalar(select(func.count()).select_from(JobMatchItem)) == 0


def test_active_run_cap_and_profile_deletion(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-cap")
    owner = _profile(identity_store, "match-cap")
    now = datetime.now(UTC)
    with identity_store.sessions.begin() as session:
        profile = session.scalar(
            select(CandidateProfile).where(CandidateProfile.owner_user_id == owner)
        )
        assert profile is not None
        session.add_all(
            JobMatchRun(
                id=uuid.uuid4(),
                owner_user_id=owner,
                profile_id=profile.id,
                rubric_version="v1",
                filter_status="active",
                created_at=now,
                expires_at=now + timedelta(hours=24),
                result_count=0,
                profile_fingerprint="0" * 64,
            )
            for _ in range(10)
        )
    response = _write(app, "POST", _PATH, token, csrf, {})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert _write(app, "DELETE", "/api/v1/profile", token, csrf).status_code == 204
    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(JobMatchRun)) == 0


def test_profile_port_includes_unconfirmed_and_evidence_links(
    identity_store: IdentityStore,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-port")
    owner = _profile(identity_store, "match-port")
    fact = _write(
        app,
        "POST",
        "/api/v1/profile/facts",
        token,
        csrf,
        {"fact_type": "skill", "label": "Synthetic", "provenance": "candidate_entered"},
    ).json()["id"]
    evidence = _write(
        app,
        "POST",
        "/api/v1/profile/evidence",
        token,
        csrf,
        {"evidence_type": "certificate_ref", "title": "Synthetic"},
    ).json()["id"]
    link = _write(app, "PUT", f"/api/v1/profile/facts/{fact}/evidence/{evidence}", token, csrf)
    assert link.status_code == 204
    with identity_store.sessions.begin() as session:
        profile = ProfileMatchingReader(session).read_matching_profile(owner_user_id=owner)
        assert profile is not None
        assert len(profile.facts) == 1
        assert profile.facts[0].confirmation_state == "unconfirmed"
        assert profile.facts[0].evidence_ids == (uuid.UUID(evidence),)


def test_concurrent_requests_claim_only_one_rate_slot(identity_store: IdentityStore) -> None:
    _login(identity_store, subject="match-concurrent")
    owner = _profile(identity_store, "match-concurrent")
    service = MatchService(
        identity_store.sessions,
        b"synthetic test key",
        profile_reader=ProfileMatchingReader,
        catalog_reader=CatalogMatchingReader,
    )
    barrier = Barrier(2)

    def create() -> str:
        barrier.wait(timeout=10)
        try:
            service.create(owner_user_id=owner, status="active", source_id=None)
        except MatchRateLimited:
            return "limited"
        return "created"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: create(), range(2)))
    assert sorted(results) == ["created", "limited"]


def _lock_waiters(store: IdentityStore) -> int:
    with store.sessions() as session:
        count = session.scalar(
            text(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND wait_event_type = 'Lock'"
            )
        )
    assert isinstance(count, int)
    return count


def _finished_or_blocked(store: IdentityStore, future: Future[object]) -> None:
    deadline = monotonic() + 10
    while not future.done() and not _lock_waiters(store):
        assert monotonic() < deadline, "concurrent operation neither finished nor blocked"
        sleep(0.02)


@contextmanager
def _paused_match_creation(
    store: IdentityStore, owner: uuid.UUID, executor: ThreadPoolExecutor
) -> Iterator[tuple[MatchService, Future[object]]]:
    """Hold a match creation after it locks the owner and before it locks the profile."""
    owner_locked, resume = Event(), Event()

    class PausingReader(ProfileMatchingReader):
        def read_matching_profile(self, *, owner_user_id: uuid.UUID) -> MatchingProfile | None:
            owner_locked.set()
            assert resume.wait(timeout=20)
            return super().read_matching_profile(owner_user_id=owner_user_id)

    service = MatchService(
        store.sessions,
        b"synthetic test key",
        profile_reader=PausingReader,
        catalog_reader=CatalogMatchingReader,
    )
    match: Future[object] = executor.submit(
        service.create, owner_user_id=owner, status="active", source_id=None
    )
    try:
        assert owner_locked.wait(timeout=10)
        yield service, match
    finally:
        resume.set()


def test_match_creation_does_not_deadlock_with_fact_insert(
    identity_store: IdentityStore,
) -> None:
    _login(identity_store, subject="match-deadlock")
    owner = _profile(identity_store, "match-deadlock")
    profiles = ProfileService(identity_store.sessions, MatchRunInvalidator())
    values = {"fact_type": "skill", "label": "Python", "provenance": "candidate_entered"}

    with ThreadPoolExecutor(max_workers=2) as executor:
        with _paused_match_creation(identity_store, owner, executor) as (_, match):
            fact: Future[object] = executor.submit(
                profiles.create_fact, owner_user_id=owner, values=values
            )
            _finished_or_blocked(identity_store, fact)
        # Either side raises OperationalError (DeadlockDetected) if the lock order regresses.
        fact.result(timeout=10)
        match.result(timeout=10)

    with identity_store.sessions() as session:
        assert session.scalar(select(func.count()).select_from(CandidateFact)) == 1
        assert session.scalar(select(func.count()).select_from(JobMatchRun)) == 1


def test_concurrent_match_creation_waits_for_the_owner_lock(
    identity_store: IdentityStore,
) -> None:
    _login(identity_store, subject="match-serialized")
    owner = _profile(identity_store, "match-serialized")

    with ThreadPoolExecutor(max_workers=2) as executor:
        with _paused_match_creation(identity_store, owner, executor) as (service, first):
            second: Future[object] = executor.submit(
                service.create, owner_user_id=owner, status="active", source_id=None
            )
            _finished_or_blocked(identity_store, second)
            assert not second.done()
        first.result(timeout=10)
        with pytest.raises(MatchRateLimited):
            second.result(timeout=10)


def test_profile_invalidation_rolls_back_with_mutation(identity_store: IdentityStore) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-rollback")
    _profile(identity_store, "match-rollback")
    run = _write(app, "POST", _PATH, token, csrf, {}).json()["run_id"]
    original = MatchRunInvalidator.invalidate

    def fail_after_invalidation(
        self: MatchRunInvalidator, session: Session, *, owner_user_id: uuid.UUID
    ) -> None:
        original(self, session, owner_user_id=owner_user_id)
        raise RuntimeError("synthetic transaction failure")

    with patch.object(MatchRunInvalidator, "invalidate", fail_after_invalidation):
        response = _write(app, "PUT", "/api/v1/profile", token, csrf, _profile_payload())
    assert response.status_code == 500
    assert _request(app, "GET", f"{_PATH}/{run}/jobs", token=token).status_code == 200


@pytest.mark.parametrize(
    "operation",
    [
        "fact-create",
        "fact-edit",
        "fact-delete",
        "evidence-create",
        "evidence-edit",
        "evidence-delete",
        "link",
        "unlink",
    ],
)
def test_profile_related_changes_invalidate_runs(
    identity_store: IdentityStore, operation: str
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-mutation")
    _profile(identity_store, "match-mutation")
    fact_payload: dict[str, object] = {
        "fact_type": "skill",
        "label": "Synthetic",
        "provenance": "candidate_entered",
    }
    evidence_payload: dict[str, object] = {"evidence_type": "certificate_ref", "title": "Synthetic"}
    fact = _write(app, "POST", "/api/v1/profile/facts", token, csrf, fact_payload).json()["id"]
    evidence = _write(
        app, "POST", "/api/v1/profile/evidence", token, csrf, evidence_payload
    ).json()["id"]
    link_path = f"/api/v1/profile/facts/{fact}/evidence/{evidence}"
    if operation == "unlink":
        assert _write(app, "PUT", link_path, token, csrf).status_code == 204
    run = _write(app, "POST", _PATH, token, csrf, {}).json()["run_id"]
    changes: dict[str, tuple[str, str, dict[str, object] | None, int]] = {
        "fact-create": ("POST", "/api/v1/profile/facts", fact_payload, 201),
        "fact-edit": ("PATCH", f"/api/v1/profile/facts/{fact}", {"label": "Changed"}, 200),
        "fact-delete": ("DELETE", f"/api/v1/profile/facts/{fact}", None, 204),
        "evidence-create": ("POST", "/api/v1/profile/evidence", evidence_payload, 201),
        "evidence-edit": (
            "PATCH",
            f"/api/v1/profile/evidence/{evidence}",
            {"title": "Changed"},
            200,
        ),
        "evidence-delete": ("DELETE", f"/api/v1/profile/evidence/{evidence}", None, 204),
        "link": ("PUT", link_path, None, 204),
        "unlink": ("DELETE", link_path, None, 204),
    }
    method, path, payload, expected = changes[operation]
    assert _write(app, method, path, token, csrf, payload).status_code == expected
    assert _request(app, "GET", f"{_PATH}/{run}/jobs", token=token).status_code == 404


def test_expanded_skills_and_versioned_facts_persist_through_match_api(
    identity_store: IdentityStore,
) -> None:
    app = _app(identity_store)
    token, csrf = _login(identity_store, subject="match-expanded")
    _profile(identity_store, "match-expanded")
    for label, detail in (
        ("Python 3.13", "Built Python 3.0 zero-downtime services"),
        ("Golang", "Microservices"),
        ("Node.js", None),
        ("C++ 20", None),
    ):
        created_fact = _write(
            app,
            "POST",
            "/api/v1/profile/facts",
            token,
            csrf,
            {
                "fact_type": "skill",
                "label": label,
                "detail": detail,
                "provenance": "candidate_entered",
            },
        )
        assert created_fact.status_code == 201
        confirmed_fact = _write(
            app,
            "PATCH",
            f"/api/v1/profile/facts/{created_fact.json()['id']}",
            token,
            csrf,
            {"confirmation_state": "candidate_confirmed"},
        )
        assert confirmed_fact.status_code == 200
    job_id = _jobs(identity_store, _source(identity_store), 1)[0]
    with identity_store.sessions.begin() as session:
        record = session.get(CanonicalJob, job_id)
        assert record is not None
        record.description = (
            "Qualifications:\n"
            "- Python 3, Golang, Node.js, C++, and REST API\n"
            "## Responsibilities\n"
            "- Maintain ready to go services for the rest of the team\n"
            "Preferred experience:\n"
            "- Terraform\n"
        )
    created = _write(app, "POST", _PATH, token, csrf, {})
    assert created.status_code == 201
    run = created.json()["run_id"]
    detail_response = _request(app, "GET", f"{_PATH}/{run}/jobs/{job_id}", token=token)
    assert detail_response.status_code == 200
    findings = {
        (item["term_code"], item["priority"]): item["gap_category"]
        for item in detail_response.json()["item"]["analysis"]["findings"]
    }
    assert findings == {
        ("cpp", "mandatory"): "candidate_asserted_only",
        ("go", "mandatory"): "candidate_asserted_only",
        ("nodejs", "mandatory"): "candidate_asserted_only",
        ("python", "mandatory"): "candidate_asserted_only",
        ("rest", "mandatory"): "not_documented_in_profile",
        ("terraform", "preferred"): "not_documented_in_profile",
    }
