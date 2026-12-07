# Interaction decisions and coverage

## Decisions for owner review

- The permanent sidebar exposes each archivist task and a separate scenario launcher. The initial prototype route opens the archive so the owner can inspect a populated working view immediately. Overview is the entry for attention and triage.
- Standard defines the component system. Einfach adds guidance, larger controls and fewer default columns. Experte keeps the same actions, uses compact rows and exposes further facets and keyboard hints.
- Archive records, exact PDFs, project positions, conductor editions and printable media are separate contexts. Changing a viewer control does not edit the source. Directions, reductions and study scores are distinct candidates, and project conductors may constrain which score type is valid.
- A practical deterministic sheet planner is enough to compare the intent of layout presets. Full production composition, publication and archival retention should stay behind the existing production service contracts.
- Historical comparison scores are separate from synthetic catalog assignments. The prototype uses a single conductor per project and representative approved alternatives. Current terminology and rules are reviewable assumptions pending the authoritative production score specification.
- The previous PR's rendered research is recorded in `docs/UX_WORKSPACE.md`. This prototype inspected the repository's library, review, matrix, print and enhancement templates and reused their lifecycle distinctions. It did not open a real association environment.

## Requirement and workflow coverage

| Requirements | Screen or journey | Observable behavior |
| --- | --- | --- |
| UI-01–05, GR-14 | Shell, overview, settings | Shared navigation, keyboard and focus, filtered attention routes, independent demo preferences. Authentication and operator restrictions represented as information. |
| AR-01–14, GR-01–06 | Entrance and review A/C/K/L | Synthetic RAW sessions, failure recovery, OCR/filename evidence, explicit visual inspection, hand-edited assignment and safe demo batch gate. No production files or jobs. |
| AR-15–18 | Archive, F and E | Archive facets, sorting, selections, effective availability, edition choice, work and provenance tabs, direct PDF download. |
| AR-19–26, GR-16, SC-05/06 | Regions and booklet B/J/O | Actual crop and logical sequence, whole-page and mixed-region workflows, per-region musical role and instrument, no edits to input bytes. |
| CAT-01–06, CAT-08 | Settings and participants | Member status and one saved regular part, ensemble/role labels, notation variants, catalog and booklet identity. Complex ensemble mapping is partial. |
| PR-01–06, GR-07/08 | Projects D/H | Shared automatic numbering, reserves, project creation, edits and duplication, participant defaults and stable position replacement. |
| AS-01–08, GR-10 | Matrix E/F | Bounded windows for 96 × 54 cells and 36 voices, compatibility checks, contextual PDF, provenance, explicit overrides and atomic batch validation. |
| EX-01–10, EX-14, GR-09/12/15 | Output prep, history G/I/P | Separate personal folder, excerpt, archive note and contents, known missing positions via explicit placeholders. PDF bytes generated from saved fixture references and layout choices. |
| AR-25, EX-11–13 | Booklet and scores J/M | Source intact, distinct locations by part, separate score identities and independently inspectable real originals. Collection export policies are partial. |
| SC-01–03 | Scan comparison, print | Local visual transform preview, derivative decision steps, marchbook dimensions and aspect-preserving placement. |
| PT-01/02, PT-06–10 | Print I/P | Native A3 remains whole, same-position A4 pairing, odd A4, A5 imposition, actual-size marchbook pages, cut-stack, folded demo booklet, margin, scaling consent and physical duplex backs. |
| Score addendum | Archive Partituren; N/O/P | Five score types, movement navigation, OCR-role correction, independent score completeness, assignment, real reading/print PDFs, original/custom/explicit scaling, historical and two-sided sheet replay, rejected incompatible substitutions. |
| DEC-18, OP-01–09 | Settings, local server | Scope and operational concerns visible. Printer, backup, roles, NAS resource, security, jobs and Windows write acceptance belong to production. |

## Capability inventory

