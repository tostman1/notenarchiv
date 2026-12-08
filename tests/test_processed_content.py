"""Use the supported worker and exact confirmed-content readers."""

import json
import os

import pytest

from tests.test_archive_publication import Installation
from tests.test_document_assessment import notation, source_pdf
from tests.test_scan_archive_history import _code
from tests.test_scan_page_processing import faded_music, frame


def _process(installation, values, tone):
    return json.loads(
        _code(
            installation,
            """
from django.contrib.auth import get_user_model
from apps.archive.enhancement_services import enqueue, source_file
from core.scan_enhancement import DEFAULTS
actor = get_user_model().objects.get(pk=data['actor'])
configuration = DEFAULTS | {'deskew': False, 'pages': data['pages']}
job = enqueue(source_file(data['file']), configuration, 'Synthetic processing', actor=actor)
print(json.dumps(str(job.pk)))
""",
            values
            | {
                "pages": {
                    "1": frame(
                        corners=((0.025, 0.045), (0.96, 0.015), (0.982, 0.97), (0.035, 0.985)),
                        tone=tone,
                        angle=2,
                        target_mm=(170, 120),
                        padding_mm=3,
                    ),
                    "2": frame(tone="gray"),
                }
            },
        )
    )


@pytest.mark.skipif(os.name != "posix", reason="Managed archive publication requires POSIX")
@pytest.mark.parametrize(
    "roles",
    [("score",), ("part", "score"), ("score", "part")],
    ids=["conductor-withdrawal", "instrumental-first", "conductor-first"],
)
def test_real_processed_content_worker_and_historical_exports(tmp_path, roles):
    installation = Installation(tmp_path / "synthetic-processed-content")
    raw = installation.root / "raw/mixed/collection.pdf"
    raw.parent.mkdir()
    original = source_pdf([(faded_music(), (306, 223.2)), (notation(count=14), (841.89, 1190.55))])
    raw.write_bytes(original)
    identities = installation.action("setup")
    installation.worker()
    _code(installation, "from apps.archive.indexing import queue_index\nqueue_index('mixed')", {})
    installation.worker()
    identities["file"] = json.loads(
        _code(
            installation,
            "from apps.archive.models import ArchiveFile\n"
            "file=ArchiveFile.objects.get(kind='BASE',source_version__source_file__relative_path='mixed/collection.pdf')\n"
            "assert file.publication_state=='AVAILABLE'\n"
            "print(json.dumps(str(file.pk)))",
            {},
        )
    )
    job = _process(installation, identities, "adaptive")
    if roles[0] == "part":
        installation.action("crash-after-link", expected=23)
        installation.recover({"job": job})
    else:
        installation.worker()
    pins = {role: _review(installation, identities, job, role, long_score=len(roles) == 1) for role in roles}
    _authorize(installation, identities, pins)
    for _ in roles:
        installation.worker()
    export = installation.root / "export"
    artifacts = {path: path.read_bytes() for path in export.rglob("*.pdf")}
    assert len(artifacts) == len(roles)
    replacement = _process(installation, identities, "normalize")
    installation.worker()
    _verify_history(installation, identities, pins, replacement)
    assert {path: path.read_bytes() for path in export.rglob("*.pdf")} == artifacts
    assert raw.read_bytes() == original
    assert sum(path.read_bytes() == original for path in (installation.root / "clean").rglob("*.pdf")) == 1


