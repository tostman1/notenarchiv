# Isolated licensing verification checkpoint

Date: 2026-12-11. Branch: `feat/wp51-offline-licensing`.
Base: `63e33907b21f48e101d9d27d2904d5c4a0825529` (verified Main).
This record is local technical evidence, not release/legal approval or feature CI.

## DEC-23 final alignment and handoff checks

The owner confirmed perpetual major-version association licensing, desktop up to
three devices/server one installation, fully offline operation and protected data
recovery. See `DECISIONS.md`, [reconciled architecture](offline-license-design.md)
and [future integration specification](licensing/production-integration.md).
Register/transfer, support UI and diagnostic HPKE encryption remain specifications,
not implemented functionality. No production dependency, enforcement or key added.

- Inventory plus requirement traceability: **28 passed in 54.20 seconds**
  (23 inventory, five traceability); unchanged inventory check reports OK.
- Requirements structural checker: 125 definitions, 61 aliases, zero errors.
- Local link check of six changed documents: zero broken local links.
- Prior verification and the complete Windows failure diagnosis below are
  preserved. No full application suite or repeated failure investigation ran.
- Changed prototype verifier/CLI: **102 passed in 1.96 seconds**, independently
  checked after review corrections, using the
  isolated project's offline environment. Schema v2 tests cover perpetual major
  entitlement, desktop/server ID bounds, mandatory caller context, tampering and
  cross-schema replay; legacy v1 regression evidence is preserved.
- Root Ruff check passed; format check passed for 609 files. No root dependency
  or production paths changed. Independent changed-scope review is recorded
  in [the final alignment review](licensing/final-alignment-review.md). Both low
  findings are closed: issuer validation precedes domain selection, with a
  missing-schema regression; the support proposal excludes unapproved
  time-limited entitlements. No changed-scope blockers remain.
- Final local link check: eight documents, zero broken local links.

## Scope and local checks

- Production application, existing tests, root `pyproject.toml` and `uv.lock`
  remain identical to the base. Research dependencies have a separate lock.
- Research verifier/CLI: **45 passed**, including RFC 8032 vector, malformed
  inputs, duplicate fields, schema/feature/date validation, tampering, wrong keys,
  rotation, expiry, binding, canonical equivalence and CLI exit codes.
- Distribution inventory tool: **23 passed**, including repository LF/CRLF
  equivalence, substantive drift and malformed-input failures. Baseline check
  succeeds: 19 packages, 193 vendor files, ten APK pins and three Windows records.
- Root Ruff check and format check passed (608 files at the final check).
- Django check (`tests.settings`) passed; migration drift check: no changes.
- Requirement consistency checker: 125 definitions, 61 aliases, zero errors.
  Requirement traceability tests: 5 passed.
- Local Python is Windows x64 3.12.13, not the staged production 3.12.16 bundle.
  No Alpine execution, NAS acceptance or installer acceptance was performed.

## Existing application regression diagnostics

The first full run reached failures and was terminated after 120 seconds; it
is not successful verification. A longer fail-fast diagnostic finished with
132 passed / 1 failed in 51.82 seconds:
`tests/test_batch_review.py::test_only_individually_inspected_current_reviewer_can_select_and_approve`.
Its existing review-save fixture returned HTTP 409 rather than 302.

The exact same test in isolation passed in 27.21 seconds, with a unique test-run
identifier. `git diff` confirmed no application/test/root dependency changes.
This suggests context/order dependence but does **not** establish a root cause.
Do not weaken the test or claim the failure fixed. The final full run used
`UV_LINK_MODE=copy`, `NOTENARCHIV_TEST_RUN_ID=wp51-licensing-full-final` and
`uv run --locked pytest -q --tb=short`, with a one-hour timeout. It completed
with **10 failed, 2852 passed, 184 skipped in 2926.75 seconds**, exit 1.

Failures in unchanged application tests:

- `test_batch_review.py`: `test_invalid_batch_never_enqueues_partial_jobs[unconfirmed]`,
  `test_batch_is_post_csrf_and_auth_protected` and
  `test_expired_selection_and_corrupt_clean_copy_are_rejected`: preparation
  returned HTTP 409 instead of 302.
- `test_compound_content_acceptance.py::test_incremental_booklet_uses_shared_pages_without_merging_work_identity`
  and `test_compound_content_density.py::test_rendered_cross_page_region_continuation_preserves_explicit_order`:
  content input integrity verification failed.
