"""Bounded German physical screens: synthetic inventory, no approval or printer jobs."""

import csv
import io
from unittest.mock import patch

import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse

from apps.catalog import models as c
from apps.catalog.physical_forms import PhysicalReportForm
from apps.catalog.physical_reports import ReportKind, ReportLimitError
from apps.catalog.services import save_record
from tests.test_editions import edition_inputs

__all__ = ["edition_inputs"]

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup(django_user_model):
    user = django_user_model.objects.create_user(username="physical-synthetic", password="synthetic-password")
    client = Client()
    client.force_login(user)
    root = save_record(c.PhysicalLocation(name="Synthetic building", kind="BUILDING"))
    place = save_record(c.PhysicalLocation(name="Synthetic box", kind="BOX", parent=root))
    work = c.Work.objects.create(title="Synthetic work")
    arrangement = c.Arrangement.objects.create(work=work, edition="Synthetic arrangement")
    return client, user, root, place, work, arrangement


def stock(setup, **values):
    return save_record(
        c.PhysicalStockItem(
            inventory_id=values.pop("inventory_id", "SYN-1"), location=setup[3], work=setup[4], **values
        )
    )


def payload(setup, **values):
    return {
        "inventory_id": "SYN-new",
        "location": str(setup[3].pk),
        "work": str(setup[4].pk),
        "available_count": "0",
        "missing_count": "0",
        "damaged_count": "0",
        "expected_revision": "0",
        **values,
    }


@pytest.mark.parametrize(
    "name",
    [
        "physical_inventory",
        "physical_locations",
        "physical_reports",
        "physical_stock_create",
        "physical_location_create",
    ],
)
def test_auth_cache_and_method_guards(setup, name):
    url = reverse(name)
    assert Client().get(url).status_code == 302
    response = setup[0].get(url)
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    assert response.context["workspace_area"] == "archive"
    assert setup[0].delete(url).status_code == 405
    if name in {"physical_inventory", "physical_locations", "physical_reports"}:
        assert setup[0].post(url).status_code == 405


def test_strict_csrf_create_and_validation(setup):
    client = Client(enforce_csrf_checks=True)
    client.force_login(setup[1])
    url = reverse("physical_stock_create")
    assert client.post(url, payload(setup)).status_code == 403
    client.get(url)
    token = client.cookies[settings.CSRF_COOKIE_NAME].value
    response = client.post(url, payload(setup, csrfmiddlewaretoken=token, available_count="-1"))
    assert response.status_code == 400
    assert response.context["form"]["available_count"].value() == "-1"
    assert c.PhysicalStockItem.objects.count() == 0
    assert client.post(url, payload(setup, csrfmiddlewaretoken=token)).status_code == 302
    assert c.PhysicalStockItem.objects.get().available_count == 0


def test_location_create_cycle_validation_and_stale_edit(setup):
    client, _, root, place, *_ = setup
    assert (
        client.post(
            reverse("physical_location_create"),
            {
                "kind": "BOX",
                "name": "Empty",
                "expected_revision": "0",
            },
        ).status_code
        == 302
    )
    url = reverse("physical_location_edit", args=[root.pk])
    assert (
        client.post(
            url,
            {
                "kind": "BUILDING",
                "name": "Preserved",
                "parent": str(place.pk),
                "expected_revision": str(root.revision),
            },
        ).status_code
        == 400
    )
    save_record(root, expected_revision=root.revision)
    response = client.post(url, {"kind": "BUILDING", "name": "My edit", "expected_revision": "1"})
    assert response.status_code == 409
    assert response.context["form"]["name"].value() == "My edit"
    assert response.context["form"]["expected_revision"].value() == "2"
    root.refresh_from_db()
    assert root.name == "Synthetic building"


def test_stock_edit_stale_and_identity_validation(setup):
    item = stock(setup)
    save_record(item, expected_revision=item.revision)
    url = reverse("physical_stock_edit", args=[item.pk])
    response = setup[0].post(url, payload(setup, inventory_id="My edit", expected_revision="1", available_count="3"))
    assert response.status_code == 409
    assert response.context["form"]["expected_revision"].value() == "2"
    assert response.context["form"]["available_count"].value() == "3"
    assert setup[0].post(url, payload(setup, expected_revision="2", available_count="3")).status_code == 302
    item.refresh_from_db()
    assert item.available_count == 3
    other = c.Work.objects.create(title="Other synthetic work")
    response = setup[0].post(
        url, payload(setup, work=str(other.pk), arrangement=str(setup[5].pk), expected_revision="3")
    )
    assert response.status_code == 400
    assert "gehört nicht" in response.content.decode()


