# Development handoff — Windows delivery and production UX

## Transfer snapshot — 2026-12-13

- Transfer branch: `codex/unified-windows-ux-handoff`.
- Comparison base and current verified Main:
  `74754078b46ce4c3fd9e3d1c38e6915f09978997`.
  [Exact Main CI 48809531843](https://github.com/tostman1/notenarchiv/actions/runs/48809531843)
  passed all eight checks. Review the full transfer branch diff from this base.
- The transfer branch preserves the failed application candidate and a copied,
  previously prepared Django draft. It has no fresh CI or merge clearance.
  Verify the latest remote subject and `Handoff-Ready: yes` trailer before takeover.
- Prior consolidation handoff remains at
  `79ca7c8c23f6b2b23af3609222be0b7fc49a5c8e`.

## Windows and Django

- [PR #146](https://github.com/tostman1/notenarchiv/pull/146) is open and
  UNSTABLE at `4934424f67b43e20deb5fbe7e4b677895805de05`.
  [Exact run 49004553331](https://github.com/tostman1/notenarchiv/actions/runs/49004553331)
  completed with failure. All three Python shards and the change check passed.
  Windows, the Foundation browser/checks job, its aggregate, and Container
  failed. The hosted application setup with OCR has not been built.
- Windows reported 15 `UNSAFE_STAGING` failures and four dependent recovery
  failures. The shared stack reaches `_owned` in
  `core/windows_managed_stage.py`, where `owner_is_process_user` was false.
  A hosted administrator's default owner is a hypothesis. Exact runner token,
  owner, ACL and volume evidence was not captured. The diagnostic branch
  `codex/diagnose-hosted-ntfs` points to the failed head without an additional
  probe commit or run.
- Diagnostics remain in the application worktree at
  `.dev/a3-exact/pr146-failed.log` (293,626 bytes, SHA-256
  `8d9a4c4eb13e5ba54bfe24cbdeee133949bac1eacd47eaadc72d80a980b05069`)
  and `.dev/ci-wait/pr-146.json`. GitHub retains the exact run above.
- Scanners flagged Django 5.2.19 for CVE-2026-132092, CVE-2026-132809,
  CVE-2026-115868, CVE-2026-127929, CVE-2026-124827, CVE-2026-119642
  and CVE-2026-125673. The transfer contains the already prepared direct
  Django 5.2.20 pin, resolved lock and notice update, copied byte-for-byte
  from the still-uncommitted application worktree. No audit or tests ran on
  the draft. [Upstream security release](https://docs.djangoproject.com/en/5.2/releases/5.2.20/)
- Reusable evidence for 4934424 includes 3,027 passing Python tests, 52
  platform skips, 39 passing browser cases, 60 focused Windows passes and
  two POSIX-only skips. The unsigned local app installer without OCR had
  SHA-256 `22aff75fc4753eff6c5aa41788732e88026de2c07fda8780808094e99b73c48d`.
  Installed browser login, project navigation and logout, worker shutdown,
  reinstall retention, and synthetic cross-schema upgrade with byte-exact
  backup passed. Evidence remains under `.dev/a3-exact/`.
- The [hosted technical proof 48812739505](https://github.com/tostman1/notenarchiv/actions/runs/48812739505)
  passed and its artifact and setup hashes were verified. Native storage
  follow-up `63e64179b5052b118e23693105d85fb2379fede4` is preserved locally
  on `codex/native-ntfs-stage`. That branch's published checkpoint is
  `6bfea6edf0e67c56da45b039b8276ab9b1d5d811`. The later synthetic tests
  evaluated native receipt fencing and CLEAN recovery without changing runtime grants.

## Production UX checkpoint

- Clean local and remote `codex/unified-production-ux` at
  `313717a922be2a076b334bfa82760c4b0c0fb2ab`. The branch contains the German
  production shell, archive and editor context, project and output workspaces,
  and three presentation modes with Standard as the default. It remains separate
  from PR #146. Product Owner approval and WP-63 are outstanding.
- Existing production browser evidence and screenshots are retained under
  `.dev/ux-before/`, `.dev/ux-after/` and `.dev/ux-review/` in that worktree.
  On this host the existing preview supervisor and server were observed on
  [loopback port 8767](http://127.0.0.1:8767/). The start/stop instructions,
  synthetic scenarios and limits are in `docs/ux-review-preview.md` on the UX branch.
  Preview source and behavior were not retested during handoff.

## Resume order

1. Deliver the Django patch independently from verified Main with the existing
   dependency scans and exact sharded CI. Keep PR #146 recoverable.
2. Diagnose one representative hosted staging test. Compare primary token
   user/default owner, exact directory owner and ACL evidence, and fixed NTFS
   status. Use an ordinary identity only in approved isolated infrastructure.
   Keep ownership checks and the native write gate. Record a blocker if the
   necessary context is unavailable.
3. Resume the UX branch against the verified security baseline and prepare
   the real preview for Product Owner feedback independently of Windows
   acceptance. Use existing browser evidence and focus checks on changes.
   Stop before WP-63. Consult the [remaining-work register](REMAINING_WORK.md)
   and [isolated Windows prerequisites](windows-verification.md#isolated-windows-acceptance-prerequisites).
