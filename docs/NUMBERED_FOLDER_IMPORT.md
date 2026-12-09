# Numbered part-folder adapter (WP-43)

## Scope and current status

SC-04 permits an optional adapter for existing `part/number_title.pdf` folders,
for example `Altsax-1/01_Radetzkymarsch.pdf`. WP-43 is in progress, not delivered.
Its first increment is a pure proposal planner with synthetic fixtures. Durable
integration, decision/confirmation screens and manual acceptance are unfinished.
The second increment adds a read-only adapter for existing completed inventories.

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
still no durable decisions, idempotency token, confirmation action or German UI.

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

Development is isolated on `feat/wp43-numbered-part-folder-import`, based on
verified Main `502d2c5e119776a1ee6f4f8c623b40cfa29c2275`. Track D owns the Stage 4
Main integration window; this branch must not merge during that ownership.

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

## Durable explicit decisions (fifth increment)

`capture_decisions` records one append-only decision and its dense slots against
a still-current immutable proposal. A conditional project revision writer lock
precedes source revalidation, exact conflict/exclusion acknowledgements and active
arrangement/work checks. Rejected inventory rows and planner-rejected references
are acknowledged by their exact index-entry UUIDs; their evidence is retained.
Every slot is validated before bounded insertion, with atomic rollback on failure.
The canonical digest covers the pinned proposal and all decision/acknowledgement
fields. This records choices only: no list mutation, PDF approval, confirmation
or idempotency is implemented yet.

## Remaining verification

The planner's focused tests are not end-to-end import acceptance. Later increments
must exercise safe indexing integration, pinned evidence, conflict decisions,
explicit confirmation, authorization/CSRF, stale-edit rollback, idempotency and
history preservation. Supported CI and independent cumulative review apply at the
meaningful candidate boundary. Private NAS and manual acceptance remain separate;
no actual notes or personal data belong in fixtures, Git, CI or external AI.
