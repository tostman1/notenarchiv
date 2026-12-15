# Development handoff — Product Owner UX acceptance

## Transfer snapshot — 2026-12-15

- Transfer branch: `codex/production-ux-acceptance-handoff`.
- Comparison base and verified Main:
  `2193e821813ec373bd0bf805861001cd7cb46453`.
  [Main CI 49130622108](https://github.com/tostman1/notenarchiv/actions/runs/49130622108)
  passed all eight jobs, including 39 browser cases. This documentation
  checkpoint reuses that verification. No tests were rerun for the transfer.
- Verify the remote HEAD subject `chore(handoff): prepare agent transfer`
  and trailer `Handoff-Ready: yes`, then review the diff from the recorded
  base. The previous transfer is preserved on `codex/unified-windows-ux-handoff`
  at `488cbbcfd8656d9178a67dfea6d3cff67482e461`.

## Integrated work

- [PR #147](https://github.com/tostman1/notenarchiv/pull/147) updated the
  locked runtime and inventory to Django 5.2.20 LTS. The
  [exact PR CI](https://github.com/tostman1/notenarchiv/actions/runs/49121382843)
  and [post-merge Main CI](https://github.com/tostman1/notenarchiv/actions/runs/49123451438)
  passed.
- [PR #148](https://github.com/tostman1/notenarchiv/pull/148) integrated the
  production UX, including archive selection and PDF return, safe preflight
  return and persistent presentation modes. Exact head
  `66a865fd6038d086ee8a1679ece991b5e0c26e12` passed
  [PR CI 49128394856](https://github.com/tostman1/notenarchiv/actions/runs/49128394856).
  Its source tree matches the verified Main merge.

## Windows branch and evidence

- [PR #146](https://github.com/tostman1/notenarchiv/pull/146) is open at
  `4934424f67b43e20deb5fbe7e4b677895805de05` on
  `codex/unified-windows-application`. Preserve its uncommitted dependency
  draft and original evidence under `.dev/a3-exact/` in that worktree.
- [Hosted diagnostic 49120606452](https://github.com/tostman1/notenarchiv/actions/runs/49120606452)
  confirmed that the elevated runner's default owner was
  `BUILTIN\Administrators`. Both NTFS fixtures inherited that ownership.
  Staging correctly rejected the owner mismatch. The recovery child stopped
  before publication, and its exact exception remains unknown. Both
  representative tests passed locally in a non-elevated context.
- Resume PR #146 only in an approved isolated hosted test context with a
  normal Windows identity and user-owned synthetic roots. The hosted
  [technology preview](https://github.com/tostman1/notenarchiv/actions/runs/48812739505)
  remains verified. Application installer, offline installation and native
  managed-write acceptance remain open.

## Next milestone

- The Product Owner evaluates the [synthetic UX walkthrough](ux-review-preview.md)
  at `http://127.0.0.1:8768/`. Use the documented start and stop instructions
  and record feedback before starting WP-63.
- The main checkout retains CI receipts and logs in `.dev/ci-wait/` and
  the compound A3 and large-matrix screenshots in `.dev/ux-owner-evidence/`.
  See the [remaining-work register](REMAINING_WORK.md) for separate manual,
  NAS and hardware acceptance.
