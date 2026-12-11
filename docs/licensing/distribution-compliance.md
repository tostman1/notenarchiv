# Distribution compliance inventory — WP-51 research extension

Status: partial verified repository inventory, **not final artifact acceptance**.
Date: 2026-12-11; base `63e33907b21f48e101d9d27d2904d5c4a0825529`.
OP-06, WP-51, D-10, V-02 and V-07 apply. AR-27 music rights are excluded.
The Dec-09 direct/transitive Python audit in [LICENSES](../LICENSES.md) is reused,
not repeated. SPDX/classifiers alone do not discharge redistribution obligations.

## Artifact and scope inventory

| Component / evidence | Scope | Obligations / remaining evidence |
| --- | --- | --- |
| 11 runtime / 8 dev distributions in root `uv.lock` | Runtime union includes Windows tzdata; gunicorn Linux; dev/test excluded from product | Existing wheel text audit establishes Django/asgiref/sqlparse BSD-3, gunicorn/whitenoise/charset-normalizer MIT, pypdf BSD-3, reportlab BSD, Pillow MIT-CMU, tzdata Apache-2.0; preserve exact dist-info texts; platform selection differs |
| pypdfium2 5.15.2 / PDFium 159.0.8149.0 | Wheel-bundled native runtime | Wrapper BSD-3/Apache-2.0 does not replace BUILD_LICENSES; retain native closure. Existing Windows/musl wheel hashes and no V8/XFA configuration evidence remain in LICENSES; GCC/libstdc++ runtime exceptions need exact binary/source mapping |
| Pillow 13.0.0 native wheel libraries | Runtime, platform-specific | Retain wheel bundled notices for selected image/Windows wheel; library linking/source terms cannot be inferred from Pillow wrapper alone |
| ReportLab Vera and DarkGarden fonts | Fonts shipped by package, even if unused | Retain Vera permission/trademark restrictions; renamed modified fonts have conditions. Retain DarkGarden texts for shipped assets; unused is not unshipped |
| PDF.js 6.5.438 module/worker/CMaps/fonts | Shipped local browser runtime | Apache-2.0 and upstream notices; Foxit BSD-3 and Liberation Sans 1.07.4 GPL-2 with font exception texts already local. Do not relabel Liberation as OFL or treat font exception as blanket GPL waiver |
| HTMX 2.0.11 | Shipped local JS | 0BSD actual local LICENSE/ORIGIN; preserve attribution voluntarily even where no notice condition |
| CPython 3.12.16 Alpine base / standalone Windows 3.12.16+20261026 | Runtime, platform-specific | PSF license plus exact bundled components; Windows staged archive hash pinned. VC runtime license present in prior staging evidence; final OpenSSL/SQLite/libffi/other native notice reconciliation open |
| Alpine 3.24.4 image and APK closure | Shipped OS/native runtime | Existing image SBOM evidence, not a blanket image license. BusyBox GPL-2 requires corresponding-source/offer procedure for exact shipped binaries; musl MIT, OpenSSL Apache-2.0, SQLite public-domain claim require package/source evidence. GCC runtime exceptions/krb5 notices and all remaining closure require reconciliation |
| Tesseract 5.5.2-r0 and eng/deu data | Alpine runtime OCR | Prior pinned APKBUILD commit and tessdata 4.1.0 Apache-2.0 evidence reused; retain notices and mark modifications. Windows OCR executable/native/data closure still unselected/unaccepted |
| Waitress 3.0.2 | Optional Windows server candidate, NOT root lock | Official PyPI metadata identifies ZPL-2.1; verify selected release LICENSE before distribution, retain notices and distinguish changes. No dependency added |
| uv 0.13.1 Docker / 0.13.13 Windows | Build only, absent runtime image | MIT OR Apache-2.0; build tool license not automatically a runtime dependency. Review compiler/tool redistribution separately if bundled |
| Inno Setup 7.1.1 | Compiler build input; generated installer code shipped | Pinned `is-7_1_1/license.txt` custom Inno Setup License: binary copyright/notice retention and no origin misrepresentation. Final installer runtime notices needed, not just compiler receipt |
| pytest, pytest-django, Ruff and test transitives | Dev/test only | Existing inventory retained; exclude environments/caches from final product; licenses apply if these tools are redistributed |
| Playwright-core 1.62.1, pip-audit, Trivy | CI/test/audit only | Not product dependencies; review exact tool notices if redistributing tools. No service added |
| PyCA cryptography/CFFI/pycparser | Research only, separate lock | [Actual wheel evidence](../../research/offline_licensing/DEPENDENCY-EVIDENCE.md); not production dependencies. Native OpenSSL/libffi closure still a future packaging gate |

