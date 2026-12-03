"""Synthetic WP-56 compound-ingestion acceptance oracles (REF-01 to REF-08).

This module extends the bounded software evidence beyond the single
3-page workflow in ``test_group_proposal_application.py``: one deterministic
eleven-page synthetic scan (0-based pages 0..10, printed 1..11) runs the real
``OcrPageEvidence`` -> ``selected_rows`` -> ``group_choices`` -> ``apply_group``
chain with genuine A3 source pages, explicit two-/four-region interpretations
with exact reading order, and separate simulated inspection/confirmation actions.
Only the shared synthetic fixture helpers are reused; no automatic
region detection is exercised here and no private or real
archive data is used.

Oracle layout (canonical 11 pages, zero-based indexes):

- REF-01: 0-2 part A1 | 3-4 part B2 | 5-7 part A2 | 8 blank | 9-10 part B2.
- REF-02/03: 0 heading, 1-2 heading-less continuation of the same part.
- REF-04: genuine A3 native sheets are never dimension-split.
- REF-08: page 8 stays in the source; blank stays a read-only uncertain hint.
- REF-05/06/07: two and four explicit regions on one scanned sheet; the
  selected reading order is the only order.
"""

import hashlib
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, RectangleObject

from apps.archive import group_proposal_services as groups
from apps.archive import models as m
from apps.archive import raster_review, region_sequence_services
from apps.archive import region_editor_services as editor
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.content_rendering import render_content
from apps.archive.content_services import confirm_content, inspect_content
from apps.archive.services import observe_version, record_validation, register_base
from apps.catalog import models as c
from core.pdf import Processor
from tests.pdf_fixtures import A3, A4, pdf
from tests.test_archive_workflow import receipt
from tests.test_compound_recognition import word
from tests.test_raster_review import add, data, raster

pytestmark = pytest.mark.django_db


def page(spec):
    """Deterministic A3 page-info entry from a short synthetic spec."""
    width, height, crop = spec
    return {
        "media_box": [0, 0, width, height],
        "crop_box": crop or [0, 0, width, height],
        "user_unit": 1,
        "rotation": 0,
        "width_points": width,
        "height_points": height,
    }


def a3(spec=None):
    return page((841.8898, 1190.5512, spec))


@pytest.fixture
def eleven_page_scan(settings, tmp_path, client):
    """One synthetic A3 scan of eleven intact sheets plus a rule set.

    Page geometry is exact and synthetic; the scanner never invents page
    boundaries. OCR evidence is stored row by row through the shared
    ``OcrPageEvidence`` helper with a stable runtime/profile context.
    """
    actor = get_user_model().objects.create_user("compound-acceptance")
    settings.CURATED_DIR = tmp_path / "clean"
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "private" / "logs"
    settings.DIAGNOSTIC_LOG_DIR.parent.mkdir(parents=True, exist_ok=True)
    client.force_login(actor)

    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(pdf(sizes=(A3,) * 11, text=False, scan=True))))
    writer.pages[1].cropbox = RectangleObject([0, 0, A3[0], 1100])
    del writer.pages[8]["/Contents"]
    output = BytesIO()
    writer.write(output)
    content = output.getvalue()
    folder = m.SourceFolder.objects.create(relative_path="Synthetic compound scan")
    specs = [
        a3(),
        a3([0, 0, 841.8898, 1100]),
        a3(),
        a3(),
        a3(),
        a3(),
        a3(),
        a3(),
        a3(),
        a3(),
        a3(),
    ]
    version, _ = observe_version(
        folder.pk,
        "Synthetic compound scan/march-booking.pdf",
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
    file, _ = receipt(register_base(version.pk, "compound/march-booking.pdf"))
    target = settings.CURATED_DIR / file.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)

    c.Work.objects.create(title="March")
    c.Work.objects.create(title="Polka")
    trombone = c.InstrumentVariant.objects.create(name="Trombone")
    c.Part.objects.create(instrument=trombone, code="2")
    c.Part.objects.create(instrument=trombone, code="3")
    identity = edition()
    rules = raster_review.build_rule_set()

    def row(*, page, **payload):
        return add(file, data(file, rules, page, **payload), page=page)

    # REF-01 layout, zero-based: 0-2 A1, 3-4 B2, 5-7 A2, 8 blank, 9-10 B2.
    rows = []
    rows.append(row(page=0, words=[word("March", 1), word("Trombone 2", 2)], raster=raster(count=1)))
    for index in (1, 2):
        rows.append(row(page=index, raster=raster(count=1)))
    rows.append(row(page=3, words=[word("Polka", 1), word("Trombone 3", 2)], raster=raster(count=1)))
    rows.append(row(page=4, raster=raster(count=1)))
    rows.append(row(page=5, words=[word("March", 1), word("Trombone 2", 2)], raster=raster(count=1)))
    for index in (6, 7):
        rows.append(row(page=index, raster=raster(count=1)))
    rows.append(row(page=8, raster=raster(count=0, digest="b" * 64)))
    rows.append(row(page=9, words=[word("Polka", 1), word("Trombone 3", 2)], raster=raster(count=1)))
    rows.append(row(page=10, raster=raster(count=1)))
    return SimpleNamespace(file=file, content=content, target=target, rows=rows, identity=identity, actor=actor)


