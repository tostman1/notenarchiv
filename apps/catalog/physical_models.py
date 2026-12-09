"""WP-58 (CAT-07): physical archive locations and stock identities.

Locations form a bounded, cycle-safe hierarchy of building, room, cabinet,
shelf, compartment, folder and box. Stock items reference existing catalog
identities (work, optional arrangement, playable part or explicit score role)
and optionally an exact digital content edition. A digital association never
confers confirmation, and a physical-only score remains valid without a PDF.
No lending, second musical catalog or inferred stock lives in this module.
"""

from django.apps import apps
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Arrangement, Identity, Part, Work

MAX_LOCATION_DEPTH = 12
MAX_LOCATION_SUBTREE = 10000
SCORE_CHOICES = [
    ("FULL", _("Gesamtpartitur")),
    ("CONDENSED", _("Kurzpartitur")),
    ("DIRECTION", _("Direktionsstimme")),
    ("STUDY", _("Studienpartitur")),
    ("REDUCTION", _("Klavierauszug")),
    ("OTHER", _("Andere Partiturrolle")),
]
SCORE_ROLES = [value for value, _label in SCORE_CHOICES]


class PhysicalHierarchyLock(models.Model):
    """Persisted singleton seeded by migration; UPDATE is the first write statement."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="catalog_physical_lock_singleton")]


def _load(model, pk, field, message):
    try:
        return model.objects.get(pk=pk)
    except model.DoesNotExist:
        raise ValidationError({field: message}) from None


class PhysicalLocation(Identity):
    """One node of the configurable physical hierarchy, never a musical identity."""

    class Kind(models.TextChoices):
        BUILDING = "BUILDING", _("Gebäude")
        ROOM = "ROOM", _("Raum")
        CABINET = "CABINET", _("Schrank")
        SHELF = "SHELF", _("Regal")
        COMPARTMENT = "COMPARTMENT", _("Fach")
        FOLDER = "FOLDER", _("Ordner")
        BOX = "BOX", _("Kiste")

    kind = models.CharField(max_length=16, choices=Kind.choices, verbose_name=_("Art"))
    name = models.CharField(max_length=200, verbose_name=_("Bezeichnung"))
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("Übergeordnete Stelle"),
    )
    name_key = models.CharField(max_length=400, editable=False)
    normalized_fields = {"name_key": "name"}

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["parent", "name_key"], name="catalog_unique_location_sibling"),
            models.UniqueConstraint(
                fields=["name_key"], condition=Q(parent__isnull=True), name="catalog_unique_location_root"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=["BUILDING", "ROOM", "CABINET", "SHELF", "COMPARTMENT", "FOLDER", "BOX"]),
                name="catalog_location_valid_kind",
            ),
            models.CheckConstraint(condition=~Q(name_key=""), name="catalog_location_nonempty"),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.name} · {str(self.pk)[:8]}"

    def ancestors(self):
        """Bounded ancestor chain starting at the root; a cycle cannot terminate the walk."""
        chain, current_id, seen = [], self.parent_id, {self.pk}
        while current_id is not None and len(chain) < MAX_LOCATION_DEPTH - 1:
            current = _load(type(self), current_id, "parent", _("Die übergeordnete Stelle fehlt."))
            if current.pk in seen:
                raise ValidationError({"parent": _("Die Hierarchie enthält einen Kreis.")})
            chain.append(current)
            seen.add(current.pk)
            current_id = current.parent_id
        if current_id is not None:
            raise ValidationError({"parent": _("Die Hierarchie ist zu tief.")})
        return list(reversed(chain))

    def display_path(self):
        return " / ".join([item.name for item in self.ancestors()] + [self.name])

    def clean(self):
        super().clean()
        self._validate_kind()
        self._validate_parent()
        self._validate_sibling_name()

    def _validate_kind(self):
        if self.kind not in self.Kind.values:
            raise ValidationError({"kind": _("Bitte wählen Sie eine gültige Art der Stelle.")})

    def _validate_parent(self):
        if self.parent_id == self.pk:
            raise ValidationError({"parent": _("Eine Stelle kann nicht in sich selbst eingebettet werden.")})
        chain = self.ancestors()
        if chain:
            self._validate_link(chain[-1].kind, self.kind)
        # Breadth-first, bounded by both depth and count; includes all moved descendants.
        frontier, seen, depth = [self.pk], {self.pk}, len(chain) + 1
        if depth > MAX_LOCATION_DEPTH:
            raise ValidationError({"parent": _("Die Hierarchie ist zu tief.")})
        while frontier:
            children = list(
                type(self)
                .objects.filter(parent_id__in=frontier)
                .values_list("pk", "kind", "parent_id")[: MAX_LOCATION_SUBTREE + 1]
            )
            if not children:
                break
            depth += 1
            if depth > MAX_LOCATION_DEPTH or len(seen) + len(children) > MAX_LOCATION_SUBTREE:
                raise ValidationError({"parent": _("Die Hierarchie überschreitet die zulässige Tiefe oder Größe.")})
            if any(pk in seen for pk, _kind, _parent in children):
                raise ValidationError({"parent": _("Die Hierarchie enthält einen Kreis.")})
            if frontier == [self.pk]:
                for _pk, kind, _parent in children:
                    self._validate_link(self.kind, kind)
            frontier = [pk for pk, _kind, _parent in children]
            seen.update(frontier)

    @staticmethod
    def _validate_link(parent_kind, child_kind):
        # Skips are allowed. Folders/boxes may nest as containers, but cannot
        # contain any structural location. Every kind may be a root.
        order = {"BUILDING": 0, "ROOM": 1, "CABINET": 2, "SHELF": 3, "COMPARTMENT": 4, "FOLDER": 5, "BOX": 5}
        if (
            parent_kind not in order
            or child_kind not in order
            or (order[child_kind] <= order[parent_kind] and not order[child_kind] == order[parent_kind] == 5)
        ):
            raise ValidationError({"parent": _("Diese Arten können nicht ineinander eingeordnet werden.")})

    def _validate_sibling_name(self):
        if not self.name_key:
            return
        siblings = PhysicalLocation.objects.filter(name_key=self.name_key).exclude(pk=self.pk)
        if self.parent_id is None:
            siblings = siblings.filter(parent__isnull=True)
        else:
            siblings = siblings.filter(parent_id=self.parent_id)
        if siblings.exists():
            raise ValidationError({"name": _("Diese Bezeichnung ist in der übergeordneten Stelle bereits vergeben.")})


class PhysicalStockItem(Identity):
    """Explicitly recorded physical stock; acquisition data is independent of digital content."""

    inventory_id = models.CharField(max_length=100, verbose_name=_("Inventarnummer"))
    inventory_key = models.CharField(max_length=200, editable=False)
    location = models.ForeignKey(
        PhysicalLocation, on_delete=models.PROTECT, related_name="stock_items", verbose_name=_("Standort")
    )
    work = models.ForeignKey(
        "catalog.Work", on_delete=models.PROTECT, related_name="physical_stock", verbose_name=_("Werk")
    )
    arrangement = models.ForeignKey(
        "catalog.Arrangement",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="physical_stock",
        verbose_name=_("Arrangement"),
    )
    part = models.ForeignKey(
        "catalog.Part",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="physical_stock",
        verbose_name=_("Spielbare Stimme"),
    )
    score_role = models.CharField(
        max_length=16,
        choices=SCORE_CHOICES,
        blank=True,
        default="",
        verbose_name=_("Partiturrolle"),
    )
    content_edition = models.ForeignKey(
        "archive.ContentEdition",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="physical_stock",
        verbose_name=_("Digitale Fassung (optional)"),
    )
    available_count = models.PositiveIntegerField(default=0, verbose_name=_("Verfügbare Kopien"))
    missing_count = models.PositiveIntegerField(default=0, verbose_name=_("Fehlende Kopien"))
    damaged_count = models.PositiveIntegerField(default=0, verbose_name=_("Beschädigte Kopien"))
    condition = models.CharField(max_length=200, blank=True, verbose_name=_("Zustand"))
    acquisition_date = models.DateField(null=True, blank=True, verbose_name=_("Erwerbungsdatum"))
    acquisition_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, verbose_name=_("Erwerbskosten")
    )
    notes = models.TextField(max_length=2000, blank=True, verbose_name=_("Notizen"))
    normalized_fields = {"inventory_key": "inventory_id"}

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["inventory_key"], name="catalog_unique_inventory"),
            models.CheckConstraint(
                condition=(Q(arrangement__isnull=False) | Q(part__isnull=True, score_role="")),
                name="catalog_stock_identity",
            ),
            models.CheckConstraint(
                condition=Q(part__isnull=True) | Q(score_role=""),
                name="catalog_stock_part_or_score",
            ),
            models.CheckConstraint(
                condition=Q(score_role="") | Q(score_role__in=SCORE_ROLES), name="catalog_stock_score_role"
            ),
            models.CheckConstraint(condition=~Q(inventory_key=""), name="catalog_stock_nonempty_inventory"),
            models.CheckConstraint(
                condition=Q(available_count__gte=0) & Q(missing_count__gte=0) & Q(damaged_count__gte=0),
                name="catalog_stock_counts",
            ),
            models.CheckConstraint(
                condition=Q(acquisition_cost__isnull=True) | Q(acquisition_cost__gte=0),
                name="catalog_stock_cost",
            ),
        ]

    def __str__(self):
        return f"{self.inventory_id} · {self.work.title} · {self.location.name} · {str(self.pk)[:8]}"

    def clean(self):
        super().clean()
        previous = type(self).objects.filter(pk=self.pk).first() if (not self._state.adding and self.pk) else None
        self._validate_identity(previous)

    def _validate_identity(self, previous):
        if self.work_id is None:
            raise ValidationError({"work": _("Bitte wählen Sie das vorhandene Werk.")})
        if self.arrangement_id is None and (self.part_id is not None or self.score_role):
            raise ValidationError({"arrangement": _("Wählen Sie das Arrangement, zu dem die Fassung gehört.")})
        if self.part_id is not None and self.score_role:
            raise ValidationError({"part": _("Wählen Sie entweder die spielbare Stimme oder eine Partiturrolle.")})
        self._validate_catalog_references(previous)
        self._validate_content_edition()

    def _validate_catalog_references(self, previous):
        if self.work_id is not None:
            work = _load(Work, self.work_id, "work", _("Das gewählte Werk ist nicht mehr vorhanden."))
            if (previous is None or previous.work_id != self.work_id) and not work.active:
                raise ValidationError({"work": _("Wählen Sie ein aktives Werk.")})
        if self.arrangement_id is not None:
            arrangement = _load(
                Arrangement, self.arrangement_id, "arrangement", _("Das gewählte Arrangement ist nicht mehr vorhanden.")
            )
            if arrangement.work_id != self.work_id:
                raise ValidationError({"arrangement": _("Das Arrangement gehört nicht zum gewählten Werk.")})
            if (previous is None or previous.arrangement_id != self.arrangement_id) and not arrangement.active:
                raise ValidationError({"arrangement": _("Wählen Sie ein aktives Arrangement.")})
        if self.part_id is not None:
            part = _load(Part, self.part_id, "part", _("Die gewählte Stimme ist nicht mehr vorhanden."))
            if (previous is None or previous.part_id != self.part_id) and not (part.active and part.instrument.active):
                raise ValidationError({"part": _("Wählen Sie eine aktive Stimme mit aktiver Instrumentenvariante.")})

    def _validate_content_edition(self):
        if self.content_edition_id is None:
            return
        if self.arrangement_id is None:
            raise ValidationError(
                {"content_edition": _("Wählen Sie zuerst das Arrangement, zu dem die digitale Fassung gehört.")}
            )
        try:
            edition = apps.get_model("archive", "ContentEdition").objects.get(pk=self.content_edition_id)
        except ObjectDoesNotExist:
            raise ValidationError(
                {"content_edition": _("Die gewählte digitale Fassung ist nicht mehr vorhanden.")}
            ) from None
        if edition.arrangement_id != self.arrangement_id:
            raise ValidationError(
                {"content_edition": _("Die digitale Fassung gehört nicht zum gewählten Arrangement.")}
            )
        if edition.part_id != self.part_id:
            raise ValidationError(
                {"content_edition": _("Die digitale Fassung passt nicht zur gewählten Stimme oder Partitur.")}
            )
        if edition.score_role != self.score_role:
            raise ValidationError({"content_edition": _("Die Partiturrolle muss zur digitalen Fassung passen.")})
