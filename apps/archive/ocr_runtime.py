"""Availability of the same packaged OCR runtime used by web and worker."""

import os
from contextlib import ExitStack, contextmanager
from pathlib import Path

from django.conf import settings

from core.ocr_windows import InstalledRuntimeError, verified_runtime

EXECUTABLE = Path("/usr/bin/tesseract")
LANGUAGE_DATA = Path("/usr/share/tessdata")
MANIFEST = Path("/lib/apk/db/installed")
PREREQUISITE_ERRORS = frozenset(
    {
        "OCR_PLATFORM_UNSUPPORTED",
        "OCR_EXECUTABLE_MISSING",
        "OCR_PROFILE_INVALID",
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


def configured_profile():
    from core.ocr import Profile

    try:
        return Profile(languages=settings.OCR_LANGUAGES, dpi=settings.OCR_DPI, timeout=settings.OCR_TIMEOUT_SECONDS)
    except ValueError:
        raise Unavailable("OCR_PROFILE_INVALID") from None


def _installed_desktop():
    return os.name == "nt" and getattr(settings, "DESKTOP_PROFILE", False) is True


@contextmanager
def _installed_runtime(checkpoint):
    root = Path(settings.BASE_DIR).parent / "ocr"
    languages = configured_profile().languages
    with ExitStack() as stack:
        try:
            paths = stack.enter_context(verified_runtime(root, languages, checkpoint=checkpoint))
        except InstalledRuntimeError as failure:
            raise Unavailable(failure.code) from None
        yield paths


@contextmanager
def active_runtime(*, checkpoint):
    if _installed_desktop():
        with _installed_runtime(checkpoint) as paths:
            yield paths
    else:
        if os.name != "posix":
            require()
        yield EXECUTABLE, LANGUAGE_DATA, MANIFEST


def problem():
    if _installed_desktop():
        try:
            with _installed_runtime(lambda: None):
                return None
        except Unavailable as failure:
            return failure.code
    if os.name != "posix":
        return "OCR_PLATFORM_UNSUPPORTED"
    try:
        profile = configured_profile()
    except Unavailable as failure:
        return failure.code
    if not _readable(EXECUTABLE, os.R_OK | os.X_OK):
        return "OCR_EXECUTABLE_MISSING"
    if not all(
        _readable(LANGUAGE_DATA / f"{language}.traineddata", os.R_OK) for language in profile.languages.split("+")
    ):
        return "OCR_LANGUAGE_DATA_MISSING"
    if not _readable(MANIFEST, os.R_OK):
        return "OCR_RUNTIME_UNAVAILABLE"
    return None


def require():
    if code := problem():
        raise Unavailable(code)
