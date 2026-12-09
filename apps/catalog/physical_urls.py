"""Physical archive routes; intentionally no deletion or printer submission."""

from django.urls import path

from apps.catalog import physical_views as views

urlpatterns = [
    path("", views.inventory, name="physical_inventory"),
    path("locations/", views.locations, name="physical_locations"),
    path("locations/new/", views.location_edit, name="physical_location_create"),
    path("locations/<uuid:record_id>/edit/", views.location_edit, name="physical_location_edit"),
    path("stock/new/", views.stock_edit, name="physical_stock_create"),
    path("stock/<uuid:record_id>/edit/", views.stock_edit, name="physical_stock_edit"),
    path("reports/", views.reports, name="physical_reports"),
]
