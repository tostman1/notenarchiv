"""Read-only byte-identity observations, never musical or edition identity."""

from dataclasses import dataclass

from apps.archive import models as m

MAX_MATCHES = 20


@dataclass(frozen=True)
class ExactSourceMatches:
    versions: tuple
    truncated: bool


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
    return ExactSourceMatches(tuple(matches[:MAX_MATCHES]), len(matches) > MAX_MATCHES)
