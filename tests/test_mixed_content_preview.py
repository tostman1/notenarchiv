"""Mixed saved occurrences retain whole pages and exact historical regions."""

from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.http import Http404
from pypdf import PdfReader

from apps.archive import models as m
from apps.archive.content_geometry_services import append_logical_page, append_region
from apps.archive.content_preview_services import proposal_preview
from apps.archive.content_services import propose_content
from apps.archive.preview_services import mixed_logical_sequence
from tests.test_region_preview import region_preview  # noqa: F401
from tests.test_region_sequence_services import propose


@pytest.mark.django_db
def test_mixed_preview_preserves_order_rotations_and_historical_region(region_preview):  # noqa: F811
    file, regions, target = region_preview
    original = target.read_bytes()
    region_proposal = propose(file, [regions[1]])
    region_logical = region_proposal.references.get().logical_page_revision
    whole = append_logical_page(
        m.LogicalPage.objects.create().pk,
        expected_number=0,
        source_page_id=file.source_version.pages.get().pk,
        orientation=90,
    )
    revision = propose_content(
        region_proposal.edition_id,
        expected_number=1,
        inputs=[(whole.pk, file.pk), (region_logical.pk, file.pk), (whole.pk, file.pk)],
    )
    append_region(regions[1].region_id, expected_number=2, bounds_points=[100, 0, 180, 180])
    pages = PdfReader(BytesIO(proposal_preview(file, revision.pk))).pages
    assert len(pages) == 3 and [page.rotation for page in pages] == [90, 0, 90]
    assert pages[0].mediabox == pages[2].mediabox
    assert float(pages[1].mediabox.width) == 100 and float(pages[1].mediabox.height) == 200
    assert target.read_bytes() == original
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.django_db
def test_mixed_preview_refuses_more_than_sixteen_occurrences(region_preview):  # noqa: F811
    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    region = first.references.get().logical_page_revision
    whole = append_logical_page(
        m.LogicalPage.objects.create().pk, expected_number=0, source_page_id=file.source_version.pages.get().pk
    )
    revision = propose_content(
        first.edition_id, expected_number=1, inputs=[(whole.pk, file.pk)] + [(region.pk, file.pk)] * 16
    )
    with pytest.raises(Http404):
        proposal_preview(file, revision.pk)


@pytest.mark.django_db
@pytest.mark.parametrize("defect", ["foreign_source", "fingerprint", "bounds"])
def test_mixed_renderer_rejects_invalid_pins_before_source_read(region_preview, monkeypatch, defect):  # noqa: F811
    file, regions, _target = region_preview
    original = regions[1]
    page = SimpleNamespace(
        source_version_id=file.source_version_id,
        original_crop_box=original.region.source_page.original_crop_box,
        geometry_fingerprint=original.region.source_page.geometry_fingerprint,
        page_index=0,
    )
    region = SimpleNamespace(
        region=SimpleNamespace(source_page=page),
        bounds_points=original.bounds_points,
        page_fingerprint=page.geometry_fingerprint,
    )
    logical = SimpleNamespace(
        region_revision_id=original.pk,
        region_revision=region,
        content_bounds_points=original.bounds_points,
        orientation=0,
    )
    if defect == "foreign_source":
        page.source_version_id = uuid4()
    elif defect == "fingerprint":
        region.page_fingerprint = "0" * 64
    else:
        logical.content_bounds_points = [0, 0, 1, 1]

    def unexpected_read(_file):
        pytest.fail("Invalid mixed pins must be rejected before reading source bytes.")

    monkeypatch.setattr("apps.archive.preview_services.preview_bytes", unexpected_read)
    with pytest.raises(Http404):
        mixed_logical_sequence(file, [logical])
