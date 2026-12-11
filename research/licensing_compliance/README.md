# Distribution inventory drift tool

Research-only Python 3.12 standard-library tool. It performs no downloads, legal
classification or installer/application changes. Reuses the Dec-09 Python audit.

From repository root:

```powershell
$env:UV_LINK_MODE='copy'
uv run --locked python research/licensing_compliance/check_distribution.py check --root . --baseline research/licensing_compliance/baseline_inventory.json
uv run --locked pytest -q research/licensing_compliance/tests
```

Exit 0 means inventory matches, **not legal compliance**; 1 means drift; 2 means
missing/malformed inputs or inconsistent PDF.js manifest. Reports are sorted,
timestamp-free; `--report` optionally writes the check report. No private inputs.

To update after reviewing new dependencies/artifacts and their actual texts:

```powershell
uv run --locked python research/licensing_compliance/check_distribution.py build --root . --output research/licensing_compliance/baseline_inventory.json
```

Review the baseline diff and update `docs/licensing/distribution-compliance.md`
and proposed notices. Never regenerate solely to hide unexplained drift.
Inventory pins LF-normalized root lock bytes and runtime/dev reachability, edge markers,
Dockerfile and pyproject hashes, parsed Docker pins, Windows component records,
and vendor files. Marker reachability is a union, **not a platform resolver**;
actual selected wheels/SBOMs remain authoritative. Unreachable packages fail.
Root lock, Dockerfile, pyproject and HTMX text normalize only CRLF to LF to match
Git checkout semantics; all other byte changes remain detectable. PDF.js retains
exact bytes. Existing PDF.js manifest excludes itself and Git attributes. These
repository-text hashes are not hashes of packaged release artifacts.

Limits: no wheel unpacking, native closure extraction, APK source mirroring,
SPDX/legal inference or installer binary analysis. Research PoC dependencies use
their own lock and evidence file. Final image/Windows artifact notice closure is
a separate release gate, not established by this repository baseline.
