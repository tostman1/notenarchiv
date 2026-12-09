# Numbered part-folder adapter (WP-43)

## Scope and current status

SC-04 permits an optional adapter for existing `part/number_title.pdf` folders,
for example `Altsax-1/01_Radetzkymarsch.pdf`. WP-43 is in progress, not delivered.
The planner, durable captures/decisions, atomic confirmation with restart-safe
receipts and German review screens are implemented locally. Cumulative review,
delivery verification and manual acceptance remain separate gates. The following
increment descriptions retain their original boundaries.

The third increment adds capture-only persistence. `capture_proposal` in
`apps.projects.numbered_import_snapshots` obtains the existing SQLite writer
boundary by a conditional no-op update of the active project's expected revision.
It retains an append-only header and bounded per-index-row evidence with protected
source pins, capturing actor and canonical digest. Every evidence row is validated
before bulk insertion; failures roll back the entire capture. Empty inventories
cannot be captured. Project revision, positions, archive approval and history are
not changed. `validate_current` checks stored integrity and authoritative project,
inventory and source evidence without rewriting history. It is a read-only status
check, not locked final confirmation or filesystem-byte verification. There are
no list mutation or confirmation in this capture-only stage.

The fourth increment is the pure `core.numbered_folder_decisions` compiler.
Every observed number requires an explicit arrangement UUID hint or shared reserve
decision. PRESERVE also requires explicit reserves for every global numbering gap;
RENUMBER requires separate affirmative acknowledgement and retains original numbers
in the dense shared-list trace. Conflict acknowledgements must match exactly the
flagged positions. Malformed UUIDs, unexpected decision keys and invalid proposal
shapes fail closed. Catalog validity, excluded inventory evidence and PDF review
are deliberately not inferred by this compiler. Its 27 synthetic cases and the
14 planner regressions passed; this is not end-to-end import acceptance.

`core.numbered_folders.plan_numbered_folders` accepts at most 10,000 supplied
relative references, retains every input entry, and returns immutable entries,
observed parts, gap evidence and one shared positions proposal. Numbers are
bounded to the existing project's 1,000-position limit; at most 10,000 gap records
are permitted, checked before expansion. Unsafe/malformed references become
explicit rejected evidence; whole-input or gap exhaustion raises `ValueError`
without a partial result. Aggregates are deterministic across input ordering.
Normalized titles are hints only; original paths and folder labels are retained.

`apps.projects.numbered_import.build_indexed_proposal(scan_id, using="default")`
reads a completed, inventory-ready scan identified by its UUID (or positive
integer representation). It preserves all index rows as immutable evidence,
including failed, unsafe, non-PDF, missing, stale and mismatched source records.
Only `FILE`/`COPIED` rows with matching current, present, valid source-version
pins reach the naming planner. `SKIPPED` means a non-PDF that was never copied,
not reusable music. Canonical selected-root stripping cannot relabel outside-root
references. Subset coverage remains explicit; a full inventory is not evidence
of musical completeness or approval. Row count and fetched rows are bounded.
This reads database evidence only and does not verify current filesystem bytes,
queue work, write files, approve music or alter project lists. Later durable
confirmation must revalidate the pinned evidence within its write boundary.

The original implementation started on `feat/wp43-numbered-part-folder-import`
from Main `502d2c5e119776a1ee6f4f8c623b40cfa29c2275`. Consolidation adopts its
five import commits at `7bfe90c6a63dc004fc123893c40b7743391b4696`. The secondary
`feat/wp43-numbered-part-folder` head at `3b6a218` adds WP-60b acceptance
documentation only. Consolidation preserves both project migration paths
through the additive `0020` merge and validates stored receipt history before
reporting a successful repeat. The confirmation view displays the frozen
catalog identity. See [traceability](../tests/TRACEABILITY.md) for software and
browser evidence.

## Integration contracts

- Select an authorized RAW-relative root through the existing indexing interface.
  Use `apps.archive.indexing.queue_index`; do not implement another file copier,
  write RAW, weaken Windows safeguards or bypass durable recovery. CLEAN remains
  real, byte-identical and hash-verified. Existing version histories survive.
- Derive proposal evidence from the selected index inventory, not arbitrary
  client-supplied filesystem roots. Pin scan, paths and source versions/hashes
  when persisting a proposal. Failed or unsafe entries remain visible; do not
  silently discard them to present a complete import.
