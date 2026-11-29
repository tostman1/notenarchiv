"""Intact-page proposals preserve originals and never infer segmentation approval."""

from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.http import Http404
from django.test import Client
from django.urls import reverse
from pypdf import PdfReader

from apps.archive import models as m
from apps.archive import whole_page_sequence_services
from apps.archive.content_preview_services import proposal_preview
from apps.archive.preview_services import whole_page_sequence
from apps.archive.services import ArchiveConflict
from apps.archive.whole_page_sequence_services import propose_whole_page_sequence
from apps.catalog import models as c
from tests.test_region_preview import region_preview  # noqa: F401


def propose(file, **overrides):
    edition = m.ContentEdition.objects.create(
        arrangement=c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic intact booklet")),
        part=c.Part.objects.create(instrument=c.InstrumentVariant.objects.create(name="Synthetic part"), code="1"),
    )
    values = {
        "edition_id": edition.pk,
        "expected_edition_number": 0,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
        "page_indices": [0, 0],
        "orientations": [0, 90],
    }
    values.update(overrides)
    return propose_whole_page_sequence(file.pk, **values)


@pytest.mark.django_db
def test_intact_page_occurrences_create_no_regions_or_approval(region_preview):  # noqa: F811
    file, _regions, target = region_preview
    original = target.read_bytes()
    old_regions = m.PageRegion.objects.count()
    revision = propose(file)
    references = list(revision.references.select_related("logical_page_revision").order_by("sequence"))
    assert [reference.logical_page_revision.orientation for reference in references] == [0, 90]
    assert all(
        reference.logical_page_revision.source_page_id == file.source_version.pages.get().pk for reference in references
    )
    assert all(reference.logical_page_revision.region_revision_id is None for reference in references)
    assert m.PageRegion.objects.count() == old_regions
    assert target.read_bytes() == original
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()
    output = proposal_preview(file, revision.pk)
    assert [page.rotation for page in PdfReader(BytesIO(output)).pages] == [0, 90]
    assert target.read_bytes() == original


@pytest.mark.django_db
def test_same_orientation_repeats_share_exact_logical_pin(region_preview):  # noqa: F811
    file, _regions, _target = region_preview
    revision = propose(file, orientations=[180, 180])
    references = list(revision.references.order_by("sequence"))
    assert references[0].pk != references[1].pk
    assert references[0].logical_page_revision_id == references[1].logical_page_revision_id
    assert [page.rotation for page in PdfReader(BytesIO(proposal_preview(file, revision.pk))).pages] == [180, 180]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "indices,orientations", [([], None), ([0] * 501, None), ([True], None), ([0], [45]), ([0], [])]
)
def test_whole_page_preview_rejects_invalid_limits_before_processing(region_preview, indices, orientations):  # noqa: F811
    file, _regions, target = region_preview
    original = target.read_bytes()
    with pytest.raises(Http404):
        whole_page_sequence(file, indices, orientations=orientations)
    assert target.read_bytes() == original
    assert not m.LogicalPageRevision.objects.exists() and not m.ContentInspection.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "override",
    [
        {"page_indices": []},
        {"page_indices": [True]},
        {"page_indices": [500]},
        {"page_indices": [1, 0]},
        {"page_indices": [0] * 501},
        {"orientations": [45, 0]},
        {"orientations": [0]},
    ],
)
def test_invalid_or_missing_whole_page_inputs_roll_back(region_preview, override):  # noqa: F811
    file, _regions, _target = region_preview
    with pytest.raises(ValidationError):
        propose(file, **override)
    assert not m.LogicalPageRevision.objects.exists() and not m.ContentEditionRevision.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("override", [{"expected_file_revision": 99}, {"expected_edition_number": 1}])
def test_stale_whole_page_proposal_rolls_back(region_preview, override):  # noqa: F811
    file, _regions, _target = region_preview
    with pytest.raises(ArchiveConflict):
        propose(file, **override)
    assert not m.LogicalPage.objects.exists() and not m.ContentEditionRevision.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("health", ["MISSING", "CORRUPT"])
def test_whole_page_proposal_rechecks_health_after_verified_read(region_preview, monkeypatch, health):  # noqa: F811
    file, _regions, _target = region_preview
    original_read = whole_page_sequence_services.preview_bytes

    def read_then_change_health(current):
        data = original_read(current)
        m.ArchiveFile.objects.filter(pk=current.pk).update(publication_state=health)
        return data

    monkeypatch.setattr(whole_page_sequence_services, "preview_bytes", read_then_change_health)
    with pytest.raises(ArchiveConflict):
        propose(file)
    assert not m.LogicalPage.objects.exists() and not m.ContentEditionRevision.objects.exists()


@pytest.mark.django_db
def test_whole_page_authoring_is_explicit_and_uses_pinned_preview(region_preview, client):  # noqa: F811
    file, _regions, target = region_preview
    original = target.read_bytes()
    edition = m.ContentEdition.objects.create(
        arrangement=c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic intact UI")),
        part=c.Part.objects.create(instrument=c.InstrumentVariant.objects.create(name="Synthetic UI part"), code="1"),
    )
    old_regions = m.PageRegion.objects.count()
    data = {
        "action": "whole_page_content",
        "edition": str(edition.pk),
        "expected_edition_number": 0,
        "expected_file_revision": file.revision,
        "source_version_id": str(file.source_version_id),
        "page_numbers": "1, 1",
        "orientation": "180",
    }
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(get_user_model().objects.get(username="synthetic-region-preview"))
    assert strict.post(reverse("archive_review_detail", args=[file.pk]), data).status_code == 403
    assert client.post(reverse("archive_review_detail", args=[file.pk]), data).status_code == 302
    proposal = edition.revisions.get()
    viewer = client.get(reverse("archive_preview:content_proposal_viewer", args=[file.pk, proposal.pk]))
    assert viewer.status_code == 200 and viewer.context["sequence_count"] == 2
    document = client.get(viewer.context["export_document_url"])
    assert document.status_code == 200
    assert [page.rotation for page in PdfReader(BytesIO(document.content)).pages] == [180, 180]
    assert m.PageRegion.objects.count() == old_regions and target.read_bytes() == original
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()
    assert client.post(reverse("archive_review_detail", args=[file.pk]), data).status_code == 302
    assert edition.revisions.count() == 1


@pytest.mark.parametrize(
    "text", ["", "0", "501", "1,,2", "1.5", "١", "1," * 500 + "1", "3-1", "1-501", "1-500,1", "1-2-3", "-1"]
)
def test_whole_page_form_rejects_invalid_page_numbers(text):
    from apps.archive.review_forms import WholePageContentForm

    # Validate the field parser independently of edition/database selections.
    form = WholePageContentForm.__new__(WholePageContentForm)
    form.cleaned_data = {"page_numbers": text}
    with pytest.raises(ValidationError):
        form.clean_page_numbers()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1-3,2,5-6", [0, 1, 2, 1, 4, 5]),
        (" 2 - 3 ,1", [1, 2, 0]),
        ("1-500", list(range(500))),
    ],
)
def test_whole_page_ranges_preserve_explicit_order_repeats_and_bounds(text, expected):
    from apps.archive.review_forms import WholePageContentForm

    form = WholePageContentForm.__new__(WholePageContentForm)
    form.cleaned_data = {"page_numbers": text}
    assert form.clean_page_numbers() == expected
