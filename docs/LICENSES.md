# Dependency license inventory (WP-01 mechanism, finalization in WP-51)

This inventory records direct and transitive Python dependencies in `uv.lock`,
packaged asset notices and evidence from built images. License declarations
come from package metadata, bundled notices and the identified SBOM.

## Direct dependencies

Verified against installed package metadata (`importlib.metadata`) of the
locked environment (foundation verification 2026-11-19; runtime pins checked
again on 2026-11-20 with uv 0.13.1 and CPython 3.12.14):

| Package | Pinned version | License (from package metadata) | Status |
| --- | --- | --- | --- |
| Django | 5.2.19 | BSD-3-Clause | Verified from SPDX metadata; current 5.2 LTS security patch |
| gunicorn | 27.0.1 | MIT | Verified from SPDX metadata; Linux production server |
| whitenoise | 6.12.0 | MIT | Verified from metadata (WP-02) |
| pypdf | 7.1.1 | BSD-3-Clause | Verified from downloaded/installed wheel metadata and LICENSE (WP-17) |
| pypdfium2 | 5.15.2 | BSD-3-Clause / Apache-2.0 plus native dependency notices | Verified from Windows and musllinux amd64 wheels (WP-17) |
| reportlab | 5.1.0 | BSD (installed package metadata/LICENSE) | WP-37a authoring; pure Python wheel, no optional shaping/rendering extras |
| pillow | 13.0.0 (transitive) | MIT-CMU (SPDX metadata) | ReportLab runtime dependency; wheel/native notices retained |
| charset-normalizer | 3.5.3 (transitive) | MIT (metadata) | ReportLab runtime dependency |
| pytest | 8.4.1 (dev) | MIT | Verified from metadata |
| pytest-django | 4.14.0 (dev) | BSD-3-Clause | Verified from metadata (WP-02) |
| ruff | 0.14.5 (dev) | MIT | Verified from metadata (classifier) |

## Locked transitive Python dependencies

Checked against the exact locked versions and the installed wheel metadata and
notices on 2026-12-09. The direct table already includes two runtime transitives,
Pillow and charset-normalizer.

| Package | Locked version | Wheel license evidence | Scope |
| --- | --- | --- | --- |
| asgiref | 3.13.0 | BSD-3-Clause, metadata and LICENSE | Runtime |
| sqlparse | 0.6.1 | BSD-3-Clause, LICENSE with non-endorsement clause | Runtime |
| tzdata | 2026.6 | Apache-2.0, metadata and notices | Windows runtime |
| colorama | 0.4.6 | BSD-3-Clause, LICENSE.txt with non-endorsement clause | Windows test dependency |
| iniconfig | 2.3.1 | MIT, SPDX metadata and LICENSE | Test dependency |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause, SPDX metadata and both license texts | Test dependency |
| pluggy | 1.7.0 | MIT, metadata and LICENSE | Test dependency |
| Pygments | 2.21.0 | BSD-2-Clause, SPDX metadata and LICENSE | Test dependency |

The dependency versions and wheel hashes remain locked. Final WP-51 acceptance
must reconcile the native libraries, operating-system packages, assets and
notices against the exact distribution SBOM. The owner still approves the
application's own license and copyright holder.

The preview Linux runtime additionally ships asgiref 3.13.0 (BSD-3-Clause,
package metadata) and sqlparse 0.6.1 (BSD-3-Clause, installed LICENSE including
the non-endorsement clause). tzdata 2026.6 is Windows-only in the Python lock
(Apache-2.0 metadata and bundled data notices); Linux zone data comes from the
pinned base image. Runtime wheel license files remain installed under
`/opt/venv/lib/python3.12/site-packages/*.dist-info/`. The official Python image
retains Python notices and Alpine's installed package/license metadata. CI generates a CycloneDX image SBOM;
release evidence records its exact source revision and registry digest.

