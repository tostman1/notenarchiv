import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.accounts.models import WorkspacePreference


@pytest.mark.django_db
def test_experience_is_an_authenticated_csrf_protected_preference(client):
    user = get_user_model().objects.create_user("workspace-user")
    other = get_user_model().objects.create_user("other-workspace")
    endpoint = reverse("workspace_experience")
    assert client.post(endpoint, {"experience": "expert"}).status_code == 302
    guarded = Client(enforce_csrf_checks=True)
    guarded.force_login(user)
    assert guarded.get(endpoint).status_code == 405
    assert guarded.post(endpoint, {"experience": "expert"}).status_code == 403
    page = guarded.get(reverse("project_create"))
    assert page.context["workspace_experience"] == "standard"
    csrf = guarded.cookies["notenarchiv_csrftoken"].value
    assert guarded.post(endpoint, {"experience": "unknown"}, HTTP_X_CSRFTOKEN=csrf).status_code == 400
    result = guarded.post(endpoint, {"experience": "expert"}, HTTP_X_CSRFTOKEN=csrf, HTTP_ACCEPT="application/json")
    assert result.status_code == 204
    assert WorkspacePreference.objects.get(user=user).experience == "expert"
    client.force_login(other)
    assert client.get(reverse("home")).context["workspace_experience"] == "standard"
    client.force_login(user)
    assert client.get(reverse("home")).context["workspace_experience"] == "expert"


@pytest.mark.django_db
def test_no_script_switch_retains_internal_route_and_rejects_external_target(client):
    client.force_login(get_user_model().objects.create_user("workspace-no-script"))
    endpoint = reverse("workspace_experience")
    destination = reverse("archive_library") + "?q=Probe&page=2"
    response = client.post(endpoint, {"experience": "guided", "next": destination})
    assert response["Location"] == destination
    response = client.post(endpoint, {"experience": "standard", "next": "//example.invalid/"})
    assert response["Location"] == reverse("home")
