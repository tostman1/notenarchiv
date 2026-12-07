"""Bounded score-role hints; never approval, segmentation or voice extraction."""

import re
from itertools import islice

from core.recognition import normalize

ROLE_LABELS = {
    "FULL": ("full score", "conductor score", "partitur"),
    "CONDENSED": ("short score", "condensed score"),
    "DIRECTION": ("direktion", "direktionsstimme", "direction part"),
    "STUDY": ("study score", "miniature score", "taschenpartitur"),
    "REDUCTION": ("klavierauszug", "piano reduction"),
}


def propose_score_role(lines, *, instrument_ids=()):
    """Return independent uncertain textual hints, not a catalog classification.

    Instrument IDs must come from configured catalog matching. Their count is a
    weak multi-label observation, not spatial staff-system evidence. No physical
    format or filename inference is performed here.
    """
    text = "\n".join(normalize(str(line)[:1024]) for line in islice(lines, 40))
    labels = []
    roles = set()
    for role, names in ROLE_LABELS.items():
        for label in names:
            if re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", text):
                labels.append(label)
                roles.add(role)
    # Taschenpartitur is a study hint; it does not imply reduced notation.
    instruments = set(islice(instrument_ids, 40)) - {None}
    multi = len(instruments) >= 3
    suspected = bool(roles) or multi
    return {
        "schema": "score-role-proposal-v1",
        "state": "UNCERTAIN" if suspected else "NO_SCORE_EVIDENCE",
        "roles": sorted(roles),
        "printed_labels": labels,
        "instrument_label_count": len(instruments),
        "multiple_instrument_labels": multi,
        "suppress_part_assignment": suspected,
        "requires_visual_review": suspected,
    }
