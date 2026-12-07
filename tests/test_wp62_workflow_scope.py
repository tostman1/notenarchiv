"""WP-62 bounded workflow-scope assessment: download-scope guards and read-only reopen.

Two prototype-only observations are checked against the production code:

1. Reopening conductor preparation (authenticated GET) must not mutate saved
   project/conductor choices, the shared PrintTemplate configuration, or any
   immutable generation snapshot. Production carries no persisted "layout
   draft"; the preflight report rebuilds its options from constants each time.
2. Historical page/movement selection and full physical-sheet reprint are
   separate forms/endpoints. A mixed or foreign download scope must be rejected
   before any extraction, while the valid separate forms keep working.
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.exports import views
from tests.test_resolution import resolver_inputs as project_inputs

resolver_inputs = project_inputs

MIXED = "Bitte eine einzige Auswahlart pro Download verwenden."
FOREIGN = "Physische Bl\u00e4tter verwenden Sie \u00fcber die gesonderte Blattauswahl."
SINGLE_SHEET = {
    "print_plan": {"schema": 1, "sheets": [{"placements": [{"piece": "position:1", "page": 0}]}]},
    "page_count": 1,
}


def _artifact(manifest, *, kind="CONDUCTOR", variant="READING"):
    return SimpleNamespace(
        pk=uuid4(),
        run=SimpleNamespace(snapshot=SimpleNamespace(kind=kind), job=SimpleNamespace(), snapshot_id=uuid4()),
        manifest=manifest,
        variant=variant,
        relative_path="synthetic.pdf",
        sha256="0" * 64,
        byte_size=8,
    )


def _forbid_extraction(monkeypatch):
    """Patch the view layer so any extraction attempt fails the test immediately."""
    monkeypatch.setattr(views, "verified_complete", lambda run: True)
    calls = []

    def explode(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("Conflicting or foreign scope must be rejected before extraction")

    monkeypatch.setattr(views.reprint, "extract", explode)
    return calls


# --- Reprint physical sheets: single scope only ------------------------------


@pytest.mark.django_db
def test_reprint_sheets_rejects_mixed_scope_without_extraction(client, monkeypatch):
    client.force_login(get_user_model().objects.create_user(username="synthetic-wp62-reprint"))
    artifact = _artifact(SINGLE_SHEET, variant="PRINT")
    monkeypatch.setattr(views, "get_object_or_404", lambda *a, **k: artifact)
    calls = _forbid_extraction(monkeypatch)
    url = reverse("generation_reprint_sheets", args=[artifact.pk])
    for scope in (
        {"position": ["1"], "pages": "2"},
        {"position": ["1"], "page": ["2"]},
        {"position": ["1"], "movement": ["x"]},
        {"position": ["1"], "pages": "2", "include_shared": "on"},
        {"position": ["1"], "pages": ["2", ""]},
        {"position": ["1"], "pages": ["", ""]},
    ):
        response = client.post(url, scope)
        assert response.status_code == 400
        assert MIXED in response.content.decode()
    assert calls == []


@pytest.mark.django_db
def test_reprint_sheets_keeps_valid_position_form(client, monkeypatch):
    client.force_login(get_user_model().objects.create_user(username="synthetic-wp62-reprint-ok"))
    artifact = _artifact(SINGLE_SHEET, variant="PRINT")
    monkeypatch.setattr(views, "get_object_or_404", lambda *a, **k: artifact)
    monkeypatch.setattr(views, "verified_complete", lambda run: True)
    calls = []
    monkeypatch.setattr(views.reprint, "extract", lambda artifact, pages: calls.append(pages) or b"%PDF-mock")
    url = reverse("generation_reprint_sheets", args=[artifact.pk])
    assert client.post(url, {"position": ["1"]}).status_code == 200
    assert calls == [(0,)]
    calls.clear()
    assert client.post(url, {"position": ["1"], "include_shared": "on"}).status_code == 200
    assert calls == [(0,)]


# --- Historical score excerpt: single scope only -----------------------------


def _historical_artifact():
    return _artifact({"kind": "CONDUCTOR", "page_count": 3})


@pytest.mark.django_db
def test_historical_score_excerpt_rejects_mixed_and_foreign_scope_without_extraction(client, monkeypatch):
    client.force_login(get_user_model().objects.create_user(username="synthetic-wp62-excerpt"))
    artifact = _historical_artifact()
    monkeypatch.setattr(views, "get_object_or_404", lambda *a, **k: artifact)
    calls = _forbid_extraction(monkeypatch)
    url = reverse("historical_score_excerpt", args=[artifact.pk])
    for scope in (
        {"movement": ["m1"], "pages": "2"},
        {"movement": ["m1"], "page": ["2"]},
        {"page": ["2"], "pages": "3"},
        {"movement": ["m1"], "page": ["2"], "pages": "3"},
        {"page": ["1"], "pages": ["2", ""]},
        {"pages": ["1", "2"]},
    ):
        response = client.post(url, scope)
        assert response.status_code == 400
        assert MIXED in response.content.decode()
    # Physical-sheet fields belong to the separate reprint endpoint.
    for scope in ({"position": ["1"], "pages": "2"}, {"include_shared": "on", "page": ["2"]}):
        response = client.post(url, scope)
        assert response.status_code == 400
        assert FOREIGN in response.content.decode()
    assert calls == []


@pytest.mark.django_db
def test_historical_score_excerpt_keeps_valid_separate_forms(client, monkeypatch):
    client.force_login(get_user_model().objects.create_user(username="synthetic-wp62-excerpt-ok"))
    artifact = _historical_artifact()
    monkeypatch.setattr(views, "get_object_or_404", lambda *a, **k: artifact)
    monkeypatch.setattr(views, "verified_complete", lambda run: True)
    calls = []
    monkeypatch.setattr(views.reprint, "extract", lambda artifact, pages: calls.append(pages) or b"%PDF-mock")
    url = reverse("historical_score_excerpt", args=[artifact.pk])
    assert client.post(url, {"page": ["2"]}).status_code == 200
    assert calls == [(1,)]
    calls.clear()
    assert client.post(url, {"pages": "1 3"}).status_code == 200
    assert calls == [(0, 2)]
    calls.clear()
    from apps.exports import score_movement_services

    monkeypatch.setattr(score_movement_services, "select", lambda artifact_id, ids: (0,))
    assert client.post(url, {"movement": ["m1"]}).status_code == 200
    assert calls == [(0,)]


# --- Reopening conductor preparation is read-only ----------------------------


def _conductor_state(conductor):
    return (
        conductor.display_name,
        conductor.score_role,
        conductor.active,
        str(conductor.member_id),
        str(conductor.guest_id),
    )


@pytest.mark.django_db
def test_reopening_conductor_preparation_mutates_nothing(client, resolver_inputs):
    actor, project, arrangement, _, _, _positions, *_ = resolver_inputs
    from apps.exports.conductor_export_services import authorize, report, token
    from apps.exports.models import GenerationSnapshot
    from apps.printing.models import PrintTemplate
    from apps.projects.conductor_services import add_conductor, choose_score
    from apps.projects.models import ConductorScoreChoice, ProjectRevision

    conductor = add_conductor(project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic")
    project.refresh_from_db()
    choose_score(conductor.pk, arrangement.pk, actor=actor, expected_revision=project.revision, score_role="FULL")
    from core.pdf.template_settings import DEFAULTS

    PrintTemplate.objects.create(name="Synthetic saved layout", configuration=dict(DEFAULTS))
    preparation = report(project.pk, conductor.pk)
    acknowledge = [
        f"{cell['position_id']}:{cell['participant_id']}"
        for cell in preparation["cells"]
        if cell["status"] == "MISSING"
    ]
    authorize(project.pk, conductor.pk, token(preparation, actor), actor=actor, acknowledgements=acknowledge)

    def choices():
        return sorted(
            (
                str(c.pk),
                str(c.arrangement_id),
                str(c.position_id) if c.position_id else "",
                c.score_role,
                str(c.edition_id) if c.edition_id else "",
                c.needs_revalidation,
                c.active,
            )
            for c in ConductorScoreChoice.objects.all()
        )

    def snapshots():
        return sorted(str(s.sha256) for s in GenerationSnapshot.objects.all())

    def templates():
        return sorted((str(t.name_key), t.revision, str(t.configuration)) for t in PrintTemplate.objects.all())

    def state():
        project.refresh_from_db()
        arrangement.refresh_from_db()
        conductor.refresh_from_db()
        return {
            "project_revision": project.revision,
            "history": ProjectRevision.objects.filter(project=project).count(),
            "conductor": _conductor_state(conductor),
            "choices": choices(),
            "snapshots": snapshots(),
            "templates": templates(),
            "arrangement_revision": arrangement.revision,
        }

    before = state()
    assert before["choices"] and before["snapshots"] and before["templates"]
    expected_options = report(project.pk, conductor.pk)["options"]
    url = reverse("project_scores", args=[project.pk])
    assert client.get(url).status_code == 302  # anonymous is redirected to login
    client.force_login(actor)
    first = client.get(url, {"conductor": str(conductor.pk)})
    second = client.get(url, {"conductor": str(conductor.pk)})
    assert first.status_code == 200 and second.status_code == 200
    # Production rebuilds options from constants: no saved layout draft exists.
    assert first.context["payload"]["options"] == expected_options
    assert first.context["payload"]["options"] == second.context["payload"]["options"]

    assert state() == before
