# Implemented acceptance traceability

## Production workspace transfer (UI-01–05, DEC-23)

- `tests/test_workspace_experience.py` and `browser/test_shell.py` verify
  per-user presentation modes, CSRF, local navigation, keyboard focus,
  delayed saves, and preservation of an unsaved project draft and route.
- `browser/test_library.py` verifies archive selection, return to its
  filtered list, stale selection recovery and optional table columns.
- `tests/test_batch_review.py`, `browser/test_review.py` and
  `browser/test_enhancement.py` verify scoped queue return, original-page
  navigation, region drafts and separate processed-result approval.
- `browser/test_preflight.py` and `browser/test_matrix_performance.py`
  verify scoped correction, fresh inspection after return, matrix keyboard
  focus and bounded paging. `tests/test_export_library.py` verifies recipient
  filters, historical outputs and targeted re-creation.

## Local forScore exchange (EX-15, WP-61d)

- `tests/test_forscore.py` checks documented XML, shared order, missing
  and reserve placeholders, repeated references, native media, PDF metadata,
  exact ZIP contents and deterministic version comparison.
- `tests/test_generation_publication.py` crashes the existing Linux worker
  after linking the ZIP and checks recovery, authenticated downloads and
  correct artifact routing. `tests/test_conductor_publication.py` exercises
  actual score resolution, pinning and worker publication.
- `tests/test_conductor_projects.py` checks recovery from a stale conductor
  authorization, including the exact retry URL and retained output variant.
- MA-065 records separate offline iPad import and annotation-retention acceptance.

## Combined editor, numbered import and installation restore

The existing Linux processed-content workflow exercises actual archive worker
publication, score preference, historical exports, named regions and recorded
DEC-20 bindings. Its expanded synthetic restore case also records watched-inbox
evidence, physical stock, a confirmed numbered import and a frozen project
template. Restore verifies byte-identical derivative and historical output
PDFs, the immutable selection guard, foreign keys and exact populated rows for
the archive, catalog, project and export records. Linux passed the case and all
five focused project migration cases. The separate Windows restart case
successfully replayed a valid receipt created before the project migration join.
The numbered-folder Chrome case also compares the before/after import
revisions, saves the new list as a named template and instantiates only the
common list and reserves into a new project with fresh position identities.
The separate form IDs and visible template name were verified with the four
existing template cases and the browser case on Windows.
These local results precede exact delivery CI and private DSM acceptance.

## WP-43 consolidation against verified WP-60b

Projects migration `0020` joins the preserved `0016` productivity and `0019`
numbered-import leaves. The isolated migration tests exercise fresh schema,
populated upgrades from each side, SQLite checks and template write protection.
Historical confirmations validate the frozen decision and exact insertion trace
before reporting success. Frozen catalog labels survive later catalog edits.

The targeted local run passed 205 tests, including the numbered-folder suites,
WP-60b revision comparison and Chrome acceptance against file SQLite. The
browser captures and displays indexed evidence, enforces conflict acknowledgement,
selects an existing arrangement, preserves a shared gap as a reserve, retries
the same confirmation, and rejects stale or corrupt proposals. Candidate and
post-merge exact CI and private acceptance remain open.

## WP-43 / SC-04, PR-01–PR-03 — local confirmation and UI evidence

`test_numbered_import_confirmation.py` covers atomic shared-list
creation, explicit reserves, revision/history, exactly-once receipts, mismatched
retries, stale/tampered evidence, inactive catalog, populated-list refusal and
rollback without archive approval. `test_numbered_import_ui.py` covers twelve
authenticated German capture/decision/confirmation and CSRF cases.
`test_numbered_import_persistence.py` exercises concurrent file-SQLite confirmation,
restart retry, migration 0018 and preservation of pre-existing history/integrity.
All numbered-import/compiler/planner tests plus structural traceability passed
in one combined run: **148 passed**. Repository-wide Ruff lint and formatting
checks passed. Full Windows suite: **2736 passed, 176 skipped, 2 failed**;
both failures are existing `test_source_reader.py` symlink fixture setup errors
(`WinError 1314`). No security-test weakening or privilege change was made.
Django check, migration drift and requirement checker passed. The full-suite
result above predates the subsequent catalog-pinning/UUID fixes. Independent
cumulative review found both defects; fixes passed independent delta review
without blocking findings. New regression cases cover service and direct-ORM
catalog edits, active-to-active work reassignment, pin schema/digest tampering,
mixed-case UUID capture through confirmation and legacy NULL-pin migration
preservation/refusal. The fixer ran **182 numbered tests**, all passed; final
coordinator combined numbered/traceability verification passed **187 tests** in
141.32 seconds. Repository-wide Ruff lint/format and the requirement checker passed.
CI results remain separate;
manual case MA-064 is **not executed**. Track D's integration ownership remains.

The increment records below describe their historical scope, not current missing
confirmation functionality.

WP-43 stored-decision revalidation adds eighteen synthetic cases for valid
preserved/renumbered decisions, digest/slot/ack corruption, authoritative drift,
unknown IDs, strict shapes, read-only state and swapped source-order rejection.
Combined focused regression passed 105 tests at that capture-only checkpoint.

WP-43 explicit decision capture remains partial acceptance: twelve service cases
cover unchanged project/archive state, active catalog validation, stale/unauthorized
rollback, exact rejected/conflict acknowledgements, reserves and renumber trace,
append-only protection and invalid-slot rollback. Combined focused WP-43 and
traceability regression passed 87 tests; two isolated fresh/upgrade migration
cases passed with migration 0017. No confirmation/UI or supported CI is claimed.

WP-43 / SC-04 pure decision compiler: `test_numbered_folder_decisions.py` covers
27 explicit reserve/renumber/conflict acknowledgement, strict UUID/type/bounds,
immutable output and fail-closed cases; with fourteen planner regressions, 41
tests passed locally. Catalog validity, excluded evidence and PDF review are not
inferred. Durable decisions and final confirmation remain unfinished.

WP-43 / SC-04 capture-only increment: `test_numbered_import_snapshots.py` covers
13 capture, rollback, append-only pin, corruption and staleness cases;
`test_numbered_import_migrations.py` covers two isolated fresh/upgrade paths.
The combined capture/adapter/planner/traceability run passed 48 tests, plus the
two migration tests. Decisions, confirmation, UI and end-to-end acceptance remain
unfinished; these are local results, not supported CI or WP-43 delivery.

## WP-43 / SC-04 first increment (in progress)

`tests/test_numbered_folders.py` exercises the pure, immutable, bounded proposal
planner: shared positions across parts; title/number and duplicate conflicts;
unsafe/malformed references; Unicode comparison; deterministic aggregates;
missing-number evidence without automatic positions; whole-input and gap bounds.
Fourteen planner tests and five traceability tests passed locally. Existing
project/persistence regression passed eleven tests. This is not end-to-end import
acceptance: pinned indexing evidence, durable decisions, explicit confirmation,
German UI and cumulative review/CI remain unfinished.

`tests/test_numbered_import.py` adds sixteen synthetic tests for read-only indexed
evidence: readiness, explicit subset coverage, safe selected-root stripping,
source/version pins, current/missing/stale/mismatch/invalid states, retained
failed/skipped/unsafe evidence, naming conflicts, immutable deterministic output,
bounded inventory and no database mutation. Combined adapter/planner/traceability
verification passed 35 tests locally. Durable confirmation is still unfinished.

## Track C Stage 3 delivered (2026-12-09)

The pending CI gates in the historical records below are now satisfied for the
delivered candidate: PR #137 exact-head run `48259689167` at
`4fe5c5a755122ccf643949506dda4885424ea02d` and exact post-merge Main run
`48267726782` at `502d2c5e119776a1ee6f4f8c623b40cfa29c2275` passed Foundation,
Container and Windows. Independent integration and security-pin delta reviews
passed. This includes supported Linux publication/browser execution, without
changing local Windows fixture privileges. NAS/manual and physical acceptance
remain separate. Stage 3 ownership is released to Track D in PRs #137 and #134.

## Stage 3 migration integration evidence (2026-12-09)

`tests/test_inbox_assessment_migrations.py` passed six isolated SQLite cases:
fresh installation; upgrades from archive 0018 or either 0019 sibling with
catalog 0006; exact preservation of catalog/source/job, assessment binary/JSON
and inbox history/subset records; foreign-key integrity; physical singleton
seed; repeated migration idempotency; no model drift; and startup/idle worker
registration. Both historical sibling migrations are unchanged, joined by empty
`0020_merge_assessment_inbox`. The default database is not rewound by these tests.
Focused combined integration regression passed 179 tests with 20 Windows POSIX
skips. Linux publication/browser and exact candidate CI remain separate gates;
this evidence does not certify NAS, managed Windows writes or physical acceptance.

## WP-59/WP-58 corrected verification (2026-12-08)

At `52010f4`, the combined inbox, physical domain/forms/reports/UI, existing
catalog/UI and requirements-traceability selection passed 198 tests; four actual
POSIX inbox-publication scenarios were skipped on Windows. Repository-wide Ruff,
Django system/migration checks and requirements validation passed. Independent
cumulative review and subsequent static delta review cleared policy tightening,
arrangement reparenting integrity, scoped report bounds, required-only digital
coverage and empty-list findings; their regression cases are included in this run.
The earlier mixed-source full regression had 2479 passed, 174 skipped and two
unchanged source-reader tests failing during Windows symlink fixture setup with
privilege error 1314. This is not full green verification. Linux publication,
browser execution (local Node unavailable), exact-head CI and manual MA-055/MA-063
remain separate outstanding evidence. No security tests or system rights changed.

## WP-58 incremental domain evidence — CAT-07 (2026-12-08)

`tests/test_physical_archive.py` and existing catalog tests passed 51 cases:
normalized location/inventory uniqueness, bounded hierarchy and subtree checks,
independent-connection cycle-forming edits, revision conflicts, protected
references, counts/acquisition constraints, exact musical/score identities and
physical-only or work/arrangement-only records. Three
`tests/test_physical_forms.py` cases cover typed filters and editing fields.
Reports, authenticated screens and browser acceptance are not established by
these domain/form checks. Combined verification, independent cumulative review,
exact candidate CI and manual MA-055 remain outstanding.

`tests/test_physical_reports.py` passed 34 focused cases for the seven read-only
reports: actual confirmed content and legacy availability, exact-edition
no-fallback, stale/unconfirmed/withdrawn content, conductor roles, independent
physical counts, required/optional/unknown expectations, ancestor search,
acquisition unknown-versus-zero, cached eligibility, explicit entity/output
bounds and formula-safe CSV. No report writes are asserted. Authenticated report
screens, browser acceptance and combined integration gates remain pending.

WP-59 local UI evidence (2026-12-08): 18 inbox UI cases passed within the
39-test core/UI/reference-index invocation. Auth/CSRF, signed stale-edit rejection,
worker bookkeeping preservation and processed-versus-confirmed wording are
covered. `browser/test_inbox.py` requires browser/CI execution: local Node.js is
unavailable, so no actual browser success is claimed. POSIX publication tests,
cumulative review and exact candidate CI remain pending.

## WP-59 incremental evidence — AR-24, AR-01, AR-04, AR-13

`tests/test_inbox.py` exercises positive stability time and repeated-observation
bounds, changing siblings, replacements with retained historical bindings,
restart cursors, fair bounded enumeration, disabled watching with independent
manual indexing, atomic binding rollback, uncertain-job retention, completed-job
reconciliation, unsafe/empty/oversized files, stale fingerprints, byte-duplicate
summary proposals and subset isolation from whole-folder presence/status.
The isolated Windows run passed 15 tests, including disappearance and fresh
stability after return. `tests/test_inbox_publication.py` adds
four real POSIX scenarios for verified pending CLEAN copies, repeated scans,
same-byte proposals, replacement generations and actual process death before/
after publication, plus a paused incomplete PDF failing closed before a completed
replacement is reobserved; these require Linux CI and are not verified locally.
No automatic musical confirmation is added. Full combined checks, independent
cumulative review, exact CI and manual MA-063 remain pending; WP-59 is in progress.

## WP-62 consolidated software acceptance

PR #136 corrected the later mixed-role regression: exact candidate
`1ca3708364c5bcf19cce723ad52d4932bd7b0ddc` passed run `48032745110`;
Main `2326a8062dd7e137553528f2cea12cab2ff577c8` passed run `48039915707`.
Both actual POSIX mixed-role publication tests passed, alongside the full
Foundation, Windows and Container checks. Earlier pending/checkpoint statements
below are historical; private/manual/physical acceptance remains separate.

