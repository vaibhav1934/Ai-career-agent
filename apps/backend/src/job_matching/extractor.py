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
    SkillTerm("cicd", ("ci/cd", "cicd")),
    SkillTerm("cpp", ("c++",)),
    SkillTerm("csharp", ("c#", "c sharp")),
    SkillTerm("docker", ("docker",)),
    SkillTerm("fastapi", ("fastapi",)),
    SkillTerm("gcp", ("gcp", "google cloud", "google cloud platform")),
    SkillTerm("git", ("git",)),
    SkillTerm("go", ("golang", "go lang")),
    SkillTerm("graphql", ("graphql",)),
    SkillTerm("java", ("java",)),
    SkillTerm("javascript", ("javascript",)),
    SkillTerm("kubernetes", ("kubernetes", "k8s")),
    SkillTerm("linux", ("linux",)),
    SkillTerm("mongodb", ("mongodb",)),
    SkillTerm("mysql", ("mysql",)),
    SkillTerm("nextjs", ("next.js", "nextjs")),
    SkillTerm("nodejs", ("node.js", "nodejs")),
    SkillTerm("postgresql", ("postgresql", "postgres")),
    SkillTerm("python", ("python", "python3")),
    SkillTerm("react", ("react.js", "react")),
    SkillTerm("redis", ("redis",)),
    SkillTerm("rest", ("rest api", "rest apis", "restful")),
    SkillTerm("rust", ("rust",)),
    SkillTerm("sql", ("sql",)),
    SkillTerm("terraform", ("terraform",)),
    SkillTerm("typescript", ("typescript",)),
)

_MANDATORY_HEADINGS = frozenset(
    {
        "requirements",
        "required qualifications",
        "required skills",
        "required experience",
        "minimum qualifications",
        "minimum requirements",
        "basic qualifications",
        "core qualifications",
        "core requirements",
        "essential qualifications",
        "essential requirements",
        "key qualifications",
        "qualifications",
        "job requirements",
        "role requirements",
        "technical requirements",
        "skills & qualifications",
        "skills and qualifications",
        "requirements & qualifications",
        "requirements and qualifications",
        "must have",
        "must-have",
        "must haves",
        "what you'll need",
        "what you will need",
        "what you'll bring",
        "what you will bring",
        "what you bring",
        "what we're looking for",
        "what we are looking for",
        "who you are",
        "you have",
        "your background",
        "your skills",
    }
)
_PREFERRED_HEADINGS = frozenset(
    {
        "preferred qualifications",
        "preferred skills",
        "preferred experience",
        "preferred requirements",
        "preferred",
        "desired qualifications",
        "desired skills",
        "additional qualifications",
        "nice to have",
        "nice-to-have",
        "nice to haves",
        "good to have",
        "bonus",
        "bonus points",
        "bonus qualifications",
        "bonus skills",
        "plus",
        "pluses",
        "a plus",
        "it's a plus",
        "it is a plus",
    }
)
_NEUTRAL_HEADINGS = frozenset(
    {
        "responsibilities",
        "key responsibilities",
        "role responsibilities",
        "what you'll do",
        "what you will do",
        "what you do",
        "in this role",
        "the role",
        "about the role",
        "about the job",
        "about the team",
        "about us",
        "about the company",
        "company overview",
        "who we are",
        "benefits",
        "benefits & perks",
        "benefits and perks",
        "perks",
        "compensation",
        "compensation & benefits",
        "compensation and benefits",
        "salary",
        "pay & benefits",
        "why join us",
        "equal opportunity",
        "equal opportunity employer",
        "eeo",
        "summary",
        "overview",
        "job description",
        "position overview",
        "day to day",
        "day-to-day",
        "your impact",
        "what you'll achieve",
        "how we work",
        "what we offer",
        "we offer",
        "what you'll get",
        "what you will get",
        "what's in it for you",
        "our benefits",
        "perks & benefits",
        "perks and benefits",
        "our tech stack",
        "our stack",
        "interview process",
        "our interview process",
        "hiring process",
        "our hiring process",
        "how to apply",
        "equal employment opportunity",
        "diversity and inclusion",
        "diversity & inclusion",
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


def _boundary_character(character: str, *, symbol_phrase: bool) -> bool:
    return _word_character(character) or (symbol_phrase and character in ("+", "#"))


def _contains_phrase(text: str, phrase: str) -> bool:
    symbol_phrase = "+" in phrase or "#" in phrase
    start = text.find(phrase)
    while start >= 0:
        end = start + len(phrase)
        left_boundary = start == 0 or not _boundary_character(
            text[start - 1], symbol_phrase=symbol_phrase
        )
        right_boundary = end == len(text) or not _boundary_character(
            text[end], symbol_phrase=symbol_phrase
        )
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


def _unwrap_emphasis(value: str) -> str:
    for marker in ("**", "__"):
        if len(value) > 4 and value.startswith(marker) and value.endswith(marker):
            return value[2:-2].strip()
    return value


def _heading(line: str) -> RequirementPriority | None:
    stripped = line.strip()
    if not stripped or _bullet_content(stripped) is not None:
        return None
    normalized = _normalize(stripped).replace("\u2019", "'")
    is_markdown_heading = normalized.startswith("#") and (
        len(normalized) == 1 or normalized[1] in ("#", " ")
    )
    while normalized.startswith("#"):
        normalized = normalized[1:].lstrip()
    # The colon can sit inside or outside the bold markers.
    normalized = _unwrap_emphasis(normalized)
    has_colon = normalized.endswith(":")
    normalized = _unwrap_emphasis(normalized.rstrip(":").strip())
    if normalized in _MANDATORY_HEADINGS:
        return "mandatory"
    if normalized in _PREFERRED_HEADINGS:
        return "preferred"
    if normalized in _NEUTRAL_HEADINGS or is_markdown_heading or has_colon:
        return "unknown"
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
