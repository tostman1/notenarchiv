"""Authentication and per-archivist interface settings."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class LoginAttempt(models.Model):
    """Persistent login attempt record used for login rate limiting (OP-03).

    Attempts are keyed by (username, client IP) and pruned after
    PRUNE_AFTER; only failures inside the lockout window count towards
    throttling.
    """

    username = models.CharField(max_length=150)
    ip = models.GenericIPAddressField()
    success = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["username", "ip", "created_at"],
                name="idx_login_attempt_user_ip_time",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.username}@{self.ip} ({'ok' if self.success else 'fail'})"


class LibraryFilterPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    visible_facets = models.JSONField(default=list)
    visible_columns = models.JSONField(null=True, blank=True, default=None)


class WorkspacePreference(models.Model):
    class Experience(models.TextChoices):
        GUIDED = "guided", _("Einfach")
        STANDARD = "standard", _("Standard")
        EXPERT = "expert", _("Experte")

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    experience = models.CharField(max_length=8, choices=Experience, default=Experience.STANDARD)
