"""Synthetic watched-inbox stability, durable history and subset contracts."""

from contextlib import contextmanager
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.archive import inbox, indexing
from apps.archive import models as m
from apps.jobs.models import Job


class Source:
    def __init__(self):
        self.entries = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    @contextmanager
    def directory_entries(self, path):
        yield None, iter(list(self.entries.items()))


def info(identity=1, size=100, mode=0o100600):
    return SimpleNamespace(
        st_dev=1, st_ino=identity, st_size=size, st_mtime_ns=identity, st_ctime_ns=identity, st_mode=mode, st_nlink=1
    )


@pytest.fixture
def setup_inbox(settings, monkeypatch):
    settings.INBOX_ENABLED = True
    source = Source()
    monkeypatch.setattr(inbox.files, "source_root", lambda _: source)
    monkeypatch.setattr(inbox.limits, "TICK_DEADLINE_SECONDS", 10)
    watch = m.InboxWatch.objects.create(relative_path="inbox", enabled=True, stability_seconds=1, stable_observations=2)
    return source, watch, timezone.now()


@pytest.mark.django_db
def test_policy_rejects_bypass_and_disabled_manual_is_independent(settings):
    for policy in ({"stability_seconds": 0}, {"stable_observations": 1}):
        with pytest.raises(ValidationError):
            m.InboxWatch.objects.create(relative_path="inbox", **policy)
    settings.INBOX_ENABLED = False
    assert inbox.Observer().tick() == 0
    assert indexing.queue_index("manual").kind == "INDEX_SCAN"


@pytest.mark.django_db
def test_stability_replacement_restart_and_job_history(setup_inbox):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now)  # Repeated identical timestamp cannot bypass policy.
    assert not Job.objects.exists()
    source.entries["one.pdf"] = info(2)
    observer.tick(now=now + timedelta(seconds=2))
    assert not Job.objects.exists()
    observer.close()
    observer = inbox.Observer()
    observer.tick(now=now + timedelta(seconds=4))
    row = m.InboxObservation.objects.get(current=True)
    job = row.bound_job
    assert row.state == "QUEUED" and job.index_scan.subset and job.index_scan.inventory_ready
    observer.tick(now=now + timedelta(seconds=6))
    assert Job.objects.count() == 1
    source.entries["one.pdf"] = info(3)
    observer.tick(now=now + timedelta(seconds=8))
    assert m.InboxObservation.objects.count() == 3
    row.refresh_from_db()
    assert not row.current and row.bound_job_id == job.pk and row.fingerprint == [1, 2, 100, 2, 2]
    observer.close()


@pytest.mark.django_db
def test_manual_overlap_does_not_lose_stable_import(setup_inbox):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    manual = indexing.queue_index("inbox")
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    assert m.InboxObservation.objects.get().state == "STABLE"
    Job.objects.filter(pk=manual.pk).update(status="SUCCEEDED")
    observer.tick(now=now + timedelta(seconds=4))
    assert Job.objects.count() == 2
    assert m.InboxObservation.objects.get().bound_job_id != manual.pk
    observer.close()


@pytest.mark.django_db
def test_stricter_policy_revokes_unbound_stable_eligibility(setup_inbox):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    manual = indexing.queue_index("inbox")
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    assert m.InboxObservation.objects.get().state == "STABLE"
    m.InboxWatch.objects.filter(pk=watch.pk).update(stability_seconds=1000, stable_observations=100)
    Job.objects.filter(pk=manual.pk).update(status="SUCCEEDED")
    observer.tick(now=now + timedelta(seconds=4))
    row = m.InboxObservation.objects.get()
    assert row.state == "OBSERVING" and row.stable_since is None and row.bound_job_id is None
    assert Job.objects.count() == 1
    observer.close()


@pytest.mark.django_db
def test_large_directory_fair_bounded_ticks_and_restart(setup_inbox, monkeypatch):
    source, watch, now = setup_inbox
    monkeypatch.setattr(inbox.limits, "MAX_ENTRIES_PER_TICK", 2)
    source.entries = {f"{n}.pdf": info(n + 1) for n in range(7)}
    observer = inbox.Observer()
    for n in range(4):
        assert observer.tick(now=now + timedelta(seconds=n)) <= 2
    assert m.InboxObservation.objects.count() == 7
    observer.close()
    observer = inbox.Observer()
    for n in range(4, 10):
        observer.tick(now=now + timedelta(seconds=n))
    assert m.InboxObservation.objects.filter(observation_count__gte=2).count() == 7
    observer.close()


