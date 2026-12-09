"""Synthetic watched-inbox UI: bounded history, policy fencing and security."""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import IntegrityError, connection
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.archive import inbox, inbox_presentation, inbox_views, ocr_runtime
from apps.archive import models as m
from apps.archive.indexing import queue_index
from apps.jobs.models import Job


@pytest.fixture
def inbox_client(db, client, django_user_model, monkeypatch):
    client.force_login(django_user_model.objects.create_user("synthetic-inbox-ui"))
    monkeypatch.setattr(ocr_runtime, "problem", lambda: None)
    return client


def policy(**changes):
    return {"stability_seconds": "30", "stable_observations": "3", **changes}


def edit_url(watch):
    return reverse("archive_inbox_update", args=[watch.pk])


def token(client, watch):
    return client.get(edit_url(watch)).context["form"]["policy_token"].value()


@pytest.mark.django_db
def test_routes_auth_methods_and_csrf(client, django_user_model):
    watch = m.InboxWatch.objects.create(relative_path="Synthetic")
    routes = [
        reverse("archive_inbox"),
        reverse("archive_inbox_create"),
        edit_url(watch),
        reverse("archive_inbox_history", args=[watch.pk]),
    ]
    for url in routes:
        assert client.get(url).status_code == 302
        assert client.post(url).status_code == 302
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(django_user_model.objects.create_user("synthetic-inbox-csrf"))
    for url in routes:
        assert strict.put(url).status_code == 403  # CSRF middleware remains active.
    assert strict.post(routes[1], policy(relative_path="Other")).status_code == 403
    assert strict.post(routes[2], policy()).status_code == 403
    strict.get(routes[1])
    csrf = strict.cookies["notenarchiv_csrftoken"].value
    assert strict.post(routes[0], {"csrfmiddlewaretoken": csrf}).status_code == 405
    assert strict.post(routes[3], {"csrfmiddlewaretoken": csrf}).status_code == 405
    assert strict.put(routes[1], HTTP_X_CSRFTOKEN=csrf).status_code == 405
    assert strict.put(routes[2], HTTP_X_CSRFTOKEN=csrf).status_code == 405
    assert strict.post(routes[1], policy(relative_path="Other", csrfmiddlewaretoken=csrf)).status_code == 302
    signed = token(strict, watch)
    assert strict.post(routes[2], policy(policy_token=signed, csrfmiddlewaretoken=csrf)).status_code == 302


def test_create_defaults_root_safe_paths_duplicates_and_no_job(inbox_client):
    url = reverse("archive_inbox_create")
    form = inbox_client.get(url).context["form"]
    assert form["enabled"].value() is False and form["request_ocr"].value() is False
    for path in ("../raw", "/absolute", "a\\b", "C:/raw", "a//b", "a/./b", "a/../b", "a/", "a\x00b"):
        response = inbox_client.post(url, policy(relative_path=path))
        assert response.status_code == 400 and "relative_path" in response.context["form"].errors
    assert inbox_client.post(url, policy(relative_path="")).status_code == 302
    root = m.InboxWatch.objects.get(relative_path="")
    assert not root.enabled
    assert inbox_client.post(url, policy(relative_path="")).status_code == 400
    assert inbox_client.post(url, policy(relative_path="Synthetic", enabled="on")).status_code == 302
    assert m.InboxWatch.objects.get(relative_path="Synthetic").enabled
    assert not Job.objects.exists()


@pytest.mark.parametrize(
    "values,field",
    [
        ({"stability_seconds": "0"}, "stability_seconds"),
        ({"stability_seconds": "2592001"}, "stability_seconds"),
        ({"stable_observations": "1"}, "stable_observations"),
        ({"stable_observations": "10001"}, "stable_observations"),
        ({"stable_observations": "not-a-number"}, "stable_observations"),
    ],
)
def test_policy_bounds_on_create_and_update(inbox_client, values, field):
    watch = m.InboxWatch.objects.create(relative_path="Synthetic")
    signed = token(inbox_client, watch)
    for url in (reverse("archive_inbox_create"), edit_url(watch)):
        response = inbox_client.post(url, policy(relative_path="Other", policy_token=signed, **values))
        assert response.status_code == 400 and field in response.context["form"].errors
    watch.refresh_from_db()
    assert watch.stability_seconds == 30 and watch.stable_observations == 3


def test_ocr_unavailable_rejected_then_local_opt_in(inbox_client, monkeypatch):
    watch = m.InboxWatch.objects.create(relative_path="Synthetic")
    signed = token(inbox_client, watch)
    monkeypatch.setattr(ocr_runtime, "problem", lambda: "OCR_PLATFORM_UNSUPPORTED")
    for url in (reverse("archive_inbox_create"), edit_url(watch)):
        response = inbox_client.post(url, policy(relative_path="Other", request_ocr="on", policy_token=signed))
        assert response.status_code == 400 and "request_ocr" in response.context["form"].errors
        assert "OCR_PLATFORM_UNSUPPORTED" not in response.content.decode()
    monkeypatch.setattr(ocr_runtime, "problem", lambda: None)
    assert inbox_client.post(edit_url(watch), policy(request_ocr="on", policy_token=signed)).status_code == 302
    watch.refresh_from_db()
    assert watch.request_ocr and not Job.objects.exists()
    assert "Kein OCR-Archivbatch" in inbox_client.get(edit_url(watch)).content.decode()


