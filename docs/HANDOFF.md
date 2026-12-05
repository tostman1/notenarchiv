# Development handoff — OpenCode to Codex

## Transfer snapshot — 2026-12-05

- Repository: `tostman1/notenarchiv`.
- Transfer branch: `handoff/codex-windows-verification`, upstream of the same name.
- Comparison base: `1f92b50c29e16af792494b475f5c152e479560fb` (Main after PR #121).
  Review every commit and the complete diff from this base to the remote transfer
  HEAD. This transfer adds documentation only; no new implementation is stranded.
- PR #121 is merged. Its exact candidate
  `5413b45ca1bc0bc857869fcada2c9fcdb005fa89` passed run `47350180405`:
  Foundation, Container/security/native synthetic smoke and Windows shared runtime.
  A server restart cancelled the local waiter, not GitHub CI; the terminal run
  and exact SHA were verified once on recovery.
- Exact post-merge Main run `47508129175` passed Foundation, Container/security/
  native synthetic smoke, Windows shared runtime and changes on the comparison
  base `1f92b50c29e16af792494b475f5c152e479560fb` (18 waiter attempts, no rate waits).
  The transfer is documentation-only above that verified base. Its own final
  marker has no separate PR CI; do not represent the marker as a newly CI-tested
  implementation candidate. No open integration action remains for PR #121.
- The final remote HEAD must have subject `chore(handoff): prepare agent transfer`
  and exact trailer `Handoff-Ready: yes`. Obtain that SHA from remote Git; this file
  does not predict its own future commit ID. No later commits may follow the marker.

## Delivered software and acceptance boundaries

Applicable software WP-24/25/26/27 and WP-56 is implemented, independently reviewed
and integrated. `docs/ocr-software-closure.md` supplies the package/evidence matrix;
`docs/compound-software-acceptance.md` maps REF-01–08/11–16. WP-28 preparation is
complete, but measured quality/resource acceptance and default tuning are not.
The narrow deterministic duplicate relation is byte-identical complete sources
plus matching physical indices, not independent PDF page-stream fingerprints.

No release, deployment, production migration, real archive access or physical
acceptance was performed. No new OCR implementation batch is authorized by this
handoff. Historical handoff snapshots are in Git history, not active instructions.

## Codex next assignment: targeted Windows verification and portability assessment

1. Pass the remote-HEAD handoff gate in `AGENTS.md` before switching/editing.
   Preserve local changes, fetch safely and review this documentation-only range.
   Reuse verified implementation/CI evidence; do not replay old OCR audits.
2. Read `docs/standard-checks.md`, `docs/PROCESS.md`, applicable WP-06p/DEC-15
   requirements and this Windows scope. Inspect available Python/native/tooling
   and the actual non-admin identity/NTFS permissions without modifying production
   ACLs, enabling native writes or installing unrelated infrastructure.
3. Assess read-only source handles, reparse/symlink/hardlink defenses, path identity,
   hash verification, bounded scratch, PDF geometry and shared job/recovery parity.
   Distinguish unsupported POSIX operations from Windows defects. Use synthetic,
   repository-local fixtures; do not weaken security checks to obtain green tests.
4. Record evidence still required for native writable staging/publication,
   no-clobber acknowledgement, recovery/ownership parity, ACL isolation, supervised
   native OCR/runtime and packaging. Shared Windows CI is not acceptance of these.
   Independent OS RAW write denial must be established with reader handles closed
   for applicable roles using a dedicated non-admin, non-RAW-owner identity.
5. Produce a bounded portability assessment and proposed next actions. Escalate
   production ACL/provisioning changes, destructive operations, deployment, real-data
   access or material architecture/security changes. No deployment in this phase.

## Reused tests, platform skips and known observations

- Final corrected local full baseline: **2212 passed, 163 skipped, 2 failed**,
  2244.21 seconds. Full Ruff lint/format (472 files), Django system/migration
  consistency and structural requirements checks passed. Exact Linux Foundation,
  Container and Windows shared-runtime CI passed PR #120 and software Main
  `e49338bcefa6ebe5323e7dbb87dfc75b953a924d` (run `47344606477`).
- Both remaining local failures are `tests/test_source_reader.py`:
  `test_native_reparses_and_hardlinks_are_never_trusted_sources` (line 77) and
  `test_replaced_child_directory_cannot_redirect_a_later_source_read` (line 221).
  Directory-symlink fixture creation raises **WinError 1314** before reader
  assertions because this identity lacks the required privilege. They are not
  passing tests or evidence that native security is accepted.
- Platform skips include POSIX dir-fd/no-follow publication and restoration,
  descriptor-relative scratch recovery, managed-root indexing/export/printing,
  Linux process limits/parent-death binding, server-owned OCR recovery and POSIX
  permission/symlink boundaries. The 163 skips are the actual Windows baseline,
  not a claim that Windows writable alternatives were exercised. Exact reasons
  remain in tests and `docs/PROGRESS.md`; targeted Windows CI is a separate subset.
- Earlier full runs intermittently encountered strict snapshot `SOURCE_CHANGED`
  or review preparation 409 failures. Isolated runs and the latest combined run
  passed those cases, but the underlying Windows metadata cause remains unresolved.
  `tests/test_batch_review.py` now asserts successful save/inspection preparation,
  exact reviewer/hash/proposal attestation and a nonempty token. This improves
  diagnosis; it does not repair a proven production defect. No retries, relaxed
  hash/fingerprint checks, longer production timeouts or security bypasses were added.
- Local Node/npm, Docker and native Tesseract were unavailable during recorded
  verification. Browser/native execution was established by synthetic CI, not
  locally. Reassess actual Codex tooling; do not assume the same machine state.

## Filesystem and durable evidence

Use repository-local files, Git and existing GitHub authentication. Test scratch
was placed under ignored `.dev/` using existing `.venv/Scripts/python.exe` and
`--basetemp`; local scratch/CI JSON is optional and not required for takeover.
Do not scan external agent configuration directories or request unrestricted
filesystem access. If external access is necessary, identify the exact path,
operation and technical reason before requesting narrow authorization.

Private musical quality, DS224+ CPU/RAM/scratch/responsiveness/recovery, mounts/RAW
isolation and physical printer/scanner/duplex acceptance remain separate. Use
`docs/wp28-ocr-acceptance.md` and the empty `docs/wp28-measurement-record.md` for
authorized private measurements. No actual association data belongs in Git/CI.
