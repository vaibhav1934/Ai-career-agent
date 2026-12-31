from uuid import UUID

from resume_generation.domain import (
    SCHEMA_VERSION,
    TEMPLATE_VERSION,
    ProfileSnapshot,
    Resume,
    Selection,
    Span,
    content_bytes,
    digest,
    validate_selection,
)


def verify(
    snapshot: ProfileSnapshot, selection: Selection, resume: Resume, *, owner_user_id: UUID
) -> None:
    facts = validate_selection(snapshot, selection, owner_user_id)
    content = resume.content
    if (
        content.schema_version != SCHEMA_VERSION
        or content.template_version != TEMPLATE_VERSION
        or content.snapshot_fingerprint != selection.snapshot_fingerprint
        or content.selection != selection
        or not isinstance(content.spans, tuple)
        or digest(content_bytes(content)) != resume.content_hash
    ):
        raise ValueError("invalid resume")
    expected: list[tuple[str, str, UUID | None, str | None, tuple[UUID, ...]]] = []
    if selection.identity_fields:
        expected.append(("template", "Profile\n", None, None, ()))
    for identity_field in selection.identity_fields:
        value = getattr(snapshot.identity, identity_field)
        if not isinstance(value, str):
            raise TypeError("invalid identity field")
        expected.extend(
            [
                ("profile_identity_field", value, None, identity_field, ()),
                ("template", "\n", None, None, ()),
            ]
        )
    if selection.facts:
        expected.append(("template", "Facts\n", None, None, ()))
    for item in selection.facts:
        fact = facts[item.fact_id]
        for field in item.fields:
            value = getattr(fact, field)
            if not isinstance(value, str):
                raise TypeError("invalid fact field")
            expected.extend(
                [
                    ("fact", value, fact.id, field, tuple(sorted(fact.evidence_ids, key=str))),
                    ("template", "\n", None, None, ()),
                ]
            )
    if len(expected) != len(content.spans):
        raise ValueError("invalid span coverage")
    position = 0
    for span, (kind, text, fact_id, source_field, evidence) in zip(
        content.spans, expected, strict=True
    ):
        if not isinstance(span, Span):
            raise TypeError("invalid span")
        source_start = None if kind == "template" else 0
        source_end = None if kind == "template" else len(text)
        if (
            span.kind != kind
            or type(span.start) is not int
            or type(span.end) is not int
            or span.start != position
            or span.end != position + len(text)
            or span.text != text
            or span.fact_id != fact_id
            or span.field != source_field
            or span.source_start != source_start
            or span.source_end != source_end
            or (
                kind != "template"
                and (type(span.source_start) is not int or type(span.source_end) is not int)
            )
            or span.evidence_ids != evidence
            or content.text[span.start : span.end] != text
        ):
            raise ValueError("invalid span")
        position = span.end
    if position != len(content.text):
        raise ValueError("invalid span coverage")
