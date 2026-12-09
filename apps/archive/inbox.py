"""Conservative persistent observation; ingestion remains INDEX_SCAN-owned."""

import stat
import time
from pathlib import PurePosixPath

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.archive import inbox_config as limits
from apps.archive import indexing
from apps.archive import models as m
from apps.archive.services import ArchiveConflict
from core import files
from core.paths import relative_path


def _observe(watch, path, info, now, using):
    fingerprint = list(files.fingerprint(info))
    row = m.InboxObservation.objects.using(using).filter(watch=watch, relative_path=path, current=True).first()
    if row and (row.fingerprint != fingerprint or row.state == "MISSING"):
        row.current = False
        if not row.bound_job_id:
            row.state = "CHANGED"
        row.save(using=using)
        row = None
    if row is None:
        row = m.InboxObservation(
            watch=watch,
            relative_path=path,
            fingerprint=fingerprint,
            first_seen_at=now,
            last_seen_at=now,
            observation_count=1,
        )
    elif now > row.last_seen_at:
        row.observation_count += 1
        row.last_seen_at = now
    row.seen_cycle = watch.cycle
    if not row.bound_job_id:
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            row.state, row.error_code = "UNSAFE", "UNSAFE_FILE"
        elif PurePosixPath(path).suffix.casefold() != ".pdf":
            row.state, row.error_code = "SKIPPED", "NOT_PDF"
        elif not 0 < info.st_size <= min(settings.PDF_MAX_BYTES, 104_857_600):
            row.state, row.error_code = "OVERSIZED", "LIMIT_EXCEEDED"
        elif row.observation_count >= max(2, watch.stable_observations) and (
            now - row.first_seen_at
        ).total_seconds() >= max(1, watch.stability_seconds):
            row.state = "STABLE"
            row.stable_since = row.stable_since or now
        else:
            # Saved stricter policies also apply to observations waiting behind
            # overlapping scans; a previous STABLE state is not a reservation.
            row.state = "OBSERVING"
            row.stable_since = None
    row.save(using=using)
    return row


def _bind(watch, rows, using):
    eligible = [row for row in rows if row.state == "STABLE" and not row.bound_job_id]
    if not eligible:
        return
    if (
        m.InboxObservation.objects.using(using).filter(bound_job__status__in=["QUEUED", "RUNNING"]).count()
        >= limits.MAX_QUEUED_OBSERVATIONS
    ):
        return
    try:
        # An active overlapping manual scan is deliberately not bound: it may
        # already have captured its inventory. The stable row retries next cycle.
        job = indexing.queue_index(
            watch.relative_path,
            request_ocr=watch.request_ocr,
            using=using,
            subset=[{"path": row.relative_path, "kind": "FILE", "fingerprint": row.fingerprint} for row in eligible],
        )
    except ArchiveConflict:
        return
    for row in eligible:
        row.bound_job = job
        row.state = "QUEUED"
        row.attempts += 1
        row.save(using=using)


def _reconcile(using):
    rows = (
        m.InboxObservation.objects.using(using)
        .filter(state="QUEUED")
        .exclude(bound_job__status__in=["QUEUED", "RUNNING", "REVIEW_REQUIRED"])
        .select_related("bound_job")
        .order_by("last_seen_at")[: limits.MAX_ENTRIES_PER_TICK]
    )
    for row in rows:
        entry = (
            m.IndexEntry.objects.using(using)
            .filter(scan__job_id=row.bound_job_id, relative_path=row.relative_path)
            .first()
        )
        if row.bound_job.status == "REVIEW_REQUIRED":
            continue  # Keep the binding; operator recovery remains authoritative.
        row.source_version_id = entry.source_version_id if entry else None
        row.state = "PROCESSED" if entry and entry.state == "COPIED" else "FAILED"
        row.error_code = (entry.error_code if entry else "") or (
            "" if row.state == "PROCESSED" else row.bound_job.error_code or "IMPORT_FAILED"
        )
        row.save(using=using)


