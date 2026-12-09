"""Focused synthetic tests for the read-only numbered import proposal (WP-43).

All fixtures are synthetic deterministic database rows only: no RAW or CLEAN
filesystem access, no background job work, no real association notes or
personal data (GR-14).  The adapter under test is read-only; these tests
additionally prove that it mutates no database, list or archive state.
"""

import hashlib
from pathlib import Path
from uuid import uuid4

import pytest

from apps.archive import models as m
from apps.jobs.models import Job
from apps.projects import numbered_import as ni
from apps.projects.models import Project, ProjectPosition
from core import paths as core_paths
from core.numbered_folders import (
    CANDIDATE,
    MAX_FILES,
    NUMBER_TITLE_CONFLICT,
    TITLE_NUMBER_CONFLICT,
    NumberedFolderProposal,
)
from core.numbered_folders import REJECTED as PLANNER_REJECTED

ROOT = "Stimmen"
ALT1 = f"{ROOT}/Altsax-1"
KORNETT = f"{ROOT}/Kornett"
ALT1_01 = f"{ALT1}/01_Radetzkymarsch.pdf"
ALT1_02 = f"{ALT1}/02_Triumphmarsch.pdf"
KOR_01 = f"{KORNETT}/01_Radetzkymarsch.pdf"
KOR_02 = f"{KORNETT}/02_Triumphmarsch.pdf"
KOR_03 = f"{KORNETT}/03_Triumph_Marsch.pdf"
ALT1_TXT = f"{ALT1}/01_Radetzkymarsch.txt"


def _digest(name):
    return hashlib.sha256(f"synthetic:{name}".encode()).hexdigest()


def _hash(n):
    return hashlib.sha256(f"synthetic-hash-{n}".encode()).hexdigest()


def _pdf_page(width=595, height=842):
    return {
        "media_box": [0, 0, width, height],
        "crop_box": [0, 0, width, height],
        "user_unit": 1,
        "rotation": 0,
        "width_points": width,
        "height_points": height,
    }


def _scan(using, selected_path=ROOT, *, subset=False, ready=True, completed=True):
    job = Job.objects.using(using).create(kind="INDEX_SCAN", payload={"scan_id": str(uuid4())})
    return m.IndexScan.objects.using(using).create(
        job=job, selected_path=selected_path, subset=subset, inventory_ready=ready, completed=completed
    )


def _folder(using, relative_path):
    return m.SourceFolder.objects.using(using).create(relative_path=relative_path)


def _file(using, folder, path, *, presence="PRESENT", revision=3):
    return m.SourceFile.objects.using(using).create(
        folder=folder, relative_path=path, presence=presence, revision=revision
    )


def _version(using, file, digest, *, pdf_state="VALID", size=256, revision=1):
    version = m.SourceVersion.objects.using(using).create(
        source_file=file,
        sha256=digest,
        byte_size=size,
        source_mtime_ns=123,
        pdf_state=pdf_state,
        page_info=[_pdf_page()] if pdf_state == "VALID" else [],
    )
    if revision != 1:
        m.SourceVersion.objects.using(using).filter(pk=version.pk).update(revision=revision)
    return version


def _pin(using, file, version):
    file.current_version = version
    file.save(using=using)


def _entry(using, scan, folder, path, *, kind="FILE", state="PENDING", sha="", version=None, error_code=""):
    return m.IndexEntry.objects.using(using).create(
        scan=scan,
        folder=folder,
        relative_path=path,
        fingerprint=[1, 2, 3, 4, 5],
        kind=kind,
        state=state,
        sha256=sha,
        source_version=version,
        error_code=error_code,
    )


def _copy(using, scan, folder, path, *, digest=None, presence="PRESENT", state="COPIED"):
    """One synthetic COPIED/SKIPPED row with a consistent (or not) pin."""
    digest = digest or _digest(path)
    file = _file(using, folder, path, presence=presence)
    version = _version(using, file, digest)
    _pin(using, file, version)
    return _entry(using, scan, folder, path, state=state, sha=digest, version=version)


def _counts(using):
    return {
        "scans": m.IndexScan.objects.using(using).count(),
        "entries": m.IndexEntry.objects.using(using).count(),
        "source_files": m.SourceFile.objects.using(using).count(),
        "source_versions": m.SourceVersion.objects.using(using).count(),
        "folders": m.SourceFolder.objects.using(using).count(),
        "jobs": Job.objects.using(using).count(),
        "archive_files": m.ArchiveFile.objects.using(using).count(),
        "positions": ProjectPosition.objects.using(using).count(),
        "projects": Project.objects.using(using).count(),
    }