def _review(installation, identities, job, role, *, long_score):
    return json.loads(
        _code(
            installation,
            """
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from apps.archive.models import ContentEdition, EnhancementResult, PageRegion, PageRegionRevision
from apps.archive.content_contract import confirmed_content_edition
from apps.exports.content_inputs import capture_content, load_content

result = EnhancementResult.objects.get(request__job_id=data['job'])
file = result.derivative
assert result.request.job.status == 'SUCCEEDED'
assert file.review_state == 'PENDING' and file.root_kind == 'PROCESSED'
actor = get_user_model().objects.get(pk=data['actor'])
role = data['role']
identity = {'score_role': 'FULL'} if role == 'score' else {'part_id': data['parts'][0]}
edition = ContentEdition.objects.create(arrangement_id=data['arrangement'], **identity)
if role == 'part':
    source = file.source_version.pages.get(page_index=0)
    region = PageRegionRevision.objects.create(
        region=PageRegion.objects.create(source_page=source),
        number=1, bounds_points=[20, 20, 280, 190], page_fingerprint=source.geometry_fingerprint,
    )
    selections = [{'page': 1, 'map_region': str(region.pk)}, {'page': 1}]
else:
    selections = [{'page': 2}] * (17 if data['long_score'] else 1)
path = reverse('archive_preview:processed_proposal', args=[file.pk])
client = Client(enforce_csrf_checks=True, HTTP_HOST='localhost')
assert client.get(path).status_code == 302
client.force_login(actor)
form = client.get(path)
assert form.status_code == 200
payload = {'edition': edition.pk, 'expected_edition_number': 0, 'selections': json.dumps(selections),
           'expected_file_revision': file.revision, 'source_version_id': file.source_version_id}
assert client.post(path, payload).status_code == 403
protected = {'HTTP_X_CSRFTOKEN': client.cookies[settings.CSRF_COOKIE_NAME].value}
if data['long_score']:
    oversized = json.dumps([{'page': 2}] * 501)
    assert client.post(path, payload | {'selections': oversized}, **protected).status_code == 200
    assert not edition.revisions.exists()
if role == 'part':
    clipped = PageRegionRevision.objects.create(
        region=PageRegion.objects.create(source_page=source),
        number=1, bounds_points=[0, 0, 40, 40], page_fingerprint=source.geometry_fingerprint,
    )
    invalid = json.dumps([{'page': 1, 'map_region': str(clipped.pk)}])
    assert client.post(path, payload | {'selections': invalid}, **protected).status_code == 200
    assert not edition.revisions.exists()
response = client.post(path, payload, **protected)
assert response.status_code == 302
revision = edition.revisions.get()
assert response.url == reverse('archive_preview:content_proposal_viewer', args=[file.pk, revision.pk])
try:
    confirmed_content_edition(edition.pk)
except ValidationError:
    pass
else:
    raise AssertionError('The uninspected proposal became eligible')
from pypdf import PdfReader
from io import BytesIO
document = client.get(reverse('archive_preview:content_proposal_document', args=[file.pk, revision.pk]))
assert document.status_code == 200 and 'no-store' in document['Cache-Control']
preview = PdfReader(BytesIO(document.content))
assert len(preview.pages) == len(selections)
if role == 'score':
    assert abs(float(preview.pages[0].mediabox.width) - 841.89) < .001
inspect = reverse('archive_preview:content_proposal_inspect', args=[file.pk, revision.pk])
confirm = reverse('archive_preview:content_proposal_confirm', args=[file.pk, revision.pk])
assert client.post(inspect, {'fingerprint': revision.fingerprint, 'visually_reviewed': 'on'},
                   **protected).status_code == 302
inspection = revision.inspections.get()
assert client.post(confirm, {'inspection_id': inspection.pk, 'confirm': 'on'}, **protected).status_code == 302
payload = capture_content(edition.pk)
loaded = load_content(payload)
assert payload['schema'].endswith('-v2') and all(entry.processed_selection_id for entry in loaded.inputs)
assert all(entry.sha256 == file.sha256 for entry in loaded.inputs)
assert len({item.occurrence_id for item in loaded.inputs}) == len(selections)
print(json.dumps(payload))
""",
            identities | {"job": job, "role": role, "long_score": long_score},
        ).splitlines()[-1]
    )


def _authorize(installation, identities, pins):
    _code(
        installation,
        """
from uuid import uuid4
from django.contrib.auth import get_user_model
from apps.archive.content_preferences import set_content_preference
from apps.archive.score_resolver import set_score_preference
from apps.catalog.models import Arrangement
from apps.exports import conductor_export_services as scores, snapshot_services
from apps.projects import preflight_services as preflight
from apps.projects.conductor_services import add_conductor
from apps.projects.models import Project, ProjectParticipant, ProjectPosition

actor = get_user_model().objects.get(pk=data['actor'])
arrangement = Arrangement.objects.get(pk=data['arrangement'])
pins = data['pins']
project = Project.objects.create(name='Synthetic reviewed processed material')
position = ProjectPosition.objects.create(project=project, order=1, arrangement=arrangement)
if 'score' in pins:
    set_score_preference(arrangement.pk, 'FULL', pins['score']['edition_id'],
                         actor=actor, expected_revision=arrangement.revision)
    project.refresh_from_db()
    conductor = add_conductor(project.pk, actor=actor, expected_revision=project.revision, display_name='Synthetic')
if 'part' in pins:
    part = data['parts'][0]
    arrangement.refresh_from_db()
    set_content_preference(arrangement.pk, part, pins['part']['edition_id'],
                           actor=actor, expected_revision=arrangement.revision)
    person = ProjectParticipant.objects.create(project=project, guest_id=uuid4(), display_name='Synthetic',
                                               default_part_id=part)
    selection = dict(participant_ids=[person.pk], position_ids=[position.pk], include_content=True)
    report = preflight.build_report(project.pk, **selection)
    assert report.blocking == 0 and report.payload['cells'][0]['content'] == pins['part']
    snapshot_services.authorize(project.pk, **selection, token=preflight.report_token(report, actor),
                                acknowledgements=[], actor=actor, kind='FULL')
if 'score' in pins:
    report = scores.report(project.pk, conductor.pk)
    assert report['cells'][0]['content'] == pins['score']
    scores.authorize(project.pk, conductor.pk, scores.token(report, actor), actor=actor)
""",
        identities | {"pins": pins},
    )


