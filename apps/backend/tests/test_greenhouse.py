import gzip
import json
import ssl
import subprocess
import sys
import uuid
from collections.abc import Iterable
from threading import Event
from time import monotonic
from typing import Any
from unittest.mock import MagicMock, patch

import httpcore2
import pytest
from core import resolver
from job_catalog import cli, egress, greenhouse
from job_catalog.egress import EgressFailure, IngestionTimeout
from psycopg import OperationalError


class FakeStream(httpcore2.NetworkStream):
    def __init__(self, response: bytes) -> None:
        self.response = response
        self.sent = b""
        self.hostname: str | None = None
        self.verified = False
        self.read_timeout: float | None = None
        self.tls_timeout: float | None = None

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        self.read_timeout = timeout
        result, self.response = self.response[:max_bytes], self.response[max_bytes:]
        return result

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        self.sent += buffer

    def close(self) -> None:
        pass

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore2.NetworkStream:
        self.hostname = server_hostname
        self.tls_timeout = timeout
        self.verified = ssl_context.check_hostname and ssl_context.verify_mode == ssl.CERT_REQUIRED
        return self

    def get_extra_info(self, info: str) -> Any:
        return None


class FakeBackend(httpcore2.NetworkBackend):
    def __init__(self, response: bytes) -> None:
        self.stream = FakeStream(response)
        self.hosts: list[str] = []
        self.connect_timeout: float | None = None

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[egress.SocketOption] | None = None,
    ) -> httpcore2.NetworkStream:
        self.hosts.append(host)
        self.connect_timeout = timeout
        return self.stream


def _record(post_id: int = 1) -> dict[str, object]:
    return {
        "id": post_id,
        "title": "Synthetic engineer",
        "location": {"name": "Remote"},
        "content": "&lt;p&gt;First&lt;/p&gt;&lt;script&gt;bad&lt;/script&gt;"
        "&lt;style&gt;bad&lt;/style&gt;&lt;noscript&gt;bad&lt;/noscript&gt;"
        "&lt;ul&gt;&lt;li&gt;Second&lt;/li&gt;&lt;/ul&gt;",
        "absolute_url": "https://example.test/jobs/1",
        "updated_at": "2026-01-01T00:00:00Z",
    }


def _payload(records: list[dict[str, object]]) -> bytes:
    return json.dumps({"jobs": records, "meta": {"total": len(records)}}).encode()


def _response(status: int, body: bytes = b"{}") -> bytes:
    return (
        f"HTTP/1.1 {status} Test\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    ).encode() + body


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",  # noqa: S104 - synthetic address validation only
        "::1",
        "fc00::1",
        "fe80::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "::ffff:8.8.8.8",
    ],
)
def test_unsafe_addresses_are_rejected(address: str) -> None:
    assert not egress._public_address(address)


def test_connection_revalidates_all_dns_answers() -> None:
    fake = FakeBackend(_response(200))
    backend = egress.ValidatedBackend(monotonic() + 10, fake)
    with patch.object(egress, "_resolve_in_child", return_value=[["8.8.8.8"]]):
        backend.connect_tcp(egress.HOST, 443)
    with (
        patch.object(egress, "_resolve_in_child", return_value=[["8.8.8.8", "127.0.0.1"]]),
        pytest.raises(EgressFailure),
    ):
        backend.connect_tcp(egress.HOST, 443)
    assert fake.hosts == ["8.8.8.8"]
    with pytest.raises(EgressFailure):
        backend.connect_tcp("other.example", 443)


