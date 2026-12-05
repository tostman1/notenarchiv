"""One effective duration expression for library and project queries."""

from django.db.models import Case, PositiveIntegerField, Value, When
from django.db.models.functions import Coalesce


def effective_duration(prefix=""):
    return Case(
        When(**{prefix + "duration_unknown": True}, then=Value(None)),
        default=Coalesce(prefix + "duration_seconds", prefix + "work__duration_seconds"),
        output_field=PositiveIntegerField(),
    )


def minutes_seconds(value):
    if value is None:
        return ""
    minutes, seconds = divmod(value, 60)
    return f"{minutes:02d}:{seconds:02d}"