WP-62 CAT-10/AR-31/PR-10/EX-16/UI-07 applicable software acceptance is integrated
through PR #133 (`33afdae2adea5652ee3690704f4d9c61123313e7`, exact run
`47891372412`) and Main `46fbdae602db24ba1171d540ee1784ecb691b032`, exact
run `47898313310`. `browser/test_conductor_scores.py` exercises real confirmed
content viewing, repeated preparation, token rejection and authorized conductor
pins; `tests/test_wp62_workflow_scope.py` checks populated saved state and explicit
single download scope. Earlier linked worker/migration/recognition/history tests
remain authoritative. Synthetic completion is not manual/physical acceptance.

## WP-62 mixed-role regression — PR-10, EX-16, CAT-10

`tests/test_mixed_role_preflight.py` reproduces the confirmed instrumental/score
coexistence failure using the database and production resolver. Coverage includes
both confirmation orders, single-role arrangements, ordinary and conductor
authorization/PDF composition, retained historical pins, instrumental eligibility
and content dependency invalidation, and exclusion of score-only dependencies
from ordinary selection. Two supported-platform worker cases verify published
ordinary/conductor outputs and unchanged source/history; these are skipped on the
local Windows managed-write gate and require candidate CI. Focused supplied
verification: 24 passed, two skipped; independent inspection cleared the fix.
Combined regressions passed 54 tests with two POSIX skips. Integration evidence is recorded in
`docs/wp62-mixed-role-regression.md`; no new CI success is implied here.

## WP-62 incremental evidence — CAT-10, AR-31, PR-10, EX-16, UI-07

History integration: PR #132 exact candidate `7fce75b512eb9c19561c730c4477693572b3f026`
passed run `47847867762`; Main `6106576e125568531fc157d2ce7469881fe80d7b`
passed run `47855168411`. Supported worker assertions for reviewed movements and
revised publication preserving original bytes/hashes/relational pins are now
verified, not merely the local platform skips described in older notes below.
Final additive `test_wp62_workflow_scope.py` checks reopening saved state and exact
single download scopes; `browser/test_conductor_scores.py` exercises the conductor
preparation/viewer/signed authorization. Final candidate browser/CI results remain
pending. The cross-track distinction is recorded in `docs/wp62-workflow-assessment.md`.

The resumed delta adds `tests/test_score_observations.py` for spatial label
provenance, full/short score transitions, repeated movement/work headers, page
gaps/duplicates, late independent PDF role signals and authenticated read-only
review without instrumental group context. `tests/test_score_printing.py` adds
exact historical artifact-page bounds/order and login/POST/oversized-selection
rejection. Latest combined score-observation/printing/raster checks: 71 passed.
The unintegrated history increment adds `tests/test_score_movements.py` for exact
reviewed historical movement boundaries, actor/visual/hash validation, immutable
history, overlapping selections, authenticated endpoints and CSRF rejection.
`tests/test_score_replacement.py` exercises actual original-size and duplex template
planners with complete geometry/matrix comparison and fail-closed incompatible
layouts. Combined movement/planner/extraction/publication-DB checks: 62 passed,
two supported-worker cases skipped on Windows. Worker assertions for real published
movement extraction await candidate CI; conductor insertion workflow remains open.

The current history batch also adds `tests/test_score_replacement_identity.py`
and `tests/test_score_replacement_navigation.py`: typed conductor/arrangement/
notation identity, stale confirmation rejection and exact-artifact alternatives
instead of musician-only routes. Focused planner/identity checks passed 34 tests;
navigation/printing/replacement checks passed 38. An explicit A3-to-A4 regression
checks actual matrix-derived scaling, displayed percentages and readability
warnings. Database-backed conductor replacement and supported-worker acceptance
remain pending; these focused results are not final WP-62 verification.
The expanded print-template/workflow/PDF/score/navigation suite passed 65 tests
in an isolated synthetic root after the scaling-preview change.
`tests/test_conductor_replacement.py` adds real confirmed-content/snapshot/artifact
DB boundary coverage, reordered occurrence pins, rejected recipient/arrangement/
notation/geometry changes, superseded confirmations, authenticated selection and
CSRF. Together with publication contracts: 19 passed, two POSIX worker skips.
The supported worker case now publishes a second confirmed score revision and
checks exact insertion and verified extraction; its new assertions await CI.

In progress, not complete requirement acceptance. `tests/test_score_content.py`
exercises six explicit roles, part/score database XOR, inspection/confirmation,
ordered repeated logical pages, historical score pins, preference selection and
immutable guards. `tests/test_score_recognition.py` exercises bounded uncertain
label proposals, instrumental negatives and prevention of filename/label part
leakage. `tests/test_score_printing.py` exercises original geometry including A3,
custom sizes, rotations and UserUnit without automatic pairing.
`tests/test_conductor_projects.py` exercises independent player/conductor identity,
multiple editions and overrides, missing-score acknowledgement, actor-bound
database/job snapshots, historical pins after choice changes, authenticated access,
and real isolated PDF composition/printing. Focused score/content/layout selection:
74 passed; later conductor/preferences/requirements selection: 10 passed.
Full suite, supported container publication, cumulative review and exact CI remain
pending. The 24 scenarios in `docs/SCORE_MANAGEMENT.md` are targets, not all verified.

## Archivist workspace — UI-01–03 and UI-05, DEC-18

`browser/test_shell.py` exercises the German task navigation, authenticated settings,
keyboard skip link, deployment diagnostics guard and the narrow layout.
`test_feature_availability.py` exercises authenticated settings and scoped review
navigation. `test_review_ui.py` checks the filtered return after an explicit
assignment. `browser/test_library.py` verifies that persisted checkbox values
are rendered when reopening preferences and that hiding a selected filter
preserves its query. `browser/test_project_content.py`,
`browser/test_export_library.py`, `browser/test_enhancement.py` and
`browser/test_print_templates.py` cover existing project, PDF and comparison
operations through their revised views. MA-001 remains open for manual acceptance.

## WP-40a–c, WP-41 and WP-42 — SC-01–03, AR-17 and EX-13/14

`test_scan_enhancement.py` covers measured synthetic deskew, uncertain-angle
fallback, pale and colored mark preservation, independent background stages,
padded crop and physical normalization. `test_enhancement_workflow.py` verifies
authenticated read-only comparison and reusable profiles, plus real POSIX
derivative publication and separate visual approval with unchanged RAW/CLEAN.
The derivative test covers ordinary publication and recovery after the file link.
`test_marchbook_print.py` exercises both actual-size formats, complete native
A3 content, duplex parity, immutable project controls and exact historical
sheet selection including shared-face acknowledgement.
`browser/test_enhancement.py` decodes both comparison images and reloads a
saved profile in Chrome. MA-015 and MA-051
remain open for manual and physical acceptance.

## WP-60c — UI-05, GR-14 and EX-13

`test_music_viewer.py` opens song 87 in a synthetic 125-entry collection, checks
exact revision identity, confirmed region bounds and display orientation, hash
failure and unchanged source bytes, and verifies project navigation from
reading and imposed print manifests. `browser/test_preview.py` exercises local
PDF.js rendering, keyboard navigation, fit modes, expanded mode, view rotation and
bounded thumbnails. `browser/test_project_content.py` opens a confirmed edition
from the project matrix and collection search before signing the existing
preflight. MA-062 is available for separate manual acceptance.

## WP-57 — PT-06–10, EX-13, GR-11/12

`test_print_templates.py` checks A5 capacity in A4/A3, vector and rendered original
pages, mixed geometry, custom sizes, visible crop, binding and punch exclusion,
padding, duplex flip, cut/fold order and invalid settings.
`test_print_template_workflow.py` covers the additive migration, normalized
names, concurrent edit protection, CSRF, actor-bound selection, checked preview,
idempotency and immutable template pins after shared changes.
`test_content_export_publication.py` and `test_project_content_publication.py`
exercise actual POSIX publication for exact logical, historical excerpt and mixed
inputs. `browser/test_print_templates.py` exercises the German editor, duplex
sample preview, persistence and duplication. MA-014 is available for manual PDF
acceptance. MA-049/050 retain their separate physical gates.

## WP-60a — CAT-08, AR-15 and PR-07

`test_wp60a.py` covers normalized typed names and duplicate prevention, authenticated
bulk assignment/removal and CSRF, safe renaming/deletion, effective duration and zero,
inclusive ranges, grouped facets and all-tags, current hierarchy, same-arrangement
matching, independent user preferences, hidden active chips, pagination and return links.
`test_library.py` checks that folder, document, instrument and notation filters use the
same applicable material. `test_export_library.py` protects historical output and
snapshot hashes from search-only metadata. `test_catalog_persistence.py` starts at the
prior catalog and account migrations, upgrades, checks foreign keys and reopens the
database. `browser/test_library.py` covers live search, autocomplete, per-user visibility,
temporary disclosure of every facet, hidden chips and stateful detail navigation.
MA-025–027, MA-042 and MA-058 are available for separate manual acceptance.

## Repository review corrections — EX-06, EX-10, EX-13, AR-05, OP-02/05

`test_mixed_project_content_inputs.py` covers signed exact historical excerpts
from mixed and logical-only selections, pin order and rotations, replay and
missing-input refusal. `test_project_content_publication.py` covers actual POSIX
worker publication from those historical schemas after a newer logical revision.
`test_export_library.py` covers independently downloadable output with unavailable
logical source evidence and the per-artifact output verification and byte budget.
`test_indexing.py` checks duplicate counts and constant SQLite statement count
across different inventory sizes. The production summary remains transaction-fenced.

## Exact-set automatic proposal dismissal — partial SC-05 / SC-06 / WP-56

`test_proposal_dismissal.py` exercises acknowledged authenticated/CSRF-protected
rejection of the current group + region materialization set; opaque fingerprints
pin selected immutable OCR IDs/digests, runtime/profile/rules and existing exact
source/publication/page closure. It covers idempotent replay, append-only model and
SQLite bulk mutation guards, migration/model consistency, unchanged existing
regions/sequences/manual blank notes and all other archive/job rows/source bytes,
GET-only presentation and hidden automatic controls, server rejection in both
apply services including a dismissal arriving after byte verification, stale and
tampered requests, writer-locked OCR/rules/source/receipt/file/geometry race
rechecks, and renewed evidence receiving a distinct rejection rather than
inheriting historical dismissal. Manual intact original-page authoring remains
available. This is synthetic focused coverage, not complete WP-56/SC-05, private
quality, hardware/NAS acceptance or full regression/CI integration.

## Explicit selection and intact restoration — AR-22 / SC-05

`test_compound_review_closure.py` exercises manual BLANK notes without output
effects, explicit selective `[0,2]` A3 output after separate inspection/confirmation,
restoring all originals as a new unconfirmed revision, rejecting stale inspection
and retaining older confirmed references. Existing form actions are exercised;
no production model/service/UI was added. All source bytes and musical assignment
states remain unchanged. Four focused tests passed in 28.29 seconds with fixtures
under ignored `.dev/pytest-compound-review-closure-final`; affected Ruff passed.
Independent review prompted original CropBox/output-height checks and exact
existing content revision/fingerprint/reference preservation around manual notes;
the strengthened four tests passed in 30.70 seconds. Independent correction review
is clear; the preceding 28.29-second run is historical evidence.
This does not establish persisted dismissal of all automatic proposals, real
music quality, full WP-56 acceptance or new integration CI.

## Conservative composite-page evidence — partial AR-19/20, SC-06

`test_region_proposal_services.py` covers explicit application of CURRENT two/four
cell partitions as geometry only: real database rows and verified synthetic CLEAN
bytes, rotated original CropBox/UserUnit conversion, immutable OCR-row/digest and
file/source/receipt fingerprints, shared GET/POST selection, no musical sequence
or approval/history writes, stale/tampered inputs, newer OCR/rule/receipt/file/source
races, atomic late rollback preserving manual revisions, missing/corrupt bytes,
hashing outside the SQLite writer and authenticated CSRF-protected acknowledgement.
Existing `test_region_editor_services.py` retains broader crop/rotation and manual
editor coverage. This is partial AR-20/21, SC-06 / WP-56, not NAS/native OCR accuracy
or general segmentation acceptance.