@pytest.mark.parametrize("status", [300, 301, 302, 303, 307, 308, 403, 429, 500, 503])
def test_status_stops_after_one_connection(status: int, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeBackend(_response(status))
    transport = egress.ValidatedTransport
    monkeypatch.setattr(egress, "_resolve_in_child", lambda *args: [["8.8.8.8"]])
    monkeypatch.setattr(egress, "ValidatedTransport", lambda deadline: transport(deadline, fake))
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    with pytest.raises(EgressFailure):
        egress.fetch_board("synthetic", monotonic() + 10)
    assert fake.hosts == ["8.8.8.8"]
    assert fake.stream.hostname == egress.HOST
    assert fake.stream.verified
    assert b"host: boards-api.greenhouse.io" in fake.stream.sent.lower()
    assert b"/v1/boards/synthetic/jobs?content=true" in fake.stream.sent


def test_body_limits_and_gzip_bombs() -> None:
    deadline = monotonic() + 20
    exact = b"x" * egress.COMPRESSED_LIMIT
    assert len(egress._bounded_body([exact], "identity", deadline)) == egress.COMPRESSED_LIMIT
    with pytest.raises(EgressFailure):
        egress._bounded_body([exact, b"x"], "identity", deadline)
    exact_plain = b"x" * egress.DECOMPRESSED_LIMIT
    assert egress._bounded_body([gzip.compress(exact_plain)], "gzip", deadline) == exact_plain
    with pytest.raises(EgressFailure):
        egress._bounded_body([gzip.compress(exact_plain + b"x")], "gzip", deadline)

    def bomb_chunks() -> Iterable[bytes]:
        yield gzip.compress(exact_plain + b"x")
        raise AssertionError("decompression did not stop at limit")

    with pytest.raises(EgressFailure):
        egress._bounded_body(bomb_chunks(), "gzip", deadline)
    with pytest.raises(EgressFailure):
        egress._bounded_body([gzip.compress(b"test")[:-1]], "gzip", deadline)
    with pytest.raises(EgressFailure):
        egress._bounded_body([b"x"], "br", deadline)


def test_normalization_and_worker_are_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    item = _record()
    item["absolute_url"] = "http://example.test/bad"
    monkeypatch.setattr(greenhouse, "fetch_board", lambda token, deadline: _payload([item]))
    result = greenhouse.fetch_snapshot("synthetic", "Synthetic", monotonic() + 10)
    assert result.jobs[0].description == "First\n- Second"
    assert result.jobs[0].source_url is None
    assert result.rejected_url_count == 1
    with pytest.raises(EgressFailure):
        egress.fetch_board("../bad", monotonic() + 10)


def test_incomplete_duplicate_and_malformed_responses() -> None:
    deadline = monotonic() + 10
    bad = [
        b"{",
        b'{"jobs":[],"meta":{"total":0},"meta":{"total":0}}',
        b'{"jobs":[],"meta":{"total":1}}',
        _payload([_record(), _record()]),
        _payload([_record(index) for index in range(1, 1002)]),
    ]
    for payload in bad:
        with pytest.raises(EgressFailure):
            greenhouse.normalize_response(payload, "Synthetic", deadline)
    assert (
        len(
            greenhouse.normalize_response(
                _payload([_record(index) for index in range(1, 1001)]),
                "Synthetic",
                monotonic() + 20,
            ).jobs
        )
        == 1000
    )


def test_html_preserves_inline_words_and_paragraphs() -> None:
    record = _record()
    record["content"] = (
        "&lt;p&gt;Senior &lt;strong&gt;Software&lt;/strong&gt; Engineer&lt;/p&gt;"
        "&lt;ul&gt;&lt;li&gt;&lt;p&gt;Build &lt;b&gt;systems&lt;/b&gt;&lt;/p&gt;&lt;/li&gt;&lt;/ul&gt;"
        "&lt;!-- hidden --&gt;"
    )
    result = greenhouse.normalize_response(_payload([record]), "Synthetic", monotonic() + 10)
    assert result.jobs[0].description == "Senior Software Engineer\n- Build systems"


def test_invalid_target_and_expired_deadline_do_not_connect() -> None:
    fake = FakeBackend(_response(200))
    backend = egress.ValidatedBackend(monotonic() - 1, fake)
    with pytest.raises(EgressFailure):
        backend.connect_tcp(egress.HOST, 443)
    assert fake.hosts == []
    with pytest.raises(EgressFailure):
        egress.fetch_board("token?redirect=evil", monotonic() + 10)


def test_connection_and_total_timeout_budgets(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeBackend(_response(200))
    clock = [100.0]
    monkeypatch.setattr(egress, "monotonic", lambda: clock[0])

    def resolve(names: list[str], port: int, deadline: float) -> list[list[str]]:
        assert names == [egress.HOST]
        assert port == 443
        assert deadline == 103.0
        clock[0] = 101.0
        return [["8.8.8.8"]]

    monkeypatch.setattr(egress, "_resolve_in_child", resolve)
    stream = egress.ValidatedBackend(120.0, fake).connect_tcp(egress.HOST, 443, timeout=3.0)
    assert fake.connect_timeout == 2.0
    clock[0] = 102.0
    tls = stream.start_tls(ssl.create_default_context(), server_hostname=egress.HOST, timeout=3.0)
    assert fake.stream.tls_timeout == 1.0
    tls.read(1, timeout=5.0)
    assert fake.stream.read_timeout == 5.0
    clock[0] = 119.5
    tls.read(1, timeout=5.0)
    assert fake.stream.read_timeout == 0.5
    clock[0] = 120.0
    with pytest.raises(EgressFailure):
        tls.read(1, timeout=5.0)


def test_cli_failure_is_structured_and_redacted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["cli", str(uuid.uuid4())])
    with (
        patch.object(cli, "get_settings"),
        patch.object(cli, "create_database_engine") as engine,
        patch.object(cli, "session_factory"),
        patch.object(cli, "CatalogService") as service,
    ):
        service.return_value.ingest_greenhouse.side_effect = EgressFailure(
            "sensitive provider text"
        )
        assert cli.main() == 1
    result = capsys.readouterr()
    assert result.out == ""
    assert json.loads(result.err)["status"] == "manual_fallback"
    assert "sensitive provider text" not in result.err
    engine.return_value.dispose.assert_called_once()


def test_normalization_expired_before_spawn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(greenhouse, "fetch_board", lambda *args: _payload([]))
    with (
        patch("core.subprocess_deadline.subprocess.Popen") as popen,
        pytest.raises(IngestionTimeout),
    ):
        greenhouse.fetch_snapshot("synthetic", "Synthetic", monotonic() - 1)
    popen.assert_not_called()


@pytest.mark.parametrize("target", ["normalizer", "resolver"])
@pytest.mark.parametrize("stall_startup", [False, True])
def test_subprocess_timeout_cleanup_is_bounded(
    target: str, stall_startup: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(greenhouse, "fetch_board", lambda *args: _payload([]))
    spawned, release, killed, reaped = Event(), Event(), Event(), Event()
    child = MagicMock()
    child.stdin, child.stdout, child.stderr = MagicMock(), MagicMock(), MagicMock()
    child.kill.side_effect = killed.set

    def wait(*args: object, **kwargs: object) -> None:
        reaped.set()
        raise subprocess.TimeoutExpired("synthetic", 0.25)

    child.wait.side_effect = wait

    def communicate(*args: object, **kwargs: object) -> tuple[str, str]:
        spawned.set()
        assert release.wait(5)
        raise subprocess.TimeoutExpired("synthetic", 0.1)

    child.communicate.side_effect = communicate

    def popen(*args: object, **kwargs: object) -> MagicMock:
        if stall_startup:
            spawned.set()
            assert release.wait(5)
        return child

    try:
        with patch("core.subprocess_deadline.subprocess.Popen", side_effect=popen):
            start = monotonic()
            if target == "normalizer":
                with pytest.raises(IngestionTimeout):
                    greenhouse.fetch_snapshot("synthetic", "Synthetic", start + 0.15)
            else:
                with pytest.raises(OperationalError, match="resolution deadline exceeded"):
                    resolver._resolve_in_child(["synthetic.invalid"], 443, start + 0.15)
            assert monotonic() - start < 1
            assert spawned.is_set()
            release.set()
            assert killed.wait(2)
            assert reaped.wait(2)
            child.wait.assert_called_once_with(timeout=0.25)
            for pipe in (child.stdin, child.stdout, child.stderr):
                for _ in range(100):
                    if pipe.close.called:
                        break
                    Event().wait(0.01)
                pipe.close.assert_called_once_with()
    finally:
        release.set()


def test_blocked_pipe_close_and_reaping_do_not_block_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(greenhouse, "fetch_board", lambda *args: _payload([]))
    release, killed, closing, waiting = Event(), Event(), Event(), Event()
    child = MagicMock()
    child.stdin, child.stdout, child.stderr = MagicMock(), MagicMock(), None
    child.kill.side_effect = killed.set

    def blocked_close() -> None:
        closing.set()
        release.wait(5)

    def blocked_wait(*args: object, **kwargs: object) -> None:
        waiting.set()
        release.wait(5)
        raise subprocess.TimeoutExpired("synthetic", 0.25)

    child.stdin.close.side_effect = blocked_close
    child.wait.side_effect = blocked_wait
    child.communicate.side_effect = lambda **kwargs: release.wait(5)
    try:
        with patch("core.subprocess_deadline.subprocess.Popen", return_value=child):
            start = monotonic()
            with pytest.raises(IngestionTimeout):
                greenhouse.fetch_snapshot("synthetic", "Synthetic", start + 0.15)
            assert monotonic() - start < 1
            assert killed.wait(2)
            assert closing.wait(2)
            assert waiting.wait(2)
    finally:
        release.set()