- `test_dev_server.py::test_live_launcher_confirm_stop_and_stale_state`:
  launcher did not start.
- `test_export_persistence.py::test_contents_and_historical_selection_survive_database_restart`
  and `test_generation_snapshot_persistence.py::test_concurrent_authorization_replay_creates_one_job`:
  migration subprocess exceeded its existing 30-second timeout.
- `test_source_reader.py::test_native_reparses_and_hardlinks_are_never_trusted_sources`
  and `test_source_reader.py::test_replaced_child_directory_cannot_redirect_a_later_source_read`:
  Windows symlink creation failed with WinError 1314 (required privilege absent).

These results are not a green application regression. No cause is claimed beyond
the observed errors, and no existing tests, security checks or timeouts were
weakened. Production diagnosis belongs to the separate integration scope; this
research checkpoint must not be treated as merge-ready.

### Bounded follow-up diagnosis (no additional test runs)

Following the owner's instruction to avoid redundant full local runs, Qwen
performed a read-only inspection of the failing tests and code. No further tests,
host privilege changes or production modifications were made.

- Root pytest uses `testpaths = ["tests"]`; the recorded command supplied no
  research paths. The branch diff contains only documentation and research files,
  with separate research dependencies. This establishes collection/change scope,
  not the root cause of application failures or absence of host contention.
- The captured batch-review errors explicitly say "Prüfstand oder Dateistatus
  ungültig". Coordinator inspection of `apps/archive/review_views.py:389-402`
  places them in the `ValidationError`, `ValueError`, `OSError` or `Http404`
  branch, **not** the distinct `DatabaseError` / "Datenbank momentan belegt"
  branch. A direct database-lock explanation is therefore not supported by the
  captured messages. The underlying exception remains unknown.
- Windows preview reads compare device/inode/size/mtime/ctime fingerprints
  (`core/files.py:31-32`, `core/preview.py:33-70`). A changing source can raise a
  `FileError` (a `ValueError`), but no captured exception proves this happened.
  Publication verification also collapses several exceptions into a generic
  integrity failure (`apps/archive/library_services.py:284-285`). Filesystem
  interference remains a hypothesis, not an established explanation.
- The persistence migration subprocess has an existing 30-second timeout
  (`tests/test_resolution_persistence.py:17-19`). The launcher has a 30-second
  readiness budget (`tests/test_dev_server.py:33-44`) while startup includes
  Django setup, migration and static collection (`scripts/dev.py:93-107`).
  Budget exhaustion is observed; its cause is unproven. OneDrive-tree imports,
  synthetic database storage and host load are possible contributors only.
- The two source-reader failures directly report WinError 1314 from
  `Path.symlink_to`: required symlink privilege was unavailable. No attempt was
  made to change host permissions or weaken these security tests.

If production diagnosis is separately continued, the smallest useful next step
is one focused failing fixture with the underlying exception captured locally;
no repeat of the full suite is justified by this research assignment. Reuse
verified Main CI as unchanged-functionality baseline evidence, not feature-head
verification. Applicable future delivery uses the existing sharded GitHub CI
and SHA-bound waiter; all mandatory security, review and integration gates remain.

## Independent review and delivery limits

- [Independent security review](offline-license-security-review.md): no confirmed
  prototype defects; 45 tests, 185 malformed probes and four signed policy probes.
  Privileged-host bypass, time/cloning limits, special-file blocking and missing
  production issuer/recovery/platform acceptance remain explicitly documented.
- [Cumulative compliance review](licensing/compliance-review.md) identified
  checkout-line-ending-dependent text hashes. The correction normalizes only
  CRLF to LF for root lock/Dockerfile/pyproject text; three added regression cases
  compare complete LF/CRLF inventories and reports. Release artifact byte hashes
  are distinct and must not use this repository-text normalization.
- Independent fix confirmation: **23 passed in 43.07 seconds**, C-01 closed;
  no unresolved review blockers. Local link validation: eight documents, no errors.
- Final full application outcome is recorded above and is **not green**.
  No feature PR CI or Main integration is claimed. This is an isolated remote
  checkpoint, not an integration boundary. No merge, release or production
  enforcement is authorized; final WP-51 needs actual artifact and owner gates.