def _snapshot(using):
    """All involved rows, deterministically, as plain comparable data."""
    scans = [
        (str(scan.pk), scan.selected_path, scan.subset, scan.inventory_ready, scan.completed)
        for scan in m.IndexScan.objects.using(using).order_by("pk")
    ]
    entries = [
        (
            str(entry.pk),
            entry.relative_path,
            entry.kind,
            entry.state,
            entry.sha256,
            entry.error_code,
            str(entry.source_version_id) if entry.source_version_id else None,
        )
        for entry in m.IndexEntry.objects.using(using).order_by("relative_path")
    ]
    files = [
        (
            str(source.pk),
            source.relative_path,
            source.presence,
            source.revision,
            str(source.current_version_id) if source.current_version_id else None,
        )
        for source in m.SourceFile.objects.using(using).order_by("pk")
    ]
    versions = [
        (str(version.pk), version.sha256, version.byte_size, version.pdf_state, version.revision)
        for version in m.SourceVersion.objects.using(using).order_by("pk")
    ]
    folders = [
        (str(folder.pk), folder.relative_path, folder.revision, folder.index_state)
        for folder in m.SourceFolder.objects.using(using).order_by("pk")
    ]
    projects = [
        (str(project.pk), project.name, project.revision, str(project.updated_at))
        for project in Project.objects.using(using).order_by("pk")
    ]
    positions = [
        (str(position.pk), str(position.project_id), position.order, position.active)
        for position in ProjectPosition.objects.using(using).order_by("pk")
    ]
    return {
        "scans": scans,
        "entries": entries,
        "files": files,
        "versions": versions,
        "folders": folders,
        "projects": projects,
        "positions": positions,
    }


def _identity_rejects(using):
    """Invalid and unknown identities all fail closed, before and after use."""
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(0, using=using)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(-1, using=using)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(True, using=using)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(1.5, using=using)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal("not-a-scan", using=using)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(None, using=using)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(12, using=using)


@pytest.mark.django_db
def test_complete_scan_yields_eligible_evidence_and_shared_positions():
    using = "default"
    project = Project.objects.using(using).create(name="Synthetic Marsch")
    ProjectPosition.objects.using(using).create(project=project, order=1)
    scan = _scan(using)
    alt = _folder(using, ALT1)
    kornett = _folder(using, KORNETT)
    a11 = _copy(using, scan, alt, ALT1_01)
    _copy(using, scan, alt, ALT1_02)
    _copy(using, scan, kornett, KOR_01)
    _copy(using, scan, kornett, KOR_02)

    before = (_counts(using), _snapshot(using))
    result = ni.build_indexed_proposal(scan.pk, using=using)
    assert before == (_counts(using), _snapshot(using)), "the proposal must not mutate database, list or archive state"
    _identity_rejects(using)

    assert result.scan_id == str(scan.pk)
    assert result.selected_path == ROOT
    assert result.subset is False
    assert result.complete_coverage is True
    assert result.entry_count == 4
    assert all(entry.status == ni.ELIGIBLE for entry in result.entries)

    by_path = {entry.original_path: entry for entry in result.entries}
    reference = by_path[ALT1_01]
    assert reference.reference == "Altsax-1/01_Radetzkymarsch.pdf"
    assert reference.index_entry_id == str(a11.pk)
    assert (reference.state, reference.kind, reference.error_code) == ("COPIED", "FILE", "")
    assert reference.source_version_id == str(a11.source_version_id)
    assert reference.source_sha256 == _digest(ALT1_01)
    assert reference.source_file_id == str(a11.source_version.source_file_id)
    assert reference.current_version_id == reference.source_version_id
    assert reference.source_revision == 3
    assert reference.pinned_version_revision == 1
    assert reference.presence == "PRESENT"

    # One shared list across parts; no approval or mutation anywhere.
    assert [position.number for position in result.proposal.positions] == [1, 2]
    assert result.proposal.positions[0].parts == ("Altsax-1", "Kornett")
    assert all(entry.status == CANDIDATE for entry in result.proposal.entries)
    assert result.proposal.gaps == ()


