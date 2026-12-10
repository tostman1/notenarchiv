"""Expose the shared diagnostic mode in authenticated application navigation."""

from django.conf import settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import WorkspacePreference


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
            "forscore_",
            "print_template",
            "historical_",
            "archive_generated",
            "archive_print",
            "content_generated",
        )
    ) or name in {"project_exports", "project_contents_export"}:
        area = "outputs"
    elif name.startswith("catalog_") and match.kwargs.get("entity") in {"members", "instruments", "parts", "templates"}:
        area = "catalog"
    elif name.startswith(("job_", "debug_", "global_", "workspace_")):
        area = "settings"
    elif name.startswith("physical_") or (name and name != "home"):
        area = "archive"
    else:
        area = "home"
    preference = getattr(request.user, "workspacepreference", None)
    choices = WorkspacePreference.Experience
    return {
        "workspace_area": area,
        "workspace_experience": preference.experience if preference else choices.STANDARD,
        "workspace_experiences": choices.choices,
        "workspace_links": [
            (
                key,
                _(label),
                reverse(route, args=args),
                name == route and (not args or match.kwargs.get("entity") == args[0]),
            )
            for key, label, route, args in (
                ("home", "Übersicht", "home", ()),
                ("archive", "Notenarchiv", "archive_library", ()),
                ("intake", "Eingang und Prüfung", "archive_review_queue", ()),
                ("projects", "Projekte", "project_list", ()),
                ("outputs", "Ausgaben", "export_library", ()),
                ("catalog", "Stammdaten", "catalog_list", ("members",)),
                ("settings", "Einstellungen", "workspace_settings", ()),
            )
        ],
    }
