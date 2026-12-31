import base64
import binascii
import hashlib
import hmac
from uuid import UUID

_PREFIX = b"job-match-cursor-v1:"


class InvalidCursor(ValueError):
    pass


def encode_cursor(run_id: UUID, rank: int, key: bytes) -> str:
    if not 1 <= rank <= 500:
        raise ValueError("invalid cursor rank")
    payload = run_id.bytes + rank.to_bytes(2, "big")
    mac = hmac.new(key, _PREFIX + payload, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(payload + mac).decode("ascii").rstrip("=")


def decode_cursor(cursor: str, run_id: UUID, key: bytes) -> int:
    if len(cursor) != 67 or not cursor.isascii():
        raise InvalidCursor
    try:
        raw = base64.b64decode(cursor + "=", altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as error:
        raise InvalidCursor from error
    if len(raw) != 50:
        raise InvalidCursor
    payload, signature = raw[:18], raw[18:]
    expected = hmac.new(key, _PREFIX + payload, hashlib.sha256).digest()
    rank = int.from_bytes(payload[16:], "big")
    if (
        not hmac.compare_digest(signature, expected)
        or payload[:16] != run_id.bytes
        or not 1 <= rank <= 500
        or encode_cursor(run_id, rank, key) != cursor
    ):
        raise InvalidCursor
    return rank
