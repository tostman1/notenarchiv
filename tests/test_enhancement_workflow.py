"""Verify a read-only comparison and real separate worker publication."""

import json
import os

import pytest
from django.urls import reverse

from apps.archive.models import EnhancementProfile
from core.scan_enhancement import DEFAULTS
from tests.test_archive_publication import installation as _installation
from tests.test_editions import edition_inputs as _fixture
from tests.test_scan_page_processing import frame

edition_inputs = _fixture
installation = _installation


def test_comparison_and_profile_reuse_never_change_archive(edition_inputs, client, settings, tmp_path):
    actor, _, _, source, *_ = edition_inputs
    settings.DIAGNOSTIC_LOG_DIR = tmp_path / "logs"
    url = reverse("archive_enhancement", args=[source.pk])
    assert client.get(url).status_code == 302
    client.force_login(actor)
    original = settings.CURATED_DIR / source.relative_path
    before = original.read_bytes(), original.stat().st_mtime_ns
    fields = {k: v for k, v in DEFAULTS.items() if v is not None and v is not False}
    fields.update(revision=source.revision, page_number=1)
    response = client.post(url, fields | {"action": "compare"})
    assert response.status_code == 200 and response.context["compare"]["before"]
    assert response.context["compare"]["after"] and response.context["compare"]["warnings"]
    response = client.post(url, fields | {"action": "profile", "name": "Synthetic profile"})
    assert response.status_code == 302
    profile = EnhancementProfile.objects.get()
    assert client.get(response["Location"]).context["form"].initial["max_skew"] == 3
    assert profile.configuration == DEFAULTS
    assert (original.read_bytes(), original.stat().st_mtime_ns) == before
    assert not source.derivatives.exists()

    fields["pages"] = json.dumps({"1": frame(tone="adaptive", bilevel=True)})
    advanced = client.post(url, fields | {"action": "compare"})
    assert advanced.status_code == 200
    result = advanced.context["compare"]
    assert result["receipt"]["algorithm"] == "reviewed-scan-pages-v1"
    assert result["receipt"]["source_sha256"] == source.sha256
    assert result["receipt"]["geometry"]["tone"] == "adaptive"
    assert b"scan-preview-receipt" in advanced.content


@pytest.mark.skipif(os.name != "posix", reason="Managed PROCESSED publication requires POSIX")
@pytest.mark.parametrize(
    ("interrupt", "adaptive"),
    [(False, False), (True, False), (False, True)],
    ids=["normal", "recovered-after-link", "adaptive-page"],
)
def test_worker_derivative_stays_pending_until_exact_visual_review(installation, interrupt, adaptive):
    identities = installation.action("setup")
    installation.worker()
    raw = installation.root / "raw" / "correct.pdf"
    clean = list((installation.root / "clean").rglob("*.pdf"))
    assert clean
    versioned = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in [raw, *clean]}
    request = json.loads(
        installation.code(
            "from django.contrib.auth import get_user_model\n"
            "from apps.archive.enhancement_services import enqueue,source_file\n"
            "from core.scan_enhancement import DEFAULTS\n"
            "actor=get_user_model().objects.get(pk=data['actor'])\n"
            "configuration=DEFAULTS | data['configuration']\n"
            "job=enqueue(source_file(data['file']),configuration,'Synthetic profile',actor=actor)\n"
            "print(json.dumps({**data,'scan':str(job.pk)}))",
            identities | {"configuration": {"pages": {"1": frame(tone="adaptive", bilevel=True)}} if adaptive else {}},
        )
    )
    if interrupt:
        installation.action("crash-after-link", expected=23)
        installation.recover({"job": request["scan"]})
    else:
        installation.worker()
    result = json.loads(
        installation.code(
            "from django.contrib.auth import get_user_model\n"
            "from apps.archive.models import ArchiveFile,EnhancementResult\n"
            "from apps.archive import publication,services\n"
            "result=EnhancementResult.objects.get(request__job_id=data['scan']); file=result.derivative\n"
            "assert result.request.job.status=='SUCCEEDED',result.request.job.error_code\n"
            "assert (file.root_kind,file.review_state,file.publication_state)==('PROCESSED','PENDING','AVAILABLE')\n"
            "assert not file.assignments.exists() and not ArchiveFile.objects.usable().filter(pk=file.pk).exists()\n"
            "assert file.derived_from_id==result.request.source_id and len(result.pages)==1\n"
            "if data['configuration']:\n"
            "    assert file.processing_version=='reviewed-scan-pages-v1'\n"
            "    assert result.pages[0]['geometry']['tone']=='adaptive' and result.pages[0]['geometry']['bilevel']\n"
            "actor=get_user_model().objects.get(pk=data['actor'])\n"
            "proposal=services.create_proposal(file.pk,arrangement_id=data['arrangement'],part_ids=[data['parts'][0]],"
            "actor=actor,expected_revision=file.revision)\n"
            "file.refresh_from_db()\n"
            "services.record_inspection(proposal.pk,actor=actor,inspected_sha256=file.sha256,explicit=True,"
            "expected_revision=file.revision)\n"
            "file.refresh_from_db()\n"
            "job=publication.queue_canonical(proposal.pk,actor=actor,expected_revision=file.revision)\n"
            "print(json.dumps({'derivative':str(file.pk),'approval':str(job.pk)}))",
            request,
        )
    )
    installation.worker()
    installation.code(
        "from apps.archive.models import ArchiveFile\n"
        "from apps.archive.library_services import verify_file\n"
        "file=ArchiveFile.objects.usable().get(pk=data['derivative']); assert verify_file(file)\n"
        "assert file.review_state=='CONFIRMED' and file.assignments.count()==1",
        result,
    )
    assert all((path.read_bytes(), path.stat().st_mtime_ns) == identity for path, identity in versioned.items())
