# WP-40d scan assessment and technical UX follow-up

## Review workflow

Open **Scanqualität und Ähnlichkeit prüfen** from a CLEAN source's review
page. Request analysis for the selected range. On returning from the job,
check the reviewed page count, warning text and sample measurements. Follow
page links to the existing full PDF viewer. Byte identity, similar document
structures and possible repeated pages are displayed separately. Use the
existing explicit page classification and archive review controls for
disposition. Observations do not remove pages, approve or merge editions,
set preferences, change the index, or contribute to export resolution.

The worker verifies the exact immutable CLEAN bytes and runs on demand.
No automatic assessment is required for indexing, OCR, confirmation or
watched-inbox ingestion. Each algorithm-versioned cache row pins the source
version and physical page index. Identical bytes can reuse measured evidence
after verification. Repeated and interrupted work skips completed rows.
Unsupported pages and rendering timeouts after verified parser termination
are shown as unassessed, and the worker continues with later pages. Scratch
with uncertain parser ownership blocks further assessment until resolved.
RAW, CLEAN and historical
derivatives remain separate from this cache.

## Algorithm and limits

- The isolated renderer samples up to a 960-pixel edge. Page measurements
  include physical dimensions and PDF rotation/frame. Effective source DPI is
  estimated only for a single top-level image covering at least 80% of the
  effective page. Vector, nested, tiled and complex pages may have no DPI estimate.
- Brightness percentiles over small tiles measure background spread and possible
  shadows. Local traces measure coverage, edge proximity, margin imbalance,
  contrast and edge softness. Isolated mark measurements downweight connected
  notation. The existing five-line projection provides bounded skew evidence.
  Soft edges or abundant isolated marks withhold a skew estimate.
  Even a white sample can hide marks too small to render. Density alone does not
  indicate noise, and the measurements never produce a musical-readability score.
- A 64 × 96 grayscale ink fingerprint normalizes margins, background and
  confident small skew. Indexed ink aspect and position bands narrow the search.
  A smooth difference estimates structural similarity. A second comparison
  retains more detail after a small translation. The final gate compares the
  residual after subtracting the mean ink per horizontal row, keeping dense
  staff patterns from overwhelming differences in local marks. The displayed
  percentages are changes in normalized sample pixels. This computation
  affects only comparison evidence. The search uses up to four anchors,
  32 hits per anchor, eight comparison documents and 16 within-document
  repetition observations per review range. Pages at different positions can
  signal a gap or change in order. Only equal-length documents with all pages
  aligned in the reviewed range and no known metadata conflict get the full
  ordered-structure label. All remain proposals.
- The cache is incremental in selectable 80-page ranges within the existing
  500-page PDF limit. At full coverage the raw fingerprint payload is at most
  about 2.93 MiB per document, plus metadata and SQLite storage. It reuses the
  single heavy worker and existing parser isolation. A parser invocation has an
  18-second wall limit, a 12-second CPU limit where enforced by the host, a
  256 MiB parser memory budget and a 4 MB output limit. Each worker attempt checks
  a six-minute range budget between pages. Multiple bounded attempts can resume.

Close instrumentation, corrected notes and pencil marks can appear similar
at this resolution. Severe crops, warps, quarter-turns, mixed selections and
poor scans can miss matching buckets. Repetitions within a range are sampled.
When the search reaches a cap, other candidates can remain undiscovered.
Only authoritative catalog, notation and score metadata supplies a known
role or assignment conflict. The existing reviewer resolves uncertainty.

## UX-101 and technical UX-102

Read-only reproduction used the pinned prototype at
`57d1f3bd5f5371ad135e038fa816efb2a7657a03`. Both pages of synthetic
`IMG_0421.pdf` were rendered at 100 dpi through the production PDF renderer.
The count below is dark pixels in the outer four columns within the middle
64% of page 1. Page 2 gave the same counts.

| Prototype operations | Raster dimensions | Left / right edge pixels |
| --- | --- | --- |
| Identity | 827 × 1170 | 0 / 0 |
| Rotation −2.8° alone | 827 × 1170 | 0 / 0 |
| Scale 125% alone | 827 × 1170 | 270 / 145 |
| Contrast 112% alone | 827 × 1170 | 0 / 0 |
| Crop 2% alone | 794 × 1123 | 0 / 0 |
| Combined | 794 × 1123 | 212 / 214 |
| Region covering the staff area of the combined result | 794 × 955 | 115 / 165 |

Prototype scaling multiplies page operations around the center while keeping
the PDF media dimensions fixed. It clips staff ends before the separate crop.
The reported settings use full-frame corners, so the prototype's optional
piecewise-affine corner warp is not on that path. Production's existing safe
crop trims white space and its deskew expands the raster. The prototype's
fixed-canvas defect was not reproduced in the production controls.

The additional production workflow proposes a paper frame only with a
coherent bright interior and darker surround on all sides. It leaves the
current frame active until an operator enters reviewed corners. A validated
convex four-corner frame, manual rotation and aspect-preserving canvas fit
form one inverse projective sampling step. Color is the default, with optional
grayscale for a reviewed frame. Existing background-only tonal corrections
remain opt-in. The new transform is page-specific. The preview and derivative
share the processing function, with a retained page receipt that records
source corners, output geometry and the inverse map. The original source
region coordinates remain independent of derivative PDF points. Existing
pending or confirmed derivatives keep their prior version and evidence.

