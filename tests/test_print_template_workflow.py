"""Template records, migration, signed previews and exact historical pins."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client
from django.urls import reverse

from apps.exports import print_services
from apps.exports.snapshot_services import load_pinned_inputs
from apps.printing.models import PrintTemplate
from core.pdf.template_settings import DEFAULTS, validate
from tests.test_export_library import publish_synthetic_outputs
from tests.test_generation_snapshots import permission
from tests.test_resolution import resolver_inputs as _fixture

resolver_inputs = _fixture


@pytest.mark.django_db
def test_template_create_rename_duplicate_and_stale_editor(client):
    user = get_user_model().objects.create_user("template-author")
    other = get_user_model().objects.create_user("template-colleague")
    url = reverse("print_template_new")
    assert client.get(url).status_code == 302
    fields = {k: v for k, v in DEFAULTS.items() if v is not False}
    client.force_login(user)
    protected = Client(enforce_csrf_checks=True)
    protected.force_login(user)
    assert protected.post(url, fields).status_code == 403
    assert client.post(url, fields | {"name": "  Gemeinsamer   Test ", "action": "save"}).status_code == 302
    original = PrintTemplate.objects.get(name_key="gemeinsamer test")
    assert original.revision == 1
    client.force_login(other)
    edit = reverse("print_template_edit", args=[original.pk])
    assert client.post(edit, fields | {"name": "Neue Fassung", "revision": 1, "action": "save"}).status_code == 302
    stale = client.post(edit, fields | {"name": "Veraltet", "revision": 1, "action": "save"})
    assert "inzwischen geändert" in str(stale.context["form"].errors)
    original.refresh_from_db()
    assert (original.name, original.revision) == ("Neue Fassung", 2)
    duplicate = reverse("print_template_copy", args=[original.pk])
    assert client.post(duplicate, fields | {"name": "Ｎｅｕｅ FASSUNG", "action": "save"}).status_code == 200
    assert client.post(duplicate, fields | {"name": "Kopie", "action": "save"}).status_code == 302
    assert PrintTemplate.objects.get(name="Kopie").configuration == original.configuration


def test_template_preview_and_authorization_pin_revision_and_reject_foreign_tokens(
    resolver_inputs, client, settings, tmp_path
):
    from apps.exports.snapshot_services import authorize
    from apps.projects.models import Project

    Project.objects.filter(pk=resolver_inputs[1].pk).update(layout="REGULAR")
    reading = authorize(**permission(resolver_inputs))
    reading, [artifact] = publish_synthetic_outputs(reading, settings, tmp_path)
    actor = resolver_inputs[0]
    template = PrintTemplate.objects.create(name="Historischer Test", configuration=DEFAULTS)
    token = print_services.token(reading.snapshot, actor, template)
    stale = print_services.token(reading.snapshot, actor, template)
    other = get_user_model().objects.create_user("other-print-user")
    client.force_login(other)
    url = reverse("generation_print_preview", args=[reading.pk])
    assert client.post(url, {"token": token}).status_code == 409
    client.force_login(actor)
    response = client.post(url, {"token": token})
    assert response.status_code == 200 and response.context["faces"][0]["number"] == 1
    assert response.context["artifact"] == artifact
    run = print_services.authorize_print(reading.snapshot_id, token, actor)
    assert run.snapshot.payload["print_template"] == template.pin()
    assert [pin.archive_file_id for pin in load_pinned_inputs(run.snapshot_id)[1]] == [
        pin.archive_file_id for pin in load_pinned_inputs(reading.snapshot_id)[1]
    ]
    PrintTemplate.objects.filter(pk=template.pk).update(
        name="Renamed", revision=2, configuration=DEFAULTS | {"pad": True}
    )
    assert print_services.authorize_print(reading.snapshot_id, token, actor).pk == run.pk
    with pytest.raises(ValidationError, match="geändert"):
        print_services.authorize_print(reading.snapshot_id, stale, actor)
    assert load_pinned_inputs(run.snapshot_id)[0].payload["print_template"]["configuration"] == DEFAULTS


@pytest.mark.django_db(transaction=True)
def test_additive_migration_installs_valid_persistent_presets_on_upgrade():
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    schema = ("printing", "0001_print_templates")
    try:
        executor.migrate([schema])
        custom = PrintTemplate.objects.create(name="Retained synthetic template", configuration=DEFAULTS)
        MigrationExecutor(connection).migrate(latest)
        presets = list(PrintTemplate.objects.filter(builtin=True))
        assert len(presets) == 8
        assert all(validate(template.configuration) for template in presets)
        assert PrintTemplate.objects.get(pk=custom.pk).configuration == DEFAULTS
    finally:
        MigrationExecutor(connection).migrate(latest)