def test_ancestor_search_empty_location_and_safe_html(setup):
    stock(setup, inventory_id="<script>alert(1)</script>", available_count=0, acquisition_cost=0)
    empty = save_record(c.PhysicalLocation(name="Synthetic empty", kind="BOX", parent=setup[2]))
    response = setup[0].get(reverse("physical_locations"), {"q": "Synthetic building"})
    assert empty.pk in {row.location_id for row in response.context["rows"]}
    response = setup[0].get(reverse("physical_inventory"), {"q": "Synthetic building", "location": setup[2].pk})
    assert len(response.context["rows"]) == 1
    html = response.content.decode()
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "Physisch verfügbar" in html and "Digital verfügbar (Datenbankstatus)" in html
    assert "Werk: irgendein digitales Material" in html
    assert "keine aktuelle Dateiintegritätsprüfung" in html
    assert setup[0].get(reverse("physical_inventory"), {"location": "bad"}).status_code == 400


@pytest.mark.parametrize("name", ["physical_inventory", "physical_locations"])
def test_empty_and_filtered_empty_lists_show_feedback(setup, name):
    response = setup[0].get(reverse(name), {"q": "No matching synthetic record"})
    assert response.status_code == 200
    assert "Keine Einträge für diese Auswahl gefunden." in response.content.decode()
    assert "keine aktuelle Dateiintegritätsprüfung" in response.content.decode()


def test_catalog_arrangement_editor_preserves_physical_work_identity(setup):
    stock(setup, arrangement=setup[5])
    arrangement = setup[5]
    original_work = arrangement.work_id
    original_revision = arrangement.revision
    arrangement.work = c.Work.objects.create(title="Other physical synthetic work")
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError, match="Physischer Bestand"):
        save_record(arrangement, expected_revision=original_revision)
    arrangement.refresh_from_db()
    assert arrangement.work_id == original_work and arrangement.revision == original_revision


@pytest.mark.parametrize("kind", list(ReportKind))
def test_all_reports_filters_csv_print_and_no_jobs(setup, kind):
    from apps.jobs.models import Job

    stock(setup, arrangement=setup[5], acquisition_cost=0)
    before = Job.objects.count()
    params = {"kind": kind, "q": "Synthetic", "location": str(setup[2].pk), "arrangement": str(setup[5].pk)}
    url = reverse("physical_reports")
    response = setup[0].get(url, params)
    assert response.status_code == 200
    assert "arrangement=" in response.context["csv_filters"]
    assert "location=" in response.context["print_filters"]
    assert ">UNKNOWN<" not in response.content.decode()
    response = setup[0].get(url, {**params, "format": "csv"})
    assert response.status_code == 200 and response["Content-Type"].startswith("text/csv")
    assert response.content.startswith(b"Datensatz-ID")
    response = setup[0].get(url, {**params, "format": "print"})
    assert response.status_code == 200 and response.context["page"] is None
    assert "@media print" in response.content.decode()
    assert Job.objects.count() == before


def test_complete_csv_and_print_not_paginated_formula_safety(setup):
    for index in range(27):
        stock(setup, inventory_id=f"=SYN-{index}")
    url = reverse("physical_reports")
    response = setup[0].get(url, {"q": "SYN", "page": "2"})
    assert len(response.context["rows"]) == 2
    assert "page=" not in response.context["csv_filters"]
    response = setup[0].get(url, {"format": "csv", "page": "2"})
    rows = list(csv.reader(io.StringIO(response.content.decode()), delimiter=";"))
    assert len(rows) == 28 and rows[1][1].startswith("'=SYN-")
    assert rows[1][12] == "0" and rows[1][17] == "unbekannt"
    response = setup[0].get(url, {"format": "print", "page": "2"})
    assert len(response.context["rows"]) == 27