def test_enabled_limit_serialized_on_create_and_update(inbox_client):
    for number in range(32):
        m.InboxWatch.objects.create(relative_path=f"Synthetic-{number}", enabled=True)
    disabled = m.InboxWatch.objects.create(relative_path="Disabled")
    signed = token(inbox_client, disabled)
    for url in (reverse("archive_inbox_create"), edit_url(disabled)):
        response = inbox_client.post(url, policy(relative_path="Other", enabled="on", policy_token=signed))
        assert response.status_code == 400 and "Höchstens 32" in response.content.decode()
    assert m.InboxWatch.objects.filter(enabled=True).count() == 32
    assert inbox_client.post(reverse("archive_inbox_create"), policy(relative_path="Other")).status_code == 302


def test_create_integrity_race_recovers_transaction(inbox_client, monkeypatch):
    original = m.InboxWatch.save

    def collision(watch, *args, **kwargs):
        assert connection.in_atomic_block
        assert m.SourceFolder.objects.get(relative_path="").revision > 1
        original(watch, *args, **kwargs)
        raise IntegrityError("Synthetic unique collision; not for display")

    monkeypatch.setattr(m.InboxWatch, "save", collision)
    response = inbox_client.post(reverse("archive_inbox_create"), policy(relative_path="Race"))
    assert response.status_code == 400 and "relative_path" in response.context["form"].errors
    assert "Synthetic unique collision" not in response.content.decode()
    assert not m.InboxWatch.objects.exists()  # Failed create was rolled back, DB remains usable.


def test_policy_token_signed_bound_to_watch_stale_409_no_lost_changes(inbox_client):
    first = m.InboxWatch.objects.create(relative_path="Synthetic")
    second = m.InboxWatch.objects.create(relative_path="Other")
    signed = token(inbox_client, first)
    assert inbox_presentation.verify_policy_token(first, signed)
    for invalid in ("", "invented", signed + "tampered", token(inbox_client, second)):
        assert inbox_client.post(edit_url(first), policy(enabled="on", policy_token=invalid)).status_code == 409
        first.refresh_from_db()
        assert not first.enabled
    assert (
        inbox_client.post(
            edit_url(first), policy(enabled="on", stability_seconds="40", policy_token=signed)
        ).status_code
        == 302
    )
    response = inbox_client.post(edit_url(first), policy(stability_seconds="50", policy_token=signed))
    assert response.status_code == 409
    first.refresh_from_db()
    assert first.enabled and first.stability_seconds == 40
    assert response.context["form"]["stability_seconds"].value() == 40
    refreshed = response.context["form"]["policy_token"].value()
    assert inbox_client.post(edit_url(first), policy(stability_seconds="50", policy_token=refreshed)).status_code == 302


def test_worker_tick_does_not_stale_token_or_lose_bookkeeping(inbox_client, settings, tmp_path):
    root = tmp_path / "raw"
    root.mkdir()
    folder = root / "Synthetic"
    folder.mkdir()
    (folder / "one.pdf").write_bytes(b"synthetic source")
    settings.SOURCE_DIR = root
    settings.INBOX_ENABLED = True
    watch = m.InboxWatch.objects.create(relative_path="Synthetic", enabled=True)
    signed = token(inbox_client, watch)
    observer = inbox.Observer()
    try:
        observer.tick(now=timezone.now())
    finally:
        observer.close()
    watch.refresh_from_db()
    assert watch.last_scanned_at is not None and m.InboxObservation.objects.count() == 1
    bookkeeping = (watch.last_scanned_at, watch.cycle, watch.traversal)
    assert inbox_presentation.verify_policy_token(watch, signed)
    assert (
        inbox_client.post(
            edit_url(watch), policy(stability_seconds="45", policy_token=signed, relative_path="Moved")
        ).status_code
        == 302
    )
    watch.refresh_from_db()
    assert (watch.last_scanned_at, watch.cycle, watch.traversal) == bookkeeping
    assert watch.relative_path == "Synthetic" and watch.stability_seconds == 45 and not watch.enabled
    assert not Job.objects.exists()


def test_update_rereads_after_lock_and_preserves_interleaved_worker_change(inbox_client, monkeypatch):
    watch = m.InboxWatch.objects.create(relative_path="Synthetic")
    signed = token(inbox_client, watch)
    original = inbox_views._lock_policy
    now = timezone.now()

    def interleaved():
        original()
        m.InboxWatch.objects.filter(pk=watch.pk).update(last_scanned_at=now, cycle=9)

    monkeypatch.setattr(inbox_views, "_lock_policy", interleaved)
    assert inbox_client.post(edit_url(watch), policy(policy_token=signed)).status_code == 302
    watch.refresh_from_db()
    assert watch.last_scanned_at == now and watch.cycle == 9