| Class | Features |
| --- | --- |
| Functional | Local persisted forms, archive search/filters/sort, mode switching, master-detail viewer, real local PDFs/downloads, region edit/undo/crop/reorder, booklet navigation, project CRUD/duplicate, reserves, saved defaults/overrides, bounded matrix, independent conductor mapping, fixture-based read/print PDFs, inspection gate, exact demo history and physical duplex sheet excerpts, local feedback export/reset. |
| Partial | One conductor per project, one selected person per generated personal file, limited edition/ensemble rules, views of source history, bookmark-like movement list, constrained formats and layouts, synthetic scan transforms, PDF text search bounded to 36 pages, keyboard/layout verification without a complete assistive technology audit. |
| Simulated | OCR evidence and runtime errors, RAW discovery and retry, CLEAN publication, review audit persistence, operational authorization, PROCESSED derivative lifecycle, original scan metadata, archive storage and version integrity. |
| Planned or unavailable | Direct physical printing, full local OCR, full production segmentation/recovery/authorization, configurable punch-exclusion and all binding geometries, forScore, Excel/CSV, QR labels, watched folders, lending, license/purchase records and physical inventory. |

Concrete limitations include the standard desktop preview's vertical scroll
when reading at a comfortable width, a paged matrix instead of continuous
two-axis virtualization, and a geometry-only replacement comparison for
differing editions. Exact replay uses pinned version identifiers and
deterministic fixture recipes within the current prototype build. The demo
does not persist exported blobs redundantly or claim production-grade
reproducibility across a rewritten generator. External historical PDFs are
viewable and downloadable. The demo does not compose them into project
outputs.

## Browser design iteration

An initial whole-page view in the archive produced a roughly 100-pixel-wide
page at 1366 × 768. A reading-width view makes the notation legible while
keeping page-fit and expansion available. The review approval buttons could
fall below the viewport after entering from a project. The split workspace now
fits the actual available height and scrolls the queue, PDF and inspector
separately. Alt+arrow review navigation originally stopped working after
focusing a selection checkbox. It now applies throughout review, including
with the checkbox focused. Score archive controls gained a fixed toolbar after
larger score views exposed hit-testing overlap. The print-preview header is
brought into view after generating a PDF.

## Local validation

Chrome rendered the prototype at 1366 × 768 and 1920 × 1080. The archive's
horizontal overflow was also checked at 780 × 900. Twelve browser suites
exercise the workflows above, including both historical PDFs, PDF text and
thumbnails, keyboard navigation, context and persisted state, review and
batch gates, actual PDF downloads, layout choices and historical duplex,
and feedback export/reset. Their console error assertion passed. Source
preservation is checked against the same fixture bytes before and after the
demo reset. Screenshots are local in `screenshots/`, including the two
historical sources and the generated conductor print preview. The feedback iteration checks rail bounds at 1278 × 1299 and compares a stored historical PDF byte for byte after saving an adjusted version.

## Browser feedback iteration

| Comments | Change and acceptance boundary |
| --- | --- |
| 1–9, 21–22 | Constrain navigation to the rail. Archive sort buttons cycle ascending, descending and none while synchronizing the menu. Both catalogs expose additional facets. Archive pane width and column width/order persist. Project rows can be reordered or inserted by drag, with the original button actions retained. |
| 10–14, 27–29 | Scans have a per-page editor, editable profiles and a pixel-based automatic edge proposal with an explicit confirmation gate. Four independent corners define a straight-edged frame, with original, processed and side-by-side views. Recognition within a selected region uses labelled demo evidence. Source and logical-preview paging share the region identity. The selected rectangle can be moved and resized in place. |
| 15–18, 30 | Align the view-rotation icon with clockwise rotation. Print previews identify project kind, work and person/part where known. Add a work workspace with an archive matrix and an explicit no-score policy. This policy removes a false missing-score warning and leaves the shared position in the contents. |
| 19–20, 25 | Add Stammdaten for orchestra groups, members and alternate voices. Participant selection supports whole groups and confirmed bulk removal. Use “Musikalische Funktion” for the optional role field. The alternate voice remains separate from the single regular assignment. |
| 23, 26 | Workflows contains one guided job with project choice and per-project progress, plus independent exercises. Feedback stays local with JSON export. Product delivery should use an explicitly configured recipient and show the destination before submission. |
| 24, 31–32 | Adjust size, content rotation and single-page A4 override for the selected logical music page. Save as a new export version. Link to the exact approved scan when available, or open the work and offer a direct return to the print context. |

