# Offline license research PoC

Not production code or legal terms. See `../../docs/offline-license-design.md`.
No Django imports, database, network requests or archive writes. Issuer demo uses
synthetic identity and in-memory fresh key; tests use a published RFC test vector.
No private key files are generated or committed. An attacker controlling the host
can bypass verification; expiry and random binding are not strong offline DRM.

Run from repository root (Python 3.12 and uv):

```powershell
$env:UV_LINK_MODE='copy' # avoids OneDrive hardlink incompatibility
uv sync --project research/offline_licensing --locked
uv run --project research/offline_licensing --offline python research/offline_licensing/cli.py demo
uv run --project research/offline_licensing --offline pytest -c research/offline_licensing/pyproject.toml research/offline_licensing/tests
```

Dependency staging needs access once; verification itself has no network code.
The demo prints a signed envelope/public key/result, never its private key. Save
only the `license` envelope as a synthetic JSON file within this research folder
to experiment with the CLI:

```powershell
uv run --project research/offline_licensing --offline python research/offline_licensing/cli.py verify research/offline_licensing/synthetic.json --key-id demo --public-key-hex <64-hex-characters> --today 2026-12-11
```

Exit 0 usable, 1 rejected license, 2 CLI input/read failure. JSON status distinguishes
signature authenticity from usability; invalid results never grant entitlements.
Dates are explicit UTC calendar days; `valid_until` inclusive. Maintenance status
does not disable perpetual use. License type and entitlements are research-only
allowlists. Public keys provided on command line are a **test trust anchor**, not
an approved production trust source. Real verifier keys must be in trusted code.
`issue(payload, Ed25519PrivateKey)` is the generator API; intentionally no private
key file loading CLI. Review and tests must precede any future production reuse.
