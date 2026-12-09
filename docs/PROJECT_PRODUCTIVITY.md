# WP-60b project productivity

Status: implemented and independently reviewed; exact-head CI and integration
remain pending. The full local Windows run is not green (two existing symlink
privilege failures); see `PROGRESS.md` for exact evidence and platform limitations.

## Current implementation evidence

The isolated feature branch implements explicit musician/conductor group preparation
and unions of saved project instrument groups and ensemble roles. Selections are
deduplicated without changing assignments. Group links preserve the full recipient
scope into existing preflight and the historical full-folder library/secure ZIP route.
Ordered logical content occurrences are counted
instead of the enclosing source PDF's page count. Missing, blocked and unknown units
remain separate, and no jobs or acknowledgements are created by preparation.

Completed artifacts have advisory freshness links and physical sheet counts only
when recorded manifest identities support them. Schema-2 duplex backs are counted
under their recorded sheet number, never inferred from PDF parity. This advice
does not establish current file availability or invalidate the historical artifact.

Focused preparation/output tests: **13 passed**; output-advice authenticated
interface regression: **8 passed** (overlapping subsets, not additive totals).
Frozen templates and immutable revision comparisons are implemented; cumulative
acceptance remains pending. Comparison displays captured before/after values and
translated model field labels rather than only row identities. Current targeted
evidence is recorded in `docs/PROGRESS.md`. No candidate CI or integration success
is claimed.

## Scope and ownership

PR-08 and PR-09 extend the existing project graph, revision history, resolution
engines and export library. Track B owns this package. Track C owns WP-59/58 and
exclusive Main integration; Track D owns WP-40d. No Track B merge is authorized
without an explicitly assigned integration window. Already integrated WP-62 and
CI-waiter changes are preserved from Main `6a40faa2898c3334379e5da37d39f57a1b52bb76`.

## Revision comparison

Archived project comparison and output history remain available as authenticated,
read-only views. Preparation and template creation require an active project.
The history list distinguishes captured checkpoints from legacy events without
checkpoints; unavailable legacy configuration is never reconstructed.

Checkpoint capture is bounded to 8 MiB. Exceeding this limit rejects the edit and
rolls back the graph, revision and checkpoint together. Supported recovery is
required before further edits; deleting immutable history is not a recovery path.

New project edits retain a bounded immutable configuration checkpoint alongside
the existing revision event. Existing historical event payloads are not rewritten
or misrepresented as complete graph snapshots. Comparison is same-project and
identifies unavailable legacy checkpoints explicitly.

Compare stable occurrence identities, arrangement references, ordering, reserve
slots, saved participant defaults, ensemble mappings, personal overrides, notation
preferences, conductor assignments and conductor score choices. Separate musical
selection changes from output configuration changes. Configuration checkpoints
do not assert that catalog bytes or current archive eligibility stayed unchanged;
historical generation snapshots remain the authority for exact content identities.

Affected recipients and regeneration suggestions are advisory. No comparison
automatically regenerates, withdraws, overwrites or replaces historical outputs.
Physical insertion compatibility still requires the existing manifest-based checks.

## Reusable templates

Templates retain a reviewed project configuration through existing project graph
mechanisms, not a second project system. Creation and use are explicit. Inheritance
choices distinguish layout/cover settings, the common piece list including reserves,
participants with saved instrumental assignments, conductors, ensemble mappings
and notation preferences. Dependency-bearing choices must not leave dangling
references when their prerequisite group is omitted. New projects receive new
project-local identities; source projects and their outputs remain unchanged.

Annual marchbooks and concert configurations use named templates rather than
special annual-event entities. Member defaults never silently replace saved
assignments. Retained inactive or withdrawn choices are not advertised as available
music and require normal preflight before generation.

## Export preparation and estimates

Group recipients by explicit participant selection, saved instrument/section and
conductor identity while retaining one common list and numbering in every full
folder. Reuse existing preflight, generation and bounded ZIP download contracts.
Estimates must distinguish logical music pages, composed PDF pages and physical
sheet faces; uncertain source availability or layout remains explicit. Do not
claim physical submission, print success or insertion compatibility from estimates.

## Acceptance targets

Software integration verified in PR #139: candidate
`3f2668075bab26ed020621567d0b514a47502726`, merged Main
`ca7ba814144277512d8e843855105106839cc728`, exact Main CI `48343492784`.
Foundation, Container and Windows checks passed, including CI synthetic browser
and publication coverage. Independent cumulative and integration reviews CLEAR.
The following remain acceptance contracts; real private NAS/manual acceptance,
physical printing and native Windows managed writes are not implied.

- Real database capture, immutable guards, legacy unavailable states and conflict
  handling; add/remove/replace/reorder/reserve and participant/conductor changes.
- Template inheritance combinations, new identities and scoped remapping; source
  project, master data and historical output integrity unchanged.
- Configuration-only versus musical-selection differences, affected recipients,
  exact historical snapshot references and conservative stale recommendations.
- Group preparation keeps the common list; missing material uses existing explicit
  acknowledgement rules. Estimates and ZIP limits are exercised without physical
  printer integration or native Windows managed archive writes.
- German authenticated interfaces, CSRF and browser workflows; focused local tests,
  cumulative independent review and exact-head CI before coordinated integration.
