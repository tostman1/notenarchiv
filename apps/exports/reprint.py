"""Reprint exact historical sheet sets, including the original duplex backs."""

from itertools import islice
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from core import preview
from core.locking import ProcessLock
from core.pdf import Limits, Processor, Selection
from core.pdf.layout import EPSILON


def sheet_pages(manifest, numbers, *, include_shared=False):
    plan = manifest.get("print_plan")
    if not isinstance(plan, dict) or plan.get("schema") not in {1, 2} or not numbers:
        raise ValidationError(_("Keine passenden historischen Druckblätter ausgewählt."))
    requested = {f"position:{number}" for number in numbers}
    faces = plan["sheets"]
    if plan["schema"] == 1:
        # The original-size planner records independent simplex sheets, not
        # inferred duplex pairs. Each recorded sheet is one output PDF page.
        if len(faces) != manifest["page_count"]:
            raise ValidationError(_("Das historische Blattverzeichnis ist unvollständig."))
        covered = {item["piece"] for face in faces for item in face["placements"]}
        if not requested <= covered:
            raise ValidationError(_("Mindestens eine Stückposition fehlt in dieser Druckausgabe."))
        selected = []
        for index, face in enumerate(faces):
            if not any(item["piece"] in requested for item in face["placements"]):
                continue
            if not include_shared and any(item["piece"] not in requested for item in face["placements"]):
                raise ValidationError(_("Ganze Blätter mit weiteren Inhalten ausdrücklich bestätigen."))
            selected.append(index)
        return tuple(selected)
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


def historical_score_pages(manifest, numbers):
    """Select exact artifact pages, never current editions or inferred sheets."""
    if manifest.get("kind") != "CONDUCTOR":
        raise ValidationError(_("Diese Auswahl ist nur für historische Dirigentenausgaben verfügbar."))
    count = manifest.get("page_count")
    if type(count) is not int or not 1 <= count <= 1000:
        raise ValidationError(_("Das historische Seitenverzeichnis ist ungültig."))
    values = list(islice(numbers, count + 1))
    if not 1 <= len(values) <= count or any(type(value) is not int or not 1 <= value <= count for value in values):
        raise ValidationError(_("Historische Seiten liegen außerhalb dieser Ausgabe."))
    if len(set(values)) != len(values) or values != sorted(values):
        raise ValidationError(_("Historische Seiten einmalig in Originalreihenfolge auswählen."))
    return tuple(value - 1 for value in values)


def _replacement_signature(plan, indices):
    faces = [plan["sheets"][index] for index in indices]
    numbers = sorted({face["sheet_number"] for face in faces})
    if plan["template"]["sides"] == "DUPLEX" and len(faces) != 2 * len(numbers):
        raise ValueError("Both original duplex faces are required.")
    if numbers != list(range(numbers[0], numbers[-1] + 1)):
        raise ValueError("Only consecutive independent sheets can be replaced.")
    placed = sorted(item["page"] for face in faces for item in face["placements"])
    if len(placed) != len(set(placed)):
        raise ValueError("Logical pages must occur exactly once.")
    ranks = {number: rank for rank, number in enumerate(placed)}
    signature = []
    for face in faces:
        placements = face["placements"]
        slots = face["slots"]
        if sum(slot["page"] is not None for slot in slots) != len(placements):
            raise ValueError("The sheet must account for each music page.")
        if any(item["kind"] != "MUSIC" for item in placements):
            raise ValueError("Both outputs must contain confirmed music.")
        signature.append(
            (
                face["face"],
                face["media_box"],
                face["crop_box"],
                face["rotation"],
                face["user_unit"],
                face["printable"],
                face["marks"],
                [
                    (
                        slot["row"],
                        slot["column"],
                        slot["box"],
                        slot["fit_area"],
                        None if slot["page"] is None else slot["page"] % 2,
                    )
                    for slot in slots
                ],
                [
                    (
                        ranks[item["page"]],
                        item["matrix"],
                        item["source"],
                    )
                    for item in placements
                ],
            )
        )
    return signature


