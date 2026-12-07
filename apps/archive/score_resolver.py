"""Score-only selection; reduced and unrelated editions never silently substitute."""

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive.content_contract import ContentResolution, confirmed_content_edition
from apps.archive.content_resolver import Candidate
from apps.archive.edition_services import select_edition
from apps.archive.models import ContentEdition, ScorePreference
from apps.archive.services import ArchiveConflict, _actor
from apps.catalog.models import Arrangement


def resolve_score(
    arrangement_id,
    *,
    score_role="FULL",
    explicit_edition_id=None,
    preferred_edition_id=None,
    using="default",
    verify=True,
):
    if score_role not in ContentEdition.ScoreRole.values:
        raise ValidationError("Select an explicit supported score role.")
    if preferred_edition_id is None:
        preference = (
            ScorePreference.objects.using(using)
            .filter(arrangement_id=arrangement_id, score_role=score_role)
            .order_by("-arrangement_revision")
            .first()
        )
        preferred_edition_id = preference.edition_id if preference else None
    selected = explicit_edition_id if explicit_edition_id is not None else preferred_edition_id
    candidates = (
        ContentEdition.objects.using(using)
        .filter(arrangement_id=arrangement_id, part__isnull=True, score_role=score_role)
        .order_by("pk")
    )
    if selected is not None:
        try:
            selected = UUID(str(selected))
        except (ValueError, TypeError, AttributeError):
            return ContentResolution("UNAVAILABLE", "EXPLICIT" if explicit_edition_id is not None else "ARCHIVE")
        candidates = candidates.filter(pk=selected)
    elif score_role == "FULL":
        candidates = candidates.exclude(notation_completeness="REDUCED")
    ids = list(candidates.values_list("pk", flat=True)[:1001])
    if len(ids) > 1000:
        raise ValidationError("Score edition selection exceeds the supported bound.")
    eligible = []
    for edition_id in ids:
        try:
            confirmed_content_edition(edition_id, using=using, verify=False)
        except (ValidationError, ArchiveConflict):
            continue
        eligible.append(Candidate(edition_id, False))
        if len(eligible) == 2:
            break
    result = select_edition(
        eligible, explicit_assignment_id=explicit_edition_id, preferred_assignment_id=preferred_edition_id
    )
    if result.assignment is None:
        return ContentResolution(result.status, result.origin)
    try:
        content = confirmed_content_edition(result.assignment.pk, using=using, verify=verify)
    except (ValidationError, ArchiveConflict):
        return ContentResolution("UNAVAILABLE", result.origin)
    return ContentResolution(result.status, result.origin, content)


def set_score_preference(arrangement_id, score_role, edition_id, *, actor, expected_revision, using="default"):
    selected = None
    if score_role not in ContentEdition.ScoreRole.values:
        raise ValidationError("Select an explicit supported score role.")
    if edition_id is not None:
        selected = resolve_score(
            arrangement_id, score_role=score_role, explicit_edition_id=edition_id, using=using
        ).edition
        if selected is None:
            raise ValidationError("Select a confirmed score for the exact arrangement and role.")
    with transaction.atomic(using=using):
        if type(expected_revision) is not int or not Arrangement.objects.using(using).filter(
            pk=arrangement_id, revision=expected_revision, active=True, work__active=True
        ).update(revision=F("revision") + 1):
            raise ArchiveConflict()
        actor = _actor(actor, using)
        if (
            selected is not None
            and confirmed_content_edition(selected.edition_id, using=using, verify=False) != selected
        ):
            raise ArchiveConflict()
        return ScorePreference.objects.using(using).create(
            arrangement_id=arrangement_id,
            score_role=score_role,
            edition_id=selected.edition_id if selected else None,
            actor=actor,
            arrangement_revision=expected_revision + 1,
        )
