"""Bounded candidate retrieval and evidence for the authenticated review page."""

from collections import defaultdict

from django.db.models import Exists, F, OuterRef, Q, Subquery
from django.utils.translation import gettext_lazy as _

from apps.archive import models as m
from apps.catalog.models import Part
from core.document_assessment import ALGORITHM, WINDOW_PAGES
from core.visual_similarity import compare

ANCHORS = 4
HITS_PER_ANCHOR = 32
DOCUMENT_LIMIT = 8
REPEAT_LIMIT = 16
METADATA_LIMIT = 128
VISIBLE_REVIEW_STATES = ("PENDING", "APPROVAL_REQUESTED", "CONFIRMED")

LABELS = {
    "ROTATED": _("PDF-Seitendrehung vorhanden. Ausrichtung im Original prüfen."),
    "PDF_CROP_BOX": _("PDF-Anzeigerahmen weicht vom Medienrahmen ab. Auf abgeschnittene Notation prüfen."),
    "UNEVEN_BACKGROUND": _("Helligkeit des Papiers schwankt. Helle Zeichen im Original vergleichen."),
    "LOCAL_SHADOW": _("Dunkler Bereich im Hintergrund. Schatten oder Seiteninhalt visuell unterscheiden."),
    "WHITE_RENDER": _("Die Stichprobe ist weiß. Original vor einer Leermeldung vollständig prüfen."),
    "VERY_LOW_COVERAGE": _(
        "Wenig sichtbarer Inhalt. Pausen, einzelne Zeichen und blasse Notation können vorhanden sein."
    ),
    "INK_AT_EDGE": _("Sichtbare Spuren bis nahe an den Seitenrand. Auf bereits fehlende Zeichen prüfen."),
    "UNEVEN_MARGINS": _("Große oder ungleichmäßige Ränder. Papiergrenze und Inhalt visuell prüfen."),
    "WEAK_CONTRAST": _("Geringer gemessener Kontrast zwischen Spuren und Hintergrund."),
    "FAINT_MARKS": _("Helle Spuren am Original prüfen, insbesondere Vorzeichen und Handschrift."),
    "ISOLATED_MARKS": _("Viele isolierte dunkle Punkte. Störungen von musikalischen Zeichen unterscheiden."),
    "SOFT_EDGES": _("Weiche Kanten gemessen. Auf Unschärfe oder schwache dünne Linien prüfen."),
    "STAFF_SKEW": _("Mehrere Linien deuten auf Schräglage hin. Drehung anhand der Notensysteme prüfen."),
    "LOW_SOURCE_DPI": _(
        "Das seitenfüllende Originalbild liegt unter 150 dpi. Feine Zeichen in der Vollansicht prüfen."
    ),
    "UNASSESSED": _("Die Seite konnte innerhalb der Analysegrenzen nicht beurteilt werden."),
}
SCORE_ROLES = {
    "FULL": _("Vollpartitur"),
    "CONDENSED": _("Kurzpartitur"),
    "DIRECTION": _("Direktionsstimme"),
    "STUDY": _("Studienpartitur"),
    "REDUCTION": _("Klavierauszug"),
    "OTHER": _("Weitere Partiturart"),
}
MANUAL_STATES = {"UNKNOWN": _("Unklar"), "BLANK": _("Leer"), "CONTENT": _("Inhalt")}