`test_region_proposals.py` covers explicit native-heading anchors, bounded owned
render gutters, complete two/four partitions and conservative abstention for faint
content, invalid/crossing anchors and cancellation. `test_ocr.py` exercises the
actual producer with a synthetic owned render and native TSV stub, proving cached
`page-v5` evidence matches the normalized full-partition validator. It is not a
native OCR accuracy test. `test_region_observations.py` rejects invalid bounds,
overlaps, omissions, old profiles and approval claims. The actual DB/UI regression
in `test_raster_review.py` excludes stale/partial-page evidence and verifies no
persistent or source-byte changes. Coordinator focused result: **64 passed**
(41.56s). Explicit application is now covered separately above; private
representative scan quality remains open, and synthetic/manual region acceptance
does not establish native OCR accuracy.

## Bounded compound acceptance — REF-01–08 and reused REF-11–16 evidence

`tests/test_compound_ingestion_acceptance.py` adds six synthetic cases: canonical
11-page stored OCR/raster evidence through shared selection/grouping, explicit
application of four musical spans while retaining the blank, intact original A3
pins and immutable proposal history, stale/tampered-choice rejection, separate
simulated inspection/confirmation with actual A3 rendering, and two-/four-region
manual definitions with exact configured order and visible-label isolation.
Sources, original geometry and CLEAN bytes remain unchanged; saving never approves.

[compound-software-acceptance.md](../docs/compound-software-acceptance.md) maps
each REF-01–08/11–16 to requirements and exact new/existing test oracles. Reused
full instrumental booklet, shared-page policy, mass/movement, mixed preview and
compound content tests are not duplicated. The mapping explicitly retains exact
five-work/page and page-boundary region-continuation acceptance gaps, automatic
region proposal functionality, real OCR quality, private NAS, native Windows
writable security/packaging and physical acceptance as separate unfinished work.
No complete WP-56, full-suite or exact-head CI claim is made.
Focused new/group/raster/adapter/region/booklet/content verification:
**161 passed locally in 235.54 seconds, no skips**, including all six new cases.
Affected-file Ruff check/format checks passed; requirements structure reported
zero errors and its five traceability tests passed. Assigned-file whitespace and
delta inspection passed. No `docs/PROGRESS.md` update or commit was made here.

## Explicit bounded archive OCR launch — partial AR-09/11, SC-06, WP-25

`tests/test_ocr_batch_services.py` adds real-database available BASE selections
across source folders, excluding derivatives/unavailable publications; exact
100/101 boundaries for archive and folder launches, creation-time/UUID ordering
with tied timestamps, zero OCR enqueue on oversize rejection, empty-archive
rejection before batch dispatch, and queued-job reuse. Real confirmed publication
fixtures retain source/file/proposal/assignment/inspection/confirmation/audit
snapshots and exact synthetic CLEAN bytes; captured POST SQL allows job writes
only. Authenticated POST, CSRF, required acknowledgement and all mixed selection
scopes reject safely, including trailing empty file identities.
`tests/test_index_ui.py` checks the separate German whole-archive form, real CSRF
token, initially unchecked required acknowledgement, 100-version warning and
review-queue/exact-folder fallback. This is bounded manual launch evidence, not
full WP-24/25/56, native OCR accuracy, browser or private NAS acceptance.
Focused launch/index UI verification: **28 passed locally**. The preceding focused
launch/index UI/existing OCR-service run passed **32 tests, 1 POSIX-only skip**;
the final boundary/SQL/dedup refinements were rechecked in the 28-test run.
Affected Python Ruff check/format checks passed. No full suite or CI was run.

## Explicit group application — partial AR-19/20/21/22/25, SC-05/06, WP-56

`tests/test_group_proposal_application.py` covers per-group authenticated,
CSRF-protected explicit edition/revision authoring; exact original page order,
upright logical/source pins and no assignment, inspection or confirmation writes.
A preceding nonpresentable blank group cannot offset the selected valid group's
fingerprint. Blank, unidentified, compound/ambiguous, part-conflicting and
raster/text-conflicting groups cannot materialize automatically; combined parts
remain one intact group. Stale file/source revisions, source identity, rules,
runtime/profile, changed/new immutable OCR rows, edition revision and bytes,
tampered fingerprints and replay reject without orphan logicals or references.
Post-byte-read evidence/health/receipt/edition changes are rechecked under the
writer boundary; instrumentation asserts no added atomic block during hashing.
A failure on the second content reference rolls back the complete application.
Whole-page/raster/compound-adapter regressions remain separate evidence. No full
WP-56 completion, native OCR quality or private NAS acceptance is implied.

## Unknown explicit printed-title hints — partial AR-19/25, SC-06

`tests/test_printed_titles.py` covers the separate identity-free observation
contract: only explicit title labels or `Nr.`/`No.` with a 1–4 digit number and
remainder, no bare-number/unlabeled inference, independent OCR/PDF-text provenance,
repeated occurrences and selection-pixel (not PDF) geometry. Both sources exclude
known complete titles/aliases, ambiguous exact identities and known labelled or
numbered remainders. Complete numeric catalog titles retain heading precedence.
Bounds cover 2,048 words, 16,384 text-layer characters, 256 title characters and
128 observations; constructor instrumentation verifies stopping at the output
limit, including mixed sources. Nonmapping evidence, boolean pages and malformed
native/finite geometry fail with `ValueError`; existing headings retain their
behavior and share top-level validation regressions.

Authenticated real-database review tests verify German warnings, page/number/
provenance, HTML escaping, 16-hint display limits, stale-rule suppression and
anonymous denial. Catalog snapshots, archive/review state, unchanged source bytes
and captured GET SQL prove no catalog/work, assignment, region, inspection,
confirmation or audit writes. Known numeric identities retain headings without
an unknown warning. Focused title/heading/UI/raster/metadata/continuation/part/
adapter verification: **289 passed locally**; Ruff check and format check passed
for the four affected Python files. No full-suite, browser, native OCR, NAS or
exact-head CI run is claimed; comprehensive recognition and WP-56 remain open.

## Explicit printed musical metadata — partial AR-10/11

Partial AR-10 abbreviation follow-up: `tests/test_recognition_core.py`,
`tests/test_archive_recognition.py`, `tests/test_part_context.py` and
`tests/test_abbreviation_acceptance.py` cover normalized configured-alias lookup,
numeric/Roman/combined parts, whole-label precedence, explicit opposing pitch,
bounded malformed/ordinary-text rejection and identity-free dotted-label
retention from native OCR/PDF text. Synthetic DB/authenticated UI assertions
cover complete ambiguous filename boundaries despite a known shorter `Bass`
suffix and punctuated opposing pitches (`F#`, `H#`). Rejected OCR/PDF labels
cannot infer additional parts from filename context; independently resolved
filename candidate parts remain proposals, without assignment or approval.
These assertions also
verify visible unconfigured labels and no assignment/approval/source/history
changes. Grammar `v2` distinguishes changed recognition evidence from retained
older candidates. No representative OCR-quality, full AR-10 or NAS claim.

`tests/test_printed_metadata.py` exercises bounded explicit composer/arranger/
publisher and musical-context labels, OCR/text-layer provenance, opposing values,
malformed geometry and line identities, and absence of unlabeled-name inference. Thirteen pure tests
passed locally, including conflict detection beyond the output limit and malformed
top-level rejection after independent review findings. Review integration displays escaped hints without changing catalog
metadata or approval; the German template labels cover clef, notation, collection,
movement/section, alternative title and printed identifier as well. Review UI
verification: **14 passed**. This is not comprehensive metadata recognition or manual OCR
accuracy acceptance.

## Automatic continuation proposals (in progress; not complete WP-56)

AR-19/25 and SC-06: the current continuation increment derives read-only page
groups from compatible whole-page OCR evidence. Missing analysis, selected-region
evidence and differing runtime/profile/rule contexts must not be bridged. Multiple
headings remain an uncertain shared page, not an automatic physical split. Native
A3 dimensions are not a grouping signal. These proposals neither assign music nor
create logical regions, inspection or approval. `tests/test_part_context.py`
adds 42 synthetic tests for independent OCR/PDF-text instrument evidence,
opposing variant/part conflicts, ambiguous hints, combined-part identity, strict
bounds, uncertain continuation, same-work/new-part boundaries and leading-page
cover-hint propagation without cover classification. Adapter regressions in
`tests/test_compound_proposal_services.py` cover the four-part AR-19 sequence
with a missing ninth-page observation and cover context followed by a work
heading. Malformed context and absent pages break coverage, not just headings.
Pure/adapter/metadata/raster regression verification: **135 passed**; focused
OCR selection/grouping/heading verification: **81 passed**. These are not full
regression or exact-head CI results. Representative recognition/continuation acceptance remains
open, together with automatic region boundaries and comprehensive blank/duplicate acceptance.

Independent cumulative review added eight regressions for instrument-only
repetitions in both orders (with/without headings), ambiguous cross-page bridge
isolation, matching explicit provenance superseding cover context, and invalid
newest rows not reserving runtime/page context. Focused context/adapter/continuation
checks after correction: **80 passed**. The conservative ambiguity disposition
may split potentially compatible uncertain evidence; it never approves a match.

## Conservative raster hints and explicit index OCR — partial AR-09/22, WP-28

`tests/test_raster_evidence.py` checks owned RGB render inspection, exact white
versus faint pixels, dimension-bound raster hashes, malformed/unsupported input,
streaming output limits and cancellation. `tests/test_raster_observations.py`
checks fail-closed immutable hints, strict fields and independent PDF-text/OCR
conflicts against white pixels; actual synthetic PDF rendering in
`tests/test_ocr.py` exercises the producer/adapter contract. Raster identity is
not PDF byte, musical or edition identity. `tests/test_raster_review.py` adds shared
selector and real-database authenticated review regressions: invalid newest rows
cannot pin context, strict page/hash/rule/box/orientation/runtime/profile gates,
legacy/malformed raster retaining musical evidence, white/text conflicts retaining
work/part groups, uncertain standalone blanks, dimension/digest/context-bound
repeat warnings, actual page-navigation controls and unchanged regions,
assignments, confirmation, inspection, file state and source bytes. Existing adapter
tests retain the 500-row query limit, chunk-size-one stream and 8 MiB crossing-row
budget assertions at the shared selector seam. Raster-backed blank proposals are
read-only; no omission or duplicate replacement is implemented. Actual native synthetic checks are in the container
`scripts/ocr_smoke.py`; no private OCR accuracy or NAS resource result is implied.

`tests/test_index_ocr.py` covers strict opt-in/durable payloads, atomic scheduling
and retry deduplication, unchanged-file preservation and no confirmation writes.
`tests/test_indexing.py` adds a server integration case: new publication queues
OCR, unchanged reindex does not. Local index checks: **7 passed, 15 skipped**
(server no-follow integration unavailable on Windows); CI execution is pending.
`docs/wp28-ocr-acceptance.md` is acceptance preparation, not completed WP-28.

Raster-review increment local focused verification: **218 passed**, including
**35** new selector/UI/adapter cases in `tests/test_raster_review.py`, with Ruff
check/format passing for all six affected Python files and the structural
requirements checker reporting zero errors. No full-suite, browser, native OCR,
NAS or exact-head CI verification was run for this increment.

## Intact booklet ranges and per-action integrity work (local continuation)

AR-25, AR-13 and SC-06: `tests/test_whole_page_sequences.py` covers explicit
ascending ranges, preserved order/repeats, malformed ranges and the 500-occurrence
ceiling. `tests/test_content_confirmation.py` checks a 125-occurrence proposal:
each distinct publication is verified once per inspection, confirmation and
verified resolution, never cached between actions. Every reference retains its
metadata/current-input checks and unique occurrence identity. Separate source
files are all verified; changed bytes after inspection prevent confirmation.
These are deterministic synthetic tests, not manual booklet or NAS acceptance.

- Partial AR-20/21, CAT-05/06 and SC-05 mixed occurrence authoring:
  `tests/test_mixed_sequence_services.py` covers explicit order/repeats/rotations,
  malformed inputs, rollback, stale region/file pins, publication-health races,
  read-before-transaction and authenticated CSRF/slot alignment. The new
  `browser/test_review.py` mixed-authoring case is pending final native CI.
  Saving does not inspect or approve; this is not complete compound acceptance.

## Explicit occurrence orientation (local follow-up, integration pending)

AR-20/21, CAT-05/06 and SC-05: `tests/test_region_orientation.py` verifies
per-occurrence immutable quarter-turn pins, sharing only identical region/rotation
pairs, actual PDF `/Rotate` and dimensions at 90/180/270 degrees, unchanged source
bytes and no implicit inspection/confirmation. Authenticated proposal POST checks
preserve empty-slot alignment and reject malformed rotation lists without logical
revision writes. Existing proposal/preview/confirmation regression checks remain
active. Native browser and final exact-candidate CI are pending; no manual pass or
complete compound-editor acceptance is asserted.