@pytest.mark.django_db
def test_pending_and_failed_entries_stay_visible_and_never_eligible():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    kornett = _folder(using, KORNETT)
    pending = _entry(using, scan, alt, ALT1_01)
    failed = _entry(using, scan, alt, ALT1_02, state="FAILED", sha="9" * 64, error_code="INVALID_PDF")
    _copy(using, scan, kornett, KOR_01)

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_path = {entry.original_path: entry for entry in result.entries}
    assert by_path[ALT1_01].status == ni.REJECTED
    assert by_path[ALT1_01].issues == (ni.PENDING_ENTRY,)
    assert by_path[ALT1_01].reference == "Altsax-1/01_Radetzkymarsch.pdf"
    assert by_path[ALT1_01].source_version_id is None
    assert by_path[ALT1_02].status == ni.REJECTED
    assert by_path[ALT1_02].issues == (ni.FAILED_ENTRY,)
    assert by_path[ALT1_02].error_code == "INVALID_PDF"
    assert by_path[KOR_01].status == ni.ELIGIBLE
    # Only the COPIED, consistent row reaches the planner input.
    assert [entry.path for entry in result.proposal.entries] == ["Kornett/01_Radetzkymarsch.pdf"]
    # The stored rows keep their recorded states.
    assert m.IndexEntry.objects.using(using).get(pk=pending.pk).state == "PENDING"
    assert m.IndexEntry.objects.using(using).get(pk=failed.pk).error_code == "INVALID_PDF"


@pytest.mark.django_db
def test_subset_scan_is_explicit_coverage_not_complete_claim():
    using = "default"
    scan = _scan(using, selected_path=ALT1, subset=True)
    alt = _folder(using, ALT1)
    _copy(using, scan, alt, ALT1_01)
    _copy(using, scan, alt, ALT1_02)

    result = ni.build_indexed_proposal(scan.pk, using=using)
    assert result.subset is True
    assert result.complete_coverage is False
    assert result.selected_path == ALT1
    assert {entry.reference for entry in result.entries} == {"01_Radetzkymarsch.pdf", "02_Triumphmarsch.pdf"}
    assert all(entry.status == ni.ELIGIBLE for entry in result.entries)
    # Inside a part root the planner references are bare file names, which the
    # planner rejects by depth; the evidence stays visible either way.
    assert {entry.path for entry in result.proposal.entries} == {"01_Radetzkymarsch.pdf", "02_Triumphmarsch.pdf"}
    assert all(
        entry.status == PLANNER_REJECTED and entry.issues == ("UNEXPECTED_DEPTH",) for entry in result.proposal.entries
    )


@pytest.mark.django_db
def test_nested_selected_root_strips_path_before_planning():
    using = "default"
    deeper = f"{ROOT}/2026/Aufstellung"
    scan = _scan(using, selected_path=deeper)
    folder = _folder(using, f"{deeper}/Altsax-1")
    first = _copy(using, scan, folder, f"{deeper}/Altsax-1/01_Radetzkymarsch.pdf")

    result = ni.build_indexed_proposal(scan.pk, using=using)
    entry = result.entries[0]
    assert entry.original_path == f"{deeper}/Altsax-1/01_Radetzkymarsch.pdf"
    assert entry.reference == "Altsax-1/01_Radetzkymarsch.pdf"
    assert entry.status == ni.ELIGIBLE
    assert entry.source_version_id == str(first.source_version_id)
    assert result.proposal.positions[0].number == 1
    assert result.proposal.positions[0].parts == ("Altsax-1",)