def _metadata(files):
    """Return bounded confirmation evidence for each exact visible source."""
    newer_edition = m.ContentEditionRevision.objects.filter(
        edition_id=OuterRef("revision__edition_id"), number__gt=OuterRef("revision__number")
    )
    newer_logical = m.LogicalPageRevision.objects.filter(
        logical_page_id=OuterRef("logical_page_revision__logical_page_id"),
        number__gt=OuterRef("logical_page_revision__number"),
    )
    newer_region = m.PageRegionRevision.objects.filter(
        region_id=OuterRef("logical_page_revision__region_revision__region_id"),
        number__gt=OuterRef("logical_page_revision__region_revision__number"),
    )
    current = m.ContentReference.objects.filter(
        ~Exists(newer_edition),
        ~Exists(newer_logical),
        ~Exists(newer_region) | Q(logical_page_revision__processed_selection__isnull=False),
        Q(revision__edition__part__isnull=True)
        | Q(revision__edition__part__active=True, revision__edition__part__instrument__active=True),
        file_revision=F("archive_file__revision"),
        revision__edition__arrangement__active=True,
        revision__edition__arrangement__work__active=True,
        revision__inspections__confirmation__isnull=False,
    )
    result, incomplete = {}, set()
    for file_id in files:
        legacy = list(
            m.ArchiveAssignment.objects.usable()
            .filter(archive_file_id=file_id)
            .select_related("archive_file", "part__instrument")
            .order_by("pk")[: METADATA_LIMIT + 1]
        )
        processed = m.ProcessedSelection.objects.filter(
            logical_revision_id=OuterRef("logical_page_revision_id"),
            page__enhancement__derivative_id=OuterRef("archive_file_id"),
            page__enhancement__request__source_id=file_id,
            page__source_page__source_version_id=OuterRef("archive_file__source_version_id"),
            page__publication__state="APPLIED",
            page__publication__intent__state="APPLIED",
        )
        references = current.filter(
            Q(archive_file_id=file_id)
            | (
                Q(
                    archive_file__derived_from_id=file_id,
                    archive_file__kind="DERIVATIVE",
                    archive_file__root_kind="PROCESSED",
                    archive_file__publication_state="AVAILABLE",
                    archive_file__review_state__in=VISIBLE_REVIEW_STATES,
                )
                & Exists(processed)
            )
        )
        parts = list(
            references.filter(revision__edition__part__isnull=False)
            .values_list("revision__edition__arrangement_id", "revision__edition__part_id")
            .order_by("revision__edition__arrangement_id", "revision__edition__part_id")
            .distinct()[: METADATA_LIMIT + 1]
        )
        scores = list(
            references.filter(revision__edition__part__isnull=True)
            .values_list("revision__edition_id", "revision__edition__score_role", "revision__edition__score_pitch")
            .order_by("revision__edition_id")
            .distinct()[: METADATA_LIMIT + 1]
        )
        if any(len(rows) > METADATA_LIMIT for rows in (legacy, parts, scores)):
            incomplete.add(file_id)
        known = {
            ("part", row.archive_file.arrangement_id, row.part_id): str(row.part) for row in legacy[:METADATA_LIMIT]
        }
        parts = parts[:METADATA_LIMIT]
        labels = Part.objects.select_related("instrument").in_bulk({part for _, part in parts})
        known.update({("part", arrangement, part): str(labels[part]) for arrangement, part in parts})
        for edition, role, pitch in scores[:METADATA_LIMIT]:
            pitch_label = {"CONCERT": _("klingend"), "TRANSPOSING": _("transponierend")}.get(pitch)
            known[("score", edition)] = f"{SCORE_ROLES[role]} · {pitch_label}" if pitch_label else SCORE_ROLES[role]
        result[file_id] = known
    return result, incomplete


def _match(left, right):
    if left.fingerprint is None or right.fingerprint is None or abs(left.aspect_bucket - right.aspect_bucket) > 2:
        return None
    outcome = compare(left.fingerprint, right.fingerprint)
    return outcome if outcome and outcome.similar else None


def _observed_pair(left, right, outcome):
    return {
        "left": left.page + 1,
        "right": right.page + 1,
        "detail_difference": round(outcome.detail_difference * 100, 1),
        "notation_difference": round(outcome.notation_difference * 100, 1),
        "left_geometry": left.measurements.get("size_mm", []),
        "right_geometry": right.measurements.get("size_mm", []),
        "left_warnings": [LABELS[code] for code in left.warnings if code in LABELS],
        "right_warnings": [LABELS[code] for code in right.warnings if code in LABELS],
    }


def _repetitions(rows):
    observed = []
    preceding = defaultdict(list)
    for row in rows:
        if row.fingerprint is None:
            continue
        band = preceding[row.aspect_bucket]
        # Compare first two and last two preceding pages per geometry band.
        for other in band if len(band) <= 4 else band[:2] + band[-2:]:
            if match := _match(other, row):
                observed.append(_observed_pair(other, row, match))
                if len(observed) >= REPEAT_LIMIT:
                    return observed
        band.append(row)
    return observed


def _geometry_warnings(rows):
    sizes = {tuple(row.measurements.get("size_mm", ())) for row in rows}
    orientations = {row.measurements.get("pdf_rotation") for row in rows if "pdf_rotation" in row.measurements}
    result = []
    if len(sizes) > 1:
        result.append(_("Unterschiedliche Seitengrößen. Mischformate oder einen Wechsel der Vorlage prüfen."))
    if len(orientations) > 1:
        result.append(_("Unterschiedliche PDF-Drehungen. Ausrichtung über die Seitenfolge prüfen."))
    for code in ("LOW_SOURCE_DPI", "WEAK_CONTRAST", "SOFT_EDGES", "UNEVEN_BACKGROUND"):
        affected = sum(code in row.warnings for row in rows)
        if 0 < affected < len(rows):
            result.append(_("Seitenspezifischer Qualitätsunterschied") + " · " + LABELS[code])
    return result


