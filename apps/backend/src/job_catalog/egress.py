import ipaddress
import re
import ssl
import zlib
from collections.abc import Iterable
from time import monotonic
from typing import Any

import httpcore2
import httpx2
from core.resolver import _resolve_in_child
from psycopg import OperationalError

HOST = "boards-api.greenhouse.io"
COMPRESSED_LIMIT = 2 * 1024 * 1024
DECOMPRESSED_LIMIT = 5 * 1024 * 1024
SocketOption = (
    tuple[int, int, int] | tuple[int, int, bytes | bytearray] | tuple[int, int, None, int]
)
_BOARD_TOKEN = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")


class EgressFailure(Exception):
    """A safe, non-payload-bearing failure for manual fallback."""


class IngestionTimeout(EgressFailure):
    """The ingestion deadline expired."""


def _remaining(deadline: float, limit: float | None = None) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise EgressFailure("ingestion deadline exceeded")
    return min(remaining, limit) if limit is not None else remaining


def _public_address(value: str) -> bool:
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return False
    return bool(
        address.is_global
        and not address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_multicast
        and not address.is_reserved
        and not address.is_unspecified
    )


class _DeadlineStream(httpcore2.NetworkStream):
    def __init__(
        self,
        stream: httpcore2.NetworkStream,
        deadline: float,
        connect_deadline: float | None = None,
    ) -> None:
        self.stream = stream
        self.deadline = deadline
        self.connect_deadline = connect_deadline or deadline

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return self.stream.read(max_bytes, timeout=_remaining(self.deadline, timeout))

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        self.stream.write(buffer, timeout=_remaining(self.deadline, timeout))

    def close(self) -> None:
        self.stream.close()

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore2.NetworkStream:
        if server_hostname != HOST or not ssl_context.check_hostname:
            raise EgressFailure("invalid TLS configuration")
        return _DeadlineStream(
            self.stream.start_tls(
                ssl_context,
                server_hostname=server_hostname,
                timeout=_remaining(min(self.deadline, self.connect_deadline), timeout),
            ),
            self.deadline,
        )

    def get_extra_info(self, info: str) -> Any:
        return self.stream.get_extra_info(info)


class ValidatedBackend(httpcore2.NetworkBackend):
    def __init__(self, deadline: float, backend: httpcore2.NetworkBackend | None = None) -> None:
        self.deadline = deadline
        self.backend = backend or httpcore2.SyncBackend()

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[SocketOption] | None = None,
    ) -> httpcore2.NetworkStream:
        if host != HOST or port != 443 or local_address is not None:
            raise EgressFailure("invalid egress target")
        deadline = min(self.deadline, monotonic() + min(timeout or 3.0, 3.0))
        try:
            _remaining(deadline)
            answers = _resolve_in_child([HOST], 443, deadline)[0]
            if not answers or any(not _public_address(address) for address in answers):
                raise EgressFailure("unsafe DNS answer")
            stream = self.backend.connect_tcp(
                answers[0], port, timeout=_remaining(deadline), socket_options=socket_options
            )
        except (ValueError, OSError, OperationalError) as error:
            raise EgressFailure("DNS or connection failed") from error
        return _DeadlineStream(stream, self.deadline, deadline)


class ValidatedTransport(httpx2.HTTPTransport):
    def __init__(self, deadline: float, backend: httpcore2.NetworkBackend | None = None) -> None:
        super().__init__(trust_env=False, retries=0)
        self._pool.close()
        self._pool = httpcore2.ConnectionPool(
            ssl_context=httpx2.create_ssl_context(trust_env=False),
            max_connections=1,
            max_keepalive_connections=0,
            retries=0,
            network_backend=ValidatedBackend(deadline, backend),
        )


def _bounded_body(chunks: Iterable[bytes], encoding: str, deadline: float) -> bytes:
    if encoding not in ("", "identity", "gzip"):
        raise EgressFailure("unsupported content encoding")
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS) if encoding == "gzip" else None
    compressed = 0
    output = bytearray()
    try:
        for chunk in chunks:
            _remaining(deadline)
            compressed += len(chunk)
            if compressed > COMPRESSED_LIMIT:
                raise EgressFailure("response too large")
            if decoder is None:
                output.extend(chunk)
            else:
                output.extend(decoder.decompress(chunk, DECOMPRESSED_LIMIT - len(output) + 1))
                if decoder.unconsumed_tail or decoder.unused_data:
                    raise EgressFailure("invalid or oversized gzip response")
            if len(output) > DECOMPRESSED_LIMIT:
                raise EgressFailure("response too large")
        if decoder is not None and not decoder.eof:
            raise EgressFailure("incomplete gzip response")
    except zlib.error as error:
        raise EgressFailure("invalid gzip response") from error
    _remaining(deadline)
    return bytes(output)


def fetch_board(token: str, deadline: float) -> bytes:
    if not _BOARD_TOKEN.fullmatch(token):
        raise EgressFailure("invalid registered source")
    with (
        httpx2.Client(
            transport=ValidatedTransport(deadline),
            trust_env=False,
            follow_redirects=False,
            timeout=httpx2.Timeout(connect=3.0, read=5.0, write=3.0, pool=3.0),
            headers={"Accept-Encoding": "gzip, identity"},
        ) as client,
        client.stream(
            "GET", f"https://{HOST}/v1/boards/{token}/jobs", params={"content": "true"}
        ) as response,
    ):
        if response.status_code != 200:
            raise EgressFailure("provider unavailable; use manual fallback")
        return _bounded_body(
            response.iter_raw(), response.headers.get("content-encoding", "").lower(), deadline
        )