## Exact adjacent rectangle merge (local implementation; integration pending)

- AR-20/21, SC-05: `tests/test_region_merge.py` covers exact canonical unions,
  retained identities/history, stale file/region and publication-health rejection,
  malformed UUIDs, gap/overlap rejection and decimal bounds across four rotations
  with offset CropBox/UserUnit. Authenticated CSRF-protected controls require explicit
  acknowledgement in a separate form. `browser/test_review.py` checks new merge
  identity and unchanged confirmed pins after splitting; native execution is pending.
  No musical approval or manual pass is inferred.

## Explicit rectangle split follow-up (local implementation; integration pending)

- AR-20/21, SC-05: `tests/test_region_split.py` covers explicit display-space
  horizontal/vertical subdivision, retained region identities/history, atomic
  rollback, invalid/degenerate fractions, CSRF and required acknowledgement.
  Split-only controls do not impose native required attributes on unrelated OCR
  and save actions. `browser/test_review.py` adds an ordered split scenario after
  content confirmation, preserving confirmed occurrence pins and legacy isolation;
  native execution of this new scenario remains pending. No manual pass is claimed.

## Pinned content sight review and confirmation — pending integration

- AR-12/13/20/21, CAT-05/06, SC-05: `tests/test_content_proposal_preview.py`
  exercises bounded saved-proposal discovery, exact immutable occurrence order and
  historical region previews, private authenticated endpoints and no GET attestation.
  Separate CSRF-protected POST actions require explicit sight review/fingerprint
  and same-reviewer confirmation. Stale geometry, changed fingerprints, absent
  acknowledgement and current-source corruption cannot approve content. Confirmation
  is idempotent; legacy inspection/assignment/approval remain separate.
- `browser/test_review.py` / `browser/review.cjs` add actual saved two-occurrence
  PDF navigation, explicit inspection and subsequent separate confirmation before
  the unchanged legacy workflow. Native execution remains pending final batch CI.
- Combined local verification: 1493 passed, 161 platform-specific skips, two existing
  Windows symlink-fixture setup failures (`WinError 1314`); not all-green evidence.
  No physical/manual acceptance or complete compound editor claim.

## Explicit region content proposals — partial follow-up

- AR-20/21, CAT-05/06, SC-05: `tests/test_region_sequence_services.py`
  exercises exact/current source and region pins, SQLite writer-fenced health
  checks, bounded ordered/repeated occurrences, rollback and retained history.
  Explicit edition creation preserves equal-title identities and rejects inactive
  catalog records; authenticated CSRF-protected actions save proposals only.
- `browser/test_review.py` / `browser/review.cjs` add edition creation and repeated
  region proposal assertions without inspection/approval. Native execution remains
  pending the final batch CI; no manual acceptance or complete WP-56 claim.

## Temporary saved-region inspection preview (pending integration)

- AR-20/21, SC-05: `tests/test_region_preview.py` verifies exact historical region
  images and temporary ordered/repeated sequences, original-byte preservation,
  source-version isolation despite identical hashes, authenticated GET-only
  no-store endpoints, bounded selection count and no inspection/confirmation.
- `browser/review.cjs` adds image decoding and ordered duplicate-slot page-count
  checks through the existing safe viewer. New native execution remains pending.
- Temporary inspection previews are not musical edition assignment or approved
  archive exports; durable sequence editing/confirmation remain open.

## Explicit unconfirmed region editor (pending integration)

- AR-20/21 and SC-05: `tests/test_region_editor_services.py` exercises verified
  BASE-only rectangle persistence, exact retained source geometry, stale file and
  region pins, cross-page rejection, writer-fenced publication health, unavailable
  reads, immutable revision history and absence of approval/inspection effects.
- `browser/test_review.py` / `browser/review.cjs` add multi-page create/edit,
  saved-region loading, pin reset and delayed PDF initialization coverage. The
  source fixture records exact CropBoxes before publication; its setup is covered
  locally. Actual new browser execution remains pending final batch CI.
- These are rectangle-editing foundations, not completed sequencing, merge/split,
  musical assignment/confirmation or manual WP-56 acceptance.

Compound heading follow-up (partial AR-19/25, SC-06):
`tests/test_compound_recognition.py` covers side-by-side/repeated exact titles,
aliases, distinct equal-title identities, legacy evidence and bounded malformed
inputs. `tests/test_ocr_selection.py` verifies bounded review display, stale-rule
suppression and unchanged approval/inspection. These are heading observations,
not completed segmentation, booklet indexing or manual OCR acceptance.
Printed-number tests retain numbered exact titles/aliases without conflating
song numbers with work identity; exact full numeric titles take precedence.
Independent heading evidence (partial AR-19/25, SC-06):
`tests/test_compound_recognition.py` additionally covers exact known PDF-text
headings with `pdf_text` provenance and no box, retained cross-source agreement,
opposition/repeats, explicit known title labels, numeric alias precedence and
combined bounds/fail-closed validation. `tests/test_continuation_proposals.py`
checks that only one resolved cross-source pair agreeing on work/printed number
counts as a sole heading; same-source repeats, differing numbers and ambiguous
identities remain standalone. `tests/test_group_proposal_application.py` exercises
the actual database selector, uncertain PDF-only/agreement group controls,
explicit intact application without approval, exclusion of conflicting/repeated
headings, optional-box/provenance fingerprints and stale-source rejection.
`tests/test_printed_titles.py` covers escaped German known-heading provenance,
no invented PDF positions and absence of GET writes. Full WP-56, browser/native
OCR accuracy and private NAS acceptance are not established by these tests.

Selected OCR review batch additionally exercises authenticated evidence-image
decoding, source-page navigation and actual selected-job enqueue in
`browser/test_review.py` / `browser/review.cjs`. Native text regressions include
non-square 90/270-degree omission/leakage reproductions in
`tests/test_visible_text.py`; profile `page-v4` separates earlier cache contexts
and adds bounded owned-render raster observations.
Local focused checks pass; final browser/container CI and manual acceptance remain
distinct pending evidence, not implied by fixture preparation.

- OCR review batch (partial AR-08/09/11/12, SC-06):
  `tests/test_ocr_selection.py` covers exact displayed-region conversion through
  source rotation/CropBox/UserUnit, validated distinct queue selections, cache reuse,
  private hash-verified image evidence and unchanged review state. Local source
  excerpt rendering uses the actual isolated PDF processor.
  `tests/test_ocr_comparison.py` covers independent PDF-text/OCR title and part
   conflicts, readable text fallback and absence of musical auto-approval.
   `tests/test_visible_text.py` exercises actual isolated geometric extraction for
   all four rotations and conservative native character limits, including text
   outside the selected rectangle. Recognition regressions bind rule-cache identity
   to normalized alias targets, duplicate work identities and part relationships.
  `scripts/ocr_smoke.py` additionally checks actual selected-region OCR/cache
  separation in the final pinned container gate; prepared is not executed evidence.

- Owner amendment (2026-11-27): AR-15/CAT-08 core classification, duration,
  facets/preferences and PR-07 duration are required but not yet implemented.
  WP-24–28/56/57 workflow acceptance follows the completed WP-54/55 foundation;
  no synthetic foundation result establishes OCR accuracy or physical acceptance.
  `docs/MANUAL_ACCEPTANCE_TESTS.md` records separate German manual scenarios.
- `tests/test_ci_workflow.py` checks supported reviewed full-SHA action pins,
  explicit ZIP artifact recovery compatibility and retained required check policy.
  Runtime/source review is recorded in `docs/actions-runtime-maintenance.md`;
  actual Node/browser/action execution still requires exact-head CI.
- `tests/test_ocr.py`, `tests/test_ocr_services.py`, `tests/test_processes.py` —
  partial AR-08/09/11 and SC-06: local per-page OCR even with partial text,
  verified isolated selection geometry, runtime/profile/rule/revision cache,
  owned-process limits/uncertain cleanup, immutable evidence/restart reuse,
  queue launch and no automatic approval. `scripts/ocr_smoke.py` is the generated
  text-layer and image-only native container check; it is not musical accuracy/manual acceptance.
  Compound proposals, region evidence UI, full OCR acceptance and WP-56 remain open.

- `tests/test_content_integrity.py` — OP-08: read-only, bounded SQLite/history
  integrity report; missing source-page mappings fail without repair, stale confirmed
  history remains valid, and machine-readable output excludes private values.

- `tests/test_content_shared_page_policy.py`: EX-11/12/13 explicit extracted-region,
  page-once and page-repeat consequences, signed policy mismatch rejection, retained
  occurrence receipts and denial of whole-page expansion from partial confirmation.

- `test_full_booklet_publication.py`: AR-25 / EX-11/12/13 — complete 125-edition
  signed selection, protected confirmation/occurrence pins, actual POSIX durable
  worker publication, historical replay after revision and unchanged unconfirmed
  byte-identical BASE. Explicit repeated shared pages are intentional here;
  instrument-specific region/layout identity is covered separately by
  `test_full_instrumental_booklet.py`. Exact PR #91 CI passed, not NAS acceptance.

- `test_interrupted_content_backfill.py`: AR-20 / OP-08 — committed additive
  document mapping batches survive interruption, resume idempotently, and retain
  deterministic receipts and source identities. Synthetic SQLite evidence.

- `test_content_preflight_blocking.py`: AR-21 / EX-13 — isolated-parser rejection
  blocks content authorization without deleting visual confirmation history or
  creating a generation snapshot. Synthetic deterministic fault injection.

- `test_mixed_project_content_inputs.py`: AR-20 / AR-21 / EX-13 — shared signed
  authorization with disjoint whole-file/content cell pins, personal explicit
  edition precedence, ordered historical rendering after logical-page edits,
  and no music-position omission. Synthetic evidence integrated through #88.

- `test_mass_content_sequences.py`: CAT-05 / AR-20 / AR-21 — independently
  inspected parent/movement editions, explicit shared continuations across
  sources, repeated-title identities, ordered vector rendering and historical
  sequence parity. Synthetic acceptance integrated through #87.

- `tests/test_full_instrumental_booklet.py`: AR-20/21/25, CAT-05/06 — all 125
  independent works in two explicitly reviewed instrumental region sequences,
  differing locations, continuations and protected historical pins. Synthetic only.

- `browser/test_project_content.py` verifies shared matrix/excerpt content selection,
  original-context visibility, signed authorization and idempotent schema-3 pins
  (AR-20/21, EX-13, OP-08). Browser execution is an exact CI gate, not a local claim.

- Shared project content presentation: `tests/test_project_content_preflight.py`
  verifies matrix/preflight agreement, safe original-context links and per-session
  physical verification caching; `tests/test_project_content_publication.py`
  exercises the real POSIX FULL worker with historical content pins (AR-20/21,
  EX-13, OP-08). Local POSIX acceptance is unavailable on Windows; exact CI is required.

- `tests/test_project_content_preflight.py`: AR-20/21, EX-13, OP-08 — opt-in
  signed shared-resolver capture, idempotent protected project content pins,
  changed-revision rejection and historical snapshot readability. Production
  matrix/UI activation and end-to-end worker/browser acceptance landed in #84/85.

- `test_project_content_pins.py`: EX-13, AR-20/21 — historical schema-3 personal
  content rendering preserves pinned orientation, title and order, explicit
  acknowledged missing placeholders and reserve slots. Product authorization and
  worker activation are covered by the integrated #82–85 follow-ups.

- `test_project_content_pins.py`: AR-20/21, EX-13, OP-08 — additive schema-3
  project cell identity, historical content-revision retention, exact part and
  arrangement validation, payload tampering rejection and SQLite file-pin guards.
  Shared project authorization and generation are covered by #82–85.

- `test_project_content_contract.py`: AR-20, EX-13 legacy shared project resolver
  parity through exact ordered input adaptation, unavailable outcomes and retained
  pins. Does not claim activation of new content project snapshots or generation.

- `test_compound_region_acceptance.py`: AR-20/21/25, CAT-05 instrument-specific
  four-card coordinates and ordered vector rendering, explicit confirmation,
  affected-only invalidation and retained historical inputs. Synthetic only;
  physical acceptance remains separate; project activation is covered by #84/85.

- `test_compound_publication_command.py`: AR-26 administrative neutral COPY
  entry point, exact version/title forwarding and sanitized failures. No musical
  confirmation or native Windows writable acceptance is implied.

