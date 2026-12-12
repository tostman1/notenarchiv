# Local OCR: initial WP-24/25 increment

## Configured abbreviations and uncertain label retention (partial AR-10)

Recognition grammar `v2` matches the parsed instrument name directly against
the existing normalized instrument-alias map after whole-label part/instrument
aliases and catalog names. Numeric, Roman and combined part codes remain separate
inputs. An explicit opposing pitch cannot resolve the alias target or substitute
another variant; whole-label instrument aliases obey this guard as well.
No additional alias index or alias-by-variant construction is required.

Short dotted labels such as `Pos. 2`, `Trb. 2`, `B. Bass` and their compact
spellings remain visible without configured rules. A bounded orthographic filter
(256 characters, two to four tokens, short leading abbreviation) retains text,
not an inferred identity. Native OCR and PDF text observations carry their
existing provenance and no instrument/part IDs; opposing resolved observations
remain conservatively conflicted. Unknown or pitch-rejected abbreviation text
does not infer new part IDs using a filename's known instrument. Independently
resolved filename parts may remain candidate proposals, never assignments.
Unresolved whole filename labels block shorter suffix matches (for example,
`B. Bass 2` cannot fall through to a configured `Bass 2`); configured whole-label
rules retain precedence. Supported pitch tokens such as `F#` and `H#` remain
visible when rejected. Filename/PDF candidate excerpts and the
authenticated group-review UI retain these uncertain labels without approval,
assignment, source or history changes.

Focused evidence: `tests/test_recognition_core.py`,
`tests/test_archive_recognition.py`, `tests/test_part_context.py` and
`tests/test_abbreviation_acceptance.py`. These synthetic tests do not establish
private OCR accuracy, complete AR-10/WP-56 acceptance, NAS or physical acceptance.

## Explicit dismissal of current automatic proposals (partial SC-05 / WP-56)

The review page offers an unchecked, authenticated, CSRF-protected **reject all
current automatic group and region proposals** action, separate from rejecting a
saved assignment and from manually restoring an intact original-page sequence.
It appends an `AutomaticProposalDismissal` identifying the actor, exact archive
file/source version, file revision, source hash, timestamp and opaque set digest.
The digest is recomputed through the existing `group_choices`/`region_choices`
adapters and includes eligible choices, selected immutable OCR row IDs and full
evidence digests (runtime/profile/rules included), and the current publication,
receipt, source and page-geometry closure. No OCR text is stored in the rejection.

Hash-verified source reads run before the SQLite transaction. A no-op revision
update takes the writer lock; the authorized closure and exact set are recomputed
before inserting. Stale evidence or publication changes reject atomically.
Repeated rejection of the same set is idempotent; new sets retain separate history.
Model guards and SQLite UPDATE/DELETE triggers enforce append-only history.
GET presents the exact current rejection and up to ten retained history entries;
automatic materialization controls are hidden for that set. Both automatic apply
services enforce the rejection before application **and under their writer lock**.
New selected OCR evidence or changed source/profile/runtime/rules does not inherit
the old rejection. Evidence without eligible materialization choices has no action.

Rejection does not remove or alter already saved regions, logical pages, content
sequences, assignments, blank/content notes, inspections, approvals, sources,
publication state, bytes or historical references. Manual editor actions and
intact original-page authoring remain independent and available. Focused synthetic
database/security/race evidence is in `tests/test_proposal_dismissal.py`. This is
not complete SC-05/WP-56, full regression/CI integration, private recognition-quality
or hardware/NAS acceptance.

## Explicit manual source-page classification (partial AR-22 / SC-05)

The authenticated version-review page now offers a separate manual decision for
each recorded physical source page: `UNKNOWN`, `BLANK` or `CONTENT`. The checkbox
attesting visual review is unchecked, including when OCR suggests a blank or a
previous manual state exists. OCR/raster uncertainty remains separate evidence;
it never preselects `BLANK` or becomes a manual decision automatically.

An acknowledged, CSRF-protected POST appends a `SourcePageClassification` with
the exact source-page identity, actor, current file revision and source hash.
The latest creation-time/UUID-ordered row is the current manual interpretation;
choosing `UNKNOWN` restores an unknown interpretation without removing history.
The German UI shows at most five newest entries **per page**, with actor, hash
and file revision. Its indexed SQLite window query selects history per page
before bounding it, so a frequently edited page cannot hide another page's state.
Model saves/deletes and SQLite UPDATE/DELETE triggers protect retained history,
including bulk mutations. This follows the existing content-history convention.

