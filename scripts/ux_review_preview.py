"""Serve a private loopback-only production UX preview with synthetic Linux fixtures."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp

from tests.pdf_fixtures import A3, A4, pdf
from tests.test_archive_publication import Installation
from tests.test_generation_publication import export_action

PASSWORD = "Synthetic-UX-Review-135"
USERNAME = "ux-review"

POPULATE = r"""
import uuid

from django.contrib.auth import get_user_model

from apps.archive.content_services import confirm_content, inspect_content, propose_content
from apps.archive.models import ArchiveFile, ContentEdition, LogicalPage, LogicalPageRevision
from apps.catalog.models import Arrangement, InstrumentVariant, Part, Work
from apps.catalog.services import save_record
from apps.projects.conductor_services import add_conductor
from apps.projects.models import Project, ProjectParticipant, ProjectPosition

user = get_user_model().objects.get(pk=data["actor"])
user.username = data["username"]
user.set_password(data["password"])
user.save()

project = Project.objects.create(name="Synthetische Matrixprobe · 100 Stückpositionen")
file = ArchiveFile.objects.get(pk=data["file"])
arrangement_id = file.arrangement_id
missing_work = save_record(Work(title="Synthetische Serenade – Stimmen fehlen"))
missing = save_record(Arrangement(work=missing_work, edition="Bläserbesetzung"))
instrument = save_record(InstrumentVariant(name="Klarinette", transposition="B", clef="TREBLE"))
third_part = save_record(Part(instrument=instrument, code="1"))
parts = [*data["parts"], third_part.pk]
ProjectPosition.objects.bulk_create(
    [
        ProjectPosition(
            project=project, order=number,
            arrangement_id=None if number % 25 == 0 else missing.pk if number % 5 == 0 else arrangement_id,
        )
        for number in range(1, 101)
    ]
)
ProjectParticipant.objects.bulk_create(
    [
        ProjectParticipant(
            project=project, guest_id=uuid.uuid4(), display_name=f"Synthetische Person {number:02}",
            default_part_id=parts[number % len(parts)],
        )
        for number in range(1, 56)
    ]
)
for name, role in (("Vollpartitur (Test)", "FULL"), ("Reduzierte Partitur (Test)", "CONDENSED")):
    edition = ContentEdition.objects.create(arrangement_id=arrangement_id, score_role=role)
    page = LogicalPageRevision.objects.create(
        logical_page=LogicalPage.objects.create(), number=1, source_page=file.source_version.pages.first(),
    )
    revision = propose_content(edition.pk, expected_number=0, inputs=[(page.pk, file.pk)])
    inspection = inspect_content(
        revision.pk, actor=user, expected_fingerprint=revision.fingerprint, visually_reviewed=True,
    )
    confirm_content(inspection.pk, actor=user)
    project.refresh_from_db()
    add_conductor(project.pk, actor=user, expected_revision=project.revision, display_name=name, score_role=role)
sys.stdout.write(json.dumps({"large_project": str(project.pk)}))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if os.name != "posix" or not 1024 <= args.port <= 65535:
        parser.error("Use a Linux checkout and a local user port")
    root = Path(mkdtemp(prefix="notenarchiv-ux-preview-"))
    installation = Installation(root / "instance")
    identities = installation.action("setup")
    installation.worker()
    identities = installation.action("review", identities)
    installation.worker()
    for variant in ("READING", "PRINT", "FORSCORE"):
        inputs = {**identities, "variant": variant} if variant != "READING" else identities
        export_action(installation, "setup", inputs)
        installation.worker()
    scenario = json.loads(installation.code(POPULATE, {**identities, "username": USERNAME, "password": PASSWORD}))
    raw = installation.root / "raw"
    incoming = raw / "synthetischer-eingang"
    incoming.mkdir()
    (incoming / "01-Native-A3.pdf").write_bytes(pdf(sizes=(A3,)))
    (incoming / "02-Kleinformat.pdf").write_bytes(pdf(sizes=((420, 298), (420, 298))))
    (incoming / "03-Verbunddokument.pdf").write_bytes(pdf(sizes=(A4, A3, A4), scan=True, text=False))
    (incoming / "04-Niedrigaufloesender-Scan.pdf").write_bytes(pdf(scan=True, text=False, rotation=90))
    installation.run("manage.py", "index_archive", "--folder", incoming.name)
    installation.worker()
    environment = {**installation.environment, "NOTENARCHIV_SERVICE": "web"}
    sys.stdout.write(json.dumps({"url": f"http://127.0.0.1:{args.port}/", "root": str(root), **scenario}) + "\n")
    sys.stdout.flush()
    with subprocess.Popen([sys.executable, "manage.py", "run_worker"], env=installation.environment) as worker:
        try:
            subprocess.run(
                [sys.executable, "manage.py", "runserver", f"127.0.0.1:{args.port}", "--noreload"],
                check=True,
                env=environment,
            )
        finally:
            worker.terminate()


if __name__ == "__main__":
    main()
