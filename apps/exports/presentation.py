"""German titles shared across the output history and result screens."""

from django.utils.translation import gettext_lazy as _

SCOPE_LABELS = {
    "FULL": _("Persönliche Notenmappen"),
    "EXCERPT": _("Projektauszug"),
    "CONTENTS": _("Inhaltsverzeichnis"),
    "ARCHIVE_NOTES": _("Archivnoten"),
    "CONDUCTOR": _("Partituren für die musikalische Leitung"),
}
VARIANT_LABELS = {"READING": _("Lese-PDF"), "PRINT": _("Druck-PDF"), "FORSCORE": _("forScore-Paket")}