Hash-verified CLEAN snapshot reads occur outside the SQLite writer transaction.
A no-op `F(revision)` update acquires the writer without bumping review revision;
database-only publication authorization and the exact operation/intent receipt,
file/source/version/page closure are then reloaded and compared before appending.
Stale requests, changed current source, unavailable bytes and late failures do not
leave classification rows behind. GET only presents forms and retained history.

This is a manual review note, **not output exclusion**: all original pages and
bytes remain intact. No assignment, region, logical sequence, inspection,
approval, source/publication state or export eligibility is changed. Blank/output
exclusion authoring and full AR-22/SC-05/WP-56 acceptance remain outstanding.
Focused synthetic database/UI evidence is in `tests/test_page_classification.py`;
these contracts do not establish representative recognition accuracy, physical
NAS acceptance, full regression or CI integration of this working increment.

## Conservative composite-page evidence

Profile `page-v5` adds uncertain two/four-region hints from explicit native OCR
heading labels and exact-white substantial interior gutters in the owned render.
Every proposed cell requires an independent anchor; the complete partition retains
all pixels. Faint gutter content, crossing/competing anchors, unsupported images
and dimensions alone do not establish a split. Whole-page review validates current
source/rules/runtime/profile provenance and complete normalized partitions before
showing German hints. GET remains read-only. When inspected original geometry is
available, a separate authenticated, CSRF-protected POST requires an unchecked
visual-boundary acknowledgement and saves all two/four cells as unconfirmed
PageRegion revisions. An opaque fingerprint pins the immutable selected OCR row
and its complete digest, exact file/source/receipt closure, original geometry and
boxes. CLEAN snapshot bytes are verified outside the SQLite writer; database-only
authorization and the same current whole-page selection are rechecked under its
lock. Stale inputs or late failures roll back every new region. No musical
sequence, assignment, inspection, approval, omission or reading order is created.
Original/manual regions and history remain intact. The existing editor and intact
original-page workflow remain alternatives; musical ordering, inspection and
confirmation are separate explicit steps. See `region-proposal-foundation.md`.
This closes explicit application only, not general automatic segmentation or
full WP-56 acceptance.

Explicit printed labels for composer, arranger, publisher, clef/notation,
collection/booklet, movement/section, alternative title and printed identifier
yield bounded observations with original text, page and OCR/text-layer method.
Only explicitly labelled values are retained; unlabeled names and copyright text
are not guessed. Conflicting values remain visible. These hints never overwrite
confirmed catalog metadata or establish musical approval.

Compound follow-up: exact known catalog titles/aliases in native OCR lines and
independent PDF text-layer lines are shown as bounded heading observations.
Every source occurrence remains separate, including agreement, opposing works
and repeats; duplicate catalog titles remain ambiguous. OCR coordinates are
selection image pixels, not source-PDF regions; PDF text has `pdf_text` provenance
and no box or invented position. Observations are recalculated only against
matching rule context and never create regions, editions or approval. The current
continuation increment adds explicitly uncertain page groups from compatible
whole-page evidence; complete booklet analysis and optional segmentation remain
separate acceptance work.
Printed heading numbers may be retained alongside an exact known title/alias;
they never establish musical identity. Exact numeric titles take precedence over
prefix stripping, including exact numeric aliases. Explicit `Titel:`/`Title:`
labels resolve only exact known remainders, with full catalog spelling taking
precedence. Repeated song numbers across booklets remain independent. Combined
heading output is bounded to 128 observations, with 2,048 words and 16,384 PDF
text characters; malformed layers or native geometry fail closed. PDF lines
over 1,024 characters after trimming are skipped. Authenticated review shows at
most 16 escaped headings with German provenance and no fake PDF image positions.

Unknown printed titles are a separate identity-free, read-only observation, not
a heading or group boundary. Only explicit `Titel:`/`Title:` labels or `Nr.`/
`No.` followed by a 1–4 digit number and title remainder yield an unverified hint.
Bare `1812 Overture`, `12 March` and unlabeled text never infer an unknown title.
Both native OCR lines and independent PDF text exclude exact known full titles,
aliases, ambiguous equal-title catalog entries and known labelled/numbered
remainders; full numeric catalog titles retain precedence. Repeated occurrences
and independent source provenance remain separate. OCR boxes refer to selection
image pixels, never PDF coordinates; PDF text has no image box. Validation bounds
are 2,048 words, 16,384 PDF-text characters, 256 title characters and 128 constructed
observations, with strict integer pages and finite native numeric geometry.
Authenticated review displays at most 16 escaped hints with page, printed number
and German provenance/warning labels, only against matching catalog rules. It
does not create catalog entries, assignments, regions, inspection, approval or
audit writes. These hints remain independent of known heading/group behavior.
This is partial AR-19/25 evidence, not comprehensive unknown-title recognition
or WP-56 acceptance.