def selection(file, pages):
    """Recompute the shared read-only selection and pin one group's pages."""
    rows = raster_review.selected_rows(file)
    assert [row.page for row in rows] == list(range(11))
    choices = groups.group_choices(file, rows)
    for group, fingerprint in choices:
        if fingerprint is not None and group.pages == tuple(pages):
            return group, fingerprint
    pytest.fail(f"No presentable group for pages {pages}")


def edition():
    arrangement = c.Arrangement.objects.create(work=c.Work.objects.create(title="Synthetic compound work"))
    return m.ContentEdition.objects.create(
        arrangement=arrangement,
        part=c.Part.objects.create(instrument=c.InstrumentVariant.objects.create(name="Synthetic part"), code="1"),
    )


def apply(file, request, extra):
    group, fingerprint = selection(file, extra["pages"])
    request["fingerprint"] = fingerprint
    return groups.apply_group(file.pk, **request), group


def request_values(file, identity):
    return {
        "edition_id": identity.pk,
        "expected_edition_number": 0,
        "expected_file_revision": file.revision,
        "source_version_id": file.source_version_id,
    }


def reviewed(proposal, actor):
    """Simulate explicit visual attestation, not actual human quality acceptance."""
    inspection = inspect_content(
        proposal.pk, actor=actor, expected_fingerprint=proposal.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)


def assert_no_musical_approval():
    assert not m.ContentInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    assert m.ArchiveFile.objects.usable().count() == 0
    assert not m.ReviewInspection.objects.exists()
    assert not m.ArchiveAssignment.objects.exists()


def source_state(file):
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


def test_eleven_page_a3_scan_produces_five_uncertain_groups_with_blank_gap(eleven_page_scan):
    """REF-01/03/08: part runs, blank gap and heading-less continuations."""
    fixture = eleven_page_scan
    rows = raster_review.selected_rows(fixture.file)
    # The blank reverse (page 8) is a validated white raster without text.
    blank = rows[8]
    assert blank.observation.classification == "blank"
    assert blank.raster.blank_candidate and not blank.raster.conflict
    # Only the four explicit heading pages carry known-title observations.
    for row in list(rows[:8]) + list(rows[9:]):
        assert bool(row.observation.headings) == (row.page in (0, 3, 5, 9))
    groups_only = [group for group, _ in groups.group_choices(fixture.file, rows)]
    spans = [group.pages for group in groups_only]
    # REF-01 oracle: the canonical 1-3/4-5/6-8/blank-9/10-11 example.
    assert spans == [(0, 1, 2), (3, 4), (5, 6, 7), (8,), (9, 10)]
    work_a = c.Work.objects.get(title="March").pk
    work_b = c.Work.objects.get(title="Polka").pk
    by_span = {group.pages: group for group in groups_only}
    assert by_span[(0, 1, 2)].work_id == work_a and by_span[(0, 1, 2)].part_labels == ("Trombone 2",)
    assert by_span[(3, 4)].work_id == work_b and by_span[(3, 4)].part_labels == ("Trombone 3",)
    assert by_span[(5, 6, 7)].work_id == work_a and by_span[(5, 6, 7)].part_labels == ("Trombone 2",)
    assert by_span[(9, 10)].work_id == work_b and by_span[(9, 10)].part_labels == ("Trombone 3",)
    assert by_span[(8,)].work_id is None and by_span[(8,)].reasons == ("blank_page",)
    # REF-03: heading-less pages stay with the preceding work/part; explicit
    # work/part changes and the blank page break the run without bridging.
    for group in groups_only:
        assert group.uncertain and not group.conflict
    first = by_span[(0, 1, 2)]
    assert first.reasons == ("work_heading", "continuation_uncertain", "continuation_uncertain")
    assert groups.is_presentable(first) and not groups.is_presentable(by_span[(8,)])
    assert_no_musical_approval()


