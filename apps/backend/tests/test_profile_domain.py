import uuid
from datetime import UTC, datetime

import pytest
from candidate_profile.domain import CandidateConfirmedFact, confirmation_changes
from candidate_profile.service import ProfileService
from identity.service import IdentityStore
from job_matches.invalidation import MatchRunInvalidator


@pytest.mark.parametrize(
    ("current", "requested", "changed", "expected"),
    [
        ("unconfirmed", "candidate_confirmed", False, {"confirmed_at": "now"}),
        ("candidate_confirmed", "candidate_confirmed", False, {}),
        ("candidate_confirmed", "candidate_confirmed", True, {"confirmed_at": "now"}),
        (
            "candidate_confirmed",
            None,
            True,
            {"confirmation_state": "unconfirmed", "confirmed_at": None},
        ),
        (
            "candidate_confirmed",
            "unconfirmed",
            False,
            {"confirmation_state": "unconfirmed", "confirmed_at": None},
        ),
        ("candidate_confirmed", None, False, {}),
    ],
)
def test_confirmation_transition(
    current: str, requested: object, changed: bool, expected: dict[str, object]
) -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    expected = {key: now if value == "now" else value for key, value in expected.items()}
    assert (
        confirmation_changes(
            current_state=current, requested_state=requested, content_changed=changed, now=now
        )
        == expected
    )


def test_confirmed_query_excludes_unconfirmed_and_other_owners(
    identity_store: IdentityStore,
) -> None:
    first, _, _, _, _, _ = identity_store.authenticate_identity(
        "https://issuer.local.test", "confirmed-first", "first@local.test", True, None
    )
    second, _, _, _, _, _ = identity_store.authenticate_identity(
        "https://issuer.local.test", "confirmed-second", "second@local.test", True, None
    )
    service = ProfileService(identity_store.sessions, MatchRunInvalidator())
    profile = {
        "full_name": None,
        "headline": None,
        "location_country": None,
        "location_city": None,
        "requires_visa_sponsorship": None,
    }
    service.put_profile(owner_user_id=first.id, values=profile)
    service.put_profile(owner_user_id=second.id, values=profile)
    confirmed = service.create_fact(
        owner_user_id=first.id,
        values={"fact_type": "skill", "label": "Synthetic", "provenance": "candidate_entered"},
    )
    service.create_fact(
        owner_user_id=first.id,
        values={"fact_type": "skill", "label": "Unconfirmed", "provenance": "resume_import"},
    )
    other = service.create_fact(
        owner_user_id=second.id,
        values={"fact_type": "skill", "label": "Other", "provenance": "candidate_entered"},
    )
    for owner, fact_id in ((first.id, confirmed.id), (second.id, other.id)):
        service.patch_fact(
            owner_user_id=owner,
            fact_id=fact_id,
            values={"confirmation_state": "candidate_confirmed"},
        )
    result = service.list_confirmed_facts(owner_user_id=first.id)
    assert len(result) == 1
    assert isinstance(result[0], CandidateConfirmedFact)
    assert result[0].id == confirmed.id
    assert result[0].confirmed_at is not None
    assert service.list_confirmed_facts(owner_user_id=uuid.UUID(str(first.id)), offset=1) == []
