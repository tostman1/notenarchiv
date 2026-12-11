import base64
import json
import random
from datetime import date

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_format import DOMAIN, MAX_BYTES, LicenseError, canonical, issue, verify

TODAY = date(2026, 12, 11)


@pytest.fixture
def key():
    # Public RFC 8032 test seed, not a secret or production key.
    return Ed25519PrivateKey.from_private_bytes(
        bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    )


@pytest.fixture
def payload():
    return dict(
        schema_version=1,
        product_id="notenarchiv-research",
        license_id="synthetic-001",
        licensee_id="synthetic-club",
        license_type="perpetual",
        issued_on="2026-12-01",
        key_id="k1",
        entitlements=["archive", "marchbook"],
    )


def check(raw, key, **kwargs):
    return verify(raw, {"k1": key.public_key()}, today=TODAY, **kwargs)


def unchecked(payload, key):
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return json.dumps({"payload": payload, "signature": base64.b64encode(key.sign(DOMAIN + raw)).decode()}).encode()


def test_valid_deterministic(key, payload):
    raw = issue(payload, key)
    assert raw == issue(dict(reversed(list(payload.items()))), key)
    result = check(raw, key)
    assert result.usable and result.signature_valid and result.code == "valid"
    assert result.entitlements == ("archive", "marchbook")
    assert canonical(payload).startswith(b'{"entitlements"')


def test_rfc8032_library_vector(key):
    assert (
        key.public_key().public_bytes_raw().hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
    )
    assert key.sign(b"").hex() == (
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555f"
        "b8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    )


@pytest.mark.parametrize(
    "mutation,code",
    [
        ({"schema_version": 2}, "unsupported_schema"),
        ({"schema_version": True}, "unsupported_schema"),
        ({"product_id": "other"}, "wrong_product"),
        ({"extra": 1}, "unknown_field"),
        ({"entitlements": ["admin"]}, "unknown_entitlement"),
        ({"entitlements": ["archive", "archive"]}, "duplicate_entitlement"),
        ({"entitlements": [1]}, "invalid_entitlements"),
        ({"license_id": "ä"}, "invalid_identifier"),
        ({"license_type": []}, "invalid_license_type"),
        ({"issued_on": "2026-02-30"}, "invalid_date"),
        ({"issued_on": "20261201"}, "invalid_date"),
        ({"valid_until": None}, "invalid_date"),
        ({"license_type": "trial"}, "missing_expiry"),
        ({"valid_from": "2026-12-20", "valid_until": "2026-12-10"}, "invalid_period"),
    ],
)
def test_strict_schema(key, payload, mutation, code):
    payload.update(mutation)
    result = check(unchecked(payload, key), key)
    assert result.code == code and not result.usable


def test_missing(key, payload):
    del payload["licensee_id"]
    assert check(unchecked(payload, key), key).code == "missing_field"
    with pytest.raises(LicenseError):
        issue(payload, key)


@pytest.mark.parametrize(
    "raw,code",
    [
        (b"{", "invalid_json"),
        (b"\xff", "invalid_json"),
        (b"[]", "invalid_envelope"),
        (b'{"payload":{},"payload":{}}', "duplicate_field"),
        (b'{"x":{"a":1,"a":2}}', "duplicate_field"),
        (b'{"x":NaN}', "invalid_json"),
        (b'{"x":Infinity}', "invalid_json"),
        (b"[" * 2000, "invalid_json"),
        (b" " * (MAX_BYTES + 1), "input_too_large"),
        (b'"hello"', "invalid_envelope"),
    ],
)
def test_malformed(key, raw, code):
    assert check(raw, key).code == code


def test_tampering_and_wrong_key(key, payload):
    raw = issue(payload, key)
    envelope = json.loads(raw)
    envelope["payload"]["entitlements"] = ["ocr"]
    assert check(json.dumps(envelope).encode(), key).code == "invalid_signature"
    other = Ed25519PrivateKey.from_private_bytes(b"\x01" * 32)
    assert check(raw, other).code == "invalid_signature"
    envelope["signature"] = base64.b64encode(b"\x00" * 64).decode()
    assert check(json.dumps(envelope).encode(), key).code == "invalid_signature"


@pytest.mark.parametrize("signature", ["!", "", "AA==", 1, "A" * 88, "=" * 88])
def test_signature_encoding(key, payload, signature):
    envelope = json.loads(issue(payload, key))
    envelope["signature"] = signature
    assert check(json.dumps(envelope).encode(), key).code == "invalid_signature_encoding"


@pytest.mark.parametrize(
    "fields,code",
    [
        ({"valid_until": "2026-12-10"}, "expired"),
        ({"valid_from": "2026-12-12"}, "not_yet_valid"),
        ({"issued_on": "2026-12-12"}, "not_yet_valid"),
        ({"installation_id": "install-a"}, "installation_mismatch"),
    ],
)
def test_authenticated_policy_status(key, payload, fields, code):
    payload.update(fields)
    result = check(issue(payload, key), key)
    assert result.signature_valid and not result.usable and result.code == code


def test_binding_dates_and_maintenance(key, payload):
    payload.update(installation_id="install-a", valid_until="2026-12-11", maintenance_until="2026-12-10")
    result = check(issue(payload, key), key, installation_id="install-a")
    assert result.usable and result.maintenance_current is False


def test_rotation(key, payload):
    raw = issue(payload, key)
    new = Ed25519PrivateKey.from_private_bytes(b"\x02" * 32)
    ring = {"k1": key.public_key(), "k2": new.public_key()}
    assert verify(raw, ring, today=TODAY).usable
    payload["key_id"] = "k2"
    rotated = issue(payload, new)
    assert verify(rotated, ring, today=TODAY).usable
    assert check(rotated, key).code == "unknown_key"
    assert verify(raw, {"k2": new.public_key()}, today=TODAY).code == "unknown_key"


def test_bounded_deterministic_malformed_corpus(key):
    generator = random.Random(51)
    for size in range(256):
        raw = generator.randbytes(size)
        result = check(raw, key)
        assert not result.usable
        assert not result.signature_valid
        assert result.entitlements == ()


def test_equivalent_json_spelling_has_same_meaning(key, payload):
    envelope = json.loads(issue(payload, key))
    # The signature authenticates canonical meaning, not whitespace or escapes.
    raw = json.dumps(envelope, indent=2).replace("synthetic-001", "synthetic-00\\u0031").encode()
    assert check(raw, key).usable


def test_duplicate_payload_field_is_rejected(key, payload):
    raw = issue(payload, key).replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1')
    assert check(raw, key).code == "duplicate_field"
