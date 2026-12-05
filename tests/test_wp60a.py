"""Catalog metadata, effective arrangements and independent library UI state."""

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse

from apps.accounts.models import LibraryFilterPreference
from apps.archive.library_services import search
from apps.catalog import models as catalog
from apps.catalog.services import change_classifications
from apps.projects.models import Project, ProjectPosition

pytestmark = pytest.mark.django_db


@pytest.fixture
def archivist(client):
    user = get_user_model().objects.create_user("synthetic-metadata")
    client.force_login(user)
    return user


def test_classification_names_are_normalized_and_bulk_changes_preserve_other_links(client, archivist):
    category = catalog.Classification.objects.create(kind="CATEGORY", name="  Ｍarsch   &   Spiel ")
    assert category.name == "Marsch & Spiel" and category.name_key == "marsch & spiel"
    with pytest.raises(IntegrityError), transaction.atomic():
        catalog.Classification.objects.create(kind="CATEGORY", name="mArSCH & sPIEL")
    tag = catalog.Classification.objects.create(kind="TAG", name="marsch & spiel")
    other = catalog.Classification.objects.create(kind="CATEGORY", name="Märsch & Spiel")
    works = [catalog.Work.objects.create(title="Gleicher Titel") for _ in range(2)]
    arrangement = catalog.Arrangement.objects.create(work=works[0])
    payload = {"works": [str(item.pk) for item in works], "classifications": [str(category.pk), str(tag.pk)]}
    url = reverse("catalog_classification_batch")
    assert Client().post(url, payload).status_code == 302
    protected = Client(enforce_csrf_checks=True)
    protected.force_login(archivist)
    assert protected.post(url, {**payload, "operation": "add"}).status_code == 403
    assert client.post(url, {**payload, "operation": "add"}).status_code == 302
    assert client.post(url, {**payload, "operation": "add"}).status_code == 302
    assert all(set(work.classifications.all()) == {category, tag} for work in works)
    assert (
        client.post(
            reverse("catalog_edit", args=["classifications", category.pk]),
            {
                "expected_revision": category.revision,
                "name": "Marschmusik",
                "kind": "GENRE",
            },
        ).status_code
        == 302
    )
    category.refresh_from_db()
    assert category.kind == "CATEGORY" and category.name == "Marschmusik"
    assert set(works[0].classifications.all()) == {category, tag}
    assert client.post(url, {**payload, "operation": "remove", "classifications": [str(tag.pk)]}).status_code == 302
    assert all(list(work.classifications.all()) == [category] for work in works)
    assert (
        client.post(
            reverse("catalog_delete", args=["classifications", category.pk]),
            {
                "expected_revision": category.revision,
                "confirm": "on",
            },
        ).status_code
        == 302
    )
    assert catalog.Arrangement.objects.filter(pk=arrangement.pk).exists()
    assert catalog.Work.objects.filter(pk__in=[work.pk for work in works]).count() == 2
    assert catalog.Classification.objects.filter(pk=other.pk).exists()
    assert all(not work.classifications.exists() for work in works)


def test_duration_forms_and_project_totals_include_zero_and_repeated_positions(client, archivist):
    work = catalog.Work.objects.create(title="Synthetic long work")
    response = client.post(
        reverse("catalog_edit", args=["works", work.pk]),
        {
            "title": work.title,
            "active": "on",
            "expected_revision": work.revision,
            "duration_seconds": "125:07",
        },
    )
    assert response.status_code == 302
    work.refresh_from_db()
    assert work.duration_seconds == 7507
    inherited = catalog.Arrangement.objects.create(work=work)
    explicit_unknown = catalog.Arrangement.objects.create(work=work, duration_unknown=True)
    edit = reverse("catalog_edit", args=["arrangements", inherited.pk])
    form = {"work": str(work.pk), "active": "on", "expected_revision": inherited.revision}
    assert client.post(edit, {**form, "duration_seconds": "00:60"}).context["form"].errors
    assert client.post(edit, {**form, "duration_seconds": "00:00", "duration_unknown": "on"}).context["form"].errors
    zero = catalog.Arrangement.objects.create(work=work)
    assert (
        client.post(
            reverse("catalog_edit", args=["arrangements", zero.pk]),
            {
                **form,
                "duration_seconds": "00:00",
            },
        ).status_code
        == 302
    )
    project = Project.objects.create(name="Synthetic metadata program")
    for order, entry in enumerate([inherited, inherited, explicit_unknown, zero, None], 1):
        ProjectPosition.objects.create(project=project, order=order, arrangement=entry)
    response = client.get(reverse("project_detail", args=[project.pk]))
    assert response.context["durations"] == {"music": 4, "known": 3, "seconds": 15014}
    assert b"250:14" in response.content and b"Bekannte Teilsumme" in response.content
    assert response.context["unknown_durations"] == 1


