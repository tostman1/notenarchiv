"""Expose the shared diagnostic mode in authenticated application navigation."""

from django.conf import settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


def diagnostics(_request):
    return {
        "diagnostics_enabled": settings.DEBUG_MODE,
        "release_version": settings.RELEASE_VERSION,
        "test_distribution": settings.TEST_DISTRIBUTION,
    }


def workspace(request):
    match = request.resolver_match
    if not match or not request.user.is_authenticated:
        return {}
    name = match.url_name or ""
    if name.startswith(("archive_index", "archive_review", "archive_ocr", "archive_enhancement", "archive_inbox")):
        area = "intake"
    elif name.startswith(("project_", "matrix_", "ensemble_")) and name not in {
        "project_exports",
        "project_contents_export",
    }:
        area = "projects"
    elif name.startswith(
        (
            "export_",
            "generation_",
            "print_template",
            "historical_",
            "archive_generated",
            "archive_print",
            "content_generated",
        )
    ) or name in {"project_exports", "project_contents_export"}:
        area = "outputs"
    elif (
        name.startswith(("job_", "debug_", "global_"))
        or name == "workspace_settings"
        or (
            name.startswith("catalog_")
            and match.kwargs.get("entity") in {"members", "instruments", "parts", "templates"}
        )
    ):
        area = "settings"
    elif name.startswith("physical_") or (name and name != "home"):
        area = "archive"
    else:
        area = "home"
    return {
        "workspace_area": area,
        "workspace_links": [
            (key, _(label), reverse(route), name == route)
            for key, label, route in (
                ("home", "Übersicht", "home"),
                ("archive", "Notenarchiv", "archive_library"),
                ("intake", "Eingang und Bearbeitung", "archive_review_queue"),
                ("projects", "Projekte", "project_list"),
                ("outputs", "Ausgaben", "export_library"),
                ("settings", "Einstellungen", "workspace_settings"),
            )
        ],
    }
