"""Use the supported worker and exact confirmed-content readers."""

import json
import os
import shutil
import sqlite3
from contextlib import closing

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
    if len(roles) == 1:
        # A direct-notes snapshot protects its file revision. Use the replacement
        # derivative after checking withdrawal and history of the original.
        _verify_direct(installation, identities, pins["score"], replacement)
        artifacts = {path: path.read_bytes() for path in export.rglob("*.pdf")}
        assert len(artifacts) == 2
        _record_restorable_history(installation, identities)
        _verify_restore(installation, tmp_path, pins["score"], artifacts)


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
from apps.archive.assessment_review import _metadata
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
    source = file.source_version.pages.get(page_index=0)
    PageRegionRevision.objects.create(
        region=PageRegion.objects.create(source_page=source),
        number=1, bounds_points=[20, 20, 280, 190], page_fingerprint=source.geometry_fingerprint,
        name='Synthetic retained source region',
    )
    selections = [{'page': 2, 'name': 'Synthetic named score'}] * (17 if data['long_score'] else 1)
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
key = ('score', edition.pk) if role == 'score' else ('part', edition.arrangement_id, edition.part_id)
assert key not in _metadata([file.derived_from_id])[0][file.derived_from_id]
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
assert key in _metadata([file.derived_from_id])[0][file.derived_from_id]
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


