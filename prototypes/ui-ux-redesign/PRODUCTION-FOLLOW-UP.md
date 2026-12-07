# Production follow-up from the UX review

The reproduction steps below refer to the prototype at `61c5af2`, before
the Track A fixes. Each observation is **confirmed in the prototype only**.
Production branches, databases and environments were outside this review.
Owners below are recommendations for verification against integrated Main
and current package contracts. This record changes no production requirement
or workstream assignment.

| Affected package and contract | Prototype reproduction and observed result | Recommended verification owner and dependency |
| --- | --- | --- |
| WP-20a/20b, AR-12/13; WP-62 score path | Open the two-page `IMG_0421.pdf`, apply the suggested Posaune 1 correction, and mark the document inspected on page 1. Confirmation becomes available without opening page 2. | Production review owner for general ingestion. Track B should verify the score-specific path against the same revision and explicit-human-review contract. Track C only needs to check that a changed watched source generates a new pending version and makes no inspection claim (WP-59, AR-24). Page-level confirmations are a prototype UX choice. |
| WP-12 and WP-33b/c, UI-04, CAT-01, AS-03 | Edit synthetic member Marlene Mayer. Select C bass clef, then change between Posaune 1 and Posaune 2. The dialog selected B treble clef while C remained compatible. | Production membership/matrix owner. Verify both direct and batch forms. Keep existing saved project assignments independent of master-data changes (PR-04). |
| WP-62 and WP-37b, PR-05, EX-08/09 | In the conductor project prepare an A4-scaled output, then reopen preparation via the Partituren tab. The draft returns to original format. | Track B for conductor preparation. Coordinate with the shared generation owner on which changes invalidate acknowledgement, while preserving historical snapshots. |
| WP-33a/d and WP-37b/c, AS-02, EX-08 | In Jahreskonzert, choose all participants in preflight, then open correction. The matrix starts at the first person group. Recovering a missing Posaune 2 part for Blaue Stunde · Satz 3 opens the work with Flöte 1 selected. A work row in the open-only matrix can display only green cells when the missing person is in another group. | Production matrix and preflight owners. Agree on stable slot and participant identifiers for correction links. The WP-62 score-return path is an interaction reference. |
| WP-56 and WP-62, AR-19–21/26, SC-05/06, EX-13 | Split synthetic Alpenfanfare into full score and Flöte 1. Saving reviewed regions creates two downloads, while the combined queue entry has no route to publish either result. | Compound-ingestion owner for publication and provenance. Track B for score classification and consumption of confirmed outputs. Track C owns watched-source intake only. Preserve the byte-identical CLEAN base required by AR-26 and coordinate derivative storage and integrity rules before changing shared models or migrations. |
| WP-37c/WP-45 and WP-62, EX-06/10/14 | Open the historic conductor output, select physical duplex sheet 1, then choose the Alpenfanfare work excerpt. The sheet selector resets while the preview still displays a physical sheet number. | Track B for conductor reprints and replacement compatibility, with the shared print/export owner for terminology and mode selection. Verify both sides and unchanged historical snapshots separately from standalone excerpts. |

No finding from this review is confirmed against production. The review did
not identify a WP-58 physical inventory defect or exercise NAS or printer
acceptance. This file is a handoff reference for triage and does not assign
integration or authorize a production change.

## Scan geometry and tonal processing follow-up

**Reported in the prototype only.** Browser feedback shows staff lines
clipped in the processed preview of the synthetic `IMG_0421.pdf` at
`#eingang/q1?filter=Alle`. The accompanying controls show rotation about
−2.8°, scale 125%, contrast 112% and crop 2%. Reproduce on the same demo PDF
in **Scanaufbereitung**, including page 2 if the reported page is unclear.
Compare Before and After at the same zoom. Repeat with identity settings,
each transform individually, and the reported combination. Inspect the
saved derivative and one result cropped from it. Separate an intentional
tight crop, clipping from the fixed output viewport, and seams or loss from
the current piecewise-affine preview. The screenshot alone does not establish
which operation caused the loss.

**Recommended owner:** production scan-processing owner for WP-40a/c/d and
WP-41 (SC-01/02, AR-23), with WP-56 (SC-05/06, AR-20/21) for region
coordinates and derived PDFs. Track C only needs the versioned watched-inbox
input contract (WP-59). Track B should verify that score headings,
instrument labels and fine notation survive in reviewed conductor material
(WP-62). Track A keeps the interaction prototype isolated.

- Detect candidate document edges from contrast and topology. Evaluate a
  grayscale/denoise stage, edge detection such as Canny, line intersection
  and scoring a closed quadrilateral. Separate paper boundaries from staff
  lines, shadows and background edges. An uncertain proposal keeps the
  current frame. Four corners and parallel side adjustments must remain
  manually reviewable.
- Evaluate a four-point projective mapping with inverse pixel sampling.
  Compose frame, deskew, orientation, scale and output canvas before
  sampling to avoid repeated resampling. When a side moves, recompute its
  intersections with the adjacent sides and derive the crop's target aspect
  ratio. Offer a known target aspect ratio when original paper size is
  established. Validate bounds and explicitly expose anything excluded.
- Compare bilinear, bicubic and appropriate antialiasing on thin notation.
  Evaluate undoable presets and adaptive local thresholding for uneven
  illumination. Check that photo mode preserves tonal values, grayscale
  preserves faint marks, and any 1-bit export preserves the reviewed
  geometry. Compression is conditional on visual quality and file metrics.
- Use synthetic fixtures with edge-adjacent staff lines, ties, accidentals,
  dynamics, repeat marks and titles. Include skew, perspective, shadows and
  thin low-contrast lines. Check continuity, aspect ratio, blur, aliasing,
  halos, moiré, uneven sharpness and accidental clipping at preview, saved
  derivative and extracted-PDF stages. A doubtful transform should stay a
  draft and allow manual adjustment or bypass. Evaluate real originals only
  in the approved private acceptance environment.

Piksoft documents the visible feature set. The processing approaches above
are implementation candidates for Notenarchiv.
[TurboScan developer description](https://apps.apple.com/us/app/turboscan-pro-pdf-scanner/id342548956)
[OpenCV geometry](https://docs.opencv.org/4.13.0/da/d54/group__imgproc__transform.html)
[OpenCV adaptive thresholding](https://docs.opencv.org/4.13.0/d7/d1b/group__imgproc__misc.html)
