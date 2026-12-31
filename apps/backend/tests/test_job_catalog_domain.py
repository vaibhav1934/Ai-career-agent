import json
from dataclasses import asdict, replace
from datetime import datetime
from urllib.parse import urlunsplit

import pytest
from job_catalog.domain import FixtureJob, _validate_description_bytes, validate_batch


def job(**changes: object) -> FixtureJob:
    values: dict[str, object] = {
        "external_id": "synthetic-1",
        "title": "Engineer",
        "organization": "Synthetic",
    }
    values.update(changes)
    return FixtureJob(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("field", "limit"),
    [("external_id", 128), ("title", 200), ("organization", 200), ("location", 200)],
)
def test_text_limits(field: str, limit: int) -> None:
    assert validate_batch([job(**{field: "x" * limit})]).jobs
    with pytest.raises(ValueError):
        validate_batch([job(**{field: "x" * (limit + 1)})])


def test_description_limits_and_controls() -> None:
    assert validate_batch([job(description="😀" * 16000)]).jobs
    assert validate_batch([job(description="a\n\tb")]).jobs
    with pytest.raises(ValueError):
        validate_batch([job(description="a" * 16001)])
    for bad in ("\x00", "\r", "\x7f", "\ud800"):
        with pytest.raises(ValueError):
            validate_batch([job(description="a" + bad)])


def test_description_byte_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    _validate_description_bytes("😀" * 16384)
    with pytest.raises(ValueError):
        _validate_description_bytes("😀" * 16384 + "x")
    monkeypatch.setattr("job_catalog.domain.MAX_DESCRIPTION_BYTES", 8)
    assert validate_batch([job(description="😀😀")]).jobs
    with pytest.raises(ValueError):
        validate_batch([job(description="😀😀a")])


def test_urls_are_preserved_or_counted_as_rejected() -> None:
    userinfo_url = urlunsplit(("https", "synthetic@example.test", "", "", ""))
    valid = "https://example.test/" + "x" * (2048 - len("https://example.test/"))
    assert validate_batch([job(source_url=valid)]).jobs[0].source_url == valid
    for bad in (
        valid + "x",
        "http://example.test",
        "https:///path",
        userinfo_url,
        "https://example.test:0",
        "https://example.test:99999",
        "https://example.test\\path",
        "https://example.test/has space",
        "https://example.test/\x00",
    ):
        result = validate_batch([job(source_url=bad)])
        assert result.rejected_url_count == 1
        assert result.jobs[0].source_url is None


def test_duplicate_ids_naive_timestamp_and_batch_count() -> None:
    with pytest.raises(ValueError):
        validate_batch([job(), job()])
    with pytest.raises(ValueError):
        validate_batch([job(source_updated_at=datetime(2026, 1, 1))])
    jobs = [job(external_id=str(index)) for index in range(1001)]
    assert len(validate_batch(jobs[:1000]).jobs) == 1000
    with pytest.raises(ValueError):
        validate_batch(jobs)


def _encoded_size(jobs: list[FixtureJob]) -> int:
    return len(
        json.dumps(
            [asdict(item) for item in jobs], ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    )


def test_batch_utf8_byte_limit() -> None:
    jobs = [job(external_id=str(index), description="x" * 12000) for index in range(400)]
    remaining = 5 * 1024 * 1024 - _encoded_size(jobs)
    assert remaining >= 0
    for index in range(len(jobs)):
        amount = min(remaining, 4000)
        jobs[index] = replace(jobs[index], description="x" * (12000 + amount))
        remaining -= amount
        if not remaining:
            break
    assert remaining == 0
    assert _encoded_size(jobs) == 5 * 1024 * 1024
    assert len(validate_batch(jobs).jobs) == 400
    jobs[-1] = replace(jobs[-1], title="Engineerr")
    with pytest.raises(ValueError):
        validate_batch(jobs)