def test_explicit_a3_group_inspection_confirmation_and_rendering(eleven_page_scan, tmp_path):
    """Whole A3 originals become eligible only after separate explicit actions."""
    fixture = eleven_page_scan
    identity = fixture.identity
    revision, _ = apply(fixture.file, request_values(fixture.file, identity), extra={"pages": (0, 1, 2)})
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
    before = source_state(fixture.file)
    reviewed(revision, fixture.actor)
    resolved = confirmed_content_edition(identity.pk)
    assert [item.page_index for item in resolved.inputs] == [0, 1, 2]
    scratch = tmp_path / "a3-render"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    rendered = render_content(identity.pk, processor=processor)
    pages = PdfReader(BytesIO(rendered)).pages
    assert len(pages) == 3
    assert [float(item.mediabox.width) for item in pages] == pytest.approx([A3[0]] * 3)
    assert [float(item.mediabox.height) for item in pages] == pytest.approx([A3[1], 1100, A3[1]])
    assert source_state(fixture.file) == before
    assert fixture.target.read_bytes() == fixture.content
    assert m.ContentInspection.objects.count() == m.ContentConfirmation.objects.count() == 1
    assert not m.ReviewInspection.objects.exists() and not m.ArchiveAssignment.objects.exists()


@pytest.mark.parametrize(
    "size,boxes,order",
    [
        ((A3[1], A3[0]), [(0, 0, 0.5, 1), (0.5, 0, 1, 1)], (1, 0)),
        (
            A4,
            [(0, 0, 0.5, 0.5), (0.5, 0, 1, 0.5), (0, 0.5, 0.5, 1), (0.5, 0.5, 1, 1)],
            (3, 0, 2, 1),
        ),
    ],
    ids=["two-a4-on-a3-right-first", "four-cards-explicit-order"],
)
def test_manual_regions_round_trip_configured_reading_order_without_original_changes(
    settings, tmp_path, size, boxes, order
):
    """REF-05/06/07: explicit rectangles, not automatic scanner detection."""
    actor = get_user_model().objects.create_user("manual-region-acceptance")
    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(pdf(sizes=(size,), text=True, scan=True))))
    width, height = size
    # Original synthetic labels distinguish region identity in actual output,
    # independently of the proposal's declared sequence and rectangle sizes.
    stream = writer.pages[0].get_contents().get_data()
    bounds = []
    for index, (left, top, right, bottom) in enumerate(boxes):
        bounds.append([left * width, (1 - bottom) * height, right * width, (1 - top) * height])
        stream += (f"BT /F1 12 Tf {left * width + 20} {(1 - top) * height - 30} Td (Card-{index}) Tj ET\n").encode()
    contents = DecodedStreamObject()
    contents.set_data(stream)
    writer.pages[0][NameObject("/Contents")] = writer._add_object(contents)
    output = BytesIO()
    writer.write(output)
    content = output.getvalue()
    folder = m.SourceFolder.objects.create(relative_path="Synthetic manual regions")
    version, _ = observe_version(
        folder.pk,
        "Synthetic manual regions/cards.pdf",
        sha256=hashlib.sha256(content).hexdigest(),
        byte_size=len(content),
        pdf_state="UNCHECKED",
    )
    spec = page((width, height, None))
    record_validation(
        version.pk,
        expected_revision=version.revision,
        pdf_state="VALID",
        page_info=[spec],
        original_crop_boxes=[spec["crop_box"]],
    )
    file, _ = receipt(register_base(version.pk, "compound/manual-cards.pdf"))
    target = settings.CURATED_DIR / file.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    before = source_state(file)
    regions = [
        editor.save_rectangle(
            file.pk,
            expected_file_revision=file.revision,
            source_version_id=file.source_version_id,
            selection={"page": 0, "box": list(box)},
        )
        for box in boxes
    ]
    assert len({region.region.source_page_id for region in regions}) == 1
    for region, expected in zip(regions, bounds, strict=True):
        assert region.bounds_points == pytest.approx(expected)
    identity = edition()
    proposal = region_sequence_services.propose_region_sequence(
        file.pk, **request_values(file, identity), region_revision_ids=[regions[index].pk for index in order]
    )
    references = list(proposal.references.order_by("sequence"))
    assert [ref.logical_page_revision.region_revision_id for ref in references] == [regions[i].pk for i in order]
    assert all(ref.archive_file_id == file.pk and ref.file_revision == file.revision for ref in references)
    assert_no_musical_approval()
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)
    reviewed(proposal, actor)
    scratch = tmp_path / "region-render"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    rendered = render_content(identity.pk, processor=processor)
    pages = PdfReader(BytesIO(rendered)).pages
    texts = processor.extract_visible_text(rendered)
    assert len(pages) == len(order)
    for rendered, text, index in zip(pages, texts, order, strict=True):
        assert f"Card-{index}" in text
        assert all(f"Card-{other}" not in text for other in range(len(boxes)) if other != index)
        x0, y0, x1, y1 = bounds[index]
        assert float(rendered.mediabox.width) == pytest.approx(x1 - x0)
        assert float(rendered.mediabox.height) == pytest.approx(y1 - y0)
    # Explicit interpretation adds regions only; all source/file geometry remains.
    assert source_state(file)[:3] == before[:3]
    assert target.read_bytes() == content
    assert not m.ReviewInspection.objects.exists() and not m.ArchiveAssignment.objects.exists()
    assert file.source_version.pages.count() == 1


