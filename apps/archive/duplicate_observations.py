"""Read-only byte-identity observations, never musical or edition identity."""

from dataclasses import dataclass

from apps.archive import models as m

MAX_MATCHES = 20


@dataclass(frozen=True)
class ExactSourceMatches:
    versions: tuple
    truncated: bool
    corresponding_pages: tuple = ()


def exact_source_matches(file, *, using="default"):
    """Compare authoritative full-byte hashes, not filename or rendered pixels.

    Historical versions remain visible. Equal bytes do not authorize deletion,
    shared approval, assignment substitution or merging distinct source identities.
    No file is reread or written by this presentation-only query.
    """
    if file.kind != "BASE" or not file.source_version_id:
        return ExactSourceMatches((), False)
    source = file.source_version
    if file.sha256 != source.sha256 or file.byte_size != source.byte_size:
        return ExactSourceMatches((), False)
    matches = list(
        m.SourceVersion.objects.using(using)
        .filter(sha256=source.sha256, byte_size=source.byte_size)
        .exclude(pk=source.pk)
        .select_related("source_file")
        .order_by("source_file__relative_path", "pk")[: MAX_MATCHES + 1]
    )
    versions = tuple(matches[:MAX_MATCHES])
    # An equal entire source byte stream at the same physical page index is a
    # deterministic page identity observation. This does NOT compare different
    # indices, reconstructed page objects, decoded streams or rendered pixels.
    indices = tuple(
        m.SourcePage.objects.using(using)
        .filter(source_version_id=source.pk)
        .order_by("page_index")
        .values_list("page_index", flat=True)[:500]
    )
    pages = tuple(
        m.SourcePage.objects.using(using)
        .filter(source_version_id__in=[value.pk for value in versions], page_index__in=indices)
        .order_by("page_index", "source_version_id")
        .values_list("source_version_id", "page_index")[:20]
    )
    return ExactSourceMatches(versions, len(matches) > MAX_MATCHES, pages)
