"""Exercise the German template editor and both sides of a duplex preview."""

import subprocess
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model

from apps.printing.models import PrintTemplate


@pytest.mark.django_db(transaction=True)
def test_print_template_editor_in_browser(live_server):
    get_user_model().objects.create_user("template-browser", password="Synthetic-template-135")
    subprocess.run(
        ["node", str(Path(__file__).with_name("print_templates.cjs")), live_server.url],
        check=True,
        timeout=75,
    )
    existing = PrintTemplate.objects.get(name="Duplex-Test")
    assert existing.configuration["sides"] == "DUPLEX"
    assert PrintTemplate.objects.get(name="Duplex-Kopie").configuration == existing.configuration