- `test_compound_publication_contract.py` and `test_compound_publication.py`:
  AR-26 neutral document naming, one byte-identical unapproved BASE, reuse without
  historical renaming and unchanged RAW. Actual POSIX worker acceptance is a CI
  gate; the Windows naming contract alone does not certify native writes.

- `browser/test_catalog_correction.py`: CAT-05/06 — real-browser explicit
  replacement, stale rejection, withdrawal and retained receipts without export
  creation. Browser execution passed the exact integrated #73 CI gate.

- `tests/test_catalog_correction_views.py`: CAT-05/06 — authenticated, CSRF-safe
  explicit correction, read-only GET, duplicate/stale rejection and discoverable
  retained history. Real-browser correction acceptance remains pending.

- `tests/test_catalog_corrections.py`: CAT-05/06 — explicit actor/reason-bound
  withdrawal, atomic replacement rollback, retained provenance and identities,
  current containment traversal, active-position bulk-insert guards and
  alternative-title history. Catalog correction UI acceptance remains open.

- `tests/test_compound_content_acceptance.py`: AR-21/25, CAT-05/06 — 125
  independent repeated-title work identities, partial explicit confirmation,
  shared page occurrences and differing instrumental sequence/orientation with
  historical capture/load parity. Full region segmentation and physical booklet
  acceptance remain open.

- `browser/test_content_preference.py`: explicit scoped preference set/clear,
  stale-revision rejection and retained history without export creation; real
  browser execution is pending exact CI, not claimed as a local pass.

- `tests/test_content_preference_views.py`: exact arrangement/part content
  preference editing requires login, CSRF and explicit revision-fenced POST;
  stale submissions and changed content are rejected, clearing retains history.
  WP-54/55 product project activation remains open.

- `test_content_preferences.py`: exact-part legacy/content preference persistence,
  protected change history, explicit priority and unavailable-choice fail-closed
  behavior (AR-21, CAT-05). Full project content-input activation remains pending.

- `test_content_export_views.py`: AR-20/21, EX-13 — authenticated/CSRF-protected
  content selection, explicit generation authorization, idempotency and stale
  rejection. Django client evidence only; real browser acceptance remains open.

- `tests/test_content_export.py`: AR-20/21, EX-13 — signed service authorization
  binds content selection, actor and variant; idempotent immutable content pins;
  historical ordered rendering after new-use invalidation.
- `tests/test_content_export_publication.py`: AR-21/26, EX-13, OP-08 — synthetic
  POSIX worker publication of partial confirmed content without whole-file
  approval, exact source preservation and artifact lineage (not local Windows
  writable or physical NAS acceptance).

- `tests/test_content_inputs.py`: AR-20/21, EX-13 and OP-08 versioned exact
  content pins, historical reads after logical revision changes, tamper rejection
  and additive SQLite snapshot/file protection. Product generation remains open.

- `tests/test_content_rendering.py` exercises verified content-to-derivative inputs,
  repeated occurrences, legacy whole-document compatibility and fail-closed
  concurrent revision changes (AR-20/21/26). Product authorization and immutable
  generation snapshot integration remain open.

- `tests/test_pdf_logical.py`: AR-20/AR-26 explicit vector region derivatives,
  physical points, CropBox offsets, rotation/UserUnit, repeated ordered references,
  native A3 preservation and fail-closed annotations. Product authorization and
  generation integration remain separate pending acceptance.

WP-54/55 incremental evidence (packages still in progress):
`tests/test_content_geometry_models.py` exercises immutable region/logical
revisions, canonical bounds, retained pins and stale append rejection.
`tests/test_content_confirmation.py` exercises explicit visual attestation,
ordered repeated occurrences, changed-revision exclusion and corrupt input denial.
`tests/test_content_contract.py` exercises the legacy whole-file adapter without
rewriting IDs or approval, including processed-artifact and preference behavior.
`tests/test_content_history_backfill.py` checks resumable document identity
backfill and schema rollback/rebuild. `tests/test_content_isolated_restore.py`
checks an isolated synthetic SQLite backup's integrity, source identity,
metadata provenance and history guards. This is not complete installation restore
or physical crash/power-loss acceptance.
`tests/test_collections.py` checks 125 independent repeated-title memberships,
original song numbers, inheritance/local provenance, immutable effective snapshots,
Deutsche Messe movement identities, alternative titles and cycle rejection.
Product resolver/export and multi-instrument compound publication acceptance
remain open; these persistence tests do not establish those outcomes.

GR-16, AR-20, OP-08: `tests/test_source_pages.py` checks immutable exact-version
page references and geometry fingerprints. `tests/test_source_page_backfill.py`
exercises additive migration with partially populated rows, schema rollback and
idempotent rebuild of derived page identities while retaining legacy metadata.
`tests/test_pdf_source_geometry.py` and `tests/test_indexing.py` exercise opt-in
original CropBox retention through isolated inspection and new archive validation.

DEC-15 explicit CLEAN reconstruction: `tests/test_clean_restoration.py` exercises
exact recovery from RAW and historical CLEAN, conflicting targets, changed
inputs, and real worker process termination after publication and acknowledgement.
Loss of publication proof requires review and preserves the target.

DEC-15 processing scratch: `tests/test_pdf.py` injects a same-size change into
the private input copy and verifies that processing stops before parser launch.
`tests/test_pdf_recovery.py` checks removal of owned abandoned scratch and warns
while preserving unknown entries. Worker parser scratch is separate from
publication staging and its recovery proof.

DEC-15 acknowledged CLEAN detection: `tests/test_indexing.py` removes or alters
a synthetic acknowledged copy, repeats indexing and checks that the unavailable
state is recorded while the path and applied operation remain reserved. It then
restores exact bytes at that path and verifies revalidation against the receipt.

GR-01/02, AR-01/02/09, OP-02/03/07:
`tests/test_publication_contract.py` checks platform-independent publication
policy rejects collisions, unsafe staging and read-only mutation before backend
effects, and requires retained identity before durable recovery acknowledgement.
Backend proof dispatch follows byte verification and precedes PDF inspection,
entry verification and durability; actual POSIX proof logic is exercised with
injected metadata for mismatched identities, unsafe types and link counts.
`tests/test_job_lifecycle.py` injects post-mutation publication failure into the
actual worker: persisted intent stays PENDING, acknowledgement/release remain
unreachable, proof is retained and uncertain work is not blindly retried.
These contracts supplement, not replace, physical publication/race tests and do
not establish a native Windows writable backend.

GR-01/02, AR-02/09, OP-03/07: `tests/test_stage_ownership.py` pins the exact POSIX
effective-UID comparison and archive/export cleanup dispatch before discard,
including owner and metadata failures. Mock consumer metadata has no POSIX UID;
this proves encapsulation, not native Windows ownership enforcement.

GR-01, OP-07: `tests/test_windows_security.py` checks current-process TOKEN_QUERY
access, non-inheritable handle cleanup, bounded token buffers, sanitized failures,
private SID representation and rejection of administrative/dangerous privilege
evidence. Native smoke is Windows-only. RAW isolation/publication remain false
even for acceptable token evidence; no ACL or process-role certification is implied.

GR-01, OP-07: `tests/test_windows_root_security.py` covers pinned-handle descriptor
queries, allocation release, bounded SID/ACL evidence, absent/null/empty DACLs,
private owner representation and fail-closed missing READ_CONTROL. Native synthetic
acceptance does not modify ACLs. Snapshot evidence always leaves RAW isolation and
publication uncertified; effective access and durable enforcement remain untested.
The source-reader suite also checks optional security-pin rights, strict boolean
selection, unchanged read-only stream access and initial pin cleanup. Native root
descriptor acceptance uses the public optional mode, not private handle replacement.

GR-01, OP-07: `tests/test_windows_access_security.py` checks pinned-root AccessCheck
evidence, query-only duplicate token access, bounded privilege buffers, mutation
masks including delete-child, owner comparison and deterministic resource cleanup.
Native acceptance queries only a synthetic directory. Root ACL snapshots do not
cover descendants, parent-entry deletion or all process roles; capabilities stay
uncertified even when effective root mutation rights are absent.
Additional source/access tests cover context-scoped relative entries and the retained
initial-parent pin, precise file/directory mutation masks, default-mode refusal,
drive-root refusal, junction/hardlink rejection and query-failure cleanup. This is
single-entry snapshot coverage, not recursive ACL enforcement or process-role proof.

GR-01, OP-02/07: `tests/test_windows_raw_preflight.py` covers bounded recursive
evidence, private aggregate reports, identity/owner/token/mutation rejections and
incomplete traversal after cancellation, limits, query failures or inventory changes.
Native nested synthetic traversal does not provision ACLs or certify isolation;
all certification flags remain false, including for completed clean mock evidence.

GR-16, AR-20/21: `tests/test_page_geometry.py` covers pure immutable canonical
rectangle geometry, source-geometry fingerprints, all four rotations, offset crops,
UserUnit conversion, display-transform round trips and invalid bounds. This is
preparatory geometry evidence only, not source revision identity, visual approval,
legacy migration, resolver integration or completed WP-54 acceptance.

`tests/test_pdf_source_geometry.py` additionally proves opt-in original/effective
CropBox retention, geometry-fingerprint distinction for equal effective crops,
strict legacy-metadata rejection and unchanged legacy inspection serialization/IPC.
These contracts do not bind source versions or activate content approval.

## DEC-15 revised acceptance obligations (not implemented evidence)

GR-01/02, AR-01/02, OP-02/03/05/07/08 retain existing source identity, hash,
no-clobber, uncertainty/lifecycle, backup and platform tests. POSIX directory-flush
tests remain implementation regression safeguards; immediate permanence of every
parent creation/disposable deletion is no longer universal product acceptance.
Add synthetic success/failure RAW-unchanged and OS-denial tests for every role with
reader handles closed; independent verified processing-copy/no-RAW-hardlink tests;
mutation/interrupted staging and publication/DB-window tests; acknowledged missing,
partial/corrupt reference detection, reconstruction with exact surviving inputs,
historical last-copy preservation and review-required conflicts; scratch quota,
abandoned cleanup/active-workspace/uncertain-proof protection and warning behavior;
Windows/Linux functional parity. Existing process-kill evidence is application-
crash recovery only. Approved/non-reproducible artifacts and authoritative DB/history
retain backup/restore obligations. These are remaining coverage targets, not a claim
that the revised contract, native writes or production RAW isolation is verified.

## Native read-only Windows source boundary

GR-01/02, AR-01/02/09, OP-02/03/07: `tests/test_source_reader.py` exercises actual
source traversal/hash/reread metadata on Windows and Linux. Windows cases use
real handles, hardlinks and reparses: unsafe leaves/parents and namespace aliases
are rejected; streams reject writes and conflicting opens/renames; ancestors are
pinned; a replaced child cannot redirect later reads; directory mutation aborts
inventory; root reentry and failed initialization cannot leak/lossily replace
owned handles. A known 100-ns timestamp and real hardlink identity provide
independent metadata oracles. Missing roots/writable backends cause no writes.
Additional real junction cases verify reparse leaves/ancestors and replaced-child
redirection without requiring symlink creation privilege; symlink cases remain.
The adapter is explicitly local NTFS/read-only. These tests do not prove global
RAW ACL denial, native publication/recovery, network shares or desktop packaging.
Existing actual POSIX indexing/publication/generation/backup suites remain gates.
The [controlled Windows verification](../docs/windows-verification.md) records
the 191 native source/security results, historical platform skips, and Unicode,
long-path and handles-closed synthetic probes. Independent OS RAW denial and
native writes remain open. The [repository review](../docs/repository-review.md)
records separate historical-export coverage gaps for EX-06 and EX-13.

## Shared managed-runtime proof

OP-07, GR-13, OP-02/03: `tests/test_portable_runtime.py` executes the synthetic
tool in a fresh process with a 60-second timeout and a foreign working directory.
It proves that inherited NAS/data/root/bind/diagnostics/print settings cannot
redirect the fixture into a protected sentinel installation. The tool exercises
actual Django migrations, single-instance exclusion, HTTP login/auth/CSRF,
worker ownership/shutdown/lock release and SQLite migration/user/lease data
parity after isolated restore (integrity and foreign-key checks included).
It emits only bounded fixed evidence. Existing production storage, publication,
worker recovery and backup/restore tests remain distinct; no native Windows
archive, installed desktop or physical acceptance is inferred.

## Portable filesystem consumers

