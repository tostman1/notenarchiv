# Synthetic production UX preview

This loopback preview runs the Django application and its background worker with
a fresh synthetic instance. The preview is for functional review during
development. Record Product Owner feedback in the approved workflow before
starting WP-63.

## Start and stop

From the repository on a local Linux system, including WSL, use the project's
locked Python 3.12 environment. The local worker also requires the usual
production PDF tools.

```sh
uv sync --frozen --group dev
uv run --frozen python -m scripts.ux_review_preview --port 8767
```

Open [Notenarchiv on loopback](http://127.0.0.1:8767/). The synthetic user is
`ux-review` and the password is `Synthetic-UX-Review-135`. The process prints its
actual URL and temporary instance path. Press Ctrl+C in the terminal to stop
both processes. Restarting creates a fresh database and fresh sample exports.
The previous synthetic files stay in the reported temporary directory.

## Suggested walkthrough

1. In **Notenarchiv**, search for `korrekt`, select the arrangement, open its
   voices and versions, inspect one PDF and return to the filtered selection.
2. In **Eingang und Prüfung**, find the indexed native A3, small-format,
   mixed-page compound and low-resolution scan fixtures. Inspect the source
   pages and use the existing scan preparation, region and identification tools.
   The fixtures are pending review. Any approval should follow visual inspection.
3. In **Projekte**, open **Synthetische Matrixprobe · 100 Stückpositionen**.
   Page through the 55 participants and filter for missing or unresolved cells.
   Compare the full and condensed scores in **Musikalische Leitung**. The project
   includes explicit reserves and missing instrumental and score material.
4. In **Ausgaben**, change the variant filter between **Lese-PDF**, **Druck-PDF**
   and **forScore-Paket**. Open a stored PDF or download a software-generated ZIP
   from the smaller synthetic project. Actual iPad import and physical output
   are separate acceptance steps.
5. In a project form, type a draft without saving. Change between **Einfach**,
   **Standard** and **Experte** using the header, then check the draft and route.
   Save the project separately when intended. The experience setting persists
   per archivist and leaves project permissions unchanged.

## Open evidence

The existing fixture currently lacks representative alternate editions with
ambiguity, multi-movement metadata and corrected historical files. The archive
review and project correction walkthroughs still require end-to-end usability
review. See [the remaining-work register](REMAINING_WORK.md) for the active
software, privacy, platform and hardware acceptance items.
