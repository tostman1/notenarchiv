# Development handoff — Unified Notenarchiv consolidation

## Transfer snapshot — 2026-12-10

- Transfer branch and upstream: `codex/unified-consolidation-handoff`.
- Comparison base and verified production Main:
  `4fe804583e6d3cd0c0abe4807ca2e5f525074304`. Review the full branch diff from
  that SHA. [Exact Main CI 48494151124](https://github.com/tostman1/notenarchiv/actions/runs/48494151124)
  passed Foundation, Windows, Container, all three Python shards and Linux browser checks.
- This branch is a documentation checkpoint. Main retains the integrated production
  implementation and its own exact post-merge verification record.
- The latest remote commit on the transfer branch must have subject
  `chore(handoff): prepare agent transfer` and trailer `Handoff-Ready: yes`.
  Obtain its SHA from remote Git and verify it before any takeover.

## Integrated work and preserved checkpoints

- [Editor PR #141](https://github.com/tostman1/notenarchiv/pull/141) repaired
  source-page-bound crop editing and verified actual Linux worker publication,
  native A3, exact named regions, source and CLEAN bytes, and generated project PDFs.
  The exact PR head `0aac3773d45c0b3ecc689ab785e5ea2fc0a309a1` passed CI run
  `48410200500`. Main `03b094c4bef046f6915cbe665e124e4153cce6e5` has the same tree
  and passed exact Main run `48469759178`.
- [Consolidated PR #142](https://github.com/tostman1/notenarchiv/pull/142)
  passed exact CI run `48476196485` at `9473e2aa4755d89e627002a09534271b35d5724d`.
  Main integrated it at `d5e231db8b4fad91057e32d54c51cad50dd21d51`.
  The PR passed 2,978 Linux Python tests with 33 platform skips and 39 browser
  scenarios, plus the required Windows and Container checks. The merge has the
  same tree and passed [exact Main CI 48483311706](https://github.com/tostman1/notenarchiv/actions/runs/48483311706).
- WP-43 primary `7bfe90c6a63dc004fc123893c40b7743391b4696` supplied the five
  implementation commits. Secondary `3b6a218b1711a51a865058fc320e2399066d1027`
  supplied WP-60b acceptance documentation only. Recovery branch
  `codex/wp43-consolidated` retains `34cb11d1ea5aa8546ea0224882b177c62b93c6ac`.
  Projects `0020_merge_project_productivity_numbered_import` joins both original
  graphs. Both populated upgrade paths, a fresh database and a valid pre-merge
  receipt replay after restart were exercised. Malformed or mismatched historical
  receipt evidence fails closed. Historical rendering uses frozen identities.
  Project templates show participant names and their controls have distinct HTML IDs.
- The combined synthetic restore recovered exact historical output PDFs and
  DB state, including named regions, processed bindings, score preferences,
  watched inbox, stock, templates, revision checkpoints and numbered-import
  receipts. The 10,000-entry capture benchmark went from 90,101 queries in
  21.63 s to 101 in 4.52 s on the same local input.
- The production prototype feedback and historical branches remain preserved.
  The [remaining-work register](REMAINING_WORK.md) tracks dispositions and their
  source SHAs, [forScore scope](wp61d-forscore-feasibility.md) records the feasibility
  result, and WP-63 remains planning. All 12 registered worktrees were clean in
  the final local inventory. The old OpenCode clone was unavailable at the
  documented location on this host. Its unshared contents remain unverified.

## CI verification

[PR #143](https://github.com/tostman1/notenarchiv/pull/143) preserved every product
test and ran Python on three independent Ubuntu runners, with browser and other
Foundation checks running concurrently. Independent review cleared exact head
`f963bf39ee6cea148028250d488e4f1c4c70cea9`; its tree equals final Main.
[PR CI 48490476134](https://github.com/tostman1/notenarchiv/actions/runs/48490476134)
and the exact Main run each confirmed 3,033 Python case IDs and 39 browser cases.
The PR reported 3,000 passed and 33 platform skips. The first-to-last job window
fell from 54:56 to 18:57 on the PR comparison and from 49:33 to 18:51 on Main.
The [CI report](ci-performance.md) records runner time, synthetic failure controls,
the 149-case focused Windows and Linux runs, and the independent review.

## Open owner decisions and exact next action

Confirm the selected functional and UX scope in [the remaining-work register](REMAINING_WORK.md)
before implementation. Confirm private DS224+ test material, hardware use,
protected backups and acceptance ownership before operational work. Keep forScore
deferred pending iPad offline exchange acceptance and selected scope. The native
Windows shared runtime remains verified within its supported boundary. Native
managed writes, packaging and production deployment require their own gates.

WP-44a can collect approved device capabilities after WP-22. Transfer selected
functionality and UX, then complete applicable WP-44b/45/46 software after the
UX phase and run WP-63. Run WP-50/52/53 on the polished candidate and complete
device and private NAS acceptance. Reconcile image and bundled notices (WP-51),
obtain the project-license decision, then obtain explicit release and deployment approval.
The operator gates include real restore, update and rollback, physical acceptance
and representative archive/OCR/scan validation. Reuse recorded synthetic evidence.
