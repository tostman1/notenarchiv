"""Volume estimates do not equate logical music with physical imposed sheets."""

import pytest
from django.core.exceptions import ValidationError

from apps.projects.export_productivity import _ids, logical_volume
from tests.test_resolution import resolver_inputs as resolver_fixture

resolver_inputs = resolver_fixture


def test_ordered_content_occurrences_not_whole_source_page_count():
    payload = {
        "cells": [
            {"status": "AVAILABLE", "content": {"inputs": [{"source_page": 7}, {"source_page": 7}]}},
            {"status": "AVAILABLE", "file_id": "legacy"},
            {"status": "MISSING"},
            {"status": "AMBIGUOUS"},
            {"status": "RESERVE"},
        ],
        "documents": {"legacy": {"pages": [{}, {}, {}]}},
    }
    result = logical_volume(payload)
    assert result["logical_music_pages"] == 5
    assert result["missing_music_units"] == 1
    assert result["blocked_music_units"] == 1
    assert result["physical_sheets"] is None
    assert not result["exact"]
    assert not result["includes_cover_contents_placeholders"]


def test_uninspected_music_is_unknown_not_zero_page_claim():
    result = logical_volume({"cells": [{"status": "SUBSTITUTED", "file_id": "absent"}]})
    assert result["logical_music_pages"] == 0
    assert result["unknown_music_units"] == 1
    assert not result["exact"]


def test_recipient_ids_are_bounded_and_unique():
    from uuid import uuid4

    value = uuid4()
    assert _ids([value]) == (value,)
    with pytest.raises(ValidationError):
        _ids([value, value])
    with pytest.raises(ValidationError):
        _ids([uuid4() for _ in range(101)])
    with pytest.raises(ValidationError):
        _ids(["invalid"])


@pytest.mark.django_db
def test_group_keeps_complete_list_and_separate_conductor_missing_state(resolver_inputs):
    from apps.exports.models import GenerationRun
    from apps.projects.conductor_services import add_conductor
    from apps.projects.export_productivity import prepare_group

    actor, project, _, _, people, positions, *_ = resolver_inputs
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic grouped conductor"
    )
    project.refresh_from_db()
    revision = project.revision
    before = list(project.positions.values_list("pk", "order", "arrangement_id"))
    result = prepare_group(project.pk, participant_ids=[people[0].pk], conductor_ids=[conductor.pk])
    assert len(result["recipients"]) == 2
    assert {row["kind"] for row in result["recipients"]} == {"PARTICIPANT", "CONDUCTOR"}
    assert all(row["volume"]["missing_music_units"] == 2 for row in result["recipients"])
    assert all(row["volume"]["physical_sheets"] is None for row in result["recipients"])
    assert len(positions) == 3 and list(project.positions.values_list("pk", "order", "arrangement_id")) == before
    project.refresh_from_db()
    assert project.revision == revision and not GenerationRun.objects.exists()
    with pytest.raises(ValidationError):
        prepare_group(project.pk, participant_ids=[conductor.pk])


@pytest.mark.django_db
def test_group_interface_requires_auth_and_csrf_and_keeps_recipient_scope(resolver_inputs, client):
    from django.test import Client
    from django.urls import reverse

    actor, project, _, _, people, *_ = resolver_inputs
    url = reverse("project_group_preparation", args=[project.pk])
    assert client.get(url).status_code == 302
    client.force_login(actor)
    assert client.get(url).status_code == 200
    response = client.post(url, {"participants": [str(people[0].pk)]})
    assert response.status_code == 200
    assert len(response.context["preparation"]["recipients"]) == 1
    assert "participants=" in response.content.decode()
    assert client.post(url, {"participants": [str(project.pk)]}).status_code == 400
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(actor)
    assert secure.post(url, {"participants": [str(people[0].pk)]}).status_code == 403


