# Bounded compound software acceptance

This records synthetic evidence for the WP-56 acceptance references and the
subsequently integrated software increments. Requirements remain binding. No
private scans, OCR text or member data are used. The original acceptance oracles
exercise explicit services; separate producer/application tests and native smoke
cover the conservative region detector. Visual attestations in tests are explicit
simulated service actions, not a human quality pass.

## Reference and requirement mapping

Paths below are relative to `tests/`. New evidence is in
`test_compound_ingestion_acceptance.py` (abbreviated **ingestion**).

| Reference | Requirements | Exact software oracle / evidence | Boundary |
| --- | --- | --- | --- |
| REF-01 | AR-19, SC-06 | **ingestion** `test_eleven_page_a3_scan_produces_five_uncertain_groups_with_blank_gap`: real `OcrPageEvidence` rows through shared selection/group choices yield `(0,1,2)/(3,4)/(5,6,7)/(8)/(9,10)`. `test_group_application_pins_intact_a3_originals_and_never_confirms` explicitly applies all four musical groups. | Verified synthetic stored evidence; not OCR recognition accuracy. |
| REF-02 | AR-19/20 | **ingestion** group application retains exactly three ordered original-page references for the first part. | No inferred musical assignment or approval. |
| REF-03 | AR-19, SC-06 | **ingestion** canonical grouping retains heading-free continuations at 1–2, 4, 6–7 and 10. | Explicit heading/part changes and blank break the run. |
| REF-04 | GR-11, AR-20 | **ingestion** application pins upright whole original A3 CropBoxes, including the actual shorter CropBox on page 1, without regions. `test_explicit_a3_group_inspection_confirmation_and_rendering` verifies three native-width derivative pages after separate inspection/confirmation. Existing `test_pdf_logical.py::test_native_a3_is_not_automatically_split` retains core geometry evidence. | No dimension-only split; original bytes unchanged. |
| REF-05 | AR-20, SC-05 | **ingestion** `test_manual_regions_round_trip_configured_reading_order_without_original_changes[two-a4-on-a3-right-first]`: two explicit rectangles on one landscape A3 scan, confirmed separately from saving, rendered to two A4-sized pages with exact visible labels and right-first order. | This oracle is manual. Separate native smoke and partition-service tests establish conservative automatic proposals and explicit unconfirmed application, not general segmentation accuracy. |
| REF-06 | AR-20, SC-05 | Same test `[four-cards-explicit-order]`: four explicit rectangles on one A4 sheet, sequence `(3,0,2,1)`, exact bounds/dimensions and isolated visible-label order. | Synthetic image plus authored vector labels; no real scanner-quality claim. |
| REF-07 | AR-19/20, SC-05 | Two-region case preserves explicitly configured right/left order; four-region case also rejects implicit coordinate sorting by its non-spatial sequence. | Manual facing-page definitions, not automatic open-booklet detection. |
| REF-08 | AR-22, SC-05 | **ingestion** canonical blank has no PDF content stream; stored white-raster hint is uncertain, nonpresentable, has no application fingerprint and remains page 8 of the unchanged 11-page source. | Blank hint is seeded, not produced by native OCR/render analysis in this test; no automatic source omission. |
| REF-11 | AR-25/26, CAT-05 | Existing `test_full_instrumental_booklet.py::test_all_125_works_have_independently_reviewed_instrumental_locations`: 125 independent work/song-number memberships, 250 confirmed editions, two intact 32-page sources and distinct per-instrument locations. | Uses A4 synthetic sheets/four cards; physical A5/custom booklet and search UI acceptance are not established. |
| REF-12 | AR-20/25, CAT-05 | `test_compound_content_density.py::test_five_independent_works_share_one_original_page` creates five distinct work identities on five explicit regions of one original page, confirms each independently and rejects unconfirmed siblings. | Explicit synthetic region associations, not automatic recognition accuracy. |
| REF-13 | AR-20/25 | `test_compound_content_density.py::test_rendered_cross_page_region_continuation_preserves_explicit_order` confirms and renders two regions across original pages 1/0 in explicitly reversed order, with exact CropBox-derived output dimensions. Existing mass/movement and booklet tests retain cross-source and history evidence. | Synthetic service/rendering evidence; no real booklet or scanner quality claim. |
| REF-14 | AR-25, CAT-05 | Existing full instrumental booklet reverses locations across instruments and asserts exact edition/part/page and logical pins. `test_compound_region_acceptance.py::test_instrument_specific_cards_require_exact_review_and_preserve_history` checks differing bounds, affected-only invalidation and historical inputs. | Musical identity never follows page-number equality. |
| REF-15 | CAT-05, EX-11 | Existing mass/movement test independently confirms three movement editions and their parent, preserves ordered relationships and renders 1/2/1/4 pages. | Service-level selection/export evidence; no search/browser claim. |
| REF-16 | CAT-05, AR-20/25 | Same mass/movement test preserves independent shared-page movement occurrences and explicit cross-source continuation. | Region geometry is separately covered, not inferred from page sharing. |