Build-only uv 0.13.1 is copied from its digest-pinned official image; it is not
present in the runtime image. Test/security tools (Playwright, pip-audit,
Trivy) are CI-only and do not run on the NAS. Full future native/OCR/printing
dependency and project-license acceptance remains WP-51 / D-10.

The browser smoke uses playwright-core 1.62.1 (Apache-2.0, verified from its
package.json). This test-only Node dependency runs outside the application.

## Editor candidate image inventory

The Container job for exact PR #141 head
`0aac3773d45c0b3ecc689ab785e5ea2fc0a309a1` produced an amd64 image
and CycloneDX 1.7 inventory in
[run 48410200500](https://github.com/tostman1/notenarchiv/actions/runs/48410200500).
The [artifact archive](https://github.com/tostman1/notenarchiv/actions/runs/48410200500/artifacts/16337304951)
has SHA-256 `3fc8bf9dd15b52e5132ec5c16b78b0537d1e06dda4f2f623d7491811e208d3a5`.
The image ID is
`sha256:99ba3413cd7d2742bb20a71e21adfd777a3f89b2ce9990247e99c9629438a291`.
The inventory lists Alpine 3.24.4, SQLite 3.54.1-r0, Tesseract 5.5.2-r0
and 11 Python distributions. The latter include base-image pip 25.0.1
(MIT) and the locked application runtime wheels. The Alpine distribution
record and `.python-rundeps` entry have no license field in the report.
The OS package and native wheel notices still require a distribution-level
reconciliation for the exact release, including libraries shipped inside
wheels and vendored fonts and JavaScript. The image ID identifies this CI artifact. Use release evidence for the
published release digest.

## Policy

### Local OCR runtime (WP-24 increment, 2026-11-27)

The Alpine 3.24 runtime adds `tesseract-ocr`, `tesseract-ocr-data-deu` and
`tesseract-ocr-data-eng`, each pinned to `5.5.2-r0`. The reviewed
[Alpine APKBUILD](https://github.com/alpinelinux/aports/blob/88850a34f2f6651da71b267289f38cfdad477505/community/tesseract-ocr/APKBUILD)
records Apache-2.0, Tesseract 5.5.2 and tessdata 4.1.0 (not tessdata_fast).
Upstream Tesseract's 5.5.2 LICENSE was inspected. Package signatures verify
OS downloads; installed package metadata and the existing generated image
SBOM cover the native dependency closure. No new Python wrapper is shipped.
Full distribution-notice finalization remains WP-51; this is not a release.

WP-37a generated German pages use the unmodified `reportlab/fonts/Vera.ttf`
distributed in the pinned ReportLab wheel. Its installed
`bitstream-vera-license.txt` was inspected: Bitstream copyright/trademark and
permission notices are retained with the font in the runtime wheel. Redistribution
with software is permitted; the font is not sold independently or modified.
Unsupported characters outside the font coverage fail explicitly rather than
silently rendering replacement glyphs. Other bundled ReportLab font license files
(including DarkGarden notices) remain installed even though those fonts are unused.

- Every new dependency added by a later work package is added to this table
  with its license taken from `uv.lock` / package metadata, not from memory.
- Transitive dependencies, OS packages, native libraries, bundled fonts and
  vendored JavaScript are inventoried when they ship (WP-51), with notices
  distributed as required by their licenses.
- A `LICENSE` file for this project itself is added only after the owner
  approves license and copyright holder (see DECISIONS.md D-10).
- Private distribution is not an exemption from third-party notice
  obligations (OP-06).

## Regeneration

Use `uv.lock` for the resolved versions and hashes. Inspect the locked
distribution's metadata and bundled notices for its license. For example:

```sh
uv run --locked python -c "from importlib.metadata import distribution; d=distribution('Django'); print(d.metadata['License-Expression'] or d.metadata['License']); print(d.metadata.get_all('License-File'))"
```

## PDF native foundation (WP-17, 2026-11-21)

Official PyPI 5.15.2 wheels were downloaded and their PyPI SHA-256 checked:

- Windows amd64: `74d1bace34fb01c660d0b64344d5a4b7d276942b7c6623c88ab59ea21c5acfbd`.
- musllinux 1.2 amd64: `ef452a7178744196d4ff97029f46b56a13817346fc7ee0473c75643512276b3a`.
- pypdf 7.1.1 universal: `04c5680d4b4cfa04ab505b09393fc949860c34a4dad6565284d11a2f5c3ce8b1`.

The PDFium version JSON records 159.0.8149.0, without V8/XFA flags. The musl
wheel bundles libgcc/libstdc++ with their GCC runtime exception notices, and
retains BUILD_LICENSES for PDFium, Abseil, AGG, Dragonbox, fast_float, FreeType,
HarfBuzz, Highway, ICU, lcms, libjpeg-turbo, OpenJPEG, libpng, libtiff, simdutf
and zlib. Keep the wheel's complete `*.dist-info/licenses/` tree in the image;
this includes the applicable BSD/MIT/Apache/FreeType/ICU/Boost/runtime-exception
texts and platform-specific notices, not just the Python wrapper's license.
The wheel's documentation license (CC-BY-4.0) is also retained. No native source
or bundled notice is modified. References: [official package](https://pypi.org/project/pypdfium2/5.15.2/),
[platform support](https://pypdfium2-team.github.io/pypdfium2/platforms.html).
Actual musl loading/rendering and image vulnerability checks passed in CI
44844708708 (PR #14); wheel availability alone was not used as runtime evidence.

PDF fixtures use original synthetic text, paths, pixels and Type3 glyphs.
Base-14 Helvetica references do not distribute a font binary. No real music or
third-party score fixture is copied. Font authoring for later generated covers
still needs its own bundled Unicode font/notice selection (WP-37a/WP-51).

## Local PDF.js preview assets (WP-18)

PDF.js `pdfjs-dist` 6.5.438 was obtained from the official npm registry; the
tarball SHA-512 was checked against registry integrity before extraction.
Unmodified module/worker, CMaps and standard fonts are under
`static/vendor/pdfjs/`, with origin/integrity recorded in `ORIGIN.md`.
PDF.js is Apache-2.0 (actual registry metadata and retained LICENSE).
Foxit PFBs use BSD-3-Clause (retained LICENSE_FOXIT). Unmodified Liberation
Sans 1.07.4 TTFs use GPL-2.0 with the Liberation font exception, not OFL
(retained LICENSE_LIBERATION includes the exception and full GPL text).
Upstream identifies the exact font release in
`external/standard_fonts/README.md`; source origin is recorded with the assets.
No JavaScript/Python package manager or CDN is needed at application runtime.

## Local HTMX matrix updates (WP-33b)

HTMX 2.0.11 maintenance release (2026-11-01), 0BSD verified from upstream
tagged package.json and retained LICENSE. Unmodified official release asset hash
verified against GitHub metadata; see `static/vendor/htmx/ORIGIN.md`. Runtime uses
only the local asset, with eval/script execution/history caching disabled and
same-origin requests. HTMX 4.x migration is not needed for the approved 2.x
template interaction contract. No runtime npm/CDN requirement.

## WP-51 isolated distribution research extension (2026-12-11)

The Dec-09 direct/transitive Python audit above is reused unchanged. Additional
[artifact inventory and gaps](licensing/distribution-compliance.md),
[draft distribution notices](licensing/THIRD_PARTY_NOTICES.md) and
[deterministic drift tool](../research/licensing_compliance/README.md) extend
platform/native/font/installer scope. These are research evidence, not final
artifact acceptance. Application terms/copyright remain subject to D-10 approval.
The [offline licensing proposal](offline-license-design.md) is independent of
third-party licensing and AR-27 music rights; no production enforcement is added.
