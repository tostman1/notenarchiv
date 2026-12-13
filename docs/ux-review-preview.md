# Synthetic production UX preview

This loopback preview runs the Django application and its background worker with
a fresh synthetic instance. The preview is for functional review during
development. Record Product Owner feedback in the approved workflow before
starting WP-63.

## Start and stop

From the repository on a local Linux system, including WSL, use the project's
locked Python 3.12 environment.

```sh
uv sync --frozen --group dev
uv run --frozen python -m scripts.ux_review_preview --port 8768
```

Open [Notenarchiv on loopback](http://127.0.0.1:8768/). The synthetic user is
`ux-review` and the password is `Synthetic-UX-Review-135`. The process prints its
actual URL and temporary instance path. Press Ctrl+C in the terminal to stop
both processes. Restarting creates a fresh database and fresh sample exports.
The previous synthetic files stay in the reported temporary directory.

## Suggested walkthrough

1. In **Notenarchiv**, type `korrekt`, select the arrangement and change the
   displayed filters or columns. The selection remains open. Open its voices
   and versions, inspect one PDF and return to the filtered selection.
2. In **Eingang und Prüfung**, find the indexed native A3, small-format,
   mixed-page compound and low-resolution scan fixtures. Inspect the source
   pages and use the existing scan preparation, region and identification tools.
   The fixtures are pending review. Any approval should follow visual inspection.
3. In **Projekte**, open **Synthetische Matrixprobe · 100 Stückpositionen**.
   Page through the 55 participants and filter for missing or unresolved cells.
   The matrix includes reserves, missing music, and two plausible editions for
   the nonpreferred trombone part. The **Musikalische Leitung** workspace offers
   a two-movement A3 full score and a two-movement A4 condensed score.
   From preflight, correct a cell in the matrix and return to the chosen
   people, positions and output variant. If the stored selection expires,
   choose the scope again before inspecting the current inputs.
4. In **Ausgaben**, change the variant filter between **Lese-PDF**, **Druck-PDF**
   and **forScore-Paket**. Open a stored PDF or download a software-generated ZIP
   from the smaller synthetic project. The most recent **Persönliche Mappe**
   for **Synthetische Person 0** can be compared with its earlier package.
   **Musikalische Leitung** filters the two conductor packages. Actual iPad
   import and physical output are separate acceptance steps.
5. In a project form, type a draft without saving. Change between **Einfach**,
   **Standard** and **Experte** using the header, then check the draft and route.
   Save the project separately when intended. The experience setting persists
   per archivist and leaves project permissions unchanged.

## Software evidence

The local Chrome walkthrough used 1366 × 768 and 1920 × 1080 desktop
viewports. It opened an archive PDF in the shared viewer, selected and
compared a compound scan, paged and filtered the large matrix using the
keyboard, and downloaded and compared actual generated forScore packages.
Before-and-after captures cover the overview, archive, matrix and outputs.
Additional production captures show the scan comparison, document review,
three matrix presentations, and historical package comparison.

At 683 × 384 CSS pixels, the archive, projects, catalog, and outputs had
no page-level horizontal overflow. Wide tables have their own scrolling
regions. Calculated text contrasts in the shared palette are 14.66:1 for
main text on white, 6.03:1 for muted text on white, 11.79:1 for rail text
and 7.60:1 for the active rail link. Full assistive-technology and browser
zoom acceptance remains open.

## Open evidence

Synthetic PDFs use generated geometry, text, and simple staff graphics.
They exercise the software routes for previews, exports and recovery.
Local OCR remains unavailable in a minimal Linux environment without the
supported Tesseract installation. The existing container path provides OCR.
Representative private scan quality, orchestral notation, annotation retention,
physical printing and device acceptance have separate criteria. See [the
remaining-work register](REMAINING_WORK.md) and [the manual acceptance
checklist](MANUAL_ACCEPTANCE_TESTS.md).
