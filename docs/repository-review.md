# Repository and architecture review

Reviewed software baseline `1f92b50c29e16af792494b475f5c152e479560fb`.
The [Windows verification](windows-verification.md) records execution evidence
and platform limits. Paths and line numbers below refer to the software baseline.
The Product Owner accepted the review within its evidence boundaries and
approved all four corrections on 2026-12-05. The findings below describe the
reviewed baseline. The [remediation disposition](#remediation-disposition)
records what the correction batch changes and how it is checked.

## P0 — Critical

No substantiated data-loss or authorization bypass finding in the reviewed paths.

## P1 — Important

### Historical excerpts reject logical-content project snapshots

[`apps/exports/selection_services.py:106–119`](../apps/exports/selection_services.py#L106)
counts every usable historical cell against legacy `SnapshotInput` rows.
[`apps/exports/snapshot_services.py:113–132`](../apps/exports/snapshot_services.py#L113)
correctly writes logical-content cells as `SnapshotProjectContentInput` instead.
The excerpt creation loop also copies only legacy pins
([`selection_services.py:241–256`](../apps/exports/selection_services.py#L241)).
An authenticated synthetic POST to the historical excerpt view, using an actual
signed schema-3 content export and intact inputs, returned HTTP 409 with
“Historische Eingaben unvollständig.” The existing whole-file replay works through
its own legacy path. The historical subset promised by EX-06 and EX-13 is
unavailable for the affected logical-content selections.

Reuse the exact-pin validation for schema 3 and copy just the selected immutable
project content and legacy pins into the new excerpt. Preserve the original
receipts, orientation/order, acknowledgements and whole-file callers. Estimated
effort is one to two development days including mixed-input and withdrawn/missing
input regressions. The change touches historical authorization and needs tests at
the signed POST and worker boundaries. Resolve before extending historical
reprint or claiming exact replay for these exports.

### Export library claims missing logical inputs are reproducible

[`apps/exports/library_services.py:284–302`](../apps/exports/library_services.py#L284)
initializes `reproducible=True` and checks only `snapshot.inputs`. A direct
logical-content export stores separate `SnapshotContentInput` rows
([`content_export_services.py:142–149`](../apps/exports/content_export_services.py#L142));
project content uses its own pin relation as well. A synthetic completed direct
export with a valid output receipt stayed `VERIFIED` and `reproducible=True`
after deleting its pinned synthetic CLEAN file. The actual content pin reader
rejected that same archive state with “Historical publication integrity failed.”
The [library template](../templates/exports/library.html#L13) uses the flag to
promise exact historical reproduction to the archivist. The existing output
remains downloadable if it still passes its own integrity checks.

Reuse the existing schema-specific pin readers and charge verified underlying
files once within the existing request bounds. Show unavailable or unchecked
when historical inputs cannot be verified. Preserve the distinction between
published output integrity and input availability. Estimated effort is one day,
with care around mixed projects, withdrawals and bounded file reads. Pair with
the excerpt correction before extending historical reprint behavior.

## P2 — Improvement

### Export library charges previously verified output bytes again

[`apps/exports/library_services.py:250–281`](../apps/exports/library_services.py#L250)
looks up cached sibling results but always charges and reads the current artifact.
A focused test with five valid-size 95 MiB artifact descriptors and instrumented
snapshot reads verified all 475 MiB on the first row. The second row became
`UNCHECKED` before any additional read because its already verified 95 MiB was
charged again. Smaller batches repeat more hashing before reaching the limit.
[`templates/exports/library.html:16`](../templates/exports/library.html#L16)
limits PDF and ZIP actions to `VERIFIED` rows, so this can hide usable downloads.

Use the same per-request verification result and byte accounting for the current
artifact and all siblings. Keep full-batch integrity gating and revalidate actual
downloads. Estimated effort is half a day including a cache/budget regression.
This can be deferred past unrelated work. It fits the historical-library fix if
that work already changes request-scoped verification.

### Index summary queries once per hashed entry while holding the SQLite writer

[`apps/archive/indexing.py:324–334`](../apps/archive/indexing.py#L324) executes an
`exists()` lookup for every hashed inventory entry to record duplicate-content
counts. The caller runs the summary inside fenced metadata commit
([`indexing.py:361–369`](../apps/archive/indexing.py#L361),
[`apps/jobs/services/lifecycle.py:38–48`](../apps/jobs/services/lifecycle.py#L38)).
A real synthetic Django/SQLite query capture measured 19 summary statements at
one entry and 218 at 200 entries. The extra 199 statements are duplicate lookups.
This adds database work and prolongs an exclusive writer window when larger
folders are indexed. NAS timing impact remains unmeasured.

Annotate the folder's entries with a matching `Exists` subquery keyed by digest
and a different source path, then use that flag while summarizing. Preserve the
per-entry count semantics and the metadata fence. Estimated effort is half to one
day with a query-count check and existing Linux indexing acceptance. Defer unless
the private WP-28 or NAS measurements identify meaningful write contention.

## P3 — Optional

No additional actionable maintenance item identified for this batch.

## Remediation disposition

| Finding | Implemented correction and verification |
| --- | --- |
| P1 historical logical and mixed excerpts | Historical selection verifies only the chosen schema-3 content and whole-file pins using their existing contracts. The new excerpt retains the original project snapshot reference and copies the selected relational pins under the existing authorization transaction. Signed HTTP tests exercise changed selections, idempotent submission, logical-only and mixed excerpts, occurrence order, distinct rotations and a missing source outside the selected subset. The POSIX worker test publishes both exact logical-only and mixed historical excerpts after a newer logical revision. |
| P1 historical reproducibility | The export library uses the direct and project content-pin readers to verify pinned publication evidence. Whole-page outputs retain the whole-file approval check. The UI distinguishes unchecked inputs from unavailable inputs. Synthetic missing, corrupt and unavailable inputs leave an independently verified output downloadable. |
| P2 duplicate output verification | Per-request output verification and byte charges are keyed by artifact for both the displayed PDF and its batch siblings. A focused test checks exact budget use and refusal when one additional byte would exceed it. Output download and ZIP paths still perform their own fresh verification. |
| P2 per-entry duplicate SQL | A correlated `Exists` expression uses the existing digest index and excludes the same source path. The fenced summarization call and duplicate-count semantics stay intact. The query-count regression checks the same statement count at four and 200 entries and tests shared, same-path-only, absent and blank digests. |

The batch leaves the intermittent Windows observations, native write gate and
private acceptance boundaries recorded in [Windows verification](windows-verification.md).

## Satisfactory areas and evidence boundaries

| Area | Inspected evidence and assessment |
| --- | --- |
| Architecture and domain boundaries | Model and migration constraints in archive, exports, catalog and projects protect immutable evidence and live references. The matrix and preflight use `ResolutionSession`, and export authorization compares current dependencies before pinning output inputs. The compatibility routes for whole-file and logical-content pins are required for existing data. The P1 findings identify two consumers that lag behind these contracts. |
| Filesystem, SQLite and background work | RAW selection is read-only. Source inventory checks handle identity and mutation, and path separation keeps processing away from RAW. POSIX publication has no-clobber and retained stage proof. The worker gates metadata and publication with a single OS lock and a lease, distinguishes uncertain effects from retryable work, and preserves review-required print outcomes. The integrated Linux smoke covers mount and restore behaviour. Under DEC-15, the existing database and operation intent suffice for the Windows continuation. |
| HTTP and frontend | Read-only previews authenticate, use local PDF.js or isolated native rendering, and return no private path or parser output. Review and export state changes require explicit form actions and CSRF. Core German workflows use Django templates and local assets. Browser coverage exercises login, review, selection, matrix, downloads and jobs. Historical export issues are listed above. |
| PDF, OCR and resources | The subprocess wrapper uses platform process-tree containment with time and resource limits. Scratch ownership and file emission bounds are explicit. Stronger POSIX cleanup differs from current Windows evidence. Existing OCR proposals preserve human approval and the no-silent-substitution boundary. DS224+ runtime resource consumption and real-music quality require the separate private measurements. |
| Deployment and release | Compose runs non-root with read-only RAW, restricted capabilities and constrained resources. Release CI verifies a candidate image, loads that same image for publication and checks its source/version and digest. Synthetic Container evidence leaves actual DSM ACLs, performance and physical devices open. |
| Test and CI efficiency | The exact prior Main run spent about 22m17s in Foundation pytest, 2m43s in Foundation browser smoke, 9m56s in Container overall and 1m28s in Windows. These jobs run in parallel. The main cost was Foundation pytest. The local browser and full-stack TLS smoke exercise distinct boundaries. The bounded waiter and DEC-17 batching avoid reruns at each checkpoint. Retain all gates. Use test durations if a later profiling task is warranted. |

The codebase has consistent authority and safety boundaries, with concrete
technical debt at older export consumers. Existing legacy adapters, fail-closed
filesystem checks and bounded test synchronization each serve a current contract.
The review found no basis for a framework change, a second journal, weaker hash
checks, relaxed approval or a broad refactor. The four approved corrections are
tracked above. The review combines representative source-path tracing and
focused reproductions with exact baseline CI. It does not certify every code
path, privileged installation or physical environment.
