"""Bounded explicit printed metadata; observations never update catalog values."""

import math
import re
from dataclasses import dataclass

from apps.archive.recognition import ocr_lines

LABEL = re.compile(
    r"^(Komponist|Composer|Komposition|Arrangeur|Arranger|Arrangement|Bearbeitung|Verlag|Publisher|"
    r"Schlüssel|Clef|Notation|Notierung|Sammlung|Collection|Booklet|Heft|Satz|Movement|"
    r"Abschnitt|Section|Alternativtitel|Alternative title|Plattennummer|Plate number)\s*:\s*(.+)$",
    re.IGNORECASE,
)
FIELDS = {
    "komponist": "composer",
    "composer": "composer",
    "komposition": "composer",
    "arrangeur": "arranger",
    "arranger": "arranger",
    "arrangement": "arranger",
    "bearbeitung": "arranger",
    "verlag": "publisher",
    "publisher": "publisher",
    "schlüssel": "clef",
    "clef": "clef",
    "notation": "notation",
    "notierung": "notation",
    "sammlung": "collection",
    "collection": "collection",
    "booklet": "collection",
    "heft": "collection",
    "satz": "movement",
    "movement": "movement",
    "abschnitt": "section",
    "section": "section",
    "alternativtitel": "alternative_title",
    "alternative title": "alternative_title",
    "plattennummer": "printed_identifier",
    "plate number": "printed_identifier",
}


@dataclass(frozen=True)
class PrintedValue:
    field: str
    value: str
    text: str
    page: int
    method: str
    conflicting: bool


def observations(evidence):
    """Only explicit labels; preserve opposing values and OCR/text provenance."""
    if not isinstance(evidence, dict):
        raise ValueError("Invalid printed metadata evidence")
    page = evidence.get("page")
    words = evidence.get("words", [])
    text = evidence.get("text_layer", "")
    if (
        type(page) is not int
        or not 0 <= page < 500
        or not isinstance(words, list)
        or len(words) > 2048
        or not isinstance(text, str)
        or len(text) > 16384
    ):
        raise ValueError("Invalid printed metadata evidence")
    for word in words:
        if not isinstance(word, dict) or not isinstance(word.get("text"), str) or len(word["text"]) > 512:
            raise ValueError("Invalid printed metadata word")
        box = word.get("box")
        if (
            not isinstance(box, list)
            or len(box) != 4
            or any(type(v) not in (int, float) or not 0 <= v <= 100000 or not math.isfinite(v) for v in box)
            or box[0] >= box[2]
            or box[1] >= box[3]
        ):
            raise ValueError("Invalid printed metadata geometry")
        identity = word.get("line")
        if identity is not None and (
            not isinstance(identity, list)
            or len(identity) != 4
            or any(type(value) is not int or not 0 <= value <= 100000 for value in identity)
        ):
            raise ValueError("Invalid printed metadata line")
    found = []
    for method, lines in (("ocr", ocr_lines(words)), ("text_layer", text.splitlines()[:128])):
        for line in lines[:128]:
            if len(line) > 1024:
                continue
            match = LABEL.fullmatch(line.strip())
            if not match:
                continue
            field, value = FIELDS[match[1].casefold()], match[2].strip()
            if not value or len(value) > 256:
                continue
            item = (field, value, line, page, method)
            if item not in found:
                found.append(item)
    values = {}
    for field, value, *_ in found:
        values.setdefault(field, set()).add(value.casefold())
    return [PrintedValue(*item, len(values[item[0]]) > 1) for item in found[:32]]
