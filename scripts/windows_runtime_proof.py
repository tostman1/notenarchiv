"""Entrypoint for the installed Windows technique preview."""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    app = Path(__file__).resolve().parents[1]
    bundled = app.parent / "runtime" / "python.exe"
    if Path(sys.executable).resolve() != bundled.resolve():
        raise RuntimeError("The installed proof must use its private interpreter")
    if args.interactive:
        sys.stdout.write(
            "Notenarchiv – Technikvorschau\n"
            "Geprüft wird die private Laufzeit mit einem temporären, synthetischen Archiv.\n"
        )
        sys.stdout.flush()
    result = subprocess.run(
        [bundled, "-I", "-B", app / "scripts" / "portable_runtime_smoke.py", "--waitress"],
        cwd=app,
        timeout=90,
        check=False,
    )
    if args.interactive:
        message = "Laufzeitprüfung erfolgreich." if result.returncode == 0 else "Laufzeitprüfung fehlgeschlagen."
        sys.stdout.write(f"\n{message}\n")
        input("Zum Schließen Eingabetaste drücken.\n")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
