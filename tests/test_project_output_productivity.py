"""Advisory output comparison retains historical artifacts without regeneration."""

from unittest.mock import patch

import pytest

from apps.exports import generation
from apps.exports.models import ExportCompletion
from apps.projects.output_productivity import output_advice, recorded_sheet_count
from apps.projects.preflight_services import fingerprint
from tests.test_conductor_publication import conductor_run, context_for, record_stage

conductor_fixture = conductor_run


@pytest.mark.parametrize(
    "manifest,variant,expected",
    [
        ({"print_plan": {"schema": 1, "sheets": [{}, {}]}}, "PRINT", 2),
        ({"print_plan": {"schema": 2, "sheets": [{"sheet_number": 7}, {"sheet_number": 7}]}}, "PRINT", 1),
        ({"print_plan": {"schema": 2, "sheets": [{"sheet_number": True}]}}, "PRINT", None),
        ({"print_plan": {"schema": 2, "sheets": [{}]}}, "PRINT", None),
        ({"print_plan": {"schema": 1, "sheets": [{}]}}, "READING", None),
        ({"print_plan": {"schema": 1, "sheets": []}}, "PRINT", None),
        ({"print_plan": []}, "PRINT", None),
    ],
)
def test_volume_uses_only_recorded_physical_sheet_identities(manifest, variant, expected):
    assert recorded_sheet_count(manifest, variant) == expected


@pytest.mark.django_db
def test_advice_preserves_completed_conductor_output(conductor_fixture, client):
    from django.urls import reverse

    from apps.jobs.models import OperationIntent

    run, conductor = conductor_fixture
    context = context_for(run)
    publication = generation._plan(context, run.snapshot, run.snapshot.payload["participants"][0])
    stage = record_stage(publication)
    intent = OperationIntent.objects.create(
        job=run.job,
        key=generation.effect_key(publication),
        attempt=1,
        payload={"publication": str(publication.pk)},
        result=stage.receipt,
        state="APPLIED",
    )
    generation.acknowledge(context, intent)
    inventory = generation.inventory(run)
    ExportCompletion.objects.create(run=run, inventory=inventory, sha256=fingerprint(inventory))
    artifact = run.artifacts.get()
    before = (artifact.sha256, artifact.manifest, run.snapshot.sha256, run.job_id)
    with patch("apps.projects.output_productivity.stale_reasons", return_value=["CONDUCTOR_SELECTION_CHANGED"]):
        advice = output_advice(conductor.project_id)
    assert len(advice) == 1
    assert advice[0]["conductor_id"] == str(conductor.pk)
    assert advice[0]["participant_id"] is None
    assert advice[0]["recommendation"] == "REVIEW_CURRENT_PREFLIGHT"
    assert advice[0]["physical_sheets"] is None
    artifact.refresh_from_db()
    assert before == (artifact.sha256, artifact.manifest, run.snapshot.sha256, run.job_id)
    assert output_advice("00000000-0000-0000-0000-000000000000") == []
    url = reverse("project_output_advice", args=[conductor.project_id])
    assert client.get(url).status_code == 302
    client.force_login(run.snapshot.actor)
    response = client.get(url)
    assert response.status_code == 200
    assert str(artifact.pk) in response.content.decode()
    assert client.post(url).status_code == 405
