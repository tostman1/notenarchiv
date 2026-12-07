# WP-62 production workflow assessment

## Scope and ownership

Track B assessed two prototype observations against production contracts
UI-07, PR-10 and EX-16 (DEC-19). This is not a prototype correction or a broad
production redesign. Track A owns prototype interaction design; Track C owns
WP-59/WP-58. Production evidence uses synthetic fixtures only.

## Reopening conductor preparation

**Prototype:** an existing layout draft reportedly resets when reopened.
**Production:** no equivalent persisted layout-draft entity exists. GET
`/exports/projects/<project>/scores/?conductor=<conductor>` reconstructs preflight
options without changing saved conductor choices, templates or immutable snapshots.
Content capture uses a value-preserving arrangement revision update for its
optimistic locking check; this is not a user-visible revision change.

`test_reopening_conductor_preparation_mutates_nothing` uses actual database and
authenticated GETs and compares project revision/history, conductor fields,
populated score choices, an authorized snapshot, a saved print template and
arrangement revision.
The prototype reset is therefore **not reproduced in production**. No draft model
or new persistence behavior was invented. Recommended owner of the prototype
finding remains Track A. The dedicated conductor browser regression additionally
checks reopening, actual PDF viewing and signed authorization; browser execution
is a separate CI gate, not established by test collection.

## Download selection scope

**Prototype:** physical-sheet and work-excerpt selections may conflict or obscure
download scope. **Production:** preview forms are already separate, but crafted
POST requests could silently discard fields from another selection scope.

Reproduction against the pre-correction endpoints:

- POST `/exports/artifacts/<print-artifact>/sheets/` with `position=1&page=2`
  extracted the requested physical sheets and ignored the page selection.
- POST `/exports/artifacts/<conductor-artifact>/score-excerpt/` with
  `position=1&page=2` ignored the physical-sheet scope.
- POST the score-excerpt endpoint with `page=1&pages=2` ignored the text selection.
- Repeated scalar fields such as `page=1&pages=2&pages=` could hide a nonempty
  selection behind the final empty value. All submitted values are now inspected;
  repeated `pages` fields fail closed rather than selecting the last value.

This is a **confirmed production endpoint defect**, not evidence that the ordinary
separate forms conflict. Track B's bounded correction rejects mixed physical-sheet,
explicit-page and reviewed-movement scopes with HTTP 400 before extraction.
Position-only sheets (including explicit shared-sheet acknowledgement), page-list,
page-text and movement-only requests remain valid. Filenames, historical pins,
manifest-based duplex selection and extraction contracts are unchanged.

`test_wp62_workflow_scope.py` verifies rejection without extraction and valid
separate request forms. Scope-focused artifact doubles do not replace existing
real DB, hash-verification and supported worker acceptance tests.

## Integration and limitations

The integrated history foundation is PR #132, candidate
`7fce75b512eb9c19561c730c4477693572b3f026`; exact PR run `47847867762`
and Main `6106576e125568531fc157d2ce7469881fe80d7b` run `47855168411`
passed all required checks. This assessment is a separate additive follow-up:
no migrations, dependencies, shared archive interfaces or prototype changes.
Its own review, combined verification and exact PR/Main CI remain required.

Private notation quality, NAS performance, physical printing and native Windows
managed archive-write acceptance remain postponed. Local WinError 1314 fixtures
fail before security assertions due to unavailable symlink privilege; no system
settings, elevation or assertions were changed. Earlier migration subprocess
timeouts did not recur in isolated verification, but their cause is unresolved.