def test_user_change_between_initial_read_and_lock_conflicts(inbox_client, monkeypatch):
    watch = m.InboxWatch.objects.create(relative_path="Synthetic")
    signed = token(inbox_client, watch)
    original = inbox_views._lock_policy

    def interleaved():
        original()
        m.InboxWatch.objects.filter(pk=watch.pk).update(stability_seconds=70, enabled=True)

    monkeypatch.setattr(inbox_views, "_lock_policy", interleaved)
    response = inbox_client.post(edit_url(watch), policy(stability_seconds="80", policy_token=signed))
    assert response.status_code == 409
    # The injected write is in the save transaction and rolls back with it; a real
    # independent earlier writer would already be committed before this lock.
    watch.refresh_from_db()
    assert watch.stability_seconds == 30 and not watch.enabled
    assert response.context["form"]["stability_seconds"].value() == 30


def test_distinct_disable_worker_notices_navigation_and_bounded_list(inbox_client, settings, monkeypatch):
    settings.INBOX_ENABLED = False
    monkeypatch.setattr(inbox_views, "worker_is_healthy", lambda: False)
    for number in range(26):
        m.InboxWatch.objects.create(relative_path=f"Synthetic-{number}")
    response = inbox_client.get(reverse("archive_inbox"))
    body = response.content.decode()
    assert response.context["workspace_area"] == "intake"
    assert len(response.context["page"]) == 25 and "Nächste Seite" in body
    assert "Globale Beobachtung deaktiviert" in body
    assert "Hintergrunddienst nicht verfügbar" in body and "Standort deaktiviert" in body
    assert "no-store" in response["Cache-Control"]
    assert reverse("archive_index") in body and reverse("archive_review_queue") in body
    settings.INBOX_ENABLED = True
    monkeypatch.setattr(inbox_views, "worker_is_healthy", lambda: True)
    body = inbox_client.get(reverse("archive_inbox")).content.decode()
    assert "Globale Beobachtung deaktiviert" not in body and "Hintergrunddienst nicht verfügbar" not in body
    assert reverse("archive_inbox") in inbox_client.get(reverse("archive_index")).content.decode()


def test_history_replacements_status_job_review_links_and_pagination(inbox_client, archive):
    _folder, version, file, _data = archive
    watch = m.InboxWatch.objects.create(relative_path="Synthetic")
    job = queue_index("Synthetic")
    states = list(m.InboxObservation.State.values)
    now = timezone.now()
    for number in range(26):
        m.InboxObservation.objects.create(
            watch=watch,
            relative_path="Synthetic/same.pdf",
            fingerprint=[1, number, 100, number, number],
            current=number == 25,
            state=states[number % len(states)],
            first_seen_at=now + timedelta(seconds=number),
            bound_job=job if number == 23 else None,
            source_version=version if number == 23 else None,
        )
    url = reverse("archive_inbox_history", args=[watch.pk])
    response = inbox_client.get(url)
    body = response.content.decode()
    assert len(response.context["page"]) == 25 and response.context["page"].paginator.count == 26
    assert "Aktuelle Generation" in body and "Frühere Generation" in body
    assert "Indizierung verarbeitet; Freigabe separat prüfen" in body
    assert "keine musikalische Freigabe" in body and "Doppelte Bytes sind nur Prüfvorschläge" in body
    assert reverse("job_detail", args=[job.pk]) in body
    assert reverse("archive_review_detail", args=[file.pk]) in body
    assert "Unsichere Datei" in body and "Größengrenze überschritten" in body
    assert len(inbox_client.get(url, {"page": "2"}).context["page"]) == 1
    assert inbox_client.get(url, {"page": "invalid"}).status_code == 200
    for name in ("archive_inbox_update", "archive_inbox_history"):
        assert inbox_client.get(reverse(name, args=[uuid4()])).status_code == 404


def test_source_names_and_scan_errors_escaped_not_private_payload(inbox_client):
    watch = m.InboxWatch.objects.create(
        relative_path="<script>synthetic</script>", last_scan_state="FAILED", last_scan_error="UNSAFE_ROOT"
    )
    body = inbox_client.get(reverse("archive_inbox")).content.decode()
    assert "&lt;script&gt;synthetic&lt;/script&gt;" in body and "<script>synthetic</script>" not in body
    assert "nicht sicher gelesen" in body and "UNSAFE_ROOT" not in body
    assert "&lt;script&gt;synthetic&lt;/script&gt;" in inbox_client.get(edit_url(watch)).content.decode()


def test_ocr_availability_rechecked_inside_save_lock(inbox_client, monkeypatch):
    original = inbox_views._lock_policy

    def became_unavailable():
        original()
        monkeypatch.setattr(ocr_runtime, "problem", lambda: "OCR_EXECUTABLE_MISSING")

    monkeypatch.setattr(inbox_views, "_lock_policy", became_unavailable)
    response = inbox_client.post(reverse("archive_inbox_create"), policy(relative_path="Other", request_ocr="on"))
    assert response.status_code == 400 and "request_ocr" in response.context["form"].errors
    assert not m.InboxWatch.objects.exists()
