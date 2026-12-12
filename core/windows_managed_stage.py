"""Isolated NTFS staging and publication for disposable managed-root verification."""

import ctypes as c
import hashlib
import os
import stat
import struct
import time
from contextlib import ExitStack, contextmanager, suppress
from ctypes import wintypes as w
from dataclasses import dataclass
from functools import lru_cache
from pathlib import PurePosixPath, PureWindowsPath

from core.files import CHUNK, FileError, Stage, _staging, fingerprint, identity
from core.files_windows import WindowsSourceRoot, component, information, kernel
from core.paths import relative_path, storage_key
from core.windows_access_security import _handle_access_evidence

READ_DATA = 0x0001
WRITE_DATA = 0x0002
READ_ATTRIBUTES = 0x0080
DELETE = 0x10000
READ_CONTROL = 0x20000
SYNCHRONIZE = 0x100000

FILE_OPEN = 1
FILE_CREATE = 2
FILE_LINK_INFORMATION = 11
FILE_NAMES_INFORMATION = 12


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
    """Open one validated name relative to a retained parent handle."""
    nt_create, _ = _api()
    handle, result = w.HANDLE(), IoStatusBlock()
    buffer = c.create_unicode_buffer(name)
    byte_length = c.sizeof(buffer) - c.sizeof(c.c_wchar)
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


def _checked(handle, name, *, directory=False, links=1):
    info = information(handle)
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == links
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


class LinkInformation(c.Structure):
    _fields_ = [
        ("replace", w.ULONG),
        ("root", w.HANDLE),
        ("length", w.ULONG),
        ("name", w.WCHAR),
    ]


@dataclass(frozen=True)
class WindowsPublication:
    """Pre-effect receipt retained by the caller through acknowledgement."""

    stage: Stage
    target: str


@lru_cache(maxsize=1)
def _publication_api():
    native = c.WinDLL("ntdll")
    link = native.NtSetInformationFile
    link.argtypes = [w.HANDLE, c.POINTER(IoStatusBlock), w.LPVOID, w.ULONG, c.c_int]
    link.restype = w.LONG
    query = native.NtQueryDirectoryFile
    query.argtypes = [
        w.HANDLE,
        w.HANDLE,
        w.LPVOID,
        w.LPVOID,
        c.POINTER(IoStatusBlock),
        w.LPVOID,
        w.ULONG,
        c.c_int,
        c.c_ubyte,
        w.LPVOID,
        c.c_ubyte,
    ]
    query.restype = w.LONG
    return link, query


def _link(source, parent, name):
    link, _ = _publication_api()
    encoded = name.encode("utf-16-le")
    buffer = c.create_string_buffer(max(c.sizeof(LinkInformation), LinkInformation.name.offset + len(encoded)))
    args = LinkInformation.from_buffer(buffer)
    args.root, args.length = parent, len(encoded)
    c.memmove(c.addressof(buffer) + LinkInformation.name.offset, encoded, len(encoded))
    # FileLinkInformation with zero ReplaceIfExists and a retained destination handle.
    status = link(source, c.byref(IoStatusBlock()), buffer, c.sizeof(buffer), FILE_LINK_INFORMATION)
    if status < 0:
        if status & 0xFFFFFFFF == 0xC0000035:
            raise FileError("DESTINATION_EXISTS")
        raise FileError("FILE_IO")


def _matching_names(directory, requested):
    _, query = _publication_api()
    buffer = c.create_string_buffer(65_536)
    restart, count = True, 0
    key, matches = storage_key(requested), []
    while True:
        result = IoStatusBlock()
        # FileNamesInformation returns variable-length UTF-16 names.
        status = query(
            directory,
            None,
            None,
            None,
            c.byref(result),
            buffer,
            c.sizeof(buffer),
            FILE_NAMES_INFORMATION,
            0,
            None,
            restart,
        )
        if status & 0xFFFFFFFF == 0x80000006:
            return matches
        if status != 0 or not 12 <= result.information <= c.sizeof(buffer):
            raise FileError("FILE_IO")
        restart = False
        data = buffer.raw[: result.information]
        offset = 0
        while offset < len(data):
            if len(data) - offset < 12:
                raise FileError("FILE_IO")
            following, _, length = struct.unpack_from("<III", data, offset)
            end = offset + 12 + length
            if end > len(data) or length % 2:
                raise FileError("FILE_IO")
            name = data[offset + 12 : end].decode("utf-16-le", errors="surrogatepass")
            count += 1
            if count > 100_000:
                raise FileError("DIRECTORY_LIMIT")
            if name not in {".", ".."}:
                try:
                    matches_key = storage_key(name) == key
                except ValueError:
                    raise FileError("UNSAFE_DESTINATION") from None
                if matches_key:
                    matches.append(name)
            if not following:
                break
            if following < 12 + length or offset + following >= len(data):
                raise FileError("FILE_IO")
            offset += following


def _require_stage_absent(parent, name):
    with suppress(FileNotFoundError), _entry(parent, name):
        raise FileError("PUBLICATION_CONFLICT")
    if _matching_names(parent, name):
        raise FileError("PUBLICATION_CONFLICT")


def _hash_stage(handle, stage, checkpoint):
    digest, total = hashlib.sha256(), 0
    deadline = time.monotonic() + 120
    with _stream(handle, os.O_RDONLY) as descriptor:
        while chunk := os.read(descriptor, CHUNK):
            checkpoint()
            if time.monotonic() > deadline:
                raise FileError("READ_TIMEOUT")
            total += len(chunk)
            if total > stage.size:
                raise FileError("COPY_MISMATCH")
            digest.update(chunk)
    if total != stage.size or digest.hexdigest() != stage.sha256:
        raise FileError("COPY_MISMATCH")


