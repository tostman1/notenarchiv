"""Deterministic synthetic notation used for Track D acceptance and calibration."""

from io import BytesIO
from itertools import combinations
from random import Random
from types import SimpleNamespace

import pytest
from django.middleware.csrf import get_token
from django.test import Client, RequestFactory
from django.urls import reverse
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from apps.archive import assessment_review, assessment_services, services
from apps.archive import models as m
from apps.archive.content_geometry_services import append_logical_page
from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.page_classification_services import record_classification
from apps.jobs.models import Job
from core.document_assessment import ALGORITHM, assess
from core.pdf import PdfError, Processor
from core.visual_similarity import aspect_bucket, compare, vertical_bucket
from tests.test_archive_workflow import confirm, draft, receipt
from tests.test_editions import edition_inputs as _edition_fixture
from tests.test_preview import preview  # noqa: F401


def notation(seed=19, *, count=5, sparse=False, light=0):
    image = Image.new("L", (680, 880), 255)
    draw = ImageDraw.Draw(image)
    random = Random(seed)
    for system in range(count):
        y = 110 + system * 660 // count
        if not sparse:
            for staff in range(5):
                draw.line((55, y + staff * 5, 632, y + staff * 5), fill=light, width=2)
        for column in range(22 if not sparse else 5):
            x = 70 + column * 24 + random.randint(-5, 9)
            pitch = y - 10 + 3 * random.randint(0, 15)
            draw.ellipse((x - 3, pitch - 3, x + 3, pitch + 2), fill=light)
            draw.line((x + 3, pitch, x + 3, pitch - 19), fill=light, width=2)
            if random.randrange(3) == 1:
                draw.arc((x, pitch + 2, x + 20, pitch + 12), 0, 180, fill=light, width=1)
    return image


def jpeg(image):
    buffer = BytesIO()
    image.save(buffer, "JPEG", quality=42)
    with Image.open(buffer) as decoded:
        return decoded.copy()


def rescan(image):
    result = Image.new("L", (775, 984), 255)
    result.paste(image.resize((625, 805), Image.Resampling.BICUBIC), (71, 66))
    return jpeg(result)


@pytest.mark.parametrize(
    "change",
    [
        jpeg,
        rescan,
        lambda img: ImageEnhance.Brightness(img).enhance(0.82),
        lambda img: img.crop((38, 63, 650, 841)),
        lambda img: img.rotate(1.6, resample=Image.Resampling.BICUBIC, fillcolor=255),
    ],
    ids=["recompressed", "rescanned", "darker", "changed-margins", "slightly-rotated"],
)
def test_supported_visual_variants(change):
    original = notation()
    first, second = assess(original), assess(change(original))
    result = compare(first.fingerprint, second.fingerprint)
    assert result.similar, result


def test_small_changes_retain_measurable_detail_differences():
    original = notation()
    annotated = original.copy()
    ImageDraw.Draw(annotated).arc((190, 144, 255, 195), 0, 290, fill=22, width=3)
    corrected = original.copy()
    ImageDraw.Draw(corrected).ellipse((231, 153, 241, 161), fill=0)
    for variant in (corrected, annotated, notation(seed=4)):
        evidence = compare(assess(original).fingerprint, assess(variant).fingerprint)
        assert evidence.detail_difference > 0


def test_shared_staff_layout_does_not_make_different_notes_similar():
    originals = [notation(seed=seed) for seed in range(12)]
    fingerprints = [assess(image).fingerprint for image in originals]
    for image, original in zip(originals, fingerprints, strict=True):
        assert compare(original, assess(jpeg(image)).fingerprint).similar
        assert compare(original, assess(rescan(image)).fingerprint).similar
    for left, right in combinations(fingerprints, 2):
        assert not compare(left, right).similar


