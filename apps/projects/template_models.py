"""Frozen reusable project configuration, separate from live project identities."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.projects.models import Project, Record


class ProjectTemplate(Record):
    name = models.CharField(max_length=200)
    source_project = models.ForeignKey(Project, on_delete=models.PROTECT)
    source_revision = models.PositiveBigIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    configuration = models.JSONField()
    fingerprint = models.CharField(max_length=64)

    def clean(self):
        from apps.projects.template_services import validate_configuration

        if not self._state.adding:
            raise ValidationError("Project templates are immutable; record a new template instead.")
        if not self.name.strip():
            raise ValidationError("A template name is required.")
        validate_configuration(self.configuration, self.fingerprint)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["name", "id"]
