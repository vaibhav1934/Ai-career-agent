import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from time import monotonic
from unittest.mock import patch

import pytest
from core.database import database_deadline
from identity.service import IdentityStore
from job_catalog import repository
from job_catalog.domain import validate_batch
from job_catalog.egress import EgressFailure, IngestionTimeout
from job_catalog.models import JobSource, JobSourceObservation
from job_catalog.service import CatalogService
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from test_job_catalog import _job, _source


def _allow_next_request(store: IdentityStore, source_id: uuid.UUID) -> None:
    with store.sessions.begin() as session:
        source = session.get(JobSource, source_id)
        assert source is not None
        source.last_request_at = None


def _observation(store: IdentityStore) -> tuple[str, int]:
    with store.sessions() as session:
        row = session.scalar(select(JobSourceObservation))
        assert row is not None
        return row.status, row.consecutive_misses


def test_database_io_obeys_run_deadline(identity_store: IdentityStore) -> None:
    start = monotonic()
    with (
        identity_store.sessions() as session,
        database_deadline(start + 0.2),
        pytest.raises(SQLAlchemyError),
    ):
        session.execute(text("SELECT pg_sleep(5)"))
    assert monotonic() - start < 3


def test_unpermitted_sources_are_rejected_before_fetch(identity_store: IdentityStore) -> None:
    disabled = _source(identity_store, status="revoked", enabled=False)
    service = CatalogService(identity_store.sessions)
    with patch("job_catalog.service.fetch_snapshot") as fetch:
        for source in (disabled, uuid.uuid4()):
            with pytest.raises(repository.SourceNotPermitted):
                service.ingest_greenhouse(source)
    fetch.assert_not_called()


def test_freshness_failed_run_and_reactivation(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    present = validate_batch([_job()])
    empty = validate_batch([])
    with patch("job_catalog.service.fetch_snapshot", return_value=present):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("active", 0)
    with identity_store.sessions.begin() as session:
        row = session.scalar(select(JobSourceObservation))
        assert row is not None
        first_seen = row.first_seen_at
        future = datetime.now(UTC) + timedelta(days=1)
        row.last_seen_at = future
    for expected in [("stale", 1), ("stale", 2), ("removed", 3)]:
        _allow_next_request(identity_store, source)
        with patch("job_catalog.service.fetch_snapshot", return_value=empty):
            service.ingest_greenhouse(source)
        assert _observation(identity_store) == expected
    _allow_next_request(identity_store, source)
    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=EgressFailure("synthetic")),
        pytest.raises(EgressFailure),
    ):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("removed", 3)
    _allow_next_request(identity_store, source)
    with patch("job_catalog.service.fetch_snapshot", return_value=present):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("active", 0)
    with identity_store.sessions() as session:
        row = session.scalar(select(JobSourceObservation))
        assert row is not None
        assert row.first_seen_at == first_seen
        assert row.last_seen_at == future


def test_rate_reservation_survives_failure(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=EgressFailure("synthetic")),
        pytest.raises(EgressFailure),
    ):
        service.ingest_greenhouse(source)
    with (
        patch("job_catalog.service.fetch_snapshot") as fetch,
        pytest.raises(repository.CatalogConflict),
    ):
        service.ingest_greenhouse(source)
    fetch.assert_not_called()
    with identity_store.sessions.begin() as session:
        session.execute(
            text(
                "UPDATE job_source SET last_request_at = clock_timestamp() - interval '60 seconds' "
                "WHERE id = :source"
            ),
            {"source": source},
        )
    with patch("job_catalog.service.fetch_snapshot", return_value=validate_batch([])):
        service.ingest_greenhouse(source)


def test_normalization_timeout_releases_locks_without_reconciliation(
    identity_store: IdentityStore,
) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(source, [_job()])
    with (
        patch(
            "job_catalog.service.fetch_snapshot",
            side_effect=IngestionTimeout("ingestion deadline exceeded"),
        ),
        pytest.raises(IngestionTimeout),
    ):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("active", 0)
    _allow_next_request(identity_store, source)
    with patch("job_catalog.service.fetch_snapshot", return_value=validate_batch([])):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("stale", 1)


def test_normalization_timeout_survives_broken_lock_connection(
    identity_store: IdentityStore,
) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(source, [_job()])

    def fail_after_disconnect(*args: object) -> object:
        with identity_store.sessions.begin() as session:
            pid = session.scalar(
                text(
                    "SELECT pid FROM pg_locks WHERE locktype = 'advisory' AND granted "
                    "AND objsubid = 2 AND classid::bigint = 1295201075 AND objid::bigint = 0 "
                    "AND pid <> pg_backend_pid()"
                )
            )
            assert isinstance(pid, int)
            assert session.scalar(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
        raise IngestionTimeout("ingestion deadline exceeded")

    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=fail_after_disconnect),
        pytest.raises(IngestionTimeout),
    ):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("active", 0)
    _allow_next_request(identity_store, source)
    with patch("job_catalog.service.fetch_snapshot", return_value=validate_batch([])):
        service.ingest_greenhouse(source)


