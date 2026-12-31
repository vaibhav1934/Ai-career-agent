import json
import unicodedata
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, TypeAdapter, ValidationError

MAX_BATCH_SIZE = 1000
MAX_BATCH_BYTES = 5 * 1024 * 1024
MAX_DESCRIPTION_BYTES = 64 * 1024
_url_adapter = TypeAdapter(AnyHttpUrl)


@dataclass(frozen=True)
class FixtureJob:
    external_id: str
    title: str
    organization: str
    location: str | None = None
    description: str | None = None
    source_url: str | None = None
    source_updated_at: datetime | None = None


@dataclass(frozen=True)
class ValidatedBatch:
    jobs: tuple[FixtureJob, ...]
    rejected_url_count: int


def _validate_text(value: str, limit: int, *, multiline: bool = False) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("invalid job field")
    for character in value:
        if unicodedata.category(character) in ("Cc", "Cs") and not (
            multiline and character in "\n\t"
        ):
            raise ValueError("invalid job field")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("invalid Unicode") from error


def _safe_url(value: str) -> bool:
    if (
        len(value) > 2048
        or not value.startswith("https://")
        or "\\" in value
        or any(c.isspace() or unicodedata.category(c).startswith("C") for c in value)
    ):
        return False
    try:
        parsed = urlsplit(value)
        if not parsed.hostname or parsed.username is not None or parsed.password is not None:
            return False
        if parsed.port == 0:
            return False
        _url_adapter.validate_python(value)
    except (ValueError, ValidationError):
        return False
    return True


def _validate_description_bytes(value: str) -> None:
    if len(value.encode("utf-8")) > MAX_DESCRIPTION_BYTES:
        raise ValueError("description too large")


def validate_batch(jobs: list[FixtureJob]) -> ValidatedBatch:
    if len(jobs) > MAX_BATCH_SIZE:
        raise ValueError("too many jobs")
    try:
        payload = [
            {
                **asdict(job),
                "source_updated_at": (
                    job.source_updated_at.isoformat() if job.source_updated_at is not None else None
                ),
            }
            for job in jobs
        ]
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (UnicodeEncodeError, TypeError, AttributeError) as error:
        raise ValueError("invalid batch") from error
    if len(encoded) > MAX_BATCH_BYTES:
        raise ValueError("batch too large")
    ids: set[str] = set()
    validated: list[FixtureJob] = []
    rejected = 0
    for job in jobs:
        _validate_text(job.external_id, 128)
        _validate_text(job.title, 200)
        _validate_text(job.organization, 200)
        if job.location is not None:
            _validate_text(job.location, 200)
        if job.description is not None:
            _validate_text(job.description, 16000, multiline=True)
            _validate_description_bytes(job.description)
        if job.source_updated_at is not None and (
            job.source_updated_at.tzinfo is None or job.source_updated_at.utcoffset() is None
        ):
            raise ValueError("source timestamp must be timezone aware")
        if job.external_id in ids:
            raise ValueError("duplicate external identifier")
        ids.add(job.external_id)
        if job.source_url is not None:
            if not isinstance(job.source_url, str):
                raise ValueError("invalid URL type")
            if not _safe_url(job.source_url):
                rejected += 1
                job = replace(job, source_url=None)
        validated.append(job)
    return ValidatedBatch(tuple(sorted(validated, key=lambda job: job.external_id)), rejected)
