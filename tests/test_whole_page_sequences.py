"""Intact-page proposals preserve originals and never infer segmentation approval."""

import pytest
from django.core.exceptions import ValidationError

from apps.archive import models as m
from apps.archive import whole_page_sequence_services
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