@pytest.mark.django_db
def test_outside_root_and_unsafe_evidence_is_rejected_not_relabeled():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    andere = _folder(using, "Andere/andere")
    _copy(using, scan, alt, ALT1_01)
    outside = _copy(using, scan, andere, "Andere/andere/09_Spaziergang.pdf")
    unsafe = _entry(
        using,
        scan,
        alt,
        f"{ALT1}/notasafe.pdf",
        kind="UNSAFE",
        state="FAILED",
        error_code="UNSAFE_FILE",
    )

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_path = {entry.original_path: entry for entry in result.entries}
    assert by_path[ALT1_01].status == ni.ELIGIBLE
    assert by_path["Andere/andere/09_Spaziergang.pdf"].status == ni.REJECTED
    assert by_path["Andere/andere/09_Spaziergang.pdf"].issues == (ni.OUTSIDE_ROOT,)
    assert by_path["Andere/andere/09_Spaziergang.pdf"].reference == ""
    # The rejected row still carries its full pinned source evidence.
    assert by_path["Andere/andere/09_Spaziergang.pdf"].source_version_id == str(outside.source_version_id)
    assert by_path["Andere/andere/09_Spaziergang.pdf"].source_sha256 == _digest("Andere/andere/09_Spaziergang.pdf")
    assert by_path[f"{ALT1}/notasafe.pdf"].status == ni.REJECTED
    assert by_path[f"{ALT1}/notasafe.pdf"].issues == (ni.FAILED_ENTRY,)
    assert by_path[f"{ALT1}/notasafe.pdf"].kind == "UNSAFE"
    assert by_path[f"{ALT1}/notasafe.pdf"].error_code == "UNSAFE_FILE"
    assert by_path[f"{ALT1}/notasafe.pdf"].reference == "Altsax-1/notasafe.pdf"
    # No outside-root or unsafe evidence ever becomes a legitimate candidate.
    assert [entry.path for entry in result.proposal.entries] == ["Altsax-1/01_Radetzkymarsch.pdf"]
    assert [entry.path for entry in result.proposal.entries if entry.status == CANDIDATE] == [
        "Altsax-1/01_Radetzkymarsch.pdf"
    ]
    # The stored rows keep their recorded references and states.
    assert m.IndexEntry.objects.using(using).get(pk=outside.pk).relative_path == "Andere/andere/09_Spaziergang.pdf"
    assert m.IndexEntry.objects.using(using).get(pk=unsafe.pk).state == "FAILED"


def test_reference_stripping_fails_closed_on_inconsistent_paths():
    """The reference derivation never relabels inconsistent references."""
    assert ni._reference("a\\b.pdf", "") == ("", (ni.UNSAFE_PATH,))
    assert ni._reference("", "") == ("", (ni.UNSAFE_PATH,))
    assert ni._reference(None, "") == ("", (ni.UNSAFE_PATH,))
    assert ni._reference("x" * (ni.MAX_PATH_LENGTH + 1), "") == ("", (ni.UNSAFE_PATH,))
    assert ni._reference("a/./b.pdf", "") == ("", (ni.NONCANONICAL_PATH,))
    assert ni._reference("a//b.pdf", "") == ("", (ni.NONCANONICAL_PATH,))
    assert ni._reference("a/../b.pdf", "") == ("", (ni.NONCANONICAL_PATH,))
    assert ni._reference("top/a.pdf", "top/mid") == ("", (ni.OUTSIDE_ROOT,))
    assert ni._reference("other/a.pdf", "top") == ("", (ni.OUTSIDE_ROOT,))
    assert ni._reference("top", "top") == ("", (ni.INCONSISTENT_ENTRY,))
    assert ni._reference("top/mid/a.pdf", "top") == ("mid/a.pdf", ())
    assert ni._reference("top/mid/a.pdf", "") == ("top/mid/a.pdf", ())
    assert ni._reference("a/b.pdf", "") == ("a/b.pdf", ())
    for path in ("C:/a.pdf", "a/\x00b.pdf", "a/\ud800b.pdf"):
        assert ni._reference(path, "") == ("", (ni.UNSAFE_PATH,))
    assert ni._reference("a/b.pdf", "a/..") == ("", (ni.UNSAFE_PATH,))
    # The canonical scanner cannot even produce these references; the adapter's
    # defensive checks mirror the canonical contract instead of trusting input.
    for value in ("../escape.pdf", "a//b.pdf", "a\\b.pdf"):
        with pytest.raises(ValueError):
            core_paths.relative_path(value)


