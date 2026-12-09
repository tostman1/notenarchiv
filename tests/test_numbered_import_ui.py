"""Synthetic German two-stage UI, authentication, CSRF and explicit choices."""

from uuid import uuid4

import pytest
from django.test import Client
from django.urls import reverse

from apps.archive.models import ArchiveFile
from apps.projects import models as m
from apps.projects.numbered_import_forms import DecisionForm
from core.numbered_folders import plan_numbered_folders
from tests.test_numbered_import import _copy, _entry, _folder
from tests.test_numbered_import_decisions_service import decide
from tests.test_numbered_import_snapshots import capture, context  # noqa: F401

pytestmark = pytest.mark.django_db


def url(name, ctx, **kwargs):
    return reverse(name, kwargs={"project_id": ctx[1].pk, **kwargs})


def test_german_capture_decide_confirm_separate_and_csrf(context):  # noqa: F811
    client = Client(enforce_csrf_checks=True)
    endpoint = url("project_numbered_import", context)
    assert client.get(endpoint).status_code == 302
    client.force_login(context[0])
    response = client.get(endpoint)
    assert response.status_code == 200
    assert "Nummerierte Stimmenordner" in response.content.decode()
    assert reverse("archive_index") in response.content.decode()
    assert client.post(endpoint, {"scan": context[2].pk, "expected_revision": 1}).status_code == 403
    csrf = response.context["csrf_token"]
    response = client.post(endpoint, {"scan": context[2].pk, "expected_revision": 1, "csrfmiddlewaretoken": csrf})
    assert response.status_code == 302
    proposal = m.NumberedImportProposal.objects.get()
    assert not m.ProjectPosition.objects.exists()
    endpoint = url("project_numbered_decisions", context, proposal_id=proposal.pk)
    response = client.get(endpoint)
    assert response.status_code == 200
    assert context[3].relative_path in response.content.decode()
    assert "Keine musikalische Vollständigkeit" in response.content.decode()
    assert client.post(endpoint, {"choices_text": "1=RESERVE"}).status_code == 403
    response = client.post(
        endpoint,
        {
            "expected_revision": 1,
            "mode": "PRESERVE",
            "choices_text": "1=RESERVE",
            "csrfmiddlewaretoken": csrf,
        },
    )
    assert response.status_code == 302
    decision = m.NumberedImportDecision.objects.get()
    assert not m.ProjectPosition.objects.exists()
    assert not m.ProjectRevision.objects.exists()
    endpoint = url("project_numbered_confirm", context, decision_id=decision.pk)
    response = client.get(endpoint)
    assert "Gemeinsame Reserve" in response.content.decode()
    form = response.context["form"]
    data = {**form.initial, "acknowledge": "on", "csrfmiddlewaretoken": csrf}
    assert client.post(endpoint, {**data, "csrfmiddlewaretoken": ""}).status_code == 403
    assert client.post(endpoint, {**data, "acknowledge": ""}).status_code == 400
    archive_before = list(ArchiveFile.objects.values_list("pk", "review_state", "revision"))
    assert client.post(endpoint, data).status_code == 302
    assert client.post(endpoint, data).status_code == 302
    response = client.get(endpoint)
    assert "bereits genau einmal" in response.content.decode()
    assert m.ProjectPosition.objects.count() == 1
    assert m.ProjectRevision.objects.count() == 1
    assert m.NumberedImportReceipt.objects.count() == 1
    assert list(ArchiveFile.objects.values_list("pk", "review_state", "revision")) == archive_before


def test_confirmed_decision_displays_frozen_arrangement_identity(context, client):  # noqa: F811
    from apps.catalog.models import Arrangement, Work

    client.force_login(context[0])
    work = Work.objects.create(title="Synthetic captured title")
    arrangement = Arrangement.objects.create(work=work, edition="Synthetic edition")
    proposal = capture(context)
    decision = decide(context, proposal, decisions={1: str(arrangement.pk)})
    endpoint = url("project_numbered_confirm", context, decision_id=decision.pk)
    response = client.get(endpoint)
    assert client.post(endpoint, {**response.context["form"].initial, "acknowledge": "on"}).status_code == 302
    Work.objects.filter(pk=work.pk).update(title="Synthetic renamed title")
    content = client.get(endpoint).content.decode()
    assert "Synthetic captured title" in content
    assert "Synthetic edition" in content
    assert "Synthetic renamed title" not in content


