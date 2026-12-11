"""Schema v2 research tests: perpetual major-version licensing, no expiry."""

import base64
import json
from datetime import date

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_format import DOMAIN, DOMAIN_V2, MAX_MAJOR, LicenseError, canonical, issue, verify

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
        schema_version=2,
        product_id="notenarchiv-research",
        license_id="synthetic-v2",
        licensee_id="synthetic-club",
        license_type="perpetual",
        issued_on="2026-12-01",
        key_id="k1",
        licensed_major=2,
        deployment_type="desktop",
        installation_ids=["install-a", "install-b"],
    )


def check(raw, key, **kwargs):
    today = kwargs.pop("today", TODAY)
    context = {"installation_id": "install-a", "expected_major": 2, "expected_deployment": "desktop"}
    context.update(kwargs)
    return verify(raw, {"k1": key.public_key()}, today=today, **context)


def unchecked(payload, key):
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return json.dumps({"payload": payload, "signature": base64.b64encode(key.sign(DOMAIN_V2 + raw)).decode()}).encode()


def test_domains_are_distinct():
    assert DOMAIN == b"notenarchiv-offline-license-research-v1\x00"
    assert DOMAIN_V2 == b"notenarchiv-offline-license-research-v2\x00"
    assert DOMAIN_V2 != DOMAIN


def test_issuer_validates_missing_schema_before_selecting_domain(key, payload):
    del payload["schema_version"]
    with pytest.raises(LicenseError, match="^missing_field$"):
        issue(payload, key)


def test_valid_deterministic(key, payload):
    raw = issue(payload, key)
    assert raw == issue(dict(reversed(list(payload.items()))), key)
    result = check(raw, key)
    assert result.usable and result.signature_valid and result.code == "valid"
    assert result.license_id == "synthetic-v2"
    assert result.entitlements == () and result.maintenance_current is None
    assert canonical(payload).startswith(b'{"deployment_type"')


@pytest.mark.parametrize(
    "mutation,code",
    [
        ({"licensed_major": True}, "invalid_major"),
        ({"licensed_major": "2"}, "invalid_major"),
        ({"licensed_major": 0}, "invalid_major"),
        ({"licensed_major": -1}, "invalid_major"),
        ({"licensed_major": MAX_MAJOR + 1}, "invalid_major"),
        ({"deployment_type": "cloud"}, "invalid_deployment"),
        ({"deployment_type": 1}, "invalid_deployment"),
        ({"license_type": "term"}, "invalid_license_type"),
        ({"license_type": "trial"}, "invalid_license_type"),
        ({"installation_ids": "install-a"}, "invalid_installation_ids"),
        ({"installation_ids": []}, "invalid_installation_count"),
        ({"installation_ids": [1]}, "invalid_installation_id"),
        ({"installation_ids": ["install-\u00e4"]}, "invalid_installation_id"),
        ({"installation_ids": ["install-a", "install-a"]}, "duplicate_installation_id"),
        ({"issued_on": "2026-02-30"}, "invalid_date"),
        ({"valid_from": "2026-13-01"}, "invalid_date"),
        ({"extra": 1}, "unknown_field"),
        ({"product_id": "other"}, "wrong_product"),
    ],
)
def test_strict_v2_schema(key, payload, mutation, code):
    payload.update(mutation)
    result = check(unchecked(payload, key), key)
    assert result.code == code and not result.usable


@pytest.mark.parametrize("field", ["licensed_major", "deployment_type", "installation_ids"])
def test_missing_v2_field(key, payload, field):
    del payload[field]
    assert check(unchecked(payload, key), key).code == "missing_field"
    with pytest.raises(LicenseError):
        issue(payload, key)


@pytest.mark.parametrize(
    "legacy_field,value",
    [
        ("valid_until", "2027-01-01"),
        ("maintenance_until", "2027-01-01"),
        ("entitlements", ["archive"]),
        ("installation_id", "install-a"),
    ],
)
def test_legacy_commercial_fields_rejected(key, payload, legacy_field, value):
    # v2 is perpetual major-version licensing; legacy restriction fields are
    # not part of the supported schema.
    payload[legacy_field] = value
    result = check(unchecked(payload, key), key)
    assert result.code == "unsupported_schema" and not result.usable


