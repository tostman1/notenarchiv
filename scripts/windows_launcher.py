"""Start the installed Notenarchiv application and an owned Windows worker."""

import argparse
import os
import stat
import sys
import threading
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ENTRY = Path(__file__).absolute()
APP = ENTRY.parents[1]
INSTALL = APP.parent
BUNDLED = INSTALL / "runtime" / "python.exe"
SYSTEM_ENVIRONMENT = {
    "APPDATA",
    "HOME",
    "LANG",
    "LOCALAPPDATA",
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "WINDIR",
}


def configure(root, *, worker=False):
    inherited = {key: value for key, value in os.environ.items() if key.upper() in SYSTEM_ENVIRONMENT}
    environment = {
        **inherited,
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "NOTENARCHIV_PROFILE": "desktop",
        "NOTENARCHIV_LOCAL_ROOT": str(root),
        "NOTENARCHIV_SERVICE": "worker" if worker else "web",
        "APP_BIND": "127.0.0.1",
        "APP_ALLOWED_HOSTS": "127.0.0.1",
        "DEBUG_MODE": "FALSE",
    }
    os.environ.clear()
    os.environ.update(environment)
    return environment


def guard_files(directory):
    for name in (
        "application.lock",
        "worker.lock",
        "archive.sqlite3-wal",
        "archive.sqlite3-shm",
        "archive.sqlite3-journal",
    ):
        try:
            info = (directory / name).lstat()
        except FileNotFoundError:
            continue
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("An installation state file has an unsafe link or file type")


def prepare_root(root, operator_sid):
    from config.desktop_paths import validate_desktop_root
    from core.files_windows import WindowsSourceRoot
    from core.windows_root_security import root_security_evidence

    if root.is_relative_to(INSTALL) or INSTALL.is_relative_to(root):
        raise ValueError("Installed code must be separate from application data")
    validate_desktop_root(root)
    root.mkdir(exist_ok=True)
    with WindowsSourceRoot(root, inspect_security=True) as pinned:
        security = root_security_evidence(pinned)
        if security.owner_sid != operator_sid or not security.dacl_present or security.dacl_null:
            raise ValueError("The per-user application data requires an owned directory with a Windows ACL")
        directory = root / "data"
        directory.mkdir(exist_ok=True)
        with WindowsSourceRoot(directory):
            guard_files(directory)
    return directory


def launch(args, root, operator_sid):
    from core.locking import ProcessLock

    directory = prepare_root(root, operator_sid)
    environment = configure(root)
    with ProcessLock(directory / "application.lock"):
        import django

        django.setup()
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections

        from config.desktop import initialize_database
        from config.env import env

        try:
            if args.update_database or args.restore_database:
                from config.desktop_upgrade import prepare_database, replace_database
                from core.files_windows import WindowsSourceRoot

                recovery = root / "recovery"
                recovery.mkdir(exist_ok=True)
                with WindowsSourceRoot(directory), WindowsSourceRoot(recovery):
                    backup = replace_database(
                        env.database_path,
                        recovery,
                        lambda path: prepare_database(path, migrate=args.update_database),
                        restore_id=args.restore_database,
                    )
                sys.stdout.write(f"Datenbank geprüft. Vorherigen Stand als Sicherung {backup} aufbewahrt.\n")
                return
            initialize_database(env.database_path)
            if args.create_archivist or not get_user_model().objects.exists():
                call_command("create_archivist", username=args.username, random_password=args.random_password)
                if args.create_archivist:
                    return
            serve_application(args, environment)
        finally:
            connections.close_all()


def serve_application(args, environment):
    from django.core.wsgi import get_wsgi_application
    from django.db import connections

    from config.desktop import worker_service
    from config.desktop_web import loopback_server

    shutdown = threading.Event()
    stop_requested = threading.Event()
    web_failures = []

    def wait_for_operator():
        sys.stdin.readline()
        stop_requested.set()
        shutdown.set()

    with (
        loopback_server(get_wsgi_application(), shutdown, port=args.port) as (port, serve),
        worker_service(BUNDLED, ENTRY, environment, shutdown) as worker,
    ):
        origin = f"http://127.0.0.1:{port}"

        def listen():
            try:
                serve()
            except Exception:
                web_failures.append(True)
                shutdown.set()
            finally:
                connections.close_all()

        web = threading.Thread(target=listen, daemon=True)
        web.start()
        try:
            opener = build_opener(ProxyHandler({}))
            with opener.open(origin + "/healthz", timeout=5) as response:
                if response.status != 200:
                    raise RuntimeError("The installed web listener was not ready")
            sys.stdout.write(f"Notenarchiv: {origin}/\nZum Beenden Eingabetaste drücken.\n")
            sys.stdout.flush()
            if not args.no_browser:
                os.startfile(origin + "/")
            threading.Thread(target=wait_for_operator, daemon=True).start()
            while not shutdown.wait(0.25):
                pass
            if web_failures or (worker.poll() is not None and not stop_requested.is_set()):
                raise RuntimeError("An installed service exited unexpectedly")
        except KeyboardInterrupt:
            stop_requested.set()
        finally:
            shutdown.set()
            web.join(timeout=10)
            if web.is_alive():
                raise RuntimeError("The installed web listener did not stop gracefully")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument(
        "--create-archivist", action="store_true", help="Create an archivist with an interactive password"
    )
    mode.add_argument("--update-database", action="store_true", help="Back up and upgrade the stopped database")
    mode.add_argument("--restore-database", metavar="BACKUP", help="Restore a matching retained database backup")
    parser.add_argument("--username", help="Username for explicit account creation")
    parser.add_argument("--random-password", action="store_true", help="Print a generated password once during setup")
    parser.add_argument("--port", type=int, default=0, help="Local port, or zero to choose an available port")
    parser.add_argument(
        "--no-browser", action="store_true", help="Show the local URL without launching the system browser"
    )
    parser.add_argument("--data-root", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if os.name != "nt" or Path(sys.executable).absolute() != BUNDLED or not 0 <= args.port <= 65535:
        parser.error("Use the installed private Windows runtime and a valid local port")
    if (args.username or args.random_password) and not args.create_archivist:
        parser.error("Account options require --create-archivist")
    if args.worker and sys.stdin.buffer.read(1) != b"1":
        return 1  # Do not initialize until the supervisor contains this process.
    sys.path.insert(0, str(APP))
    from config.desktop_paths import application_running, local_app_data, validate_desktop_root
    from core.files_windows import WindowsSourceRoot
    from core.windows_security import capabilities, current_process_token

    try:
        token = current_process_token()
        if capabilities(token).token_policy_rejections:
            raise ValueError("The installed application requires a normal non-administrative user")
        root = args.data_root or local_app_data() / "Notenarchiv"
        with WindowsSourceRoot(INSTALL), application_running():
            if args.worker:
                validate_desktop_root(root)
                configure(root, worker=True)
                import django

                django.setup()
                from config.desktop import worker_loop

                return worker_loop()
            launch(args, root, token.user_sid)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as failure:
        sys.stderr.write(f"Notenarchiv konnte nicht gestartet oder sicher beendet werden ({type(failure).__name__}).\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
