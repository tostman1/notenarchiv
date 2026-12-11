"""Isolated NTFS staging primitives for disposable managed-root verification."""

import ctypes as c
import os
import stat
import time
from contextlib import contextmanager, suppress
from ctypes import wintypes as w
from functools import lru_cache
from pathlib import PurePosixPath, PureWindowsPath

from core.files import CHUNK, FileError, _staging, fingerprint, identity
from core.files_windows import WindowsSourceRoot, information, kernel
from core.windows_access_security import _handle_access_evidence

READ_DATA = 0x0001
WRITE_DATA = 0x0002
READ_ATTRIBUTES = 0x0080
DELETE = 0x10000
READ_CONTROL = 0x20000
SYNCHRONIZE = 0x100000

FILE_OPEN = 1
FILE_CREATE = 2


class UnicodeString(c.Structure):
    _fields_ = [("length", w.USHORT), ("maximum_length", w.USHORT), ("buffer", w.LPWSTR)]


class ObjectAttributes(c.Structure):
    _fields_ = [
        ("length", w.ULONG),
        ("root", w.HANDLE),
        ("name", c.POINTER(UnicodeString)),
        ("attributes", w.ULONG),
        ("descriptor", w.LPVOID),
        ("quality_of_service", w.LPVOID),
    ]


class IoStatusBlock(c.Structure):
    _fields_ = [("status", w.LPVOID), ("information", c.c_size_t)]


@lru_cache(maxsize=1)
def _api():
    native = c.WinDLL("ntdll")
    create = native.NtCreateFile
    create.argtypes = [
        c.POINTER(w.HANDLE),
        w.ULONG,
        c.POINTER(ObjectAttributes),
        c.POINTER(IoStatusBlock),
        c.POINTER(c.c_longlong),
        w.ULONG,
        w.ULONG,
        w.ULONG,
        w.ULONG,
        w.LPVOID,
        w.ULONG,
    ]
    create.restype = w.LONG
    disposition = kernel().SetFileInformationByHandle
    disposition.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
    disposition.restype = w.BOOL
    return create, disposition


@contextmanager
def _entry(parent, name, *, access=READ_DATA, sharing=0, create=False):
    """Open one ASCII name relative to a retained parent handle."""
    nt_create, _ = _api()
    handle, result = w.HANDLE(), IoStatusBlock()
    buffer = c.create_unicode_buffer(name)
    byte_length = len(name) * c.sizeof(c.c_wchar)
    leaf = UnicodeString(byte_length, c.sizeof(buffer), c.cast(buffer, w.LPWSTR))
    attrs = ObjectAttributes(c.sizeof(ObjectAttributes), parent, c.pointer(leaf), 0x40, None, None)
    status = nt_create(
        c.byref(handle),
        access | READ_CONTROL | READ_ATTRIBUTES | SYNCHRONIZE,
        c.byref(attrs),
        c.byref(result),
        None,
        0x80,
        sharing,
        FILE_CREATE if create else FILE_OPEN,
        0x00200020,
        None,
        0,
    )
    if status < 0:
        code = status & 0xFFFFFFFF
        if code in {0xC0000034, 0xC000003A}:
            raise FileNotFoundError(name)
        if code == 0xC0000035:
            raise FileError("DESTINATION_EXISTS")
        raise FileError("FILE_IO")
    try:
        yield handle
    finally:
        kernel().CloseHandle(handle)


def _owned(handle, *, directory):
    evidence = _handle_access_evidence(handle, directory=directory)
    if not evidence.owner_is_process_user:
        raise FileError("UNSAFE_STAGING")


def _checked(handle, name, *, directory=False):
    info = information(handle)
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    final = c.create_unicode_buffer(32768)
    length = kernel().GetFinalPathNameByHandleW(handle, final, len(final), 0)
    if not valid or not 0 < length < len(final) or PureWindowsPath(final.value).name != name:
        raise FileError("UNSAFE_STAGING")
    if directory:
        sensitivity = w.DWORD()
        if not kernel().GetFileInformationByHandleEx(handle, 23, c.byref(sensitivity), c.sizeof(sensitivity)):
            raise FileError("FILE_IO")
        if sensitivity.value:
            raise FileError("UNSAFE_STAGING")
    _owned(handle, directory=directory)
    return info


