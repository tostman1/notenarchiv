# WP-62 score acceptance record

Status: applicable software acceptance verified and integrated; this is not a
release, NAS, private notation-quality or physical acceptance record.
The authoritative target scenarios are the 24 numbered cases in
[SCORE_MANAGEMENT.md](SCORE_MANAGEMENT.md). Use synthetic or explicitly authorized
documents only. Private association material must not enter Git, CI or external AI.

## Mixed-role regression acceptance supplement (2026-12-08)

The earlier software acceptance baseline is supplemented by PR #136, not used
to dismiss the later confirmed regression. Exact candidate
`1ca3708364c5bcf19cce723ad52d4932bd7b0ddc` passed run `48032745110`;
Main `2326a8062dd7e137553528f2cea12cab2ff577c8` passed run `48039915707`.
Actual database/resolver tests cover instrumental-only, score-only and mixed
arrangements, both confirmation orders, ordinary/conductor preflight and PDF
generation, meaningful instrumental dependency invalidation and retained history.
Both supported POSIX worker cases passed. The initial candidate's two Linux
scratch-fixture failures were corrected with private mode `0700`; no security
guard or assertion was weakened. Manual, private NAS, physical and native Windows
managed-write acceptance remain unclaimed.

## Automated evidence and remaining coverage

### Final software acceptance

PR #133 candidate `33afdae2adea5652ee3690704f4d9c61123313e7` passed exact
run `47891372412`, including the dedicated conductor browser scenario and all
required Foundation, Windows, Container/security/worker and classification checks.
Merge Main `46fbdae602db24ba1171d540ee1784ecb691b032` passed exact run
`47898313310`. Independent review cleared mixed/repeated-scope guards and
populated-state reopen checks. Local combined workflow checks passed 52 tests;
the final scope/movement/printing delta passed 33. See
`wp62-workflow-assessment.md` for bounded cross-track findings.

The 24 target cases below have applicable synthetic software evidence across the
three integrated milestones. Explicit uncertainty and manual boundaries are the
intended behavior, not automatic classification or OMR. Private readability,
NAS performance, physical printing and native Windows managed-write acceptance
remain open. Historical checkpoint pending states below are superseded by the
exact integrated worker/browser runs, not rewritten as past successes.

### Current integrated history milestone

PR #132 integrated candidate `7fce75b512eb9c19561c730c4477693572b3f026`
after exact PR run `47847867762` passed all required checks, including supported
worker/publication cases and browser verification. Merge Main is
`6106576e125568531fc157d2ce7469881fe80d7b`; exact post-merge run
`47855168411` passed all required checks. The historical test results below describe earlier checkpoints, not
remaining implementation failures. Supported candidate CI has now exercised the
reviewed-movement and updated-publication preservation assertions previously
skipped locally.

The final workflow assessment is a separate additive batch: assess reopening
without mutating saved selections/templates/snapshots, reject ambiguous mixed
download scopes, and add a dedicated conductor browser regression. No prototype
implementation or WP-59/WP-58 work is included.

### Target-scenario evidence map

| Target scenarios | Production software evidence |
| --- | --- |
| 1–5: full, transposing, concert, condensed, ambiguous direction | `test_score_recognition.py`, `test_score_content.py`, `test_score_observations.py`: explicit independent metadata and uncertain role proposals; no automatic classification |
| 6–7: small study and instrumental multi-staff negatives | Study metadata and original geometry tests; piano/organ/duet/percussion/format negatives |
| 8–10: combined scans, movements, repeated headers, gaps/duplicates | Ordered observation hints, persisted read-only review, explicit multi-source content and reviewed movement boundaries; no inferred segmentation/reordering/deletion |
| 11–13: exact arrangements, multiple editions, preferences/overrides | `test_conductor_projects.py`, `test_conductor_replacement.py`, `test_score_content.py`: arrangement/role scope, explicit availability, archive and occurrence preferences |
| 14–15: missing material and dual musician/conductor | Separate musician resolution, explicit missing acknowledgements/placeholders and unchanged saved instrument |
| 16–18: native A3, explicit reduction, custom geometry | Actual PDF subprocess/layout tests, actual matrix-derived preview percentages and original-size defaults |
| 19: historical replay after preference change | Retained relational pins and exact historical metadata/source identities; independent of current preferences |
| 20–21: duplex replacement and incompatible updates | Recorded sheet/front/back compatibility, full geometry/matrix/binding signatures; available incompatible artifact alternatives; folded/cut-stack insertion fails closed |
| 22–23: no individual-part availability and unchanged sources | Candidate/group/region suppression, resolver isolation, hash-verified extraction, supported worker before/after byte and relational-pin proof |
| 24: legacy compatibility | Actual retained-confirmation migration/reload, immutable guards, existing instrumental replacement and export regressions |

