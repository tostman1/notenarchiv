# Exact source observations

The review detail displays up to 20 distinct historical source versions whose
authoritative full-file SHA-256 and byte size agree with the current BASE source.
A separate warning makes truncation explicit. Source identities remain separate.

For these identical complete sources, a matching physical page index also
identifies the same original source page. Up to 20 corresponding page observations
are displayed. This narrow deterministic relation does not compare different
indices within a PDF, reconstructed PDF page objects, decoded image streams or
rendered pixels. Equal-raster warnings remain a different observation type.

The query is read-only and bounded. It does not reread private PDF bytes, approve
music, substitute an edition, omit pages, merge identities or delete anything.
Neither byte equality nor visual similarity establishes musical identity or
interchangeable editions. Missing page metadata produces no page observation.

`tests/test_duplicate_observations.py` exercises exact hash/size selection,
corresponding page indices, historical preservation, derivative abstention,
display bounds, HTML escaping and unchanged inspection/confirmation state.
