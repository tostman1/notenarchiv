# Windows offline installer development

## Verified input contract

Python.org's 3.12 line now ships security releases as source. Use the x64
install-only archive of CPython 3.12.16 from Astral's immutable 20261026 release.
Its archive includes the private interpreter, license and Visual C++ runtime DLLs.
Reconcile the bundled CPython, OpenSSL, SQLite, VC runtime and other notices for
the exact distribution. A stale 3.12.10 embed ZIP would omit later security fixes.
[CPython release](https://www.python.org/downloads/release/python-31216/)
[Astral build release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261026)

The [component inventory](../deploy/windows/components.json) pins the archive,
uv and the Inno Setup 7.1.1 compiler installer to immutable release URLs and
SHA-256 hashes. The compiler installer is a build input. The first acquisition
also verified a valid Windows Authenticode signature on that compiler installer.
The eventual setup executable will have its own signing and release evidence.
[Inno Setup release](https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1)

Run `python scripts/windows_build_inputs.py .dev/windows-inputs --extract-runtime
--stage-wheels` on a Windows x64 build host with Python 3.12 available for the
build script. Use a fresh staging directory. The script rehashes cached native
inputs, exports the canonical lock with the pinned uv, downloads wheel-only
dependencies with hash enforcement, records selected wheel URLs and hashes, and
installs only from the local wheel set. It leaves the compiler installer sealed.
The end-user installer must ship the assembled application and runtime.

On Windows 11 Pro x64 build 26200 the selected archive started Python
3.12.16 AMD64 and loaded SQLite 3.53.1 through its own interpreter. The
staging run selected 11 locked wheels, including the x64 PDFium and Pillow
wheels and Windows timezone data. The local wheel-only installation passed
`pip check`. The pinned interpreter passed the existing synthetic shared
runtime proof for initialization, single instance, loopback auth/CSRF, worker
shutdown and SQLite restore. The test is a runtime staging result, with
native publication and an installed desktop package outside its coverage.

## Technical preview setup

The German Inno Setup preview bundles the shared app, collected static assets,
private Python 3.12.16 and the locked Windows runtime with Waitress 3.0.2.
Install to an empty directory on a fixed local drive. Remove any registered
preview before using a different directory. The Start menu entry runs the
synthetic runtime proof in temporary roots. The proof checks a real loopback
connection, authentication, CSRF, rejected duplicate instance and occupied
port, ignored untrusted forwarded scheme, worker shutdown and SQLite restore.
Gunicorn continues to serve the Linux delivery.

The unsigned local setup was built from exact source
`3d837aad88a04ae16b02b4e5298eb4e7026ff10e`. Its SHA-256 is
`303659507c95106776861e8dbd1c75f9f24e0de6abc6c8ab1f56cbea8609375b`.
Actual first install, uninstall, reinstall and a second uninstall passed
using a path with spaces and an umlaut on Windows 11 Pro x64 build 26200.
An independent synthetic data marker survived both uninstalls. This does
not verify application-data migration, downgrade, or network isolation.
The installer also rejected an occupied synthetic target and preserved its bytes.
The first attempt exposed bytecode writes into the installed code. The
launcher now suppresses them, and the smoke harness waits for Inno's
detached uninstaller cleanup to finish. The tested artifact was unchanged
during the latter harness correction.

The additional safeguards were independently built and tested at
`0e5a932dabe414491a9b71cbbd9a443c5ca0b811`. The resulting setup SHA-256
was `6f5d2bf7312a57a34346495ddabc15fc670732f5fc37cfc3cc8d49b36abdc8c1`.
The installer rejected a second fresh directory while the first setup was
registered, and the marker survived both uninstalls. The fixed-drive check
is present in the installer. A mapped-drive fixture was unavailable locally.

The manually dispatched [runtime-proof workflow](../.github/workflows/windows-runtime-proof.yml)
requires an exact successful Main CI run for the checked-out revision. An
optional approved preview tag must identify that same commit. It uses a
Windows 2025 runner, pinned actions and build inputs, exercises the
produced installer and publishes the checksum, manifests and verification
record as workflow artifacts. Ordinary PRs retain the existing CI.
Actionlint passed locally. This workflow has no hosted build evidence yet.

The preview installer is a technical test candidate with no native managed
archive writes, bundled OCR or production desktop launcher. Use the
[German instructions](BETRIEB.de.md#windows-technikvorschau) for its scope.

## Target storage and process boundaries

| Purpose | Proposed Windows location |
| --- | --- |
| Installed executable, private Python/OCR and shared templates/assets | Selected local install directory. Default under `%LOCALAPPDATA%\Programs\Notenarchiv`. |
| Settings and application secret | Private `%LOCALAPPDATA%\Notenarchiv\config` |
| Authoritative SQLite database and SQLite sidecars | Separate directory under `%LOCALAPPDATA%\Notenarchiv\data` |
| Logs | Separate directory under `%LOCALAPPDATA%\Notenarchiv\logs` |
| Scratch | Explicit private scratch roots under application data, with publication staging on the target filesystem |
| RAW, CLEAN, PROCESSED, status and exports | Distinct explicitly selected local NTFS roots with the corresponding ownership and ACL rules |
| Backup destination | Independently selected protected destination, with documented retention |

Use the common Django application, WhiteNoise static assets, SQLite migration
history and existing worker. The preview verifies Waitress bound explicitly to
`127.0.0.1`. Reuse the shared readiness and worker shutdown contracts. Protect
setup, migration and startup with one application instance lock. Keep login and
CSRF active and do not enable the development-login token. Prefer the installed
system browser for the first candidate after offline supported-browser evidence.
An embedded WebView2 can be considered after verifying offline distribution,
patching and licensing. [Waitress listen options](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html)

Windows setup tooling and application-runtime paths need separate trust checks.
Reject reparse points, foreign ownership where relevant, overlapping paths and
unsupported write targets. Mapped, network and removable drives require
independent evidence. Keep installed code and the data path separate on upgrade
and removal. Quiesce the app and worker before a consistent pre-migration backup.
Verify and retain the prior application version and its compatible recovery
state. Restore into separate roots and verify before switching back.

## Open acceptance

- Provision an isolated synthetic NTFS RAW directory owned by a separate
  identity. Verify persistent denial with all reader handles closed for the
  normal non-admin launcher, web, worker and children. Keep real archive
  permissions and system-wide settings outside that test.
- Complete safe native writable publication and deterministic crash recovery
  under WP-06p. Native managed writes remain gated.
- Complete the supervised desktop launcher, pinned OCR executable and languages,
  release-level distribution notices/SBOM, Authenticode support and full release
  setup exercises. Tesseract upstream publishes Windows source and
  links external builds. Verify an exact binary dependency closure and its
  terms, or build from reviewed pinned source and toolchain inputs.
  [Upstream Tesseract download guidance](https://github.com/tesseract-ocr/tessdoc/blob/main/Downloads.md)
- Verify the actual generated setup on a clean Windows x64 environment with
  network access disabled, including install/start, update failure, rollback,
  uninstall and reinstall with retained data. Hosted runner results and
  standalone interpreter startup are preliminary evidence.
