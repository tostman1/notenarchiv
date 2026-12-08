"""Derived, versioned review evidence independent of archive approval."""

from django.db import models
from django.db.models import Q


class PageAssessment(models.Model):
    source_version = models.ForeignKey("archive.SourceVersion", on_delete=models.CASCADE)
    algorithm = models.CharField(max_length=48)
    page = models.PositiveSmallIntegerField()
    measurements = models.JSONField()
    warnings = models.JSONField()
    fingerprint = models.BinaryField(null=True)
    aspect_bucket = models.SmallIntegerField(null=True)
    vertical_bucket = models.PositiveSmallIntegerField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source_version", "algorithm", "page"], name="archive_assess_unique_source_page"
            ),
            models.CheckConstraint(
                condition=Q(fingerprint__isnull=True, aspect_bucket__isnull=True, vertical_bucket__isnull=True)
                | Q(
                    fingerprint__isnull=False,
                    aspect_bucket__isnull=False,
                    vertical_bucket__lte=32,
                    vertical_bucket__isnull=False,
                ),
                name="archive_assess_fingerprint_bucket",
            ),
        ]
        indexes = [
            models.Index(fields=["algorithm", "aspect_bucket", "vertical_bucket", "id"], name="archive_assess_lookup")
        ]
