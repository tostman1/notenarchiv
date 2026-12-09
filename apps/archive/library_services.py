"""One read-only library/completeness engine; candidates never become assignments."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Exists, F, OuterRef, Q
from django.utils.translation import gettext_lazy as _

from apps.archive import models as m
from apps.catalog.collection_services import current_associations
from apps.catalog.duration import effective_duration
from apps.catalog.models import Arrangement, ExpectedPart, Work, WorkAlias, normalized
from core import preview

LABELS = {
    "UNKNOWN": _("Erwartung unbekannt"),
    "NOT_REQUIRED": _("Nicht erforderlich"),
    "AVAILABLE": _("Bestätigt verfügbar laut Archivstatus"),
    "UNREVIEWED": _("Ungeprüft"),
    "MISSING": _("Fehlend"),
    "COMPLETE": _("Erforderliche Stimmen bestätigt"),
    "INCOMPLETE": _("Erforderliche Stimmen fehlen oder sind ungeprüft"),
}


def pending_files():
    return m.ArchiveFile.objects.filter(review_state__in=["PENDING", "REJECTED", "APPROVAL_REQUESTED"])


def _selected(value):
    if not value:
        return ()
    return (value,) if isinstance(value, str) or hasattr(value, "pk") else value


def _ids(values, key):
    return [getattr(item, "pk", item) for item in _selected(values.get(key))]


def _part_filter(values):
    conditions = Q()
    if instruments := _ids(values, "instrument"):
        conditions &= Q(part__instrument_id__in=instruments)
    if parts := _ids(values, "part"):
        conditions &= Q(part_id__in=parts)
    if clefs := _selected(values.get("clef")):
        conditions &= Q(part__instrument__clef__in=clefs)
    if keys := _selected(values.get("transposition")):
        conditions &= Q(part__instrument__transposition_key__in=keys)
    return Q(part__active=True, part__instrument__active=True) & conditions if conditions else conditions


def _range(query, values, field, prefix):
    limits = {
        f"{field}__{operator}": values[key]
        for key, operator in ((prefix + "_min", "gte"), (prefix + "_max", "lte"))
        if values.get(key) is not None
    }
    if values.get(prefix + "_unknown"):
        unknown = Q(**{field + "__isnull": True})
        return query.filter(Q(**limits) | unknown if limits else unknown)
    return query.filter(**limits)


def _metadata(query, values):
    links = Work.classifications.through.objects.filter(work_id=OuterRef("work_id"))
    memberships = current_associations("membership").filter(work_id=OuterRef("work_id"), collection__active=True)
    relationships = current_associations("relationship").filter(parent__active=True, component__active=True)
    children = relationships.filter(parent_id=OuterRef("work_id")).filter(
        Q(parent_arrangement_id=OuterRef("pk")) | Q(parent_arrangement__isnull=True)
    )
    parents = relationships.filter(component_id=OuterRef("work_id")).filter(
        Q(component_arrangement_id=OuterRef("pk")) | Q(component_arrangement__isnull=True)
    )
    if values.get("q"):
        text = normalized(values["q"])
        query = query.filter(
            Q(work__title_key__contains=text)
            | Q(work__composer_key__contains=text)
            | Q(arranger_key__contains=text)
            | Q(edition_key__contains=text)
            | Q(publisher_key__contains=text)
            | Q(identifier_key__contains=text)
            | Exists(WorkAlias.objects.filter(work_id=OuterRef("work_id"), alias_key__contains=text, active=True))
            | Exists(
                current_associations("alternative_title").filter(work_id=OuterRef("work_id"), title_key__contains=text)
            )
            | Exists(links.filter(classification__name_key__contains=text))
            | Exists(
                memberships.filter(Q(collection__title_key__contains=text) | Q(original_song_number__icontains=text))
            )
            | Exists(children.filter(component__title_key__contains=text))
            | Exists(parents.filter(parent__title_key__contains=text))
        )
    for field in ("category", "genre", "tag"):
        if identifiers := _ids(values, field):
            if field == "tag" and values.get("all_tags"):
                for identifier in identifiers:
                    query = query.filter(Exists(links.filter(classification_id=identifier)))
            else:
                query = query.filter(Exists(links.filter(classification_id__in=identifiers)))
    if collections := _ids(values, "collection"):
        query = query.filter(Exists(memberships.filter(collection_id__in=collections)))
    if kinds := _selected(values.get("relationship")):
        query = query.filter(Exists(children.filter(kind__in=kinds)) | Exists(parents.filter(kind__in=kinds)))
    if values.get("publisher"):
        query = query.filter(publisher_key__contains=normalized(values["publisher"]))
    query = _range(query.annotate(effective_seconds=effective_duration()), values, "effective_seconds", "duration")
    return _range(query, values, "publication_year", "year")


def search(values):
    query = Arrangement.objects.filter(active=True, work__active=True).select_related("work")
    query = _metadata(query, values)
    if arrangements := _ids(values, "arrangement"):
        query = query.filter(pk__in=arrangements)
    confirmed = m.ArchiveAssignment.objects.usable().filter(archive_file__arrangement_id=OuterRef("pk"))
    # Current controlled proposals and immutable recognition candidates are distinct.
    proposed = Q(current_proposal__arrangement_id=OuterRef("pk"))
    recognized = Q(current_proposal__isnull=True, candidates__proposed_arrangement_id=OuterRef("pk"))
    if part_filter := _part_filter(values):
        confirmed = confirmed.filter(part_filter)
        proposed &= Q(current_proposal__parts__in=m.ProposalPart.objects.filter(part_filter))
        recognized &= Q(candidates__parts__in=m.CandidatePart.objects.filter(part_filter))
    pending = pending_files().filter(proposed | recognized)
    material_filter = Q()
    if documents := _selected(values.get("document")):
        material_filter &= Q(root_kind__in=documents)
    if folders := _ids(values, "folder"):
        material_filter &= Q(source_version__source_file__folder_id__in=folders)
    if material_filter:
        pending = pending.filter(material_filter)
        archive_files = m.ArchiveFile.objects.filter(material_filter).values("pk")
        confirmed = confirmed.filter(archive_file_id__in=archive_files)
    if material_filter or part_filter:
        applicable = Exists(confirmed) | Exists(pending)
        if not material_filter:
            applicable |= Exists(ExpectedPart.objects.filter(arrangement_id=OuterRef("pk")).filter(part_filter))
        query = query.filter(applicable)
    query = query.annotate(
        has_confirmed=Exists(confirmed),
        has_pending=Exists(pending),
        has_uncertain=Exists(pending.filter(candidate_state__in=["UNKNOWN", "CONFLICT"])),
    )
    if reviews := _selected(values.get("review")):
        status = {"CONFIRMED": "has_confirmed", "PENDING": "has_pending", "UNCERTAIN": "has_uncertain"}
        query = query.filter(Q.create([(status[item], True) for item in reviews], connector=Q.OR))
    expected = ExpectedPart.objects.filter(arrangement_id=OuterRef("pk"), required=True)
    exact_confirmed = m.ArchiveAssignment.objects.usable().filter(
        archive_file__arrangement_id=OuterRef("arrangement_id"), part_id=OuterRef("part_id")
    )
    missing = expected.annotate(available=Exists(exact_confirmed)).filter(available=False)
    query = query.annotate(has_required=Exists(expected), has_missing=Exists(missing))
    if completeness := _selected(values.get("completeness")):
        options = {
            "UNKNOWN": Q(expectations_defined=False),
            "NOT_REQUIRED": Q(expectations_defined=True, has_required=False),
            "COMPLETE": Q(expectations_defined=True, has_required=True, has_missing=False),
            "INCOMPLETE": Q(expectations_defined=True, has_missing=True),
        }
        query = query.filter(Q.create([options[item] for item in completeness], connector=Q.OR))
    ordering = {
        "title_desc": "-work__title_key",
        "composer": "work__composer_key",
        "duration_asc": F("effective_seconds").asc(nulls_last=True),
        "duration_desc": F("effective_seconds").desc(nulls_last=True),
    }
    return query.order_by(
        ordering.get(values.get("sort"), "work__title_key"), "work__title_key", "arranger_key", "edition_key", "pk"
    )


def completeness(arrangement):
    if not arrangement.expectations_defined:
        return "UNKNOWN"
    if not arrangement.has_required:
        return "NOT_REQUIRED"
    return "INCOMPLETE" if arrangement.has_missing else "COMPLETE"


def part_rows(arrangement):
    expected = {entry.part_id: entry for entry in arrangement.expected_parts.select_related("part__instrument")}
    confirmed = list(
        m.ArchiveAssignment.objects.usable()
        .filter(archive_file__arrangement=arrangement)
        .select_related("part__instrument", "archive_file")
    )
    pending = pending_files().filter(
        Q(current_proposal__arrangement=arrangement)
        | Q(current_proposal__isnull=True, candidates__proposed_arrangement=arrangement)
    )
    proposals = list(
        m.ProposalPart.objects.filter(
            proposal__archive_file__in=pending,
            proposal__arrangement=arrangement,
            proposal_id=F("proposal__archive_file__current_proposal_id"),
        ).select_related("part__instrument")
    )
    candidates = list(
        m.CandidatePart.objects.filter(
            candidate__archive_file__in=pending,
            candidate__proposed_arrangement=arrangement,
            candidate__archive_file__current_proposal__isnull=True,
        ).select_related("part__instrument")
    )
    preferences = list(m.PreferredEdition.objects.filter(arrangement=arrangement).select_related("part__instrument"))
    withdrawn = list(
        m.ArchiveAssignment.objects.filter(archive_file__arrangement=arrangement)
        .filter(Q(state="WITHDRAWN") | Q(archive_file__review_state="WITHDRAWN"))
        .select_related("part__instrument")
    )
    parts = {
        entry.part_id: entry.part
        for entry in [*expected.values(), *confirmed, *proposals, *candidates, *preferences, *withdrawn]
    }
    available = {entry.part_id for entry in confirmed}
    unreviewed = {entry.part_id for entry in [*proposals, *candidates]}
    rows = []
    for identifier, part in parts.items():
        expectation = expected.get(identifier)
        expectation_state = (
            "UNKNOWN"
            if not arrangement.expectations_defined
            else ("REQUIRED" if expectation and expectation.required else "NOT_REQUIRED")
        )
        material = "AVAILABLE" if identifier in available else "UNREVIEWED" if identifier in unreviewed else "MISSING"
        rows.append(
            {
                "part": part,
                "expectation": expectation_state,
                "state": material,
                "label": LABELS[material],
                "optional": bool(expectation and not expectation.required),
                "confirmed_count": sum(entry.part_id == identifier for entry in confirmed),
                "pending_count": sum(entry.part_id == identifier for entry in [*proposals, *candidates]),
                "withdrawn_count": sum(entry.part_id == identifier for entry in withdrawn),
            }
        )
    return sorted(
        rows,
        key=lambda row: (
            row["part"].instrument.name_key,
            row["part"].instrument.transposition_key,
            row["part"].instrument.clef,
            row["part"].code_key,
        ),
    )


def verify_file(file, *, using=None, verify_source=None):
    """Read-only actual-byte verification of one eligible displayed edition."""
    using = using or file._state.db or "default"
    if not m.ArchiveFile.objects.using(using).usable().filter(pk=file.pk).exists():
        return False
    if verify_source is not None:
        return verify_source(file)
    return verify_publication(file, using=using)


def verify_publication(file, *, using=None):
    """Verify published bytes/receipt without implying musical whole-file approval."""
    using = using or file._state.db or "default"
    if (
        not m.ArchiveFile.objects.using(using)
        .filter(pk=file.pk, revision=file.revision, publication_state="AVAILABLE")
        .exclude(review_state__in=["REJECTED", "WITHDRAWN"])
        .exists()
    ):
        return False
    try:
        file.full_clean()
        operation = file.publication_operation
        if (
            operation.intent.result != operation.expected_receipt
            or operation.intent.payload != operation.effect_payload
        ):
            return False
        preview.snapshot(
            settings.CURATED_DIR if file.root_kind == "CLEAN" else settings.PROCESSED_DIR,
            file.relative_path,
            maximum=min(settings.PDF_MAX_BYTES, 104_857_600),
            sha256=file.sha256,
            size=file.byte_size,
        )
    except (ValidationError, ValueError, OSError):
        return False
    return True


def verify_processed_publication(file, operation):
    """Verify a pinned derivative receipt and its original path independently of review state."""
    if (
        file.root_kind != "PROCESSED"
        or operation.archive_file_id != file.pk
        or operation.target_root != file.root_kind
        or operation.state != "APPLIED"
    ):
        return False
    try:
        operation.clean()
        preview.snapshot(
            settings.PROCESSED_DIR,
            operation.target_path,
            maximum=min(settings.PDF_MAX_BYTES, 104_857_600),
            sha256=file.sha256,
            size=file.byte_size,
        )
    except (ValidationError, ValueError, OSError):
        return False
    return True