@pytest.mark.django_db
def test_unsafe_empty_and_oversized_never_queue(setup_inbox, settings):
    source, watch, now = setup_inbox
    settings.PDF_MAX_BYTES = 100
    source.entries = {"link.pdf": info(mode=0o120600), "empty.pdf": info(size=0), "large.pdf": info(size=101)}
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    assert not Job.objects.exists()
    assert set(m.InboxObservation.objects.values_list("error_code", flat=True)) == {"UNSAFE_FILE", "LIMIT_EXCEEDED"}
    observer.close()


@pytest.mark.django_db
def test_disappeared_unbound_file_is_missing_and_return_requires_fresh_stability(setup_inbox):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    observer = inbox.Observer()
    observer.tick(now=now)
    source.entries.clear()
    observer.tick(now=now + timedelta(seconds=2))
    row = m.InboxObservation.objects.get()
    assert row.state == "MISSING" and row.bound_job_id is None and not Job.objects.exists()
    source.entries["one.pdf"] = info()
    observer.tick(now=now + timedelta(seconds=4))
    row.refresh_from_db()
    assert not row.current
    assert m.InboxObservation.objects.get(current=True).observation_count == 1
    assert not Job.objects.exists()
    observer.tick(now=now + timedelta(seconds=6))
    assert m.InboxObservation.objects.get(current=True).state == "QUEUED"
    observer.close()


@pytest.mark.django_db
def test_subset_summary_preserves_sibling_presence_and_folder_status():
    from apps.archive.services import observe_version

    folder = m.SourceFolder.objects.create(relative_path="inbox")
    sibling, _ = observe_version(folder.pk, "inbox/sibling.pdf", sha256="a" * 64, byte_size=1)
    job = indexing.queue_index("inbox", subset=[{"path": "inbox/new.pdf", "kind": "FILE", "fingerprint": [1] * 5}])
    m.IndexEntry.objects.filter(scan=job.index_scan).update(state="COPIED", sha256="a" * 64)
    indexing._summarize(SimpleNamespace(using="default"), job.index_scan)
    sibling.source_file.refresh_from_db()
    folder.refresh_from_db()
    assert sibling.source_file.presence == "PRESENT" and folder.index_state == "NEW"
    assert job.index_scan.folders.get().snapshot["duplicate_content"] == 1


@pytest.mark.django_db
def test_finished_and_interrupted_bindings_reconcile_without_new_job(setup_inbox):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    row = m.InboxObservation.objects.get()
    Job.objects.filter(pk=row.bound_job_id).update(status="REVIEW_REQUIRED")
    observer.tick(now=now + timedelta(seconds=4))
    assert m.InboxObservation.objects.get().state == "QUEUED" and Job.objects.count() == 1
    m.IndexEntry.objects.filter(scan__job_id=row.bound_job_id).update(state="COPIED")
    Job.objects.filter(pk=row.bound_job_id).update(status="SUCCEEDED")
    observer.tick(now=now + timedelta(seconds=6))
    assert m.InboxObservation.objects.get().state == "PROCESSED" and Job.objects.count() == 1
    observer.close()


@pytest.mark.django_db
def test_disabled_watching_still_records_completed_job(setup_inbox, settings):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    row = m.InboxObservation.objects.get()
    m.IndexEntry.objects.filter(scan__job_id=row.bound_job_id).update(state="COPIED")
    Job.objects.filter(pk=row.bound_job_id).update(status="SUCCEEDED")
    settings.INBOX_ENABLED = False
    observer.tick(now=now + timedelta(seconds=4))
    row.refresh_from_db()
    assert row.state == "PROCESSED" and Job.objects.count() == 1
    observer.close()


@pytest.mark.django_db
def test_binding_failure_rolls_back_observation_and_job(setup_inbox, monkeypatch):
    source, watch, now = setup_inbox
    source.entries["one.pdf"] = info()
    observer = inbox.Observer()
    observer.tick(now=now)
    original = m.InboxObservation.save

    def fail_binding(row, *args, **kwargs):
        if row.bound_job_id:
            raise RuntimeError("Synthetic interruption before binding commit")
        return original(row, *args, **kwargs)

    monkeypatch.setattr(m.InboxObservation, "save", fail_binding)
    with pytest.raises(RuntimeError, match="Synthetic interruption"):
        observer.tick(now=now + timedelta(seconds=2))
    assert not Job.objects.exists()
    assert m.InboxObservation.objects.get().state == "OBSERVING"
    monkeypatch.setattr(m.InboxObservation, "save", original)
    observer.close()
    observer = inbox.Observer()
    observer.tick(now=now + timedelta(seconds=4))
    assert Job.objects.count() == 1
    assert m.InboxObservation.objects.get().state == "QUEUED"
    observer.close()


