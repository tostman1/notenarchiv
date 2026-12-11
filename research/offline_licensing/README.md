# Offline license research PoC

Not production code or legal terms. See `../../docs/offline-license-design.md`.
No Django imports, database, network requests or archive writes. Issuer demo uses
synthetic identity and in-memory fresh key; tests use a published RFC test vector.
No private key files are generated or committed. An attacker controlling the host
can bypass verification; expiry and random binding are not strong offline DRM.

Schema v2 is the research model for the owner's perpetual major-version
licensing: required `licensed_major` (positive integer, bounded),
`deployment_type` (desktop/server) and unique `installation_ids` (desktop 1-3,
server exactly 1); optional `valid_from` only. Only `perpetual` is valid;
`valid_until`, `maintenance_until`, `entitlements` and the legacy
`installation_id` are rejected, so a v2 license never expires and has no tiers
or maintenance cutoff. v2 signs a distinct `-v2` domain; v1 remains the
unchanged legacy research format. Verifying a v2 license requires caller
context: exact `expected_major` (minor/patch are covered by the major match),
`expected_deployment` and the local `installation_id`; missing or invalid
context is an explicit error. v1 verification ignores the v2-only options.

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
uv run --project research/offline_licensing --offline python research/offline_licensing/cli.py verify research/offline_licensing/synthetic.json --key-id demo --public-key-hex <64-hex-characters> --today 2026-12-11 --installation-id desktop-1 --expected-major 2 --expected-deployment desktop
```

Exit 0 usable, 1 rejected license, 2 CLI input/read failure. JSON status distinguishes
signature authenticity from usability; invalid results never grant entitlements.
Dates are explicit UTC calendar days; `valid_until` inclusive (v1). Maintenance status
does not disable perpetual use (v1 only). License type and entitlements are v1
research-only allowlists; v2 is perpetual-only with no expiry, tiers or maintenance.
Public keys provided on command line are a **test trust anchor**, not
an approved production trust source. Real verifier keys must be in trusted code.
`issue(payload, Ed25519PrivateKey)` is the generator API; intentionally no private
key file loading CLI. Review and tests must precede any future production reuse.
