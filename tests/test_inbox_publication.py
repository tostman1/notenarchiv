"""Real POSIX inbox publication and restart acceptance with isolated synthetic data."""

import os

import pytest

from tests.publication_scenario import synthetic_pdf
from tests.test_archive_publication import Installation
from tests.test_indexing import raw_snapshot

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Actual publication requires POSIX dir-fd/no-follow APIs")


@pytest.fixture
def watched_installation(tmp_path):
    installation = Installation(tmp_path / "synthetic-inbox")
    installation.environment["INBOX_ENABLED"] = "TRUE"
    selected = installation.root / "raw" / "inbox"
    selected.mkdir()
    (selected / "finished.pdf").write_bytes(synthetic_pdf())
    installation.code(
        "from apps.archive.models import InboxWatch\n"
        "InboxWatch.objects.create(relative_path='inbox',enabled=True,stability_seconds=1,stable_observations=2)",
        {},
    )
    return installation


def observe(installation, elapsed):
    """A new observer process each time exercises durable observation state."""
    return installation.code(
        "from datetime import timedelta\nfrom django.utils import timezone\n"
        "from apps.archive.inbox import Observer\nfrom apps.archive.models import InboxObservation\n"
        "first=InboxObservation.objects.order_by('first_seen_at').first()\n"
        "now=(first.first_seen_at if first else timezone.now())+timedelta(seconds=data['elapsed'])\n"
        "observer=Observer()\n"
        "try: observer.tick(now=now)\nfinally: observer.close()",
        {"elapsed": elapsed},
    )


def assert_pending_copies(installation, expected):
    installation.code(
        "from apps.archive import models as m\nfrom apps.archive.publication import verified_bytes\n"
        "assert m.ArchiveFile.objects.count()==data['expected']\n"
        "for file in m.ArchiveFile.objects.all():\n"
        "    assert file.review_state=='PENDING' and file.publication_state=='AVAILABLE'\n"
        "    assert file.arrangement_id is None and not file.assignments.exists()\n"
        "    assert verified_bytes(file.pk)\n"
        "assert not m.ArchiveFile.objects.usable().exists()",
        {"expected": expected},
    )


def test_watched_files_publish_once_duplicates_remain_proposals_and_replacements_reobserve(watched_installation):
    installation = watched_installation
    selected = installation.root / "raw" / "inbox"
    before = raw_snapshot(installation.root / "raw")
    observe(installation, 0)
    observe(installation, 2)
    installation.worker()
    observe(installation, 4)
    observe(installation, 6)
    installation.code(
        "from apps.archive import models as m\nfrom apps.jobs.models import Job\n"
        "assert Job.objects.filter(kind='INDEX_SCAN').count()==1\n"
        "assert m.InboxObservation.objects.get().state=='PROCESSED'",
        {},
    )
    assert_pending_copies(installation, 1)
    assert raw_snapshot(installation.root / "raw") == before
    (selected / "duplicate.pdf").write_bytes(synthetic_pdf())
    observe(installation, 8)
    observe(installation, 10)
    installation.worker()
    observe(installation, 12)
    assert_pending_copies(installation, 2)
    installation.code(
        "from apps.archive import models as m\n"
        "scan=m.IndexScan.objects.order_by('-created_at').first()\n"
        "assert scan.folders.get().snapshot['duplicate_content']>=1\n"
        "assert m.SourceVersion.objects.values('source_file_id').distinct().count()==2",
        {},
    )
    copies = {path: path.read_bytes() for path in (installation.root / "clean").rglob("*.pdf")}
    (selected / "finished.pdf").write_bytes(synthetic_pdf() + b"\n% synthetic replacement\n")
    observe(installation, 14)
    installation.code(
        "from apps.archive.models import InboxObservation\n"
        "rows=InboxObservation.objects.filter(relative_path='inbox/finished.pdf')\n"
        "assert rows.count()==2 and rows.get(current=True).bound_job_id is None\n"
        "assert rows.get(current=False).state=='PROCESSED'",
        {},
    )
    observe(installation, 16)
    installation.worker()
    observe(installation, 18)
    assert_pending_copies(installation, 3)
    assert all(path.read_bytes() == content for path, content in copies.items())


@pytest.mark.parametrize("after_link", [False, True])
def test_actual_inbox_process_death_recovers_bound_job_without_duplicate_publication(watched_installation, after_link):
    installation = watched_installation
    before = raw_snapshot(installation.root / "raw")
    observe(installation, 0)
    observe(installation, 2)
    result = installation.run(
        "-c",
        "import django,os; django.setup()\n"
        "from django.core.management import call_command\n"
        "from apps.archive import publication as p\n"
        "original=p.files.publish\n"
        "def interrupted(*args,**kwargs):\n"
        + ("    original(*args,**kwargs)\n" if after_link else "")
        + "    os._exit(23)\n"
        "p.files.publish=interrupted\ncall_command('run_worker',once=True)",
        check=False,
    )
    assert result.returncode == 23, result.stdout + result.stderr
    installation.worker()  # Existing lifecycle recovery retains the same binding.
    installation.code(
        "from apps.jobs.models import Job\nfrom django.utils import timezone\n"
        "from apps.archive.models import InboxObservation\n"
        "job=Job.objects.get(kind='INDEX_SCAN')\nassert job.status=='QUEUED'\n"
        "assert InboxObservation.objects.get().bound_job_id==job.pk\n"
        "Job.objects.filter(pk=job.pk).update(available_at=timezone.now())",
        {},
    )
    installation.worker()
    observe(installation, 4)
    installation.code(
        "from apps.jobs.models import Job\nfrom apps.archive.models import InboxObservation\n"
        "job=Job.objects.get(kind='INDEX_SCAN')\n"
        "assert job.status=='SUCCEEDED' and job.attempt==2\n"
        "assert job.operations.count()==1\n"
        "assert InboxObservation.objects.get().state=='PROCESSED'",
        {},
    )
    assert_pending_copies(installation, 1)
    assert raw_snapshot(installation.root / "raw") == before


def test_paused_incomplete_pdf_fails_closed_and_completed_replacement_needs_new_observations(watched_installation):
    installation = watched_installation
    path = installation.root / "raw" / "inbox" / "finished.pdf"
    path.write_bytes(b"%PDF-1.4\n% synthetic incomplete scanner output\n")
    observe(installation, 0)
    observe(installation, 2)
    installation.worker()
    observe(installation, 4)
    installation.code(
        "from apps.archive import models as m\nfrom apps.jobs.models import Job\n"
        "row=m.InboxObservation.objects.get()\n"
        "assert row.state=='FAILED' and row.bound_job_id is not None\n"
        "assert not m.ArchiveFile.objects.filter(publication_state='AVAILABLE').exists()\n"
        "assert Job.objects.filter(kind='INDEX_SCAN').count()==1",
        {},
    )
    observe(installation, 6)
    path.write_bytes(synthetic_pdf())
    observe(installation, 8)
    installation.code(
        "from apps.archive.models import InboxObservation\nfrom apps.jobs.models import Job\n"
        "assert InboxObservation.objects.get(current=True).bound_job_id is None\n"
        "assert Job.objects.filter(kind='INDEX_SCAN').count()==1",
        {},
    )
    observe(installation, 10)
    installation.worker()
    observe(installation, 12)
    assert_pending_copies(installation, 1)
    installation.code(
        "from apps.archive.models import InboxObservation\n"
        "assert InboxObservation.objects.get(current=False).state=='FAILED'\n"
        "assert InboxObservation.objects.get(current=True).state=='PROCESSED'",
        {},
    )
