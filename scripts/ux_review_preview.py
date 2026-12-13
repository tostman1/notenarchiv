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
from apps.exports import conductor_export_services
from apps.exports.models import GenerationRun
from apps.projects.conductor_services import add_conductor
from apps.projects.models import Project, ProjectParticipant, ProjectPosition

user = get_user_model().objects.get(pk=data["actor"])
user.username = data["username"]
user.set_password(data["password"])
user.save()

project = Project.objects.create(name="Synthetische Matrixprobe · 100 Stückpositionen")
concert = GenerationRun.objects.get(pk=data["original"]).snapshot.project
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
jobs = []
for role, name, filename in (
    ("FULL", "Vollpartitur (Test)", "05-Suite-Vollpartitur-A3.pdf"),
    ("CONDENSED", "Reduzierte Partitur (Test)", "06-Suite-Kurzpartitur-A4.pdf"),
):
    source = ArchiveFile.objects.get(
        kind="BASE", source_version__source_file__relative_path=data["inbox"] + "/" + filename,
    )
    edition = ContentEdition.objects.create(
        arrangement_id=arrangement_id,
        score_role=role,
        original_designation=name,
        movement_coverage=["I. Auftakt", "II. Abendmusik"],
    )
    pages = [
        LogicalPageRevision.objects.create(logical_page=LogicalPage.objects.create(), number=1, source_page=page)
        for page in source.source_version.pages.order_by("page_index")
    ]
    revision = propose_content(edition.pk, expected_number=0, inputs=[(page.pk, source.pk) for page in pages])
    inspection = inspect_content(
        revision.pk, actor=user, expected_fingerprint=revision.fingerprint, visually_reviewed=True,
    )
    confirm_content(inspection.pk, actor=user)
    project.refresh_from_db()
    add_conductor(project.pk, actor=user, expected_revision=project.revision, display_name=name, score_role=role)
    concert.refresh_from_db()
    conductor = add_conductor(
        concert.pk, actor=user, expected_revision=concert.revision, display_name=name, score_role=role,
    )
    payload = conductor_export_services.report(concert.pk, conductor.pk)
    run = conductor_export_services.authorize(
        concert.pk, conductor.pk, conductor_export_services.token(payload, user), actor=user, output_variant="FORSCORE",
    )
    jobs.append(str(run.job_id))
sys.stdout.write(json.dumps({"large_project": str(project.pk), "jobs": jobs}))
"""

QUEUE_CORRECTED_PART = r"""
from apps.archive.models import ArchiveFile
from tests.publication_scenario import review

file = ArchiveFile.objects.get(
    kind="BASE",
    source_version__source_file__relative_path=data["inbox"] + "/07-Korrigierte-Spielstimme-A4.pdf",
)
result = review({**data, "file": str(file.pk)})
sys.stdout.write(json.dumps({"file": str(file.pk), "job": result["job"]}))
"""

QUEUE_OUTPUT = r"""
from django.contrib.auth import get_user_model

from apps.archive.edition_services import set_preference
from apps.archive.models import ArchiveFile
from apps.exports.models import GenerationRun
from apps.exports.snapshot_services import authorize
from apps.projects.preflight_services import build_report, report_token

actor = get_user_model().objects.get(pk=data["actor"])
original = GenerationRun.objects.get(pk=data["original"])
assert original.job.status == "SUCCEEDED", original.job.error_code
project = original.snapshot.project
recipients = None
if data.get("corrected"):
    file = ArchiveFile.objects.get(pk=data["corrected"])
    assignment = file.assignments.usable().get(part_id=data["parts"][0])
    arrangement = file.arrangement
    set_preference(
        arrangement.pk, assignment.part_id, assignment.pk, actor=actor, expected_revision=arrangement.revision,
    )
    recipients = list(project.participants.filter(default_part_id=assignment.part_id).values_list("pk", flat=True))
