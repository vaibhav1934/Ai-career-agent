import html
import json
import os
import subprocess
import sys
import unicodedata
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from time import monotonic
from typing import Any

import httpx2
from bs4 import BeautifulSoup

from job_catalog.domain import MAX_BATCH_SIZE, FixtureJob, ValidatedBatch, validate_batch
from job_catalog.egress import DECOMPRESSED_LIMIT, EgressFailure, fetch_board


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError("invalid JSON constant")


def _plain_text(value: str) -> str | None:
    if len(value.encode("utf-8")) > DECOMPRESSED_LIMIT:
        raise ValueError("HTML too large")
    soup = BeautifulSoup(html.unescape(value), "html.parser")
    for element in soup(["script", "style", "noscript"]):
        element.decompose()
    for element in soup.find_all("br"):
        element.replace_with("\n")
    for element in soup.find_all(
        ["p", "div", "section", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "li"]
    ):
        if element.name != "p" or element.parent is None or element.parent.name != "li":
            element.insert_before("\n")
        if element.name == "li":
            element.insert(0, "- ")
        element.insert_after("\n")
    raw = soup.get_text()
    if any(
        unicodedata.category(character) in ("Cc", "Cs") and character not in "\n\t"
        for character in raw
    ):
        raise ValueError("invalid job field")
    text = "\n".join(line.strip() for line in raw.split("\n") if line.strip())
    return text or None


def normalize_response(payload: bytes, organization: str, deadline: float) -> ValidatedBatch:
    try:
        document = json.loads(
            payload, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant
        )
        if not isinstance(document, dict):
            raise TypeError("invalid response")
        records = document.get("jobs")
        meta = document.get("meta")
        if not isinstance(records, list) or not isinstance(meta, dict):
            raise TypeError("incomplete response")
        total = meta.get("total")
        if type(total) is not int or total != len(records) or total > MAX_BATCH_SIZE:
            raise ValueError("incomplete response")
        jobs: list[FixtureJob] = []
        for record in records:
            if monotonic() >= deadline:
                raise ValueError("ingestion deadline exceeded")
            if not isinstance(record, dict):
                raise TypeError("invalid record")
            post_id = record.get("id")
            if type(post_id) is not int or post_id <= 0:
                raise ValueError("invalid post identifier")
            title = record.get("title")
            content = record.get("content")
            location = record.get("location")
            timestamp = record.get("updated_at")
            url = record.get("absolute_url")
            if (
                not isinstance(title, str)
                or not isinstance(content, str)
                or not isinstance(location, dict)
                or not isinstance(timestamp, str)
                or (url is not None and not isinstance(url, str))
            ):
                raise ValueError("invalid record")
            location_name = location.get("name")
            if location_name is not None and not isinstance(location_name, str):
                raise ValueError("invalid location")
            jobs.append(
                FixtureJob(
                    external_id=str(post_id),
                    title=title,
                    organization=organization,
                    location=location_name,
                    description=_plain_text(content),
                    source_url=url,
                    source_updated_at=datetime.fromisoformat(timestamp),
                )
            )
        result = validate_batch(jobs)
        if monotonic() >= deadline:
            raise ValueError("ingestion deadline exceeded")
        return result
    except (ValueError, TypeError, UnicodeError, RecursionError) as error:
        raise EgressFailure("invalid provider response; use manual fallback") from error


def fetch_snapshot(token: str, organization: str, deadline: float) -> ValidatedBatch:
    try:
        payload = fetch_board(token, deadline)
        request = json.dumps(
            {"payload": payload.decode("utf-8"), "organization": organization, "deadline": deadline}
        )
    except (httpx2.HTTPError, UnicodeError) as error:
        raise EgressFailure("provider unavailable; use manual fallback") from error
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise EgressFailure("ingestion deadline exceeded")
    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PATH", "TEMP", "TMP", "HOME"}
    }
    worker = Path(__file__).with_name("_greenhouse_normalizer.py")
    try:
        process = subprocess.Popen(  # noqa: S603 - fixed Python executable and worker, input via stdin
            [sys.executable, "-I", str(worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            env=environment,
        )
        try:
            output, _ = process.communicate(request, timeout=max(0.0, deadline - monotonic()))
        except subprocess.TimeoutExpired as error:
            process.kill()
            process.communicate()
            raise EgressFailure("ingestion deadline exceeded") from error
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
    except OSError as error:
        raise EgressFailure("normalization unavailable") from error
    if process.returncode:
        raise EgressFailure("invalid provider response; use manual fallback")
    try:
        result = json.loads(output)
        jobs = [
            FixtureJob(
                **{
                    **item,
                    "source_updated_at": (
                        datetime.fromisoformat(item["source_updated_at"])
                        if item["source_updated_at"] is not None
                        else None
                    ),
                }
            )
            for item in result["jobs"]
        ]
        validated = validate_batch(jobs)
        rejected = result["rejected_url_count"]
        if type(rejected) is not int or rejected < 0:
            raise ValueError("invalid rejection count")
        if monotonic() >= deadline:
            raise ValueError("ingestion deadline exceeded")
        return ValidatedBatch(validated.jobs, rejected + validated.rejected_url_count)
    except (ValueError, KeyError, TypeError) as error:
        raise EgressFailure("normalization failed") from error


def serialize_batch(batch: ValidatedBatch) -> str:
    jobs = []
    for job in batch.jobs:
        item = asdict(job)
        item["source_updated_at"] = (
            job.source_updated_at.isoformat() if job.source_updated_at is not None else None
        )
        jobs.append(item)
    return json.dumps({"jobs": jobs, "rejected_url_count": batch.rejected_url_count})
