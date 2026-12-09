# Processed musical content under DEC-20

The archive keeps the original SourcePage and its version as provenance.
ProcessedPage adds the exact published enhancement and its applied file
operation, derivative SHA-256, verified PDF media bounds and a digest over
the source hash, algorithm, configuration and page receipt. The enhancement
result supplies both projective maps. The binding is created after checking
geometry evidence against the exact derivative. Pages require a versioned
projective receipt. For a legacy derivative, create and review a new
derivative with explicit per-page settings. Existing whole-file approvals
and legacy export pins keep their original interpretation.

ProcessedSelection attaches derivative PDF-point bounds to a fresh logical
revision. A mapped proposal also retains the original region revision.
Mapping follows source display coordinates, the reviewed projective frame
and output raster dimensions. It rejects clipped regions or an invalid
round trip. The enclosing output rectangle can contain additional material
after rotation or perspective correction. Inspect it on the derivative and
use a directly selected rectangle if necessary.

Existing ordered manifests retain their original canonical hash. An ordered
manifest containing processed selections adds the selection UUID to those
occurrences and uses content-sequence-v2 for its fingerprint. Export inputs
use confirmed-content-inputs-v2 or confirmed-score-inputs-v2 when they
include a processed selection. Version 1 entries preserve their shape.
The loader checks the exact relational occurrence, explicit coordinate-space
schema and bytes at the pinned publication path. Later whole-file decisions
can affect new eligibility where the existing snapshot guards permit them.
Historical pins continue to use their original applied operation. A new
processing request creates another artifact and cannot update previously
bound selections. New proposals require bindings to the current publication;
when canonicalization changes the operation, review a fresh selection.

## Review

Open the processed PDF under archive review and choose **Inhalt aus
bearbeiteter PDF vorschlagen**. Choose an existing part or score edition,
enter its latest revision number and supply an ordered array of up to 500
selections. Follow the source review link to create an edition if needed.
`{"page":1}` selects an entire derivative page. A `bounds` array uses
left, bottom, right, top coordinates in derivative PDF points. `map_region`
uses the original region revision UUID for that same source page.

The proposal viewer uses the exact processed file, then the existing
inspection and confirmation forms. A pending derivative may be inspected
and its specific musical revision confirmed. Full-file approval remains a
separate workflow. An unconfirmed proposal is ineligible for new outputs.
Whole-page expansion of a region uses the established full-file approval
requirement. The form handles sequences from one derivative, with whole
pages and rectangles in any explicit order. Graphical editing is deferred.
The 500-occurrence cap matches the existing isolated PDF worker and its
whole-page review limit. The ordered content manifest supports 1,000
occurrences independently of this single-PDF form. The 16-source limit
in the PDF worker applies to input PDFs, and the separate CLEAN region
editor has its own 16-occurrence limit. Existing byte, memory, pixel and
runtime limits still apply. The enhancement worker also retains its 128 MiB
aggregate raster budget. The maximum number of source pages that can be
processed in one derivative depends on their physical dimensions.

## Recovery and report scope

The model uses additive tables. SQLite guards prevent updates and deletions
of bindings, retroactive binding of used logical revisions, and modification
of bound enhancement provenance and publication identity. Backup already
captures SQLite and the PROCESSED tree by default. The relational audit checks
processed bindings and content history. Historical output validation checks
the pinned publication receipt and PROCESSED bytes. A missing derivative fails
the exact processed input verification.
The archive-wide integrity job checks the current path for each archive
file. An earlier publication path is verified when reading its historical pin.
Reconstruction or recovery must satisfy the original hash and provenance;
the binding introduces no automatic reconstruction.

Track B's mixed-role preflight correction landed in PR #136. The local
combined test runs reference that exact Main code. WP-40d passed independent
review and exact post-merge Main CI through PR #134. Stage 4 delivery requires
the coordinated integration window. Graphical UX and private DS224+
acceptance remain open.

## Coordinated delivery

The scan-processing changes and DEC-20 form one follow-up candidate. They
share the versioned projective receipt and its publication recovery path.
Verify them together after the archive migration dependencies have landed.

PR #137 joined the two `archive.0019` migrations in
`archive.0020_merge_assessment_inbox`. Its Main merge
`502d2c5e119776a1ee6f4f8c623b40cfa29c2275` passed exact CI run `48267726782`.
Stage 4 adds the processed models in `archive.0021_processedpage_processedselection_and_more`
and the guards in `archive.0022_processed_content_guards`. The inbox, physical
inventory and page assessment schemas and historical migrations are preserved.

## Local verification

The Windows focused run passed 32 tests covering CLEAN input compatibility,
approval, mixed previews, score migration and project pins. Django checks,
migration drift, requirement traceability, Ruff lint and formatting passed.
Six supplemental Ubuntu cases covering input pins, relational integrity and
isolated restore passed alongside the worker run. The two updated worker
scenarios passed on Ubuntu 24.04 WSL in 84.57 seconds, including process
startup and test setup.

The separate participant and conductor scenarios both index the synthetic
compound source, publish page-specific processing, review through the
authenticated proposal endpoints, set explicit edition preferences and run
the production export worker. They cover a skewed frame, explicit rotation,
different media sizes, changed tone and native A3. The participant scenario
also recovers a worker interruption after file publication, rejects a
clipped original-region mapping and exports an ordered region and whole
page. The conductor scenario verifies its original publication after
whole-file canonicalization and withdrawal. Both preserve prior export,
RAW and CLEAN bytes through reprocessing, reject a missing exact derivative
and reverify it when the exact bytes are restored.

The coordinated worker regressions run both part-first and score-first
confirmation with both editions in one arrangement and project. They run
participant and conductor preflight and authorize both real PDF jobs after
both confirmations. They verify native A3 in the generated conductor PDF,
preserve both historical outputs, reject a missing derivative and reverify
the exact restored artifact. A new processing revision requires fresh
inspection and confirmation before it can replace the current score.
The separate conductor withdrawal scenario exercises a 17-occurrence
proposal, rejects 501 and preserves its publication pin after withdrawal.
A direct notes snapshot protects its source file revision. The withdrawal
scenario uses the replacement derivative for direct notes after checking
the original historical pin. It also checks whole-page authorization and
restores the original processed binding and both export PDFs from a sealed
synthetic backup.