`tests/test_backup_inventory_contract.py` exercises bounded traversal,
exclusions, directory replacement/mutation and unsafe metadata on both platforms.
`tests/test_marker_files.py` covers POSIX STATUS creation/known replacement,
foreign-content preservation and uncertain replacement errors without false
no-effect classification. `tests/test_root_directories.py` covers actual backend
identity, private-directory permissions, read-only denial and link rejection.
Existing indexing, publication, download and backup/restore suites remain gates.
The relative-path regression in `tests/test_settings.py` checks startup-pinned
local roots, database, secret and logs after a working-directory change.
These tests do not establish a native Windows writable backend or NAS acceptance.

## Portable runtime path initialization

`tests/test_settings.py` exercises nested/aliasing archive roots, database/secret/
log collisions, hardlinked runtime files and linked-root rejection before secret
or directory creation, fixed metadata errors and Windows namespace aliases.
With `tests/test_validate_config.py`, 53 targeted Windows
checks passed using real synthetic links under approved native access.
These are initialization checks, not evidence of native Windows publication,
desktop packaging or physical NAS safety acceptance.

## Revision-3 acceptance delta

The complete source-alias and reference-scenario matrix is
[REQUIREMENTS_CROSSWALK.md](../docs/REQUIREMENTS_CROSSWALK.md).
It maps all EXT-01–18, FUT-01–07 and REF-01–36 to canonical requirements,
WPs, explicit measurable oracles and bounded existing evidence.
Historical results below remain evidence for their original simple workflows.
New collection, source-region, segmentation, geometry, migration and duplex
criteria are planned unless individually verified. Similar test names do not
establish that coverage. Deferred criteria gate their later capability only.

Keep the existing PDF, archive, resolver, snapshot, project and export regression
suites. Extend them with multi-page/multi-work/multi-region fixtures and the
independent numerical/rendered oracles specified in the crosswalk. Validate
source/CLEAN hashes, stable identities, confirmation invalidation, old-schema
replay and isolated restore. Synthetic CI is distinct from private realistic
OCR quality, native Windows storage, packaged desktop and physical NAS/printer
acceptance. The current software baseline is verified Main CI 45640472935 at
`ca8647cfb04d26e3d61048e22e8885e6b5c460bb`.

Shared-runtime portability: `tests/test_pdf.py::test_vector_text_and_image_only_scan_are_distinct`
exercises the actual isolated PDF worker from a foreign working directory;
`tests/test_release.py::test_web_requires_initialized_database` verifies migration
checks select the installed entry point regardless of launcher directory.

Portable inventory boundary: `tests/test_inventory_contract.py` exercises
directory/file classification, fingerprints, limits, repeated identity and
changed-directory rejection without OS handles. `tests/test_inventory.py`
retains actual POSIX link/hash tests and checks mutation during enumeration.
The shared staging writer retains the archive copy and generated publication
suites. Direct POSIX regressions in `tests/test_archive_files.py` cover bounded
input, producer failure cleanup and no-clobber identity preservation.

## Development governance: deterministic CI waiting

DEC-08/DEC-11, GR-14, AGENTS.md, docs/PROCESS.md, docs/standard-checks.md:
`tests/test_wait_for_ci.py` verifies the `scripts/wait_for_ci.py` contract with a
mocked GitHub transport and a deterministic clock — exact-SHA binding, pending
polling at the bounded intervals, missing/required-check mismatch, foreign-SHA
and PR-head mismatch, failed and cancelled results, timeout, Retry-After
rate-limit waiting within and beyond the budget, unavailable after bounded
transient retries, run-mode 404 discovery, and CLI defaults. No real GitHub
workflow is triggered. Governance consolidation (AGENTS.md pointer, PROCESS.md,
standard-checks.md) keeps all review/approval/merge/release gates unchanged.

P0 hardening: `tests/test_ci_waiter_regressions.py` reproduces default/explicit
required-check bypass, missing/malformed SHA and aggregate-run false greens
(11 failures against the baseline). It verifies full required jobs in both modes,
the exact-diff cached docs-only exception with successful classification,
malformed/incomplete/ambiguous evidence, and individual run-job conclusions.
Combined targeted suite: 78 passed locally, including capped initial delay and
single transient-backoff regressions. Synthetic fixtures only; no product
functionality or CI/review/authorization gate changed. Final delivery CI is
reported on the PR; merge requires separate owner authorization.

## Current-feature Synology test acceptance — software verified

CI `45403811456` at `68f0fcf74c81f599a22bf46e1f8dc80de670c882` passed 956 Linux
tests/26 existing browsers and the actual NAS-profile Compose/TLS browser stack:

- OP-01/03/06, UI-01–03, GR-13/14: hardened web/worker/gateway, interactive setup,
  login/secure cookies/CSRF/host/HTTPS, local CSS/HTMX/PDF.js, disabled capabilities
  and direct-route denial, digest packaging, dependency/image/secret scans and SBOM.
- GR-01–06, AR-01–14: original demo indexing, independent STATUS, actual rendering
  of every PDF page, explicit inspection/correction/approval, real immutable CLEAN
  publication, RAW host/mount negatives, unchanged source bytes and isolated binds.
- PR-01–07, AS-01–08, EX-01/02/04/07–10, GR-07–12/15: participants/ensemble/matrix
  choice and reload, reserves/missing acknowledgment, shared personal reading and
  regular A4/A3 print PDFs, excerpts/contents, authenticated downloads, stale/targeted
  generation, immutable snapshots and exact source pins, retained prior artifacts.
- OP-02/05: actual worker process death after publication, automatic recovery,
  cancellation/partial failure without exposed complete batch, singleton/maintenance
  exclusion, restart/database/file persistence and existing full backup/restore smoke.

Drivers: `scripts/synology_stack_smoke.py`, `browser/synology_stack.cjs`,
`tests/synology_scenario.py`, `tests/test_synology_distribution.py`,
`tests/test_feature_availability.py`, `tests/test_review_ui.py` and
`tests/test_review_publication.py`. NAS hardware acceptance remains unverified.
Publication requires separate exact-source candidate and published-digest checks.

Publication software gate verified: original tag-source checks and image export
`45415635235`, complete published-digest stack and immutable candidate recovery
`45434860531`. PR #52 head/main `45421346339` / `45424991627` also passed the
release bash syntax regression. All seven distributed assets/hash metadata and
six bundle files checked against exact original source; the released Compose
pins the real GHCR digest and equals repository source. See docs/RELEASES.md for
exact source/digest/bundle hash and signed evidence. No physical NAS claim.

## WP-39 export library (verification in progress)

- EX-14: `tests/test_replacement_sheets.py` exercises actual planner manifests,
  page parity, independent duplex sheets, occupied slots and rotation. The
  worker-based regression in `tests/test_marchbook_print.py` checks authenticated
  replacement, CSRF, foreign participants, unavailable inputs and existing downloads.
  MA-015 retains separate manual acceptance.

- EX-10/GR-15/AR-17: `test_export_library.py` verifies specific per-person part/edition/
  list/selection/catalog stale reasons, unaffected outputs, preserved historical bytes,
  actual file/input corruption distinctions, read-only classification and targeted scope.
- EX-03/09/OP-03: generated archive reading order/project-free exact pins/variant binding,
  fresh targeted print authorization, auth/CSRF/filter/project/download/ZIP isolation;
  existing direct archive download tests remain required.
- OP-02/EX-10: real Linux `test_export_library_publication.py` targeted one-person and
  archive reading publication/crash/replay preserve prior artifacts; browser library/
  targeted preflight/ZIP/archive download and hardened container acceptance required.

## WP-38b print renderer (verification in progress)

- EX-07/PT-01/02/GR-11/12: `test_print_pdf.py` exercises actual isolated 1-40-page
  layouts, exact A3/A4 media, both left/right vector visual fixtures, rotation/UserUnit,
  native A3/landscape/custom/crop, origins/generated boundaries and invalid inputs.
- GR-15/EX-09/OP-03: `test_print_authorization.py` checks exact copied source pins,
  separate snapshots, auth/CSRF/source-state/token/replay and project-free archive pins.
- OP-02/EX-10: `test_print_publication.py` executes real Linux full/excerpt/contents/
  archive no-clobber print effects with process death/restart/cancellation and retained
  reading bytes. `browser/test_print_exports.py` exercises actual local PDF.js and
  print download; hardened container smoke generates/verifies all print kinds.

## WP-38a regular print plan (verification in progress)

- GR-11/PT-01/02/EX-07: `test_print_layout.py` checks 1-6 and >6 arbitrary A4 runs,
  odd remainder, native A3, landscape/custom/crop, rotations/units/origins, media
  and transformed left/right corners; no cross-piece/position/document pairing.
- GR-12/15/OP-02: generated/reserve/missing boundaries, deterministic frozen input,
  explicit modes, invalid geometry/identity/options and bounded 1,000-page output.
  Pure planning has no original-file mutation, publication or printer interface.

## WP-37c project selections (verification in progress)

- EX-02/04/06, GR-07–10/12/15: `test_project_exports.py` covers exact one/multi-person
  excerpts, explicit editions/different parts, replacement at slot, original historical
  pins after removals/default changes, contents-only/reserves/missing and no list mutations.
- UI-01/03, OP-03, EX-08/09: same suite covers login/CSRF/stale/forged reports,
  foreign historical selections, incompatible/unconfirmed/corrupt inputs and missing ack.
- OP-02/GR-15: `test_excerpt_publication.py` runs real Linux excerpt/contents/historical
  no-clobber publication and crash recovery while preserving previous output bytes.
- `browser/test_project_exports.py` exercises actual current/historical/contents PDF
  downloads; `scripts/publication_smoke.py` verifies all kinds in hardened non-root,
  network-disabled containers. Windows physical skips must pass in Linux CI.
- `test_contents_download.py` verifies the participant-free applied receipt and
  authenticated download; `test_export_persistence.py` independently reopens SQLite
  contents and exact historical pins. Composition tests reject music inputs in
  contents-only mode and preserve German project metadata/reserve labels.

## WP-37b personal reading generation (verification in progress)

- EX-01/GR-07–10/EX-05/07/09: `test_personal_generation.py` checks pinned composition
  after project edits, exact distinct parts/editions with common contents/reserves,
  acknowledged placeholders and aggregate input bound; existing PDF composition/core
  tests cover original geometry, content streams, A3, rotation and active content.
- EX-09/GR-15/OP-02/03: `test_generation_downloads.py` checks exact applied receipt,
  immutable artifact trigger, safe names, login/GET-only, complete-state gating and
  missing/corrupt output denial. Snapshot authorization/persistence suites remain.
- OP-02/GR-15: `test_generation_publication.py` performs real Linux files/independent
  processes for stage/link/ack/completion deaths, restart, replay, multi-person failure,
  cancellation, missing/corrupt/foreign equal-hash stage evidence and private cleanup.
- UI-01/03/EX-01: `browser/test_personal_generation.py` and local-only Playwright
  exercise real preflight acknowledgement, worker and verified browser PDF download.
  Windows skips this physical route; Linux CI must pass it before integration.
- `scripts/publication_smoke.py` exercises actual hardened non-root network-disabled
  container generation/publication of two personal PDFs, hashes and ownership.

## Developer workflow / CI maintenance

- OP-03/GR-13/UI-01: `tests/test_dev_workflow.py` checks loopback local-only
  dedicated capability login, NAS/remote/forged rejection, restart account identity,
  manual authentication suite retained and diagnostic secret redaction.
- `tests/test_dev_server.py` exercises real startup/static/auto-login sessions,
  kill yes/no, Ctrl+C cleanup, repeated start/stop, stale state and unrelated port
  listener preservation. No process termination based on PID files/ports.
- OP-06: `tests/test_ci_workflow.py` and `ci_changes` tests preserve check names,
  full code/mixed/security/config verification, PR-only cancellation, main/reusable
  full scope; actionlint validates actual workflow. No NAS/production testing.

## WP-37a

- EX-05/GR-12/EX-07: `test_contents_reserve_placeholder_unicode_no_music_overlay`,
  `test_original_rotation_crop_userunit_and_vectors_preserved` compare exact music
  streams and native geometry, German contents/reserve/placeholder and Unicode.
- Optional cover/common contents pagination, independent excerpt pages/no pairing,
  unsupported glyph rejection, literal markup, generated dimensions/page limits
  in `tests/test_pdf_composition.py`; existing PDF security/annotation suite retained.
- Pure isolated builder only; no generation/download browser route or NAS acceptance.

## WP-36b

- GR-15/EX-09: `test_authorization_atomically_pins_and_enqueues`,
  `test_missing_ack_is_snapshot_bound_no_silent_skip`, `test_stale_token_and_full_subset_rejected`:
  exact report/acknowledgement and relational input pins, no stale/bypassed enqueue.