@pytest.mark.parametrize(
    "overrides,code",
    [
        (dict(expected_major=1), "major_mismatch"),
        (dict(expected_major=3), "major_mismatch"),
        (dict(expected_deployment="server"), "deployment_mismatch"),
        (dict(installation_id="install-c"), "installation_mismatch"),
    ],
)
def test_policy_mismatches(key, payload, overrides, code):
    result = check(issue(payload, key), key, **overrides)
    assert result.signature_valid and not result.usable and result.code == code


def test_major_exact_match_is_the_only_version_check(key, payload):
    # The license grants exactly one major version; minor/patch are covered.
    assert check(issue(payload, key), key, expected_major=2).code == "valid"


@pytest.mark.parametrize(
    "overrides",
    [
        dict(expected_major=None),
        dict(expected_deployment=None),
        dict(installation_id=None),
    ],
)
def test_missing_caller_context(key, payload, overrides):
    result = check(issue(payload, key), key, **overrides)
    assert result.signature_valid and not result.usable and result.code == "missing_context"


@pytest.mark.parametrize(
    "overrides",
    [
        dict(expected_major=True),
        dict(expected_major=0),
        dict(expected_major=MAX_MAJOR + 1),
        dict(expected_major="2"),
        dict(expected_deployment="cloud"),
        dict(expected_deployment=1),
    ],
)
def test_invalid_caller_context(key, payload, overrides):
    result = check(issue(payload, key), key, **overrides)
    assert result.signature_valid and not result.usable and result.code == "invalid_context"


@pytest.mark.parametrize("count", [1, 2, 3])
def test_desktop_one_to_three_accepted(key, payload, count):
    payload["installation_ids"] = [f"install-{i}" for i in range(count)]
    result = check(issue(payload, key), key, installation_id="install-0")
    assert result.usable and result.code == "valid"


def test_desktop_four_rejected(key, payload):
    payload["installation_ids"] = [f"install-{i}" for i in range(4)]
    assert check(unchecked(payload, key), key).code == "invalid_installation_count"


def test_server_exactly_one_accepted(key, payload):
    payload.update(deployment_type="server", installation_ids=["nas-1"])
    result = check(issue(payload, key), key, installation_id="nas-1", expected_deployment="server")
    assert result.usable and result.code == "valid"


@pytest.mark.parametrize("count", [0, 2, 3])
def test_server_count_must_be_exactly_one(key, payload, count):
    payload.update(deployment_type="server", installation_ids=[f"nas-{i}" for i in range(count)])
    assert check(unchecked(payload, key), key).code == "invalid_installation_count"


def test_perpetual_never_expires(key, payload):
    raw = issue(payload, key)
    for today in (date(2027, 1, 1), date(2099, 1, 1), date(9999, 12, 31)):
        result = check(raw, key, today=today)
        assert result.usable and result.code == "valid"


def test_far_future_issue_is_not_yet_valid(key, payload):
    payload["issued_on"] = "9999-01-01"
    assert check(issue(payload, key), key).code == "not_yet_valid"


def test_valid_from_stays_supported(key, payload):
    payload["valid_from"] = "2027-01-01"
    assert check(issue(payload, key), key).code == "not_yet_valid"
    payload["valid_from"] = "2026-12-01"
    assert check(issue(payload, key), key).usable


def test_v2_signature_rejected_under_v1_domain(key, payload):
    # The schema-specific domain separator blocks cross-schema signature replay.
    forged = base64.b64encode(key.sign(DOMAIN + canonical(payload))).decode()
    envelope = json.dumps({"payload": payload, "signature": forged}).encode()
    assert check(envelope, key).code == "invalid_signature"


def test_downgrade_to_v1_is_rejected(key, payload):
    envelope = json.loads(issue(payload, key))
    envelope["payload"]["schema_version"] = 1
    result = check(json.dumps(envelope).encode(), key)
    assert not result.usable and not result.signature_valid and result.code == "unknown_field"


def test_tampered_major_is_caught_by_signature(key, payload):
    # Signature is authenticated before caller policy: a tampered major is a
    # signature failure, not a policy mismatch.
    envelope = json.loads(issue(payload, key))
    envelope["payload"]["licensed_major"] = 99
    assert check(json.dumps(envelope).encode(), key).code == "invalid_signature"