From a published version's review page, **Alle Seiten lokal mit OCR analysieren**
enqueues the existing OCR job. The normal single-heavy-worker runner processes
each source page, publishes progress and supports the existing cancellation UI.
Confirmed unchanged versions may be reanalysed without changing their approval,
musical assignments, inspection or historical exports. A derivative cannot be
silently treated as its original source.

Explicit review-page selections and exact source-folder OCR reuse the same
individual jobs, including cache, progress and cancellation. Folder launches
include available BASE versions in that folder only, not descendants, and may
reanalyze confirmed versions without altering approval. All identities are
validated before enqueueing. Empty or greater-than-100 folder selections are
rejected rather than silently truncated; select bounded subsets in the review
queue. Expected unavailable items are reported separately. The index overview
also offers a separate authenticated, CSRF-protected **Gesamtes Archiv lokal mit
OCR analysieren** action with required explicit acknowledgement. It scans available
BASE versions across all source folders in deterministic creation-time/UUID order,
including confirmed unchanged versions. The query reads at most 101 identities;
empty or greater-than-100 archives reject before batch dispatch or any enqueue,
never launch only the first 100. Larger archives require explicit bounded review
selections or exact-folder launches (without descendants). Launching creates or
reuses individual queued/running OCR jobs, not indexing, inspection, assignments
or approval; source bytes and confirmed history remain unchanged. This bounded
launch completes this manual-launch increment, not full WP-24/25/56 acceptance.
Indexing can explicitly request OCR for new/changed
publications through its checkbox or `index_archive --request-ocr`. Backend/CLI
default is off; the unbound UI initially selects the option. Scheduling is atomic
with the index-entry publication checkpoint, uses separate durable OCR jobs, and
does not reanalyse unchanged publications or change their approval. Filename
confidence never suppresses requested OCR. See `INDEXING.md`.

Only verified byte-identical CLEAN publications are read. The processor stages
private copies, applies the exact original page geometry and renders at the
configured 100–300 DPI. OCR runs even when a text layer exists. Tesseract 5.5.2-r0
and German/English language packs are pinned in the Alpine container. LSTM-only
OCR uses at most two OpenMP threads, 384 MiB process memory and 60 seconds per
page. PDF processing retains its independent pixel/output/CPU limits. No text
is sent externally or included in subprocess logs.

The CLI uses the existing owned process runner, not pytesseract's second
subprocess lifecycle. This small implementation choice preserves the existing
process-tree containment, cancellation and uncertain-cleanup contract; it does
not replace the approved local Tesseract technology or queue. No Python OCR
dependency is necessary. Native Windows OCR runtime distribution is not supplied
by this increment; native Windows storage writes remain disabled.

Immutable page evidence retains original hash, source page, region bounds,
orientation/revision, recognized words and rendered-selection pixel boxes,
OCR confidence, PDF text, rule version and runtime/profile identity. Reanalysis
reuses matching committed page evidence; changed rules, source, geometry or
profile produce a different cache context. Worker metadata commits remain fenced.
PDF text and raster OCR are compared independently. Contradictory known works,
instruments or part numbers remain conflicts with no proposed playable parts;
readable known text-layer metadata may supplement unresolved OCR without approval.
The installed Alpine package database additionally binds the native dependency
closure to the cache runtime identity. Restart recovery under the existing
exclusive worker authority removes only recognized owned unmarked scratch files.
An active or unsafe abandoned scratch workspace blocks further OCR pending ownership review;
uncertain process termination never proves cancellation or permits cleanup.

Selected-page/rectangle jobs use the same queue and immutable evidence model.
The queue stores a zero-based physical page and normalized top-left displayed
rectangle; the worker converts all four corners through the original CropBox,
rotation and UserUnit into canonical physical PDF points before processing.
Only that selection is OCRed. Whole-file and selected jobs are separately
idempotent; equivalent exact processing contexts reuse committed evidence.
Selections do not create musical regions or alter original page sequences.
The isolated PDF worker extracts only text geometrically inside the clipped
logical canvas, so outside headings cannot contaminate selected text evidence.
Native block/paragraph/line identities preserve side-by-side headings; legacy
word evidence retains its conservative geometric grouping fallback. Profile
`page-v5` separates prior cache contexts, including earlier grouping/extraction
and incorrect rotated-canvas text bounds, and adds owned-render raster evidence.
Native text clipping uses unrotated
MediaBox/CropBox intersection coordinates, not displayed rotated dimensions.
Rule fingerprints include identity mappings as well as normalized labels, so
retargeting aliases or adding another equal-title work invalidates cache context.

