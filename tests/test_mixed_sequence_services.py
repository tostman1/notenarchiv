"""Mixed proposal authoring is explicit, atomic and separate from approval."""

import pytest
from django.core.exceptions import ValidationError

from apps.archive import models as m
from apps.archive.mixed_sequence_services import propose_mixed_sequence
from apps.archive.services import ArchiveConflict
from tests.test_region_preview import region_preview  # noqa: F401
from tests.test_region_sequence_services import propose


def mixed(file, edition_id, occurrences, **overrides):
    values = {
        "edition_id": edition_id,
        "expected_edition_number": 1,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
        "occurrences": occurrences,
    }
    values.update(overrides)
    return propose_mixed_sequence(file.pk, **values)


@pytest.mark.django_db
def test_mixed_authoring_pins_explicit_order_repeats_without_approval(region_preview):  # noqa: F811
    file, regions, target = region_preview
    original = target.read_bytes()
    first = propose(file, [regions[1]])
    occurrences = [
        {"page": 0, "orientation": 90},
        {"region": regions[1].pk, "orientation": 0},
        {"page": 0, "orientation": 90},
    ]
    revision = mixed(file, first.edition_id, occurrences)
    references = list(revision.references.select_related("logical_page_revision").order_by("sequence"))
    assert len(references) == 3 and references[0].pk != references[2].pk
    assert references[0].logical_page_revision_id == references[2].logical_page_revision_id
    assert references[1].logical_page_revision.region_revision_id == regions[1].pk
    assert [entry.logical_page_revision.orientation for entry in references] == [90, 0, 90]
    assert target.read_bytes() == original
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "override",
    [{"expected_edition_number": 99}, {"occurrences": [{"page": 0, "orientation": 0}, {"page": 1, "orientation": 0}]}],
)
def test_mixed_authoring_rolls_back_new_logical_rows(region_preview, override):  # noqa: F811
    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    old_ids = list(m.LogicalPage.objects.values_list("pk", flat=True))
    old_revisions = set(m.LogicalPageRevision.objects.values_list("pk", flat=True))
    override = dict(override)
    occurrences = override.pop("occurrences", [{"page": 0, "orientation": 0}])
    with pytest.raises((ValidationError, ArchiveConflict)):
        mixed(file, first.edition_id, occurrences, **override)
    assert list(m.LogicalPage.objects.values_list("pk", flat=True)) == old_ids
    assert set(m.LogicalPageRevision.objects.values_list("pk", flat=True)) == old_revisions
    assert first.edition.revisions.count() == 1


@pytest.mark.django_db
def test_explicit_mixed_action_preserves_slot_alignment_and_requires_csrf(region_preview):  # noqa: F811
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.urls import reverse

    file, regions, target = region_preview
    first = propose(file, [regions[1]])
    original = target.read_bytes()
    user = get_user_model().objects.create_user(username="mixed-editor", password="synthetic-password")
    url = reverse("archive_review_detail", args=[file.pk])
    payload = {
        "action": "mixed_content",
        "edition": str(first.edition_id),
        "expected_edition_number": "1",
        "expected_file_revision": str(file.revision),
        "source_version_id": str(file.source_version_id),
        "selection": ["page:1", "", f"region:{regions[1].pk}", "page:1"],
        "mixed_orientation": ["90", "180", "0", "270"],
    }
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(user)
    assert strict.post(url, payload).status_code == 403
    client = Client()
    client.force_login(user)
    assert client.get(url).status_code == 200
    assert client.post(url, payload).status_code == 302
    revision = first.edition.revisions.get(number=2)
    refs = list(revision.references.select_related("logical_page_revision").order_by("sequence"))
    assert [entry.logical_page_revision.orientation for entry in refs] == [90, 0, 270]
    assert refs[1].logical_page_revision.region_revision_id == regions[1].pk
    assert client.post(url, payload).status_code == 302
    assert first.edition.revisions.count() == 2
    assert target.read_bytes() == original
    assert not m.ContentInspection.objects.exists() and not m.ContentConfirmation.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "occurrences",
    [
        [],
        [{"page": 0, "orientation": 0}] * 17,
        [{"page": True, "orientation": 0}],
        [{"page": 500, "orientation": 0}],
        [{"page": 0, "orientation": True}],
        [{"page": 0, "orientation": 45}],
        [{"region": b"invalid", "orientation": 0}],
        [{"page": 0, "region": "invalid", "orientation": 0}],
        [{"page": 0}],
    ],
)
def test_malformed_occurrences_rejected_before_source_read(region_preview, monkeypatch, occurrences):  # noqa: F811
    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    monkeypatch.setattr(
        "apps.archive.mixed_sequence_services.preview_file", lambda *a, **k: pytest.fail("Unexpected source read")
    )
    with pytest.raises(ValidationError):
        mixed(file, first.edition_id, occurrences)


