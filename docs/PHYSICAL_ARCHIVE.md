# Physical archive — WP-58 functional contract

Status: domain models, serialized write services, typed forms, read-only reports
and German production screens implemented locally on the isolated WP-59/WP-58
track. This document records boundaries, not verified package acceptance.
CAT-07 is binding; lending, borrower records, QR labels and licensing are excluded.

## Existing identity boundaries

- Physical stock refers to existing `catalog.Work`, optionally an exact
  `catalog.Arrangement` and playable `catalog.Part`. An arrangement must belong
  to the selected work. A part requires an arrangement.
- Conductor material is not an instrumental part. Integrated
  `archive.ContentEdition` has either a playable part or an explicit score role;
  physical associations must preserve that distinction. A physical-only score
  must not require creating a digital PDF or an unconfirmed content edition.
- Optional exact digital associations must match the physical work, arrangement,
  part/score identity. They do not create physical stock or confer confirmation.
  Existing historical content and export snapshots must not be mutated.
- Inventory records are not a second musical catalog. Names, instrumentation and
  edition descriptions continue to come from their existing catalog identities.

## Locations and inventory

The configurable hierarchy covers building, room, cabinet, shelf, compartment,
folder and box. Parent changes must reject cycles and invalid hierarchy links;
duplicate sibling names should be rejected after existing Unicode normalization.
Search includes the ancestor path, not just the leaf label. Referenced locations
and musical identities remain protected from deletion.

Inventory IDs identify explicitly recorded stock. Quantities distinguish usable
available copies, missing copies and damaged copies. Condition, acquisition date,
cost and notes are explicit archivist data; unknown information remains unknown.
Changing location or count must not silently replace another archivist's edit.
Acquisition information must be usable independently of digital content.

Work-only and arrangement-only inventory records are valid: a physical folder
can hold a work or an edition without asserting which individual parts it
contains. Only an explicit playable-part association counts toward that required
part's completeness. A score association uses an explicit score role, not a fake
instrumental part. Correcting a physical association is an explicit optimistic
edit; it never rewrites catalog identities, digital confirmations or exports.

## Independent availability and reports

Physical presence is derived only from physical inventory counts. A confirmed PDF
does not create a physical copy. Physical stock without a PDF remains valid.
Digital availability uses the existing confirmed, currently eligible archive
contracts, including content editions and their exact score identity. Status
reports must label availability as database archive status, not imply a fresh
filesystem integrity inspection on every request.

Expected playable parts come from `catalog.ExpectedPart`. Missing required
physical parts must be included even when no stock row exists. Without a defined
expectation list, completeness is unknown, not complete. Optional parts do not
make an inventory incomplete. Digital incompleteness is a separate result and
must account for current confirmed content rather than physical quantities.

Reports cover complete inventory, location paths, missing/damaged parts, absent
digital copies, digital incompleteness and acquisition history. Browser printing
and downloadable exports are report outputs, not direct printer submission.
Exports must neutralize spreadsheet formula prefixes in user-entered text.
Bounded query and export behavior must not silently omit rows: use explicit
limits or streaming, with understandable German feedback where necessary.

### Report semantics

- **Complete inventory:** every matching explicitly recorded stock row, including
  zero available copies. This means the complete inventory listing, not a claim
  that every musical edition is complete.
- **Locations:** stock with its full ancestor path; an ancestor filter includes
  descendant locations. The location editor/list also exposes empty locations.
- **Missing/damaged:** explicit missing or damaged quantities plus required
  playable parts without any usable available stock. These synthesized missing
  rows have no invented inventory ID, acquisition information or copy quantity.
- **Absent digital copies:** physical rows whose exact selected digital edition
  is not currently eligible, or whose musical identity has no eligible digital
  material when no exact edition was selected. An unavailable explicit edition
  is not silently replaced by another available edition.
- **Digital incompleteness:** edition-level required-part coverage independent
  of physical counts. Unknown expectations remain a visible unknown result;
  defined empty expectations are not an incomplete edition.
- **Acquisition history:** recorded acquisition data with unknown dates/costs
  visibly distinguished from zero cost; stable ordering and preserved filters.

Instrumental digital coverage includes the existing usable whole-file adapter
and currently confirmed content editions. Score material uses the integrated
explicit score identity. All read paths remain read-only and must not create
content revisions, confirmations, assignments or physical records. Report bounds
must produce an explicit actionable error rather than an apparently complete
truncated download. Browser printing is a report action only, never a job sent
to a printer.

## Production UI / future UX handover

Use the existing authenticated German server-rendered components, normal
POST/CSRF protection and explicit validation feedback; no application-wide
redesign. Intended screens are location list/editor, inventory list/editor and
report selection/result. Expose empty, filtered-empty, validation-error,
stale-edit, unknown-expectation, missing-physical and absent-digital states.
Physical and digital columns must be visibly distinct. Report filter values
must survive navigation/export/printing. No workflow here approves music,
changes project assignments, lends material or submits printer jobs.

The implemented routes expose inventory and location lists, location/stock
create/edit forms and the report chooser through the existing catalog navigation.
Lists and HTML report results paginate at 25 rows. CSV downloads and print views
include the complete bounded filtered result, not just the current page; the
location report has a separate directory export including empty locations.
Stale writes return HTTP 409 with preserved inputs and a refreshed revision, plus
an explicit instruction to compare the current record before saving again.
German labels distinguish physical quantities, database digital status, required
part completeness and work/arrangement-level presence of any digital material.

## Verification still required

The focused physical-domain/catalog batch passed 51 tests, including normalized
root/sibling uniqueness, hierarchy/subtree bounds, exact score identities,
optimistic correction and competing cycle-forming moves. Scoped Ruff, Django
system checks and migration consistency passed. Catalog migration
`0007_physical_archive` depends on catalog `0006_wp60a_metadata` and archive
`0018_scorepreference`; it does not resolve the separately observed parallel
archive 0019 migration branches. Local domain checkpoint: `770f012`.

Three typed-form tests passed after correcting the date-widget test to inspect
its actual `input_type`; scoped lint/format passed. Forms alone do not establish
authenticated screen, report or browser acceptance. Combined local verification,
independent cumulative review and exact candidate CI remain outstanding.

The read-only report batch passed 34 focused tests, including actual content
confirmation, stale/unconfirmed/withdrawn eligibility, explicit score roles,
required/optional/unknown expectations, ancestor filters, bounded output and safe
CSV cells. Local report checkpoint: `cd4e26b`. `build_reports()` returns all seven
reports from one transaction-consistent database snapshot; each loaded entity and
output has an explicit ceiling of 5000 rows. Exceeding it produces an actionable
error, never a truncated download. Eligibility is cached per musical identity,
not recalculated per stock row. Legacy coverage uses `legacy_content_edition()`
with `verify=False`, because the higher-level selection adapter additionally
verifies files; reports intentionally describe database archive status only.

The UI/forms/existing catalog UI batch passed 55 focused tests; one final wording
test passed after the last label change. Scoped Ruff, Django system checks and
migration drift checks passed. Local UI checkpoint: `8ea3d97`. Full combined
verification and independent cumulative review are in progress; no browser,
CI or manual acceptance is implied by these focused results.

Automated scenarios must cover hierarchy/search/cycles, identity mismatches,
score versus instrumental identity, stale edits, constraints and quantities,
physical-only/digital-only stock, expectation-based missing rows, unconfirmed or
withdrawn digital content, each report and authenticated/CSRF behavior.
Manual MA-055 and private NAS acceptance remain postponed owner gates; synthetic
tests and CI are not physical inventory or hardware acceptance.