def test_group_application_pins_intact_a3_originals_and_never_confirms(eleven_page_scan):
    """REF-01/02/04: explicit group application retains whole native A3 pages."""
    fixture = eleven_page_scan
    identity = fixture.identity
    base = source_state(fixture.file)
    before, content = base, fixture.target.read_bytes()
    revision, group = apply(fixture.file, request_values(fixture.file, identity), extra={"pages": (0, 1, 2)})
    references = list(revision.references.select_related("logical_page_revision__source_page").order_by("sequence"))
    # REF-02: exactly one part group retains all three pages in order.
    assert [ref.logical_page_revision.source_page.page_index for ref in references] == [0, 1, 2]
    assert [ref.logical_page_revision.content_bounds_points for ref in references] == [
        [0.0, 0.0, 841.8898, 1190.5512],
        [0.0, 0.0, 841.8898, 1100.0],
        [0.0, 0.0, 841.8898, 1190.5512],
    ]
    # REF-04: a genuine A3 sheet is never split by dimension; each reference
    # pins the whole original crop with upright orientation and no region.
    assert all(ref.logical_page_revision.orientation == 0 for ref in references)
    assert all(ref.logical_page_revision.region_revision_id is None for ref in references)
    assert all(
        ref.logical_page_revision.source_page.effective_crop_box == [0.0, 0.0, 841.8898, spec]
        for ref, spec in zip(
            references,
            (1190.5512, 1100.0, 1190.5512),
            strict=True,
        )
    )
    assert all(
        ref.archive_file_id == fixture.file.pk and ref.file_revision == fixture.file.revision for ref in references
    )
    assert group.pages == (0, 1, 2)
    # REF-01: the following part run applies to the same edition as a new
    # revision; the history of the first selection is never mutated.
    first_ids = list(revision.references.order_by("sequence").values_list("logical_page_revision_id", flat=True))
    prior = revision
    revision, group = apply(
        fixture.file,
        {**request_values(fixture.file, identity), "expected_edition_number": 1},
        extra={"pages": (3, 4)},
    )
    references = list(revision.references.select_related("logical_page_revision__source_page").order_by("sequence"))
    assert [ref.logical_page_revision.source_page.page_index for ref in references] == [3, 4]
    assert group.pages == (3, 4)
    assert list(prior.references.order_by("sequence").values_list("logical_page_revision_id", flat=True)) == first_ids
    for number, span in enumerate(((5, 6, 7), (9, 10)), start=2):
        revision, group = apply(
            fixture.file,
            {**request_values(fixture.file, identity), "expected_edition_number": number},
            extra={"pages": span},
        )
        assert group.pages == span
        assert list(
            revision.references.order_by("sequence").values_list(
                "logical_page_revision__source_page__page_index", flat=True
            )
        ) == list(span)
    assert identity.revisions.count() == 4
    assert list(prior.references.order_by("sequence").values_list("logical_page_revision_id", flat=True)) == first_ids
    # REF-08: the blank group is not presentable; its fingerprint is absent.
    for present, value in groups.group_choices(fixture.file, raster_review.selected_rows(fixture.file)):
        if present.pages == (8,):
            assert value is None and present.reasons == ("blank_page",)
    assert source_state(fixture.file) == before
    assert fixture.target.read_bytes() == content
    assert_no_musical_approval()
    # Manual confirmation boundary: the applied selection is only a proposal
    # until its exact visual review and explicit confirmation.
    with pytest.raises(ValidationError):
        confirmed_content_edition(identity.pk)


def test_tampered_or_stale_group_choice_cannot_materialize(eleven_page_scan):
    """The opaque fingerprint is the only group choice; staleness rejects."""
    fixture = eleven_page_scan
    identity = fixture.identity
    request = request_values(fixture.file, identity)
    group, fingerprint = selection(fixture.file, (0, 1, 2))
    assert group.pages == (0, 1, 2)
    request["fingerprint"] = "wp56g1-" + "0" * 64
    with pytest.raises(ValidationError):
        groups.apply_group(fixture.file.pk, **request)
    assert m.LogicalPage.objects.count() == 0
    # A changed OCR evidence row changes the shared selection and therefore the
    # fingerprint; the old choice no longer identifies the presented group.
    stale = deepcopy(fixture.rows[1].evidence)
    stale["words"] = [word("March", 1)]
    add(fixture.file, stale, page=1)
    with pytest.raises(ValidationError):
        groups.apply_group(fixture.file.pk, **{**request, "fingerprint": fingerprint})
    assert m.LogicalPage.objects.count() == 0
    assert_no_musical_approval()
