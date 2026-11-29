"""Occurrence rotation is explicit, immutable and reproduced in inspection PDFs."""

from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from pypdf import PdfReader

from apps.archive import models as m
from apps.archive.content_preview_services import proposal_preview
from apps.catalog import models as c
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


@pytest.mark.django_db
@pytest.mark.parametrize("rotations", [["90", "180", "270"], ["90"], ["45", "0", "0"]])
def test_rotation_post_preserves_empty_slot_alignment_or_rejects_malformed_slots(region_preview, client, rotations):  # noqa: F811
    file, regions, _ = region_preview
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic rotation UI"))
    part = c.Part.objects.create(
        instrument=c.InstrumentVariant.objects.create(name="Synthetic rotation part"), code="1"
    )
    edition = m.ContentEdition.objects.create(arrangement=arrangement, part=part)
    data = {
        "action": "region_content",
        "edition": str(edition.pk),
        "expected_edition_number": 0,
        "expected_file_revision": file.revision,
        "source_version_id": str(file.source_version_id),
        "region": [str(regions[1].pk), "", str(regions[1].pk)],
        "orientation": rotations,
    }
    assert client.post(reverse("archive_review_detail", args=[file.pk]), data).status_code == 302
    if rotations == ["90", "180", "270"]:
        assert list(
            edition.revisions.get()
            .references.order_by("sequence")
            .values_list("logical_page_revision__orientation", flat=True)
        ) == [90, 270]
    else:
        assert not edition.revisions.exists() and not m.LogicalPageRevision.objects.exists()
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.django_db
def test_temporary_rotated_preview_preserves_query_pins_without_writes(region_preview, client):  # noqa: F811
    from urllib.parse import urlencode

    file, regions, target = region_preview
    original = target.read_bytes()
    query = urlencode(
        [
            ("region", str(regions[1].pk)),
            ("region", ""),
            ("region", str(regions[1].pk)),
            ("orientation", "90"),
            ("orientation", "180"),
            ("orientation", "270"),
        ]
    )
    url = reverse("archive_preview:region_sequence_viewer", args=[file.pk])
    viewer = client.get(url + "?" + query)
    assert viewer.status_code == 200 and viewer.context["sequence_count"] == 2
    output = client.get(viewer.context["export_document_url"])
    assert output.status_code == 200 and output["Cache-Control"] == "private, no-store"
    assert [page.rotation for page in PdfReader(BytesIO(output.content)).pages] == [90, 270]
    assert target.read_bytes() == original
    assert not m.LogicalPageRevision.objects.exists()
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("rotation_query", ["orientation=45", "orientation=90&orientation=270", "orientation=NaN"])
def test_temporary_preview_rejects_invalid_rotation_pairing(region_preview, client, rotation_query):  # noqa: F811
    file, regions, _ = region_preview
    query = f"region={regions[1].pk}&{rotation_query}"
    for name in ("region_sequence_viewer", "region_sequence_document"):
        assert client.get(reverse(f"archive_preview:{name}", args=[file.pk]) + "?" + query).status_code == 404
    assert not m.LogicalPageRevision.objects.exists()


@pytest.mark.django_db
def test_temporary_preview_keeps_distinct_historical_order_and_exact_turns(region_preview, client):  # noqa: F811
    from urllib.parse import urlencode

    file, regions, target = region_preview
    original = target.read_bytes()
    small = m.PageRegionRevision.objects.create(
        region=regions[1].region,
        number=3,
        bounds_points=[100, 0, 150, 80],
        page_fingerprint=regions[1].page_fingerprint,
    )
    query = urlencode(
        [("region", str(region.pk)) for region in (small, regions[0], small)]
        + [("orientation", str(turn)) for turn in (90, 180, 270)]
    )
    viewer = client.get(reverse("archive_preview:region_sequence_viewer", args=[file.pk]) + "?" + query)
    assert viewer.status_code == 200 and viewer.context["sequence_count"] == 3
    document = client.get(viewer.context["export_document_url"])
    pages = PdfReader(BytesIO(document.content)).pages
    assert document.status_code == 200
    assert [page.rotation for page in pages] == [90, 180, 270]
    assert [(float(page.mediabox.width), float(page.mediabox.height)) for page in pages] == [
        (50, 80),
        (100, 200),
        (50, 80),
    ]
    assert target.read_bytes() == original
    assert not m.LogicalPageRevision.objects.exists()
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()