@pytest.mark.django_db
def test_stable_sibling_and_positive_time_window(setup_inbox):
    source, watch, now = setup_inbox
    watch.stability_seconds = 30
    watch.save()
    source.entries = {"finished.pdf": info(), "writing.pdf": info(2)}
    observer = inbox.Observer()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    assert not Job.objects.exists()
    source.entries["writing.pdf"] = info(3)
    observer.tick(now=now + timedelta(seconds=31))
    scan = Job.objects.get().index_scan
    assert list(scan.entries.values_list("relative_path", flat=True)) == ["inbox/finished.pdf"]
    assert m.InboxObservation.objects.get(relative_path="inbox/writing.pdf", current=True).bound_job_id is None
    observer.close()


@pytest.mark.django_db
def test_two_watches_and_mid_directory_restart_do_not_starve(setup_inbox, monkeypatch):
    source, watch, now = setup_inbox
    second = m.InboxWatch.objects.create(relative_path="second", enabled=True)
    monkeypatch.setattr(inbox.limits, "MAX_ENTRIES_PER_TICK", 2)
    source.entries = {f"{n}.pdf": info(n + 1) for n in range(7)}
    observer = inbox.Observer()
    for n in range(4):
        observer.tick(now=now + timedelta(seconds=n))
    observer.close()  # Each watch has a persisted offset of four entries.
    observer = inbox.Observer()
    for n in range(4, 12):
        observer.tick(now=now + timedelta(seconds=n))
    assert m.InboxObservation.objects.filter(watch=watch).count() == 7
    assert m.InboxObservation.objects.filter(watch=second).count() == 7
    observer.close()


@pytest.mark.django_db
def test_stale_subset_entry_fails_without_observing_new_bytes(monkeypatch):
    from core.files import FileError

    job = indexing.queue_index("inbox", subset=[{"path": "inbox/new.pdf", "kind": "FILE", "fingerprint": [1] * 5}])
    context = SimpleNamespace(using="default", job_id=job.pk, checkpoint=lambda: None, commit_metadata=lambda f: f())

    def changed(*args, **kwargs):
        assert kwargs["expected"] == [1] * 5
        raise FileError("SOURCE_CHANGED")

    monkeypatch.setattr(indexing.inventory, "read_hash", changed)
    entry = job.index_scan.entries.get()
    indexing._entry(context, entry, {"RAW": object()}, object())
    entry.refresh_from_db()
    assert entry.state == "FAILED" and entry.error_code == "SOURCE_CHANGED"
    assert not m.SourceVersion.objects.exists() and not m.ArchiveFile.objects.exists()


@pytest.mark.django_db
def test_real_read_only_adapter_observation(tmp_path, settings):
    root = tmp_path / "raw"
    root.mkdir()
    selected = root / "inbox"
    selected.mkdir()
    path = selected / "one.pdf"
    path.write_bytes(b"synthetic stable source")
    settings.SOURCE_DIR = root
    settings.INBOX_ENABLED = True
    m.InboxWatch.objects.create(relative_path="inbox", enabled=True, stability_seconds=1, stable_observations=2)
    observer = inbox.Observer()
    now = timezone.now()
    observer.tick(now=now)
    observer.tick(now=now + timedelta(seconds=2))
    assert m.InboxObservation.objects.get().state == "QUEUED"
    assert path.read_bytes() == b"synthetic stable source"
    observer.close()


@pytest.mark.django_db
def test_subset_run_does_not_enumerate_or_publish_whole_folder_status(monkeypatch):
    from contextlib import nullcontext

    job = indexing.queue_index("inbox", subset=[{"path": "inbox/new.pdf", "kind": "FILE", "fingerprint": [1] * 5}])
    context = SimpleNamespace(
        using="default",
        job_id=job.pk,
        payload=job.payload,
        checkpoint=lambda progress=None: None,
        commit_metadata=lambda f: f(),
    )
    monkeypatch.setattr(indexing.p, "_open_roots", lambda *args: {"RAW": object(), "DATA": object()})
    monkeypatch.setattr(indexing.p, "_processor", lambda *args: object())
    monkeypatch.setattr("apps.archive.status.open_status", lambda *args: nullcontext(object()))

    def forbidden(*args, **kwargs):
        raise AssertionError("Subset must never enumerate or publish whole-folder status")

    monkeypatch.setattr(indexing.inventory, "scan", forbidden)
    monkeypatch.setattr("apps.archive.status.publish_status", forbidden)
    monkeypatch.setattr(
        indexing,
        "_entry",
        lambda context, entry, *args: m.IndexEntry.objects.filter(pk=entry.pk).update(state="COPIED"),
    )
    indexing.run(context)
    job.index_scan.refresh_from_db()
    assert job.index_scan.completed
    assert job.index_scan.folders.get().snapshot["subset"] is True