@pytest.mark.django_db
def test_skipped_failed_and_invalid_source_evidence_is_explicit():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    kornett = _folder(using, KORNETT)

    skipped = _entry(using, scan, alt, ALT1_TXT, state="SKIPPED")
    failed = _entry(
        using,
        scan,
        kornett,
        f"{KORNETT}/01_Radetzkymarsch.pdf",
        state="FAILED",
        sha="9" * 64,
        error_code="INVALID_PDF",
    )
    invalid = _copy(using, scan, kornett, KOR_02)
    m.SourceVersion.objects.using(using).filter(pk=invalid.source_version_id).update(pdf_state="INVALID")

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_path = {entry.original_path: entry for entry in result.entries}
    assert by_path[ALT1_TXT].status == ni.REJECTED
    assert by_path[ALT1_TXT].issues == (ni.NON_PDF,)
    assert by_path[ALT1_TXT].reference == "Altsax-1/01_Radetzkymarsch.txt"
    assert by_path[ALT1_TXT].source_version_id is None
    assert by_path[f"{KORNETT}/01_Radetzkymarsch.pdf"].issues == (ni.FAILED_ENTRY,)
    assert by_path[KOR_02].issues == (ni.INVALID_SOURCE,)
    assert result.proposal.entries == ()
    # The stored rows keep their recorded states.
    assert m.IndexEntry.objects.using(using).get(pk=skipped.pk).state == "SKIPPED"
    assert m.IndexEntry.objects.using(using).get(pk=failed.pk).error_code == "INVALID_PDF"
    assert m.SourceVersion.objects.using(using).get(pk=invalid.source_version_id).pdf_state == "INVALID"


@pytest.mark.django_db
def test_hash_path_and_current_version_mismatches_are_explicit():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    kornett = _folder(using, KORNETT)

    # Entry hash differs from the pinned version's recorded hash.
    version = _version(using, _file(using, alt, ALT1_01), _digest(ALT1_01))
    alt_file = m.SourceFile.objects.using(using).get(relative_path=ALT1_01)
    _pin(using, alt_file, version)
    _entry(using, scan, alt, ALT1_01, state="COPIED", sha="9" * 64, version=version)

    # Entry path differs from the owning source file's canonical path.
    path_file = _file(using, alt, f"{ALT1}/wrong.pdf")
    path_version = _version(using, path_file, _digest("wrong"))
    _pin(using, path_file, path_version)
    _entry(using, scan, alt, ALT1_02, state="COPIED", sha=_digest("wrong"), version=path_version)

    # The pinned version is no longer the source file's current version.
    stale_file = _file(using, kornett, KOR_01)
    stale_first = _version(using, stale_file, _digest(KOR_01))
    stale_second = _version(using, stale_file, _hash(2), revision=2)
    _pin(using, stale_file, stale_second)
    _entry(using, scan, kornett, KOR_01, state="COPIED", sha=_digest(KOR_01), version=stale_first)

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_path = {entry.original_path: entry for entry in result.entries}
    assert by_path[ALT1_01].issues == (ni.MISMATCHED_SOURCE,)
    assert by_path[ALT1_02].issues == (ni.MISMATCHED_SOURCE,)
    assert by_path[KOR_01].issues == (ni.STALE_SOURCE,)
    assert by_path[KOR_01].current_version_id == str(stale_second.pk)
    assert by_path[KOR_01].pinned_version_revision == 1
    assert by_path[KOR_01].source_revision == 3
    assert by_path[KOR_01].source_version_id == str(stale_first.pk)
    assert result.proposal.entries == ()
    # The stored state is untouched: the file still points at version two.
    assert m.SourceFile.objects.using(using).get(pk=stale_file.pk).current_version_id == stale_second.pk


@pytest.mark.django_db
def test_missing_and_unpinned_sources_stay_visible_evidence():
    using = "default"
    scan = _scan(using)
    kornett = _folder(using, KORNETT)
    alt = _folder(using, ALT1)

    missing = _copy(using, scan, kornett, KOR_01, presence="MISSING")
    file = _file(using, alt, ALT1_01)
    version = _version(using, file, _digest(ALT1_01))
    # The file never became the version's current source: the pin evidence
    # stays visible, but the row is not eligible.
    _entry(using, scan, alt, ALT1_01, state="COPIED", sha=_digest(ALT1_01), version=version)
    # A COPIED row without any pinned version cannot be eligible either.
    _entry(using, scan, alt, ALT1_02, state="COPIED", sha=_digest(ALT1_02))

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_path = {entry.original_path: entry for entry in result.entries}
    assert by_path[KOR_01].issues == (ni.MISSING_SOURCE,)
    assert by_path[KOR_01].presence == "MISSING"
    assert by_path[KOR_01].source_version_id == str(missing.source_version_id)
    assert by_path[ALT1_01].issues == (ni.STALE_SOURCE,)
    assert by_path[ALT1_01].current_version_id is None
    assert by_path[ALT1_02].issues == (ni.SOURCE_NOT_PINNED,)
    assert by_path[ALT1_02].source_version_id is None
    assert by_path[ALT1_02].presence == ""
    assert result.proposal.entries == ()
    assert m.SourceFile.objects.using(using).get(pk=file.pk).current_version_id is None


