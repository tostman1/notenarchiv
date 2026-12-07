"""Actual browser reviews and authorizes a confirmed conductor score."""

import subprocess
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ContentEdition, LogicalPage, LogicalPageRevision
from apps.exports.models import GenerationRun
from apps.projects.conductor_services import add_conductor
from tests.test_editions import edition_inputs as legacy_inputs
from tests.test_resolution import resolver_inputs as project_inputs

edition_inputs = legacy_inputs
resolver_inputs = project_inputs


@pytest.mark.django_db(transaction=True)
def test_conductor_browser_preserves_choice_and_authorizes_score(resolver_inputs, settings, tmp_path, request):
    actor, project, arrangement, _, _, _, file, *_ = resolver_inputs
    logical = LogicalPage.objects.create()
    page = LogicalPageRevision.objects.create(
        logical_page=logical, number=1, source_page=file.source_version.pages.first()
    )
    edition = ContentEdition.objects.create(arrangement=arrangement, score_role="FULL")
    revision = propose_content(edition.pk, expected_number=0, inputs=[(page.pk, file.pk)])
    inspection = inspect_content(
        revision.pk, actor=actor, expected_fingerprint=revision.fingerprint, visually_reviewed=True
    )
    confirm_content(inspection.pk, actor=actor)
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    project.refresh_from_db()
    saved_revision = project.revision
    actor.set_password("Synthetic-conductor-135")
    actor.save()
    settings.STATIC_ROOT = tmp_path / "static"
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "logs"
    call_command("collectstatic", interactive=False, verbosity=0)
    server = request.getfixturevalue("live_server")
    subprocess.run(
        [
            "node",
            str(Path(__file__).with_name("conductor_scores.cjs")),
            server.url,
            str(project.pk),
            str(conductor.pk),
            str(edition.pk),
        ],
        check=True,
        timeout=90,
    )
    run = GenerationRun.objects.get()
    assert run.snapshot.kind == "CONDUCTOR" and run.snapshot.payload["schema"] == 4
    assert run.snapshot.conductor_inputs.count() == 2
    assert all(pin.payload["edition_id"] == str(edition.pk) for pin in run.snapshot.conductor_inputs.all())
    project.refresh_from_db()
    assert project.revision == saved_revision
