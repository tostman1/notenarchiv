# Archivist workspace

Verified starting point: Main `96308b327802b8e39ebcf0197756607e6c92b61c`,
CI `47678317188`. DEC-18 prioritizes the workspace before physical printing.

## What the running application showed

- The overview's release inventory consumed the first screen and contradicted
  reachable features such as scan enhancement. A new archivist could see the
  modules but could not prioritize the six waiting documents or failed jobs.
- The review list ran paths, states and actions together. Entering a document
  obscured the scope of the originating queue. In the editor, region controls
  and assignment were separated by a long technical evidence section.
- Project creation began on an empty list. Project work is distributed over
  separate list, participant, matrix, preflight and output routes.
- The preview held six pending PDFs and no approved music or WSL projects.
  The visual observations distinguish those empty states from feature absence.
  OCR was unavailable in the preview and remains tested in packaged CI.

## Navigation and responsibilities

| Area | Working surface |
| --- | --- |
| Übersicht | Pending inspection, uncertain assignments, processing and active projects |
| Notenarchiv | Search, persisted facets, work and arrangement details, parts and viewer |
| Eingang und Bearbeitung | Inspection queue, source indexing, recognition and scan enhancement |
| Projekte | Common piece list, participants, matrix and preflight with shared project navigation |
| Ausgaben | Generated and historical PDFs, print-template editor and previews |
| Einstellungen | Preferences, infrequent master data, jobs and authorized diagnostics |

Representative desktop wireframe:

```text
Notenarchiv                                     Account
───────────────────────────────────────────────────────
Übersicht              Übersicht             Noten finden
Notenarchiv            Offene Prüfungen  |   Verarbeitung
Eingang und Bearbeitung    [Prüfen]      |   [Fehler öffnen]
Projekte               Aktive Projekte      Neues Projekt
Ausgaben
Einstellungen
```

In the document workspace, queue navigation and task links precede a large
source viewer beside contextual tools. Keep page/region/arrangement identity
visible and keep visual inspection and explicit approval separate. Use real
status and progress, semantic links and forms, explicit empty states, visible
keyboard focus and horizontal scrolling confined to dense grids. Forms retain
the permitted filter state using local routes only. Use local CSS, Django
templates and the existing viewer and HTMX components.

## Sequence

1. Connect the dashboard, navigation, review queue and project steps.
2. Refine archive list/detail, preserve search and organize review actions.
3. Use a common viewer with task-specific tools for regions and enhancement.
4. Refine project matrix, preflight, print templates and export selection.
5. Verify the cross-area journeys, failure states and smaller viewports.

Exercise the same journeys at 1366×768 and 1920×1080 with synthetic data.
Keep manual, hardware and genuine archive acceptance separate from software evidence.

## Browser findings from the first implementation

- The first review layout gave rejection instructions and two primary actions
  more prominence than pending work. The revised view groups queue navigation and
  task anchors above the PDF, and only shows dismissal instructions when there
  is a dismissal action or record.
- Adding a piece showed every advanced search control before the result list.
  The picker now opens on title search and keeps the project's navigation visible.
- Saved search settings were used by the search but the settings form showed
  unchecked boxes. Reopening the settings now reflects the saved selection.
- Scan comparison, print template and missing-part preflight were exercised
  against a persistent synthetic copy. The real worker rendered separate reading
  and print jobs for an acknowledged missing part, then reproduced a historical
  excerpt. Reprint acknowledgements now display the saved position and person.
- At 1366 pixels across, the matrix's explanatory text pushed the first rows
  down. The main view now leads with the filters and grid, with help at the
  bottom. Dense participant editing and mixed-region sequencing still merit
  further evaluation. The workstation preview has no supported OCR engine.
