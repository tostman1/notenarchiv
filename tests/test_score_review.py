"""Existing review and export forms expose explicit score identities safely."""

import pytest
from django.core.exceptions import ValidationError

from apps.archive.region_sequence_services import create_content_edition
from apps.archive.review_forms import ContentEditionCreationForm, RegionContentForm
from apps.exports.content_views import ContentSelection
from tests.test_editions import edition_inputs as archive_inputs

edition_inputs = archive_inputs


@pytest.mark.django_db
def test_score_creation_and_existing_review_selection(edition_inputs):
    _, arrangement, parts, *_ = edition_inputs
    part = parts[0]
    legacy = create_content_edition(arrangement_id=arrangement.pk, part_id=part.pk)
    assert legacy.part_id == part.pk and legacy.score_metadata is None
    score = create_content_edition(
        arrangement_id=arrangement.pk,
        score_role="STUDY",
        notation_completeness="FULL",
        score_pitch="CONCERT",
        movement_coverage=["I", "II"],
    )
    assert score.part_id is None and score.score_metadata["completeness"] == "FULL"
    field = RegionContentForm().fields["edition"]
    assert field.queryset.filter(pk=score.pk).exists()
    assert "None" not in field.label_from_instance(field.queryset.get(pk=score.pk))
    choices = dict(ContentSelection().fields["editions"].choices)
    assert str(score.pk) in choices and "None" not in choices[str(score.pk)]
    for parameters in ({}, {"part_id": part.pk, "score_role": "FULL"}):
        with pytest.raises(ValidationError):
            create_content_edition(arrangement_id=arrangement.pk, **parameters)
    with pytest.raises(ValidationError):
        create_content_edition(arrangement_id=arrangement.pk, score_role="FULL", movement_coverage=[""])


@pytest.mark.django_db
def test_review_form_requires_explicit_role_and_independent_metadata(edition_inputs):
    _, arrangement, parts, *_ = edition_inputs
    part = parts[0]
    data = {
        "arrangement": str(arrangement.pk),
        "score_role": "STUDY",
        "notation_completeness": "FULL",
        "score_pitch": "CONCERT",
        "movement_coverage": "I, II",
        "explicit": "on",
    }
    form = ContentEditionCreationForm(data)
    assert form.is_valid(), form.errors
    assert form.cleaned_data["movement_coverage"] == ["I", "II"]
    assert not ContentEditionCreationForm(data | {"part": str(part.pk)}).is_valid()
    assert not ContentEditionCreationForm(data | {"score_role": ""}).is_valid()
    assert not ContentEditionCreationForm(data | {"movement_coverage": "I,,II"}).is_valid()
