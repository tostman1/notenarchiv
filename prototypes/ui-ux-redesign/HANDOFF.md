# Independent UX prototype handoff

**Checkpoint:** 7 December 2026, `prototype/ui-ux-redesign` in the dedicated
`notenarchiv-ux-prototype` worktree. Comparison base
`97cbdf2c8f6f369166da141dcca3412f363a847f` (Main after PR #130).
The remote branch HEAD and its transfer commit are the delivery reference.
This checkpoint is for owner review. Production UX acceptance remains open.

- [Feedback ledger](FEEDBACK.md) for all collected owner feedback and dispositions.
- [Single TODO register](TODO.md) for priorities, acceptance and dependencies.
- [Production follow-up evidence](PRODUCTION-FOLLOW-UP.md) for independently
  reproducible prototype observations that may be relevant to production.
- [Design and requirement-to-screen map](DESIGN.md) and [setup and corpus](README.md).

## Information architecture and layouts

| Navigation | Principal layout and purpose |
| --- | --- |
| Übersicht | Attention links into review, current projects and recent outputs. |
| Notenarchiv | Filter/sort bar, grouped list and resizable work detail. Tabs separate Stimmen, Matrix, Partituren, metadata, provenance and use. A dedicated work workspace exposes edit settings and score policy. |
| Eingang und Prüfung | Queue, shared PDF viewer and review inspector. Scanaufbereitung → Regionen → Zuordnung. Before/after navigate the same source, and comparison uses one pager. Expanded mode keeps editing tools accessible. |
| Projekte | Active folders and collapsed archive. Project tabs contain shared positions, participants, matrix, preflight/export and independent conductor scores. |
| Ausgaben | Saved export list, mutually exclusive reprint scope and paper preview. Placement inspector separates a sheet's content from its paper and margins. |
| Stammdaten / Einstellungen | Members, orchestra groups, voice defaults, print and scan profiles, diagnostics, feedback and demo reset. |
| Workflows / Rückmeldung | Guided project checklist and separate exercises A–P. Local feedback can be exported as JSON. |

## Design and modes

Reusable source assets are `styles.css` (shell, color and spacing variables,
status and controls, layouts), `ui.mjs` (icons, fields, buttons, tabs,
filterable grids, dividers), `viewer.mjs` (PDF.js rendering, view controls),
and the region, project and print interaction patterns in `views.mjs` and
`projects.mjs`. Reuse their visual grammar and interaction contracts in
production. Sketches and captures are documentation, while shared components
are the source of the rendered design. The demo uses the repository-pinned
PDF.js and local system fonts.

| Mode | Behavior |
| --- | --- |
| Einfach | Larger controls, extra contextual guidance and fewer default columns. Suitable for first-pass review and prepared workflows. |
| Standard | Baseline layout and controls. Balances PDF size, inspector and tables. |
| Experte | Denser controls, richer visible fields and keyboard hints. Shares the same state and approval rules. |

Decisions retained include independent material types and saved project
assignments, a single common piece list with reserves, explicit visual review
per source revision, optional score expectations and contents, and separate
original/read/print concepts. Region evidence is separate from publishable
notation. Output snapshots and earlier variants remain replayable in the
demo. Source cropping and placement on paper are independent operations.

## Intended workflows

1. **Review and recovery:** Open the queue, recover or defer a problematic
   source, open the exact PDF, correct the suggested work, role and voice,
   explicitly mark each source page inspected, then confirm singly or as a
   validated batch. Readiness in a project follows the confirmed result.
2. **Scan and compound material:** Compare source and adjusted views, set
   corners or parallel edges and tone/geometry, confirm automatic proposals,
   and save a revised page. Define named evidence or notation regions, confirm
   the complete result pages and save split PDFs. Publish each demo asset
   explicitly and close the input after all source pages are accounted for.
   The signed-in operator and persistence are demonstrations.
3. **Find existing music:** Search or filter grouped archive entries, choose
   exact voice and notation or a conductor edition, inspect provenance and
   download the confirmed PDF. Use movement navigation or instrument-specific
   booklet indexing where available.
4. **Build a project:** Add, drag or replace common positions while preserving
   reserves and numbering. Select participants and their saved defaults.
   Check matrix provenance, correct a cell or compatible group, or follow a
   missing item to review/archive and back. Assign a conductor separately and
   select a compatible preferred or explicit score when required.
5. **Generate and replay:** Resolve preflight, explicitly accept missing
   placeholders or resolve them, choose reading, print, separate contents or
   participant ZIP. Set paper and contents layout, examine print and binding
   boundaries, position pages and save a new export version. Choose the entire
   historic output, one work or a physical duplex sheet. Compatibility warnings
   preserve the earlier file and prevent silent substitution.

## Final browser evidence

On Windows, Node **24.22.3** and installed Chromium, the full Playwright run
against the dedicated port 4177 completed **18 suites**, geometry assertions
and **zero browser console errors**. It exercised the archive, scan and
release gates, compound publication, booklet/score views, matrix recovery,
projects, outputs, historical reprints, reset and feedback. Optional pinned
historical PDFs were installed for this run and passed view checks.
Mechanical checks included syntax validation for the local modules and
`git diff --check`. The interactive in-app check opened a synthetic two-page
scan, advanced After from 1 / 2 to 2 / 2, switched to Before at 2 / 2 and
confirmed a single pager in comparison. The earlier live archivist review
reproduction evidence is linked above. No unresolved failure occurred in
this final browser run. Physical print, NAS, production deployment and a full
assistive technology audit remain separate acceptance.

| Representative rendered screenshot | Evidence |
| --- | --- |
| [Archive](handoff-images/01-archiv-standard.png) | Collapsed movement groups and split PDF preview. |
| [Review gate](handoff-images/03-sichtpruefung.png) | Explicit inspection and assignment controls. |
| [Large matrix](handoff-images/04-grosse-matrix.png) | Bounded groups with a synthetic large ensemble. |
| [Regions](handoff-images/11-regionen-eckpunkte.png) | Expanded compound editor and opposing region geometry. |
| [Scan After](handoff-images/15-scan-nachher.png) | Source numbering in the actual PDF toolbar. |
| [Conductor output](handoff-images/07-dirigiermappe.png) | Score output and visible paper/edition context. |
| [Print placement](handoff-images/13-druckplatzierung.png) | Numeric values, rendered geometry and safety margins. |

Tracked captures show synthetic records or generated synthetic PDFs from
isolated test contexts. Regenerate the browser-only outputs with the suite.
The source generates its synthetic corpus on startup. The optional historical
PDFs have a documented pinned acquisition recipe and are kept in the ignored
`local-corpus/` directory. Browser state, test integration dependencies,
temporaries, logs, older captures and other worktrees are outside the delivery.

## Future production transfer, after approval

1. Reconcile this design with integrated Main and the canonical requirements.
   Keep WP-62 score work with Track B, and WP-58/59 with Track C. Confirm the
   owner-approved subset, shared interfaces and one integration owner.
2. Port shell, tokens, component states and keyboard patterns into the existing
   Django templates and HTMX partials. Bind the viewer and editors to existing
   secure PDF routes and approved revision URLs. Use production browse filters,
   focus rules, permission checks and persistence.
3. Wire the inbox, OCR evidence, inspection, publication and derivative actions
   to existing archive, storage and worker services. Replace browser draft
   persistence, fake operations, fixture evidence and local version recipes
   with authoritative revisioned services. Resolve scan-quality and compound
   contracts as listed in the TODO register.
4. Port contextual matrix, project and conductor flows using the real resolver.
   Reuse preflight, immutable snapshots, idempotent output jobs, print planning
   and historical manifests. Treat exact historical replay and insertion
   compatibility as separate acceptance checks.
5. Run production-shaped synthetic API and browser tests for authorization,
   concurrent edits/recovery, audited inspection, source integrity, matrix
   paging, pinned generation, reprints, malformed inputs and print geometry.
   Measure on the target Windows and DS224+ runtime. Use authorized private
   originals and hardware only in their separate acceptance environment.
6. When separately authorized, integrate serially under the existing
   repository process, with migration compatibility, exact-head CI and exact
   post-merge Main verification.

**Operate the prototype:** From this directory use `node server.mjs`, open
[port 4177](http://127.0.0.1:4177/), and use Ctrl+C in that terminal to stop.
Reset only the active demo profile under **Einstellungen →
Benutzeroberfläche → Demo zurücksetzen**. Export feedback before resetting
if needed. See [README.md](README.md) for a separate port, browser test setup
and optional corpus preparation. No further work package is started here.
