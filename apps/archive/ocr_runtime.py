"""Availability of the same packaged OCR runtime used by web and worker."""

import os
from pathlib import Path

from django.conf import settings

EXECUTABLE = Path("/usr/bin/tesseract")
LANGUAGE_DATA = Path("/usr/share/tessdata")
MANIFEST = Path("/lib/apk/db/installed")
PREREQUISITE_ERRORS = frozenset(
    {
        "OCR_PLATFORM_UNSUPPORTED",
        "OCR_EXECUTABLE_MISSING",
        "OCR_LANGUAGE_DATA_MISSING",
        "OCR_RUNTIME_UNAVAILABLE",
    }
)
ERROR_CODES = PREREQUISITE_ERRORS | {
    "OCR_INPUT_UNAVAILABLE",
    "OCR_SCRATCH_UNAVAILABLE",
    "OCR_TIMEOUT",
    "OCR_PROCESSING_FAILED",
}


class Unavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _readable(path, mode):
    try:
        return path.is_file() and os.access(path, mode)
    except OSError:
        return False


def problem():
    if os.name != "posix":
        return "OCR_PLATFORM_UNSUPPORTED"
    if not _readable(EXECUTABLE, os.R_OK | os.X_OK):
        return "OCR_EXECUTABLE_MISSING"
    if not all(
        _readable(LANGUAGE_DATA / f"{language}.traineddata", os.R_OK) for language in settings.OCR_LANGUAGES.split("+")
    ):
        return "OCR_LANGUAGE_DATA_MISSING"
    if not _readable(MANIFEST, os.R_OK):
        return "OCR_RUNTIME_UNAVAILABLE"
    return None


def require():
    if code := problem():
        raise Unavailable(code)
