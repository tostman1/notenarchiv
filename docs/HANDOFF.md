# Development handoff — Track C to fresh OpenCode

## Transfer snapshot — 2026-12-09

- Repository: `tostman1/notenarchiv`.
- Assigned worktree: `.dev/worktrees/inbox-physical`; do not use or alter other
  tracks' worktrees, environments or processes.
- Transfer branch: `handoff/opencode-track-c-stage3`.
- Production branch / draft PR: `feat/wp59-watched-inbox-wp58-physical`, PR #137.
- Preserved remote PR candidate: `456f60d396c4040239103129b00ed6537ed9e5df`.
  This handoff does not update that branch or trigger replacement PR CI.
- Original implementation comparison base:
  `358d116c7591a111bbdd8780d8fc7f85d7ee940f`. Review the cumulative diff/history
  from this base for takeover; use prior reviews/evidence rather than repeating
  a comprehensive audit. Latest integration comparison is the preserved PR head
  above versus checkpoint `38a25507fb740a3bce88ec0ed333996b4d077aa2`.
- Checkpoint `38a25507fb740a3bce88ec0ed333996b4d077aa2` is a local merge of the
  production checkpoint with actual verified Main
  `6a40faa2898c3334379e5da37d39f57a1b52bb76`, plus the graph join and tests.
  All previously uncommitted work is preserved in it.
- The final remote transfer HEAD must have exactly
  `chore(handoff): prepare agent transfer` and trailer `Handoff-Ready: yes`.
  Read its actual SHA from Git; this document does not predict its own commit.
  No later commits may follow that marker on the transfer branch.

## Ownership and scope

Track C owns Stage 3 exclusively; it has NOT released the integration window.
Stage 2 release is recorded in PRs #134 and #137. Exact Main Actions run
`48083773758` passed Foundation, Container, Windows and changes on
`6a40faa2898c3334379e5da37d39f57a1b52bb76`; both release and run were verified.
Owner authorizes ordinary Stage 3 merge only after all gates. No extra human
reviewer is required unless repository rules enforce one.

Assigned delivery: WP-59 watched inbox and WP-58 physical inventory. Both are
implemented locally, not delivered or fully verified. Preserve Track B WP-62
and Track D WP-40d. No alternate ingestion/approval, recognition/export redesign,
prototype changes, private data, production deployment or system permissions.
WP-43 numbered part-folder import is authorized only AFTER Stage 3 delivery and
explicit release to Track D for Stage 4; do not merge WP-43 during Track D's window.

## Preserved implementation and integration

- Inbox: persistent conservative observations, replacement generations, bounded
  idle-only existing worker, atomic subset INDEX_SCAN binding, recovery/history,
  German signed-policy settings and explicit review links. RAW remains read-only;
  processing never grants musical approval. Manual ingestion remains independent.
- Physical: protected location hierarchy, revision-safe stock identities/counts/
  acquisition data, explicit score identity, independent digital eligibility,
  seven bounded reports, safe CSV, German editing/report/print screens.
- Both sibling migrations remain unchanged: `0019_pageassessment` and
  `0019_watched_inbox`. Empty `0020_merge_assessment_inbox` joins both; no schema
  operations or applied-history rewrites. Catalog `0007_physical_archive` remains.
- Merge retained both model registrations and both tracks' complete progress and
  traceability blocks; conflicts were marker removal/separation only.
- `tests/test_inbox_assessment_migrations.py` covers fresh install, upgrades from
  archive 0018 and either 0019 sibling with catalog 0006, exact seeded-record
  preservation, binary/JSON assessment data, inbox history/subset, FK integrity,
  physical lock seed, idempotency, model drift and startup/idle coordinator.

## Actual verification and open gates

- Corrected pre-integration targeted suite: 198 passed, four POSIX publication
  skips on Windows. Independent cumulative and correction reviews cleared.
- Frozen prior full Windows run: 2549 passed, 174 skipped, two failures in
  1949.90 seconds. Both unchanged source-reader tests fail creating synthetic
  directory symlinks with WinError 1314 BEFORE security assertions. Not green;
  do not repeat the expensive suite just to reproduce this environment limit.
- New Stage 3 migration tests: six passed in 71.01 seconds on isolated temporary
  SQLite aliases; default DB migration state untouched. Scoped Ruff passed.
- Merged-state Ruff passed (552 files formatted), Django system check zero
  issues, migration drift none, requirements checker 124 definitions / 61 aliases
  / zero errors. These checks preceded the added test file; its own Ruff passed.
- Local Node unavailable. Corrected browser locator is independently reviewed
  but requires supported CI execution. Four inbox POSIX publication scenarios
  require Linux verification; no native Windows write acceptance claimed.
- CI run `48038716036` on older `9a2db4a…` actually failed only the inbox browser
  strict locator (36 other browser tests passed); Container/Windows passed.
  `456f60d…` fixes only the exact history-cell locator. Its one 60-minute waiter
  found no workflow/checks. Do not recover this obsolete event unnecessarily.
- No new Stage 3 candidate has been pushed or waited on. No workflow was started
  by this handoff. Preserve any actual existing workflows; no cancellation.
- Fresh-context read-only integration reviewer session
  `ses_da654b09affersbHHCtXxB0mmE` was already launched before the stop request.
  Its result was pending at snapshot writing. Do not infer clearance; consume its
  completion if available or obtain fresh independent integration review.
- Manual MA-055/MA-063, DS224+, private NAS, native Windows managed writes,
  physical printing and production UX transfer remain separate postponed gates.

## Exact next action

1. Pass AGENTS remote-HEAD takeover gate for this transfer branch before checkout
   or edits. Fetch safely and preserve local work. Inspect this snapshot and
   PROGRESS; verify actual PR head, current Main and Stage 3 ownership.
2. Consume the pending integration review result. Resolve only confirmed issues;
   review exact finalized candidate, preserving both tracks. Reuse six migration
   tests and valid evidence if source is unchanged; run focused combined regression
   as appropriate, not another full Windows suite.
3. Resume production branch safely: incorporate the preserved merge checkpoint
   from transfer history without losing handoff or implementation. Do not merge
   the transfer-marker documentation merely to restart CI. Finalize the meaningful
   integration candidate, push PR #137, freeze its SHA and use integrated 60-minute
   deterministic exact-SHA waiter with Foundation, Container and Windows required.
4. If no workflow is discovered again, diagnose actual trigger once and use a
   supported narrow trigger; no meaningless pushes or safeguard changes. Pending
   results/timeouts belong in PR comments or ignored local records, never a SHA
   change while CI runs. A timeout is not workflow failure or success.
5. After exact-head review and CI, refresh Main/ownership and merge PR #137 only
   within Stage 3. Verify exact post-merge Main CI with deterministic waiter.
6. Record machine-readable release in PR #137 and relevant Track D conversation:
   `Integration-Stage-Completed: 3`, `Integration-Previous-Owner: Track C`,
   `Integration-Window-Released: yes`, `Integration-Next-Owner: Track D`, verified
   Main SHA, CI run and URL. Only then start bounded WP-43 requirement/dependency
   preparation on its own feature branch; no merge while Track D owns integration.

Own `.venv`; every local test uses `NOTENARCHIV_TEST_RUN_ID=wp59-wp58`. No preview
or additional service was started. Ignored `.dev/wp59-wp58-*` status records are
local aids, not remote evidence; relevant results are preserved above and in PR
#137 comments. Do not search global configuration or unrelated worktrees.
