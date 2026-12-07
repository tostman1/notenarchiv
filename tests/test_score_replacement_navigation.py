"""Conductor incompatibility alternatives never enter musician-only excerpts."""

from types import SimpleNamespace
from uuid import uuid4

from django.template.loader import render_to_string
from django.urls import reverse


def test_incompatible_conductor_output_links_to_exact_artifact_viewer():
    artifact = SimpleNamespace(pk=uuid4())
    candidate = SimpleNamespace(pk=uuid4(), conductor_id=uuid4(), run=SimpleNamespace(snapshot_id=uuid4()))
    html = render_to_string("exports/replacement.html", {"artifact": artifact, "candidate": candidate})
    assert reverse("generation_preview", args=[candidate.pk]) in html
    assert reverse("historical_excerpt", args=[candidate.run.snapshot_id]) not in html


def test_incompatible_musician_output_keeps_existing_excerpt_route():
    artifact = SimpleNamespace(pk=uuid4())
    candidate = SimpleNamespace(pk=uuid4(), conductor_id=None, run=SimpleNamespace(snapshot_id=uuid4()))
    html = render_to_string("exports/replacement.html", {"artifact": artifact, "candidate": candidate})
    assert reverse("historical_excerpt", args=[candidate.run.snapshot_id]) in html
