"""Score identities reuse reviewed content without becoming playable parts."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.archive import models as m
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.content_resolver import resolve_content
from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.score_resolver import resolve_score, set_score_preference
from apps.exports.content_inputs import SCORE_SCHEMA, capture_content, load_content
from tests.test_content_confirmation import edition
from tests.test_editions import edition_inputs as legacy_inputs

edition_inputs = legacy_inputs


@pytest.mark.django_db
@pytest.mark.parametrize("role", m.ContentEdition.ScoreRole.values)
def test_score_roles_reuse_explicit_review_and_preserve_order(edition_inputs, role):
    _, _, logical, file = edition(edition_inputs)
    score = m.ContentEdition.objects.create(
        arrangement=edition_inputs[1],
        score_role=role,
        notation_completeness="FULL",
        score_pitch="TRANSPOSING",
        original_designation="Synthetic printed designation",
        intended_usage="Study",
        movement_coverage=["I", "II"],
    )
    with pytest.raises(ValidationError, match="confirmation"):
        confirmed_content_edition(score.pk)
    proposal = propose_content(score.pk, expected_number=0, inputs=[(logical.pk, file.pk)] * 2)
    inspection = inspect_content(
        proposal.pk, actor=edition_inputs[0], expected_fingerprint=proposal.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=edition_inputs[0])
    result = confirmed_content_edition(score.pk)
    assert result.part_id is None
    assert result.score_metadata == score.score_metadata
    assert resolve_score(score.arrangement_id, score_role=role, explicit_edition_id=score.pk).edition == result
    if role != "FULL":
        assert resolve_score(score.arrangement_id, explicit_edition_id=score.pk).edition is None
    assert resolve_score(score.arrangement_id, score_role=role, preferred_edition_id=score.pk).edition == result
    assert result.score_metadata["completeness"] == "FULL"
    assert len(result.inputs) == 2
    pin = capture_content(score.pk)
    score.arrangement.refresh_from_db()
    preference = set_score_preference(
        score.arrangement_id, role, score.pk, actor=edition_inputs[0], expected_revision=score.arrangement.revision
    )
    assert resolve_score(score.arrangement_id, score_role=role).edition == result
    with pytest.raises(IntegrityError, match="immutable"), transaction.atomic():
        m.ScorePreference.objects.filter(pk=preference.pk).update(edition=None)
    assert pin["schema"] == SCORE_SCHEMA
    assert pin["part_id"] is None
    assert load_content(pin) == result
    forged = {**pin, "score_metadata": {**pin["score_metadata"], "pitch": "CONCERT"}}
    with pytest.raises(ValidationError, match="identity"):
        load_content(forged)
    assert result.inputs[0].occurrence_id != result.inputs[1].occurrence_id
    assert resolve_content(score.arrangement_id, None, explicit_edition_id=score.pk).edition is None
    assert resolve_content(score.arrangement_id, edition_inputs[2][0].pk, explicit_edition_id=score.pk).edition is None
    with pytest.raises(IntegrityError, match="immutable"), transaction.atomic():
        m.ContentEdition.objects.filter(pk=score.pk).update(score_role="OTHER")


@pytest.mark.django_db
def test_edition_identity_xor_is_enforced_at_database_boundary(edition_inputs):
    for part, role in [(None, ""), (edition_inputs[2][0], "FULL"), (None, "INVALID")]:
        with pytest.raises(IntegrityError), transaction.atomic():
            m.ContentEdition.objects.bulk_create(
                [m.ContentEdition(arrangement=edition_inputs[1], part=part, score_role=role)]
            )


@pytest.mark.django_db
def test_legacy_identity_and_optional_metadata_validation(edition_inputs):
    identity, _, _, _ = edition(edition_inputs)
    assert identity.score_metadata is None
    assert identity.part_id == edition_inputs[2][0].pk
    with pytest.raises(ValidationError, match="Score metadata"):
        m.ContentEdition.objects.create(arrangement=edition_inputs[1], part=edition_inputs[2][0], score_pitch="CONCERT")
    with pytest.raises(ValidationError, match="Movement"):
        m.ContentEdition.objects.create(arrangement=edition_inputs[1], score_role="FULL", movement_coverage=[""])


@pytest.mark.django_db
def test_score_multiple_sources_keep_reviewed_order_and_historical_confirmation(edition_inputs, settings):
    actor, arrangement, _, first, second, _ = edition_inputs
    files = [first, second]
    original = [(settings.CURATED_DIR / file.relative_path).read_bytes() for file in files]
    logicals = []
    for file in files:
        page = m.LogicalPage.objects.create()
        logicals.append(
            m.LogicalPageRevision.objects.create(
                logical_page=page, number=1, source_page=file.source_version.pages.first()
            )
        )
    score = m.ContentEdition.objects.create(
        arrangement=arrangement, score_role="FULL", score_pitch="CONCERT", movement_coverage=["I", "II"]
    )
    reviewed = [(logicals[1].pk, second.pk), (logicals[0].pk, first.pk), (logicals[1].pk, second.pk)]
    revision = propose_content(score.pk, expected_number=0, inputs=reviewed)
    inspection = inspect_content(
        revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    historical = capture_content(score.pk)
    assert [item["file_id"] for item in historical["inputs"]] == [str(second.pk), str(first.pk), str(second.pk)]
    assert len({item["occurrence_id"] for item in historical["inputs"]}) == 3
    propose_content(score.pk, expected_number=1, inputs=list(reversed(reviewed)))
    with pytest.raises(ValidationError):
        confirmed_content_edition(score.pk)
    assert load_content(historical).score_metadata["pitch"] == "CONCERT"
    assert [(settings.CURATED_DIR / file.relative_path).read_bytes() for file in files] == original