Existing `test_content_shared_page_policy.py` verifies explicit REGIONS,
PAGES_ONCE and PAGES_REPEAT authorization/render counts and rejects expanding a
partial confirmation to a whole page. `test_mixed_content_preview.py` verifies
ordered whole-page/region/rotation previews and historical bounds without approval.
These complement REF-11–16; a second 125-work fixture is unnecessary.

## Explicit omission and intact restoration (AR-22 / SC-05)

`test_compound_review_closure.py` adds four repository-local acceptance oracles:

- `test_manual_blank_classification_alone_never_omits`: a manual BLANK note
  changes neither independently observed grouping nor source/sequence state.
- `test_explicit_selected_sequence_skips_middle_page_only_in_new_interpretation`:
  explicit `[0,2]` pins those intact A3 pages; rendering after separate review
  contains exactly `Page-0`, `Page-2`.
- `test_full_original_pages_restore_and_reject_partial_partition`: `[0,1,2]`
  restores originals without region repair; stale inspection is rejected, older
  confirmed references remain and the new revision requires fresh review.
- `test_whole_page_and_classification_form_controls_are_exposed`: existing forms
  author intact sequences and separate manual notes without new production code.

These are explicit interpretation/restoration semantics, not persisted dismissal
of every automatic proposal or confidence-based exclusion. Simulated visual
attestations do not establish a human quality pass. The repository-local focused
command with `--basetemp=.dev/pytest-compound-review-closure-final` passed four
tests in 28.29 seconds; affected Ruff lint/format passed. Earlier fixture
expectations combined an OCR blank break with a full musical group and expected
stale inspection to succeed; corrected tests retain production safeguards.
Independent review identified two oracle gaps: intact geometry needed height and
original CropBox checks, and manual-note preservation needed the existing content
manifest/fingerprint and ordered pins snapshot. Both assertions are now included;
four strengthened tests passed in 30.70 seconds with repository-local fixtures.
Independent correction review confirms both findings resolved with no remaining
substantive issue. PR #118 and exact Main run `47298570043` on
`df4f260c8e57b0c0102a42781eb1183083bee24a` passed all required checks.
The 28.29-second
run above is historical; the strengthened 30.70-second run is current evidence.

Separate exact-set dismissal is implemented by `proposal_dismissal_services` and
`test_proposal_dismissal.py`: append-only actor/source/evidence records, stale
writer rechecks, server-side group/region application rejection and revival on
changed evidence. PR #119 exact candidate
`a07f6c17ea649ba5727f3492a1fa44de1911638c` passed all required checks and
merged as `d17f474b4132a2b79957e5a651840ebd64222667`. Its exact Main
run `47310405904` passed all required checks on that exact SHA. Dismissal changes
no source, existing interpretation
or approval and does not automatically restore or omit output pages.

