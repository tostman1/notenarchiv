"""Browser configuration and optimistic edits never approve watched music."""

import subprocess
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.archive.models import InboxObservation, InboxWatch, ReviewInspection
from apps.jobs.models import Job


@pytest.mark.django_db(transaction=True)
def test_watched_inbox_configuration_and_history_in_browser(settings, tmp_path, request):
    settings.INBOX_ENABLED = False
    settings.STATIC_ROOT = tmp_path / "staticfiles"
    call_command("collectstatic", interactive=False, verbosity=0)
    get_user_model().objects.create_user("inbox-browser", password="Synthetic-inbox-135")
    watch = InboxWatch.objects.create(relative_path="Synthetic inbox", enabled=False)
    InboxObservation.objects.create(
        watch=watch,
        relative_path="Synthetic inbox/pending.pdf",
        fingerprint=[1, 2, 3, 4, 5],
        state=InboxObservation.State.PROCESSED,
        current=False,
    )
    server = request.getfixturevalue("live_server")
    subprocess.run(
        ["node", str(Path(__file__).with_name("inbox.cjs")), server.url, str(watch.pk)],
        check=True,
        timeout=60,
    )
    watch.refresh_from_db()
    assert watch.stability_seconds == 45
    assert not watch.enabled
    assert InboxWatch.objects.filter(relative_path="Browser second", enabled=False).exists()
    assert not Job.objects.exists()
    assert not ReviewInspection.objects.exists()
