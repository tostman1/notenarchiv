"""Windows desktop paths under the operating system's per-user data location."""

import ctypes
import os
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from core.files import FileError
from core.files_windows import WindowsSourceRoot

APPLICATION_MUTEX = "Local\\Notenarchiv.Application"


@contextmanager
def application_running():
    """Keep Inno Setup from modifying installed code while it is in use."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateMutexW
    create.argtypes, create.restype = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p], ctypes.c_void_p
    close = kernel.CloseHandle
    close.argtypes, close.restype = [ctypes.c_void_p], ctypes.c_int
    handle = create(None, False, APPLICATION_MUTEX)
    if not handle:
        raise OSError("The installer application-activity marker could not be created")
    try:
        yield
    finally:
        close(handle)


def local_app_data():
    if os.name != "nt":
        raise ValueError("The installed desktop application requires Windows")
    folder_id = (ctypes.c_ubyte * 16).from_buffer_copy(UUID("f1b32785-6fba-4fcf-9d55-7b8e7f157091").bytes_le)
    shell = ctypes.WinDLL("shell32")
    library = ctypes.WinDLL("ole32")
    lookup = shell.SHGetKnownFolderPath
    lookup.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lookup.restype = ctypes.c_long
    release = library.CoTaskMemFree
    release.argtypes, release.restype = [ctypes.c_void_p], None
    path = ctypes.c_void_p()
    try:
        if lookup(ctypes.byref(folder_id), 0, None, ctypes.byref(path)) != 0 or path.value is None:
            raise ValueError("The per-user Windows data location is unavailable")
        return Path(ctypes.wstring_at(path))
    finally:
        if path.value is not None:
            release(path)


def validate_desktop_root(root):
    """Require private data under the actual OS folder on fixed local NTFS."""
    appdata = local_app_data()
    if not root.is_absolute() or not root.is_relative_to(appdata) or root == appdata or ".." in root.parts:
        raise ValueError("The desktop data root must be inside the per-user Windows data location")
    # Pin either the root or its existing parent before a first directory creation.
    # The source adapter supplies fixed-volume, NTFS and no-reparse checks.
    try:
        nearest = root if root.exists() else root.parent
        with WindowsSourceRoot(nearest):
            pass
    except FileError:
        raise ValueError("The desktop data location must be on fixed local NTFS without reparse points") from None
