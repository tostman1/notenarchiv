"""Research-only offline format. No application imports, network or enforcement."""

import base64
import binascii
import json
import re
from dataclasses import asdict, dataclass
from datetime import date

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

MAX_BYTES = 16384
DOMAIN = b"notenarchiv-offline-license-research-v1\x00"
ENTITLEMENTS = frozenset({"archive", "marchbook", "ocr"})
REQUIRED = {"schema_version", "product_id", "license_id", "licensee_id", "license_type", "issued_on", "key_id"}
OPTIONAL = {"valid_from", "valid_until", "maintenance_until", "entitlements", "installation_id"}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


class LicenseError(ValueError):
    """Stable machine-readable failure code, without customer input in errors."""


@dataclass(frozen=True)
class Result:
    signature_valid: bool
    usable: bool
    code: str
    license_id: str | None = None
    entitlements: tuple[str, ...] = ()
    maintenance_current: bool | None = None

    def to_dict(self):
        return asdict(self)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise LicenseError("duplicate_field")
        result[key] = value
    return result


def _constant(_value):
    raise LicenseError("invalid_json")


def parse(raw: bytes):
    if len(raw) > MAX_BYTES:
        raise LicenseError("input_too_large")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        if isinstance(exc, LicenseError):
            raise
        raise LicenseError("invalid_json") from None


def _day(value):
    if type(value) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise LicenseError("invalid_date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise LicenseError("invalid_date") from None


def validate_payload(payload):
    if type(payload) is not dict:
        raise LicenseError("invalid_payload")
    if not payload.keys() >= REQUIRED:
        raise LicenseError("missing_field")
    if payload.keys() - REQUIRED - OPTIONAL:
        raise LicenseError("unknown_field")
    if type(payload["schema_version"]) is not int or payload["schema_version"] != 1:
        raise LicenseError("unsupported_schema")
    if payload["product_id"] != "notenarchiv-research":
        raise LicenseError("wrong_product")
    for key in ("license_id", "licensee_id", "key_id", "installation_id"):
        if key in payload and (type(payload[key]) is not str or not IDENTIFIER.fullmatch(payload[key])):
            raise LicenseError("invalid_identifier")
    if type(payload["license_type"]) is not str or payload["license_type"] not in {"perpetual", "term", "trial"}:
        raise LicenseError("invalid_license_type")
    days = {
        key: _day(payload[key])
        for key in ("issued_on", "valid_from", "valid_until", "maintenance_until")
        if key in payload
    }
    if payload["license_type"] in {"term", "trial"} and "valid_until" not in days:
        raise LicenseError("missing_expiry")
    if "valid_until" in days and days["valid_until"] < days.get("valid_from", days["issued_on"]):
        raise LicenseError("invalid_period")
    features = payload.get("entitlements", [])
    if type(features) is not list or len(features) > len(ENTITLEMENTS):
        raise LicenseError("invalid_entitlements")
    if any(type(item) is not str for item in features):
        raise LicenseError("invalid_entitlements")
    if len(set(features)) != len(features):
        raise LicenseError("duplicate_entitlement")
    if set(features) - ENTITLEMENTS:
        raise LicenseError("unknown_entitlement")
    # ASCII-only strings, integers and lists are a deliberately small JSON subset.
    return payload


def canonical(payload):
    validate_payload(payload)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode(
        "ascii"
    )


def issue(payload, private_key: Ed25519PrivateKey) -> bytes:
    signature = private_key.sign(DOMAIN + canonical(payload))
    raw = json.dumps(
        {"payload": payload, "signature": base64.b64encode(signature).decode("ascii")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    if len(raw) > MAX_BYTES:
        raise LicenseError("input_too_large")
    return raw


def verify(
    raw: bytes, trusted_keys: dict[str, Ed25519PublicKey], *, today: date, installation_id: str | None = None
) -> Result:
    """Trust keys come from the verifier, never from the license itself. Dates are UTC days."""
    authenticated = False
    try:
        envelope = parse(raw)
        if type(envelope) is not dict or envelope.keys() != {"payload", "signature"}:
            raise LicenseError("invalid_envelope")
        payload = validate_payload(envelope["payload"])
        signature_text = envelope["signature"]
        if type(signature_text) is not str:
            raise LicenseError("invalid_signature_encoding")
        try:
            signature = base64.b64decode(signature_text, validate=True)
        except (ValueError, binascii.Error):
            raise LicenseError("invalid_signature_encoding") from None
        if len(signature) != 64 or base64.b64encode(signature).decode("ascii") != signature_text:
            raise LicenseError("invalid_signature_encoding")
        key = trusted_keys.get(payload["key_id"])
        if key is None:
            raise LicenseError("unknown_key")
        try:
            key.verify(signature, DOMAIN + canonical(payload))
        except InvalidSignature:
            raise LicenseError("invalid_signature") from None
        authenticated = True
        if _day(payload["issued_on"]) > today or _day(payload.get("valid_from", payload["issued_on"])) > today:
            raise LicenseError("not_yet_valid")
        if "valid_until" in payload and today > _day(payload["valid_until"]):
            raise LicenseError("expired")
        if "installation_id" in payload and installation_id != payload["installation_id"]:
            raise LicenseError("installation_mismatch")
        maintenance = today <= _day(payload["maintenance_until"]) if "maintenance_until" in payload else None
        return Result(True, True, "valid", payload["license_id"], tuple(payload.get("entitlements", [])), maintenance)
    except LicenseError as exc:
        return Result(authenticated, False, str(exc))
