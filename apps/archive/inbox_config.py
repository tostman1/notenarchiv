"""Limits for optional, idle-worker-only watched inbox observation."""

from django.conf import settings

MAX_ENTRIES_PER_TICK = 10
TICK_DEADLINE_SECONDS = 0.1
MAX_QUEUED_OBSERVATIONS = 2_000
MAX_PENDING_DIRECTORIES = 10_000


def is_enabled():
    return bool(settings.INBOX_ENABLED)