def _candidates(file, rows, evidence):
    eligible = m.ArchiveFile.objects.filter(
        source_version_id=OuterRef("source_version_id"),
        kind="BASE",
        root_kind="CLEAN",
        publication_state="AVAILABLE",
        review_state__in=VISIBLE_REVIEW_STATES,
        publication_operation__state="APPLIED",
        publication_operation__intent__state="APPLIED",
    )
    index = evidence.exclude(source_version__sha256=file.sha256).filter(Exists(eligible))
    anchors = [row for row in rows if row.fingerprint is not None]
    indexes = sorted({step * (len(anchors) - 1) // (ANCHORS - 1) for step in range(ANCHORS)}) if anchors else []
    matches = defaultdict(dict)
    truncated = False
    for anchor in (anchors[position] for position in indexes):
        hits = list(
            index.filter(
                aspect_bucket__in=range(anchor.aspect_bucket - 2, anchor.aspect_bucket + 3),
                vertical_bucket__range=(anchor.vertical_bucket - 2, anchor.vertical_bucket + 2),
            ).order_by("aspect_bucket", "vertical_bucket", "pk")[: HITS_PER_ANCHOR + 1]
        )
        truncated |= len(hits) > HITS_PER_ANCHOR
        for hit in hits[:HITS_PER_ANCHOR]:
            if measured := _match(anchor, hit):
                matches[hit.source_version_id][(anchor.page, hit.page)] = (anchor, hit, measured)
    ranked = sorted(matches, key=lambda version: (-len({left for left, _ in matches[version]}), str(version)))
    return ranked[:DOCUMENT_LIMIT], matches, truncated or len(ranked) > DOCUMENT_LIMIT


def review(file, *, start=0):
    evidence = m.PageAssessment.objects.filter(algorithm=ALGORITHM)
    total = len(file.source_version.page_info)
    end = min(start + WINDOW_PAGES, total)
    window = evidence.filter(page__gte=start, page__lt=end)
    rows = list(window.filter(source_version=file.source_version).order_by("page"))
    latest_classification = m.SourcePageClassification.objects.filter(
        source_page_id=OuterRef("pk"), source_sha256=file.sha256
    ).order_by("-created_at", "-pk")
    manual = dict(
        m.SourcePage.objects.filter(source_version_id=file.source_version_id, page_index__gte=start, page_index__lt=end)
        .annotate(manual_state=Subquery(latest_classification.values("classification")[:1]))
        .values_list("page_index", "manual_state")
    )
    ranked, anchors, truncated = _candidates(file, rows, evidence)
    eligible = (
        m.ArchiveFile.objects.filter(
            source_version_id__in=ranked,
            kind="BASE",
            root_kind="CLEAN",
            publication_state="AVAILABLE",
            review_state__in=VISIBLE_REVIEW_STATES,
            publication_operation__state="APPLIED",
            publication_operation__intent__state="APPLIED",
        )
        .select_related("source_version__source_file", "arrangement__work")
        .order_by("source_version_id", "pk")
    )
    files = {}
    for candidate in eligible[: 2 * DOCUMENT_LIMIT]:
        files.setdefault(candidate.source_version_id, candidate)
    metadata, incomplete = _metadata([file.pk, *(other.pk for other in files.values())])
    first = metadata[file.pk]
    documents = []
    for version_id in ranked:
        if version_id not in files:
            continue
        candidate = files[version_id]
        other_total = len(candidate.source_version.page_info)
        compared = {row.page: row for row in window.filter(source_version_id=version_id).order_by("page")}
        matched = anchors[version_id]
        aligned = 0
        for source in rows:
            other = compared.get(source.page)
            if other and (outcome := _match(source, other)):
                aligned += 1
                matched[(source.page, other.page)] = (source, other, outcome)
        # Repeated, nearly identical pages can produce ambiguous off-diagonal hits.
        possible_order_change = any((left != right and (left, left) not in matched) for left, right in matched)
        second = metadata[candidate.pk]
        metadata_complete = file.pk not in incomplete and candidate.pk not in incomplete
        known_difference = bool(
            (file.arrangement_id and candidate.arrangement_id and file.arrangement_id != candidate.arrangement_id)
            or (metadata_complete and first and second and first.keys() != second.keys())
        )
        documents.append(
            {
                "file": candidate,
                "known_difference": known_difference,
                "metadata": list(second.values()),
                "pages": other_total,
                "assessed": len(compared),
                "aligned": aligned,
                "full_ordered": bool(total == other_total == aligned and metadata_complete and not known_difference),
                "possible_order_change": possible_order_change,
                "pairs": [
                    _observed_pair(*pair)
                    for key, pair in sorted(matched.items(), key=lambda item: (item[0][0] == item[0][1], item[0]))[:12]
                ],
            }
        )
    return {
        "total": total,
        "assessed": sum("UNASSESSED" not in row.warnings for row in rows),
        "cached": len(rows),
        "first": start + 1,
        "end": end,
        "window_size": end - start,
        "candidates": documents,
        "truncated": truncated or bool(incomplete),
        "repetitions": _repetitions(rows),
        "metadata": list(first.values()),
        "geometry_notes": _geometry_warnings(rows),
        "pages": [
            {
                "number": row.page + 1,
                "manual_classification": MANUAL_STATES.get(manual.get(row.page)),
                "measurements": row.measurements,
                "warnings": [LABELS[code] for code in row.warnings if code in LABELS],
            }
            for row in rows
        ],
    }
