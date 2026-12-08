"""Shared templates and geometry previews using the same export planner."""

from math import hypot

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.printing.forms import OPTIONS, TemplateForm, geometry_message
from apps.printing.models import PrintTemplate
from apps.projects.services import reviewer
from core.pdf.imposition import impose
from core.pdf.layout import MM, LayoutError, LogicalPage, LogicalPiece
from core.pdf.template_settings import DEFAULTS
from core.pdf.types import PageInfo


def _rectangle(box, height):
    x0, y0, x1, y1 = box
    return {"x": x0, "y": height - y1, "width": x1 - x0, "height": y1 - y0}


def diagrams(plan):
    drawings = []
    for face in plan.sheets:
        width, height = face.width_points, face.height_points
        placements = iter(face.placements)
        slots = []
        for slot in face.slots:
            drawing = {
                "page": slot["page"],
                "box": _rectangle(slot["box"], height),
                "fit": _rectangle(slot["fit_area"], height),
            }
            if slot["page"] is not None:
                placement = next(placements)
                a, b, c, d, e, f = placement.matrix
                scale = hypot(a, b) * face.user_unit / placement.source.user_unit
                drawing["scale_percent"] = round(scale * 100, 1)
                drawing["reduced"] = scale < 0.99
                x0, y0, x1, y1 = placement.source.crop_box
                corners = [(a * x + c * y + e, b * x + d * y + f) for x in (x0, x1) for y in (y0, y1)]
                xs, ys = zip(*corners, strict=True)
                drawing["content"] = _rectangle((min(xs), min(ys), max(xs), max(ys)), height)
            slots.append(drawing)
        drawings.append(
            {
                "width": width,
                "height": height,
                "number": face.sheet_number,
                "face": face.face,
                "printable": _rectangle(face.printable, height),
                "warnings": face.warnings,
                "slots": slots,
                "marks": [
                    f"{x0:.4f},{height - y0:.4f} {x1:.4f},{height - y1:.4f} {x2:.4f},{height - y2:.4f}"
                    for x0, y0, x1, y1, x2, y2 in face.marks
                ],
            }
        )
    return drawings


def _sample(configuration):
    width, height = (configuration[key] * MM * 0.75 for key in ("page_width", "page_height"))
    box = (0, 0, width, height)
    geometry = PageInfo(box, box, 1, 0, width, height)
    count = configuration["rows"] * configuration["columns"] * (2 if configuration["sides"] == "DUPLEX" else 1)
    pages = tuple(LogicalPage("sample", index, geometry) for index in range(count + 1))
    return diagrams(impose((LogicalPiece("sample", "MUSIC", pages),), configuration))


@never_cache
@login_required
@require_GET
def listing(request):
    return render(request, "printing/list.html", {"templates": PrintTemplate.objects.all()})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def editor(request, template_id=None, operation="new"):
    source = get_object_or_404(PrintTemplate, pk=template_id) if template_id is not None else None
    viewing = operation == "view"
    if source and source.builtin and operation == "edit":
        raise Http404
    if viewing and request.method == "POST":
        raise Http404
    initial = dict(source.configuration if source else DEFAULTS)
    if source:
        initial["name"] = (
            _("%(name)s – Kopie") % {"name": source.name[:90]} if operation == "duplicate" else source.name
        )
        if operation == "edit":
            initial["revision"] = source.revision
    form = TemplateForm(request.POST if request.method == "POST" else None, initial=initial)
    configuration = source.configuration if source else DEFAULTS
    if request.method == "POST":
        reviewer(request.user)
        configuration = None
        if form.is_valid():
            configuration = form.cleaned_data["configuration"]
            if request.POST.get("action") == "save":
                name = form.cleaned_data["name"]
                try:
                    if operation == "edit":
                        changed = PrintTemplate.objects.filter(
                            pk=source.pk, builtin=False, revision=form.cleaned_data["revision"]
                        ).update(
                            name=name, name_key=name.casefold(), configuration=configuration, revision=F("revision") + 1
                        )
                        if not changed:
                            form.add_error(None, _("Die Vorlage wurde inzwischen geändert. Bitte neu öffnen."))
                        else:
                            return redirect("print_template_view", source.pk)
                    else:
                        target = PrintTemplate.objects.create(name=name, configuration=configuration)
                        return redirect("print_template_view", target.pk)
                except (IntegrityError, ValidationError):
                    form.add_error("name", _("Eine Druckvorlage mit diesem Namen ist bereits vorhanden."))
    faces, warning = [], None
    if configuration is not None:
        try:
            faces = _sample(configuration)
        except LayoutError as exc:
            warning = geometry_message(exc)
    return render(
        request,
        "printing/editor.html",
        {
            "source": source,
            "viewing": viewing,
            "form": form,
            "faces": faces,
            "warning": warning,
            "configuration": configuration,
            "operation": operation,
            "mode": OPTIONS[configuration["imposition"]] if configuration else None,
            "sides": OPTIONS[configuration["sides"]] if configuration else None,
            "flip": OPTIONS[configuration["flip"]] if configuration and configuration["sides"] == "DUPLEX" else None,
        },
    )
