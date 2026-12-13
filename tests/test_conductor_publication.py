"""Typed conductor publication at the real immutable SQLite model boundary."""

import os
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.urls import reverse

from apps.exports import generation
from apps.exports.conductor_export_services import authorize, report, token
from apps.exports.models import (
    ExportArtifact,
    ExportCompletion,
    ExportPublication,
    ExportStage,
    GenerationRun,
    GenerationSnapshot,
)
from apps.jobs.models import Job, OperationIntent
from apps.projects.conductor_services import add_conductor
from apps.projects.models import Project, ProjectParticipant, ProjectPosition
from apps.projects.preflight_services import fingerprint


@pytest.fixture
def conductor_run():
    actor = get_user_model().objects.create_user(username="synthetic-publication", is_staff=True)
    project = Project.objects.create(name="Synthetic score publication")
    ProjectPosition.objects.create(project=project, order=1)
    conductor = add_conductor(
        project.pk, actor=actor, expected_revision=project.revision, display_name="Synthetic conductor"
    )
    payload = report(project.pk, conductor.pk)
    return authorize(project.pk, conductor.pk, token(payload, actor), actor=actor), conductor


def context_for(run):
    return SimpleNamespace(job_id=run.job_id, commit_metadata=lambda operation: operation())


@pytest.mark.django_db
def test_conductor_result_identifies_its_scope_and_returns_to_project(conductor_run, client):
    run, conductor = conductor_run
    client.force_login(run.snapshot.actor)
    response = client.get(reverse("generation_detail", args=[run.pk]))
    body = response.content.decode()
    assert response.status_code == 200
    assert "<h1>Partituren für die musikalische Leitung</h1>" in body
    assert "Synthetic conductor" in body
    assert reverse("project_scores", args=[conductor.project_id]) in body


def record_stage(publication):
    snapshot = publication.run.snapshot
    return ExportStage.objects.create(
        publication=publication,
        attempt=1,
        sha256="a" * 64,
        byte_size=42,
        manifest={
            "snapshot_id": str(snapshot.pk),
            "snapshot_sha256": snapshot.sha256,
            "participant_id": None,
            "conductor_id": str(publication.conductor_id),
        },
    )