These are synthetic software contracts. Representative private notation quality,
readability and physical-sheet testing remain postponed, not implicitly passed.

### Historical checkpoint evidence

Integrated foundation and compound/page-excerpt milestone: PR #131 candidate
`1d7c46e5a37ce971ced47e721bbe9c02bdf11fd3`, exact PR run `47810777622`,
merged Main `358d116c7591a111bbdd8780d8fc7f85d7ee940f`, exact Main run
`47815529276`: all required checks succeeded. WP-62 remains in progress.

Current unintegrated history batch: replacement planner and existing instrumental
sheet/score-print regressions passed 54 tests. Full matrix/source geometry replaces
sign-only scaling comparison; original-size faces are independent and use the
source-to-output UserUnit ratio. A separate extraction acceptance run passed 26
tests, including actual hash-verified PDF subprocess extraction of mixed A3/custom
geometry and rotation, unchanged historical bytes, and rejection after byte changes.
Conductor replacement service/UI is now wired with exact typed recipient, common
occurrence, arrangement and notation identity checks. The actual database replacement/
publication-contract suite passed 19 tests with two POSIX worker skips in 64.38 seconds.
It covers confirmed/superseded revisions, retained pins, reordered occurrences,
recipient/arrangement/notation rejection, geometry, authenticated selection and CSRF.
 Synthetic stage receipts are not managed-worker publication proof. Independent batch
 review identified two historical-behavior corrections: retained movement selection
 must survive reviewer deactivation, and available incompatible editions must retain
 their excerpt/reprint alternative. Both corrections and their regressions are under
delta verification: 26 passed, two POSIX worker skips in 78.51 seconds. Independent
correction review cleared the implementation and test changes. The incompatibility alternative opens
the exact newer conductor artifact for a page excerpt or full reprint; it never
enters the musician-only historical excerpt route. Two navigation regressions passed.
An explicit native-A3-to-A4 template regression confirms the actual matrix reduction,
and the shared print preview now displays the actual per-page scale percentage and
a readability warning for reductions. Original-size defaults remain unchanged.
The expanded print-template/workflow/PDF/score/navigation regression run passed
65 tests in 80.09 seconds in the isolated `wp62-print-preview` root.
Combined current history acceptance: 70 passed, two POSIX worker cases skipped on
Windows. The supported worker cases now extract exact historical pages from actual
published reading/print artifacts, compare geometry/rotation and unchanged artifact
bytes, and select original-size sheets from the stored manifest. Their new assertions
have not yet executed locally or in candidate CI; the skip is not a passing result.

The next combined movement/history run passed 62 tests with the same two platform
skips. `tests/test_score_movements.py` exercises real immutable DB movement records,
exact artifact hashes, visual attestation, original ordering, overlap/duplicate
rejection, authenticated POST/viewer and oversized input rejection. Its byte-check
call is mocked only in the DB test; the supported worker test additionally records
and extracts a movement from actual published verified bytes. This worker assertion
still awaits candidate CI. Movement coverage metadata and recognition labels never
create reviewed boundaries automatically.

The isolated `wp62-history-candidate` run passed 93 tests with two POSIX publication
skips in 120.75 seconds before the latest review corrections. The supported PRINT
worker test now captures the original artifact hash, byte hash and relational pins
before creating/publishing the revised output, then verifies their preservation.
This strengthened worker assertion still requires supported-runtime CI execution.

The isolated `wp62-history-final` regression run passed 72 tests with two POSIX
publication cases skipped in 55.49 seconds. It includes retained-history migration,
score content, reviewed movements, exact extraction, physical replacement planning
and publication database contracts. These results do not replace supported-worker
CI execution or independent cumulative review of this unintegrated batch.

- `tests/test_score_content.py`: six explicit roles, independent notation metadata,
  visual inspection/confirmation, repeated ordered references, source verification,
  append-only archive preferences, historical metadata pins and instrumental
  resolver isolation. Real database contracts, not automatic score approval.
