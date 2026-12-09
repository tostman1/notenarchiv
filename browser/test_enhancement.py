"""Use the authenticated German scan comparison and profile controls in Chrome."""

import subprocess
from pathlib import Path

import pytest

from apps.jobs.models import Job
from tests.test_editions import edition_inputs as _fixture

edition_inputs = _fixture


@pytest.mark.django_db(transaction=True)
def test_scan_comparison_browser(edition_inputs, live_server, settings, tmp_path):
    actor, _, _, source, *_ = edition_inputs
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "logs"
    actor.set_password("Synthetic-enhancement-135")
    actor.save()
    subprocess.run(
        ["node", str(Path(__file__).with_name("enhancement.cjs")), live_server.url, str(source.pk)],
        check=True,
        timeout=75,
    )
    assert not source.derivatives.exists()
    assert Job.objects.get(kind=Job.Kind.SCAN_ASSESS).payload["file"] == str(source.pk)
