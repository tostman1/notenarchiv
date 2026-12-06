"""Real worker consumes signed historical project content, never a newer region."""

import hashlib
import json
import os

import pytest

from tests.test_archive_publication import Installation

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Actual publication requires POSIX managed-root APIs")


@pytest.mark.parametrize("mixed", [False, True], ids=["content-only", "mixed"])
def test_authorized_project_worker_retains_content_and_source_history(tmp_path, mixed):
    installation = Installation(tmp_path / "project-content-installation")
    identities = installation.action("setup")
    installation.worker()
    raw = installation.root / "raw/correct.pdf"
    original = hashlib.sha256(raw.read_bytes()).hexdigest(), raw.stat().st_mtime_ns
    if mixed:
        installation.action("review", identities)
        installation.worker()
    output = installation.code(
        "from uuid import uuid4\n"
        "from django.contrib.auth import get_user_model\n"
        "from apps.archive.models import ArchiveFile,ContentEdition,LogicalPage,LogicalPageRevision\n"
        "from apps.archive.content_services import propose_content,inspect_content,confirm_content\n"
        "from apps.archive.content_geometry_services import append_logical_page\n"
        "from apps.archive.content_preferences import set_content_preference\n"
        "from apps.catalog.models import Arrangement\n"
        "from apps.projects.models import PartOverride,Project,ProjectPosition,ProjectParticipant\n"
        "from apps.projects.preflight_services import build_report,report_token\n"
        "from apps.exports.snapshot_services import authorize\n"
        "f=ArchiveFile.objects.get(pk=data['file']); actor=get_user_model().objects.get(pk=data['actor'])\n"
        "logical=LogicalPage.objects.create()\n"
        "page=LogicalPageRevision.objects.create(logical_page=logical,number=1,source_page=f.source_version.pages.first())\n"
        "edition=ContentEdition.objects.create(arrangement_id=data['arrangement'],part_id=data['parts'][0])\n"
        "proposal=propose_content(edition.pk,expected_number=0,inputs=[(page.pk,f.pk),(page.pk,f.pk)])\n"
        "inspection=inspect_content(proposal.pk,actor=actor,expected_fingerprint=proposal.fingerprint,visually_reviewed=True)\n"
        "confirm_content(inspection.pk,actor=actor)\n"
        "arrangement=Arrangement.objects.get(pk=data['arrangement'])\n"
        "set_content_preference(arrangement.pk,edition.part_id,edition.pk,actor=actor,expected_revision=arrangement.revision)\n"
        "project=Project.objects.create(name='Synthetic content project',cover_enabled=False)\n"
        "position=ProjectPosition.objects.create(project=project,arrangement=arrangement,order=1)\n"
        "person=ProjectParticipant.objects.create(project=project,guest_id=uuid4(),"
        "display_name='Synthetic guest',default_part=edition.part)\n"
        "positions=[position.pk]\n"
        "if data['mixed']:\n"
        "    other=ProjectPosition.objects.create(project=project,arrangement=arrangement,order=2)\n"
        "    assignment=f.assignments.get(part_id=edition.part_id,state='CONFIRMED')\n"
        "    PartOverride.objects.create(project=project,position=other,participant=person,"
        "desired_part=edition.part,edition=assignment)\n"
        "    positions.append(other.pk)\n"
        "selection=dict(participant_ids=[person.pk],position_ids=positions,include_content=True)\n"
        "report=build_report(project.pk,**selection); assert report.blocking==0,report.blocking\n"
        "run=authorize(project.pk,**selection,token=report_token(report,actor),acknowledgements=[],actor=actor,kind='FULL')\n"
        "assert run.snapshot.project_content_inputs.count()==1 and run.snapshot.inputs.count()==int(data['mixed'])\n"
        "append_logical_page(logical.pk,expected_number=1,source_page_id=page.source_page_id,orientation=90)\n"
        "print('PROJECT_RESULT='+json.dumps({'run':str(run.pk),'file':str(f.pk),'mixed':data['mixed']}))",
        {**identities, "mixed": mixed},
    )
    result = json.loads(
        next(line.removeprefix("PROJECT_RESULT=") for line in output.splitlines() if line.startswith("PROJECT_RESULT="))
    )
    installation.worker()
    installation.code(
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.generation import is_complete\n"
        "from apps.archive.models import ArchiveFile\n"
        "run=GenerationRun.objects.get(pk=data['run']); assert run.job.status=='SUCCEEDED',run.job.status\n"
        "assert is_complete(run) and run.artifacts.count()==1\n"
        "assert run.snapshot.payload['schema']==3\n"
        "assert run.snapshot.payload['cells'][0]['content']['inputs'][0]['orientation']==0\n"
        "artifact=run.artifacts.get()\n"
        "assert artifact.manifest['page_count']==3+int(data['mixed'])\n"
        "music=[o for o in artifact.manifest['origins'] if o['kind']=='MUSIC']\n"
        "assert sum(len(o['pages']) for o in music)==2+int(data['mixed'])\n"
        "f=ArchiveFile.objects.get(pk=data['file'])\n"
        "assert (f.review_state=='CONFIRMED')==f.assignments.exists()==data['mixed']\n",
        result,
    )
    output = installation.code(
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.selection_services import historical_report,selection_token,authorize_selection\n"
        "old=GenerationRun.objects.get(pk=data['run']).snapshot\n"
        "positions=list(old.positions.values_list('position_id',flat=True))\n"
        "person=old.participants.get(); actor=old.actor\n"
        "report=historical_report(old.pk,[person.participant_id],positions)\n"
        "run=authorize_selection(report,selection_token(report,actor),[],actor)\n"
        "assert run.snapshot.project_content_inputs.get().payload==old.project_content_inputs.get().payload\n"
        "if data['mixed']: assert run.snapshot.inputs.get().assignment_id==old.inputs.get().assignment_id\n"
        "print(json.dumps({'excerpt':str(run.pk),'source':str(old.pk),'mixed':data['mixed']}))",
        result,
    )
    installation.worker()
    installation.code(
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.generation import verified_complete\n"
        "run=GenerationRun.objects.get(pk=data['excerpt']); assert run.job.status=='SUCCEEDED',run.job.error_code\n"
        "assert verified_complete(run) and str(run.snapshot.source_snapshot_id)==data['source']\n"
        "artifact=run.artifacts.get(); assert artifact.manifest['page_count']==2+int(data['mixed'])\n"
        "assert artifact.manifest['inputs'][0]['content']['inputs'][0]['orientation']==0\n"
        "assert [entry['sequence'] for entry in artifact.manifest['inputs'][0]['content']['inputs']]==[0,1]",
        json.loads(output),
    )
    printing = json.loads(
        installation.code(
            "from apps.exports.models import GenerationRun\n"
            "from apps.exports.print_services import authorize_print,token\n"
            "from apps.printing.models import PrintTemplate\n"
            "from core.pdf.template_settings import DEFAULTS\n"
            "old=GenerationRun.objects.get(pk=data['excerpt']).snapshot\n"
            "template=PrintTemplate.objects.create(name='Historical synthetic test',configuration=DEFAULTS)\n"
            "run=authorize_print(old.pk,token(old,old.actor,template),old.actor)\n"
            "assert run.snapshot.project_content_inputs.get().payload==old.project_content_inputs.get().payload\n"
            "if data['mixed']: assert run.snapshot.inputs.get().archive_file_id==old.inputs.get().archive_file_id\n"
            "PrintTemplate.objects.filter(pk=template.pk).update(configuration=DEFAULTS|{'sides':'DUPLEX'},revision=2)\n"
            "print(json.dumps({'print_run':str(run.pk),'reading':str(old.pk),'mixed':data['mixed']}))",
            json.loads(output),
        )
    )
    installation.worker()
    installation.code(
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.generation import verified_complete\n"
        "from core.pdf.template_settings import DEFAULTS\n"
        "run=GenerationRun.objects.get(pk=data['print_run']); assert verified_complete(run),run.job.error_code\n"
        "assert str(run.snapshot.source_snapshot_id)==data['reading']\n"
        "artifact=run.artifacts.get(); plan=artifact.manifest['print_plan']\n"
        "assert plan['template']==DEFAULTS and run.snapshot.payload['print_template']['revision']==1\n"
        "assert [slot['page'] for side in plan['sheets'] for slot in side['slots'] if slot['page']]"
        "==list(range(1,3+int(data['mixed'])))\n",
        printing,
    )
    assert (hashlib.sha256(raw.read_bytes()).hexdigest(), raw.stat().st_mtime_ns) == original