@pytest.mark.django_db(transaction=True)
def test_different_orientations_keep_distinct_pins_and_read_before_transaction(region_preview, monkeypatch):  # noqa: F811
    from django.db import connection

    from apps.archive import mixed_sequence_services as services

    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    original = services.preview_bytes
    original_atomic = connection.in_atomic_block
    calls = []

    def verified_read(source):
        assert connection.in_atomic_block == original_atomic
        calls.append(source.pk)
        return original(source)

    monkeypatch.setattr(services, "preview_bytes", verified_read)
    revision = mixed(file, first.edition_id, [{"page": 0, "orientation": value} for value in (0, 90, 0)])
    refs = list(revision.references.order_by("sequence"))
    assert refs[0].logical_page_revision_id == refs[2].logical_page_revision_id
    assert refs[0].logical_page_revision_id != refs[1].logical_page_revision_id
    assert calls == [file.pk]


@pytest.mark.django_db
@pytest.mark.parametrize("state", ["MISSING", "CORRUPT"])
def test_publication_health_is_rechecked_after_verified_read(region_preview, monkeypatch, state):  # noqa: F811
    from apps.archive import mixed_sequence_services as services

    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    original = services.preview_bytes
    old_pins = set(m.LogicalPageRevision.objects.values_list("pk", flat=True))

    def change_health(source):
        data = original(source)
        m.ArchiveFile.objects.filter(pk=source.pk).update(publication_state=state)
        return data

    monkeypatch.setattr(services, "preview_bytes", change_health)
    with pytest.raises(ArchiveConflict):
        mixed(file, first.edition_id, [{"page": 0, "orientation": 0}])
    assert set(m.LogicalPageRevision.objects.values_list("pk", flat=True)) == old_pins
    assert first.edition.revisions.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "selection,rotation",
    [
        (["page:0"], ["0"]),
        (["page:501"], ["0"]),
        (["region:invalid"], ["0"]),
        (["page:1"], ["45"]),
        (["page:1"], []),
        ([""] * 8, ["0"] * 8),
        (["page:1"] * 17, ["0"] * 17),
    ],
)
def test_malformed_http_slots_create_no_proposal(region_preview, selection, rotation):  # noqa: F811
    from django.http import QueryDict

    from apps.archive.review_forms import MixedContentForm

    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    data = QueryDict("", mutable=True)
    data.update(
        {
            "edition": str(first.edition_id),
            "expected_edition_number": "1",
            "expected_file_revision": str(file.revision),
            "source_version_id": str(file.source_version_id),
        }
    )
    data.setlist("selection", selection)
    data.setlist("mixed_orientation", rotation)
    assert not MixedContentForm(data).is_valid()
    assert first.edition.revisions.count() == 1


@pytest.mark.django_db
def test_stale_region_and_file_pins_reject_new_authoring(region_preview):  # noqa: F811
    from apps.archive.content_geometry_services import append_region

    file, regions, _target = region_preview
    first = propose(file, [regions[1]])
    append_region(regions[1].region_id, expected_number=2, bounds_points=[0, 0, 50, 80])
    old_pins = set(m.LogicalPageRevision.objects.values_list("pk", flat=True))
    for selection, overrides in [
        ({"region": regions[1].pk, "orientation": 0}, {}),
        ({"page": 0, "orientation": 0}, {"expected_file_revision": file.revision + 1}),
    ]:
        with pytest.raises(ArchiveConflict):
            mixed(file, first.edition_id, [selection], **overrides)
    assert set(m.LogicalPageRevision.objects.values_list("pk", flat=True)) == old_pins
    assert first.edition.revisions.count() == 1
