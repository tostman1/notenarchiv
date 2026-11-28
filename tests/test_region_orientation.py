"""Occurrence rotation is explicit, immutable and reproduced in inspection PDFs."""

from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from pypdf import PdfReader

from apps.archive import models as m
from apps.archive.content_preview_services import proposal_preview
from core.pdf import Processor
from tests.test_region_preview import region_preview  # noqa: F401
from tests.test_region_sequence_services import propose


@pytest.mark.django_db
@pytest.mark.parametrize("orientation", [90, 180, 270])
def test_repeated_region_occurrences_pin_distinct_rotations(region_preview, tmp_path, orientation):  # noqa: F811
    file, regions, target = region_preview
    original = target.read_bytes()
    revision = propose(file, [regions[1]] * 3, orientations=[0, orientation, 0])
    references = list(revision.references.select_related("logical_page_revision").order_by("sequence"))
    assert [item.logical_page_revision.orientation for item in references] == [0, orientation, 0]
    assert references[0].logical_page_revision_id == references[2].logical_page_revision_id
    assert references[0].logical_page_revision_id != references[1].logical_page_revision_id
    scratch = tmp_path / "orientation-inspection"
    scratch.mkdir(mode=0o700)
    output = proposal_preview(file, revision.pk)
    assert [page.rotation for page in PdfReader(BytesIO(output)).pages] == [0, orientation, 0]
    document = Processor(scratch).inspect(output)
    if orientation in (90, 270):
        assert document.pages[0].width_points == document.pages[1].height_points
        assert document.pages[0].height_points == document.pages[1].width_points
    else:
        assert document.pages[0].width_points == document.pages[1].width_points
        assert document.pages[0].height_points == document.pages[1].height_points
    assert target.read_bytes() == original
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("orientations", [[True], [45], [90.0], [], [0, 90], "90"])
def test_invalid_occurrence_rotations_create_no_logical_rows(region_preview, orientations):  # noqa: F811
    file, regions, _ = region_preview
    with pytest.raises(ValidationError):
        propose(file, [regions[1]], orientations=orientations)
    assert not m.LogicalPageRevision.objects.exists()
