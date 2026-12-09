import pytest
from django.urls import reverse

from apps.projects.services import edit
from tests.test_resolution import resolver_inputs as resolver_inputs_fixture

resolver_inputs = resolver_inputs_fixture


@pytest.mark.django_db
def test_history_marks_legacy_and_captured_revisions_and_archived_reads(resolver_inputs, client):
    from apps.projects import models as m

    actor, project, *_ = resolver_inputs
    project = m.Project.objects.create(name="Synthetic legacy history")
    m.ProjectRevision.objects.create(
        project=project, revision=project.revision, actor=actor, event="LEGACY_EVENT", data={"legacy": True}
    )
    with edit(project.pk, project.revision, actor=actor, event="CAPTURED_EVENT"):
        pass
    project.refresh_from_db()
    captured_revision = project.revision
    with edit(project.pk, project.revision, actor=actor, event="ARCHIVED") as current:
        current.status = "ARCHIVED"
        current.save()
    client.force_login(actor)
    url = reverse("project_revision_comparison", args=[project.pk])
    response = client.get(url)
    assert response.status_code == 200
    states = {row.revision: row.has_state for row in response.context["history"]}
    assert states[captured_revision] is True
    assert states[captured_revision - 1] is False
    assert "Vergleichsstand verfügbar" in response.content.decode()
    assert "Kein gespeicherter Vergleichsstand" in response.content.decode()
    assert client.get(reverse("project_output_advice", args=[project.pk])).status_code == 200
    assert client.post(url).status_code == 405
    project.refresh_from_db()
    assert project.revision == captured_revision + 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("attempt", [1, 2])
def test_checkpoint_session_guards_protect_commits_and_allow_teardown(resolver_inputs, attempt):
    from django.db import IntegrityError, connection, transaction

    from apps.projects import models as m

    actor, project, *_ = resolver_inputs
    with edit(project.pk, project.revision, actor=actor, event="GUARD_BASELINE"):
        pass
    state = m.ProjectRevisionState.objects.filter(project=project).order_by("-revision_number").first()
    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
        names = {row[0] for row in cursor.fetchall()}
    for table in ("projects_projectrevisionstate", "projects_projecttemplate"):
        assert {f"{table}_delete_guard", f"{table}_session_delete_guard", f"{table}_update_guard"} <= names
    with pytest.raises(IntegrityError), transaction.atomic():
        m.ProjectRevisionState.objects.filter(pk=state.pk).delete()
    with pytest.raises(IntegrityError), transaction.atomic():
        m.ProjectRevisionState.objects.filter(pk=state.pk).update(fingerprint="0" * 64)
    assert m.ProjectRevisionState.objects.filter(pk=state.pk).exists()


@pytest.mark.django_db
def test_comparison_is_scoped_read_only_and_requires_captured_history(resolver_inputs, client):
    actor, project, *_ = resolver_inputs
    with edit(project.pk, project.revision, actor=actor, event="COMPARISON_BASELINE"):
        pass
    project.refresh_from_db()
    before = project.revision
    with edit(project.pk, project.revision, actor=actor, event="LAYOUT_CHANGED") as current:
        current.cover_title = "Synthetic revised cover"
        current.save()
    project.refresh_from_db()
    after = project.revision
    url = reverse("project_revision_comparison", args=[project.pk])
    assert client.get(url).status_code == 302
    client.force_login(actor)
    assert client.get(url).status_code == 200
    response = client.get(url, {"before": before, "after": after})
    assert response.status_code == 200
    assert "cover_title" in response.context["difference"].changed_fields
    assert project._meta.get_field("cover_title").verbose_name in response.context["changed_settings"]
    assert client.post(url).status_code == 405
    assert client.get(url, {"before": 99999, "after": after}).status_code == 409
    project.refresh_from_db()
    assert project.revision == after


@pytest.mark.django_db
def test_comparison_displays_captured_before_and_after_recipient_names(resolver_inputs, client):
    actor, project, _, _, people, *_ = resolver_inputs
    with edit(project.pk, project.revision, actor=actor, event="COMPARISON_BASELINE"):
        pass
    project.refresh_from_db()
    before = project.revision
    old_name = people[0].display_name
    with edit(project.pk, project.revision, actor=actor, event="PARTICIPANT_CHANGED"):
        people[0].display_name = "Synthetic revised recipient"
        people[0].save()
    project.refresh_from_db()
    client.force_login(actor)
    response = client.get(
        reverse("project_revision_comparison", args=[project.pk]), {"before": before, "after": project.revision}
    )
    assert response.status_code == 200
    entry = next(item for item in response.context["changes"] if item["change"].model == "ProjectParticipant")
    detail = next(item for item in entry["details"] if item["before"] == old_name)
    assert detail["after"] == "Synthetic revised recipient"
    assert old_name.encode() in response.content and b"Synthetic revised recipient" in response.content
    assert b"data-revision-before" in response.content