The scanner interaction follows the documented TurboScan sequence of
proposing paper edges and correcting page geometry. The prototype samples
straight edges from locally rendered fixture pixels and keeps a manual
confirmation gate. [TurboScan feature description](https://apps.apple.com/us/app/turboscan-pro-pdf-scanner/id342548956)

## Region review iteration

The review inbox exposes saved views as buttons. Region cards show local
source thumbnails and names shared with the overlay. New drawings start as
evidence. Evidence may overlap any marking and is excluded from the music
sequence. Notation excerpts must have a valid assignment, pass a conservative
geometry check, and be visually confirmed one by one in the preview. Two
notation regions on the same source page cannot overlap. The geometric checks
are deliberately conservative for demo PDFs and cannot determine whether a
piece of music is complete. A manual confirmation is still required.

Right-click (or Shift+F10) opens advanced geometry for a selected region.
Rotation and four-corner rectification apply to the region output. The
original PDF is unchanged. OCR-style title and voice suggestions are fixture
data. An unknown title may be explicitly added to the catalog and associated
with a region. This creates a work record with no available parts and does
not publish the region or alter the source. Browser coverage exercises the
expanded viewer, dragged corners, rotated output, named thumbnails, catalog
confirmation and the overlap and small-region gates.

## Project and inbox refinements

Projects can be grouped into nested folders, display a chosen emoji, and be
moved into a collapsed archive. Contents and score requirements are project
options. An export for all participants validates the entire selection and
downloads a ZIP of independently replayable snapshots. Optional contents
shift the starting number used for odd/even margins.

The assignment panel reads the PDF text layer on local fixtures. It proposes
document roles, known titles and unambiguous numbered parts. An unmatched title
can be explicitly added to the catalog. Both paths retain the visual approval
step. The duplicate fixture contains two distinct pages and is identical as a
complete file to another queue entry. The suggested action retains the first
file and excludes the second from the open queue after the user acts.

## Print placement and table workspaces

The production print-template controls predate this prototype. The prototype
previously exposed only layout presets, a single symmetric margin, and an A4
exception. Paper and margin settings now apply to a project output, saved
print template, or layout variant. They include fixed paper sizes, arbitrary
millimeter dimensions, per-edge odd and even margins, and a continuous
binding exclusion with optional mirroring.

Print placement operates on a complete logical page, including cover and contents. Cropping belongs
to source scan preparation and region review. The print overlay shows the
safe area and exclusion bands without emitting those guides into the PDF.
Dragging, sliders, exact numeric fields and keyboard positioning share the
same bounded fit calculation as the exported PDF. Native scale can exceed
100% if the permitted area accommodates it. A page may override its paper
and margins independently, and reset restores the inherited layout. The printed page counts covers and
contents for parity and preserves that parity for historical excerpts.
Legacy snapshots retain their earlier placement calculation. Binding is
represented by a continuous conservative strip, including where individual
holes would require less reserved space.

Members, archive stock, project participants, archive selection, preflight,
conductor scores and export history share three-state sorting, filters and
column resizing. Split panes with independent content can be adjusted. The
canonical piece list offers filtering and resizing while its row order
continues to reflect the actual musical sequence. Geometry assertions check
odd and even margins, rotation, reserve bands, and invalid formats. Chrome
checks project paper selection, dragging against the visible safe area, the
historical PDF round trip, and persisted table controls.

## Transfer after owner approval

Transfer approved tokens, layouts, interaction states and accessibility
patterns to Django templates and HTMX partials. Reuse the production
recognition and inspection endpoints, published-version APIs, resolver,
snapshots, print planner and historical manifests. Bind conductor workflows
to their upcoming specification and real authorization/completeness
contracts. Confirm with production-shaped synthetic data before any
authorized integration. Keep rendering and matrix cost bounded on DS224+
and Windows, and use DEC-17 batched integration and exact-SHA checks.
