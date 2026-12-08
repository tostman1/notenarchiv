"""Queue, generate and publish a new pending-review derivative."""

import hashlib
import os
from contextlib import ExitStack
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.archive import models as m
from apps.archive import publication, services
from apps.jobs.models import Job
from apps.jobs.services import queue
from core import files
from core.pdf.enhancement import document
from core.pdf.staging import stage_bytes
from core.scan_enhancement import algorithm_for, validate, validate_page_count


def source_file(identifier, *, using="default"):
    file = (
        m.ArchiveFile.objects.using(using)
        .select_related("publication_operation__intent", "source_version")
        .get(
            pk=identifier,
            kind="BASE",
            root_kind="CLEAN",
            publication_state="AVAILABLE",
            review_state__in=["PENDING", "APPROVAL_REQUESTED", "CONFIRMED"],
        )
    )
    services._available(file)
    return file


def enqueue(file, configuration, profile, *, actor, using="default"):
    if os.name != "posix":
        raise ValidationError("Derivative publication requires the supported archive worker.")
    validate(configuration)
    validate_page_count(configuration, len(file.source_version.page_info))
    actor = services._actor(actor, using)
    publication.verified_bytes(file.pk, using=using)
    identifier = uuid4()
    with transaction.atomic(using=using):
        if (
            not m.ArchiveFile.objects.using(using)
            .filter(pk=file.pk, revision=file.revision)
            .update(revision=F("revision"))
        ):
            raise services.ArchiveConflict()
        current = source_file(file.pk, using=using)
        job = queue.enqueue(Job.Kind.SCAN_PROCESS, {"operation_id": str(identifier)}, using=using)
        m.EnhancementRequest.objects.using(using).create(
            id=identifier,
            source=current,
            source_revision=current.revision,
            source_hash=current.sha256,
            actor=actor,
            profile=profile,
            configuration=configuration,
            algorithm=algorithm_for(configuration),
            job=job,
        )
    return job


def _current(request, using):
    try:
        file = source_file(request.source_id, using=using)
    except m.ArchiveFile.DoesNotExist as exc:
        raise services.ArchiveConflict() from exc
    if (file.sha256, file.revision, request.algorithm) != (
        request.source_hash,
        request.source_revision,
        algorithm_for(request.configuration),
    ):
        raise services.ArchiveConflict()
    return file


def run(context):
    using = context.using
    request = m.EnhancementRequest.objects.using(using).get(pk=context.payload["operation_id"], job_id=context.job_id)
    previous = m.FileOperation.objects.using(using).filter(pk=request.pk).first()
    if previous and previous.state == "APPLIED":
        publication._run(context)
        return
    file = _current(request, using)
    with ExitStack() as stack:
        roots = publication._open_roots(stack, using)
        processor = publication._processor(roots["DATA"], context.checkpoint)
        source = publication.verify_receipt_bytes(file, roots["CLEAN"], checkpoint=context.checkpoint)
        data, pages = document(processor, source, request.configuration)
        del source
        sha256 = hashlib.sha256(data).hexdigest()

        def reserve():
            _current(request, using)
            operation = m.FileOperation.objects.using(using).filter(pk=request.pk).first()
            if operation is None:
                path = f"_Ungeprueft/Bearbeitung-{request.pk.hex}.pdf"
                derivative = m.ArchiveFile.objects.using(using).create(
                    source_version=file.source_version,
                    kind="DERIVATIVE",
                    root_kind="PROCESSED",
                    relative_path=path,
                    derived_from=file,
                    processing_profile=request.profile,
                    processing_version=request.algorithm,
                    sha256=sha256,
                    byte_size=len(data),
                )
                m.EnhancementResult.objects.using(using).create(request=request, derivative=derivative, pages=pages)
                return services.plan_publication(
                    derivative.pk,
                    job_id=context.job_id,
                    target_path=path,
                    kind="DERIVATIVE",
                    operation_id=request.pk,
                    expected_revision=derivative.revision,
                    using=using,
                )
            if (operation.expected_sha256, operation.expected_size) != (sha256, len(data)):
                raise ValidationError("Regeneration differs from the planned derivative.")
            return operation

        operation = context.commit_metadata(reserve)
        target = roots["PROCESSED"]
        publication._prune_old_stages(context, operation, target)
        path = f".staging/{operation.pk.hex}/attempt-{context.attempt_number}.pdf"
        stage, inspected = stage_bytes(target, path, data, processor, context.checkpoint)
        if len(inspected.pages) != len(pages):
            files.discard_stage(target, path, files.identity(stage.info))
            raise ValidationError("Derivative page inventory changed.")
        publication.publish_stage(context, operation, target, stage, recheck=lambda: _current(request, using))
        if operation.staged_path:
            files.release_stage(target, operation.staged_path, operation.target_path)


def register():
    queue.HANDLERS[Job.Kind.SCAN_PROCESS] = queue.Handler(
        publication.validate_payload,
        run,
        idempotent=True,
        max_attempts=3,
        reconcile=publication.reconcile,
        acknowledge=publication.acknowledge,
        recover_cleanup=publication.recover_cleanup,
    )
