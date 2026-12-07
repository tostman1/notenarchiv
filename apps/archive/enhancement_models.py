"""Reusable settings and immutable scan-processing inventory."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.archive.models import Record
from core.scan_enhancement import ALGORITHM, algorithm_for, validate


def safe_configuration(value):
    try:
        validate(value)
    except ValueError as exc:
        raise ValidationError("Invalid scan enhancement settings.") from exc


class EnhancementProfile(Record):
    name = models.CharField(max_length=80, unique=True)
    configuration = models.JSONField(validators=[safe_configuration])


class EnhancementRequest(Record):
    source = models.ForeignKey("archive.ArchiveFile", on_delete=models.PROTECT)
    source_revision = models.PositiveBigIntegerField()
    source_hash = models.CharField(max_length=64)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    profile = models.CharField(max_length=80)
    algorithm = models.CharField(max_length=80, default=ALGORITHM)
    configuration = models.JSONField(validators=[safe_configuration])
    job = models.OneToOneField("jobs.Job", on_delete=models.PROTECT, related_name="enhancement_request")

    def clean(self):
        if (
            not self._state.adding
            or self.algorithm != algorithm_for(self.configuration)
            or self.source.kind != "BASE"
            or self.source.root_kind != "CLEAN"
            or self.source.sha256 != self.source_hash
            or self.source.revision != self.source_revision
            or self.job.kind != "SCAN_PROCESS"
            or self.job.payload != {"operation_id": str(self.pk)}
        ):
            raise ValidationError("Enhancement requires exact authorized source evidence.")


class EnhancementResult(Record):
    request = models.OneToOneField(EnhancementRequest, on_delete=models.PROTECT)
    derivative = models.OneToOneField(
        "archive.ArchiveFile", on_delete=models.PROTECT, related_name="enhancement_result"
    )
    pages = models.JSONField()

    def clean(self):
        if (
            not self._state.adding
            or self.derivative.derived_from_id != self.request.source_id
            or self.derivative.processing_version != self.request.algorithm
            or not isinstance(self.pages, list)
            or not 1 <= len(self.pages) <= 500
        ):
            raise ValidationError("Enhancement result must bind its immutable source and page inventory.")
