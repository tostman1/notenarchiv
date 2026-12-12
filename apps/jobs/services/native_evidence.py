"""Bounded Windows publication evidence stored beside the logical intent."""

import re
from pathlib import PurePosixPath

from core.files import _staging
from core.files_windows import component
from core.paths import relative_path, storage_key

_FIELDS = {"version", "root", "stage", "target", "size", "sha256"}
_ID_FIELDS = {"volume", "file_id"}
_MAX_ATTEMPTS = 5
_LOGICAL_FIELDS = ("target", "sha256", "size")


def _identity(value, *, fields):
    if type(value) is not dict or set(value) != fields:
        raise ValueError("Invalid native publication identity")
    for field, pattern in (("volume", r"[0-9a-f]{16}"), ("file_id", r"[0-9a-f]{32}")):
        if type(value[field]) is not str or re.fullmatch(pattern, value[field]) is None:
            raise ValueError("Invalid native publication identity")


def validate(evidence, attempt, *, job_id):
    """Validate persisted proof without accessing the filesystem."""
    if type(evidence) is not dict or set(evidence) != _FIELDS:
        raise ValueError("Invalid native publication evidence")
    if type(evidence["version"]) is not int or evidence["version"] != 1:
        raise ValueError("Unsupported native publication evidence version")
    _identity(evidence["root"], fields=_ID_FIELDS)
    stage = evidence["stage"]
    _identity(stage, fields=_ID_FIELDS | {"path"})
    _staging(stage["path"])
    stage_path = PurePosixPath(stage["path"])
    if stage_path.parts[1] != job_id.hex:
        raise ValueError("Native stage must belong to the fenced job")
    if stage_path.stem != f"attempt-{attempt}":
        raise ValueError("Native stage must belong to the exact attempt")
    if stage["volume"] != evidence["root"]["volume"] or stage["file_id"] == evidence["root"]["file_id"]:
        raise ValueError("Native stage must identify a separate file on the managed root volume")
    target = PurePosixPath(relative_path(evidence["target"]))
    if storage_key(target.parts[0]) == ".staging" or len(target.parts) > 64:
        raise ValueError("Unsafe native publication target")
    for part in target.parts:
        component(part)
        if len(part.encode("utf-16-le")) > 510:
            raise ValueError("Unsafe native publication target")
    if type(evidence["size"]) is not int or not 1 <= evidence["size"] < 2**63:
        raise ValueError("Invalid native publication size")
    sha256 = evidence["sha256"]
    if type(sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("Invalid native publication digest")
    return evidence


def for_attempt(history, attempt, evidence, *, job_id):
    """Append proof for a new attempt and preserve previously fenced identities."""
    if type(history) is not dict:
        raise ValueError("Invalid native publication history")
    entry = validate(evidence, attempt, job_id=job_id)
    key = str(attempt)
    if key in history:
        if history[key] != entry:
            raise ValueError("Native publication evidence cannot change within an attempt")
        return history
    if len(history) >= _MAX_ATTEMPTS:
        raise ValueError("Native publication evidence exceeds its attempt limit")
    for prior in history.values():
        if any(prior[field] != entry[field] for field in _LOGICAL_FIELDS):
            raise ValueError("Native publication cannot change target, digest or size across attempts")
    return {**history, key: entry}
