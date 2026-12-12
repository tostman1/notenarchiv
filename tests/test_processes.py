"""Real owned child/grandchild cleanup on cancellation, deadline and normal exit."""

import os
import sys
import time

import pytest

from core.processes import ProcessFailed, ProcessTimeout, run_process


@pytest.mark.parametrize("mode", ["timeout", "cancel", "normal"])
def test_process_tree_stops_before_return(tmp_path, mode):
    pulse = tmp_path / "synthetic-pulse"
    child = (
        "import pathlib,sys,time; p=pathlib.Path(sys.argv[1]); "
        "exec('while True:\\n p.write_text(str(time.monotonic()))\\n time.sleep(.02)')"
    )
    # The child and grandchild are both test-owned and started by this helper.
    parent = f"import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',{child!r},sys.argv[1]]); " + (
        "time.sleep(.4)" if mode == "normal" else "time.sleep(30)"
    )

    class SyntheticCancellation(Exception):
        pass

    def checkpoint():
        if mode == "cancel" and pulse.exists():
            raise SyntheticCancellation

    expected = {"timeout": ProcessTimeout, "cancel": SyntheticCancellation}
    if mode in expected:
        with pytest.raises(expected[mode]):
            run_process([sys.executable, "-c", parent, str(pulse)], timeout=1.5, checkpoint=checkpoint)
    else:
        run_process([sys.executable, "-c", parent, str(pulse)], timeout=5, checkpoint=checkpoint)
    assert pulse.exists()
    before = pulse.read_bytes()
    time.sleep(0.15)
    assert pulse.read_bytes() == before


def test_process_failures_do_not_expose_output():
    with pytest.raises(ProcessFailed) as error:
        run_process([sys.executable, "-c", "import sys; print('synthetic-private'); sys.exit(1)"], timeout=5)
    assert "synthetic-private" not in str(error.value)


def test_owned_process_returns_only_explicitly_bounded_stdout():
    command = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'synthetic-private')"]
    assert run_process(command, timeout=5) is None
    assert run_process(command, timeout=5, stdout_bytes=17) == b"synthetic-private"
    with pytest.raises(ProcessFailed) as error:
        run_process(command, timeout=5, stdout_bytes=16)
    assert "synthetic-private" not in str(error.value)


@pytest.mark.parametrize(
    "arguments,timeout", [("echo unsafe", 1), ([], 1), (["invalid"], 0), (["invalid"], float("inf"))]
)
def test_invalid_process_contract_is_rejected(arguments, timeout):
    with pytest.raises(ValueError):
        run_process(arguments, timeout=timeout)


def test_actual_process_memory_limit_precedes_target_allocation():
    script = "import sys; exec('try:\\n bytearray(1024*1024*1024)\\nexcept MemoryError:\\n sys.exit(0)'); sys.exit(3)"
    run_process([sys.executable, "-c", script], timeout=10, memory_bytes=128 * 1024 * 1024)


def test_actual_process_cpu_limit_stops_busy_target():
    with pytest.raises(ProcessFailed):
        run_process([sys.executable, "-c", "while True: pass"], timeout=10, cpu_seconds=1)


@pytest.mark.skipif(
    os.name == "nt", reason="POSIX RLIMIT_FSIZE; PDF output has an independent cross-platform writer cap"
)
def test_actual_process_file_limit(tmp_path):
    script = "import pathlib,sys; pathlib.Path(sys.argv[1]).write_bytes(b'x'*10000)"
    target = tmp_path / "bounded"
    with pytest.raises(ProcessFailed):
        run_process([sys.executable, "-c", script, str(target)], timeout=5, file_bytes=1024)
    assert target.stat().st_size <= 1024


@pytest.mark.parametrize("limits", [{"memory_bytes": -1}, {"cpu_seconds": 3601}, {"file_bytes": True}])
def test_invalid_resource_limits_fail_before_launch(limits):
    with pytest.raises(ValueError):
        run_process([sys.executable, "-c", "pass"], timeout=1, **limits)


def test_bounded_environment_reaches_owned_child(tmp_path):
    target = tmp_path / "environment"
    run_process(
        [
            sys.executable,
            "-c",
            "import os,pathlib,sys; pathlib.Path(sys.argv[1]).write_text(os.environ['OMP_THREAD_LIMIT'])",
            str(target),
        ],
        timeout=10,
        env={"OMP_THREAD_LIMIT": "2"},
    )
    assert target.read_text() == "2"
    for env in ({"bad\0key": "x"}, {"x": 2}, {"x": "x" * 32769}):
        with pytest.raises(ValueError):
            run_process([sys.executable, "-c", "pass"], timeout=1, env=env)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux parent-death binding")
def test_resource_limited_child_stops_when_owning_worker_process_dies(tmp_path):
    import subprocess

    pulse = tmp_path / "synthetic-owner-pulse"
    child = "import pathlib,sys,time; p=pathlib.Path(sys.argv[1]); " + (
        "exec('while True:\\n p.write_text(str(time.monotonic()))\\n time.sleep(.02)')"
    )
    owner = "from core.processes import run_process; import sys; " + (
        f"run_process([sys.executable,'-c',{child!r},sys.argv[1]],timeout=30,memory_bytes=134217728)"
    )
    process = subprocess.Popen([sys.executable, "-c", owner, str(pulse)])
    try:
        deadline = time.monotonic() + 10
        while not pulse.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert pulse.exists()
        process.kill()
        process.wait(timeout=5)
        time.sleep(0.1)
        before = pulse.read_bytes()
        time.sleep(0.2)
        assert pulse.read_bytes() == before
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)
