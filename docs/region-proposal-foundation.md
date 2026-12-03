# Conservative region proposal foundation

`core.region_proposals.propose_regions` is a processing foundation, not an
integrated segmentation feature or a completed WP-56 acceptance gate.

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
missing/crossing anchors, late PNG corruption and cancellation. Integration with
versioned OCR evidence, provenance/cache closure, review presentation and explicit
unconfirmed region materialization remains pending. Private representative music,
physical scanner/NAS and native Windows writable acceptance remain separate.
