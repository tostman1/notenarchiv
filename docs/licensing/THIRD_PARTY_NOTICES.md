# Proposed third-party distribution notices

**DRAFT — research inventory-derived proposal, not a legally complete release
notice bundle.** Date: 2026-12-11. Application copyright/terms remain subject to
D-10 approval. No license for the application is granted by this document.

This software distribution may contain the components below, depending on the
platform and final artifact. Their original license terms apply independently.
Retain the full upstream texts, copyright notices, disclaimers and required NOTICE
files at their original package locations or in a clearly mapped notice directory.
This summary does not replace those texts or any corresponding-source duties.

## Product runtime proposal

- Django 5.2.19, asgiref 3.13.0, sqlparse 0.6.1: BSD-3-Clause.
- gunicorn 27.0.1 (Linux), whitenoise 6.12.0, charset-normalizer 3.5.3: MIT.
- pypdf 7.1.1: BSD-3-Clause.
- pypdfium2 5.15.2: wrapper BSD-3-Clause / Apache-2.0; PDFium
  159.0.8149.0 and bundled native components: full BUILD_LICENSES terms apply.
- ReportLab 5.1.0: BSD-style license; shipped Vera/DarkGarden fonts have separate
  notices and restrictions. Preserve the actual package font texts.
- Pillow 13.0.0: MIT-CMU wrapper; selected native libraries have separate notices.
- tzdata 2026.6 (Windows): Apache-2.0.
- PDF.js 6.5.438: Apache-2.0; local Foxit BSD-3 and Liberation Sans 1.07.4
  GPL-2.0 with its font exception. Full exception is in local vendor license files;
  this is not an OFL classification.
- HTMX 2.0.11: 0BSD; local original LICENSE and ORIGIN retained.
- CPython 3.12.16: PSF terms plus bundled third-party terms. Windows standalone
  build `20261026` includes additional native/runtime notices to reconcile.
- Alpine runtime and Tesseract 5.5.2-r0 / eng/deu data: exact package terms apply,
  including Apache-2.0 OCR/data and separate OS/native licenses. BusyBox/native
  source obligations and exact source availability remain release gates.

## Optional / build / research exclusions

Waitress 3.0.2 is a proposed Windows component only (ZPL-2.1 metadata; full selected
text pending). uv and Inno Setup are build inputs, not assumed installed runtime;
generated Inno installer code requires its own retained notices. Dev/test/CI tools
are not product components unless actually redistributed. The isolated Ed25519
prototype's PyCA/CFFI/pycparser are not production runtime dependencies.

## Required completion before distribution

See [inventory and release gaps](distribution-compliance.md) and existing
[verified receipts](../LICENSES.md). Attach full artifact-mapped texts; reconcile
all Python/native/OS/font/JS/installer components, modifications and source duties.
Obtain owner/legal approvals for ambiguous compatibility and final artifact
closure. No final installer/image acceptance or commercial terms are claimed.
