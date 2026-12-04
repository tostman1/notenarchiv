"""Bounded SC-05 review-closure acceptance: explicit selection, not automatic omission.

Synthetic three-page A3 workflow reusing the fixture and helper patterns from
``test_compound_ingestion_acceptance.py``. It verifies, against the existing
explicit ``whole_page_sequence_services`` (selective pages) and intact-original
restore workflow, that:

- a manually recorded BLANK classification alone never omits a page from the
  source, the selection or a materialized sequence;
- an explicit selected sequence ``[0, 2]`` skips the middle page only in the
  new unconfirmed interpretation;
- after separate visual inspection and confirmation the render contains exactly
  the ordered selected labels;
- the old confirmed sequence/history remains;
- re-proposing all original pages ``[0, 1, 2]`` restores the intact sequence
  and rejects the partial partition without per-region repair and without any
  automatic free release.

Only shared synthetic fixture helpers are reused; no automatic region
detection, no new model and no private or real archive data are used. The
visual attestations are explicit simulated service actions, not a human
quality pass.
"""

import hashlib
from io import BytesIO
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from apps.archive import group_proposal_services as groups
from apps.archive import models as m
from apps.archive import raster_review, whole_page_sequence_services
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.content_rendering import render_content
from apps.archive.content_services import confirm_content, inspect_content
from apps.archive.page_classification_services import record_classification
from apps.archive.services import ArchiveConflict, observe_version, record_validation, register_base
from apps.catalog import models as c
from core.pdf import Processor
from tests.pdf_fixtures import A3, pdf
from tests.test_archive_workflow import receipt
from tests.test_compound_recognition import word
from tests.test_raster_review import add, data, raster

pytestmark = pytest.mark.django_db


def page_info(width=A3[0], height=A3[1]):
    """Deterministic A3 page-info entry."""
    return {
        "media_box": [0, 0, width, height],
        "crop_box": [0, 0, width, height],
        "user_unit": 1,
        "rotation": 0,
        "width_points": width,
        "height_points": height,
    }


def edition():
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic closure work"))
    return m.ContentEdition.objects.create(
        arrangement=arrangement,
        part=c.Part.objects.create(
            instrument=c.InstrumentVariant.objects.create(name="Synthetic closure part"), code="1"
        ),
    )


@pytest.fixture
def three_page_scan(settings, tmp_path, client):
    """One synthetic A3 scan of three intact sheets with a rule set.

    Page 0 carries the known work heading; pages 1 and 2 are heading-less
    continuations. Every raster has content; a manual BLANK note is therefore
    the only blank signal and must not change automatic grouping or output.
    """
    actor = get_user_model().objects.create_user("review-closure")
    settings.CURATED_DIR = tmp_path / "clean"
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "private" / "logs"
    settings.DIAGNOSTIC_LOG_DIR.parent.mkdir(parents=True, exist_ok=True)
    client.force_login(actor)

    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(pdf(sizes=(A3,) * 3, text=False, scan=True))))
    for index in range(3):
        stream = writer.pages[index].get_contents().get_data()
        stream += f"BT /F1 24 Tf 30 800 Td (Page-{index}) Tj ET\n".encode()
        contents = DecodedStreamObject()
        contents.set_data(stream)
        writer.pages[index][NameObject("/Contents")] = writer._add_object(contents)
    output = BytesIO()
    writer.write(output)
    content = output.getvalue()
    folder = m.SourceFolder.objects.create(relative_path="Synthetic review closure")
    specs = [page_info() for _ in range(3)]
    version, _ = observe_version(
        folder.pk,
        "Synthetic review closure/three-pages.pdf",
        sha256=hashlib.sha256(content).hexdigest(),
        byte_size=len(content),
        pdf_state="UNCHECKED",
    )
    version = record_validation(
        version.pk,
        expected_revision=version.revision,
        pdf_state="VALID",
        page_info=specs,
        original_crop_boxes=[spec["crop_box"] for spec in specs],
    )
    file, _ = receipt(register_base(version.pk, "review-closure/three-pages.pdf"))
    target = settings.CURATED_DIR / file.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)

    work = c.Work.objects.create(title="March")
    c.Part.objects.create(instrument=c.InstrumentVariant.objects.create(name="Trombone"), code="2")
    # The edition's catalog work must exist before the rule version is derived,
    # exactly like the ingestion fixture; the rule set is catalog-state dependent.
    identity = edition()
    rules = raster_review.build_rule_set()

    def row(*, page, **payload):
        return add(file, data(file, rules, page, **payload), page=page)

    rows = [
        row(page=0, words=[word("March", 1), word("Trombone 2", 2)], raster=raster(count=1)),
        row(page=1, raster=raster(count=1, digest="b" * 64)),
        row(page=2, raster=raster(count=1)),
    ]
    return SimpleNamespace(
        file=file, content=content, target=target, rows=rows, identity=identity, actor=actor, work=work
    )