def test_quality_defects_and_music_density_are_independent():
    dense = assess(notation(count=14))
    sparse = assess(notation(count=1, sparse=True))
    for evidence in (dense, sparse):
        assert "ISOLATED_MARKS" not in evidence.warnings
        assert "WHITE_RENDER" not in evidence.warnings
        assert "VERY_LOW_COVERAGE" not in evidence.warnings
    assert "WHITE_RENDER" in assess(Image.new("L", (410, 290), 255)).warnings
    nearly_white = Image.new("L", (410, 290), 255)
    ImageDraw.Draw(nearly_white).point((400, 280), fill=190)
    assert assess(nearly_white).warnings == ("VERY_LOW_COVERAGE",)
    faded = assess(notation(light=225))
    assert "WEAK_CONTRAST" in faded.warnings
    assert "FAINT_MARKS" in faded.warnings
    shadow = notation()
    shadow.paste(158, (0, 0, 115, 880))
    assert "UNEVEN_BACKGROUND" in assess(shadow).warnings
    assert "LOCAL_SHADOW" in assess(shadow).warnings
    tilted = notation().rotate(2, resample=Image.Resampling.BICUBIC, fillcolor=255)
    assert assess(tilted).measurements["deskew_degrees"] == pytest.approx(-2, abs=0.25)
    clipped = notation().crop((180, 0, 680, 880))
    assert "INK_AT_EDGE" in assess(clipped, crop_box_differs=True).warnings
    assert "PDF_CROP_BOX" in assess(clipped, crop_box_differs=True).warnings
    sharp = assess(notation()).measurements["edge_contrast"]
    blurred = assess(notation().filter(ImageFilter.GaussianBlur(2)))
    assert blurred.measurements["edge_contrast"] < sharp
    assert "SOFT_EDGES" in blurred.warnings
    assert "STAFF_SKEW" not in blurred.warnings


def source_pdf(pages):
    output = BytesIO()
    canvas = Canvas(output, pageCompression=True, invariant=True)
    for image, (width, height) in pages:
        canvas.setPageSize((width, height))
        canvas.drawImage(ImageReader(image), 0, 0, width=width, height=height)
        canvas.showPage()
    canvas.save()
    return output.getvalue()


def _managed(folder, path, data, processor, curated):
    inspected = processor.inspect(data)
    version, _ = services.observe_version(
        folder.pk,
        folder.relative_path + "/" + path,
        sha256=inspected.sha256,
        byte_size=len(data),
        mtime_ns=1,
        pdf_state="VALID",
        page_info=[
            dict(vars(info), media_box=list(info.media_box), crop_box=list(info.crop_box)) for info in inspected.pages
        ],
    )
    file = services.register_base(version.pk, "_Ungeprueft/" + path)
    file, _ = receipt(file)
    target = curated / file.relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return file, target


def _context(file, checkpoint=lambda progress=None: None, *, start=0):
    return SimpleNamespace(
        using="default",
        payload={"file": str(file.pk), "source": str(file.source_version_id), "algorithm": ALGORITHM, "start": start},
        checkpoint=checkpoint,
        commit_metadata=lambda write: write(),
    )


@pytest.mark.django_db
def test_scan_review_uses_exact_versions_and_never_approves(preview, client, settings, tmp_path):  # noqa: F811
    original, _, _ = preview
    scratch = tmp_path / "parser"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    folder = original.source_version.source_file.folder
    a, b = notation(count=5), notation(count=3)
    data = source_pdf([(a, (595, 842)), (b, (842, 1191)), (a, (595, 842))])
    source, target = _managed(folder, "source.pdf", data, processor, settings.CURATED_DIR)
    reordered, _ = _managed(
        folder,
        "reordered.pdf",
        source_pdf(
            [
                (jpeg(b), (842, 1191)),
                (jpeg(a), (595, 842)),
                (jpeg(a), (595, 842)),
            ]
        ),
        processor,
        settings.CURATED_DIR,
    )
    exact, _ = _managed(folder, "exact.pdf", data, processor, settings.CURATED_DIR)
    partial, _ = _managed(folder, "partial.pdf", source_pdf([(jpeg(a), (420, 594))]), processor, settings.CURATED_DIR)
    link = reverse("archive_assessment", args=[source.pk])
    assert Client().get(link).status_code == 302
    protected = Client(enforce_csrf_checks=True)
    actor = get_actor(client)
    protected.force_login(actor)
    assert protected.post(link).status_code == 403
    request = RequestFactory().get("/")
    token = get_token(request)
    protected.cookies[settings.CSRF_COOKIE_NAME] = request.META["CSRF_COOKIE"]
    response = protected.post(link, {"csrfmiddlewaretoken": token})
    assert response.status_code == 302
    assert protected.post(link, {"csrfmiddlewaretoken": token}).url == response.url
    assert Job.objects.filter(kind="SCAN_ASSESS").count() == 1
    assert not m.PageAssessment.objects.exists()

    for file in (source, reordered, exact, partial):
        assessment_services.run(_context(file))
    assessment_services.run(_context(source))
    for classification in ("UNKNOWN", "CONTENT"):
        record_classification(
            source.pk,
            page=2,
            classification=classification,
            actor=actor,
            expected_file_revision=source.revision,
            source_version_id=source.source_version_id,
        )
    report = assessment_review.review(source)
    assert report["total"] == report["assessed"] == 3
    assert report["geometry_notes"]
    assert report["repetitions"][0]["right"] == 3
    assert str(report["pages"][2]["manual_classification"]) == "Inhalt"
    assert report["pages"][0]["manual_classification"] is None
    candidates = {item["file"].pk: item for item in report["candidates"]}
    assert exact.pk not in candidates
    assert candidates[reordered.pk]["possible_order_change"]
    assert not candidates[reordered.pk]["full_ordered"]
    assert not candidates[partial.pk]["full_ordered"]
    page = client.get(link, {"page": 2, "recognition": "uncertain"})
    assert page.status_code == 200 and b"Byte-identische Quellen" in page.content
    review_url = reverse("archive_review_detail", args=[source.pk])
    assert f'href="{review_url}?source_page=3&amp;recognition=uncertain&amp;page=2"' in page.content.decode()
    assert b"reordered.pdf" in page.content and b"Quellseite" in page.content
    assert target.read_bytes() == data
    assert not m.ReviewInspection.objects.exists()
    assert not m.ContentConfirmation.objects.exists()
    assert not m.ArchiveFile.objects.usable().exists()
    assert m.PageAssessment.objects.filter(source_version=source.source_version).count() == 3

    # An obsolete algorithm row cannot provide review coverage for changed bytes.
    assert report["pages"][0]["measurements"]["source_raster"]["dpi"] == [82, 75]
    m.PageAssessment.objects.filter(source_version=source.source_version).update(algorithm="old")
    assert assessment_review.review(source)["assessed"] == 0


