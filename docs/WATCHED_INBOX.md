# Watched inbox — WP-59 functional contract

Status: core and German configuration/history UI implemented with focused
synthetic tests; cumulative integration verification remains pending, not
verified package acceptance. AR-24 is
binding. The watched inbox is an optional entry point into existing indexing,
not a second ingestion, recognition, publication or approval system.

## Input and worker boundaries

Configured locations are relative folders within the existing trusted read-only
RAW root. Configuration grants neither a new mount nor arbitrary server-path
access. Global watching and each location can be disabled. Manual indexing must
remain usable independently. The existing single heavy worker performs bounded
observations; no scanner control, external device integration or extra service is
part of this package.

### Explicit activation

`INBOX_ENABLED` defaults to `FALSE`. Set it to `TRUE` in both the web and worker
runtime environments to activate observation and show the same global state in
the UI. A location must also be enabled in the configuration screen. The worker
must use the existing supported archive profile and read-only RAW mount; setting
this flag does not enable native Windows managed writes or grant deployment
authorization. Changing a process environment requires its ordinary authorized
restart; changing a location policy is read by the worker without a new service.

The existing Compose configuration does not forward arbitrary host environment
variables. For an authorized deployment, an explicit Compose environment override
for **both** `web` and `worker` is needed; merely adding `INBOX_ENABLED` to a host
`.env` file does not activate it. Standard installation configuration currently
does not expose this advanced optional flag. Keep the default disabled until the
normal deployment and private acceptance gates have been met.

A file becomes eligible only after multiple fingerprint-identical observations
and a positive minimum stability interval. Changes restart observation. This is
a conservative stability heuristic, not a claim that the application can know
whether an external scanner will resume writing later. Existing read-time and
publication-time integrity checks remain necessary. A stable file must not drag
still-changing siblings into a whole-folder import.

Repeated observations and worker restarts must not enqueue duplicate active
imports. A same-path replacement starts a new observation/version while retaining
the earlier processing history. Observation and queued-job binding must survive
interruption together. Job and publication recovery remain authoritative; an
uncertain result must not trigger blind copying or destructive retry.

## Review and content preservation

Eligible files enter the normal index/job/publication workflow. CLEAN copies
remain immutable, real, byte-identical and hash-verified; RAW is never changed.
Combined scans, page geometry and notation remain subject to the existing
document inspection and content-review contracts. Filename, OCR or stability
confidence never supplies musical confirmation or publication approval.

Duplicate bytes are review proposals, not permission to merge musical identities,
delete a file, reuse an unrelated approval or substitute an edition. An unchanged
previously confirmed version may retain its existing confirmation according to
the established archive contracts. Newly changed content requires explicit
visual inspection and musical confirmation.

WP-62 recognition, conductor assignment and historical export changes remain
owned by the other production track. Prototype findings are not automatically
production defects; actual cross-track findings need reproduction evidence,
requirement, confirmed environment, recommended owner and dependency concerns.

## Implemented German UI contract

Use existing authenticated server-rendered components with normal POST/CSRF
protection. Configuration exposes the RAW-relative location, enable state,
stability policy and optional existing OCR processing. Show whether the global
switch or worker availability prevents observation. Invalid paths and unavailable
OCR need understandable validation feedback, not silent acceptance.

The entry point belongs in the existing intake/indexing area, with an ordinary
link back to manual indexing and the review queue. A processed observation means
that its ingestion job completed, not that the music was visually approved.
Keep the ordinary review state visible or linked separately. Global disable,
per-location disable and an unavailable worker are distinct states.

Status/history should distinguish observing, queued, processed, changed, missing,
unsafe, oversized and failed files, with links to ordinary job and review screens
where available. Pagination and explicit limits must keep requests bounded.
Disabling watching does not silently cancel or approve already queued imports.
No application-wide redesign or prototype changes are included.

## Evidence and remaining gates

MA-063 records manual scenarios: slow/incomplete writes, stable siblings, repeats,
replacement, duplicate bytes, interruption/restart, unsafe/oversized input and
disabled watching with manual indexing. Fifteen focused inbox tests passed on
Windows, including atomic job binding, replacement history, disappearance and
subset safety. Four additional real POSIX publication/recovery scenarios are
present but skipped on Windows; they require Linux CI evidence.
The focused combined core/UI/reference-index invocation passed 39 tests,
including 18 inbox UI cases. Signed policy tokens and the existing write-first
lock reject stale edits without invalidating tokens on worker bookkeeping.
A browser scenario covers disabled configuration, two-tab stale edits and
separate history/review wording. Its local execution is blocked because Node.js
is unavailable: one initial fixture error was fixed, then the driver could not
start. The scenario still requires actual browser/CI verification.
Full POSIX publication/recovery, browser acceptance, independent cumulative
review and exact candidate CI remain pending. Reference index/OCR tests are not
watched-inbox acceptance.

Native Windows managed writes remain gated by DEC-15. Private NAS resource and
scanner-file acceptance, deployment and manual Product Owner acceptance remain
separate authorization gates. Local synthetic checks or CI must not be described
as those physical acceptance results.
