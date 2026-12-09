from django.urls import path

from apps.archive import inbox_views as views

urlpatterns = [
    path("inbox/", views.list_view, name="archive_inbox"),
    path("inbox/new/", views.create, name="archive_inbox_create"),
    path("inbox/<uuid:watch_id>/edit/", views.update, name="archive_inbox_update"),
    path("inbox/<uuid:watch_id>/history/", views.history, name="archive_inbox_history"),
]