@pytest.mark.django_db
def test_saved_instrument_group_deduplicates_and_hands_off_complete_recipient_scope(resolver_inputs, client):
    from urllib.parse import parse_qs, urlsplit

    from django.urls import reverse

    actor, project, _, _, people, *_ = resolver_inputs
    client.force_login(actor)
    instrument = people[0].default_part.instrument_id
    expected = set(
        project.participants.filter(active=True, default_part__instrument_id=instrument).values_list("pk", flat=True)
    )
    revision = project.revision
    response = client.post(
        reverse("project_group_preparation", args=[project.pk]),
        {"instruments": [str(instrument)], "participants": [str(people[0].pk)]},
    )
    assert response.status_code == 200
    recipients = response.context["preparation"]["recipients"]
    assert {row["recipient"]["id"] for row in recipients} == {str(key) for key in expected}
    assert len(recipients) == len(expected)
    assert b"data-group-preflight" in response.content and b"data-group-history" in response.content
    preflight = response.context["preflight_url"]
    history = response.context["history_url"]
    assert set(parse_qs(urlsplit(preflight).query)["participants"]) == {str(key) for key in expected}
    assert client.get(preflight).status_code == 200
    result = client.get(history)
    assert result.status_code == 200
    assert set(result.context["values"]["participants"]) == expected
    project.refresh_from_db()
    assert project.revision == revision


@pytest.mark.django_db
def test_group_history_rejects_invalid_duplicate_and_foreign_scope(resolver_inputs, client):
    from uuid import uuid4

    from django.urls import reverse

    actor, project, _, _, people, *_ = resolver_inputs
    client.force_login(actor)
    url = reverse("export_library")
    for params in (
        {"participants": [str(people[0].pk)]},
        {"project": "", "participants": [str(people[0].pk)]},
        {"project": str(project.pk), "participants": ["invalid"]},
        {"project": str(project.pk), "participants": [str(uuid4())]},
        {"project": str(project.pk), "participants": [str(people[0].pk)] * 2},
        {"project": str(project.pk), "participants": [str(people[0].pk)], "participant": str(people[0].pk)},
    ):
        assert client.get(url, params).status_code == 404


@pytest.mark.django_db
def test_ensemble_role_selects_saved_project_membership_only(resolver_inputs, client):
    from django.urls import reverse

    from apps.projects.models import ProjectParticipant, ProjectRole

    actor, project, _, _, people, *_ = resolver_inputs
    role = ProjectRole.objects.create(project=project, code="synthetic-group", label="Synthetic section")
    ProjectParticipant.objects.filter(pk=people[0].pk).update(role=role)
    client.force_login(actor)
    response = client.post(reverse("project_group_preparation", args=[project.pk]), {"roles": [str(role.pk)]})
    assert response.status_code == 200
    assert [row["recipient"]["id"] for row in response.context["preparation"]["recipients"]] == [str(people[0].pk)]


@pytest.mark.django_db
def test_group_history_limits_real_artifacts_and_retains_historic_outputs(resolver_inputs, settings, tmp_path, client):
    from django.urls import reverse

    from tests.test_export_library import synthetic_outputs

    run, artifacts = synthetic_outputs(resolver_inputs, settings, tmp_path)
    actor, project, _, _, people, *_ = resolver_inputs
    before = [(artifact.pk, artifact.sha256, artifact.manifest) for artifact in artifacts]
    client.force_login(actor)
    response = client.get(
        reverse("export_library"), {"project": str(project.pk), "participants": [str(people[1].pk)], "kind": "FULL"}
    )
    assert response.status_code == 200
    assert [artifact.participant_id for artifact in response.context["page"]] == [people[1].pk]
    assert [item.pk for item in response.context["runs"]] == [run.pk]
    assert [(artifact.pk, artifact.sha256, artifact.manifest) for artifact in run.artifacts.order_by("pk")] == sorted(
        before, key=lambda item: item[0]
    )