edition_inputs = _edition_fixture


@pytest.mark.django_db
@pytest.mark.parametrize("shared_part", [False, True])
def test_distinct_confirmed_notation_is_not_a_complete_duplicate_candidate(edition_inputs, shared_part):
    actor, arrangement, parts, first, _second, make = edition_inputs
    other = make(4, confirmed=False)
    other_parts = parts if shared_part else parts[1:]
    other = confirm(other, draft(other, actor, arrangement, other_parts), actor, path="Synthetic editions/4.pdf")
    assessment = assess(notation())
    for file in (first, other):
        m.PageAssessment.objects.create(
            source_version=file.source_version,
            algorithm=ALGORITHM,
            page=0,
            measurements=assessment.measurements,
            warnings=[],
            fingerprint=assessment.fingerprint,
            aspect_bucket=aspect_bucket(assessment.measurements["ink_aspect"]),
            vertical_bucket=vertical_bucket(assessment.fingerprint),
        )
    candidates = assessment_review.review(first)["candidates"]
    match = next(item for item in candidates if item["file"].pk == other.pk)
    assert match["known_difference"]
    assert not match["full_ordered"]
    assert any("Violinschlüssel" in label for label in match["metadata"])
    assert set(
        m.ArchiveAssignment.objects.usable().filter(archive_file__in=[first, other]).values_list("part_id", flat=True)
    ) == {part.pk for part in parts}


def get_actor(client):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(pk=client.session["_auth_user_id"])


