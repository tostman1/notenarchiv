"""Authenticated source, review and musical content preview routes."""

from django.urls import path

from apps.archive import music_viewer, processed_content_views
from apps.archive import preview_views as views

app_name = "archive_preview"
urlpatterns = [
    path("collection/<uuid:collection_id>/", music_viewer.collection, name="collection"),
    path("confirmed/<uuid:edition_id>/", music_viewer.confirmed, name="confirmed"),
    path("confirmed/<uuid:edition_id>/<uuid:revision_id>/", music_viewer.confirmed, name="confirmed_revision"),
    path(
        "confirmed/<uuid:edition_id>/<uuid:revision_id>/document/",
        music_viewer.confirmed_document,
        name="confirmed_document",
    ),
    path(
        "<uuid:file_id>/content/<uuid:revision_id>/confirm/",
        views.content_proposal_confirm,
        name="content_proposal_confirm",
    ),
    path("<uuid:file_id>/processed-content/", processed_content_views.propose, name="processed_proposal"),
    path(
        "<uuid:file_id>/content/<uuid:revision_id>/inspect/",
        views.content_proposal_inspect,
        name="content_proposal_inspect",
    ),
    path("<uuid:file_id>/content/<uuid:revision_id>/", views.content_proposal_viewer, name="content_proposal_viewer"),
    path(
        "<uuid:file_id>/content/<uuid:revision_id>/document/",
        views.content_proposal_document,
        name="content_proposal_document",
    ),
    path("<uuid:file_id>/regions/", views.region_sequence_viewer, name="region_sequence_viewer"),
    path("<uuid:file_id>/regions/document/", views.region_sequence_document, name="region_sequence_document"),
    path("<uuid:file_id>/", views.viewer, name="viewer"),
    path("<uuid:file_id>/document/", views.document, name="document"),
    path("<uuid:file_id>/thumbnail/<int:page>/", views.thumbnail, name="thumbnail"),
    path("<uuid:file_id>/ocr/<uuid:evidence_id>/", views.ocr_excerpt, name="ocr_excerpt"),
    path("<uuid:file_id>/region/<uuid:revision_id>/", views.region_excerpt, name="region_excerpt"),
]