- `tests/test_score_recognition.py`: explicit printed-role proposals, ambiguous
  direction and multi-instrument hints, piano/organ negatives, bounded evidence,
   real persisted candidate with no instrumental-part assignment.
- `tests/test_score_observations.py`: spatial catalog-label hints (not staff extraction),
  ordered full/short-score and score-to-part transitions, repeated work/movement
  headers, gaps and duplicate-number uncertainty. An authenticated database review
  retains exact evidence/source bytes and suppresses instrumental group context.
  Together with compound/raster regression tests: 85 passed locally.
- `tests/test_score_printing.py`: original A4/A3/custom geometry, rotation and user
  units without two-up pairing. `tests/test_conductor_projects.py` additionally
  exercises actual isolated PDF subprocess composition/printing, separate player
  resolution, dual member/conductor identity, choices, missing acknowledgements,
  immutable historical pins, catalog/viewer access and conductor authorization.
- `tests/test_score_migration.py`: actual legacy schema upgrade retains playable
  identity and content update guards. Extended to confirmed repeated content and
   exact historical reload; the extended case passed in the isolated delta suite.
- `tests/test_score_review.py`: both service/form selection cases passed after fixing
   a test-only annotated-label fixture. A fixture-publication check is mocked only for
  historical print authorization; this is not worker publication acceptance.

Combined full-suite, browser, independent cumulative review and exact PR/Main CI
are required before integration. Partial focused passes do not close WP-62.
Independent cumulative/delta inspection cleared the identified stale occurrence,
reduced automatic selection and reserve-recovery defects after corrections. The
runtime regressions passed in the isolated delta suite; this is not full acceptance
clearance. The earlier moving-candidate full run had 2321 passed, 168 skipped and
4 failures (catalog migration target, migration subprocess timeout, two unavailable
Windows symlink fixtures). Conductor publication ownership was subsequently found
 incomplete and was corrected with typed conductor publication ownership and
 dedicated database/worker-boundary coverage. Exact foundation HEAD
 `d5e1f6704a7d1d3740646c0cbb926e4b3779bc88`, PR #131 Actions
 `47797893297`, passed Foundation (Python/browser), Windows, Container/security,
 actual worker and native synthetic OCR. This evidence does not cover later deltas.
 The bounded recovery run passed both independent persistence cases; the prior
 timeout cause remains unresolved. Both local symlink fixtures still fail before
 assertions with WinError 1314; the current token lacks symbolic-link privilege.
 No system settings, elevation or security assertions were changed.
  That checkpoint used a 2700-second (45-minute) waiter; 76 regressions passed.
  PR #138 subsequently changes the bounded default to 3600 seconds (60 minutes),
  without changing Actions job timeouts or candidate verification safeguards.

## Postponed owner/private/physical acceptance

For each target scenario, record source authorization, exact source hash, reviewed
role/arrangement/edition, ordered page/region references, output hash and observed
result privately. Verify RAW remains read-only and CLEAN bytes remain identical.
Inspect actual notation readability, native A3/custom handling, explicit reduction
warnings, source-versus-derived identity and movement coverage uncertainty.

Use an explicitly selected duplex template to validate physical sheet fronts and
backs from the original manifest, never from consecutive PDF indices. Check updated
edition count, geometry, parity, binding and shared content before claiming insertion
compatibility. Folded/cut-stack uncertainty must offer a separate excerpt/reprint.
Historical score PDF-page selection now validates exact artifact indices and original
order and extracts only verified historical output, with authenticated POST access.
Individual print-page excerpts explicitly are not complete duplex-sheet replacements.
Explicit visually reviewed movement-boundary recording and selection are implemented
in integrated production; they are pinned to the exact historical reading
artifact and never inferred from OCR. Updated conductor insertion service/UI now has
database-backed regression coverage. Supported-worker verification of reviewed
movements and updated insertion passed the PR #132 and exact Main gates recorded
above. These synthetic software checks do not establish physical readability or
private-data acceptance.

No physical printer submission/discovery (DEC-18), native Windows managed archive
write acceptance (DEC-15), private OCR-quality acceptance or production deployment
has been performed. Docker/Tesseract are unavailable in this local development
environment; complete supported runtime acceptance requires the approved container
path without interfering with the independent prototype runtime.
