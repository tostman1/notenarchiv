# Windows portability verification

## Baseline and environment

The remote transfer `handoff/codex-windows-verification` at
`f7ffe8d2897865193b7fc057516541845c2f42aa` passed the exact subject and
`Handoff-Ready: yes` trailer gate. Its entire diff from Main
`1f92b50c29e16af792494b475f5c152e479560fb` updates the handoff and progress
records. The worktree was clean before switching. GitHub run
[47508129175](https://github.com/tostman1/notenarchiv/actions/runs/47508129175)
passed Foundation, Container, Windows shared runtime and changes on that exact
Main SHA. GitHub showed no open PRs or issues at takeover.

The Codex host ran CPython 3.12.14 (64-bit), SQLite 3.53.1, pytest 8.4.1, the
existing virtual environment and native PDFium, Node 24.22.3, Chrome and Edge.
All nine direct project and developer package versions matched `pyproject.toml`.
`uv`, npm, Docker
and a native Tesseract executable were unavailable on PATH. The existing Chrome
ran with the CI-pinned `playwright-core` 1.62.1 unpacked in ignored `.dev`.
No system install, setting or ACL was changed. All file and database inputs were
synthetic. Native OCR process/job containment and the real Tesseract binary
remain distinct. The browser exercises OCR selection/enqueue and stored-evidence
preview. The verified Linux Container job supplies real Tesseract smoke evidence.

## NTFS and privilege evidence

- The normal user token was non-admin. Developer Mode was already enabled;
  a directory symlink and a file symlink were created successfully in `.dev`.
  All **191** native source/security tests passed with that token, including
  both historical WinError 1314 fixtures, junctions, hardlinks, handle sharing,
  replacement rejection, ACL evidence and exact NTFS metadata tests. The standard
  Codex sandbox separately produced **21 passes and five fixture failures** in
  the source suite, with access denied for hardlinks/junctions. No reader
  assertion or fixture was suppressed. The normal token needed no UAC elevation.
- WinError 1314 is a link-creation privilege failure. On a suitable development
  host, Developer Mode permits an explicitly unprivileged Win32 link creation.
  A privileged fixture-only run in an authorized test environment can supply
  the required Windows privilege where policy disallows Developer Mode. The
  current host needed neither a privilege change nor an elevated Windows account.
  See [Microsoft's CreateSymbolicLinkW contract](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-winbase-createsymboliclinkw).
- An independent synthetic probe successfully inventoried, opened and verified
  SHA-256 for a Unicode and space-containing path and a 385-character path, both
  from a short configured root and from a 372-character root. The host already
  had `LongPathsEnabled=1`. Packaging must verify its interpreter/launcher and
  data paths on the supported clean-machine configuration. See
  [Microsoft's Win32 long-path requirements](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation).
- Reader/ancestor pins denied mutation or redirect while held. Once closed,
  the normal user could create and delete a marker in its own synthetic RAW.
  This directly demonstrates why sharing locks do not establish persistent
  RAW denial. There is no provisioned dedicated, non-RAW-owner application
  identity in this test and no production acceptance of the data-capable roles.

## Test evidence and skip classification

The final sequential Windows verification passed **2,217 Python tests with
160 platform skips** in 770.39 s, then **28 Chrome tests with four POSIX
publication skips** in 211.70 s. Neither suite reported a failure. The browser
run used the isolated test fixture. The test suites ran in sequence with their
own temporary directories and no parallel test process using the shared default
test root.

The transferred baseline records 2,212 passes, 163 skips and two symlink fixture
failures, from 2,377 collected tests. Current collection accounts for that scope
as follows. The first seven rows sum to 160 planned platform exclusions, including
144 statically marked cases and 16 runtime indexing-fixture skips. The last row
accounts for the three historical environment-dependent skips.

| Count | Reason and relevance |
| ---: | --- |
| 114 | POSIX managed-root copies/publication, indexing, exact CLEAN restoration, STATUS, generation, export and print publication. Shared contracts run on Windows. The native writable backend remains open. |
| 25 | POSIX installation backup/restore backend. SQLite local restore has a separate Windows shared-runtime test. |
| 12 | POSIX directory inventory/helpers and descriptor-relative scratch creation/recovery. Native reader and ordinary scratch behave under separate contracts. |
| 3 | POSIX symlink/descriptor and mode-specific tests for downloads, previews and scratch permissions. Windows has different handle and ACL mechanisms. |
| 3 | Server-owned OCR scratch/operation recovery. This is separate from preview and Windows child-process supervision. |
| 2 | Linux parent-death containment and POSIX file-size rlimit. Windows Job Objects and application output limits have independent checks. |
| 1 | Linux shell syntax for the deployment package. |
| 3 | Historical symlink-creation prerequisites in diagnostics, settings and storage negative tests. The two WinError 1314 failures in the source suite were failures outside this skip count. |

Local Ruff lint and format (472 files), Django system and migration drift checks,
and the structural requirements checker (119 definitions, 61 aliases) passed.
The focused PDF, process-tree, shared runtime, job lifecycle, publication and
traceability group returned **126 passed, five POSIX skips**. It covers normal
scratch use and cleanup, native PDF rendering/extraction, cancellation and job
containment, singleton locking, loopback auth/CSRF, SQLite migrations and isolated
restore, and shared intent/ownership policy. The backend-owned publication and
reconciliation assertions in this group use contract fixtures on Windows.
The focused Windows batch/review/preview/content regression returned **52 passed,
one POSIX skip**. It did not reproduce the earlier `SOURCE_CHANGED` and review
preparation HTTP 409 paths. Historical incidental handle-fingerprint changes
remain unexplained. No retry or metadata/hash relaxation was introduced.

The first current combined Python run returned **2,208 passed, 160 skipped,
nine failed** in 850.48 s. The historical two source symlink fixtures and three
environment-dependent symlink skips all passed. Generation downloads, personal
generation, preflight and print authorization accounted for the nine failures.
Two traces reached the denied Windows `msvcrt.locking` call for the shared
preview lock. Other failures surfaced as blocked or stale preflight and unreadable
PDF status. This run overlapped other tests using the default synthetic data
directory. A sequential diagnostic run of the four affected files returned
**31 passed**. The first run remains a failed combined result. Its captured
exceptions do not establish lock contention for every failure.

The first Windows Chrome suite returned **27 passed, four intentional POSIX publication
skips, one failure**. One protected OCR evidence image returned HTTP 404. The
same full review-browser case passed in a focused instrumented run (70.64 s).
The initial run overlapped the regression and shared its synthetic preview
lock. Prior PR #104 diagnosed contention for a similar image failure. Deliberately
holding the default synthetic lock reproduced the HTTP 404 and exposed
`PermissionError` at `ProcessLock.__enter__`. The original response did not
expose its exception. The fixture now uses its own temporary diagnostic parent
for the preview lock and scratch. With the same competing lock held, the full
review-browser case passed in 67.04 s. Production locking and assertions are
intact. The rest of the full browser suite was verified on the original baseline.

## Scope and next phase

Keep native writes disabled. The next Windows-specific milestone is an isolated
synthetic NTFS acceptance setup with an authorized dedicated non-admin, non-owner
identity. Verify OS RAW denial with reader handles closed for the launcher, web,
worker and children, including effective ancestor/delete-child rights. Then
prove exclusive verified staging, collision-safe publication, exact-byte CLEAN
reconciliation across operation-intent and DB acknowledgement boundaries,
preservation of the last historical copy, isolated restore, and bounded scratch
cleanup protecting active jobs and uncertain evidence. DEC-15 allows recoverable
external effects and retains authoritative SQLite and immutable history.

For standalone distribution, verify private installed runtime/settings/data
separation, launcher ownership and managed loopback shutdown, pinned native
Tesseract/DLLs/language data and their cancellation/output bounds, native PDF
handling and offline clean-machine install/update/rollback/removal with data
retained. A bundled interpreter, declared long-path support and managed WebView
need installed evidence. Confirm native and WebView redistribution terms as
part of the existing distribution gate. The test WSGI server is a synthetic
lifecycle proof only. No installer,
NAS deployment, DS224+ resource measurement, private OCR assessment or physical
scanner/printer acceptance was performed.

The separate [architecture review](repository-review.md) records general findings.
Resolve the exact historical export and status discrepancies before building
further historical reprint behavior. Platform-independent WP-60a can proceed
under DEC-16 once those issues are dispositioned. The private WP-28 measurement
lane remains available under its own authorization.

## Isolated Windows acceptance prerequisites

1. Provide a disposable supported Windows x64 VM on fixed local NTFS. Snapshot
   the clean VM, keep private data out, and disconnect its network in the
   hypervisor before installer acceptance. Do not preinstall Python, uv,
   Tesseract or their dependencies.
2. In the VM, authorize a dedicated provisioning administrator
   (`NA-Provisioner`), a separate RAW owner (`NA-RawOwner`), and a normal local
   operator (`NA-Operator`). Use the operator for the installed launcher, web,
   worker, PDF and OCR children. Record exact SIDs and verify the operator's
   actual process tokens have no administrative membership or dangerous rights,
   including disabled backup, restore, ownership, debug or impersonation
   privileges.
3. Give the RAW owner custody of `C:\NA-VM\SourceParent\RAW`, its protected
   parent and descendants. Give the operator read, list and traverse access
   only. Audit inheritance and effective access through ancestors. In disposable
   fixtures and with reader handles closed, verify OS rejection of creation,
   modification, rename, delete, attribute, ownership and ACL changes, and
   replacement through a parent's delete-child rights. Exercise each actual role.
4. Provision approved and separate fixed local NTFS CLEAN, PROCESSED, STATUS
   and EXPORTS roots beneath `C:\NA-VM\Managed`, with private same-volume
   staging. Keep program code, per-user state, scratch, backups and isolated
   restore roots distinct. Verify effective operator rights and reject overlaps,
   alternate aliases, reparse paths, UNC, mapped and removable drives.
5. Transfer the exact approved installer, checksum and inventory from the
   hosted artifact without restoring network access. Record OS, browser,
   installer identity and actual results. Start through the installed shortcut,
   verify loopback login/CSRF, one worker, clean shutdown and image-only German
   and English OCR. Verify cross-version update, interrupted update, prior
   installer rollback, uninstall and reinstall with data retained.
6. With synthetic data, exercise independent RAW reads and native managed
   publication, collisions, worker termination around filesystem effect and
   database acknowledgement, byte-exact reconstruction, historical
   preservation and isolated restoration. Keep uncertain evidence and verify
   bounded scratch cleanup. Application-level process termination, VM crashes
   and physical power loss are distinct evidence.

The synthetic NTFS adapter verifies an exclusive no-clobber link and recovery
using an existing SQLite operation intent. Before application use, persist
separate attempt-specific root and staging evidence without changing the
stable intent payload. Keep long filesystem checks outside the short SQLite
acknowledgement and require a verified independent RAW and managed-root grant.
Native managed writes stay disabled until these gates pass.