@pytest.mark.django_db
@pytest.mark.parametrize("case", ["same", "edition", "logical", "capped"])
def test_visual_similarity_uses_confirmed_logical_parts(edition_inputs, monkeypatch, case):
    actor, arrangement, parts, _, _, make = edition_inputs
    files = [make(3, confirmed=False), make(4, confirmed=False)]
    evidence = assess(notation())
    same_part = case in ("same", "capped")
    for file, part in zip(files, [parts[0], parts[0 if same_part else 1]], strict=True):
        logical = m.LogicalPageRevision.objects.create(
            logical_page=m.LogicalPage.objects.create(), source_page=file.source_version.pages.get(), number=1
        )
        applicable = parts if case == "capped" else [part]
        for applicable_part in applicable:
            edition = m.ContentEdition.objects.create(arrangement=arrangement, part=applicable_part)
            proposal = propose_content(edition.pk, expected_number=0, inputs=[(logical.pk, file.pk)])
            inspection = inspect_content(
                proposal.pk, actor=actor, expected_fingerprint=proposal.fingerprint, visually_reviewed=True
            )
            confirm_content(inspection.pk, actor=actor)
        m.PageAssessment.objects.create(
            source_version=file.source_version,
            algorithm=ALGORITHM,
            page=0,
            measurements=evidence.measurements,
            warnings=[],
            fingerprint=evidence.fingerprint,
            aspect_bucket=aspect_bucket(evidence.measurements["ink_aspect"]),
            vertical_bucket=vertical_bucket(evidence.fingerprint),
        )
    match = next(item for item in assessment_review.review(files[0])["candidates"] if item["file"].pk == files[1].pk)
    assert match["known_difference"] is not same_part
    assert match["full_ordered"] is same_part
    if case == "same":
        return
    if case == "edition":
        propose_content(edition.pk, expected_number=1, inputs=[(logical.pk, file.pk)])
    elif case == "logical":
        append_logical_page(logical.logical_page_id, expected_number=1, source_page_id=logical.source_page_id)
    else:
        monkeypatch.setattr(assessment_review, "METADATA_LIMIT", 1)
    report = assessment_review.review(files[0])
    match = next(item for item in report["candidates"] if item["file"].pk == files[1].pk)
    assert not match["known_difference"]
    if case == "capped":
        assert report["truncated"] and not match["full_ordered"]
    else:
        assert not match["metadata"]


@pytest.mark.django_db
def test_interrupted_assessment_reuses_completed_pages(preview, settings, tmp_path):  # noqa: F811
    original, _, _ = preview
    scratch = tmp_path / "processor"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    data = source_pdf([(notation(count=1), (450, 600)), (notation(count=2), (450, 600))])
    file, target = _managed(
        original.source_version.source_file.folder, "interrupted.pdf", data, processor, settings.CURATED_DIR
    )

    def interrupt(progress=None):
        if progress == 50:
            raise RuntimeError("Simulated interruption")

    with pytest.raises(RuntimeError, match="Simulated interruption"):
        assessment_services.run(_context(file, interrupt))
    saved = m.PageAssessment.objects.get(source_version=file.source_version)
    assert saved.page == 0
    assessment_services.run(_context(file))
    assert m.PageAssessment.objects.get(pk=saved.pk).page == 0
    assert assessment_review.review(file)["assessed"] == 2
    assert target.read_bytes() == data


@pytest.mark.django_db
def test_timed_out_assessment_page_does_not_block_later_pages(preview, settings, tmp_path, monkeypatch):  # noqa: F811
    original, _, _ = preview
    scratch = tmp_path / "processor"
    scratch.mkdir(mode=0o700)
    data = source_pdf([(notation(count=1), (450, 600)), (notation(count=2), (450, 600))])
    file, _ = _managed(
        original.source_version.source_file.folder, "timed-out.pdf", data, Processor(scratch), settings.CURATED_DIR
    )
    measure = assessment_services.measure_page
    pages = []

    def time_out_first_page(processor, pdf, index, info):
        pages.append(index)
        if index == 0:
            raise PdfError("TIMEOUT")
        return measure(processor, pdf, index, info)

    monkeypatch.setattr(assessment_services, "measure_page", time_out_first_page)
    assessment_services.run(_context(file))
    timed_out, measured = m.PageAssessment.objects.filter(source_version=file.source_version).order_by("page")
    assert timed_out.warnings == ["UNASSESSED"] and timed_out.fingerprint is None
    assert measured.fingerprint
    assessment_services.run(_context(file))
    assert pages == [0, 1]


@pytest.mark.django_db
def test_large_collection_assesses_reviewed_window_independently(preview, client, settings, tmp_path):  # noqa: F811
    original, _, _ = preview
    scratch = tmp_path / "processor"
    scratch.mkdir(mode=0o700)
    processor = Processor(scratch)
    data = source_pdf([(notation(count=2), (481.9, 340.2))] * 81)
    file, _ = _managed(
        original.source_version.source_file.folder, "collection.pdf", data, processor, settings.CURATED_DIR
    )
    link = reverse("archive_assessment", args=[file.pk])
    assert client.get(link + "?start=79").status_code == 404
    assert client.get(link + "?start=80").status_code == 200
    assert client.post(link + "?start=80").status_code == 302
    assert Job.objects.get(kind=Job.Kind.SCAN_ASSESS).payload["start"] == 80
    assessment_services.run(_context(file, start=80))
    assert m.PageAssessment.objects.get(source_version=file.source_version).page == 80
    assert assessment_review.review(file)["assessed"] == 0
    assert assessment_review.review(file, start=80)["assessed"] == 1
