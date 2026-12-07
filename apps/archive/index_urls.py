from django.urls import path

from apps.archive import assessment_views, enhancement_views
from apps.archive import index_views as views
from apps.archive.batch_views import approve
from apps.archive.ocr_batch_views import start as ocr_batch_start
from apps.archive.review_views import detail

urlpatterns = [
    path("index/", views.overview, name="archive_index"),
    path("index/start/", views.start, name="archive_index_start"),
    path("index/folders/<uuid:folder_id>/", views.folder_detail, name="archive_index_folder"),
    path("review/", views.review_queue, name="archive_review_queue"),
    path("review/batch/", approve, name="archive_review_batch"),
    path("review/ocr/", ocr_batch_start, name="archive_ocr_batch"),
    path("review/<uuid:file_id>/", detail, name="archive_review_detail"),
    path("review/<uuid:file_id>/assessment/", assessment_views.detail, name="archive_assessment"),
    path("enhancement/", enhancement_views.listing, name="archive_enhancement_list"),
    path("enhancement/<uuid:file_id>/", enhancement_views.editor, name="archive_enhancement"),
]
