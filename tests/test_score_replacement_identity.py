"""Exact conductor replacement identity, independent of the physical planner."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from apps.archive.content_contract import ResolvedContentEdition
from apps.exports.score_replacement_services import validate


def artifacts():
    project, conductor, arrangement, position = (uuid4() for _ in range(4))
    content = ResolvedContentEdition(
        uuid4(), arrangement, None, (), score_metadata={"role": "FULL", "completeness": "FULL", "pitch": "CONCERT"}
    )
    row = {"id": str(position), "order": 1, "arrangement": str(arrangement)}
    payload = {
        "schema": 4,
        "positions": [row],
        "cells": [
            {
                "position_id": str(position),
                "participant_id": str(conductor),
                "status": "AVAILABLE",
                "content": {"pin": "exact"},
            }
        ],
    }

    def artifact(when):
        snapshot = SimpleNamespace(kind="CONDUCTOR", payload=payload, project_id=project, full_clean=lambda: None)
        return SimpleNamespace(
            run=SimpleNamespace(snapshot=snapshot),
            variant="PRINT",
            conductor_id=conductor,
            participant_id=None,
            created_at=when,
        )

    now = datetime.now(UTC)
    return artifact(now), artifact(now + timedelta(seconds=1)), content, row


def test_exact_conductor_identity_and_current_confirmation_are_required():
    original, replacement, content, row = artifacts()
    with (
        patch("apps.exports.score_replacement_services.load_content", return_value=content),
        patch("apps.exports.score_replacement_services.confirmed_content_edition", return_value=content),
    ):
        assert validate(original, replacement, 1) == row
        replacement.conductor_id = uuid4()
        with pytest.raises(ValidationError):
            validate(original, replacement, 1)


@pytest.mark.parametrize("field,value", [("role", "REDUCTION"), ("completeness", "REDUCED"), ("pitch", "TRANSPOSING")])
def test_changed_notation_identity_never_claims_insertion_compatibility(field, value):
    original, replacement, content, _ = artifacts()
    changed = ResolvedContentEdition(
        uuid4(), content.arrangement_id, None, (), score_metadata=content.score_metadata | {field: value}
    )
    with (
        patch("apps.exports.score_replacement_services.load_content", side_effect=[content, changed]),
        patch("apps.exports.score_replacement_services.confirmed_content_edition", return_value=changed),
        pytest.raises(ValidationError) as caught,
    ):
        validate(original, replacement, 1)
    assert caught.value.code == "REPLACEMENT_INCOMPATIBLE"


def test_new_unconfirmed_revision_blocks_replacement_without_changing_history():
    original, replacement, content, _ = artifacts()
    with (
        patch("apps.exports.score_replacement_services.load_content", return_value=content),
        patch(
            "apps.exports.score_replacement_services.confirmed_content_edition",
            side_effect=ValidationError("unconfirmed"),
        ),
        pytest.raises(ValidationError),
    ):
        validate(original, replacement, 1)