report = build_report(project.pk, participant_ids=recipients)
report.payload["output_variant"] = data["variant"]
run = authorize(
    project.pk,
    participant_ids=list(report.session.participants),
    position_ids=list(report.session.positions),
    token=report_token(report, actor),
    acknowledgements=sorted(report.missing_keys),
    actor=actor,
    variant=data["variant"],
)
sys.stdout.write(json.dumps({"job": str(run.job_id), "run": str(run.pk)}))
"""


def verify_jobs(installation, jobs):
    installation.code(
        "from apps.jobs.models import Job\n"
        "jobs = list(Job.objects.filter(pk__in=data['jobs']))\n"
        "assert len(jobs) == len(data['jobs'])\n"
        "for job in jobs:\n"
        "    assert job.status == 'SUCCEEDED', (job.kind, job.status, job.error_code)\n",
        {"jobs": jobs},
    )


def preview_environment(port):
    prefixes = ("APP_", "DJANGO_", "INBOX_", "NOTENARCHIV_", "OCR_", "PDF_", "PRINT_")
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(prefixes) and key not in {"DEV_LOGIN_TOKEN", "OMP_THREAD_LIMIT"}
    }
    return {
        **environment,
        "APP_BIND": "127.0.0.1",
        "APP_ALLOWED_HOSTS": "127.0.0.1,localhost",
        "APP_PORT": str(port),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if os.name != "posix" or not 1024 <= args.port <= 65535:
        parser.error("Use a Linux checkout and a local user port")
    root = Path(mkdtemp(prefix="notenarchiv-ux-preview-"))
    installation = Installation(root / "instance", environment=preview_environment(args.port))
    identities = installation.action("setup")
    installation.worker()
    identities = installation.action("review", identities)
    installation.worker()
    reading = export_action(installation, "setup", identities)
    installation.worker()
    context = {**identities, "original": reading["run"], "inbox": "synthetischer-eingang"}
    for variant in ("PRINT", "FORSCORE"):
        output = json.loads(installation.code(QUEUE_OUTPUT, {**context, "variant": variant}))
        installation.worker()
        verify_jobs(installation, [output["job"]])
    raw = installation.root / "raw"
    incoming = raw / context["inbox"]
    incoming.mkdir()
    (incoming / "01-Native-A3.pdf").write_bytes(pdf(sizes=(A3,)))
    (incoming / "02-Kleinformat.pdf").write_bytes(pdf(sizes=((420, 298), (420, 298))))
    (incoming / "03-Verbunddokument.pdf").write_bytes(pdf(sizes=(A4, A3, A4), scan=True, text=False))
    (incoming / "04-Niedrigaufloesender-Scan.pdf").write_bytes(pdf(scan=True, text=False, rotation=90))
    (incoming / "05-Suite-Vollpartitur-A3.pdf").write_bytes(pdf(sizes=(A3, A3)))
    (incoming / "06-Suite-Kurzpartitur-A4.pdf").write_bytes(pdf(sizes=(A4, A4)))
    (incoming / "07-Korrigierte-Spielstimme-A4.pdf").write_bytes(pdf())
    installation.run("manage.py", "index_archive", "--folder", incoming.name)
    installation.worker()
    correction = json.loads(installation.code(QUEUE_CORRECTED_PART, context))
    installation.worker()
    verify_jobs(installation, [correction["job"]])
    revised = json.loads(
        installation.code(QUEUE_OUTPUT, {**context, "variant": "FORSCORE", "corrected": correction["file"]})
    )
    installation.worker()
    verify_jobs(installation, [revised["job"]])
    scenario = json.loads(installation.code(POPULATE, {**context, "username": USERNAME, "password": PASSWORD}))
    conductor_jobs = scenario.pop("jobs")
    for _job in conductor_jobs:
        installation.worker()
    verify_jobs(installation, conductor_jobs)
    scenario["corrected_forscore_run"] = revised["run"]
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
