"""Physical-only UI inputs remain separate from digital approval."""

import pytest

from apps.catalog.forms import RecordForm
from apps.catalog.models import PhysicalLocation
from apps.catalog.physical_forms import LocationForm, PhysicalSearchForm, StockForm


@pytest.mark.django_db
def test_location_form_revision_and_self_parent_choice():
    node = PhysicalLocation.objects.create(name="Synthetic room", kind="ROOM")
    form = LocationForm(instance=node)
    assert isinstance(form, RecordForm)
    assert form.fields["expected_revision"].initial == node.revision
    assert not form.fields["parent"].queryset.filter(pk=node.pk).exists()
    assert LocationForm().fields["expected_revision"].initial == 0


@pytest.mark.django_db
def test_stock_form_explicit_quantities_and_optional_exact_document():
    form = StockForm()
    for name in ("part", "arrangement", "score_role", "content_edition", "acquisition_cost", "acquisition_date"):
        assert not form.fields[name].required
    for name in ("available_count", "missing_count", "damaged_count"):
        assert form.fields[name].min_value == 0
    assert form.fields["acquisition_date"].widget.input_type == "date"
    assert "Freigabe" in str(form.fields["content_edition"].help_text)
    assert "unbekannt" in str(form.fields["acquisition_cost"].help_text)


@pytest.mark.django_db
def test_search_rejects_invalid_location_and_unbounded_text():
    assert not PhysicalSearchForm({"location": "not-a-uuid"}).is_valid()
    assert not PhysicalSearchForm({"q": "x" * 201}).is_valid()
    form = PhysicalSearchForm({"q": "Synthetic", "location": ""})
    assert form.is_valid() and form.cleaned_data["location"] is None
