# Scan-processing follow-up

The stacked branch `codex/track-d-scan-processing` starts at WP-40d delivery
candidate `f45b0fe8db18331930b601a979d83f1bf7c966d2` in PR #134. The archived
prototype reference is `57d1f3bd5f5371ad135e038fa816efb2a7657a03`.

## UX-101 per-page processing

The existing authenticated preview and worker accept an optional `pages`
map keyed by one-based page number. Each entry supplies normalized TL–TR–BR–BL
corners, four parallel edge offsets, rotation, target millimetres, padding
millimetres, tone and the bilevel choice. Positive offsets move the edge
inward along its normal in normalized source coordinates. Shifted lines are
intersected and the resulting quadrilateral is validated again. Cropping
uses the reviewed frame. An explicit width and height define target aspect,
and the transformed frame fits the bounds with white padding. Full frame,
zero angle and padding, and an unspecified target preserve the native media
size, including A3. This path has algorithm identity `reviewed-scan-pages-v1`.

The preview identifies its source hash and page. The receipt includes input
and output raster dimensions, output media size, reviewed source frame and
its output corners. Both projective maps use continuous top-left pixel
coordinates. The output-to-source map stores eight Pillow coefficients with
an implicit last coefficient of one. The source-to-output map stores nine
homogeneous coefficients. The saved receipt is attached to the enhancement
request and its hash-verified PROCESSED file. Use the derivative's PDF
dimensions for conversion to its physical points. Logical region order and
print placement are separate operations.

Color is the default. Grayscale, normalization, contrast and the thresholds
are opt-in. The adaptive threshold uses a reduced grayscale raster, a 5 × 5
max filter and smoothing to estimate local paper brightness. It retains
pixels at least 12 intensity levels darker than the estimate. The global
threshold is 192. Both threshold modes allow retained gray values or
explicit one-bit image output. Very faint ink and abrupt shadows can still
be altered. Compare against the original and choose a gentler mode before
confirming the pending derivative. The graphical editor is deferred.

### Windows development measurements

One 850 × 620 synthetic faded scan with a horizontal illumination gradient,
thin staff lines and a light edge mark. Median of seven in-memory processing
calls, excluding parser and encoding. Sizes are actual one-page PDFs.

| Tone | Bytes | Median ms | White pixels in shadow sample |
| --- | ---: | ---: | ---: |
| Color | 14,535 | 1.10 | 0 |
| Grayscale | 6,005 | 1.64 | 0 |
| Normalize | 9,104 | 4.50 | 0 |
| Contrast | 6,509 | 2.13 | 0 |
| Global one-bit | 1,635 | 2.67 | 0 |
| Adaptive grayscale | 2,910 | 5.27 | 2,520 |
| Adaptive one-bit | 1,977 | 5.34 | 2,520 |

Both one-bit modes retained 1,666 staff pixels in the two sampled rows.
Adaptive also retained the tested light edge mark and cleared all 2,520
shadow-sample pixels. Tests compare rendered preview and saved PDF pixels,
native A3 media, coordinate round trips, mapped region extraction and
a generated PDF. Existing parser, pixel and per-document limits apply.
Private music acceptance and DS224+ runtime are separate checks.

The Windows focused run passed 24 cases, including Chrome, with three
POSIX-only skips. An isolated Ubuntu 24.04 WSL run passed 57 focused cases,
including worker save-and-review of an adaptive one-bit derivative, recovery
of a legacy publication, and manual page classification history. The tests
verify that original RAW and CLEAN bytes remain unchanged. The dense A3
rendering and mapped region extraction are covered in the Windows focused
suite.

## UX-103 review and disposition

Assessment shows the latest hash-bound manual page classification with
candidate evidence. The existing review form records classifications and
keeps their history. Paired source links support repeat inspection.
Selecting which pages are used takes a separately reviewed ordered content
sequence. There is no automatic retained-page recommendation.

## UX-102 processed compound

The [DEC-20 binding](processed-content.md) implements the derivative page and
selection contract on a stacked branch. The analysis below records the
CLEAN-only contract at this processing checkpoint. The later Track B preflight
correction enabled the simultaneous compound checks recorded for DEC-20.

`ContentReference.validate_input` requires a BASE file and exact source
version. Logical and saved region bounds are points on that source page.
Proposal preview checks the same publication and revision. Project and score
export pins serialize source page identity and bounds alongside the file
hash and root. Substituting a perspective-corrected PDF would change the
meaning of those coordinates and invalidate historical references.

The worker can publish a PROCESSED derivative for separate review and ordinary
part confirmation. Full processed compound publication needs an approved
shared binding. One approach is an immutable derivative-page record pinned
to the enhancement result, original source page, exact derivative hash,
page geometry and reviewed region. A versioned manifest would identify
either the established CLEAN coordinates or the reviewed derivative
coordinates. Legacy previews and exports would keep their original schema.
The decision also needs a recovery contract and coordination with the
score and archive owners.

The Linux archive-history regression publishes a neutral, byte-identical CLEAN
copy with a faint part and dense A3 score, confirms each CLEAN content edition,
and creates real project and conductor exports. It then publishes a pending
adaptive PROCESSED variant. The worker verifies the derivative, preserves both
existing export bytes and pins, and rejects a PROCESSED substitution under the
CLEAN content-reference contract. RAW and CLEAN bytes remain identical.

This regression authorizes the project export before confirming the score
edition. Trying project preflight after both editions exist reproduced an
existing project defect. `ResolutionSession` adds a score edition's
`None` part to its part cache and `dependency_payload` attempts to serialize
it as a model. Both functions are identical to the verified Main baseline.
Track B coordination is needed for simultaneous mixed-role preflight.
