"""Workspace shortcuts reflect real information and authorized destinations."""

import pytest
from django.urls import reverse

from apps.archive import models as m


@pytest.mark.django_db
@pytest.mark.parametrize("test_distribution", [False, True])
def test_honest_integrated_availability(client, django_user_model, settings, test_distribution):
    settings.TEST_DISTRIBUTION = test_distribution
    client.force_login(django_user_model.objects.create_user("synthetic-capability-reviewer"))
    body = client.get("/").content.decode()
    assert ("Testversion – ausschließlich für Testdaten" in body) is test_distribution
    assert "Keine laufende oder wartende Verarbeitung." in body
    assert reverse("archive_index") in body
    assert "Verfügbarkeit in dieser Version" not in body
    setup = client.get(reverse("workspace_settings")).content.decode()
    assert reverse("print_template_list") in setup
    assert reverse("archive_enhancement_list") in setup
    assert "Die direkte Druckerauswahl ist zurückgestellt." in setup
    assert reverse("debug_logs") not in setup


def test_review_filter_preserves_scope_between_dashboard_and_detail(archive, client, django_user_model):
    _, _, file, _ = archive
    client.force_login(django_user_model.objects.create_user("synthetic-queue-reviewer"))
    m.ArchiveFile.objects.filter(pk=file.pk).update(candidate_state="UNKNOWN")
    response = client.get(reverse("home"))
    assert response.context["review"] == {"open": 1, "uncertain": 1}
    queue = reverse("archive_review_queue")
    detail = reverse("archive_review_detail", args=[file.pk])
    assert (
        f"{detail}?recognition=uncertain&amp;page=1" in client.get(queue, {"recognition": "uncertain"}).content.decode()
    )
    assert (
        f"{queue}?recognition=uncertain&amp;page=1"
        in client.get(detail, {"recognition": "uncertain", "page": "1"}).content.decode()
    )
    assert not list(client.get(queue, {"recognition": "proposed"}).context["page"])