def source_state(file):
    """Whole archive snapshot of source-related rows, refreshed from the database."""
    file.refresh_from_db()
    return [
        list(model.objects.values())
        for model in (
            m.ArchiveFile,
            m.SourceVersion,
            m.SourcePage,
            m.PageRegion,
            m.PageRegionRevision,
            m.OcrPageEvidence,
        )
    ]


def review(proposal, actor):
    """Separate explicit visual attestation and confirmation, not quality approval."""
    inspection = inspect_content(
        proposal.pk, actor=actor, expected_fingerprint=proposal.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    return inspection


def full_group(file):
    """The exact currently presented (0, 1, 2) group with its opaque fingerprint."""
    rows = raster_review.selected_rows(file)
    assert [row.page for row in rows] == [0, 1, 2]
    for group, fingerprint in groups.group_choices(file, rows):
        if fingerprint is not None and group.pages == (0, 1, 2):
            return group, fingerprint
    pytest.fail("No presentable group for pages (0, 1, 2)")


def propose(file, identity, number, pages):
    return whole_page_sequence_services.propose_whole_page_sequence(
        file.pk,
        edition_id=identity.pk,
        expected_edition_number=number,
        expected_file_revision=file.revision,
        source_version_id=file.source_version_id,
        page_indices=pages,
        orientations=[0] * len(pages),
    )


def render_labels(edition, tmp_path, name):
    """Render the currently eligible edition and return its ordered page labels."""
    scratch = tmp_path / name
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    rendered = render_content(edition.pk, processor=processor)
    pages = PdfReader(BytesIO(rendered)).pages
    labels = [text for text in processor.extract_visible_text(rendered) if text.startswith("Page-")]
    return pages, labels


def test_manual_blank_classification_alone_never_omits(three_page_scan):
    """SC-05: a manual BLANK note alone never omits the page from source or selection."""
    fixture = three_page_scan
    before = source_state(fixture.file)
    record_classification(
        fixture.file.pk,
        page=1,
        classification="BLANK",
        actor=fixture.actor,
        expected_file_revision=fixture.file.revision,
        source_version_id=fixture.file.source_version_id,
    )
    page = fixture.file.source_version.pages.get(page_index=1)
    assert page.latest_classification.classification == "BLANK"
    # Manual evidence only: no sequence, region, assignment or approval writes.
    assert not m.ContentEditionRevision.objects.exists()
    assert m.PageRegion.objects.count() == 0
    assert m.PageRegionRevision.objects.count() == 0
    assert not m.ArchiveAssignment.objects.exists()
    assert not m.ContentInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    assert source_state(fixture.file) == before
    assert fixture.target.read_bytes() == fixture.content
    # All three pages remain in the shared selection; the manual note does not
    # overwrite independent raster or grouping evidence.
    rows = raster_review.selected_rows(fixture.file)
    assert [row.page for row in rows] == [0, 1, 2]
    assert rows[1].observation.classification == "unknown"
    assert not rows[1].raster.blank_candidate and not rows[1].raster.conflict
    # The full three-page group is still presented with a valid fingerprint, so
    # the manual BLANK classification removed nothing from any automatic choice.
    group, fingerprint = full_group(fixture.file)
    assert groups.is_presentable(group) and fingerprint is not None


def test_explicit_selected_sequence_skips_middle_page_only_in_new_interpretation(three_page_scan, tmp_path):
    """SC-05: explicit [0, 2] skips the middle page only in the new interpretation."""
    fixture = three_page_scan
    identity = fixture.identity
    before = source_state(fixture.file)
    revision = propose(fixture.file, identity, 0, [0, 2])
    references = list(revision.references.select_related("logical_page_revision__source_page").order_by("sequence"))
    # Exactly the selected pages, in order: the middle page (1) is skipped.
    assert [ref.logical_page_revision.source_page.page_index for ref in references] == [0, 2]
    assert all(ref.logical_page_revision.region_revision_id is None for ref in references)
    assert all(ref.logical_page_revision.orientation == 0 for ref in references)
    for ref in references:
        assert ref.logical_page_revision.content_bounds_points == pytest.approx(
            ref.logical_page_revision.source_page.original_crop_box
        )
    # The proposal alone is unconfirmed; the current revision cannot resolve.
    assert not m.ContentInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
    # The source state, the full group choice and the file bytes are unchanged;
    # the skip exists only in this new unconfirmed interpretation.
    assert source_state(fixture.file) == before
    assert fixture.target.read_bytes() == fixture.content
    group, fingerprint = full_group(fixture.file)
    assert groups.is_presentable(group) and fingerprint is not None
    assert fixture.file.source_version.pages.count() == 3
    # Separate explicit visual inspection and confirmation, then render.
    review(revision, fixture.actor)
    resolved = confirmed_content_edition(identity.pk)
    assert [item.page_index for item in resolved.inputs] == [0, 2]
    pages, labels = render_labels(identity, tmp_path, "closure-render")
    assert len(pages) == 2
    assert [float(item.mediabox.width) for item in pages] == pytest.approx([A3[0]] * 2)
    assert [float(item.mediabox.height) for item in pages] == pytest.approx([A3[1]] * 2)
    # Exactly the ordered selected labels; the middle label is absent.
    assert labels == ["Page-0", "Page-2"]
    assert fixture.target.read_bytes() == fixture.content
    assert m.ContentInspection.objects.count() == m.ContentConfirmation.objects.count() == 1
    assert not m.PageRegion.objects.exists() and not m.PageRegionRevision.objects.exists()


def test_full_original_pages_restore_and_reject_partial_partition(three_page_scan, tmp_path):
    """SC-05: all-original pages restore the intact sequence; the partial partition
    is rejected without per-region repair and without any automatic free release."""
    fixture = three_page_scan
    identity = fixture.identity
    before = source_state(fixture.file)
    old_region_count = m.PageRegion.objects.count()
    # First: the partial [0, 2] interpretation is explicitly reviewed and confirmed.
    partial = propose(fixture.file, identity, 0, [0, 2])
    review(partial, fixture.actor)
    resolved = confirmed_content_edition(identity.pk)
    assert [item.page_index for item in resolved.inputs] == [0, 2]
    _pages, labels = render_labels(identity, tmp_path, "closure-partial")
    assert labels == ["Page-0", "Page-2"]
    old_refs = list(partial.references.order_by("sequence").values_list("logical_page_revision_id", flat=True))
    old_number = partial.number
    # Re-proposing all original pages [0, 1, 2] restores the intact sequence as
    # the new current revision.
    restore = propose(fixture.file, identity, 1, [0, 1, 2])
    references = list(restore.references.select_related("logical_page_revision__source_page").order_by("sequence"))
    assert [ref.logical_page_revision.source_page.page_index for ref in references] == [0, 1, 2]
    for ref in references:
        assert ref.logical_page_revision.content_bounds_points == pytest.approx(
            ref.logical_page_revision.source_page.original_crop_box
        )
    # The partial partition is no longer current and cannot resolve, even though
    # its own inspection/confirmation history exists; no per-region repair path
    # revives it.
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
    with pytest.raises(ArchiveConflict):
        inspect_content(
            partial.pk, actor=fixture.actor, expected_fingerprint=partial.fingerprint, visually_reviewed=True
        )
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
    # Stale partial re-proposals are rejected without any source change.
    with pytest.raises(ArchiveConflict):
        propose(fixture.file, identity, 1, [0, 2])
    with pytest.raises(ValidationError):
        propose(fixture.file, identity, 0, [0, 2])
    # History of the old confirmed partition remains intact.
    assert partial.number == old_number
    assert list(partial.references.order_by("sequence").values_list("logical_page_revision_id", flat=True)) == old_refs
    assert m.ContentInspection.objects.filter(revision=partial).count() == 1
    assert m.ContentConfirmation.objects.filter(inspection__revision=partial).exists()
    # No per-region repair was performed and no automatic free release happened.
    assert m.PageRegion.objects.count() == old_region_count
    assert m.PageRegionRevision.objects.count() == 0
    assert m.ArchiveFile.objects.usable().count() == 0
    assert not m.ArchiveAssignment.objects.exists()
    assert fixture.file.review_state != "CONFIRMED"
    assert source_state(fixture.file) == before
    assert fixture.target.read_bytes() == fixture.content
    # The restored full sequence is reviewed and renders exactly the three
    # original page labels in order.
    review(restore, fixture.actor)
    resolved = confirmed_content_edition(identity.pk)
    assert [item.page_index for item in resolved.inputs] == [0, 1, 2]
    pages, labels = render_labels(identity, tmp_path, "closure-restore")
    assert len(pages) == 3
    assert [float(item.mediabox.width) for item in pages] == pytest.approx([A3[0]] * 3)
    assert [float(item.mediabox.height) for item in pages] == pytest.approx([A3[1]] * 3)
    assert labels == ["Page-0", "Page-1", "Page-2"]
    # Two distinct proposal revisions; the old partition history is preserved.
    assert identity.revisions.count() == 2
    assert list(partial.references.order_by("sequence").values_list("logical_page_revision_id", flat=True)) == old_refs
    assert m.ContentConfirmation.objects.filter(inspection__revision=partial).exists()
    assert fixture.target.read_bytes() == fixture.content


def test_whole_page_and_classification_form_controls_are_exposed(three_page_scan, client):
    """SC-05: the existing form controls expose selective and intact sequences and
    the separate manual classification without any new model or architecture."""
    fixture = three_page_scan
    identity = fixture.identity
    url = reverse("archive_review_detail", args=[fixture.file.pk])
    response = client.get(url)
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    # Existing explicit form controls: selective intact sequence + manual note.
    assert 'name="action" value="whole_page_content"' in body
    assert 'name="action" value="page_classification"' in body
    # The intact original sequence is authored through the existing control.
    data = {
        "action": "whole_page_content",
        "edition": str(identity.pk),
        "expected_edition_number": 0,
        "expected_file_revision": fixture.file.revision,
        "source_version_id": str(fixture.file.source_version_id),
        "page_numbers": "1, 2, 3",
        "orientation": "0",
    }
    response = client.post(url, data)
    assert response.status_code == 302
    revision = identity.revisions.get()
    refs = list(revision.references.select_related("logical_page_revision__source_page").order_by("sequence"))
    assert [ref.logical_page_revision.source_page.page_index for ref in refs] == [0, 1, 2]
    assert not m.ContentInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    # The separate manual BLANK note is authored through its own control; it does
    # not omit the page and does not confirm the proposal.
    before = source_state(fixture.file)
    content_before = list(m.ContentEditionRevision.objects.order_by("pk").values())
    pins_before = list(revision.references.order_by("sequence").values())
    fingerprint_before = revision.fingerprint
    response = client.post(
        url,
        {
            "action": "page_classification",
            "page": 1,
            "classification": "BLANK",
            "explicit": "on",
            "expected_file_revision": fixture.file.revision,
            "source_version_id": str(fixture.file.source_version_id),
        },
    )
    assert response.status_code == 302
    assert (
        m.SourcePageClassification.objects.filter(
            source_page__page_index=1, classification="BLANK", file_revision=fixture.file.revision
        ).count()
        == 1
    )
    assert source_state(fixture.file) == before
    revision.refresh_from_db()
    assert revision.fingerprint == fingerprint_before
    assert list(m.ContentEditionRevision.objects.order_by("pk").values()) == content_before
    assert list(revision.references.order_by("sequence").values()) == pins_before
    assert fixture.target.read_bytes() == fixture.content
    assert not m.ContentConfirmation.objects.exists()
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