## Verified pins and prior artifact evidence

The [deterministic baseline](../../research/licensing_compliance/baseline_inventory.json)
records 19 locked third-party distributions, 193 vendor files, ten APK pins,
Docker base/build image digests and three Windows input records. It detects
structural/byte drift, not legal completeness. Its runtime scope is a marker
union, not proof of the installed package set on each platform.

Existing SBOM: PR-141 head `0aac3773d45c0b3ecc689ab785e5ea2fc0a309a1`,
run `48410200500`, artifact `16337304951`, SHA-256
`3fc8bf9dd15b52e5132ec5c16b78b0537d1e06dda4f2f623d7491811e208d3a5`.
Image digest `99ba3413cd7d2742bb20a71e21adfd777a3f89b2ce9990247e99c9629438a291`.
This historical image evidence is **not** a newly built image for this branch.
Its base pip 25.0.1 and packages without license fields require reconciliation;
`.python-rundeps` is not itself legal evidence. Current Dockerfile pins also
include later patched native packages; final actual-image SBOM must be regenerated.

Official-source additions: [Waitress PyPI](https://pypi.org/pypi/waitress/3.0.2/json)
(candidate metadata, not a full-text acceptance) and
[pinned Inno license](https://github.com/jrsoftware/issrc/blob/is-7_1_1/license.txt).
Existing local vendor texts and wheel/license receipts take precedence over labels.

## Release obligations and unresolved gates

1. Assemble actual selected wheel dist-info/licenses, PDFium BUILD_LICENSES,
   Pillow native notices, Python/native licenses, JS/font texts and installer
   runtime notices into each distribution, preserving copyright/disclaimers and
   required NOTICE text. Current Docker copy of `docs/LICENSES.md` as a notice
   summary is **not** proof that all full texts are shipped.
2. Reconcile complete final image SBOM/APK inventory and Windows installation
   tree against source receipts. Record exact hashes, versions, upstream texts,
   modifications and artifact paths. An unclassified package blocks acceptance.
3. Establish corresponding-source availability for GPL/LGPL or other affected
   native components, including build/patch material and any required relinking
   conditions. A source URL alone is not automatically a compliant source offer.
   Verify BusyBox and GCC/native exceptions with exact package terms/legal review.
4. Verify font exceptions and Inno installer terms against final shipped assets.
   Do not infer proprietary application compatibility from a permissive wrapper
   when bundled native/fonts have different terms. Flag ambiguous linking,
   modified-font and source-offer cases for appropriate legal review.
5. Owner approves copyright holder/application terms (D-10) and final license
   compatibility/distribution closure (V-02/V-07). No authoritative LICENSE,
   commercial model, release or production integration is approved here.

No final Windows installer or new Docker artifact was built by this task.
Remaining evidence is explicit rather than claiming future-artifact acceptance.

## Reproducible update procedure

Run [inventory check](../../research/licensing_compliance/README.md); inspect every
drift. For a changed/new package, collect exact selected artifact and hash, full
bundled license/NOTICE text, native closure and upstream version/source receipt.
Classify shipped/build/dev/test/optional/platform scope; update this inventory and
[proposed notices](THIRD_PARTY_NOTICES.md). Regenerate baseline only after review.
For release, add final SBOM/tree comparison and retained-text/source-availability
checks; record owner/legal decisions separately. The tool performs no legal
classification, wheel unpacking or source-offer generation.