def test_directory_csv_selection_and_actionable_bounds(setup):
    url = reverse("physical_reports")
    response = setup[0].get(url, {"kind": "locations", "output": "locations", "format": "csv"})
    assert response.status_code == 200
    assert response.content.startswith(b"Standort-ID")
    assert len(response.content.decode().splitlines()) == 3
    assert not PhysicalReportForm({"kind": "inventory", "output": "locations", "format": "html"}).is_valid()
    with patch(
        "apps.catalog.physical_views.build_report",
        side_effect=ReportLimitError("Bitte grenzen Sie die Auswahl ein; es wurden keine Zeilen ausgelassen."),
    ):
        response = setup[0].get(url, {"format": "csv"})
        assert response.status_code == 400 and response["Content-Type"].startswith("text/html")
        assert "grenzen Sie" in response.content.decode()
        assert "Content-Disposition" not in response


def test_missing_synthetic_quantities_and_unknown_completeness(setup):
    instrument = c.InstrumentVariant.objects.create(name="Synthetic flute")
    part = c.Part.objects.create(instrument=instrument, code="1")
    c.Arrangement.objects.filter(pk=setup[5].pk).update(expectations_defined=True)
    c.ExpectedPart.objects.create(arrangement=setup[5], part=part)
    url = reverse("physical_reports")
    response = setup[0].get(url, {"kind": "missing_damaged"})
    row = response.context["rows"][0]
    assert row["id"] is None and row["cells"][5:8] == ["Unbekannt"] * 3
    assert "Pflichtstimme ohne verfügbare physische Kopie" in response.content.decode()
    response = setup[0].get(
        url, {"kind": "physical_completeness", "location": str(setup[2].pk), "arrangement": str(setup[5].pk)}
    )
    assert "Unvollständig" in response.content.decode() and "einschließlich Unterorten" in response.content.decode()


def test_digital_presence_no_physical_copies_and_exact_no_fallback(setup, edition_inputs):
    from tests.test_physical_reports import confirmed

    arrangement, part = edition_inputs[1], edition_inputs[2][0]
    item = save_record(
        c.PhysicalStockItem(
            inventory_id="Synthetic-digital",
            location=setup[3],
            work=arrangement.work,
            arrangement=arrangement,
            part=part,
            available_count=0,
        )
    )
    response = setup[0].get(reverse("physical_inventory"))
    row = response.context["rows"][0]
    assert row["cells"][5] == 0 and row["cells"][11] == "Ja"
    identity, _, revision, file = confirmed(edition_inputs)
    item.content_edition = identity
    save_record(item, expected_revision=item.revision)
    from apps.archive.content_services import propose_content

    propose_content(identity.pk, expected_number=1, inputs=[(revision.pk, file.pk)])
    response = setup[0].get(reverse("physical_inventory"))
    row = response.context["rows"][0]
    assert row["cells"][11] == "Nein" and "Exakte" in row["cells"][12]
    assert row["cells"][5] == 0


def test_encoded_filters_unknown_and_forged_create_revision(setup):
    url = reverse("physical_reports")
    response = setup[0].get(url, {"q": "Synthetic & = <query>"})
    assert "q=Synthetic+%26+%3D+%3Cquery%3E" in response.context["csv_filters"]
    response = setup[0].get(url, {"kind": "physical_completeness"})
    assert response.context["rows"][0]["cells"][13] == "Unbekannt"
    assert setup[0].post(reverse("physical_stock_create"), payload(setup, expected_revision="9")).status_code == 400
    assert c.PhysicalStockItem.objects.count() == 0


def test_negative_cost_no_technical_constraint_details(setup):
    response = setup[0].post(reverse("physical_stock_create"), payload(setup, acquisition_cost="-1"))
    assert response.status_code == 400
    assert "catalog_stock_cost" not in response.content.decode()
    assert response.context["form"]["acquisition_cost"].value() == "-1"


@pytest.mark.parametrize("identity", ["work", "arrangement", "part", "score"])
def test_inventory_identity_levels(setup, identity):
    values = {}
    if identity != "work":
        values["arrangement"] = setup[5]
    if identity == "part":
        instrument = c.InstrumentVariant.objects.create(name="Synthetic horn")
        values["part"] = c.Part.objects.create(instrument=instrument, code="1")
    if identity == "score":
        values["score_role"] = "FULL"
    stock(setup, **values)
    response = setup[0].get(reverse("physical_inventory"))
    assert response.status_code == 200
    assert len(response.context["rows"]) == 1
    if identity == "score":
        assert "Gesamtpartitur" in response.content.decode()
