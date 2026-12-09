"""German presentation of the watched inbox: states, limits and policy tokens.

Statuses describe ingestion progress only. ``PROCESSED`` means the bound
indexing job completed; it is never musical confirmation or publication
approval, which remain the ordinary review queue's business.
"""

from django.core import signing
from django.utils.translation import gettext_lazy as _

MAX_WATCHES = 32
PAGE_SIZE = 25
POLICY_FIELDS = ("enabled", "stability_seconds", "stable_observations", "request_ocr")


def policy_payload(watch):
    """Only the user-editable policy fields; worker bookkeeping is excluded so
    scan timestamps and cursors never cause stale conflicts."""
    return {"watch_id": str(watch.pk), **{field: getattr(watch, field) for field in POLICY_FIELDS}}


def policy_token(watch):
    return signing.Signer(salt="archive.inbox.policy.v1").sign_object(policy_payload(watch))


def verify_policy_token(watch, token):
    if not isinstance(token, str) or not token:
        return False
    try:
        return signing.Signer(salt="archive.inbox.policy.v1").unsign_object(token) == policy_payload(watch)
    except (signing.BadSignature, ValueError, TypeError):
        return False


def ocr_message():
    return _(
        "Nur neu eingereihte PDFs anschließend lokal analysieren. OCR verändert weder "
        "musikalische Zuordnungen noch Sichtprüfungen oder Freigaben. Kein OCR-Archivbatch."
    )


def watch_scan_error(watch):
    """Fixed German message for a recorded watch scan failure; raw codes stay internal."""
    if watch.last_scan_error in {"UNSAFE_ROOT", "UNSAFE_PATH", "UNSAFE_STAGING"}:
        return _("Der eingestellte Ordner kann nicht sicher gelesen werden. Pfad und Berechtigungen prüfen.")
    if watch.last_scan_error == "DIRECTORY_LIMIT":
        return _("Der eingestellte Ordner ist zu groß für die Beobachtung. Kleineren Unterordner wählen.")
    if watch.last_scan_error.startswith("OCR_"):
        return _("OCR ist derzeit nicht verfügbar. Texterkennung bleibt in dieser Einstellung unwirksam.")
    return _(
        "Beobachtung fehlgeschlagen. RAW-Zugriff und Laufzeit prüfen; bereits eingestellte Aufträge bleiben erhalten."
    )


def observation_status(row):
    """German label for one observation; job/review links are built by the view."""
    state = row.state
    if state == "OBSERVING":
        return _("Beobachtet; Stabilität wird geprüft")
    if state == "STABLE":
        return _("Stabil; wird eingereiht")
    if state == "QUEUED":
        return _("Eingereiht")
    if state == "PROCESSED":
        return _("Indizierung verarbeitet; Freigabe separat prüfen")
    if state == "CHANGED":
        return _("Geändert; neue Beobachtung")
    if state == "MISSING":
        return _("Fehlt in der Quelle")
    if state == "UNSAFE":
        return _("Unsichere Datei")
    if state == "OVERSIZED":
        return _("Größengrenze überschritten")
    if state == "SKIPPED":
        return _("Übersprungen; keine PDF")
    return _("Fehlgeschlagen")


def observation_detail(row):
    """Optional German detail line for terminal states; never exposes raw payloads."""
    if row.state == "PROCESSED":
        return _(
            "Der Indizierungsauftrag ist abgeschlossen. Die musikalische Prüfung und Freigabe "
            "geschiehen weiterhin in der Prüfwarteschlange."
        )
    if row.error_code == "UNSAFE_FILE":
        return _("Nicht als sichere Einzeldatei erkannt; nicht eingereiht.")
    if row.error_code == "NOT_PDF":
        return _("Nur PDFs werden beobachtet; andere Dateien bleiben unverändert liegen.")
    if row.error_code == "LIMIT_EXCEEDED":
        return _("Die Dateigröße überschreitet die konfigurierte Grenze. Die Quelle bleibt unverändert.")
    if row.error_code == "SOURCE_MISSING":
        return _("Die Datei fehlt beim vollständigen Durchlauf; kein Auftragsentwurf wurde angefasst.")
    if row.error_code:
        return _("Einen technischen Fehler meldet der zugehörige Auftrag.")
    if row.state == "FAILED" and row.bound_job_id and not row.error_code:
        return _("Der zugehörige Auftrag ist nicht ordnungsgemäß abgeschlossen; Quelle und Auftrag prüfen.")
    if row.state == "FAILED":
        return _("Einen technischen Fehler meldet der zugehörige Auftrag.")
    return ""
