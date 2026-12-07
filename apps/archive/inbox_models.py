"""Additive watched-inbox identities (WP-59 / AR-24).

These models record a *secondary, configurable* watched inbox on top of the
trusted read-only RAW root. They never write into RAW, never approve music, and
never change the authoritative publication/confirmation workflow. A watched file
only becomes eligible for the existing ``INDEX_SCAN`` ingestion pipeline after it
has been observed unchanged for a configured minimum time and number of polls.
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.archive.models import Record
from apps.archive.validation import bounded_json, path_value, reference


class InboxWatch(Record):
    """One configured, RAW-relative watched folder and its stability policy.

    ``relative_path`` is canonical and RAW-relative (the trusted read-only root
    is fixed by deployment; no arbitrary server paths or new mounts). The watch
    is inert until ``enabled`` is set; manual ingestion never depends on it.
    """

    relative_path = models.CharField(max_length=1024, unique=True, blank=True)
    enabled = models.BooleanField(default=False)
    stability_seconds = models.PositiveIntegerField(default=30)
    stable_observations = models.PositiveIntegerField(default=3)
    request_ocr = models.BooleanField(default=False)
    last_scanned_at = models.DateTimeField(null=True, blank=True)
    last_scan_state = models.CharField(max_length=24, blank=True, default="")
    last_scan_error = models.CharField(max_length=40, blank=True, default="")
    traversal = models.JSONField(default=list, blank=True)
    cycle = models.PositiveBigIntegerField(default=1)

    def clean(self):
        path_value(self.relative_path, allow_root=True)
        if (
            self.enabled
            and type(self).objects.using(self._state.db or "default").filter(enabled=True).exclude(pk=self.pk).count()
            >= 32
        ):
            raise ValidationError("At most 32 watched locations may be enabled.")
        if not isinstance(self.traversal, list) or len(self.traversal) > 10_000:
            raise ValidationError("Invalid bounded inbox traversal.")
        for entry in self.traversal:
            if not isinstance(entry, list) or len(entry) != 2 or type(entry[1]) is not int or entry[1] < 0:
                raise ValidationError("Invalid inbox traversal cursor.")
            path_value(entry[0], allow_root=True)
            if (
                self.relative_path
                and entry[0] != self.relative_path
                and not entry[0].startswith(self.relative_path + "/")
            ):
                raise ValidationError("Inbox traversal must stay inside its watched location.")
        if self.stable_observations < 2 or self.stable_observations > 10_000:
            raise ValidationError("Stable observation count is out of range.")
        if self.stability_seconds < 1 or self.stability_seconds > 3_600 * 24 * 30:
            raise ValidationError("Stability window is out of range.")
        if not self._state.adding:
            previous = type(self).objects.using(self._state.db or "default").get(pk=self.pk)
            if previous.relative_path != self.relative_path:
                raise ValidationError("A watched location cannot be moved.")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(stable_observations__gte=2, stable_observations__lte=10_000),
                name="archive_inbox_watch_observation_bound",
            ),
            models.CheckConstraint(
                condition=models.Q(stability_seconds__gte=1, stability_seconds__lte=2_592_000),
                name="archive_inbox_watch_stability_bound",
            ),
        ]


class InboxObservation(Record):
    """Persistent per-file observation state for one watched location.

    Each replacement gets a separate generation; only one is current per path.
    Previous fingerprints, job bindings and results remain retained history.
    It only becomes eligible for a
    job once the bytes are stable; binding a job and changing the state happen in
    one transaction so a crash cannot lose or double-import a file.
    """

    class State(models.TextChoices):
        OBSERVING = "OBSERVING"
        STABLE = "STABLE"
        QUEUED = "QUEUED"
        PROCESSED = "PROCESSED"
        CHANGED = "CHANGED"
        MISSING = "MISSING"
        UNSAFE = "UNSAFE"
        OVERSIZED = "OVERSIZED"
        SKIPPED = "SKIPPED"
        FAILED = "FAILED"

    watch = models.ForeignKey(InboxWatch, on_delete=models.PROTECT, related_name="observations")
    relative_path = models.CharField(max_length=1024)
    fingerprint = models.JSONField(default=list, validators=[bounded_json])
    current = models.BooleanField(default=True)
    seen_cycle = models.PositiveBigIntegerField(default=0)
    state = models.CharField(max_length=16, choices=State, default=State.OBSERVING)
    observation_count = models.PositiveIntegerField(default=0)
    first_seen_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)
    stable_since = models.DateTimeField(null=True, blank=True)
    bound_job = models.ForeignKey(
        "jobs.Job", on_delete=models.PROTECT, null=True, blank=True, related_name="inbox_observations"
    )
    source_version = models.ForeignKey(
        "archive.SourceVersion", on_delete=models.PROTECT, null=True, blank=True, related_name="inbox_observations"
    )
    attempts = models.PositiveIntegerField(default=0)
    error_code = models.CharField(max_length=40, blank=True, default="")

    def clean(self):
        path_value(self.relative_path)
        if not isinstance(self.fingerprint, list) or len(self.fingerprint) != 5:
            raise ValidationError("Invalid source fingerprint.")
        if self.bound_job_id and reference(self, "bound_job").kind != "INDEX_SCAN":
            raise ValidationError("A watched import must bind an indexing job.")
        if not self._state.adding:
            previous = type(self).objects.using(self._state.db or "default").get(pk=self.pk)
            for name in ("watch_id", "relative_path", "fingerprint", "first_seen_at"):
                if getattr(previous, name) != getattr(self, name):
                    raise ValidationError("Observation identity is immutable; create a new generation.")
            if previous.bound_job_id and previous.bound_job_id != self.bound_job_id:
                raise ValidationError("Import job history cannot be replaced.")

    class Meta:
        ordering = ["watch", "relative_path"]
        constraints = [
            models.UniqueConstraint(
                fields=["watch", "relative_path"],
                condition=models.Q(current=True),
                name="archive_inbox_observation_once",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    state__in=[
                        "OBSERVING",
                        "STABLE",
                        "QUEUED",
                        "PROCESSED",
                        "CHANGED",
                        "MISSING",
                        "UNSAFE",
                        "OVERSIZED",
                        "SKIPPED",
                        "FAILED",
                    ]
                ),
                name="archive_inbox_observation_valid_state",
            ),
        ]