- Treat part labels, numbers and titles as untrusted hints only. They do not
  identify an approved arrangement, compatible edition or playable part. Even
  agreeing filenames require explicit catalog decisions and normal visual review
  of new or changed PDF versions. Existing unchanged confirmed hashes may be reused
  only through the ordinary archive contracts.
- Propose one shared project list, never one list per part or participant.
  Conflicting titles/numbers and duplicate per-part positions require a decision.
  Missing parts and numbering gaps are evidence, not permission for personal
  omissions. Gaps require explicit shared reserve decisions or an explicitly
  reviewed common renumbering; do not automatically create reserve positions.
- Confirmation must use the existing short write-first project revision boundary
  and position history. Reject stale project/proposal/source evidence; retain
  the proposal and decisions for recovery. Do not overwrite a populated list or
  mutate previous export snapshots. Normal resolution/preflight determines usable
  confirmed editions and acknowledged missing music.

## Inventory capture transaction

On the same isolated Windows/SQLite synthetic inventory, capture of 1,000
entries changed from 9,029 SQL calls in 2.19 s to 29 in 0.45 s. At the 10,000
entry limit it changed from 90,101 calls in 21.63 s to 101 in 4.52 s. Timing
covers capture with query counting, excluding fixture construction and later
revalidation. This is local evidence for the write path. Representative NAS
throughput still belongs to operational validation.

Evidence capture validates payloads and relation consistency under the existing
write-first transaction. Already fetched references avoid per-row FK lookups.
SQLite checks the declared foreign keys, ordinal bounds and uniqueness during
the same atomic insert. The 100-row query ceiling, malformed payload rollback,
stale inputs and receipt verification passed in the 100-case targeted run.

## Durable explicit decisions (fifth increment)

`capture_decisions` records one append-only decision and its dense slots against
a still-current immutable proposal. A conditional project revision writer lock
precedes source revalidation, exact conflict/exclusion acknowledgements and active
arrangement/work checks. Rejected inventory rows and planner-rejected references
are acknowledged by their exact index-entry UUIDs; their evidence is retained.
Every slot is validated before bounded insertion, with atomic rollback on failure.
The canonical digest covers the pinned proposal and all decision/acknowledgement
fields. This stage records choices only: no list mutation or PDF approval.

## Stored-decision validation and atomic confirmation

The sixth increment adds read-only `validate_decision`: strict bounded stored
fields and slot order must match the recompiled authoritative proposal, exact
acknowledgements, active catalog choices and the recorded canonical digest.
Decision catalog evidence pins selected arrangement/work identities, revisions,
title, composer, arranger and edition in the canonical digest. Catalog edits,
including active-to-active work reassignment, fail closed before confirmation
mutations. Accepted UUID selections are normalized before compilation. Additive
migration 0019 leaves historical decisions' pins NULL rather than inventing
reviewed evidence; unconfirmed legacy decisions need fresh decision capture.
Stale or corrupt records fail closed without repair. This is review evidence,
not a final transaction, byte check, PDF approval or list confirmation.

`confirm_import` first serializes through the project writer boundary, then
revalidates the decision before incrementing the project revision. It refuses
populated lists and atomically creates dense shared positions, position history,
one project revision and an append-only receipt (additive migration 0018).
The receipt binds proposal, decision, digest, actor, token and expected revision.
An identical retry returns the receipt even after restart without replaying the
mutation; conflicting retries fail closed. No archive approval or file operation
occurs. Normal review, resolution and preflight remain authoritative.

The German project screens reuse completed normal index inventories, expose all
frozen evidence, require explicit arrangement/reserve choices and exact conflict/
exclusion acknowledgements, and separate decision capture from confirmation.
Authenticated POST actions retain CSRF protection. The arrangement lookup displays
identities without adding pieces to the project.

## Verification boundaries

Initial combined synthetic WP-43 and traceability verification passed 148 tests, including
authorization/CSRF, stale/tampered evidence, rollback, concurrent SQLite confirmation,
restart retries and migration/history preservation. This is not delivery or manual
acceptance. Supported CI and independent cumulative review apply at the
meaningful candidate boundary. The independent review's catalog-pinning and UUID
normalization findings were fixed and passed independent delta review. The fixer
ran 182 numbered tests successfully; final coordinator numbered/traceability
verification passed **187 tests**, repository-wide Ruff lint/format and the
requirement checker. The earlier full Windows suite had two known symlink fixture
privilege failures and is not a green full-suite result. No delivery CI is claimed.
Private NAS and manual acceptance remain separate;
no actual notes or personal data belong in fixtures, Git, CI or external AI.
