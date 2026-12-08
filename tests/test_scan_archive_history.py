"""Verify processed publication alongside existing compound score and part exports."""

import json
import os
from subprocess import CalledProcessError

import pytest

from tests.test_archive_publication import Installation
from tests.test_document_assessment import notation, source_pdf
from tests.test_scan_page_processing import faded_music, frame

REVIEW_CONTENT = """
from django.contrib.auth import get_user_model
from apps.archive.models import ArchiveFile, ContentEdition, LogicalPage, LogicalPageRevision
from apps.archive.content_services import confirm_content, inspect_content, propose_content

file = ArchiveFile.objects.get(pk=data['file'])
actor = get_user_model().objects.get(pk=data['actor'])

def review_content(index, **identity):
    logical = LogicalPageRevision.objects.create(
        logical_page=LogicalPage.objects.create(), number=1, source_page=file.source_version.pages.get(page_index=index)
    )
    edition = ContentEdition.objects.create(arrangement_id=data['arrangement'], **identity)
    revision = propose_content(edition.pk, expected_number=0, inputs=[(logical.pk, file.pk)])
    inspection = inspect_content(revision.pk, actor=actor, expected_fingerprint=revision.fingerprint,
                                 visually_reviewed=True)
    confirm_content(inspection.pk, actor=actor)
"""


def _code(installation, source, payload):
    try:
        return installation.code(source, payload)
    except CalledProcessError as exc:
        pytest.fail(exc.stderr)


@pytest.mark.skipif(os.name != "posix", reason="Managed archive publication requires POSIX")
def test_processed_scan_preserves_confirmed_compound_exports(tmp_path):
    installation = Installation(tmp_path / "synthetic-compound-scans")
    original = source_pdf([(faded_music(), (306, 223.2)), (notation(count=14), (841.89, 1190.55))])
    raw = installation.root / "raw/correct.pdf"
    raw.write_bytes(original)
    identities = json.loads(
        _code(
            installation,
            "from pathlib import Path\n"
            "from django.conf import settings\n"
            "from tests import publication_scenario as fixture\n"
            "fixture.synthetic_pdf=lambda: (Path(settings.SOURCE_DIR)/'correct.pdf').read_bytes()\n"
            "print(json.dumps(fixture.setup(compound_title='Synthetic score and part')))",
            {},
        )
    )
    installation.worker()
    _code(
        installation,
        REVIEW_CONTENT
        + """
from uuid import uuid4
from apps.exports import snapshot_services
from apps.projects import preflight_services as preflight
from apps.projects.models import Project, ProjectParticipant, ProjectPosition

project = Project.objects.create(name='Synthetic compound score and part')
position = ProjectPosition.objects.create(project=project, order=1, arrangement_id=data['arrangement'])
review_content(0, part_id=data['parts'][0])
part = ProjectParticipant.objects.create(project=project, guest_id=uuid4(), display_name='Synthetic guest',
                                        default_part_id=data['parts'][0])
selection = dict(participant_ids=[part.pk], position_ids=[position.pk], include_content=True)
report = preflight.build_report(project.pk, **selection)
assert report.blocking == 0
snapshot_services.authorize(project.pk, **selection, token=preflight.report_token(report, actor),
                            acknowledgements=[], actor=actor, kind='FULL')
""",
        identities,
    )
    installation.worker()
    _code(
        installation,
        REVIEW_CONTENT
        + """
from apps.exports import conductor_export_services as scores
from apps.projects.conductor_services import add_conductor
from apps.projects.models import Project

review_content(1, score_role='FULL')
project = Project.objects.get()
conductor = add_conductor(
    project.pk, actor=actor, expected_revision=project.revision, display_name='Synthetic conductor'
)
report = scores.report(project.pk, conductor.pk)
assert report['cells'][0]['status'] == 'AVAILABLE'
scores.authorize(project.pk, conductor.pk, scores.token(report, actor), actor=actor)
""",
        identities,
    )
    installation.worker()
    export = installation.root / "export"
    previous = {path: path.read_bytes() for path in export.rglob("*.pdf")}
    assert len(previous) == 2
    job = json.loads(
        _code(
            installation,
            """
from django.contrib.auth import get_user_model
from apps.archive.enhancement_services import enqueue, source_file
from apps.exports.models import GenerationRun
from apps.exports.generation import verified_complete
from core.scan_enhancement import DEFAULTS

runs = list(GenerationRun.objects.select_related('snapshot', 'job'))
assert len(runs) == 2 and all(verified_complete(run) for run in runs)
pins = {run.snapshot.kind: run.snapshot.payload['cells'][0]['content']['inputs'][0] for run in runs}
assert pins['CONDUCTOR']['page_index'] == 1
assert pins['FULL']['page_index'] == 0
assert all(pin['file_id'] == data['file'] for pin in pins.values())
actor = get_user_model().objects.get(pk=data['actor'])
settings = DEFAULTS | {'deskew': False, 'pages': {'1': data['frame']}}
job = enqueue(source_file(data['file']), settings, 'Synthetic adaptive', actor=actor)
print(json.dumps(str(job.pk)))
""",
            identities | {"frame": frame(tone="adaptive", bilevel=True)},
        )
    )
    installation.worker()
    _code(
        installation,
        """
from django.core.exceptions import ValidationError
from apps.archive.models import ContentConfirmation, ContentEdition, EnhancementResult
from apps.archive.content_services import propose_content
from apps.archive.library_services import verify_publication
from apps.exports.models import GenerationRun
from apps.exports.generation import verified_complete

result = EnhancementResult.objects.get(request__job_id=data['job'])
derivative = result.derivative
assert derivative.root_kind == 'PROCESSED' and derivative.review_state == 'PENDING'
assert verify_publication(derivative)
assert derivative.derived_from_id == result.request.source_id and len(result.pages) == 2
assert result.pages[0]['geometry']['tone'] == 'adaptive'
assert result.pages[0]['geometry']['bilevel']
for edition in ContentEdition.objects.all():
    original = edition.revisions.get()
    reference = original.references.get()
    try:
        propose_content(edition.pk, expected_number=original.number,
                        inputs=[(reference.logical_page_revision_id, derivative.pk)])
    except ValidationError as error:
        assert 'byte-identical source publication' in str(error), error
    else:
        raise AssertionError('PROCESSED file accepted under CLEAN source coordinates')
    assert edition.revisions.get().pk == original.pk
assert ContentConfirmation.objects.count() == 2
assert all(verified_complete(run) for run in GenerationRun.objects.all())
""",
        {"job": job},
    )
    assert {path: path.read_bytes() for path in export.rglob("*.pdf")} == previous
    assert raw.read_bytes() == original
    assert [path.read_bytes() for path in (installation.root / "clean").rglob("*.pdf")] == [original]