class WindowsManagedStage:
    """Synthetic staging and publication under precreated, application-owned directories."""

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
    def _parent(self, path, *, exact_namespace=False):
        _staging(path)
        if self._root._handle is None:
            raise FileError("UNSAFE_ROOT")
        staging, job, name = PurePosixPath(path).parts
        if exact_namespace and _matching_names(self._root._handle, staging) != [staging]:
            raise FileError("PUBLICATION_CONFLICT")
        with _entry(self._root._handle, staging, sharing=3) as directory:
            _checked(directory, staging, directory=True)
            if exact_namespace and _matching_names(directory, job) != [job]:
                raise FileError("PUBLICATION_CONFLICT")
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

    @contextmanager
    def _final_parent(self, target):
        parts = PurePosixPath(relative_path(target)).parts
        if len(parts) > 64 or storage_key(parts[0]) == ".staging":
            raise FileError("UNSAFE_DESTINATION")
        for part in parts:
            component(part)
            if len(part.encode("utf-16-le")) > 510:
                raise FileError("UNSAFE_DESTINATION")
        if self._root._handle is None:
            raise FileError("UNSAFE_ROOT")
        with ExitStack() as stack:
            parent = self._root._handle
            _checked(parent, self._root.path.name, directory=True)
            for part in parts[:-1]:
                if _matching_names(parent, part) != [part]:
                    raise FileError("UNSAFE_DESTINATION")
                parent = stack.enter_context(_entry(parent, part, sharing=3))
                _checked(parent, part, directory=True)
            yield parent, parts[-1]

    def publish_final(self, intent, *, checkpoint=lambda: None):
        """Create a second name for the exact staged object without replacing entries."""
        stage = intent.stage
        with self._final_parent(intent.target) as (destination, leaf), self._parent(stage.path) as (parent, name):
            if _matching_names(destination, leaf):
                raise FileError("DESTINATION_EXISTS")
            with _entry(parent, name) as source:
                before = _checked(source, name)
                if self._created.get(stage.path) != identity(before) or fingerprint(before) != fingerprint(stage.info):
                    raise FileError("STAGING_CHANGED")
                _hash_stage(source, stage, checkpoint)
                checkpoint()
                if _matching_names(destination, leaf):
                    raise FileError("DESTINATION_EXISTS")
                _link(source, destination, leaf)
            # NTFS excludes native case collisions atomically. Project Unicode
            # normalization is broader, so verify again and retain both names
            # if a noncooperating writer introduced a competing entry.
            try:
                self._verify_pair(intent, destination, leaf, lambda: None)
            except (FileError, OSError) as error:
                raise FileError("PUBLICATION_CONFLICT") from error

    def verify_final(self, intent, *, checkpoint=lambda: None):
        """Check the persisted intent against both linked names and the file bytes."""
        with self._final_parent(intent.target) as (destination, leaf):
            self._verify_pair(intent, destination, leaf, checkpoint)

    def verify_released_final(self, intent, *, checkpoint=lambda: None):
        """Verify an acknowledged final after stage release without mutating either path."""
        stage = intent.stage
        expected = identity(stage.info)
        with (
            self._final_parent(intent.target) as (destination, leaf),
            _entry(destination, leaf, sharing=1) as target,
            self._parent(stage.path, exact_namespace=True) as (parent, name),
        ):
            before = _checked(target, leaf)
            if identity(before) != expected:
                raise FileError("PUBLICATION_CONFLICT")
            if before.st_size != stage.size:
                raise FileError("COPY_MISMATCH")
            stage_parent_id = identity(information(parent))
            _require_stage_absent(parent, name)
            _hash_stage(target, stage, checkpoint)
            checkpoint()

            # Re-resolve the exact names against the directories pinned before
            # hashing. A missing or ambiguous stage parent cannot prove absence.
            with self._final_parent(intent.target) as (checked_parent, checked_leaf):
                if identity(information(checked_parent)) != identity(information(destination)) or _matching_names(
                    checked_parent, checked_leaf
                ) != [leaf]:
                    raise FileError("PUBLICATION_CONFLICT")
            with self._parent(stage.path, exact_namespace=True) as (checked_parent, checked_name):
                if identity(information(checked_parent)) != stage_parent_id:
                    raise FileError("PUBLICATION_CONFLICT")
                _require_stage_absent(checked_parent, checked_name)
                after = _checked(target, leaf)
                if fingerprint(after) != fingerprint(before):
                    raise FileError("PUBLICATION_CONFLICT")

    def release_final_stage(self, intent, *, checkpoint=lambda: None):
        """After acknowledgement, remove only the verified stage name."""
        with self._final_parent(intent.target) as (destination, leaf):
            self._verify_pair(intent, destination, leaf, checkpoint, release=True)
        self._created.pop(intent.stage.path, None)

    def _verify_pair(self, intent, destination, leaf, checkpoint, *, release=False):
        stage = intent.stage
        access = READ_DATA | DELETE if release else READ_DATA
        with (
            _entry(destination, leaf, sharing=5) as target,
            self._parent(stage.path) as (parent, name),
            _entry(parent, name, access=access, sharing=1) as source,
        ):
            final = _checked(target, leaf, links=2)
            retained = _checked(source, name, links=2)
            expected = identity(stage.info)
            if identity(final) != expected or identity(retained) != expected:
                raise FileError("PUBLICATION_CONFLICT")
            _hash_stage(source, stage, checkpoint)
            checkpoint()
            if (
                identity(_checked(target, leaf, links=2)) != expected
                or identity(_checked(source, name, links=2)) != expected
            ):
                raise FileError("PUBLICATION_CONFLICT")
            if _matching_names(destination, leaf) != [leaf]:
                raise FileError("PUBLICATION_CONFLICT")
            if release:
                _delete(source)