def _verify_direct(installation, identities, score, replacement):
    _code(
        installation,
        """
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from apps.archive.content_services import confirm_content, inspect_content
from apps.archive.models import EnhancementResult
from apps.archive.processed_content_services import propose_processed
from apps.exports import content_export_services as exports

actor = get_user_model().objects.get(pk=data['actor'])
editions = [data['score']['edition_id']]
file = EnhancementResult.objects.get(request__job_id=data['replacement']).derivative
revision = propose_processed(file.pk, editions[0], selections=[{'page': 2}],
                             expected_number=1, expected_file_revision=file.revision,
                             source_version_id=file.source_version_id, actor=actor)
inspection = inspect_content(revision.pk, actor=actor, expected_fingerprint=revision.fingerprint,
                             visually_reviewed=True)
confirm_content(inspection.pk, actor=actor)
entries = exports.report(editions)
assert entries[0]['content']['schema'].endswith('-v2')
assert entries[0]['content']['inputs'][0]['file_id'] == str(file.pk)
for policy in ('PAGES_ONCE', 'PAGES_REPEAT'):
    try:
        exports.authorize(editions, exports.token(entries, actor, policy=policy), actor, policy=policy)
    except ValidationError:
        pass
    else:
        raise AssertionError('Partial processed approval authorized whole-page expansion')
run = exports.authorize(editions, exports.token(entries, actor), actor)
assert run.snapshot.kind == 'ARCHIVE_NOTES'
assert run.snapshot.content_inputs.get().payload == entries[0]['content']
""",
        identities | {"score": score, "replacement": replacement},
    )
    installation.worker()
    _code(
        installation,
        """
from apps.exports.generation import verified_complete
from apps.exports.models import GenerationRun

direct = GenerationRun.objects.get(snapshot__kind='ARCHIVE_NOTES')
assert verified_complete(direct)
assert direct.artifacts.get().manifest['inputs'] == direct.snapshot.payload['content_editions']
""",
        {},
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
from apps.archive.assessment_review import _metadata
from apps.archive.content_contract import confirmed_content_edition
from apps.archive.content_services import propose_content
from apps.archive.models import ArchiveFile, ContentEdition
from apps.archive.services import ArchiveConflict, withdraw
from apps.exports.content_inputs import load_content

file = ArchiveFile.objects.get(pk=data['file'])
old = load_content(data['pins'])
assert file.review_state == 'CONFIRMED' and file.relative_path != old.inputs[0].relative_path
try:
    propose_content(old.edition_id, expected_number=1,
                    inputs=[(old.inputs[0].logical_page_revision_id, file.pk)])
except ValidationError as error:
    assert 'current verified publication' in error.messages[0]
else:
    raise AssertionError('New content reused a selection from a superseded publication')
assert ContentEdition.objects.get(pk=old.edition_id).revisions.count() == 1
assert load_content(data['pins']) == old
withdraw(file.pk, actor=data['actor'], expected_revision=file.revision)
assert ('score', old.edition_id) not in _metadata([file.derived_from_id])[0][file.derived_from_id]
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


def _record_restorable_history(installation, identities):
    # Synthetic source-owner setup inside this disposable installation.
    raw = installation.root / "raw/numbered/Altsax/01_Synthetic.pdf"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(source_pdf([(notation(count=3), (595.28, 841.89))]))
    _code(
        installation,
        """
from django.conf import settings
from apps.archive.inbox import Observer
from apps.archive.indexing import queue_index
from apps.archive.models import InboxWatch

settings.INBOX_ENABLED = True
InboxWatch.objects.create(relative_path='numbered/Altsax', enabled=True)
observer = Observer()
try:
    observer.tick()
finally:
    observer.close()
queue_index('numbered')
""",
        {},
    )
    installation.worker()
    _code(
        installation,
        """
from uuid import uuid4

from django.contrib.auth import get_user_model

from apps.archive.models import InboxObservation, IndexScan
from apps.catalog.models import Arrangement, PhysicalLocation, PhysicalStockItem
from apps.projects.models import Project
from apps.projects.numbered_import_confirmation import confirm_import
from apps.projects.numbered_import_decisions import capture_decisions
from apps.projects.numbered_import_snapshots import capture_proposal
from apps.projects.template_services import freeze

actor = get_user_model().objects.get(pk=data['actor'])
arrangement = Arrangement.objects.get(pk=data['arrangement'])
location = PhysicalLocation.objects.create(name='Synthetic shelf', kind='SHELF')
PhysicalStockItem.objects.create(inventory_id='SYN-RESTORE', location=location,
    work=arrangement.work, arrangement=arrangement, score_role='FULL')
assert InboxObservation.objects.filter(relative_path__endswith='01_Synthetic.pdf').exists()
scan = IndexScan.objects.get(selected_path='numbered', completed=True)
project = Project.objects.create(name='Synthetic retained import')
proposal = capture_proposal(project.pk, scan.pk, actor=actor, expected_revision=1)
decision = capture_decisions(proposal.pk, actor=actor, expected_revision=1, mode='PRESERVE',
    decisions={1: str(arrangement.pk)}, conflict_acks=set(), renumber_ack=False, excluded_evidence_ids=set())
receipt = confirm_import(project.pk, proposal.pk, decision.pk, actor=actor,
    expected_revision=1, token=uuid4(), decision_digest=decision.digest)
freeze(project.pk, name='Synthetic retained template', actor=actor,
    expected_revision=receipt.project_revision.revision)
""",
        identities,
    )


def _verify_restore(installation, tmp_path, score, artifacts):
    config = tmp_path / "backup-config"
    config.mkdir()
    image = "ghcr.io/tostman1/notenarchiv@sha256:" + "a" * 64
    (config / "configuration.yaml").write_text(f"image: {image}\n", encoding="utf-8")
    raw_backup = tmp_path / "independent-raw"
    shutil.copytree(installation.root / "raw", raw_backup)
    bundle, restored = tmp_path / "backup", tmp_path / "restored"
    installation.run(
        "manage.py",
        "backup_installation",
        str(bundle),
        "--config-dir",
        str(config),
        "--raw-backup",
        str(raw_backup),
        "--image",
        image,
        "--include-exports",
    )
    seal = (bundle / "manifest.sha256").read_text(encoding="utf-8").strip()
    installation.run("manage.py", "restore_installation", str(bundle), str(restored), "--manifest-sha256", seal)
    pin = score["inputs"][0]
    derivative = restored / "processed" / pin["relative_path"]
    assert derivative.read_bytes() == (installation.root / "processed" / pin["relative_path"]).read_bytes()
    for path, content in artifacts.items():
        assert (restored / path.relative_to(installation.root)).read_bytes() == content
    durable_tables = (
        "archive_contentedition",
        "archive_scorepreference",
        "archive_inboxwatch",
        "archive_inboxobservation",
        "catalog_physicalstockitem",
        "archive_processedpage",
        "archive_processedselection",
        "archive_pageregionrevision",
        "projects_projecttemplate",
        "projects_projectrevisionstate",
        "projects_numberedimportproposal",
        "projects_numberedimportevidence",
        "projects_numberedimportreceipt",
        "exports_generationrun",
        "exports_exportartifact",
    )
    with (
        closing(sqlite3.connect(installation.root / "data" / "archive.sqlite3")) as live,
        closing(sqlite3.connect(restored / "data" / "database.sqlite3")) as db,
    ):
        for table in durable_tables:
            query = f"SELECT * FROM {table} ORDER BY id"
            expected = live.execute(query).fetchall()
            assert expected, table
            assert db.execute(query).fetchall() == expected, table
        assert db.execute("SELECT name FROM archive_processedselection WHERE name IS NOT NULL").fetchone() == (
            "Synthetic named score",
        )
        assert db.execute("SELECT name FROM archive_pageregionrevision WHERE name IS NOT NULL").fetchone() == (
            "Synthetic retained source region",
        )
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT page.derivative_sha256 FROM archive_processedselection selection "
            "JOIN archive_processedpage page ON page.id = selection.page_id WHERE selection.id = ?",
            (pin["processed_selection_id"].replace("-", ""),),
        ).fetchone() == (pin["sha256"],)
        with pytest.raises(sqlite3.IntegrityError, match="immutable processed content"):
            db.execute("DELETE FROM archive_processedselection")