@pytest.mark.django_db
@pytest.mark.parametrize("variant", ["READING", "PRINT"])
def test_conductor_publication_stage_acknowledgement_completion_and_replay(conductor_run, variant):
    run, conductor = conductor_run
    if variant == "PRINT":
        actor = run.snapshot.actor
        payload = report(conductor.project_id, conductor.pk)
        run = authorize(conductor.project_id, conductor.pk, token(payload, actor), actor=actor, output_variant=variant)
    person = run.snapshot.payload["participants"][0]
    context = context_for(run)
    publication = generation._plan(context, run.snapshot, person)
    assert publication.participant_id is None and publication.conductor_id == conductor.pk
    assert "/Dirigenten/Dirigent-" in publication.relative_path
    assert generation._plan(context, run.snapshot, person).pk == publication.pk
    stage = (
        record_stage(publication)
        if variant == "READING"
        else ExportStage.objects.create(
            publication=publication,
            attempt=1,
            sha256="b" * 64,
            byte_size=42,
            manifest={
                "snapshot_id": str(run.snapshot_id),
                "snapshot_sha256": run.snapshot.sha256,
                "participant_id": None,
                "conductor_id": str(conductor.pk),
                "page_count": 1,
                "print_plan": {"schema": 1, "sheets": [{"sheet": 1}], "template": None},
            },
        )
    )
    intent = OperationIntent.objects.create(
        job=run.job,
        key=generation.effect_key(publication),
        attempt=1,
        payload={"publication": str(publication.pk)},
        result=stage.receipt,
        state="APPLIED",
    )
    assert intent.key == "artifact:conductor:" + conductor.pk.hex
    generation.acknowledge(context, intent)
    generation.acknowledge(context, intent)
    artifact = run.artifacts.get()
    assert artifact.conductor_id == conductor.pk and artifact.participant_id is None
    assert artifact.variant == variant
    assert artifact.manifest == stage.manifest
    assert generation._publication(context, intent) == (publication, stage)
    final = generation.inventory(run)
    assert final[0]["participant"] is None and final[0]["conductor"] == str(conductor.pk)
    ExportCompletion.objects.create(run=run, inventory=final, sha256=fingerprint(final))
    Job.objects.filter(pk=run.job_id).update(status="SUCCEEDED")
    run.job.refresh_from_db()
    assert generation.is_complete(run)
    with (
        pytest.raises(IntegrityError, match="immutable export history"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute("UPDATE exports_exportartifact SET byte_size=byte_size WHERE id=%s", [artifact.pk.hex])
    assert not ProjectParticipant.objects.filter(project=conductor.project).exists()

    # Reuse existing artifacts by their typed identity without touching managed writes.
    class ReadOnlyEvidence:
        def exists(self, path):
            return False

    from unittest.mock import patch

    with patch.object(generation.files, "verify_published") as verify:
        assert generation._existing(publication, ReadOnlyEvidence(), lambda: None).pk == artifact.pk
        verify.assert_called_once()


@pytest.mark.django_db
def test_publication_rejects_unpinned_missing_and_musician_identities(conductor_run):
    run, conductor = conductor_run
    conductor.project.refresh_from_db()
    other = add_conductor(
        conductor.project_id,
        actor=run.snapshot.actor,
        expected_revision=conductor.project.revision,
        display_name="Other synthetic conductor",
    )
    for identity in ({}, {"conductor": other}, {"participant_id": conductor.pk}):
        with pytest.raises(ValidationError):
            ExportPublication.objects.create(run=run, relative_path="invalid.pdf", **identity)
    publication = generation._plan(context_for(run), run.snapshot, run.snapshot.payload["participants"][0])
    stage = record_stage(publication)
    for updates in ({"conductor_id": str(other.pk)}, {"participant_id": str(conductor.pk)}, {"conductor_id": None}):
        with pytest.raises(ValidationError, match="Stage manifest"):
            ExportStage.objects.create(
                publication=publication,
                attempt=2,
                sha256=stage.sha256,
                byte_size=stage.byte_size,
                manifest={**stage.manifest, **updates},
            )
    intent = OperationIntent.objects.create(
        job=run.job,
        key="artifact:contents",
        attempt=1,
        payload={"publication": str(publication.pk)},
        result=stage.receipt,
        state="APPLIED",
    )
    with pytest.raises(ValidationError, match="publication key"):
        generation.acknowledge(context_for(run), intent)
    assert not ExportArtifact.objects.filter(run=run).exists()


@pytest.mark.django_db
def test_conductor_output_sqlite_guards_and_exclusive_identity(conductor_run):
    run, conductor = conductor_run
    publication = generation._plan(context_for(run), run.snapshot, run.snapshot.payload["participants"][0])
    stage = record_stage(publication)
    for table, pk in (("exports_exportpublication", publication.pk), ("exports_exportstage", stage.pk)):
        with (
            pytest.raises(IntegrityError, match="immutable export history"),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute(f"UPDATE {table} SET created_at=created_at WHERE id=%s", [pk.hex])
    # A raw insert cannot introduce simultaneous musician and conductor recipients.
    with pytest.raises(IntegrityError), transaction.atomic():
        ExportPublication.objects.bulk_create(
            [ExportPublication(run=run, conductor=conductor, participant_id=conductor.pk, relative_path="both.pdf")]
        )


@pytest.mark.django_db
def test_shared_output_identity_and_legacy_manifest_remain_compatible(conductor_run):
    conductor_generation, conductor = conductor_run
    payload = {
        **conductor_generation.snapshot.payload,
        "schema": 1,
        "participants": [],
        "cells": [],
    }
    snapshot = GenerationSnapshot.objects.create(
        project=conductor.project,
        project_revision=payload["revision"],
        actor=conductor_generation.snapshot.actor,
        kind="CONTENTS",
        payload=payload,
        sha256=fingerprint(payload),
        preflight_sha256=fingerprint(payload),
    )
    job = Job.objects.create(kind="GENERATE", payload={"snapshot_id": str(snapshot.pk), "sha256": snapshot.sha256})
    run = GenerationRun.objects.create(snapshot=snapshot, job=job)
    publication = generation._plan(context_for(run), snapshot, generation.targets(snapshot)[0])
    assert publication.participant_id is None and publication.conductor_id is None
    assert generation.effect_key(publication) == "artifact:contents"
    with pytest.raises(ValidationError, match="not authorized"):
        ExportPublication.objects.create(run=run, conductor=conductor, relative_path="invalid-conductor.pdf")
    stage = ExportStage.objects.create(
        publication=publication,
        attempt=1,
        sha256="c" * 64,
        byte_size=42,
        manifest={"snapshot_id": str(snapshot.pk), "snapshot_sha256": snapshot.sha256, "participant_id": None},
    )
    intent = OperationIntent.objects.create(
        job=job,
        key=publication.effect_key,
        attempt=1,
        payload={"publication": str(publication.pk)},
        result=stage.receipt,
        state="APPLIED",
    )
    generation.acknowledge(context_for(run), intent)
    assert "conductor" not in generation.inventory(run)[0]


@pytest.mark.django_db(transaction=True)
def test_publication_upgrade_preserves_retained_artifacts_and_guards():
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    previous = [node for node in latest if node[0] != "exports"] + [("exports", "0017_conductor_pin_guards")]
    try:
        executor.migrate(previous)
        historical = executor.loader.project_state(previous).apps
        actor = historical.get_model("auth", "User").objects.create(username="synthetic-upgrade")
        project = historical.get_model("projects", "Project").objects.create(name="Synthetic retained contents")
        snapshot = historical.get_model("exports", "GenerationSnapshot").objects.create(
            project=project,
            project_revision=1,
            kind="CONTENTS",
            actor=actor,
            payload={"participants": [], "cells": []},
            sha256="d" * 64,
            preflight_sha256="d" * 64,
        )
        job = historical.get_model("jobs", "Job").objects.create(kind="GENERATE")
        run = historical.get_model("exports", "GenerationRun").objects.create(snapshot=snapshot, job=job)
        publication = historical.get_model("exports", "ExportPublication").objects.create(
            run=run, relative_path="retained/contents.pdf"
        )
        manifest = {"snapshot_id": str(snapshot.pk), "snapshot_sha256": snapshot.sha256, "participant_id": None}
        stage = historical.get_model("exports", "ExportStage").objects.create(
            publication=publication,
            attempt=1,
            sha256="e" * 64,
            byte_size=42,
            manifest=manifest,
        )
        intent = historical.get_model("jobs", "OperationIntent").objects.create(
            job=job,
            key="artifact:contents",
            attempt=1,
            state="APPLIED",
        )
        artifact = historical.get_model("exports", "ExportArtifact").objects.create(
            run=run,
            intent=intent,
            relative_path=publication.relative_path,
            sha256=stage.sha256,
            byte_size=stage.byte_size,
            manifest=manifest,
        )
        MigrationExecutor(connection).migrate(latest)
        retained = ExportArtifact.objects.get(pk=artifact.pk)
        assert retained.conductor_id is None and retained.participant_id is None
        assert (retained.relative_path, retained.sha256, retained.byte_size, retained.manifest) == (
            publication.relative_path,
            stage.sha256,
            stage.byte_size,
            manifest,
        )
        for table, pk in (("exports_exportartifact", artifact.pk), ("exports_exportpublication", publication.pk)):
            with (
                pytest.raises(IntegrityError, match="immutable export history"),
                transaction.atomic(),
                connection.cursor() as cursor,
            ):
                cursor.execute(f"UPDATE {table} SET created_at=created_at WHERE id=%s", [pk.hex])
    finally:
        MigrationExecutor(connection).migrate(latest)


@pytest.mark.skipif(os.name != "posix", reason="Managed publication remains gated on Windows")
@pytest.mark.parametrize("variant", ["READING", "PRINT", "FORSCORE"])
def test_real_conductor_worker_publishes_confirmed_scores_and_reopens_complete(tmp_path, variant):
    from tests.test_archive_publication import Installation

    installation = Installation(tmp_path / "synthetic-conductor-worker")
    ids = installation.action("setup")
    installation.worker()
    ids = installation.action("review", ids)
    installation.worker()
    installation.code(
        "from django.contrib.auth import get_user_model\n"
        "from apps.archive.models import ArchiveFile,ContentEdition,LogicalPage,LogicalPageRevision\n"
        "from apps.archive.content_services import propose_content,inspect_content,confirm_content\n"
        "from apps.projects.models import Project,ProjectPosition\n"
        "from apps.projects.conductor_services import add_conductor\n"
        "from apps.exports.conductor_export_services import report,token,authorize\n"
        "actor=get_user_model().objects.get(pk=data['actor'])\n"
        "file=ArchiveFile.objects.get(pk=data['file'])\n"
        "page=LogicalPageRevision.objects.create(logical_page=LogicalPage.objects.create(),number=1,"
        "source_page=file.source_version.pages.first())\n"
        "edition=ContentEdition.objects.create(arrangement_id=file.arrangement_id,score_role='FULL')\n"
        "revision=propose_content(edition.pk,expected_number=0,inputs=[(page.pk,file.pk)])\n"
        "inspection=inspect_content(revision.pk,actor=actor,expected_fingerprint=revision.fingerprint,"
        "visually_reviewed=True)\n"
        "confirm_content(inspection.pk,actor=actor)\n"
        "project=Project.objects.create(name='Synthetic conductor worker')\n"
        "ProjectPosition.objects.create(project=project,order=1,arrangement_id=file.arrangement_id)\n"
        "conductor=add_conductor(project.pk,actor=actor,expected_revision=project.revision,"
        "display_name='Synthetic conductor')\n"
        "payload=report(project.pk,conductor.pk)\n"
        "assert payload['cells'][0]['status']=='AVAILABLE'\n"
        "authorize(project.pk,conductor.pk,token(payload,actor),actor=actor,output_variant=data['variant'])\n",
        {**ids, "variant": variant},
    )
    before = (installation.root / "raw" / "correct.pdf").read_bytes()
    installation.worker()
    installation.code(
        "from apps.exports.models import GenerationRun\n"
        "from apps.exports.generation import verified_complete,inventory\n"
        "from apps.projects.models import ProjectParticipant\n"
        "run=GenerationRun.objects.get(snapshot__kind='CONDUCTOR')\n"
        "assert run.job.status=='SUCCEEDED',(run.job.status,run.job.error_code)\n"
        "assert verified_complete(run)\n"
        "artifact=run.artifacts.get();publication=run.publications.get()\n"
        "assert artifact.conductor_id==publication.conductor_id and artifact.participant_id is None\n"
        "assert artifact.manifest['conductor_id']==str(artifact.conductor_id)\n"
        "assert artifact.intent.key=='artifact:conductor:'+artifact.conductor_id.hex\n"
        "assert inventory(run)==run.completion.inventory\n"
        "assert not ProjectParticipant.objects.filter(project_id=run.snapshot.project_id).exists()\n"
        "if artifact.variant=='PRINT':\n"
        " assert artifact.manifest['print_plan']['schema']==1\n"
        " assert len(artifact.manifest['print_plan']['sheets'])==artifact.manifest['page_count']\n"
        "from io import BytesIO\n"
        "from pathlib import Path\n"
        "from django.conf import settings\n"
        "from pypdf import PdfReader\n"
        "from apps.exports.reprint import extract,historical_score_pages,sheet_pages\n"
        "published=Path(settings.EXPORT_DIR)/artifact.relative_path\n"
        "original=published.read_bytes()\n"
        "if artifact.variant=='FORSCORE':\n"
        " from zipfile import ZipFile\n"
        " with ZipFile(BytesIO(original)) as archive:\n"
        "  assert archive.testzip() is None\n"
        "  filename,=artifact.manifest['documents']\n"
        "  assert artifact.manifest['documents'][filename]['music']['score_role']=='FULL'\n"
        "  assert len(PdfReader(BytesIO(archive.read(filename))).pages)==1\n"
        " sys.exit(0)\n"
        "pages=historical_score_pages(artifact.manifest,[1])\n"
        "excerpt=extract(artifact,pages)\n"
        "source=PdfReader(BytesIO(original));selected=PdfReader(BytesIO(excerpt))\n"
        "assert len(selected.pages)==1\n"
        "assert list(selected.pages[0].mediabox)==list(source.pages[0].mediabox)\n"
        "assert list(selected.pages[0].cropbox)==list(source.pages[0].cropbox)\n"
        "assert selected.pages[0].rotation==source.pages[0].rotation\n"
        "assert published.read_bytes()==original\n"
        "if artifact.variant=='READING':\n"
        " from django.contrib.auth import get_user_model\n"
        " from apps.exports.score_movement_services import record,select\n"
        " actor=get_user_model().objects.get(pk=run.snapshot.actor_id)\n"
        " movement=record(artifact.pk,actor=actor,label='Synthetic movement I',pages=[1],visually_reviewed=True)\n"
        " assert select(artifact.pk,[movement.pk])==(0,)\n"
        " assert extract(artifact,select(artifact.pk,[movement.pk]))==excerpt\n"
        " assert published.read_bytes()==original\n"
        "if artifact.variant=='PRINT':\n"
        " assert sheet_pages(artifact.manifest,[1])==tuple(range(artifact.manifest['page_count']))\n",
        {},
    )
    installation.worker()
    if variant == "PRINT":
        installation.code(
            "from django.contrib.auth import get_user_model\n"
            "from apps.archive.models import ContentEdition\n"
            "from apps.archive.content_services import propose_content,inspect_content,confirm_content\n"
            "from apps.exports.models import GenerationRun\n"
            "from apps.exports.conductor_export_services import report,token,authorize\n"
            "import hashlib,json\n"
            "from pathlib import Path\n"
            "from django.conf import settings\n"
            "old=GenerationRun.objects.get(snapshot__kind='CONDUCTOR')\n"
            "artifact=old.artifacts.get()\n"
            "proof={'sha256':artifact.sha256,'bytes_hash':hashlib.sha256((Path(settings.EXPORT_DIR)/artifact.relative_path).read_bytes()).hexdigest(),"
            "'pins':list(old.snapshot.conductor_inputs.order_by('position_id').values_list('payload',flat=True))}\n"
            "(Path(settings.EXPORT_DIR)/'history-proof.json').write_text(json.dumps(proof),encoding='utf-8')\n"
            "actor=get_user_model().objects.get(pk=old.snapshot.actor_id)\n"
            "edition=ContentEdition.objects.get(pk=old.snapshot.payload['cells'][0]['content']['edition_id'])\n"
            "latest=edition.revisions.order_by('-number').first()\n"
            "refs=list(latest.references.order_by('sequence'))\n"
            "revision=propose_content(edition.pk,expected_number=latest.number,"
            "inputs=[(ref.logical_page_revision_id,ref.archive_file_id) for ref in refs])\n"
            "inspection=inspect_content(revision.pk,actor=actor,expected_fingerprint=revision.fingerprint,"
            "visually_reviewed=True)\n"
            "confirm_content(inspection.pk,actor=actor)\n"
            "conductor=old.snapshot.payload['participants'][0]['id']\n"
            "payload=report(old.snapshot.project_id,conductor)\n"
            "authorize(old.snapshot.project_id,conductor,token(payload,actor),actor=actor,output_variant='PRINT')\n",
            {},
        )
        installation.worker()
        installation.code(
            "from pathlib import Path\n"
            "from django.conf import settings\n"
            "from apps.exports.models import GenerationRun\n"
            "from apps.exports.generation import verified_complete\n"
            "from apps.exports.reprint import replacement_for,extract\n"
            "import hashlib,json\n"
            "runs=list(GenerationRun.objects.filter(snapshot__kind='CONDUCTOR').order_by('created_at','pk'))\n"
            "assert len(runs)==2 and all(verified_complete(run) for run in runs)\n"
            "original,newer=[run.artifacts.get() for run in runs]\n"
            "path=Path(settings.EXPORT_DIR)/original.relative_path\n"
            "before=path.read_bytes()\n"
            "proof=json.loads((Path(settings.EXPORT_DIR)/'history-proof.json').read_text(encoding='utf-8'))\n"
            "assert original.sha256==proof['sha256']\n"
            "assert hashlib.sha256(before).hexdigest()==proof['bytes_hash']\n"
            "pins=original.run.snapshot.conductor_inputs.order_by('position_id').values_list('payload',flat=True)\n"
            "assert list(pins)==proof['pins']\n"
            "pages=replacement_for(original,newer,1)\n"
            "assert pages==(0,)\n"
            "assert extract(newer,pages)\n"
            "assert path.read_bytes()==before\n"
            "assert original.run.snapshot.payload['cells'][0]['content']['revision_id']"
            "!=newer.run.snapshot.payload['cells'][0]['content']['revision_id']\n",
            {},
        )
    assert (installation.root / "raw" / "correct.pdf").read_bytes() == before
    pattern = "*.zip" if variant == "FORSCORE" else "*.pdf"
    assert len([p for p in (installation.root / "export").rglob(pattern) if ".staging" not in p.parts]) == (
        2 if variant == "PRINT" else 1
    )
    assert not list((installation.root / "export" / ".staging").rglob(pattern))
