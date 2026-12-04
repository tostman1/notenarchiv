"""Exact source-byte matches remain read-only and separate from music identity."""

import pytest
from django.urls import reverse

from apps.archive import duplicate_observations as observations
from apps.archive import models as m
from apps.archive import services
from tests.test_preview import preview  # noqa: F401

pytestmark = pytest.mark.django_db


def another(file, path, *, sha256=None, size=None):
    folder, _ = m.SourceFolder.objects.get_or_create(relative_path="other")
    return services.observe_version(
        folder.pk,
        path,
        sha256=sha256 or file.sha256,
        byte_size=file.byte_size if size is None else size,
        mtime_ns=1,
        pdf_state="VALID",
        page_info=file.source_version.page_info,
    )[0]


def test_exact_source_matches_require_hash_and_size_and_preserve_identities(preview):  # noqa: F811
    file, _, _ = preview
    exact = another(file, "other/same.pdf")
    another(file, "other/changed.pdf", sha256="f" * 64)
    another(file, "other/size.pdf", size=file.byte_size + 1)
    before = list(m.SourceVersion.objects.order_by("pk").values())
    result = observations.exact_source_matches(file)
    assert [value.pk for value in result.versions] == [exact.pk]
    assert not result.truncated
    assert result.corresponding_pages
    assert result.corresponding_pages == tuple(
        (exact.pk, index)
        for index in m.SourcePage.objects.filter(source_version=exact).values_list("page_index", flat=True)
    )
    assert list(m.SourceVersion.objects.order_by("pk").values()) == before
    file.kind = "DERIVATIVE"
    assert observations.exact_source_matches(file).versions == ()


def test_exact_source_warning_is_escaped_bounded_and_never_approves(preview, client):  # noqa: F811
    file, _, _ = preview
    for number in range(21):
        another(file, f"other/{number:02d}-<b>same.pdf")
    before = (m.ReviewInspection.objects.count(), m.ContentConfirmation.objects.count(), file.review_state)
    response = client.get(reverse("archive_review_detail", args=[file.pk]))
    assert response.status_code == 200
    assert len(response.context["exact_sources"].versions) == 20
    assert response.context["exact_sources"].truncated
    assert b"Byte-identische Quellen" in response.content
    assert b"&lt;b&gt;" in response.content
    assert b"Mehr als 20 Treffer" in response.content
    assert b"Identische Quellseiten" in response.content
    file.refresh_from_db()
    assert (m.ReviewInspection.objects.count(), m.ContentConfirmation.objects.count(), file.review_state) == before


def test_mismatched_base_metadata_cannot_claim_exact_identity(preview):  # noqa: F811
    file, _, _ = preview
    another(file, "other/same.pdf")
    for field, value in (("sha256", "f" * 64), ("byte_size", file.byte_size + 1)):
        original = getattr(file, field)
        setattr(file, field, value)
        result = observations.exact_source_matches(file)
        assert result.versions == () and result.corresponding_pages == ()
        setattr(file, field, original)


def test_missing_or_asymmetric_page_metadata_does_not_invent_correspondence(preview):  # noqa: F811
    file, _, _ = preview
    folder, _ = m.SourceFolder.objects.get_or_create(relative_path="other")
    unknown = services.observe_version(
        folder.pk,
        "other/uninspected.pdf",
        sha256=file.sha256,
        byte_size=file.byte_size,
        mtime_ns=1,
    )[0]
    assert not unknown.pages.exists()
    result = observations.exact_source_matches(file)
    assert result.versions == (unknown,) and result.corresponding_pages == ()
    # An index absent from the current source cannot be claimed as corresponding.
    asymmetric = services.observe_version(
        folder.pk,
        "other/asymmetric-metadata.pdf",
        sha256=file.sha256,
        byte_size=file.byte_size,
        mtime_ns=1,
        pdf_state="VALID",
        page_info=file.source_version.page_info * 2,
    )[0]
    assert asymmetric.pages.count() == 2
    assert observations.exact_source_matches(file).corresponding_pages == ((asymmetric.pk, 0),)
