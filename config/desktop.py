"""Startup and supervised service lifecycle for the installed Windows app."""

import subprocess
import sys
import threading
import time
from contextlib import contextmanager, suppress

WORKER_START_SECONDS = 20
WORKER_STOP_SECONDS = 30


def initialize_database(path):
    """Create a fresh installation. Require an explicit upgrade for an existing schema."""
    from django.core.management import call_command
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    if not path.exists():
        call_command("migrate", interactive=False, verbosity=0)
        return
    executor = MigrationExecutor(connection)
    graph = executor.loader.graph
    if set(executor.loader.applied_migrations) - set(graph.nodes) or executor.migration_plan(graph.leaf_nodes()):
        raise RuntimeError("The installed application and database schema require a coordinated upgrade or restore")


def worker_loop():
    """Run until its supervisor closes the private control pipe."""
    from django.db import connections

    from apps.jobs.services.worker import run_worker
    from config.env import env

    shutdown = threading.Event()

    def wait_for_parent():
        try:
            sys.stdin.buffer.read(1)
        finally:
            shutdown.set()

    threading.Thread(target=wait_for_parent, daemon=True).start()
    try:
        run_worker(env.database_path.parent / "worker.lock", shutdown=shutdown)
    finally:
        connections.close_all()
    return 0


def wait_for_lease(process, previous_generation):
    from apps.jobs.models import WorkerLease

    deadline = time.monotonic() + WORKER_START_SECONDS
    while process.poll() is None and time.monotonic() < deadline:
        if WorkerLease.objects.filter(pk=1, generation__gt=previous_generation, owner__isnull=False).exists():
            return
        time.sleep(0.1)
    raise RuntimeError("The desktop worker did not acquire its lease")


@contextmanager
def worker_service(interpreter, entry, environment, shutdown):
    from apps.jobs.models import WorkerLease
    from core.windows_job import WindowsJob

    lease, _ = WorkerLease.objects.get_or_create(pk=1)
    job = WindowsJob()
    process, monitor = None, None
    try:
        process = subprocess.Popen(
            [interpreter, "-I", "-B", entry, "--worker", "--data-root", environment["NOTENARCHIV_LOCAL_ROOT"]],
            stdin=subprocess.PIPE,
            cwd=entry.parent.parent,
            env={**environment, "NOTENARCHIV_SERVICE": "worker"},
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            job.assign(process)
        except OSError:
            process.kill()
            raise
        process.stdin.write(b"1")
        process.stdin.flush()
        wait_for_lease(process, lease.generation)

        def watch():
            process.wait()
            shutdown.set()

        monitor = threading.Thread(target=watch, daemon=True)
        monitor.start()
        yield process
    finally:
        try:
            if process is not None:
                with suppress(OSError):
                    process.stdin.close()
                try:
                    process.wait(timeout=WORKER_STOP_SECONDS)
                except subprocess.TimeoutExpired:
                    raise RuntimeError("The desktop worker did not stop gracefully") from None
        finally:
            job.stop()
            if monitor is not None:
                monitor.join(timeout=5)
