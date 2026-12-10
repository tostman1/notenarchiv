"""Root URL configuration.

Only the public, non-sensitive endpoints exist in the WP-02 skeleton:
``/healthz`` (unauthenticated, loopback-friendly host handling) and
``/`` (business root, login-protected from WP-03 onward). Business routes
of the domain apps are added as their packages land.
"""

from __future__ import annotations

from django.http import JsonResponse
from django.urls import include, path

from apps.accounts import views as account_views
from apps.accounts.development import development_login
from apps.catalog import views as catalog_views
from apps.catalog.correction_views import edit as catalog_correction
from apps.jobs import job_views as job_management
from apps.jobs import views as job_views
from apps.printing import views as printing_views


def healthz(_request) -> JsonResponse:
    """Minimal liveness probe.

    Kept dependency-free and side-effect free: it must not open a database
    connection, because Compose healthchecks run before and independently
    of migration state during startup windows.
    """
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("catalog/physical/", include("apps.catalog.physical_urls")),
    path("catalog/corrections/<slug:kind>/<uuid:identifier>/", catalog_correction, name="catalog_correction"),
    path("exports/", include("apps.exports.urls")),
    path("print-templates/", printing_views.listing, name="print_template_list"),
    path("print-templates/new/", printing_views.editor, name="print_template_new"),
    path(
        "print-templates/<int:template_id>/", printing_views.editor, {"operation": "view"}, name="print_template_view"
    ),
    path(
        "print-templates/<int:template_id>/edit/",
        printing_views.editor,
        {"operation": "edit"},
        name="print_template_edit",
    ),
    path(
        "print-templates/<int:template_id>/copy/",
        printing_views.editor,
        {"operation": "duplicate"},
        name="print_template_copy",
    ),
    path("dev-login/", development_login, name="development_login"),
    path("projects/", include("apps.projects.urls")),
    path("archive/", include("apps.archive.library_urls")),
    path("archive/", include("apps.archive.index_urls")),
    path("archive/", include("apps.archive.inbox_urls")),
    path("archive/preview/", include("apps.archive.preview_urls")),
    path("healthz", healthz, name="healthz"),
    path("", account_views.home_view, name="home"),
    path("settings/", account_views.workspace_settings, name="workspace_settings"),
    path("settings/experience/", account_views.workspace_experience, name="workspace_experience"),
    path("login/", account_views.login_view, name="login"),
    path("logout/", account_views.logout_view, name="logout"),
    path("jobs/", job_management.job_list, name="job_list"),
    path("jobs/<uuid:job_id>/", job_management.job_detail, name="job_detail"),
    path("jobs/<uuid:job_id>/cancel/", job_management.job_cancel, name="job_cancel"),
    path("catalog/classifications/assign/", catalog_views.classification_batch, name="catalog_classification_batch"),
    path("catalog/<slug:entity>/", catalog_views.record_list, name="catalog_list"),
    path("catalog/<slug:entity>/new/", catalog_views.record_edit, name="catalog_create"),
    path("catalog/<slug:entity>/<uuid:record_id>/", catalog_views.record_detail, name="catalog_detail"),
    path("catalog/<slug:entity>/<uuid:record_id>/edit/", catalog_views.record_edit, name="catalog_edit"),
    path("catalog/<slug:entity>/<uuid:record_id>/delete/", catalog_views.record_delete, name="catalog_delete"),
    path(
        "catalog/arrangements/<uuid:record_id>/apply-template/",
        catalog_views.template_apply,
        name="catalog_apply_template",
    ),
    path("diagnostics/", job_views.debug_logs, name="debug_logs"),
    path("diagnostics/records/", job_views.debug_logs, {"output": "records"}, name="debug_records"),
    path("diagnostics/download/", job_views.debug_logs, {"output": "download"}, name="debug_download"),
]
