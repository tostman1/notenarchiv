"""Bounded, private-output process execution with owned process-tree cleanup."""

import json
import math
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import Future
from contextlib import suppress
from pathlib import Path


class ProcessTimeout(RuntimeError):
    pass


class ProcessFailed(RuntimeError):
    pass


class ProcessCleanupError(RuntimeError):
    """The caller must not mark a running job CANCELLED if stop is unproven."""


def _live_group(group):
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                fields = (entry / "stat").read_text().rsplit(") ", 1)[1].split()
                if int(fields[2]) == group and fields[0] != "Z":
                    return True
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                continue
    return False


def _stop_posix(process):
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=1)
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=5)
    deadline = time.monotonic() + 5
    while _live_group(process.pid):
        if time.monotonic() >= deadline:
            raise OSError("Process tree did not stop")
        time.sleep(0.01)


def run_process(
    arguments,
    *,
    timeout,
    checkpoint=lambda: None,
    memory_bytes=None,
    cpu_seconds=None,
    file_bytes=None,
    stdout_bytes=None,
    cwd=None,
    env=None,
):
    """Run without a shell or inherited stdin; optionally return bounded stdout.

    Processes may stage results; only the worker's fenced publication callback
    may publish them. Windows starts a waiting launcher before job assignment.
    Memory/CPU use POSIX rlimits or Windows Job limits. file_bytes is a POSIX
    kernel limit; cross-platform writers must independently cap their output.
    """
    if not isinstance(arguments, (list, tuple)) or not arguments or not all(isinstance(arg, str) for arg in arguments):
        raise ValueError("Expected explicit process arguments")
    if not math.isfinite(timeout) or not 0 < timeout <= 3600:
        raise ValueError("Process timeout must be bounded")
    limits = {"memory_bytes": memory_bytes, "cpu_seconds": cpu_seconds, "file_bytes": file_bytes}
    for name, value in limits.items():
        maximum = 3600 if name == "cpu_seconds" else 2**40
        if value is not None and (type(value) is not int or not 1 <= value <= maximum):
            raise ValueError("Process resource limits must be positive bounded integers")
    if stdout_bytes is not None and (type(stdout_bytes) is not int or not 1 <= stdout_bytes <= 16 * 1024**2):
        raise ValueError("Process output limit must be a positive bounded integer")
    arguments = list(arguments)
    arguments[0] = shutil.which(arguments[0]) or str(Path(arguments[0]).resolve(strict=True))
    if len(json.dumps(arguments).encode("utf-8")) > 32768:
        raise ValueError("Process arguments exceed their limit")
    if env is not None and (
        not isinstance(env, dict)
        or len(env) > 64
        or any(not isinstance(k, str) or not isinstance(v, str) or "\x00" in k + v for k, v in env.items())
        or len(json.dumps(env).encode("utf-8")) > 32768
    ):
        raise ValueError("Process environment overrides must be bounded strings")
    checkpoint()
    job = None
    if os.name == "nt":
        from core.windows_job import WindowsJob

        job = WindowsJob(memory_bytes=memory_bytes, cpu_seconds=cpu_seconds)
    launcher = job is not None or any(value is not None for value in limits.values())
    command = [sys.executable, "-B", str(Path(__file__).with_name("_process_child.py"))] if launcher else arguments
    process = None
    assigned = False
    reader = None
    captured = Future() if stdout_bytes is not None else None

    def read_output():
        try:
            data = process.stdout.read(stdout_bytes + 1)
            if len(data) > stdout_bytes:
                raise ProcessFailed("Process exceeded its output limit")
        except (OSError, ProcessFailed):
            captured.set_exception(ProcessFailed("Process did not provide bounded output"))
        else:
            captured.set_result(data)

    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=None if env is None else {**os.environ, **env},
            stdin=subprocess.PIPE if launcher else subprocess.DEVNULL,
            stdout=subprocess.PIPE if captured is not None else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=job is None,
        )
        if job:
            job.assign(process)
            assigned = True
        if captured is not None:
            reader = threading.Thread(target=read_output, daemon=True)
            reader.start()
        if launcher:
            process.stdin.write(
                json.dumps({"arguments": arguments, "limits": limits, "parent_pid": os.getpid()}).encode("utf-8")
                + b"\n"
            )
            process.stdin.close()
        deadline = time.monotonic() + timeout
        while process.poll() is None:
            checkpoint()
            if captured is not None and captured.done():
                captured.result()
            if time.monotonic() >= deadline:
                raise ProcessTimeout("Process exceeded its deadline")
            time.sleep(0.05)
        checkpoint()
        if process.returncode:
            raise ProcessFailed("Process did not complete successfully")
    finally:
        try:
            if process and process.stdin and not process.stdin.closed:
                process.stdin.close()
            if job:
                if process and not assigned and process.poll() is None:
                    process.kill()
                job.stop()
                if process:
                    process.wait(timeout=5)
            elif process:
                _stop_posix(process)
        except (OSError, subprocess.TimeoutExpired):
            raise ProcessCleanupError("Process-tree termination could not be verified") from None
        if process and process.stdout is not None:
            if reader is not None:
                reader.join(timeout=5)
                if reader.is_alive():
                    raise ProcessCleanupError("Process-output cleanup could not be verified")
            process.stdout.close()
    return captured.result() if captured is not None else None