def test_facets_preserve_equal_title_identities_and_use_same_arrangement(client, archivist):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.catalog.collection_services import add_membership, add_relationship, withdraw_association

    work = catalog.Work.objects.create(title="Synthetische Straße", composer="Komponist", duration_seconds=150)
    other = catalog.Work.objects.create(title=work.title, duration_seconds=905)
    siblings = [
        catalog.Arrangement.objects.create(work=work, arranger="Änne", publisher="Verlag Nord", publication_year=2000),
        catalog.Arrangement.objects.create(
            work=work, duration_seconds=0, publisher="Verlag Süd", publication_year=2026
        ),
        catalog.Arrangement.objects.create(work=work, duration_unknown=True),
    ]
    equal_title = catalog.Arrangement.objects.create(work=other, identifier="TEST-905")
    march, polka = [catalog.Classification.objects.create(kind="CATEGORY", name=name) for name in ["Marsch", "Polka"]]
    genre = catalog.Classification.objects.create(kind="GENRE", name="Unterhaltung")
    tags = [catalog.Classification.objects.create(kind="TAG", name=name) for name in ["Fest", "A-Dur"]]
    change_classifications([work.pk], [march.pk, genre.pk, *[tag.pk for tag in tags]], add=True)
    change_classifications([other.pk], [polka.pk, tags[0].pk], add=True)

    def matching(values):
        with CaptureQueriesContext(connection) as checked:
            found = list(search(values).values_list("pk", flat=True))
        assert len(checked) == 1
        return found

    assert set(matching({"q": "STRASSE", "category": [march, polka], "tag": tags})) == {
        a.pk for a in siblings + [equal_title]
    }
    assert set(
        matching({"q": "marsch", "category": [polka, march], "genre": [genre], "tag": tags, "all_tags": True})
    ) == {a.pk for a in siblings}
    assert set(matching({"tag": tags, "all_tags": True})) == {a.pk for a in siblings}
    assert matching({"q": "ÄNNE", "publisher": "nord", "duration_min": 150, "duration_max": 150}) == [siblings[0].pk]
    assert matching({"q": "Änne", "publisher": "süd"}) == []
    assert matching({"publisher": "nord", "year_min": 2026}) == []
    assert matching({"duration_max": 0}) == [siblings[1].pk]
    assert matching({"duration_unknown": True}) == [siblings[2].pk]
    assert matching({"duration_min": 150, "duration_unknown": True, "sort": "duration_desc"}) == [
        equal_title.pk,
        siblings[0].pk,
        siblings[2].pk,
    ]
    assert matching({"q": "test-905"}) == [equal_title.pk]

    collection = catalog.Collection.objects.create(title="Heft Sonderausgabe")
    add_membership(collection.pk, work.pk, position=1, original_song_number="K-44")
    relation = add_relationship(
        work.pk,
        other.pk,
        kind="RELATED",
        position=1,
        parent_arrangement_id=siblings[0].pk,
        component_arrangement_id=equal_title.pk,
    )
    assert set(matching({"q": "sonderausgabe", "collection": [collection]})) == {a.pk for a in siblings}
    assert matching({"collection": [collection], "relationship": ["RELATED"]}) == [siblings[0].pk]
    withdraw_association(
        "relationship", relation.pk, actor=archivist, reason="Synthetic correction", expected_revision=relation.revision
    )
    assert matching({"relationship": ["RELATED"]}) == []
    library = reverse("archive_library")
    assert client.get(library, {"category": str(tags[0].pk)}).status_code == 400
    assert client.get(library, {"duration_min": "03:00", "duration_max": "02:59"}).status_code == 400


def test_hidden_filters_remain_active_per_user_and_navigation_preserves_state(client, archivist):
    from urllib.parse import parse_qs, urlencode, urlsplit

    item = catalog.Classification.objects.create(kind="TAG", name="Fest")
    work = catalog.Work.objects.create(title="Festmusik")
    work.classifications.add(item)
    catalog.Arrangement.objects.bulk_create([catalog.Arrangement(work=work, duration_seconds=i) for i in range(26)])
    library = reverse("archive_library")
    preferences = reverse("archive_library_filter_visibility")
    state = urlencode({"tag": item.pk, "sort": "duration_desc", "page": "2"})
    assert Client().post(preferences, {"action": "save"}).status_code == 302
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(archivist)
    assert strict.post(preferences, {"action": "save", "visible": ["duration"]}).status_code == 403
    response = client.post(preferences, {"action": "save", "visible": ["duration"], "state": state})
    assert parse_qs(urlsplit(response.url).query) == parse_qs(state)
    page = client.get(response.url)
    assert page.context["page"].paginator.count == 26 and page.context["page"].number == 2
    assert page.context["page"][0].effective_seconds == 0
    assert page.context["hidden_facets"] == [("tag", str(item.pk))]
    chip_url = page.context["chips"][0][1]
    assert parse_qs(urlsplit(chip_url).query) == {"sort": ["duration_desc"]}
    detail = client.get(reverse("archive_library_arrangement", args=[page.context["page"][0].pk]), {"library": state})
    assert parse_qs(urlsplit(detail.context["library_url"]).query) == parse_qs(state)
    all_filters = client.get(page.context["toggle_url"])
    assert all_filters.context["show_all"] and not all_filters.context["hidden_facets"]
    assert LibraryFilterPreference.objects.get(user=archivist).visible_facets == ["duration"]
    other = get_user_model().objects.create_user("synthetic-facet-user-two")
    client.force_login(other)
    assert not client.get(library + "?" + state).context["hidden_facets"]
    client.post(preferences, {"action": "save", "visible": []})
    assert LibraryFilterPreference.objects.get(user=other).visible_facets == []
    client.post(preferences, {"action": "reset", "state": state})
    assert not LibraryFilterPreference.objects.filter(user=other).exists()
    assert LibraryFilterPreference.objects.get(user=archivist).visible_facets == ["duration"]
