"""Explicit movement review retains exact historical artifact identities."""

from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client
from django.urls import reverse

from apps.exports import generation
from apps.exports.models import ExportStage, ScoreMovementBoundary
from apps.exports.score_movement_services import record, select
from apps.jobs.models import OperationIntent
from tests.test_conductor_publication import conductor_run as conductor_run_fixture
from tests.test_conductor_publication import context_for

conductor_run = conductor_run_fixture


@pytest.mark.django_db
def test_reviewed_movement_selection_is_exact_retained_and_not_inferred(conductor_run, client):
    run, _ = conductor_run
    context = context_for(run)
    publication = generation._plan(context, run.snapshot, run.snapshot.payload["participants"][0])
    stage = ExportStage.objects.create(
        publication=publication,
        attempt=1,
        sha256="a" * 64,
        byte_size=42,
        manifest={
            "snapshot_id": str(run.snapshot_id),
            "snapshot_sha256": run.snapshot.sha256,
            "participant_id": None,
            "conductor_id": str(publication.conductor_id),
            "kind": "CONDUCTOR",
            "page_count": 3,
        },
    )
    intent = OperationIntent.objects.create(
        job=run.job,
        key=publication.effect_key,
        attempt=1,
        payload={"publication": str(publication.pk)},
        state="APPLIED",
        result=stage.receipt,
    )
    generation.acknowledge(context, intent)
    artifact = run.artifacts.get()
    assert not artifact.score_movements.exists()
    # Byte-backed extraction has separate subprocess/worker acceptance. Here only
    # that verification call is isolated to exercise actual immutable DB records.
    with patch("apps.exports.score_movement_services.extract") as verify:
        first = record(artifact.pk, actor=run.snapshot.actor, label="I", pages=[1, 2], visually_reviewed=True)
        verify.assert_called_once_with(artifact, (0, 1))
        second = record(artifact.pk, actor=run.snapshot.actor, label="II", pages=[3], visually_reviewed=True)
        with pytest.raises(ValidationError):
            record(artifact.pk, actor=run.snapshot.actor, label="unreviewed", pages=[1], visually_reviewed=False)
    assert first.artifact_sha256 == artifact.sha256
    endpoint = reverse("record_score_movement", args=[artifact.pk])
    assert client.post(endpoint).status_code == 302
    client.force_login(run.snapshot.actor)
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(run.snapshot.actor)
    assert csrf_client.post(endpoint, {"label": "Blocked", "pages": "1"}).status_code == 403
    with patch("apps.exports.views.verified_complete", return_value=True):
        viewer = client.get(reverse("generation_preview", args=[artifact.pk]))
        assert viewer.status_code == 200
        assert len(viewer.context["reviewed_score_movements"]) == 2
        assert client.get(endpoint).status_code == 405
        with patch("apps.exports.score_movement_services.extract"):
            response = client.post(endpoint, {"label": "Reviewed alternative", "pages": "3", "visually_reviewed": "on"})
            assert response.status_code == 302
            assert client.post(endpoint, {"label": "Unreviewed", "pages": "1"}).status_code == 409
            assert client.post(endpoint, {"label": "Oversized", "pages": "1" + " " * 5001}).status_code == 400
    assert select(artifact.pk, [second.pk, first.pk]) == (0, 1, 2)
    assert select(artifact.pk, [second.pk]) == (2,)
    with pytest.raises(ValidationError, match="overlap"):
        overlap = ScoreMovementBoundary.objects.create(
            artifact=artifact,
            actor=run.snapshot.actor,
            label="overlapping alternative",
            pages=[2],
            artifact_sha256=artifact.sha256,
            visually_reviewed=True,
        )
        select(artifact.pk, [first.pk, overlap.pk])
    with pytest.raises(ValidationError):
        select(artifact.pk, [first.pk, first.pk])
    with pytest.raises(ValidationError):
        ScoreMovementBoundary.objects.create(
            artifact=artifact,
            actor=run.snapshot.actor,
            label="forged",
            pages=[1],
            artifact_sha256="b" * 64,
            visually_reviewed=True,
        )
    with (
        pytest.raises(IntegrityError, match="immutable score movement history"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute("UPDATE exports_scoremovementboundary SET label=label WHERE id=%s", [first.pk.hex])
    actor = run.snapshot.actor
    actor.is_active = False
    actor.save(update_fields=["is_active"])
    assert select(artifact.pk, [first.pk, second.pk]) == (0, 1, 2)
    with pytest.raises(ValidationError):
        record(artifact.pk, actor=actor, label="inactive new review", pages=[1], visually_reviewed=True)
