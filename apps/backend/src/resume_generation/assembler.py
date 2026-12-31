from uuid import UUID

from resume_generation.domain import (
    SCHEMA_VERSION,
    TEMPLATE_VERSION,
    ProfileSnapshot,
    Resume,
    ResumeContent,
    Selection,
    Span,
    content_bytes,
    digest,
    validate_selection,
)


def assemble(snapshot: ProfileSnapshot, selection: Selection, *, owner_user_id: UUID) -> Resume:
    facts = validate_selection(snapshot, selection, owner_user_id)
    spans: list[Span] = []
    position = 0

    def append(
        kind: str,
        text: str,
        fact_id: UUID | None = None,
        field: str | None = None,
        evidence_ids: tuple[UUID, ...] = (),
    ) -> None:
        nonlocal position
        if kind == "template":
            span = Span("template", position, position + len(text), text)
        elif kind == "fact":
            span = Span(
                "fact",
                position,
                position + len(text),
                text,
                fact_id,
                field,
                0,
                len(text),
                evidence_ids,
            )
        else:
            span = Span(
                "profile_identity_field",
                position,
                position + len(text),
                text,
                field=field,
                source_start=0,
                source_end=len(text),
            )
        spans.append(span)
        position += len(text)

    if selection.identity_fields:
        append("template", "Profile\n")
    for identity_field in selection.identity_fields:
        value = getattr(snapshot.identity, identity_field)
        if not isinstance(value, str):
            raise TypeError("selected identity field unavailable")
        append("profile_identity_field", value, field=identity_field)
        append("template", "\n")
    if selection.facts:
        append("template", "Facts\n")
    for item in selection.facts:
        fact = facts[item.fact_id]
        for field in item.fields:
            value = getattr(fact, field)
            if not isinstance(value, str):
                raise TypeError("selected fact field unavailable")
            append("fact", value, fact.id, field, tuple(sorted(fact.evidence_ids, key=str)))
            append("template", "\n")
    content = ResumeContent(
        SCHEMA_VERSION,
        TEMPLATE_VERSION,
        selection.snapshot_fingerprint,
        selection,
        "".join(span.text for span in spans),
        tuple(spans),
    )
    return Resume(content, digest(content_bytes(content)))