def _verify_history(installation, identities, pins, replacement):
    _code(
        installation,
        """
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.conf import settings
from pathlib import Path
from pypdf import PdfReader
from apps.archive.models import EnhancementResult, ProcessedSelection
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.content_services import confirm_content, inspect_content
from apps.archive.processed_content_services import propose_processed
from apps.exports.content_inputs import capture_content, load_content
from apps.exports.generation import verified_complete
from apps.exports.models import GenerationRun

actor = get_user_model().objects.get(pk=data['actor'])
file = EnhancementResult.objects.get(request__job_id=data['job']).derivative
history = {role: load_content(pin) for role, pin in data['pins'].items()}
old = history['score']
assert file.review_state == 'PENDING'
assert all(item.file_id != file.pk and item.sha256 != file.sha256
           for entry in history.values() for item in entry.inputs)
runs = list(GenerationRun.objects.all())
assert len(runs) == len(history) and all(verified_complete(run) for run in runs)
conductor = next(run for run in runs if run.snapshot.kind == 'CONDUCTOR').artifacts.get()
rendered = PdfReader(Path(settings.EXPORT_DIR) / conductor.relative_path)
assert any(abs(float(page.mediabox.width) - 841.89) < .001 for page in rendered.pages)
try:
    with transaction.atomic():
        ProcessedSelection.objects.filter(pk=old.inputs[0].processed_selection_id).update(bounds_points=[0,0,1,1])
except IntegrityError:
    pass
else:
    raise AssertionError('Bulk mutation modified reviewed processed bounds')
try:
    propose_processed(file.pk, data['pins']['score']['edition_id'], selections=[{'page': 1, 'bounds': [0,0,999,999]}],
                      expected_number=1, expected_file_revision=file.revision,
                      source_version_id=file.source_version_id, actor=actor)
except (ValidationError, ValueError):
    pass
else:
    raise AssertionError('An out-of-frame region was accepted')
assert {role: load_content(pin) for role, pin in data['pins'].items()} == history
path = Path(settings.PROCESSED_DIR) / old.inputs[0].relative_path
saved = path.with_suffix('.synthetic-missing')
path.rename(saved)
try:
    for pin in data['pins'].values():
        try:
            load_content(pin)
        except ValidationError as error:
            assert 'Historical processed derivative is missing' in str(error)
        else:
            raise AssertionError('The missing derivative became eligible')
finally:
    saved.rename(path)
assert {role: load_content(pin) for role, pin in data['pins'].items()} == history
if len(history) == 2:
    edition_id = old.edition_id
    revision = propose_processed(file.pk, edition_id, selections=[{'page': 2}],
                                 expected_number=1, expected_file_revision=file.revision,
                                 source_version_id=file.source_version_id, actor=actor)
    try:
        confirmed_content_edition(edition_id)
    except ValidationError:
        pass
    else:
        raise AssertionError('The new processing revision inherited confirmation')
    inspection = inspect_content(revision.pk, actor=actor, expected_fingerprint=revision.fingerprint,
                                 visually_reviewed=True)
    confirm_content(inspection.pk, actor=actor)
    fresh = load_content(capture_content(edition_id))
    assert fresh.inputs[0].file_id == file.pk and fresh.inputs[0].sha256 == file.sha256
    assert {role: load_content(pin) for role, pin in data['pins'].items()} == history
""",
        identities | {"job": replacement, "pins": pins},
    )
    if len(pins) == 1:
        score = pins["score"]
        historical_file = score["inputs"][0]["file_id"]
        installation.action("review", identities | {"file": historical_file})
        installation.worker()
        _code(
            installation,
            """
from django.core.exceptions import ValidationError
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.models import ArchiveFile
from apps.archive.services import ArchiveConflict, withdraw
from apps.exports.content_inputs import load_content

file = ArchiveFile.objects.get(pk=data['file'])
old = load_content(data['pins'])
assert file.review_state == 'CONFIRMED' and file.relative_path != old.inputs[0].relative_path
withdraw(file.pk, actor=data['actor'], expected_revision=file.revision)
try:
    confirmed_content_edition(data['pins']['edition_id'])
except (ArchiveConflict, ValidationError):
    pass
else:
    raise AssertionError('Withdrawn derivative became eligible for new musical use')
assert load_content(data['pins']) == old
""",
            identities | {"file": historical_file, "pins": score},
        )
