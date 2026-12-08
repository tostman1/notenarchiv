"""Write-first serialized physical inventory updates with optimistic edit protection."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.db.models.deletion import ProtectedError
from django.utils.translation import gettext as _

from apps.catalog.models import PhysicalHierarchyLock, PhysicalLocation, PhysicalStockItem
from apps.catalog.services import EditConflict


def _lock():
    # A persisted singleton, not an insert-only lock: all creates and moves compete
    # on the same row. SQLite obtains its write lock before any transactional read.
    if PhysicalHierarchyLock.objects.filter(pk=1).update(id=F("id")) != 1:
        raise ValidationError(_("Die Archiv-Sperre fehlt. Bitte prüfen Sie die Datenbankmigrationen."))


def _check_type(instance):
    if not isinstance(instance, (PhysicalLocation, PhysicalStockItem)):
        raise TypeError("Only physical inventory records are supported.")


def save_physical_record(instance, *, expected_revision=0):
    """Reload current references under the global lock, validate, then revision CAS.

    Use this service (also dispatched by catalog.save_record), never a direct ORM
    save, for domain writes. Stock correction is explicit and revision-protected;
    it neither modifies digital history nor confirms a content edition.
    """
    _check_type(instance)
    creating = instance._state.adding
    try:
        with transaction.atomic():
            _lock()
            instance.full_clean()
            if creating:
                if expected_revision != 0:
                    raise EditConflict()
                instance.revision = 1
                instance.save(force_insert=True)
            else:
                changed = (
                    type(instance)
                    .objects.filter(pk=instance.pk, revision=expected_revision)
                    .update(revision=F("revision") + 1)
                )
                if not changed:
                    raise EditConflict()
                instance.revision = expected_revision + 1
                instance.save(force_update=True)
    except IntegrityError:
        raise ValidationError(
            _("Speichern nicht möglich. Prüfen Sie doppelte Einträge und gültige Referenzen.")
        ) from None
    return instance


def delete_physical_record(instance, *, expected_revision):
    _check_type(instance)
    try:
        with transaction.atomic():
            _lock()
            if (
                not type(instance)
                .objects.filter(pk=instance.pk, revision=expected_revision)
                .update(revision=F("revision") + 1)
            ):
                raise EditConflict()
            instance.delete()
    except ProtectedError:
        raise ValidationError(_("Diese Stelle oder Zuordnung wird verwendet und kann nicht gelöscht werden.")) from None