@contextmanager
def _stream(handle, flags):
    import msvcrt

    # The outer context retains ownership of the original handle.
    current = kernel().GetCurrentProcess
    current.restype = w.HANDLE
    process = current()
    duplicate = w.HANDLE()
    copy = kernel().DuplicateHandle
    copy.argtypes = [w.HANDLE, w.HANDLE, w.HANDLE, c.POINTER(w.HANDLE), w.DWORD, w.BOOL, w.DWORD]
    copy.restype = w.BOOL
    if not copy(process, handle, process, c.byref(duplicate), 0, False, 2):
        raise FileError("FILE_IO")
    try:
        descriptor = msvcrt.open_osfhandle(duplicate.value, os.O_BINARY | flags)
    except BaseException:
        kernel().CloseHandle(duplicate)
        raise
    try:
        yield descriptor
    finally:
        os.close(descriptor)


def _delete(handle):
    _, disposition = _api()
    delete = c.c_ubyte(1)
    if not disposition(handle, 4, c.byref(delete), c.sizeof(delete)):
        raise FileError("FILE_IO")


class WindowsManagedStage:
    """Staging under a precreated owned job directory. No final publication."""

    writable = True

    def __init__(self, path):
        self._root = WindowsSourceRoot(path, inspect_security=True)
        self._created = {}

    def __enter__(self):
        self._root.__enter__()
        try:
            _owned(self._root._handle, directory=True)
        except BaseException:
            self._root.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *exception):
        self._created.clear()
        self._root.__exit__(*exception)

    @contextmanager
    def _parent(self, path):
        _staging(path)
        if self._root._handle is None:
            raise FileError("UNSAFE_ROOT")
        staging, job, name = PurePosixPath(path).parts
        with _entry(self._root._handle, staging, sharing=3) as directory:
            _checked(directory, staging, directory=True)
            with _entry(directory, job, sharing=3) as parent:
                _checked(parent, job, directory=True)
                yield parent, name

    def write_stage(self, path, chunks, *, maximum, checkpoint=lambda: None):
        if type(maximum) is not int or maximum <= 0:
            raise FileError("INVALID_LIMIT")
        with (
            self._parent(path) as (parent, name),
            _entry(parent, name, access=WRITE_DATA | DELETE, create=True) as handle,
        ):
            _checked(handle, name)
            try:
                total = 0
                with _stream(handle, os.O_WRONLY) as descriptor:
                    for chunk in chunks:
                        checkpoint()
                        total += len(chunk)
                        if total > maximum:
                            raise FileError("LIMIT_EXCEEDED")
                        pending = memoryview(chunk)
                        while pending:
                            written = os.write(descriptor, pending)
                            if written <= 0:
                                raise FileError("FILE_IO")
                            pending = pending[written:]
                    if not total:
                        raise FileError("LIMIT_EXCEEDED")
                    os.fsync(descriptor)
                written = _checked(handle, name)
                self._created[path] = identity(written)
                return written
            except BaseException:
                with suppress(OSError, FileError):
                    _checked(handle, name)
                    _delete(handle)
                raise

    def read(self, path, *, maximum, checkpoint=lambda: None, timeout=120):
        if type(maximum) is not int or maximum <= 0 or type(timeout) is not int or not 1 <= timeout <= 600:
            raise FileError("INVALID_LIMIT")
        deadline = time.monotonic() + timeout
        with self._parent(path) as (parent, name), _entry(parent, name, sharing=1) as handle:
            before = _checked(handle, name)
            if self._created.get(path) != identity(before):
                raise FileError("STAGING_CHANGED")
            if not 0 < before.st_size <= maximum:
                raise FileError("LIMIT_EXCEEDED")
            data = bytearray()
            with _stream(handle, os.O_RDONLY) as descriptor:
                while chunk := os.read(descriptor, CHUNK):
                    if time.monotonic() > deadline:
                        raise FileError("READ_TIMEOUT")
                    checkpoint()
                    data.extend(chunk)
                    if len(data) > maximum:
                        raise FileError("LIMIT_EXCEEDED")
            after = _checked(handle, name)
            if len(data) != before.st_size or fingerprint(after) != fingerprint(before):
                raise FileError("SOURCE_CHANGED")
            return bytes(data), before

    def discard_stage(self, path, expected_identity):
        with self._parent(path) as (parent, name), _entry(parent, name, access=DELETE) as handle:
            if identity(_checked(handle, name)) != expected_identity:
                raise FileError("STAGING_CHANGED")
            _delete(handle)
            self._created.pop(path, None)
