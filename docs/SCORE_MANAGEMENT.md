# Conductor score management — production contract

Owner authorization: 2026-12-07, DEC-19. WP-62 applicable software acceptance is
verified and integrated through PR #133; manual/private/physical gates remain open.
This contract is accessible to the independent prototype; simulations are not
production behavior and the prototype branch is not a production dependency.

## Identity, recognition and review

Reuse source documents/pages/regions, ordered logical content, immutable content
editions, explicit inspections/confirmations and publication/history contracts.
An edition represents either a playable part or conductor material, never both.
Existing instrument and Direktion records remain unchanged. Reviewed creation of
an explicit score edition is required; no silent migration or reclassification.

Roles: full score, condensed/short score, conductor/direction part, study/miniature
score, piano reduction, other/unresolved. Independently retain optional notation
completeness, usage, original designation, concert/transposing/unknown pitch,
movement coverage, work/arrangement/edition and physical geometry. Miniature size
does not imply reduced notation. Preserve source and approved derivative identity.
RAW is read-only; CLEAN remains an independent byte-identical hash-verified copy.

Recognition combines bounded printed role labels, configured aliases, spatial
instrument groups, repeated systems/headers, continuity and geometry. Filename,
ambiguous Direktion, staff count or size alone cannot classify a score. Piano,
organ, percussion and duets are counterexamples. Preserve raw PDF-text/OCR evidence,
provenance and uncertainty. Score labels must not assign the document to its first
instrument, create part availability, works per staff or extracted voices. No OMR.
Manual correction precedes visual approval; recognition never grants confirmation.

States remain distinct: indexed source, recognition proposal, reviewed sequence,
inspected revision, confirmed revision, withdrawn/unavailable input, historical pin.
Combined score/parts, multiple scores, movements/volumes/covers/blanks/A3 reuse
explicit reviewed segmentation and ordering. Never split stacked musical systems.
Gaps, duplicates and order conflicts are hints, not automatic discard/reordering.

## Catalog, projects and viewer

Expose score role/availability filters and arrangement edition choices. Archive
preferences plus project/occurrence overrides select confirmed exact-arrangement
editions. Never silently substitute reduced/unrelated material or replace an
unavailable explicit choice. A score never satisfies a playable individual part.

Separate multiple conductor assignments refer to members or guests without
changing normal instruments. Dual conductor/musician participation is valid.
Use the common project list and numbering only. Saved type/edition preferences,
independent conductor completeness/preflight, missing acknowledgement/placeholders,
individual reading/print outputs and selected-work/page excerpts are required.
Missing scores must not block ordinary musician exports.

Reuse authorized viewer/downloads, logical page navigation, thumbnails, zoom/fit,
view-only rotation and expanded reading. Show movements, editions and source versus
derived identity. Never print project numbers on music pages. Use existing UI,
not a broad production redesign or prototype merge.

## Printing and historical replacement

Default reading preserves complete content, order, orientation and geometry.
Default printing preserves original dimensions, one original page per sheet;
no implicit marchbook normalization, pairing, crop, reduction, booklet or native-A3
splitting. Explicit compatible existing templates support margins, binding,
simplex/duplex/booklet and scaling. Show actual scale and significant reduction
warnings for A3-to-A4/custom sizes. Preserve vectors where supported.

Pin revisions, hashes, order, orientation, geometry, actual scaling, template and
composition/imposition manifests. Historical replay ignores current preferences.
Replace complete original physical sheets including original duplex backs using
the original manifest, never consecutive PDF indices. Updated editions require
PR-129 compatibility (count, geometry, boundaries, parity, binding, shared content).
Unverifiable folded/cut-stack insertion offers an explicit excerpt or full reprint.
Output integrity, input availability and regeneration remain distinct. DEC-15
recovery and DEC-18 physical-printer deferral remain binding.

## Acceptance obligations and current limits

Implemented foundation: explicit immutable score metadata, reviewed content reuse,
bounded printed-label/catalog-instrument role proposals, archive preferences,
separate conductor assignments and project/occurrence choices, common-list preflight,
reading/original-size print authorization, historical input pins, catalog filters
and the shared viewer. The integrated observation layer retains uncertain spatial
instrument-label, repeated-header, movement-label and page-continuity hints without
extracting parts. Historical page excerpts preserve exact published geometry.
The current history increment adds explicitly visually reviewed movement boundaries
on an exact historical reading artifact: label, ordered page indices, actor and
artifact hash are immutable. Coverage metadata and OCR labels never infer these
boundaries. Selection retains original order and rejects overlapping boundaries.
Original-size and sequential-template replacement planners compare recorded faces,
full source geometry and actual placement matrices; the conductor replacement
workflow and supported worker acceptance remain under verification.
See [wp62-acceptance.md](wp62-acceptance.md) and PROGRESS.md for actual
evidence; the rest of this contract is the approved target, not simulated success.

Synthetic scenarios: 1 many-label full; 2 transposing full; 3 concert full;
4 condensed; 5 ambiguous Direktion; 6 miniature; 7 piano/organ negatives;
8 score followed by parts; 9 repeated-header movements; 10 gaps/duplicates;
11 equal title/different arrangements; 12 multiple approved editions;
13 preference/override; 14 missing nonblocking; 15 dual conductor/musician;
16 native A3; 17 explicit A3-to-A4 warning; 18 custom geometry;
19 replay after preference change; 20 duplex sheet replacement;
21 incompatible updated excerpt; 22 no part availability; 23 unchanged bytes;
24 legacy catalog/snapshot compatibility. Exercise actual DB, worker, PDF and
export boundaries where relevant, not mocked happy paths alone.

These are obligations, not passing-test claims. Private OCR quality, NAS/scanner
performance, physical printing and owner acceptance remain separate. The local
Windows runtime lacks Docker/Tesseract; no unauthorized installation or native
Windows managed archive-write enablement is permitted.
