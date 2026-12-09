import pytest
from django.urls import reverse

from apps.projects.services import edit
from tests.test_resolution import resolver_inputs as resolver_inputs_fixture

resolver_inputs = resolver_inputs_fixture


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
    assert client.post(url).status_code == 405
    assert client.get(url, {"before": 99999, "after": after}).status_code == 409
    project.refresh_from_db()
    assert project.revision == after
