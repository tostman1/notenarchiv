# Physical archive — WP-58 functional contract

Status: planned implementation on the isolated WP-59/WP-58 track. This document
records implementation boundaries, not verified acceptance or availability.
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

## Production UI / future UX handover

Use the existing authenticated German server-rendered components, normal
POST/CSRF protection and explicit validation feedback; no application-wide
redesign. Intended screens are location list/editor, inventory list/editor and
report selection/result. Expose empty, filtered-empty, validation-error,
stale-edit, unknown-expectation, missing-physical and absent-digital states.
Physical and digital columns must be visibly distinct. Report filter values
must survive navigation/export/printing. No workflow here approves music,
changes project assignments, lends material or submits printer jobs.

## Verification still required

Automated scenarios must cover hierarchy/search/cycles, identity mismatches,
score versus instrumental identity, stale edits, constraints and quantities,
physical-only/digital-only stock, expectation-based missing rows, unconfirmed or
withdrawn digital content, each report and authenticated/CSRF behavior.
Manual MA-055 and private NAS acceptance remain postponed owner gates; synthetic
tests and CI are not physical inventory or hardware acceptance.