def test_global_lock_blocks_other_sources(identity_store: IdentityStore) -> None:
    first, second = _source(identity_store), _source(identity_store)
    entered, finish = Event(), Event()

    def wait_for_finish(*args: object) -> object:
        entered.set()
        assert finish.wait(10)
        return validate_batch([])

    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=wait_for_finish),
        ThreadPoolExecutor(max_workers=1) as pool,
    ):
        future = pool.submit(CatalogService(identity_store.sessions).ingest_greenhouse, first)
        try:
            assert entered.wait(10)
            with pytest.raises(repository.CatalogConflict):
                CatalogService(identity_store.sessions).ingest_greenhouse(second)
        finally:
            finish.set()
        future.result(timeout=10)


def test_lost_lock_connection_never_reconciles(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(source, [_job()])

    def terminate_lock_connection(*args: object) -> object:
        with identity_store.sessions.begin() as session:
            pid = session.scalar(
                text(
                    "SELECT l.pid FROM pg_locks l JOIN pg_stat_activity a ON a.pid = l.pid "
                    "WHERE l.locktype = 'advisory' AND l.granted AND l.objsubid = 2 "
                    "AND l.classid::bigint = 1295201075 AND l.objid::bigint = 0 "
                    "AND a.datname = current_database() AND l.pid <> pg_backend_pid()"
                )
            )
            assert isinstance(pid, int)
            assert session.scalar(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
        return validate_batch([])

    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=terminate_lock_connection),
        pytest.raises((SQLAlchemyError, repository.CatalogConflict)),
    ):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("active", 0)


def test_source_revoked_during_fetch_never_reconciles(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(source, [_job()])

    def revoke(*args: object) -> object:
        with identity_store.sessions.begin() as session:
            row = session.get(JobSource, source)
            assert row is not None
            row.enabled = False
            row.permission_status = "revoked"
        return validate_batch([])

    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=revoke),
        pytest.raises(repository.SourceNotPermitted),
    ):
        service.ingest_greenhouse(source)
    assert _observation(identity_store) == ("active", 0)


def test_write_failure_rolls_back_whole_snapshot(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    service = CatalogService(identity_store.sessions)
    service.ingest_fixture(source, [_job()])
    original = repository.upsert_job

    def fail_second(session: object, source_id: object, item: object, now: object) -> None:
        if item == _job("post-2"):
            raise RuntimeError("synthetic write failure")
        original(session, source_id, item, now)  # type: ignore[arg-type]

    with (
        patch(
            "job_catalog.service.fetch_snapshot",
            return_value=validate_batch([_job(), _job("post-2")]),
        ),
        patch.object(repository, "upsert_job", side_effect=fail_second),
        pytest.raises(RuntimeError),
    ):
        service.ingest_greenhouse(source)
    with identity_store.sessions() as session:
        rows = session.scalars(select(JobSourceObservation)).all()
        assert len(rows) == 1
        assert rows[0].status == "active"
        assert rows[0].consecutive_misses == 0


def test_no_database_transaction_is_open_during_fetch(identity_store: IdentityStore) -> None:
    source = _source(identity_store)

    def inspect_lock(*args: object) -> object:
        with identity_store.sessions() as session:
            state = session.scalar(
                text(
                    "SELECT a.state FROM pg_locks l JOIN pg_stat_activity a ON a.pid = l.pid "
                    "WHERE l.locktype = 'advisory' AND l.granted AND l.objsubid = 2 "
                    "AND l.classid::bigint = 1295201075 AND l.objid::bigint = 0 "
                    "AND a.datname = current_database() AND l.pid <> pg_backend_pid()"
                )
            )
            assert state == "idle"
        return validate_batch([])

    with patch("job_catalog.service.fetch_snapshot", side_effect=inspect_lock):
        CatalogService(identity_store.sessions).ingest_greenhouse(source)


def test_fixture_writer_waits_for_live_source_lock(identity_store: IdentityStore) -> None:
    source = _source(identity_store)
    entered, finish = Event(), Event()

    def wait_for_finish(*args: object) -> object:
        entered.set()
        assert finish.wait(10)
        return validate_batch([])

    with (
        patch("job_catalog.service.fetch_snapshot", side_effect=wait_for_finish),
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        live = pool.submit(CatalogService(identity_store.sessions).ingest_greenhouse, source)
        try:
            assert entered.wait(10)
            fixture = pool.submit(
                CatalogService(identity_store.sessions).ingest_fixture, source, [_job()]
            )
            with pytest.raises(TimeoutError):
                fixture.result(timeout=0.2)
        finally:
            finish.set()
        live.result(timeout=10)
        fixture.result(timeout=10)
    assert _observation(identity_store) == ("active", 0)