@pytest.mark.django_db
def test_malformed_naming_stays_visible_without_auto_repair():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    long_title = "R" * 513
    for path in (
        f"{ALT1}/00_Radetzky.pdf",  # OUT_OF_RANGE_NUMBER
        f"{ALT1}/04_.pdf",  # MISSING_TITLE
        f"{ALT1}/05_{long_title}.pdf",  # TITLE_TOO_LONG
    ):
        _copy(using, scan, alt, path)
    _copy(using, scan, alt, f"{ALT1}/06_Gute.pdf")

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_path = {entry.original_path: entry for entry in result.entries}
    assert by_path[f"{ALT1}/00_Radetzky.pdf"].status == ni.ELIGIBLE
    assert by_path[f"{ALT1}/04_.pdf"].status == ni.ELIGIBLE
    assert by_path[f"{ALT1}/05_{long_title}.pdf"].status == ni.ELIGIBLE
    assert by_path[f"{ALT1}/06_Gute.pdf"].status == ni.ELIGIBLE
    # The core planner keeps the rejected naming evidence instead of inventing titles.
    rejected = {entry.path: entry.issues for entry in result.proposal.entries if entry.status == PLANNER_REJECTED}
    assert set(rejected) == {
        "Altsax-1/00_Radetzky.pdf",
        "Altsax-1/04_.pdf",
        f"Altsax-1/05_{long_title}.pdf",
    }
    assert "OUT_OF_RANGE_NUMBER" in rejected["Altsax-1/00_Radetzky.pdf"]
    assert "MISSING_TITLE" in rejected["Altsax-1/04_.pdf"]
    assert "TITLE_TOO_LONG" in rejected[f"Altsax-1/05_{long_title}.pdf"]
    assert [position.number for position in result.proposal.positions] == [6]
    # No catalog or list side effects of any kind.
    assert m.ArchiveFile.objects.using(using).count() == 0
    assert ProjectPosition.objects.using(using).count() == 0


@pytest.mark.django_db
def test_conflicting_inventory_names_require_a_decision():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    kornett = _folder(using, KORNETT)
    _copy(using, scan, alt, ALT1_01)
    _copy(using, scan, alt, f"{ALT1}/02_Radetzkymarsch.pdf")
    _copy(using, scan, alt, f"{ALT1}/03_Triumph.pdf")
    _copy(using, scan, kornett, KOR_01)
    _copy(using, scan, kornett, KOR_03)

    result = ni.build_indexed_proposal(scan.pk, using=using)
    by_number = {position.number: position for position in result.proposal.positions}
    # One shared list across parts: position 1 is proposed for both parts.
    assert by_number[1].parts == ("Altsax-1", "Kornett")
    assert by_number[1].titles == ("Radetzkymarsch",)
    # The shared title across positions 1/2 and the two titles on position 3
    # both require an explicit decision.
    assert all(by_number[number].conflict is True for number in (1, 2, 3))
    assert all(entry.status == ni.ELIGIBLE for entry in result.entries)
    flagged = {
        (entry.path, tuple(entry.issues))
        for entry in result.proposal.entries
        if NUMBER_TITLE_CONFLICT in entry.issues or TITLE_NUMBER_CONFLICT in entry.issues
    }
    assert flagged == {
        ("Altsax-1/01_Radetzkymarsch.pdf", (TITLE_NUMBER_CONFLICT,)),
        ("Altsax-1/02_Radetzkymarsch.pdf", (TITLE_NUMBER_CONFLICT,)),
        ("Altsax-1/03_Triumph.pdf", (NUMBER_TITLE_CONFLICT,)),
        ("Kornett/01_Radetzkymarsch.pdf", (TITLE_NUMBER_CONFLICT,)),
        ("Kornett/03_Triumph_Marsch.pdf", (NUMBER_TITLE_CONFLICT,)),
    }