def test_full_conflicts_exclusions_and_gaps_require_explicit_acknowledgement(context, client):  # noqa: F811
    client.force_login(context[0])
    folder = _folder("default", "Stimmen/Other")
    _copy("default", context[2], folder, "Stimmen/Other/01_Conflicting.pdf")
    _copy("default", context[2], folder, "Stimmen/Other/03_Third.pdf")
    rejected = _entry("default", context[2], folder, "Stimmen/Other/readme.txt", state="SKIPPED")
    proposal = capture(context)
    endpoint = url("project_numbered_decisions", context, proposal_id=proposal.pk)
    response = client.get(endpoint)
    content = response.content.decode()
    assert "Conflicting" in content and "readme.txt" in content
    assert str(rejected.pk) in content and "Konflikt" in content
    data = {"expected_revision": 1, "mode": "PRESERVE", "choices_text": "1=RESERVE\n2=RESERVE\n3=RESERVE"}
    assert client.post(endpoint, data).status_code == 400
    data.update(conflicts_text="1", excluded_text=str(rejected.pk))
    assert client.post(endpoint, {**data, "choices_text": "1=RESERVE\n3=RESERVE"}).status_code == 400
    assert (
        client.post(endpoint, {**data, "mode": "RENUMBER", "choices_text": "1=RESERVE\n3=RESERVE"}).status_code == 400
    )
    assert (
        client.post(
            endpoint, {**data, "mode": "RENUMBER", "renumber_ack": "on", "choices_text": "1=RESERVE\n3=RESERVE"}
        ).status_code
        == 302
    )
    assert not m.ProjectPosition.objects.exists()


def test_stale_and_cross_project_inputs_fail_closed(context, client):  # noqa: F811
    client.force_login(context[0])
    proposal = capture(context)
    decision = decide(context, proposal)
    other = m.Project.objects.create(name="Other synthetic project")
    assert (
        client.get(
            reverse("project_numbered_decisions", kwargs={"project_id": other.pk, "proposal_id": proposal.pk})
        ).status_code
        == 404
    )
    assert (
        client.get(
            reverse("project_numbered_confirm", kwargs={"project_id": other.pk, "decision_id": decision.pk})
        ).status_code
        == 404
    )
    m.Project.objects.filter(pk=context[1].pk).update(revision=2)
    assert client.get(url("project_numbered_decisions", context, proposal_id=proposal.pk)).status_code == 409
    response = client.post(
        url("project_numbered_confirm", context, decision_id=decision.pk),
        {
            "expected_revision": 1,
            "token": uuid4(),
            "decision_digest": decision.digest,
            "acknowledge": "on",
        },
    )
    assert response.status_code == 400  # source/project revalidation fails before edit
    assert "Bitte neu prüfen" in response.content.decode()
    assert not m.ProjectPosition.objects.exists()


def test_completed_scan_selection_and_project_link(context, client):  # noqa: F811
    client.force_login(context[0])
    detail = client.get(url("project_detail", context))
    assert url("project_numbered_import", context) in detail.content.decode()
    context[2].completed = False
    context[2].save()
    response = client.get(url("project_numbered_import", context))
    assert str(context[2].pk) not in response.content.decode()
    assert (
        client.post(
            url("project_numbered_import", context), {"expected_revision": 1, "scan": context[2].pk}
        ).status_code
        == 400
    )
    assert not m.NumberedImportProposal.objects.exists()


@pytest.mark.parametrize(
    "choice", ["1=RESERVE\n1=RESERVE", "1=wrong", "1001=RESERVE", "True=RESERVE", "1=", "1=RESERVE=extra"]
)
def test_bounded_choice_parser_fails_closed(choice):
    form = DecisionForm(
        {"expected_revision": 1, "mode": "PRESERVE", "choices_text": choice},
        planner=plan_numbered_folders(["Part/01_Title.pdf"]),
        excluded=[],
    )
    assert not form.is_valid()


def test_maximum_dense_ui_stays_under_django_field_limit():
    # Textareas keep the request's field count fixed, not 2+ per position.
    form = DecisionForm(
        {
            "expected_revision": 1,
            "mode": "PRESERVE",
            "choices_text": "\n".join(f"{number}=RESERVE" for number in range(1, 1001)),
        },
        planner=plan_numbered_folders(["Part/1000_Title.pdf"]),
        excluded=[],
    )
    assert form.is_valid(), form.errors
    assert len(form.cleaned_data["decisions"]) == 1000
    assert len(form.fields) < 10


def test_arrangement_lookup_shows_full_identity_without_list_actions(context, client):  # noqa: F811
    from apps.catalog.models import Arrangement, Work

    arrangement = Arrangement.objects.create(work=Work.objects.create(title="Synthetic lookup"), edition="Test")
    client.force_login(context[0])
    response = client.get(url("project_library_selection", context), {"import_lookup": "1"})
    assert response.status_code == 200
    content = response.content.decode()
    assert str(arrangement.pk) in content
    assert "Arrangement-ID für die ausdrückliche Importentscheidung" in content
    assert "Arrangement hinzufügen" not in content
    assert not m.ProjectPosition.objects.exists()