class Observer:
    """One idle-worker iterator, never a thread or independent ingestion service.

    Lazy safe adapter iterators are retained between ticks so directories larger
    than the cap cannot starve. Persisted offsets are replayed in bounded ticks
    after restart (replay never counts as an observation). Enumeration order may
    change on restart; subsequent complete cycles revisit all entries.
    """

    def __init__(self):
        self.iterator = None
        self.key = None
        self.replayed = 0
        self.streams = {}

    def close(self):
        self._close_current()
        for iterator, _ in self.streams.values():
            iterator.close()
        self.streams.clear()

    def _close_current(self):
        if self.iterator is not None:
            self.iterator.close()
        self.streams.pop(self.key, None)
        self.iterator, self.key = None, None

    def _entries(self, path):
        with files.source_root(settings.SOURCE_DIR) as root, root.directory_entries(path) as (_, entries):
            yield from entries

    def tick(self, *, using="default", now=None):
        # Disabling observation must not freeze the recorded outcome of an
        # already queued ordinary ingestion job. No new import is created here.
        _reconcile(using)
        if not limits.is_enabled():
            self.close()
            return 0
        now = now or timezone.now()
        deadline = time.monotonic() + limits.TICK_DEADLINE_SECONDS
        watch_ids = set(m.InboxWatch.objects.using(using).filter(enabled=True).values_list("pk", flat=True))
        for key in list(self.streams):
            if key[0] not in watch_ids:
                self.streams.pop(key)[0].close()
        watch = m.InboxWatch.objects.using(using).filter(enabled=True).order_by("last_scanned_at", "id").first()
        if watch is None:
            self.close()
            return 0
        pending = watch.traversal or [[watch.relative_path, 0]]
        path, offset = pending[0]
        key = (watch.pk, path, watch.cycle)
        if self.key != key:
            if self.key is not None:
                self.streams[self.key] = (self.iterator, self.replayed)
            self.key = key
            self.iterator, self.replayed = self.streams.pop(key, (None, 0))
            if self.iterator is None:
                self.iterator = self._entries(path)
        observed, consumed, complete = [], 0, False
        watch.last_scan_error = ""
        try:
            while consumed < limits.MAX_ENTRIES_PER_TICK and time.monotonic() < deadline:
                try:
                    name, info = next(self.iterator)
                except StopIteration:
                    complete = True
                    self._close_current()
                    break
                consumed += 1
                if self.replayed < offset:
                    self.replayed += 1
                    continue
                child = relative_path(str(PurePosixPath(path, name)))
                pending[0][1] += 1
                self.replayed += 1
                if stat.S_ISDIR(info.st_mode):
                    if len(pending) >= limits.MAX_PENDING_DIRECTORIES:
                        raise files.FileError("DIRECTORY_LIMIT")
                    pending.append([child, 0])
                else:
                    observed.append((child, info))
            if complete:
                pending.pop(0)
            with transaction.atomic(using=using):
                # Same SQLite serialization primitive as manual index selection.
                m.SourceFolder.objects.using(using).get_or_create(relative_path="")
                m.SourceFolder.objects.using(using).filter(relative_path="").update(revision=F("revision") + 1)
                policy = m.InboxWatch.objects.using(using).get(pk=watch.pk)
                if not policy.enabled:
                    self._close_current()
                    return consumed
                watch.stability_seconds = policy.stability_seconds
                watch.stable_observations = policy.stable_observations
                watch.request_ocr = policy.request_ocr
                rows = [_observe(watch, child, info, now, using) for child, info in observed]
                try:
                    _bind(watch, rows, using)
                except indexing.ocr_runtime.Unavailable as error:
                    watch.last_scan_error = error.code
                if not pending:
                    m.InboxObservation.objects.using(using).filter(watch=watch, current=True, bound_job=None).exclude(
                        seen_cycle=watch.cycle
                    ).update(state="MISSING", error_code="SOURCE_MISSING")
                    watch.cycle += 1
                watch.traversal = pending
                watch.last_scanned_at = now
                watch.last_scan_state = "OBSERVING"
                watch.save(using=using)
        except (files.FileError, OSError, ValueError) as error:
            self._close_current()
            m.InboxWatch.objects.using(using).filter(pk=watch.pk).update(
                traversal=[],
                last_scanned_at=now,
                last_scan_state="FAILED",
                last_scan_error=error.code if isinstance(error, files.FileError) else "INBOX_SCAN_FAILED",
                cycle=F("cycle") + 1,
            )
        return consumed