- Immutable project-edit survival, pinned withdrawal/deletion protection, raw SQL
  update guards, corrupt-file worker rejection, transaction rollback and forged
  payload cases in `tests/test_generation_snapshots.py`.
- `test_edit_between_verification_and_enqueue_rejected` checks the atomic second
  dependency read; `test_concurrent_authorization_replay_creates_one_job` uses
  independent file-backed SQLite connections and requires one shared run/job.
- `test_authorization_survives_independent_process_reopen` retains queued exact
  inputs despite later project edits. Worker-without-renderer and queued cancellation
  tests retain history and never imply successful output.
- Browser authorization rejects absent missing decisions, accepts exact reviewed
  report and replays without duplicate jobs. Existing preflight browser remains required.
- Artifact generation/publication/recovery is not implemented by WP-36b.

## WP-36a

- GR-09/EX-08: `test_report_identical_to_matrix_missing_ambiguous_and_reserve`,
  `test_missing_ack_requires_each_cell_and_no_generation_job`,
  `test_stale_selection_and_actor_tokens_rejected`: shared resolver parity,
  no unacknowledged missing selection, no inspection-to-generation bypass.
- EX-08/OP-03: corruption, parser failure, known unavailable input, pending
  conflicting candidate, auth/CSRF/subset/no-mutation cases in `test_preflight.py`.
- EX-08/EX-07: `test_layout_inspection_flags_native_a3_rotation_and_custom`;
  serial per-file inspection and report budgets are explicitly tested.
- `browser/test_preflight.py::test_preflight_browser` exercises German missing
  acknowledgements and blocking ambiguous/corrupted inputs with actual browser.
- Durable authorization and immutable generation snapshots are not yet implemented.

## WP-33d

- AS-02/UI-03: `test_filters_preserve_shared_list_and_absolute_numbers` covers
  name/participant/instrument and personal deviation selection without mutations;
  invalid filter parameters are rejected.
- AS-04/UI-03: `test_htmx_navigation_and_edits_retain_filters` covers bounded panel
  response and persisted filter state after revision-guarded default editing.
- AS-02/UI-03: `test_synthetic_100_by_50_bounded_render_queries` measures full HTML,
  SQL/time/size and enforces no per-cell SQL growth with identical source inputs.
- `browser/test_matrix_performance.py::test_large_matrix_browser` covers the 100 × 50
  paged project, last window, sticky header/column, exact filters, shared numbering
  and no-JavaScript reload. Existing cell/batch/stale-revision browsers remain required.
- No NAS performance or heterogeneous large-archive acceptance is implied.

This incremental register records WP-15 tests, not completion of future packages.
All fixtures are deterministic synthetic data. Physical tests require Linux;
Windows skips are not substitutes for their CI evidence.

| Requirement | WP-15 verification |
| --- | --- |
| GR-01, GR-02, AR-01, AR-02, AR-03 | `test_complete_new_import_verifies_copies_and_raw_is_identical`: independent byte-identical CLEAN copy, source hash/page metadata, no RAW markers and exact RAW inventory before/after |
| AR-04, OP-02 | Selection/payload tests; complete-import STATUS/progress assertions; actual process-death inventory/copy/STATUS recovery |
| AR-05, GR-06 | Changed/missing/corrupt history test; repeated hash idempotence and same-size/mtime change detection; failed traversal never infers missing |
| AR-06, GR-03, GR-04, AR-08 | Unknown pending CLEAN import with WP-19 evidence; no assignment, confirmation or usable files |
| AR-14, GR-05 | Separate folder partial-failure, source presence, validation, candidates, review and publication assertions; STATUS counts are not approval |
| OP-03 | Symlink/unknown STATUS conflict preservation, canonical selection and payload denial; existing WP-14 descriptor/fence and recovery suites remain required |

OCR, human review UI, NAS permissions/load and full integrity UI remain separately
scoped work packages; this register does not claim those gates were exercised.

## WP-16

- AR-04/UI-03: `tests/test_index_ui.py` verifies authenticated POST/CSRF selected/all
  queueing, bounded folder/review lists, worker/error visibility and exact JSON
  receipt/byte verification. Text-marker-only state cannot imply success.
- `browser/test_indexing.py` exercises real browser full/selected enqueue and
  cancellation; Linux continues through the real worker, verified STATUS and
  pending preview queue, with identical RAW and no inspection/usable assignment.

## WP-20a

- GR-03/04/05, AR-12/13/14: `tests/test_review_ui.py` covers read-only GET/preview,
  explicit version/proposal/hash/revision inspection, controlled combined parts,
  incompatible/inactive selection, personal attestation, rejection/new revision,
  corrupt bytes, failed publication and auth/CSRF. Metadata tests do not claim
  physical publication; existing WP-14 crash/recovery tests remain required.
- `browser/test_review.py` exercises actual PDF.js alongside candidate evidence,
  persistent correction/inspection and no preview auto-approval. Linux continues
  through real canonical queue/worker publication, confirmed combined assignments
  and unchanged RAW; existing WP-14 recovery protects the same publication path.

## WP-20b

- AR-13/GR-04: `tests/test_batch_review.py` verifies personal inspection, signed
  hash/version/proposal/revision/source state, stale/foreign/uninspected/changed
  selection rejection, POST/CSRF and entire-batch transaction rollback.
- `browser/test_batch_review.py` exercises real previous/next navigation, actual
  PDF inspection, persistent two-file selection and Linux durable batch publication
  with distinct no-clobber canonical destinations. Preview remains read-only.

## WP-21

- AR-15: `tests/test_library.py` verifies Unicode/casefold title and active alias
  interior matches, controlled arrangement/instrument/part/review/completeness
  filters, invalid filter/auth rejection, duplicate identities and pagination.
- AR-16/GR-05: independent required/optional/unknown expectation and confirmed/
  pending/missing material assertions; confirmed/withdrawn/missing/corrupt versions
  never become interchangeable, unreviewed candidates never usable; current manual
  correction takes precedence over historical recognition suggestions.
- `browser/test_library.py` exercises local-only live substring search, confirmed
  hash-verified edition, unknown completeness, independent expectation-template
  application and persisted incomplete/missing-part overview. No preferred edition,
  OCR, project generation or real NAS acceptance is claimed.

## OCR runtime readiness (AR-08–11, SC-06)

- `tests/test_ocr_runtime.py` distinguishes unavailable runtime prerequisites,
  verifies authenticated submissions are guarded, exercises worker failure
  receipts and checks that legacy job history is preserved.
- `tests/test_index_ocr.py` covers loss of OCR support after index authorization
  without losing verified publication. `browser/test_review.py` checks both
  unavailable OCR controls and available synthetic selection. MA-021 retains
  pending manual workflow acceptance.

## WP-47a/WP-47b (private NAS acceptance separate)

- OP-05: `tests/test_backup.py` uses migrated independent synthetic installations,
  actual worker copy/combined approval, rollback-journal/WAL Backup API, physical
  CLEAN/PROCESSED/STATUS/config/secret/DATA and protected assignment restoration.
  Service locks, competing writers, missing/corrupt/extra/manifest-only bundles,
  symlinks, live-root overlap, bounds and independent RAW mismatch are negative gates.
- `scripts/publication_smoke.py` extends the actual hardened non-root/no-network
  image test with full bundle capture, isolated physical restore and reopened
  confirmed ORM assignments/verified PDF bytes. CLI tests cover actual commands
  and sanitized failures. Full Linux CI `45009366615` on `66926f9` passed (558
  tests, nine browsers and complete image/restore/security checks). Windows
  fail-closed skips are not NAS acceptance; no private installation data used.
- WP-47b coverage also generates a real reading PDF, checks its restored bytes
  and rejects missing or changed recorded files when exports are selected.
  MA-046 covers operator recovery and retention acceptance.

## WP-23a (merged, software verified)

- AR-17/AS-05: `tests/test_editions.py` covers exact compatible arrangement/part,
  multiple versions, ambiguity/sole/preferred/explicit provenance, preference reset,
  transposition/clef incompatibility, pending/withdrawn/corrupt/inactive rejection,
  hash-check state race, stale revision and protected append-only old references.
- `tests/test_edition_persistence.py`: migrated file-SQLite concurrent writers and
  independent interpreter reopen, same UUID/preferences/assignments and DB integrity.
- `browser/test_editions.py`: German preference/reset and explicit pinned-choice
  check across preference change/reload, local assets, unchanged synthetic PDF bytes.
- Full Linux/container/security CI `45027269366` on `9c0ecd2` passed: 572 tests,
  ten browsers; actual image preference creation and restored preference/history
  verification added to the existing non-root, RAW-read-only, network-disabled flow.

## WP-23b (merged, software verified)

- AR-18/EX-03/EX-07: `tests/test_downloads.py` exercises unchanged direct PDFs,
  bounded ZIP member/order/hash, combined A3/A4 document once, no member/project
  dependency, auth/CSRF, duplicate/path/size/actor/stale token rejection, withdrawn/
  pending/corrupt states, staging races, immutable response bytes, scratch no-follow
  and lock/temporary cleanup. Confirmed derivative preview requires own approval.
- `browser/test_downloads.py` verifies actual PDF/ZIP downloads, signed selection
  confirmation, original hashes, combined parts and no external browser requests.
- Actual hardened image PDF/ZIP staging added to `scripts/publication_smoke.py`;
  full CI `45030782487` on `bcc2e5b` passed: 590 Linux tests, eleven browsers and
  complete image/Compose/unchanged downloads/restore/installation/security checks.
  Private NAS/hardware acceptance remains separate; no real installation data used.

## WP-29 (merged, software verified)

- PR-01/05/07: `tests/test_projects.py` validates durable settings/revisions,
  same-title identities, full graph duplication/remapped FKs/guests/reserves,
  source isolation, protected history and archived edit denial; incompatible
  editions/variants, cross-project/scoped identity changes, revalidation bypass,
  cyclic replacements and SQLite uniqueness rejected. UI auth/CSRF/escape/409.
- `tests/test_project_persistence.py`: independently migrated file-SQLite
  competing edits (one success/one conflict), separate interpreter reopen,
  stable reserve/clone/revision identities and actual database integrity.
- `browser/test_projects.py`: real German CRUD/duplicate/archive and stale
  concurrent editor. Updated shell navigation assertions retain unavailable
  scan/settings checks. Actual hardened image project CRUD/clone smoke added.
- Full CI `45034660243` on `8aad238` passed: 601 Linux tests, twelve browsers,
  image/Compose/actual project graph on isolated restored SQLite/security checks.
  No private NAS data or hardware acceptance is implied by software verification.

## WP-30 (merged, software verified)

- GR-07/12, PR-02/03/06: `tests/test_piece_list.py` covers reserve consuming number,
  3→1 renumbering, repeated arrangement independent UUID, fill/replace same slot,
  acknowledgement/revalidation/history, removal retention, complete ID-set checks,
  stale/archived denial, mid-order atomic rollback, no personal list, limits/auth/CSRF.
- `tests/test_piece_list_persistence.py`: competing file-SQLite complete reorder
  requests, one success/one conflict; separate restart checks dense numbering/reserve.
- `browser/test_piece_list.py`: actual drag/drop local contents preview/save/reload,
  live substring library search and reserve fill, repeated arrangement addition.
  Existing hardened image project smoke now exercises insert/move/reserve clone.
- Full CI `45039372553` on `5e6299d` passed: 616 Linux tests, thirteen browsers,
  actual container shared list/backup/restore and vulnerability/secret checks.
  Browser input waits for actual live-search enhancement readiness. No NAS claim.

## WP-31 (merged, software verified)

- CAT-02/PR-04/AS-01: `tests/test_participants.py` validates bounded subset/all/none,
  name/instrument filters, actor/project/revision-bound page selection, guests without
  permanent members, saved defaults unaffected by master edits, explicit revision/name
  refresh and manual defaults, personal overrides/roles/shared list untouched, retained
  deselection/clone identity, invalid/stale/inactive/archived rejection and batch rollback.
- `tests/test_participant_persistence.py`: independently migrated SQLite concurrent
  refresh (one success/one conflict), separate interpreter reopen of saved default,
  member revision and unchanged per-position override, actual DB integrity.
- `browser/test_participants.py`: actual subset/guest selection then private synthetic
  master change between browser phases; no default change before explicit refresh.
  Hardened image smoke includes saved member default and project-local guest.
- Full CI `45043669400` on `da915e6` passed: 630 Linux tests, fourteen browsers,
  actual image saved participant/guest/shared list/restore and security checks.
  No real members/music/NAS data were used; private acceptance is not implied.
