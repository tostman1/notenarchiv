"""Explicit shared-page work identities and rendered region continuations."""

from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from pypdf import PdfReader

from apps.archive import models as m
from apps.archive import region_editor_services as editor
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.content_rendering import render_content
from apps.archive.region_sequence_services import propose_region_sequence
from apps.catalog import models as c
from core.pdf import Processor
from tests.test_compound_ingestion_acceptance import (
    eleven_page_scan,  # noqa: F401
    reviewed,
)

pytestmark = pytest.mark.django_db


def edition(fixture, number):
    work = c.Work.objects.create(title=f"Synthetic shared work {number}")
    return m.ContentEdition.objects.create(
        arrangement=c.Arrangement.objects.create(work=work), part=fixture.identity.part
    )


def save(fixture, page, box):
    return editor.save_rectangle(
        fixture.file.pk,
        expected_file_revision=fixture.file.revision,
        source_version_id=fixture.file.source_version_id,
        selection={"page": page, "box": box},
    )


def propose(fixture, identity, regions):
    return propose_region_sequence(
        fixture.file.pk,
        edition_id=identity.pk,
        expected_edition_number=0,
        expected_file_revision=fixture.file.revision,
        source_version_id=fixture.file.source_version_id,
        region_revision_ids=[region.pk for region in regions],
    )


def test_five_independent_works_share_one_original_page(eleven_page_scan):  # noqa: F811
    fixture = eleven_page_scan
    regions = [save(fixture, 0, [0, i / 5, 1, (i + 1) / 5]) for i in range(5)]
    identities = [edition(fixture, i) for i in range(5)]
    proposals = [propose(fixture, identity, [region]) for identity, region in zip(identities, regions, strict=True)]
    assert len({identity.arrangement.work_id for identity in identities}) == 5
    assert len({region.region.source_page_id for region in regions}) == 1
    reviewed(proposals[0], fixture.actor)
    first = confirmed_content_edition(identities[0].pk)
    assert len(first.inputs) == 1 and first.inputs[0].page_index == 0
    for identity in identities[1:]:
        with pytest.raises(ValidationError):
            confirmed_content_edition(identity.pk)
    for proposal in proposals[1:]:
        reviewed(proposal, fixture.actor)
    assert [len(confirmed_content_edition(identity.pk).inputs) for identity in identities] == [1] * 5
    assert m.ContentConfirmation.objects.count() == 5
    assert fixture.target.read_bytes() == fixture.content
    assert not m.ArchiveAssignment.objects.exists() and not m.ReviewInspection.objects.exists()


def test_rendered_cross_page_region_continuation_preserves_explicit_order(eleven_page_scan, tmp_path):  # noqa: F811
    fixture = eleven_page_scan
    first = save(fixture, 0, [0, 0, 0.5, 1])
    continuation = save(fixture, 1, [0.5, 0, 1, 1])
    identity = edition(fixture, 0)
    proposal = propose(fixture, identity, [continuation, first])
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
    reviewed(proposal, fixture.actor)
    content = confirmed_content_edition(identity.pk)
    assert [item.page_index for item in content.inputs] == [1, 0]
    scratch = tmp_path / "cross-page-render"
    scratch.mkdir(mode=0o700)
    output = render_content(identity.pk, processor=Processor(scratch))
    pages = PdfReader(BytesIO(output)).pages
    assert len(pages) == 2
    assert [float(page.mediabox.width) for page in pages] == pytest.approx([841.8898 / 2] * 2)
    assert [float(page.mediabox.height) for page in pages] == pytest.approx([1100, 1190.5512])
    assert fixture.target.read_bytes() == fixture.content
    assert m.ContentConfirmation.objects.count() == 1
    assert not m.ArchiveAssignment.objects.exists() and not m.ReviewInspection.objects.exists()
