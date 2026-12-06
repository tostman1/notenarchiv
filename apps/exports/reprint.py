"""Reprint exact historical sheet sets, including the original duplex backs."""

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from core import preview
from core.locking import ProcessLock
from core.pdf import Limits, Processor, Selection


def sheet_pages(manifest, numbers, *, include_shared=False):
    plan = manifest.get("print_plan")
    if not isinstance(plan, dict) or plan.get("schema") != 2 or not numbers:
        raise ValidationError(_("Keine passenden historischen Druckblätter ausgewählt."))
    requested = {f"position:{number}" for number in numbers}
    faces = plan["sheets"]
    covered = {item["piece"] for face in faces for item in face["placements"]}
    if not requested <= covered:
        raise ValidationError(_("Mindestens eine Stückposition fehlt in dieser Druckausgabe."))
    sheets = {face["sheet_number"] for face in faces if any(item["piece"] in requested for item in face["placements"])}
    selected = []
    for index, face in enumerate(faces):
        if face["sheet_number"] not in sheets:
            continue
        if not include_shared and any(item["piece"] not in requested for item in face["placements"]):
            raise ValidationError(
                _("Mindestens ein Blatt enthält weitere Inhalte. Ganze Blätter ausdrücklich bestätigen.")
            )
        selected.append(index)
    if not selected or len(faces) != manifest["page_count"]:
        raise ValidationError(_("Das historische Blattverzeichnis ist unvollständig."))
    return tuple(selected)


def extract(artifact, pages):
    file = preview.snapshot(
        settings.EXPORT_DIR,
        artifact.relative_path,
        maximum=104_857_600,
        sha256=artifact.sha256,
        size=artifact.byte_size,
    )
    root = Path(settings.DIAGNOSTIC_LOG_DIR).parent
    with ProcessLock(root / "preview-render.lock"):
        scratch = root / "preview-scratch"
        scratch.mkdir(mode=0o700, exist_ok=True)
        processor = Processor(scratch, limits=Limits(max_bytes=min(settings.PDF_MAX_BYTES, 104_857_600)))
        return processor.merge((Selection(file, pages),))