The existing review selections allow manual correction/rejection/inspection;
OCR suggestions are never approval. Review exposes the exact selected source
image through an authenticated, no-store endpoint that verifies the publication
and source hash again. Image rendering shares the bounded preview process lock;
foreign-version evidence cannot be read through another source's URL. OCR word
confidence describes recognition, not musical approval. Independent multiple-work
observations, conservative continuations and graphical segmentation now have
separate synthetic coverage; representative booklet recognition accuracy is not
established by these contracts.
The subsequent region-editor batch adds explicit **unconfirmed** rectangle saves
from the same source viewer. These are separate from transient OCR selections:
the archivist deliberately saves a new stable region, or loads a saved region
and appends a revision. The service requires retained original page geometry,
verified BASE bytes, current file/version pins and the expected region revision.
It rechecks publication availability under the SQLite writer fence. Missing
legacy original geometry is rejected rather than silently reconstructed.
Saved regions are bounded to the latest 20 on the review page; selection stays
disabled during PDF initialization/rendering. Saving never creates musical
assignments, inspection, confirmation, logical editions or new export eligibility.
Prior region revisions and historical logical-page pins remain unchanged.
Manual reordering, merging, sequence preview and separate musical confirmation
were integrated in subsequent editor increments. Conservative automatic boundaries
and explicit unconfirmed application supplement them; comprehensive compound
recognition accuracy remains unverified. Proposals never substitute for explicit
revision/inspection/confirmation workflows.

WP-27 published-byte integrity is a separate implemented read-only workflow;
WP-28 representative DS224+ measurements remain independently gated.
The German manual plan must not infer recognition accuracy from synthetic tests.

## Conservative automatic page grouping (in progress)

Known sole work headings may anchor an uncertain group of consecutive analysed
pages. Missing headings are a possible continuation, not proof; repeated same-work
headings may support a continuation. Exactly one resolved OCR heading and one
PDF heading agreeing on work identity and printed number may anchor a sole-work
group, without removing either observation. This does not prove musical identity
or approve content. Same-source repeats, additional occurrences, differing printed
numbers, opposing works and any unresolved ambiguity keep the page separate;
ambiguous candidate sets are never collapsed or narrowed. Missing analysis,
selected rectangles and different runtime/profile/rule contexts break coverage.
No A3-size inference, automatic region creation, assignment, inspection or approval
is performed. The original booklet can still be used intact. Only a validated
exact-white raster without OCR words or independent PDF text supplies an uncertain
standalone blank proposal; all other pages remain unknown, not cover-classified.
An empty OCR page without valid raster evidence may remain an uncertain
continuation. Absence of words alone is not blank classification or omission.
The shared selector scans at most 500 newest rows, one row at a time, stopping at an
8 MiB serialized-processing budget. The crossing row is loaded and serialized
before stopping; this budget is not a hard peak-memory ceiling.
Instrument/part observations compare native OCR lines with independent PDF text.
Opposing known variants or nonempty part sets remain conflicts, never a union;
an explicit combined `II/III` label is one identity. Same-work headings with a new
explicit part start a fresh uncertain group. Missing repeated headings/context
may continue it, but a heading-less new part never inherits the previous work.
An instrument-only repetition of the same variant retains the prior compatible
explicit part set; missing part numbers alone never split the group. Ambiguous
explicit instrument labels cannot silently bridge an active known part: without
compatibility proof they form a standalone conflict proposal and reset context.
Malformed context leaves a coverage gap. A leading physical page with instrument
evidence but no work heading supplies a separately displayed `cover_hint`, not a
cover classification. It may provide uncertain context for following headings;
opposing explicit context stops inheritance. No catalog or assignment is changed.
Matching explicit page observations replace inherited cover provenance; later
work groups do not inherit that now-explicit previous-work context. Rows complete
instrument validation before selecting a runtime/profile or reserving their page,
so an invalid newer row cannot suppress valid older compatible observations.
This increment does not close automatic segmentation, comprehensive unknown-title recognition,
full WP-56 acceptance.
Explicit exact-folder and whole-archive OCR launches are available separately,
bounded to 100 versions with oversize rejection rather than truncation.