- Final PR #32 CI `45045456240` and bounded navigation correction PR #33 CI
  `45047209870` passed. Main CI `45048123486` on merge `53aaced` verified all 630
  Linux tests, fourteen browsers and complete actual container/security gates.

## WP-34 (merged, software verified)

- CAT-04/AS-07: `tests/test_ensemble.py` covers four roles/seven participants,
  same role on distinct exact variants/notation, position-over-project mapping,
  explicit clear, missing/inactive/foreign/duplicate/retarget rejection, role
  protection, unchanged defaults, stale/archive denial and pinned history/clone.
- `tests/test_ensemble_persistence.py`: independent migrated file-SQLite competing
  mapping writes (one saved/one conflict) and separate interpreter integrity/reopen.
- `browser/test_ensemble.py`: German role/mapping/participant editing, incompatible
  variant rejection and explicit reset with persisted independent defaults.
- `scripts/publication_smoke.py`: actual non-root/no-network/read-only RAW container
   role/participant/mapping acceptance added. Full CI `45057377256` on `424defd`
   passed: 646 Linux tests, fifteen browsers and all actual container/security gates.
   Local full regression 565 passed/81 platform skips. No private NAS claim.
- Queue regression prerequisite: immediate enqueue uses the SQLite statement clock
  already used by claims; `test_immediate_enqueue_uses_database_clock_not_future_python_microseconds`
  proves future Python-default skew cannot delay immediate claims. Existing lease/
   cancellation/print-retry assertions retained; local 43 queue/lifecycle tests passed.

## WP-35 (merged, software verified)

- CAT-03/AS-05/06: `tests/test_rules.py` covers global/project/position precedence,
  effective overlay cycles and clear exposing inherited cycle, same-variant explicit
  one-hop replacement, foreign/reserve/stale/duplicate denial, confirmed exact edition
  scope, hash-check race, reset/history/clone and no silent withdrawn pin replacement.
- `tests/test_rule_persistence.py`: migrated global revision singleton and competing
  file-SQLite rule writers, one saved/one conflict; independent reopen/DB integrity.
- `browser/test_rules.py`: authenticated global/position rules and concrete confirmed
  project edition selection and explicit reset; no external browser requests.
- Actual image global/project replacement smoke added. Full CI `45062571782` on
  `22edbd9` passed: 661 Linux tests, sixteen browsers and actual container/security
  gates. Local regression 578 passed/81 platform skips plus final targeted reruns;
  private NAS/hardware acceptance is separate and was not performed.

## WP-32 (merged, software verified)

- GR-09/10, AS-01/05/06/07: `tests/test_resolution.py` exercises saved-default/
  personal/role precedence, position/project/archive/sole/explicit editions, manual
  part 2 when 3 exists, variant-specific role, no fallback on ambiguity/invalid pin/
  corruption/revalidation, explicit one-hop replacement/cycle checks, missing copies,
  source-missing retained versions, immutable provenance, no-query pure selection
  and one verified read per file/session. No view duplicates musical resolution.
- `tests/test_resolution_persistence.py`: independent migrated process/reopen with
  actual synthetic confirmed copy and exact resolver IDs/hash/default provenance.
- Actual hardened container resolver added; existing browser suite retained. No
   matrix, preflight, generation, missing acknowledgement or NAS acceptance claimed.
- Complete CI `45068374035` on `f20655e` passed: 685 Linux tests, sixteen browsers,
  actual container resolver/confirmed-input restore and security checks. Container
  fixture uses exact preferred assignment, not arbitrary catalog row order.

## WP-33a (software verified; integration pending)

- AS-02/AS-08: `tests/test_matrix.py` compares displayed cells with WP-32 results,
  Mathias/Sebi/Riccardo manual override and provenance, selected-only columns,
  shared slot numbering/reserves, auth/POST denial/no mutation/escape, bounded
  pagination, invalid/missing-role/corrupt/substituted labels and per-file read reuse.
- `browser/test_matrix.py`: actual German shared matrix and personal edition,
  reserve without controls, reload, local-only requests and mobile width containment.
- Hardened actual image matrix presentation adapter acceptance added; no direct
  edits, preflight/generation or private NAS acceptance claimed.
- Full CI `45073173161` on `800dd5a` passed: 696 Linux tests, seventeen browsers,
  actual hardened image matrix/restore and security checks. Corrected local full
  regression 615 passed/81 platform skips. No private NAS acceptance inferred.

## WP-33b (software acceptance)

- AS-03/AS-08: `tests/test_matrix_edits.py` exercises exact signed actor-bound
  confirmed part/notation/version, stale/foreign/reserve/expired/corrupt/withdrawn
  and post-hash race rejection, one person's override only, old/new protected audit,
  default keeping existing overrides, no-JS/HTMX POST/auth/CSRF/conflicts and bounds.
- `tests/test_matrix_edit_persistence.py`: actual migrated SQLite concurrent cell
  writes (one success/one conflict), independent reopen/central exact provenance.
- `browser/test_matrix_edits.py`: local HTMX edits/partial refresh, stale second tab,
  saved default keeping manual edition and reload, unchanged reserve/common list.
- `tests/test_htmx_asset.py`: official local asset hash/license/safe config; no CDN.
  Existing reserve test scoped to reserve rows after approved cell editors elsewhere.
- CI `45084352726` on `2b6eec1`: 714 Linux tests, eighteen browsers and full
  hardened image/synthetic exact edit/security checks passed. Local full regression
  631 passed/81 skips before final coverage, covered by targeted 18-test rerun.
  Final PR CI `45085495233` and merged main CI `45086565420` passed; PR #39
  merged as `88ef45a`. No NAS acceptance inferred.

## WP-33c (software acceptance)

- AS-04/AS-08: `tests/test_matrix_batch.py` covers atomic exact same-person
  part/notation multi-edit, complete validation/fencing and audit rollback,
  invalid/foreign/reserve/duplicate/withdrawn/corrupt/stale selections, scope and
  bounds, single/multi reset, historical pins/protection, defaults preserving
  overrides, clone state, missing/revalidation statuses and authenticated CSRF forms.
- `tests/test_matrix_batch_persistence.py`: actual migrated SQLite competing batches
  (one save/one conflict), one-cell reset and independent process reopen.
- `browser/test_matrix_batch.py`: real associated cell forms in HTMX, invalid batch
  no changes, multi-save, stale second tab, single reset/reload, unchanged reserves/list.
  Actual JavaScript-disabled selected-reset submission also checked; 21 focused
  batch/persistence tests and all nineteen browsers passed on final implementation.
  Local full regression 652 passed/81 platform skips before final refinements;
  final 49 matrix/edit/batch/persistence tests and all three matrix browsers passed.
  CI `45090329532` on `04d2ff0` passed: 736 Linux tests, nineteen browsers,
  hardened image/Compose actual synthetic batch/reset and full vulnerability/secret
  checks. Final documentation-head/merged-main gates remain. No NAS acceptance
  or preflight/generation completion inferred.
# Current-feature Synology test distribution

OP-01–06, GR-01–15, UI-01–03: `tests/test_feature_availability.py`,
`tests/test_synology_distribution.py`, `scripts/synology_stack_smoke.py` and
`browser/synology_stack.cjs` extend the existing acceptance. The real NAS-profile
Compose/TLS browser scenario exercises index/manual review/publication, matrix,
missing acknowledgements, reading/print/excerpt/contents and downloads; actual
worker publication crashes/cancellation/failure/pins/RAW/persistence use Linux
containers and isolated synthetic binds. New scenarios are not verified until
the corresponding final-head CI succeeds. Physical DSM acceptance remains separate.
## Intact-page sequence increment (local evidence)

Mixed saved-preview follow-up: `tests/test_mixed_content_preview.py` verifies
historical region/whole-page order, repeats, rotations, the 16-occurrence bound,
foreign-source/fingerprint/bounds rejection before reads and no approval writes.
The synthetic native browser fixture adds a three-page mixed preview without
attestation. Native execution remains pending; mixed authoring is not delivered.

AR-20/21/25, CAT-05/06 and SC-05: `tests/test_whole_page_sequences.py`
exercises bounded intact-page proposals/previews, repeated logical pins,
quarter-turns, stale rollback, publication-health fencing, explicit authoring,
CSRF and absence of segmentation/approval mutations. `browser/test_review.py`
adds `2,1,2` at 180 degrees and a three-page pinned preview; native execution is
pending final integration CI. No manual or physical acceptance is established.
## Manual page classification — partial AR-22 / SC-05 / WP-56

`tests/test_page_classification.py` covers acknowledged manual `UNKNOWN`/`BLANK`/
`CONTENT` notes tied to exact source pages, actors, file revisions and hashes.
Actual SQLite tests exercise append-only model and UPDATE/DELETE trigger guards,
rollback after a late insert failure, strict integer/bool/page bounds, invalid
states, stale revision/version pins, unavailable/corrupt bytes and missing pages.
Injected database changes after the verified snapshot exercise the writer-bound
recheck of publication health/review/hash/path, operation receipt/state, intent
result/payload/key/state, source current version/presence/revision, version revision
and exact page geometry. SQL observation proves snapshot hashing precedes the
writer and the lock is a no-op revision UPDATE followed only by the history INSERT.
Snapshots of every other archive/job model and source bytes establish no unrelated
workflow writes or orphans. Authenticated UI tests exercise login, CSRF, methods,
missing visual acknowledgement, read-only GET, separate uncertain OCR hints,
unchecked controls, retained history and latest-per-page selection with more than
2,000 edits on one page and older current states on other pages.

Local focused verification: **158 passed** across classification, review UI,
raster review, adjacent region proposal/observation contracts and requirements
traceability. Changed-file Ruff lint/format, Django system check, migration drift
check and the requirements structural checker passed separately. This is partial
manual blank handling, not output exclusion, comprehensive
AR-22/SC-05/WP-56 acceptance, recognition accuracy, full regression, CI integration
or physical/NAS acceptance.

## WP-40d — Advanced document assessment (AR-23, SC-02)

- `tests/test_document_assessment.py` exercises raster metrics, REF-09
  recompression/rescan proposals, REF-10 confirmed notation safeguards,
  order/coverage and repeated-page hints, bounds, authentication/CSRF,
  byte integrity, algorithm invalidation, interrupted cache resumption,
  per-page timeout isolation and independently confirmed playable contents.
- `tests/test_scan_geometry_workflow.py` checks the REF-27 edge-mark contract
  through original, shared preview, saved derivative, temporary region and
  generated PDF. It also checks uncertain edge proposals, mixed page sizes
  and rejection of invalid corner geometry.
- `browser/test_enhancement.py` exercises the German manual frame form,
  rendered preview, entry from the existing review workspace and the
  durable analysis job request in Chrome.

See [WP-40d evidence](../docs/wp40d-acceptance.md) for UX-101/102/103, exact
prototype reproduction, synthetic and public-corpus observations, and
the target NAS and manual gates. No test approves a source from raster evidence.

## Scan-processing follow-up — SC-01/02 and technical UX-101/102/103

The rendered pixel, per-page settings, projective geometry, native media
and derivative-region tests are in `tests/test_scan_page_processing.py`.
`tests/test_enhancement_workflow.py` exercises the protected preview and
the supported POSIX worker's separate PROCESSED review and publication,
including an explicit adaptive one-bit request.
`tests/test_document_assessment.py` checks that the latest manual
classification is visible next to advisory repeat evidence. The
[follow-up record](../docs/scan-processing-follow-up.md) describes the
processing path and geometry receipts used by DEC-20.
The POSIX regression in `tests/test_scan_archive_history.py` proves that an
adaptive PROCESSED publication preserves confirmed CLEAN project and
conductor export history and rejects a cross-geometry substitution.

## DEC-20 — Processed musical content (AR-20/26, SC-05/06)

`tests/test_processed_content.py` exercises both confirmation orders
with real worker processing and participant and conductor generation from
the same compound arrangement. It checks ordered derivative coordinates,
clipping, native A3 output, interruption recovery, rereview after
reprocessing, immutable historical pins, exact restoration and withdrawal.
The longer proposal case exercises 17 occurrences and the explicit
  form and PDF-renderer bound. It also checks direct-note authorization on the
  replacement derivative and isolated backup/restore of a historical processed
  pin and both PDF exports. `tests/test_inbox_assessment_migrations.py` covers
  upgrade from the Stage 3 merged graph with existing assessment, watched inbox
  and physical stock records. See the [DEC-20 record](../docs/processed-content.md).
