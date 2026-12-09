# Production document editor reconciliation

Baseline `4690c8f1f0cdda6c3a8908f6ddf18b4e0f7544f0` is PR #140 and exact
Main CI run `48299192768`. The design reference is the archived
[UX register](https://github.com/tostman1/notenarchiv/blob/57d1f3bd5f5371ad135e038fa816efb2a7657a03/prototypes/ui-ux-redesign/TODO.md)
and the production follow-up at the same commit.

| Finding | Evidence on verified Main and remaining disposition |
| --- | --- |
| UX-101 | **Partially implemented.** The reported clipping is prototype-specific. The production engine in [scan_geometry.py](../core/scan_geometry.py) and [enhancement.py](../core/pdf/enhancement.py) already uses a single projective sample. [Scan geometry workflow](../tests/test_scan_geometry_workflow.py) and [page processing](../tests/test_scan_page_processing.py) verify edge marks, preview and PDF geometry, faint adaptive tone and native A3. Graphical interaction was missing. Track D adds it here. Private paper, shadows and faint-notation acceptance remains separate. |
| UX-102 | **Implemented and verified at service level.** [Processed content](../tests/test_processed_content.py) exercises exact derivative publication, part/score generations in either confirmation order, recovery, immutable history and withdrawal. [Compound acceptance](../tests/test_compound_region_acceptance.py) covers exact inspection and result-specific confirmation. The production derivative entry point only accepted JSON and the derivative review screen lacked a direct editor link. Track D adds the graphical sequence, exact revision names and route from the saved derivative. |
| UX-103 | **Partially implemented.** [Assessment](../tests/test_document_assessment.py), [raster review](../tests/test_raster_review.py) and [watched publication](../tests/test_inbox_publication.py) distinguish exact file identity, repeated rasters, near matches and manual blank-page evidence. The review viewer ignored the assessment's page parameter. Track D fixes that route and offers a source-order suggestion for identical raster evidence. The operator chooses the page and saves an explicit proposal. |
| UX-104 | **Additional verification.** [Review scope](../apps/archive/index_presentation.py) and [batch browser coverage](../browser/batch_review.cjs) provide scoped navigation and batch handling. [Library tests](../tests/test_library.py) cover bounded filters and pending/unavailable states. The prototype's recovered-file and stale-selection reports need production-specific reproduction before a defect is assigned. Shared review/archive UX owns the follow-up. |
| UX-105 | **Future UX integration.** [Shell tests](../browser/test_shell.py) cover the current navigation. The prototype's three experience modes and manual workflow checklist are design references. Product Owner coordinates experience-mode transfer and WP-63 entry. |
| UX-106 | **Owner decision.** The archived feedback JSON is prototype functionality. A production destination awaits owner authorization for fields, recipient, consent and local retention. |
| UX-107 | **Implemented with additional verification.** [Matrix performance](../tests/test_matrix_performance.py) exercises bounded 100 × 50 data and HTMX filter restoration. [Matrix batch](../tests/test_matrix_batch.py) covers exact stale inputs and atomic corrections. Track B's [PR #139](https://github.com/tostman1/notenarchiv/pull/139) owns the remaining WP-60b correction-scope work. Representative DS224+ runtime and keyboard acceptance remain separate. |
| UX-108 | **Implemented with additional verification.** [Library](../tests/test_library.py), [matrix](../tests/test_matrix.py) and [resolver](../tests/test_resolution.py) cover aliases, document facets, compatible editions and saved defaults. Prototype-wide facets and alternate-voice workflows need production comparison under the respective owners. Physical inventory is integrated independently in PR #137. |
| UX-109 | **Implemented and verified at service level.** [Conductor replacement](../tests/test_conductor_replacement.py) and [score replacement](../tests/test_score_replacement.py) check pinned identity, native A3, side geometry, history and incompatible inserts. [Export library](../tests/test_export_library.py) covers saved variants and stale outputs. Prototype labels and reprint scope still need production UX reproduction. |
| UX-110 | **Partially verified.** [PDF viewer browser coverage](../browser/preview.cjs) exercises keyboard zoom/navigation and expansion. This stage adds keyboard controls and focused editor coverage. Screen-reader acceptance and the broader supported-browser and high-zoom audit belong with UX integration. |
| UX-111 | **Verified software and separate physical acceptance.** WP-62 software evidence is recorded in [the workflow assessment](wp62-workflow-assessment.md). [Real conductor generation](../tests/test_conductor_publication.py) and [mixed-role preflight](../tests/test_mixed_role_preflight.py) cover score and part reading and print outputs. Private archive quality, NAS rehearsal and physical original-size/duplex printing remain gated. |
| UX-112 | **Owner decision.** The editor subset is authorized for Track D. Track B owns Main integration. The broader design transfer and the feature-complete WP-63 gate at `00189f0170ae1546f7cc49b8191d93308fc36976` remain separately scheduled. The [forScore study](https://github.com/tostman1/notenarchiv/blob/3790a330ed4268a3a0e6fc4035beefda3e716e65/docs/wp61d-forscore-feasibility.md) awaits implementation authorization and device acceptance. |

## Coordinates and revision boundaries

The scan editor posts the existing normalized source-frame contract. Its
comparison and worker run the same engine. The original shows the proposed,
edited and last rendered frame. Each page with explicit settings receives its
own projective receipt. Use a neutral whole-page frame to include an untouched
page in a new derivative-based selection while preserving its native media.

The viewer draws CLEAN rectangles in percentages of the original displayed PDF
page. Existing server geometry maps them to source PDF points and pins their
revision. It converts rectangles on a PROCESSED page with the actual PDF.js
viewport, and the server independently verifies the same derivative publication
and geometry. Original-region mapping remains an explicit option and requires
inspection of its result. Split and merge of CLEAN rectangles keep every earlier
region revision. The ordered result can contain complete pages and rectangles.

Names belong to immutable region revisions and derivative selections. The
nullable columns in archive migration 0023 preserve old rows and guard triggers.
Geometry and layout use the canonical PDF evidence and export pins.
New revisions require inspection and separate confirmation. Each processing request creates a distinct artifact, so earlier
approved material and historical outputs retain their pinned source and geometry.

Track D's archive migration follows `archive.0022_processed_content_guards`.
PR #139 changes project productivity and the preflight template used by the
end-to-end browser test. Its migration is under `projects`. Track B owns
preflight and the serialized Main window. After #139 lands, rerun the combined
project and archive browser workflow against the updated Main. If archive
migration leaves diverge, review both upgrade orders at that boundary.

## Requirements exercised

- SC-01/02: reversible scan settings, exact preview and saved PDF geometry,
  explicit paper-edge acceptance and faint-notation verification.
- AR-19–21 and SC-05/06: named and adjustable regions, native pages, mixed
  logical sequences, separate OCR evidence and revision-bound publication.
- AR-22/23: direct navigation to scan evidence, explicit repeated-page selection
  and independent manual blank classification. AR-24 remains covered by the
  integrated watched-inbox workflow.

## Practical verification

The Windows browser scenarios exercise the secure renderer and review
interface with synthetic files. The Linux browser scenario runs the real
local worker for scan publication and project generation. It starts at the
scan editor, reviews the processing preview, opens the published derivative,
creates and reorders named selections, confirms each result, opens the
confirmed part and both score roles, and downloads the generated project
reading PDF. The fixture includes native A3, small-format faint notation and
a separate condensed score. The scan comparison fixture also contains marks
near the paper edge and rejects invalid geometry while preserving correction
controls.

`browser/test_enhancement.py` compares the actual worker PDF and receipts with
the processing engine, verifies the project snapshot's exact DEC-20 pin, and
checks the dimensions of the native A3 page and the cropped excerpt in the
download. Source and CLEAN bytes are verified after generation. The linked
regressions exercise recorded history, recovery, authorization and crop
fidelity, including inspection and confirmation boundaries. Poppler confirmed
an A4 contents page, native A3 music at 841.89 × 1190.55 pt, and the selected
226.44 × 66.96 pt musical excerpt. The rendered excerpt retains the selected
faint staff and note within the pinned bounds.
