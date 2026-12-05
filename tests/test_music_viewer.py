"""Jump to catalog music, view exact confirmed geometry and seek generated pieces."""

from io import BytesIO
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from pypdf import PdfReader

from apps.archive.content_geometry_services import append_logical_page
from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ContentEdition, LogicalPage
from apps.catalog.collection_services import add_membership
from apps.catalog.models import Arrangement, Collection, InstrumentVariant, Part, Work
from apps.exports.views import preview_positions
from core.pdf.structure import page_info
from tests.test_content_export import confirmed
from tests.test_editions import edition_inputs as _fixture
from tests.test_region_preview import region_preview as _region_fixture

edition_inputs = _fixture
region_preview = _region_fixture


@pytest.mark.django_db
def test_song_87_navigation_resolves_exact_confirmed_edition(edition_inputs, client, settings, tmp_path):
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "logs"
    edition, logical, page, file = confirmed(edition_inputs)
    collection = Collection.objects.create(title="Synthetic 125 songs", instrument=edition.part.instrument)
    for number in range(1, 126):
        work = edition.arrangement.work if number == 87 else Work.objects.create(title=f"Synthetic song {number}")
        add_membership(collection.pk, work.pk, position=number, original_song_number=str(number))
    url = reverse("archive_preview:collection", args=[collection.pk])
    assert client.get(url, {"nummer": "87"}).status_code == 302
    client.force_login(edition_inputs[0])
    response = client.get(url, {"nummer": "87"})
    assert response.status_code == 200 and len(response.context["entries"]) == 1
    member, [match] = response.context["entries"][0]
    assert member.position == 87 and match.pk == edition.pk
    viewer_url = reverse("archive_preview:confirmed_revision", args=(edition.pk, match.view_revision))
    assert viewer_url in response.content.decode()
    viewer = client.get(viewer_url)
    assert viewer.status_code == 200
    assert "frame-ancestors 'none'" in viewer["Content-Security-Policy"]
    start = reverse("archive_preview:viewer", args=[file.pk]) + "#page=1"
    assert start in viewer.content.decode()
    document_url = viewer.context["export_document_url"]
    assert client.get(reverse("archive_preview:confirmed_document", args=[edition.pk, uuid4()])).status_code == 404
    source = settings.CURATED_DIR / file.relative_path
    before = source.read_bytes(), source.stat().st_mtime_ns
    document = client.get(document_url)
    assert document["Content-Type"] == "application/pdf"
    assert len(PdfReader(BytesIO(document.content)).pages) == 2
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
    append_logical_page(logical.pk, expected_number=1, source_page_id=page.source_page_id, orientation=90)
    assert client.get(viewer_url).status_code == 404
    assert client.get(document_url).status_code == 404


def test_output_links_use_the_start_of_each_occurrence_in_logical_and_physical_order():
    positions = [{"number": 87, "title": "Synthetic song"}, {"number": 88, "title": "Reserve"}]
    assert preview_positions(
        {
            "positions": positions,
            "origins": [
                {"identity": "position:87", "pages": [2, 3]},
                {"identity": "position:88", "pages": []},
            ],
        },
        variant="READING",
    ) == [{"number": 87, "title": "Synthetic song", "page": 3}]
    assert preview_positions(
        {
            "positions": positions,
            "print_plan": {
                "sheets": [
                    {"placements": [{"piece": "position:87", "page": 3}]},
                    {"placements": [{"piece": "position:87", "page": 2}]},
                ]
            },
        },
        variant="PRINT",
    ) == [{"number": 87, "title": "Synthetic song", "page": 2}]


@pytest.mark.django_db
def test_confirmed_region_preview_reuses_exact_crop_and_orientation(region_preview, client):
    file, regions, target = region_preview
    work = Work.objects.create(title="Synthetic region work")
    part = Part.objects.create(instrument=InstrumentVariant.objects.create(name="Synthetic region part"), code="1")
    edition = ContentEdition.objects.create(arrangement=Arrangement.objects.create(work=work), part=part)
    logical = append_logical_page(
        LogicalPage.objects.create().pk, expected_number=0, region_revision_id=regions[-1].pk, orientation=90
    )
    revision = propose_content(edition.pk, expected_number=0, inputs=[(logical.pk, file.pk)])
    url = reverse("archive_preview:confirmed_document", args=[edition.pk, revision.pk])
    assert client.get(url).status_code == 404
    actor = get_user_model().objects.get(username="synthetic-region-preview")
    inspection = inspect_content(
        revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    response = client.get(url)
    assert response.status_code == 200
    page = page_info(PdfReader(BytesIO(response.content)).pages[0])
    assert page.rotation == 90
    assert (page.width_points, page.height_points) == pytest.approx((200, 100))
    file.refresh_from_db()
    assert file.review_state == "PENDING"
    target.write_bytes(b"synthetic stale bytes")
    assert client.get(url).status_code == 404