def _score_placement_signature(face, item):
    """One exact original-size placement: full geometry, pure rotation, scale 1."""
    if item["kind"] != "MUSIC":
        raise ValueError("Both outputs must contain confirmed music.")
    source = item["source"]
    matrix = tuple(item["matrix"])
    unit = source["user_unit"] / face["user_unit"]
    # A preserved original page maps its source box by rotation only; no scale,
    # no shear. UserUnit belongs to the source coordinates, not to fitting.
    if matrix[:4] not in (
        (unit, 0, 0, unit),
        (0, -unit, unit, 0),
        (-unit, 0, 0, -unit),
        (0, unit, -unit, 0),
    ):
        raise ValueError("Original geometry must be preserved without scaling or shear.")
    box = tuple(source["crop_box"])
    a, b, c, d, e, f = matrix
    xs = [a * x + c * y + e for x in (box[0], box[2]) for y in (box[1], box[3])]
    ys = [b * x + d * y + f for x in (box[0], box[2]) for y in (box[1], box[3])]
    # In source coordinates the postimage of the crop box must have exactly
    # its own extent: scale 1, no shear, no mirror. Quarter turns swap the
    # axes; /Rotate metadata stays on the page, so physical size is not
    # compared here (the recorded tuple below binds it to the output face).
    dx = (box[2] - box[0]) * unit
    dy = (box[3] - box[1]) * unit
    expected_x, expected_y = (dy, dx) if (b or c) else (dx, dy)
    if abs(max(xs) - min(xs) - expected_x) > EPSILON or abs(max(ys) - min(ys) - expected_y) > EPSILON:
        raise ValueError("Original geometry must be preserved without scaling.")
    return (
        tuple(face["media_box"]),
        tuple(face["crop_box"]),
        face["rotation"],
        face["user_unit"],
        matrix,
        tuple(source["media_box"]),
        tuple(source["crop_box"]),
        source["rotation"],
        source["user_unit"],
        source["width_points"],
        source["height_points"],
    )


def _score_replacement_signature(plan, indices):
    """Signature of recorded independent original-size faces, never inferred pairs."""
    if any(len(plan["sheets"][index]["placements"]) != 1 for index in indices):
        raise ValueError("Original-size replacement requires recorded independent faces.")
    return tuple(
        _score_placement_signature(plan["sheets"][index], item)
        for index in indices
        for item in plan["sheets"][index]["placements"]
    )


def replacement_pages(original, number, replacement, replacement_number):
    """Return only complete new faces that fit the exact original insertion."""
    try:
        old_indices = sheet_pages(original, [number])
        new_indices = sheet_pages(replacement, [replacement_number])
        old_plan, new_plan = original["print_plan"], replacement["print_plan"]
        if old_plan["schema"] != new_plan["schema"]:
            raise ValueError("The physical plans differ.")
        if old_plan["schema"] == 2:
            template = old_plan["template"]
            if (
                template != new_plan["template"]
                or template["imposition"] != "SEQUENTIAL"
                or _replacement_signature(old_plan, old_indices) != _replacement_signature(new_plan, new_indices)
            ):
                raise ValueError("The physical plans differ.")
        else:
            if _score_replacement_signature(old_plan, old_indices) != _score_replacement_signature(
                new_plan, new_indices
            ):
                raise ValueError("The physical plans differ.")
    except (ValidationError, IndexError, KeyError, TypeError, ValueError):
        raise ValidationError(
            _("Einlegen nicht möglich. Verwenden Sie einen separaten Auszug oder erstellen Sie die Mappe neu.")
        ) from None
    return new_indices


def _music_identity(snapshot, position, participant_id):
    work = next(
        (
            row["work_id"]
            for row in snapshot.payload["dependencies"]["arrangements"]
            if row["id"] == position["arrangement"]
        ),
        None,
    )
    part = next(
        (
            cell["effective_part_id"]
            for cell in snapshot.payload["cells"]
            if cell["position_id"] == position["id"]
            and cell["participant_id"] == participant_id
            and cell["status"] in {"AVAILABLE", "SUBSTITUTED"}
        ),
        None,
    )
    if not work or not part:
        raise ValueError("The snapshot must identify the exact work and part.")
    return work, part


def replacement_for(original, replacement, number):
    if original.conductor_id:
        from apps.exports.score_replacement_services import validate

        updated = validate(original, replacement, number)
        return replacement_pages(original.manifest, number, replacement.manifest, updated["order"])
    old, new = original.run.snapshot, replacement.run.snapshot
    try:
        if (
            original.variant != "PRINT"
            or replacement.variant != "PRINT"
            or replacement.created_at <= original.created_at
            or not old.project_id
            or old.project_id != new.project_id
            or not original.participant_id
            or original.participant_id != replacement.participant_id
        ):
            raise ValueError("Replacement must match the original project and participant.")
        old.full_clean()
        new.full_clean()
        person = str(original.participant_id)
        position = next(row for row in old.payload["positions"] if row["order"] == number)
        updated = next(row for row in new.payload["positions"] if row["id"] == position["id"])
        if _music_identity(old, position, person) != _music_identity(new, updated, person):
            raise ValueError("A different work or part cannot replace an archived sheet.")
    except (KeyError, StopIteration, TypeError, ValidationError, ValueError):
        raise ValidationError(
            _("Stückposition, Werk oder Stimme passen nicht. Wählen Sie einen separaten Auszug.")
        ) from None
    from apps.exports.selection_services import historical_report

    pages = replacement_pages(original.manifest, number, replacement.manifest, updated["order"])
    try:
        historical_report(new.pk, [person], [updated["id"]])
    except (OSError, ValidationError):
        raise ValidationError(
            _("Die neuere Notenfassung ist nicht mehr verfügbar oder freigegeben. Prüfen Sie die Auswahl im Projekt."),
            code="REPLACEMENT_INPUT_UNAVAILABLE",
        ) from None
    return pages