## Owned raster observations and resource acceptance preparation

Profile `page-v5` inspects only the owned RGB8/filter-zero PNG render, with bounded
streaming decoding and cancellation checkpoints. Exactly white pixels yield a
`blank_candidate`; even a faint nonwhite pixel prevents it. Equal dimensions and
pixel digests identify equal rendered rasters, not identical PDF bytes/pages,
musical works or interchangeable editions. Any independent PDF text or OCR words
oppose a white raster regardless of confidence. Unsupported or malformed images
provide no raster evidence, while ordinary valid musical observations (including
legacy rows without raster fields) remain usable. The review page now displays
German read-only blank, text-conflict and equal-raster warnings with source-page
navigation. White/text conflicts retain ordinary work/instrument/group evidence.
Equal dimensions and digests within the selected runtime/profile context produce
warnings only, including equal white rasters; all pages remain present. Review and
grouping use one shared scan with strict page integers, source hash, current rules,
whole-page box and upright orientation gates. Invalid ordinary evidence cannot
reserve its page or pin the runtime/profile context before validation. No omission,
assignment, region, inspection or approval is persisted. This is partial AR-22/
WP-56 presentation, not general blank/duplicate classification acceptance.

`scripts/ocr_smoke.py` exercises actual container OCR on synthetic inputs,
including blank-raster, repeated-render and cache-closure contracts. Local mocked
tests are not native OCR accuracy measurements. `wp28-ocr-acceptance.md` prepares
separate synthetic/container, authorized private DS224+ and Windows acceptance
lanes; no actual NAS throughput, memory or quality measurement is claimed.

## Explicit whole-page group application (WP-56 increment)

The authenticated review detail page offers a separate CSRF-protected form for
each eligible automatic group. An archivist explicitly chooses an active content
edition, enters its current proposal revision and acknowledges saving all shown
pages. OCR never chooses the edition or changes catalog/legacy assignments.
Only sole-known-work groups anchored by a heading and allowed continuation reasons
are eligible. Blank, unidentified, compound/ambiguous, part-conflicting and
white-raster/text-conflicting groups retain the manual intact-page fallback with
no automatic omission or splitting. Combined part labels remain one observation,
not several assigned or extracted parts.

GET and POST share the bounded selected rows and group adapter. The opaque
fingerprint pins source/file identity and revisions, hash, current rules,
runtime/profile, headings, instrument observations, group context and immutable
selected OCR row IDs/content. POST recomputes it, verifies publication bytes
before the short SQLite writer transaction, then rechecks current publication
receipt/source closure, selected evidence and active edition under the writer
lock. The existing whole-page sequence service creates upright logical revisions
for every group page in original order and an unconfirmed edition revision.
Stale editions, source/file state, OCR or tampered choices roll back all logicals
and references. Existing originals, regions and content history are preserved;
application records no inspection, confirmation, approval or RAW writes.

Synthetic coverage is in `tests/test_group_proposal_application.py`, including
authenticated CSRF POST, excluded-group alignment, stale identities, post-read
race guards, combined parts and mid-reference rollback. This is a bounded WP-56
increment, not full compound ingestion/editor or private NAS acceptance.

## Installed desktop OCR inventory

The desktop profile resolves OCR at the sibling of the installed app directory:
`<install>/app` contains the Django source and `<install>/ocr` contains its private
reader. Within `ocr`, package `bin/tesseract.exe`, optional adjacent DLLs,
`tessdata/eng.traineddata`, `tessdata/deu.traineddata`, and
`tessdata/configs/tsv`. Keep third-party notices alongside the installer or
outside the `ocr` payload directory. The NAS package paths remain separate.

Generate `ocr/manifest.json` as UTF-8 JSON with these exact fields:

- `version` is the integer `1`.
- `platform` is the string `windows-x64`.
- `files` is an object keyed by the exact forward-slash paths relative to `ocr`.
  Include each payload file. Each value has integer `size` in bytes and
  `sha256` as 64 lower-case hexadecimal digits. Optional DLL names use lower-case
  letters and ASCII digits, dots, underscores, plus signs or hyphens.

The verifier expects a fixed NTFS installation, the exact file and directory
inventory, single-link regular files and byte-exact checksums. The manifest is
limited to 32 KiB and 32 entries. Each payload file is limited to 64 MiB with
128 MiB allowed in total. The worker keeps the read pins through processing.
This manifest checks the installed tree against the package. Authenticate the
installer and its approved build inputs independently before redistribution.
