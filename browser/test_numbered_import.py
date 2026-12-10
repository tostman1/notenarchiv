"""Exercise the numbered-folder import with the actual browser and file SQLite."""

import json
import subprocess
from pathlib import Path

import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Arrangement, Work
from apps.projects import models as m
from apps.projects.numbered_import_snapshots import capture_proposal
from apps.projects.services import record_revision
from tests.test_numbered_import import _copy, _folder
from tests.test_numbered_import_snapshots import context  # noqa: F401


@pytest.mark.django_db(transaction=True)
def test_numbered_folder_import_in_browser(context, settings, tmp_path, request):  # noqa: F811
    actor, project, scan, first = context
    actor.set_password("Synthetic-import-browser-135")
    actor.save()
    record_revision(project, actor, "CREATED")
    settings.STATIC_ROOT = tmp_path / "static"
    call_command("collectstatic", interactive=False, verbosity=0)
    folder = _folder("default", "Stimmen/Other")
    _copy("default", scan, folder, "Stimmen/Other/01_Conflicting.pdf")
    _copy("default", scan, first.folder, "Stimmen/Altsax-1/03_Third.pdf")
    arrangement = Arrangement.objects.create(
        work=Work.objects.create(title="Synthetic catalog title"), edition="Edition"
    )

    def historical_proposal(name):
        historical = m.Project.objects.create(name=name)
        proposal = capture_proposal(historical.pk, scan.pk, actor=actor, expected_revision=1)
        return historical, proposal, reverse("project_numbered_decisions", args=[historical.pk, proposal.pk])

    stale, _, stale_url = historical_proposal("Synthetic stale project")
    existing = m.ProjectPosition.objects.create(project=stale, order=1, arrangement=arrangement)
    m.Project.objects.filter(pk=stale.pk).update(revision=2)
    _, corrupt, corrupt_url = historical_proposal("Synthetic corrupt project")
    m.NumberedImportProposal.objects.filter(pk=corrupt.pk).update(snapshot_sha256="b" * 64)

    browser = Path(__file__).with_name("numbered_import.cjs")
    server = request.getfixturevalue("live_server")
    fixture = {
        "overview": reverse("project_numbered_import", args=[project.pk]),
        "scan": str(scan.pk),
        "arrangement": str(arrangement.pk),
        "stale": stale_url,
        "corrupt": corrupt_url,
    }
    subprocess.run(["node", str(browser), server.url, json.dumps(fixture)], check=True, timeout=90)
    receipt = m.NumberedImportReceipt.objects.get()
    assert receipt.proposal.project_id == project.pk
    assert receipt.project_revision.event == "NUMBERED_IMPORT_CONFIRMED"
    assert list(project.positions.order_by("order").values_list("arrangement_id", flat=True)) == [
        arrangement.pk,
        None,
        None,
    ]
    assert m.PositionChange.objects.filter(project=project).count() == 3
    assert stale.positions.get().pk == existing.pk
    clone = m.Project.objects.get(name="Synthetic imported template project")
    assert clone.duplicated_from_id == project.pk
    original = list(project.positions.order_by("order"))
    copied = list(clone.positions.order_by("order"))
    assert [row.arrangement_id for row in copied] == [row.arrangement_id for row in original]
    assert not {row.pk for row in original} & {row.pk for row in copied}
    assert m.ProjectTemplate.objects.get().source_revision == receipt.project_revision.revision
