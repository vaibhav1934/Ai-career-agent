import unicodedata
from dataclasses import dataclass
from typing import Literal

from job_matching.domain import RequirementPriority

MAX_SCAN_CHARS = 16_000
MAX_SCAN_LINES = 512
MAX_REQUIREMENTS = 100
UncertaintyReason = Literal[
    "none", "invalid_text", "markup", "scan_limit", "line_limit", "requirement_limit"
]


@dataclass(frozen=True, slots=True)
class SkillTerm:
    code: str
    aliases: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExtractedRequirement:
    term_code: str
    priority: RequirementPriority
    uncertain: bool = False


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    requirements: tuple[ExtractedRequirement, ...]
    uncertainty_reason: UncertaintyReason


SKILL_VOCABULARY: tuple[SkillTerm, ...] = (
    SkillTerm("aws", ("amazon web services", "aws")),
    SkillTerm("azure", ("azure",)),
    SkillTerm("docker", ("docker",)),
    SkillTerm("fastapi", ("fastapi",)),
    SkillTerm("git", ("git",)),
    SkillTerm("javascript", ("javascript",)),
    SkillTerm("kubernetes", ("kubernetes", "k8s")),
    SkillTerm("postgresql", ("postgresql", "postgres")),
    SkillTerm("python", ("python",)),
    SkillTerm("react", ("react.js", "react")),
    SkillTerm("sql", ("sql",)),
    SkillTerm("typescript", ("typescript",)),
)

_MANDATORY_HEADINGS = frozenset(
    {
        "requirements",
        "required qualifications",
        "minimum qualifications",
        "basic qualifications",
        "must have",
        "what you'll need",
        "what you will need",
    }
)
_PREFERRED_HEADINGS = frozenset(
    {
        "preferred qualifications",
        "preferred skills",
        "nice to have",
        "bonus",
    }
)
_AMBIGUITY_MARKERS = (
    "may",
    "might",
    "could",
    "possibly",
    "preferably",
    "or equivalent",
    "and/or",
    "or",
    "either",
    "never",
    "without",
    "unnecessary",
    "unneeded",
    "isn't",
    "isn’t",
    "aren't",
    "aren’t",
    "doesn't",
    "doesn’t",
    "don't",
    "don’t",
    "not required",
    "isn't required",
    "isn’t required",
    "aren't required",
    "aren’t required",
    "not mandatory",
    "not essential",
    "not a requirement",
    "no requirement",
    "not necessary",
    "isn't necessary",
    "isn’t necessary",
    "not necessarily",
    "not compulsory",
    "not obligatory",
    "doesn't require",
    "doesn’t require",
    "does not require",
    "don't require",
    "don’t require",
    "do not require",
    "don't need",
    "don’t need",
    "need not",
    "no need",
    "optional",
)


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _uncertain(reason: UncertaintyReason) -> ExtractionResult:
    return ExtractionResult(
        requirements=(ExtractedRequirement("unrecognized", "unknown", True),),
        uncertainty_reason=reason,
    )


def _word_character(character: str) -> bool:
    return character.isalnum() or character == "_"


def _contains_phrase(text: str, phrase: str) -> bool:
    start = text.find(phrase)
    while start >= 0:
        end = start + len(phrase)
        left_boundary = start == 0 or not _word_character(text[start - 1])
        right_boundary = end == len(text) or not _word_character(text[end])
        if left_boundary and right_boundary:
            return True
        start = text.find(phrase, start + 1)
    return False


def _contains_negation(text: str, word: str, affirmative: str) -> bool:
    start = text.find(word)
    while start >= 0:
        end = start + len(word)
        if (start == 0 or not _word_character(text[start - 1])) and (
            end == len(text) or not _word_character(text[end])
        ):
            affirmative_end = start + len(affirmative)
            if not text.startswith(affirmative, start) or (
                affirmative_end < len(text) and _word_character(text[affirmative_end])
            ):
                return True
        start = text.find(word, start + 1)
    return False


def _heading(line: str) -> RequirementPriority | None:
    normalized = _normalize(line.strip())
    while normalized.startswith("#"):
        normalized = normalized[1:].lstrip()
    normalized = normalized.rstrip(":").strip()
    if normalized in _MANDATORY_HEADINGS:
        return "mandatory"
    if normalized in _PREFERRED_HEADINGS:
        return "preferred"
    return None


def _bullet_content(line: str) -> str | None:
    candidate = line.strip()
    for marker in ("- ", "* ", "• ", "– ", "— "):
        if candidate.startswith(marker):
            return candidate[len(marker) :].strip()
    index = 0
    while index < len(candidate) and candidate[index].isdigit():
        index += 1
    if index and index + 1 < len(candidate):
        if candidate[index] == "." and candidate[index + 1].isspace():
            return candidate[index + 2 :].strip()
        if candidate[index] == ")" and candidate[index + 1].isspace():
            return candidate[index + 2 :].strip()
    return None


def _matches_for_line(line: str) -> tuple[str, ...]:
    matches = {
        skill.code
        for skill in SKILL_VOCABULARY
        if any(_contains_phrase(line, _normalize(alias)) for alias in skill.aliases)
    }
    return tuple(sorted(matches))


def extract_requirements(text: str) -> ExtractionResult:
    if not isinstance(text, str):
        return _uncertain("invalid_text")
    if len(text) > MAX_SCAN_CHARS:
        return _uncertain("scan_limit")
    lines = text.splitlines()
    if len(lines) > MAX_SCAN_LINES:
        return _uncertain("line_limit")
    if "<" in text or ">" in text:
        return _uncertain("markup")
    if any(
        unicodedata.category(character).startswith("C") and character not in "\n\t"
        for character in text
    ):
        return _uncertain("invalid_text")

    priority: RequirementPriority = "unknown"
    found: dict[tuple[str, RequirementPriority], ExtractedRequirement] = {}
    for raw_line in lines:
        section_priority = _heading(raw_line)
        if section_priority is not None:
            priority = section_priority
            continue
        if raw_line.strip() and raw_line.strip().endswith(":"):
            priority = "unknown"
            continue
        if priority == "unknown":
            continue
        bullet = _bullet_content(raw_line)
        if bullet is None:
            continue
        normalized_bullet = _normalize(bullet)
        codes = _matches_for_line(normalized_bullet)
        if not codes:
            found[("unrecognized", priority)] = ExtractedRequirement("unrecognized", priority, True)
        else:
            uncertain = (
                any(_contains_phrase(normalized_bullet, marker) for marker in _AMBIGUITY_MARKERS)
                or _contains_negation(normalized_bullet, "no", "no less than")
                or _contains_negation(normalized_bullet, "not", "not only")
            )
            for code in codes:
                previous = found.get((code, priority))
                found[(code, priority)] = ExtractedRequirement(
                    code, priority, uncertain or (previous is not None and previous.uncertain)
                )
        if len(found) > MAX_REQUIREMENTS:
            return _uncertain("requirement_limit")

    requirements = tuple(
        sorted(
            found.values(),
            key=lambda item: (item.priority, item.term_code, item.uncertain),
        )
    )
    return ExtractionResult(requirements, "none")