Tests measure edge staff span and colored annotation pixels through preview,
saved PDF, explicit region extraction and generated PDF. They also exercise
mixed source dimensions, invalid quadrilaterals and a perspective transform.
Automatic proposals are limited to clear rectangular silhouettes. The manual
frame accepts numeric corner coordinates. A graphical corner/edge editor,
adaptive binarization and publication of processed compound content are
separate work. UX-101, UX-102 and UX-103 in the archived register remain
unchanged.

## UX-103 and representative evidence

The deterministic corpus covers exact file duplicates, JPEG recompression,
resampling and placement on a scan canvas, slight rotation, brightness,
changed margins, incomplete documents, reordered and repeated pages, a
corrected mark, added handwriting and different note patterns. A confirmed
part in another clef/transposition stays separately usable even when the
visual samples agree. The fixtures include dense and sparse notation,
faded and blurred marks, blank and nearly blank pages, edge contact, shadow,
low effective image density, mixed sizes, native A3 and a small-format
collection with analysis past page 80. The paired image tests quantify
changes in small markings. They do not establish reliable detection of
every single musical change.

An adversarial synthetic check held staff layout and page structure fixed
while varying the notes. All 66 distinct page pairs passed the original
structural gate. The additional residual comparison rejected all 66
while retaining 12 JPEG copies and 12 resampled JPEG copies. A change to
one small mark can still appear as a proposal. Review of the actual pages
and authoritative edition metadata remains necessary.

Both optional unmodified public scores in the archived prototype manifest
matched their pinned SHA-256 values before read-only use. Two sampled pages
each of the US Marine Band full score of Sousa's *The Loyal Legion* and the
historical John Church condensed score of *El Capitan* matched their
corresponding 960-pixel JPEG-rasterized photos. Structural difference was
2.34–8.30% and detail difference 4.28–19.99%. The first dense full-score
sample drew background and soft-edge hints. Neither full-score sample
drew an isolated-mark or low-coverage hint. One condensed sample flagged
ink near the edge. This is a spot check, with no files added to Git.

## Windows development measurements

One 24-page, 1,023,820-byte synthetic JPEG-in-PDF sample took 18.83 s,
including inspection, isolated rendering and measurement. The parent
Python process peaked at 171.7 MiB working set, including imports and
the benchmark's in-memory SQLite fixture. The parser is independently
bounded. A thousand fingerprint comparisons took 1.76 s. In a separate
in-memory lookup microbenchmark with the same version/aspect/centroid
index and range shape, 1,000 lookups took 18 ms at 1,000 rows and 17 ms at
100,000 rows. Both capped at 33 rows, including the overflow sentinel.
This microbenchmark excludes document eligibility joins and PDF rendering
and does not establish end-to-end scaling across an actual archive.

The thresholds are review heuristics. The range and search caps trade recall
for predictable work. DS224+ runtime, representative privately held scans,
manual paper-edge and notation acceptance and a wider false-positive survey
remain open. No Track C interface or job dependency was added. Coordinate
migration numbering with other tracks before serialized integration. The
feature branch is based on Main `46fbdae602db24ba1171d540ee1784ecb691b032`,
verified by [Main CI 47898313310](https://github.com/tostman1/notenarchiv/actions/runs/47898313310).

## Delivery review

The cumulative review covered the diff from verified Main through
`98474b46a88633426ca337cb044bb4234b817c07`. PR #134 was clean against
that Main and [run 47922982477](https://github.com/tostman1/notenarchiv/actions/runs/47922982477)
verified that exact checkpoint. PR #135 was open and its changes were
documentation only. Recheck Main and shared migration dependencies after
the Track B integration window is explicitly released.

- Visual matches are bounded and advisory. The review found that a shared
  confirmed assignment could hide an additional distinct assignment. Compare
  confirmed identity sets when both are available, including partial overlap.
  The regressions cover a combined part, a second clef/transposition and
  confirmed playable content with its own reviewed revision and no whole-file
  assignment. Advisory evidence checks the current confirmation and source
  reference. If a per-source metadata bound is exceeded, a partial identity
  set cannot establish a full ordered match or a confirmed identity difference.
- Analysis reads verified CLEAN bytes under the existing parser and worker
  limits. Cache reuse requires the exact source identity or matching byte
  hash and size, plus the algorithm version. Partial ranges can resume.
  Unknown parser ownership leaves scratch for explicit recovery.
- The authenticated entry uses the existing authorized preview source and a
  CSRF-protected POST. Findings have no path to alter raw documents, decide
  a disposition, or confirm an edition. A separate reviewer sign-off and
  Track D integration authorization are still required.
- Manual frame coordinates and the inverse mapping are versioned with the
  derivative. Existing tests measure edge notation through rendering and
  extraction. They leave processed compound publication outside this contract.
- The intermittent Windows source-reader access-denied error passed isolated
  reruns on both branches. Its cause remains unknown.
