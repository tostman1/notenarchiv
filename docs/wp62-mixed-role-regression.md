# Mixed instrumental and conductor-score preflight regression

Status: correction independently reviewed, integrated and exact-SHA verified
(2026-12-08), Track B.

Corrected PR #136 candidate `1ca3708364c5bcf19cce723ad52d4932bd7b0ddc`
passed run `48032745110`; Main `2326a8062dd7e137553528f2cea12cab2ff577c8`
passed exact post-merge run `48039915707`. Both actual POSIX mixed-role worker
cases passed. The pending statements in the execution history below describe
earlier checkpoints, not current regression status. Stage 1 documentation/waiter
consolidation and its explicit handover remain separate integration obligations.

## Report and ownership

Track D reproduced this production defect against Main
`46fbdae602db24ba1171d540ee1784ecb691b032`. The source report is
`docs/scan-processing-follow-up.md` at
`6bcfdaa787ddf34488208c8c9caf8ff22485d348`.
Confirmed instrumental and score content for one arrangement can cause project
preflight to fail: the instrumental resolution cache accepts a score's null part,
then dependency serialization treats that null value as a model.

Track B owns the correction under WP-62 (CAT-10, PR-10, EX-16). Track D retains
scan-processing ownership and must not duplicate the resolver correction. Track C
and Track D worktrees, databases and processes remain untouched. WP-60b work is
preserved separately while this regression takes priority.

## Verification contract

Independently reproduce with actual confirmed database content before applying
the fix. Exercise instrumental-only, score-only and mixed arrangements in both
confirmation orders, ordinary and conductor preflight, dependency invalidation,
PDF generation and retained historical references. Supported managed publication
must be exercised by POSIX worker acceptance; native Windows managed writes remain
gated. Do not replace role separation with exception suppression or silently omit
dependencies relevant to instrumental resolution.

Final WP-62 acceptance must include the corrected exact candidate and post-merge
Main verification. PR #135's documentation checkpoint remains preserved but must
not be interpreted as evidence that this newly reported regression is resolved.
The integration window is released explicitly only after those gates pass.

## Execution isolation

The registered worktree is the standard absolute `mixed-role-regression` worktree,
on `fix/wp62-mixed-role-preflight`. Its root, branch, clean initial state and local
Python environment were verified after correcting an accidentally nested worktree
path. Every delegated task must independently verify that absolute root and branch;
shell commands use explicit working directories. No permission retry or access to
another production track is necessary.

## Evidence

- Coordinator verified the report and identical affected Main implementation.
- Before correction, the actual database preflight failed through
  `build_report -> dependency_payload -> dependency_row` with
  `AttributeError: 'NoneType' object has no attribute '_meta'`.
- Both instrumental candidate queries now require a non-null part and an empty
  score role. Unconfirmed instrumental parts remain eligibility dependencies;
  their revision/reference/geometry/review/source/publication closure is retained.
  Score selection remains in the conductor resolver and its immutable input pins.
- Focused verification: 24 passed, two POSIX managed-worker cases skipped on
  Windows (92.19 seconds). Actual PDF composition and retained relational pins
  were exercised. The final two-worker-turn adjustment awaits supported CI.
- Combined resolver, content preflight/pins, conductor and confirmation regressions:
  54 passed, two POSIX worker cases skipped locally (155.93 seconds).
- Independent read-only review cleared role separation, meaningful dependency
  invalidation, historical loading and the two-turn worker test. It did not execute
  the supported worker cases; those require candidate CI.
- Exact-head PR CI and exact post-merge Main CI remain pending; this
  record does not claim final regression closure or release the integration window.
- PR #136 candidate `5bcdfb5e270321c3d2a1736c1b9524b3eb42f669`, Actions run
  `48025445399`: Foundation reported 2 failed, 2556 passed and 33 skipped.
  Both failures were the new PDF composition fixture creating its scratch directory
  with default Linux permissions; the existing private-root safeguard correctly
  rejected it. Both actual mixed-role managed-worker cases passed in this run.
  Container, Windows and change classification also passed, but the candidate was
  not green and was not merged.
- The fixture now requests mode `0700` explicitly. Security checks are unchanged;
  independent correction review cleared it, and focused verification passed
  13 tests with two POSIX skips (112.53 seconds). Replacement exact-SHA CI remains
  required before integration.
