# Conservative region proposal foundation

## OCR evidence integration

Profile `page-v5` stores review-only candidate partitions using the same owned
page/selection render. Only explicit `Titel:`/`Title:` or `Nr.`/`No.` native OCR
lines supply independent anchors; unlabelled text and PDF text without rendered
geometry do not. Cache profile invalidation prevents old evidence from claiming
the new detector. Whole-page review shows only compatible selected evidence and
validates a complete, non-overlapping Cartesian partition before display.

The German review hints preserve all original pages and propose no musical
identity or reading order. Explicit saving through the manual editor or current
fingerprinted partition action remains separate from musical ordering and
inspection/confirmation. Comprehensive representative scan accuracy is not
established by this step.

`core.region_proposals.propose_regions` is a processing foundation with review
evidence integration, not a completed WP-56 acceptance gate.

It accepts only the bounded owned RGB PNG encoding and explicit rendered-pixel
heading anchors. Two or four rectangles are proposed only when substantial
exact-white interior gutters separate independent anchors in every rectangle.
Competing gutters, crossing anchors, faint gutter content, unsupported images
and unanchored portions cause abstention. Page dimensions alone never split a
native A3 music page. Rectangles cover the full selection without omitting gutter
pixels; they are normalized selection coordinates, not original PDF geometry.

Candidates are immutable and uncertain. Tuple order is presentation order only,
not a confirmed reading sequence. This module performs no persistence, source
write, musical assignment, inspection, approval or export.

The parser shares validated bounded row streaming with raster inspection.
Additional memory is bounded by one row plus width/height occupancy arrays;
cooperative cancellation propagates. These are implementation bounds, not
measured NAS performance or music-recognition quality.

`tests/test_region_proposals.py` exercises two/four partitions, full coverage,
blank/single-anchor abstention, faint pixels, malformed/oversized anchors,
missing/crossing anchors, late PNG corruption and cancellation. OCR producer,
partition validation and current-evidence read-only UI have focused regressions.
`tests/test_region_proposal_services.py` covers explicit unconfirmed application,
current immutable evidence/geometry/receipt pins, atomic stale/late-failure rejection
and authentication/CSRF. Private representative music, physical scanner/NAS and
native Windows writable acceptance remain separate.