## Safety and history

The new canonical application test retains earlier content reference IDs across
four proposal revisions, leaves source/page/region/OCR state and CLEAN bytes
unchanged, and writes no legacy assignment, inspection or content confirmation.
The new tampered/stale-choice test rejects unknown fingerprints and newer OCR rows
without orphan logical pages. Existing `test_group_proposal_application.py` retains
authenticated/CSRF, race, rollback, stale bytes/source/rules and replay coverage.
The manual region cases create regions only through the existing verified editor,
pin exact file/revision/region inputs, reject unconfirmed resolution, then explicitly
inspect and confirm before rendering. Source file/page state and bytes stay intact.

## Remaining acceptance categories

- **Functional implementation evidence:** conservative explicit-heading/white-gutter
  proposals, explicit unconfirmed partition application, durable manual page
  classification, exact-set dismissal and intact restoration have separate
  producer/service tests. Exact-source observations distinguish byte-identical
  whole sources and their corresponding physical indices from equal-raster
  warnings; they do not fingerprint independent PDF page streams. No single
  bounded suite establishes general segmentation accuracy or exhaustive UI breadth.
- **Synthetic acceptance gaps:** complete search/browser oracles above remain
  distinct from confirmed service defects. The five-work and rendered cross-page
  region cases now have separate exact synthetic service oracles.
- **Private NAS / real quality:** real scan/OCR accuracy, representative musical
  continuation/blank quality, NAS resource/recovery and manual visual quality
  acceptance remain unverified by synthetic stored OCR evidence.
- **Windows / physical:** this local run exercises services and the isolated PDF
  processor on Windows. It does not certify native writable archive security,
  Windows packaging, NAS mounts/RAW isolation, hardware, duplex or printer output.
- **Integration:** PR #116 exact candidate
  `6420d662f6e4335570ec0e891dcf4c9a16091e6b` passed Foundation, Container and
  Windows checks, including actual native OCR of the image-only partition fixture.
  It merged as Main `8cc5bbaa9391d0828c2ed39ea0991ca565604b1d`; exact post-merge
   run `47216862712` passed Foundation, Container and Windows checks on that exact
   SHA. This is synthetic software/native-runtime evidence, not private quality or
   physical acceptance.

## Local verification scope

Focused command (not the full suite):

```text
uv run pytest tests/test_compound_ingestion_acceptance.py tests/test_group_proposal_application.py tests/test_raster_review.py tests/test_raster_observations.py tests/test_raster_evidence.py tests/test_compound_proposal_services.py tests/test_region_editor_services.py tests/test_region_sequence_services.py tests/test_compound_region_acceptance.py tests/test_pdf_logical.py tests/test_full_instrumental_booklet.py tests/test_content_shared_page_policy.py tests/test_mass_content_sequences.py tests/test_mixed_content_preview.py tests/test_compound_content_acceptance.py -q
```

`uv run ruff check tests/test_compound_ingestion_acceptance.py` and
`uv run ruff format --check tests/test_compound_ingestion_acceptance.py` passed.
`uv run python scripts/check_requirements.py` reported zero errors;
`uv run pytest tests/test_requirements_traceability.py -q` passed five tests.
Assigned-file whitespace checks and focused source/document inspection passed.
The focused command passed **161 tests in 235.54 seconds, no skips**, including
all six new ingestion/manual-region cases. Earlier draft execution failures were
corrected (page identity, rule-context setup, exact geometry container and visible
clipped-text oracle); the final focused run is green. This result covers the
listed test files, not concurrent unreviewed changes elsewhere in the worktree.

The additional `uv run pytest tests/test_compound_content_density.py -q --tb=short`
passed **two tests in 19.67 seconds**. Its distinct work fixtures share an explicit
playable part; no musical identity is derived from coordinates. This result does
not certify the concurrent automatic-partition application increment or CI.
