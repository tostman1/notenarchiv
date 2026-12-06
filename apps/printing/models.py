"""Shared print template identities and their current settings."""

import unicodedata

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.pdf.layout import LayoutError
from core.pdf.template_settings import validate


def normalized_name(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


class PrintTemplate(models.Model):
    name = models.CharField(max_length=100)
    name_key = models.CharField(max_length=300, unique=True, editable=False)
    revision = models.PositiveIntegerField(default=1, editable=False)
    builtin = models.BooleanField(default=False, editable=False)
    configuration = models.JSONField()

    class Meta:
        ordering = ["-builtin", "name_key", "pk"]

    def clean(self):
        self.name = normalized_name(self.name)
        if not self.name or len(self.name) > 100:
            raise ValidationError({"name": _("Bitte einen Namen mit höchstens 100 Zeichen eingeben.")})
        self.name_key = self.name.casefold()
        try:
            validate(self.configuration)
        except LayoutError as exc:
            raise ValidationError({"configuration": exc.code}) from exc

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def pin(self):
        return {
            "schema": 1,
            "id": self.pk,
            "name": self.name,
            "revision": self.revision,
            "configuration": self.configuration,
        }


def validate_pin(pin):
    if (
        not isinstance(pin, dict)
        or pin.keys() != {"schema", "id", "name", "revision", "configuration"}
        or type(pin["schema"]) is not int
        or pin["schema"] != 1
        or (pin["id"] is not None and (type(pin["id"]) is not int or pin["id"] < 1))
        or not isinstance(pin["name"], str)
        or not 1 <= len(pin["name"]) <= 100
        or normalized_name(pin["name"]) != pin["name"]
        or type(pin["revision"]) is not int
        or pin["revision"] < 1
    ):
        raise ValidationError("Invalid print template pin.")
    try:
        validate(pin["configuration"])
    except LayoutError as exc:
        raise ValidationError("Invalid print template configuration.") from exc