@pytest.mark.django_db
def test_scan_readiness_and_identity_fail_closed():
    using = "default"
    ready = _scan(using, completed=False)
    not_ready = _scan(using, selected_path=f"{ROOT}/andere", ready=False)
    _folder(using, ALT1)

    with pytest.raises(ni.ScanNotReadyError):
        ni.build_indexed_proposal(ready.pk, using=using)
    with pytest.raises(ni.ScanNotReadyError):
        ni.build_indexed_proposal(not_ready.pk, using=using)
    _identity_rejects(using)

    # Unknown identities fail closed; not-ready scans stay unmutated.
    assert m.IndexScan.objects.using(using).get(pk=ready.pk).completed is False
    assert m.IndexScan.objects.using(using).get(pk=not_ready.pk).inventory_ready is False
    assert m.IndexEntry.objects.using(using).count() == 0


@pytest.mark.django_db
def test_invalid_selected_root_is_rejected_even_without_entries():
    scan = _scan("default")
    m.IndexScan.objects.filter(pk=scan.pk).update(selected_path="C:/invalid")
    with pytest.raises(ni.ProposalError, match="Invalid selected inventory root"):
        ni.build_indexed_proposal(scan.pk)


@pytest.mark.django_db
def test_boundedness_is_checked_before_fetching_rows():
    using = "default"
    scan = _scan(using)
    kornett = _folder(using, KORNETT)
    _copy(using, scan, kornett, KOR_01)
    result = ni.build_indexed_proposal(scan.pk, using=using)
    assert result.entry_count == 1

    def fill(scan_record, root, count):
        folder = _folder(using, root)
        for index in range(count):
            _entry(
                using,
                scan_record,
                folder,
                f"{root}/Altsax-1/{index % 97:02d}_Titel_{index}.pdf",
            )

    # Exactly at the bound the inventory is accepted; beyond it the call fails
    # closed on the count alone, before any row fetch, without partial output.
    at_bound = _scan(using, selected_path=f"{ROOT}/Grenze")
    fill(at_bound, f"{ROOT}/Grenze", MAX_FILES)
    bound_result = ni.build_indexed_proposal(at_bound.pk, using=using)
    assert bound_result.entry_count == MAX_FILES
    assert all(entry.status == ni.REJECTED and entry.issues == (ni.PENDING_ENTRY,) for entry in bound_result.entries)
    assert bound_result.proposal.entries == ()

    over = _scan(using, selected_path=f"{ROOT}/Über")
    fill(over, f"{ROOT}/Über", MAX_FILES + 1)
    with pytest.raises(ni.ProposalError):
        ni.build_indexed_proposal(over.pk, using=using)
    # The earlier read-only result is unchanged and the rows are intact.
    assert ni.build_indexed_proposal(scan.pk, using=using).entry_count == 1
    assert m.IndexEntry.objects.using(using).count() == 1 + MAX_FILES + MAX_FILES + 1


@pytest.mark.django_db
def test_deterministic_ordering_and_immutable_output():
    using = "default"
    scan = _scan(using)
    alt = _folder(using, ALT1)
    kornett = _folder(using, KORNETT)
    # Create rows deliberately out of canonical order.
    _copy(using, scan, kornett, KOR_02)
    _copy(using, scan, alt, ALT1_02)
    _copy(using, scan, alt, ALT1_01)
    _copy(using, scan, kornett, KOR_01)

    first = ni.build_indexed_proposal(scan.pk, using=using)
    second = ni.build_indexed_proposal(scan.pk, using=using)
    assert [entry.original_path for entry in first.entries] == [ALT1_01, ALT1_02, KOR_01, KOR_02]
    assert [entry.index_entry_id for entry in first.entries] == [
        str(m.IndexEntry.objects.using(using).get(relative_path=path).pk) for path in (ALT1_01, ALT1_02, KOR_01, KOR_02)
    ]
    assert first == second
    # The snapshot is frozen: no field can be reassigned.
    with pytest.raises(AttributeError):
        first.entries[0].status = "ELIGIBLE"
    with pytest.raises(AttributeError):
        first.subset = True
    # The core planner output is an independent, immutable value object.
    assert isinstance(first.proposal, NumberedFolderProposal)
    assert len(first.proposal.entries) == 4


def test_read_only_module_has_no_write_surface():
    source = (Path(__file__).resolve().parents[1] / "apps" / "projects" / "numbered_import.py").read_text(
        encoding="utf-8"
    )
    for token in (
        "transaction",
        ".save(",
        ".delete(",
        "Path(",
        "open(",
        "os.",
        "subprocess",
        "tempfile",
        "shutil",
        "sqlite3",
        "socket",
    ):
        assert token not in source, f"read-only module must not reference {token!r}"
    assert ".update(" not in source.replace("source_version__source_file", "")
