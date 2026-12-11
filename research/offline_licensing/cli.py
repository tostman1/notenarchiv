"""Synthetic issuer/verifier demonstration; keys exist only in memory."""

import argparse
import json
from datetime import date
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from license_format import MAX_BYTES, issue, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo")
    check = commands.add_parser("verify")
    check.add_argument("license", type=Path)
    check.add_argument("--key-id", required=True)
    check.add_argument("--public-key-hex", required=True)
    check.add_argument("--today", type=date.fromisoformat, required=True)
    check.add_argument("--installation-id")
    check.add_argument("--expected-major", type=int)
    check.add_argument("--expected-deployment", choices=("desktop", "server"))
    args = parser.parse_args()
    if args.command == "demo":
        key = Ed25519PrivateKey.generate()
        payload = {
            "schema_version": 2,
            "product_id": "notenarchiv-research",
            "license_id": "synthetic-demo",
            "licensee_id": "synthetic-association",
            "license_type": "perpetual",
            "issued_on": "2026-12-01",
            "key_id": "demo",
            "licensed_major": 2,
            "deployment_type": "desktop",
            "installation_ids": ["desktop-1", "desktop-2", "desktop-3"],
        }
        raw = issue(payload, key)
        output = {
            "license": json.loads(raw),
            "public_key_hex": key.public_key().public_bytes_raw().hex(),
            "result": verify(
                raw,
                {"demo": key.public_key()},
                today=date(2026, 12, 11),
                installation_id="desktop-1",
                expected_major=2,
                expected_deployment="desktop",
            ).to_dict(),
        }
        print(json.dumps(output, sort_keys=True))  # noqa: T201 - explicit CLI output
        return 0
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(args.public_key_hex))
        with args.license.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        result = verify(
            raw,
            {args.key_id: key},
            today=args.today,
            installation_id=args.installation_id,
            expected_major=args.expected_major,
            expected_deployment=args.expected_deployment,
        )
    except (OSError, ValueError):
        print('{"code":"invalid_cli_input","usable":false}')  # noqa: T201
        return 2
    print(json.dumps(result.to_dict(), sort_keys=True))  # noqa: T201
    return 0 if result.usable else 1


if __name__ == "__main__":
    raise SystemExit(main())
