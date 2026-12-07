# Notenarchiv UX prototype

Phase A is a local, independent UX laboratory. It is based on Main
`97cbdf2c8f6f369166da141dcca3412f363a847f` (PR #130). Remote Main and
completed GitHub Actions run `47703211729` were checked against this exact SHA.
The prototype uses semantic markup, shared CSS tokens, JavaScript modules and
the PDF.js distribution pinned by that checkout. Its only server is a
dependency-free Node loopback file service. The production application uses
Django, HTMX and its own archive, approval, storage and generation contracts.

## Delivery checkpoint

Start with the [design handoff](HANDOFF.md). The [feedback ledger](FEEDBACK.md)
records owner dispositions, and [TODO.md](TODO.md) holds the remaining work.

## Start and stop

Open CMD or PowerShell in this directory and run:

```powershell
node server.mjs
```

Open [the local prototype](http://127.0.0.1:4177/). Press **Ctrl+C** in the
server terminal to stop. If port 4177 is in use, set
`$env:NOTENARCHIV_PROTO_PORT = '4181'` before starting and use that port.
Node 22 or later is recommended. Runtime files and bundled PDF.js come from
the same worktree. There are no runtime npm installs, CDNs, production
settings, databases, network listeners outside loopback, or NAS dependencies.

**Erprobung im Browser.** Unter [Workflows](http://127.0.0.1:4177/#workflows)
gibt es einen geführten Ablauf mit Projektwahl und eigenem Fortschritt.
Die Übungen A–P lassen sich dort weiterhin einzeln aufrufen. Unter **Ansicht** wechseln Einfach, Standard
und Experte bei gleichbleibendem Arbeitsstand. **Einstellungen →
Benutzeroberfläche → Demo zurücksetzen** stellt den Ausgangszustand nach
Bestätigung wieder her. Exportiere gewünschte Rückmeldungen vor dem
Zurücksetzen. Browserprofile und Ports speichern ihre Demodaten getrennt.

**Rückmeldung.** Über **Rückmeldung** in der Seitenleiste lassen sich
Arbeitsbereich, Modus, Bezug und Kommentar lokal erfassen. Unter
**Einstellungen → Benutzeroberfläche** als JSON exportieren. Die Vorschau
hat stabile Hash-Routen und Bedienfelder mit stabilen Aktionskennungen.
Die Rückmeldung bleibt im Browserprofil. Der Export ermöglicht die lokale
Weitergabe als JSON.

## Scenarios and review order

| Scenario | Entry | Goal |
| --- | --- | --- |
| A / C / K | [New scan](http://127.0.0.1:4177/#szenario/A), [Batch](http://127.0.0.1:4177/#szenario/C), [Mode change](http://127.0.0.1:4177/#szenario/K) | Correct a voice, explicitly mark visual inspection, approve the demo assignment, and resume the same draft in another mode. |
| B / J / L | [Regions](http://127.0.0.1:4177/#szenario/B), [Booklet](http://127.0.0.1:4177/#szenario/J), [Recovery](http://127.0.0.1:4177/#szenario/L) | Edit and preview a source region, reach piece 87 by instrumental part, and recover damaged or missing demo inputs. |
| D / E / F / H | [New project](http://127.0.0.1:4177/#szenario/D), [Notation](http://127.0.0.1:4177/#szenario/E), [Missing part](http://127.0.0.1:4177/#szenario/F), [Replacement](http://127.0.0.1:4177/#szenario/H) | Assemble one shared list, add reserves, pick participants and compatible variants, recover a missing voice, and replace a work at its existing position. |
| G / I | [Historical excerpt](http://127.0.0.1:4177/#szenario/G), [Print preview](http://127.0.0.1:4177/#szenario/I) | Download one historical passage and inspect mixed A3, A4, A5 or alternative print layouts. |
| M / N / O / P | [Score workspace](http://127.0.0.1:4177/#szenario/M), [Ambiguous score](http://127.0.0.1:4177/#szenario/N), [Mixed scan](http://127.0.0.1:4177/#szenario/O), [Conductor folder](http://127.0.0.1:4177/#szenario/P) | Compare editions, reclassify score evidence, keep region roles separate and replay a historical two-sided sheet. Scenario N supplies the missing score in P. |

## Corpus and PDF controls

At startup the server generates 20 deterministic fixture PDFs, including one
intentionally invalid input. The fixtures cover multi-page digitally drawn
notation, page formats A3/A4/A5/170×120 mm/240×320 mm, tinted and skewed
scan approximations, repeated byte-identical input, mixed-format scores and
parts, and two intact 125-piece booklet versions. The bass booklet places
piece 87 on page 19 and the other version on page 18.

Two historical wind-band PDFs are optional, local and kept outside the
tracked tree: Sousa's `The Loyal Legion` full score (US Marine Band public-domain
edition) and the historical John Church `El Capitan` condensed score (scan
provided by BandMusic PDF Library). The local copy of each PDF is checked
against a pinned SHA-256 before it is served. Both are currently prepared in
this worktree. To reproduce them, run `node prepare-corpus.mjs`, then restart
the server. The [machine-readable corpus manifest](http://127.0.0.1:4177/corpus-manifest.json)
includes source, edition, rights basis, retrieval date, hash and transformations.
Rights evidence includes the [publisher statement][publisher], [historical edition
record][condensed] and [Austrian general term][austria]. The external originals
are available under **Partituren → Vergleichsdokument**. The project composer
uses the synthetic, transformable fixtures.

The viewer supports rasterized canvas rendering from local PDF bytes,
thumbnail navigation, zoom, fit, temporary rotation, expansion and search
within readable text layers. Region geometry produces actual cropped PDF
views and sequences. Scan preparation offers original, processed and
side-by-side views, including when expanded. Drag individual corners or
move a side in parallel. Each scan slider has an exact numeric field. Color,
grayscale and black-and-white are available alongside photo mode, which applies
geometry with the original tonal values. The demo presets change the existing
global tone controls. The generated PDF and saved page processing use these
values. Automatic corner proposals use coherent edges in
a local rendering and require manual confirmation. Inconclusive results
preserve the current frame. The enlarged view keeps the review tools accessible.
Saving a processed page makes it the source for matching region previews,
text-layer suggestions and cropping. Reviewed regions are grouped by work,
role and part or score type. For example, the mixed Alpenfanfare fixture can
produce a full score and a separate flute PDF. Each demo revision pins the
processing settings and region geometry in browser storage. The files are rendered when downloaded. Saving creates reviewed results.
Each result has a separate explicit Demo-Archiv publication action. New demo
outputs can use published results while earlier revisions remain available.
The compound queue item closes after publication and disposition of every
source page. Whole-file inspection separately requires each page to be
explicitly marked by the reviewer before confirming the assignment.
The assignment panel reads the synthetic PDF text layer and proposes catalog
matches or a new work for manual approval. Region suggestions use text within
the selected frame and map movement labels such as Satz II to existing catalog
entries. Region names are unique within each source document.

Archive work rows group their demo movements under a disclosure. Active
searches show matching movements. Bulk selection applies to visible rows.

Project settings include a folder path, emoji, optional contents and a
project-wide no-score option. Contents have independent paper, orientation,
column and font controls. The default uses the output paper or project format,
with 13 pt for marchbooks and two columns on sufficiently wide landscape
pages. New exports paginate and wrap titles before numbering the music pages.
Existing snapshots keep their saved layout policy. Batch export downloads a local ZIP containing
one complete PDF per participant. The print editor can position and rotate
content, including the first sheet, and override individual paper and margins.
Edited exports remain separate in the local history.

## Verification

Run the browser checks against the running server:

```powershell
npm ci
npm test
```

The test dependency is pinned separately from production. The script uses an
installed Chrome or Edge on Windows, or `NOTENARCHIV_BROWSER` for another
Chromium executable path. The current host used the pinned registry
archive and its verified integrity record because npm was unavailable.
Screenshot output is written to the ignored `screenshots/` directory. The
handoff links a curated synthetic subset committed under `handoff-images/`.
See [production follow-up](PRODUCTION-FOLLOW-UP.md) for prototype findings that
may warrant independent production verification. See
[coverage and limitations](DESIGN.md) for what the tests and screens
demonstrate. Owner acceptance remains open.

[publisher]: https://www.marineband.marines.mil/Portals/175/Docs/Audio/Complete%20Marches%20of%20JPS/Sousa%20Marches_Public%20Domain%20letter.pdf?ver=2019-08-27-092217-827
[condensed]: https://imslp.org/wiki/El_Capitan_March_(Sousa,_John_Philip)
[austria]: https://www.ris.bka.gv.at/eli/bgbl/1936/111/P60/NOR40173325
