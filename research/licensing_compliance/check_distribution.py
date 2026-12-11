"""Deterministic distribution-compliance inventory and drift check (WP-51, OP-06).

This tool is intentionally dependency-free (Python 3.12 standard library only) and
reproducible: the same repository tree always produces the same baseline bytes and
the same report bytes. It downloads nothing, never modifies the tree, and never
judges the legal correctness of a license; it only pins the *structure* of the
distribution inventory so that any drift fails closed.

Pinned inputs (checked against the checked-in ``baseline_inventory.json``):

* the resolved Python dependency closure in ``uv.lock`` (exact versions, runtime
  versus dev scopes, and the platform markers on dependency edges),
* the LF-normalized ``uv.lock`` repository text (SHA-256),
* the pinned container inputs in ``Dockerfile`` (base image, uv build image and
  every ``apk add`` package pin),
* the pinned Windows build components in ``deploy/windows/components.json``,
* every shipped vendor asset under ``static/vendor/`` by SHA-256.

License classifications, their evidence and the open legal-review items live in
``docs/LICENSES.md`` and ``docs/licensing/distribution-compliance.md``.

Modes:

    python check_distribution.py build --root <repo> [--output baseline_inventory.json]
    python check_distribution.py check --root <repo> --baseline baseline_inventory.json [--report report.md]

Exit codes: 0 = OK (no drift), 1 = drift, 2 = environment or usage error
(fail-closed).
"""

# ruff: noqa: T201
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

SCHEMA_VERSION = 1
VENDOR_DIR = "static/vendor"
PDFJS_SHA256 = "static/vendor/pdfjs/SHA256.json"
SUPPORTED_LOCK_VERSIONS = (1, 2)

APK_PIN_RE = re.compile(r"([A-Za-z0-9][A-Za-z0-9_.+-]*)=([0-9][A-Za-z0-9.+-]*)")
FROM_RE = re.compile(r"^\s*FROM\s+(\S+)(?:\s+AS\s+(\S+))?\s*$")


class InventoryError(Exception):
    """Fail-closed condition: the tree is missing or malformed."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_repository_text(path: Path) -> str:
    """Ignore only Git checkout CRLF translation; preserve all other bytes."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read_text(path: Path, what: str) -> str:
    if not path.is_file():
        raise InventoryError(f"missing required file: {what} ({path})")
    return path.read_text(encoding="utf-8")


def parse_lock(root: Path) -> dict:
    """Parse uv.lock into metadata, the project node and package/edge tables."""
    lock_text = read_text(root / "uv.lock", "uv.lock")
    try:
        data = tomllib.loads(lock_text)
    except tomllib.TOMLDecodeError as exc:
        raise InventoryError(f"uv.lock is not valid TOML: {exc}") from exc
    version = data.get("version")
    if version not in SUPPORTED_LOCK_VERSIONS:
        raise InventoryError(f"unsupported uv.lock version: {version!r}")

    packages: dict[str, dict] = {}
    edges: list[tuple[str, str, str, str]] = []  # (from, to, marker, context)
    project = None
    for entry in data.get("package", []):
        name = str(entry.get("name", "")).strip().lower()
        if not name:
            raise InventoryError("uv.lock package entry without a name")
        if name in packages:
            raise InventoryError(f"duplicate uv.lock package: {name}")
        source = entry.get("source") or {}
        if source.get("virtual") == ".":
            if project is not None:
                raise InventoryError("uv.lock contains more than one virtual project")
            project = {"node": entry, "name": name}
            continue
        dependencies = entry.get("dependencies") or []
        packages[name] = {
            "version": str(entry.get("version", "")),
            "dependencies": [(str(dep.get("name", "")).lower(), str(dep.get("marker", ""))) for dep in dependencies],
        }
        for dep_name, marker in packages[name]["dependencies"]:
            edges.append((name, dep_name, marker, "package"))
    if project is None:
        raise InventoryError("uv.lock has no virtual project node")

    meta = project["node"].get("metadata") or {}
    runtime_deps = [str(dep.get("name", "")).lower() for dep in meta.get("requires-dist", [])]
    dev_groups = meta.get("requires-dev") or {}
    dev_deps: list[str] = []
    for group in sorted(dev_groups):
        dev_deps.extend(str(dep.get("name", "")).lower() for dep in dev_groups[group])
    for dep_name in runtime_deps:
        edges.append(("project", dep_name, "", "runtime"))
    for dep_name in dev_deps:
        edges.append(("project", dep_name, "", "dev"))
    return {
        "lock_bytes_sha256": sha256_repository_text(root / "uv.lock"),
        "version": version,
        "revision": data.get("revision"),
        "requires_python": str(data.get("requires-python", "")),
        "project_name": project["name"],
        "project_version": str(project["node"].get("version", "")),
        "runtime_deps": runtime_deps,
        "dev_deps": dev_deps,
        "packages": packages,
        "edges": edges,
    }


def compute_scopes(lock: dict) -> tuple[dict[str, str], dict[str, list[str]], list[str]]:
    """Return (scopes, markers, unreachable) by context reachability from the project."""
    reachable: dict[str, set[str]] = {}
    for context in ("runtime", "dev"):
        seeds = [d for d in (lock["runtime_deps"] if context == "runtime" else lock["dev_deps"])]
        queue = list(seeds)
        seen: set[str] = set()
        while queue:
            name = queue.pop()
            if name in seen:
                continue
            seen.add(name)
            reachable.setdefault(name, set()).add(context)
            for dep_name, _marker in lock["packages"].get(name, {}).get("dependencies", []):
                if dep_name not in seen:
                    queue.append(dep_name)
    scopes: dict[str, str] = {}
    for name in sorted(reachable):
        contexts = sorted(reachable[name])
        scopes[name] = "+".join(contexts)
    markers: dict[str, set[str]] = {}
    for _from, to, marker, _context in lock["edges"]:
        if marker and to in lock["packages"]:
            markers.setdefault(to, set()).add(marker)
    unreachable = sorted(name for name in lock["packages"] if name not in reachable)
    return scopes, {name: sorted(set_) for name, set_ in sorted(markers.items())}, unreachable


def parse_dockerfile(root: Path) -> dict:
    text = read_text(root / "Dockerfile", "Dockerfile")
    joined: list[str] = []
    buffer = ""
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if buffer:
            buffer = buffer + " " + line.lstrip()
            if line.endswith("\\"):
                buffer = buffer[:-1].rstrip()
                continue
            joined.append(buffer)
            buffer = ""
        elif line.endswith("\\"):
            buffer = line[:-1].rstrip()
        else:
            joined.append(line)
    if buffer:
        joined.append(buffer)

    froms: dict[str | None, str] = {}
    apk_pins: dict[str, str] = {}
    for line in joined:
        match = FROM_RE.match(line)
        if match:
            froms[match.group(2)] = match.group(1)
            continue
        if line.lstrip().startswith("RUN") and "apk add" in line:
            for name, version in APK_PIN_RE.findall(line):
                apk_pins[name] = version
    if froms.get("uv") is None:
        raise InventoryError("Dockerfile: pinned 'FROM ... AS uv' build image not found")
    if froms.get("python-base") is None:
        raise InventoryError("Dockerfile: pinned 'FROM ... AS python-base' image not found")
    if not apk_pins:
        raise InventoryError("Dockerfile: no pinned 'apk add' packages found")
    return {
        "build_image": froms["uv"],
        "base_image": froms["python-base"],
        "apk_packages": apk_pins,
    }


def load_windows_components(root: Path) -> dict:
    data = json.loads(read_text(root / "deploy" / "windows" / "components.json", "deploy/windows/components.json"))
    if not isinstance(data, dict) or "schema" not in data or not isinstance(data.get("components"), list):
        raise InventoryError("deploy/windows/components.json must be an object with schema and components")
    return {"schema": data["schema"], "components": data["components"]}


def scan_vendor_tree(root: Path) -> dict[str, str]:
    vendor_root = root / VENDOR_DIR
    if not vendor_root.is_dir():
        raise InventoryError(f"missing required directory: {VENDOR_DIR}")
    tree: dict[str, str] = {}
    for path in sorted(vendor_root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            # HTMX predates binary attributes: compare Git-normalized LF text.
            # PDF.js assets retain exact bytes through their existing attributes.
            tree[rel] = (
                hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                if rel.startswith("static/vendor/htmx/")
                else sha256_file(path)
            )
    if not tree:
        raise InventoryError(f"{VENDOR_DIR} contains no files")
    return tree


def vendor_internal_consistency(root: Path, tree: dict[str, str]) -> list[str]:
    """Cross-check static/vendor/pdfjs/SHA256.json against the actual tree."""
    problems: list[str] = []
    sha_path = root / PDFJS_SHA256
    if not sha_path.is_file():
        return problems
    try:
        manifest = json.loads(sha_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"vendor-internal: {PDFJS_SHA256} is not valid JSON: {exc}"]
    for rel in sorted(manifest):
        expected = manifest[rel]
        key = f"static/vendor/pdfjs/{rel}"
        actual = tree.get(key)
        if actual is None:
            problems.append(f"vendor-internal: {PDFJS_SHA256} lists missing file {key}")
        elif actual != expected:
            problems.append(f"vendor-internal: {key} hash differs from {PDFJS_SHA256} entry")
    for key in sorted(tree):
        if key == PDFJS_SHA256 or key.endswith("/.gitattributes"):
            continue  # the manifest cannot list itself
        if key.startswith("static/vendor/pdfjs/") and key not in {f"static/vendor/pdfjs/{r}" for r in manifest}:
            problems.append(f"vendor-internal: {key} is not listed in {PDFJS_SHA256}")
    return problems


def build_inventory(root: Path) -> tuple[dict, list[str]]:
    """Compute the inventory; returns (inventory, problems). Empty problems = clean."""
    problems: list[str] = []
    lock = parse_lock(root)
    scopes, markers, unreachable = compute_scopes(lock)
    packages = {
        name: {
            "version": lock["packages"][name]["version"],
            "scope": scopes.get(name, "unreachable"),
            "markers": markers.get(name, []),
        }
        for name in sorted(lock["packages"])
    }
    for name in unreachable:
        problems.append(f"lock package not reachable from the project: {name}")
    vendor_tree = scan_vendor_tree(root)
    problems.extend(vendor_internal_consistency(root, vendor_tree))
    pyproject_text = read_text(root / "pyproject.toml", "pyproject.toml")
    try:
        pyproject = tomllib.loads(pyproject_text)
    except tomllib.TOMLDecodeError as exc:
        raise InventoryError(f"pyproject.toml is not valid TOML: {exc}") from exc
    project_meta = pyproject.get("project") or {}
    inventory = {
        "schema": SCHEMA_VERSION,
        "input_hashes": {name: sha256_repository_text(root / name) for name in ("Dockerfile", "pyproject.toml")},
        "lock": {
            "sha256": lock["lock_bytes_sha256"],
            "version": lock["version"],
            "revision": lock["revision"],
            "requires_python": lock["requires_python"],
        },
        "project": {
            "name": lock["project_name"],
            "version": lock["project_version"],
            "requires_python": str(project_meta.get("requires-python", "")),
        },
        "packages": packages,
        "docker": parse_dockerfile(root),
        "windows_components": load_windows_components(root),
        "vendor_tree": vendor_tree,
    }
    return inventory, problems


def diff_inventories(baseline: dict, actual: dict) -> list[str]:
    """Deterministic, sorted list of human-readable drift items."""
    drift: list[str] = []
    for section in ("lock", "project", "input_hashes"):
        base = baseline.get(section) or {}
        comp = actual.get(section) or {}
        for key in sorted(set(base) | set(comp)):
            if base.get(key) != comp.get(key):
                drift.append(f"{section}.{key}: baseline={base.get(key)!r} actual={comp.get(key)!r}")
    if baseline.get("schema") != actual.get("schema"):
        drift.append(f"schema: baseline={baseline.get('schema')!r} actual={actual.get('schema')!r}")
    base_pkgs = baseline.get("packages") or {}
    comp_pkgs = actual.get("packages") or {}
    for name in sorted(set(base_pkgs) - set(comp_pkgs)):
        drift.append(f"package.{name}: removed from lock (baseline version {base_pkgs[name]['version']})")
    for name in sorted(set(comp_pkgs) - set(base_pkgs)):
        drift.append(f"package.{name}: added to lock (version {comp_pkgs[name]['version']})")
    for name in sorted(set(base_pkgs) & set(comp_pkgs)):
        for key in ("version", "scope", "markers"):
            if base_pkgs[name].get(key) != comp_pkgs[name].get(key):
                drift.append(
                    f"package.{name}.{key}: baseline={base_pkgs[name].get(key)!r} actual={comp_pkgs[name].get(key)!r}"
                )
    base_docker = baseline.get("docker") or {}
    comp_docker = actual.get("docker") or {}
    for key in ("build_image", "base_image"):
        if base_docker.get(key) != comp_docker.get(key):
            drift.append(f"docker.{key}: baseline={base_docker.get(key)!r} actual={comp_docker.get(key)!r}")
    base_apk = base_docker.get("apk_packages") or {}
    comp_apk = comp_docker.get("apk_packages") or {}
    for name in sorted(set(base_apk) - set(comp_apk)):
        drift.append(f"docker.apk_packages.{name}: removed (baseline {base_apk[name]})")
    for name in sorted(set(comp_apk) - set(base_apk)):
        drift.append(f"docker.apk_packages.{name}: added ({comp_apk[name]})")
    for name in sorted(set(base_apk) & set(comp_apk)):
        if base_apk[name] != comp_apk[name]:
            drift.append(f"docker.apk_packages.{name}: baseline={base_apk[name]} actual={comp_apk[name]}")
    base_win = baseline.get("windows_components") or {}
    comp_win = actual.get("windows_components") or {}
    if base_win.get("schema") != comp_win.get("schema"):
        drift.append(
            f"windows_components.schema: baseline={base_win.get('schema')!r} actual={comp_win.get('schema')!r}"
        )
    base_comps = base_win.get("components") or []
    comp_comps = comp_win.get("components") or []
    for index in range(max(len(base_comps), len(comp_comps))):
        base_c = base_comps[index] if index < len(base_comps) else None
        comp_c = comp_comps[index] if index < len(comp_comps) else None
        if base_c is None:
            drift.append(
                f"windows_components[{index}]: added ({comp_c.get('name') if isinstance(comp_c, dict) else comp_c!r})"
            )
            continue
        if comp_c is None:
            drift.append(
                f"windows_components[{index}]: removed ({base_c.get('name') if isinstance(base_c, dict) else base_c!r})"
            )
            continue
        for key in sorted(set(base_c) | set(comp_c)):
            if base_c.get(key) != comp_c.get(key):
                drift.append(
                    f"windows_components[{index}].{key}: baseline={base_c.get(key)!r} actual={comp_c.get(key)!r}"
                )
    base_vendor = baseline.get("vendor_tree") or {}
    comp_vendor = actual.get("vendor_tree") or {}
    for rel in sorted(set(base_vendor) - set(comp_vendor)):
        drift.append(f"vendor.{rel}: removed")
    for rel in sorted(set(comp_vendor) - set(base_vendor)):
        drift.append(f"vendor.{rel}: added")
    for rel in sorted(set(base_vendor) & set(comp_vendor)):
        if base_vendor[rel] != comp_vendor[rel]:
            drift.append(f"vendor.{rel}: modified")
    return sorted(drift)


def render_report(status: str, inventory: dict | None, items: list[str]) -> str:
    lines = ["# Distribution inventory check", f"Status: {status}", ""]
    if inventory is not None:
        lock = inventory["lock"]
        lines += [
            "## Lock",
            f"- uv.lock LF-normalized SHA-256: {lock['sha256']}",
            f"- lock version/revision: {lock['version']}/{lock['revision']}",
            f"- lock requires-python: {lock['requires_python']}",
            "",
            "## Project",
            f"- {inventory['project']['name']} {inventory['project']['version']} "
            f"(requires-python {inventory['project']['requires_python']})",
            "",
        ]
        packages = inventory["packages"]
        runtime = sum(1 for p in packages.values() if "runtime" in p["scope"])
        dev = sum(1 for p in packages.values() if "dev" in p["scope"])
        lines += [f"## Packages ({len(packages)}; runtime {runtime}, dev {dev})", ""]
        for name, entry in packages.items():
            marker = ", ".join(entry["markers"]) if entry["markers"] else "-"
            lines.append(f"- {name} {entry['version']} scope={entry['scope']} markers={marker}")
        docker = inventory["docker"]
        lines += [
            "",
            "## Docker",
            f"- base image: {docker['base_image']}",
            f"- uv build image: {docker['build_image']}",
            f"- apk pins: {', '.join(f'{k}={v}' for k, v in sorted(docker['apk_packages'].items()))}",
            "",
        ]
        win = inventory["windows_components"]
        lines += [f"## Windows build components ({len(win['components'])})", ""]
        for index, comp in enumerate(win["components"]):
            lines.append(
                f"- [{index}] {comp.get('name')} {comp.get('version')} "
                f"(sha256 {str(comp.get('sha256', ''))[:16]}..., {comp.get('license')}, {comp.get('destination')})"
            )
        lines += ["", f"## Vendor files ({len(inventory['vendor_tree'])})", ""]
    if items:
        lines += ["## " + ("Drift" if status == "DRIFT" else "Errors"), ""]
        lines += [f"- {item}" for item in items]
    return "\n".join(lines) + "\n"


def emit(report: str, report_path: str | None) -> None:
    if report_path:
        Path(report_path).write_text(report, encoding="utf-8")
    print(report, end="")


def run_build(args: argparse.Namespace) -> int:
    root = Path(args.root)
    try:
        inventory, problems = build_inventory(root)
    except InventoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if problems:
        emit(render_report("ERROR", None, problems), getattr(args, "report", None))
        return 2
    payload = json.dumps(inventory, indent=2, sort_keys=True) + "\n"
    output = Path(args.output) if args.output else None
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload, encoding="utf-8")
    emit(
        "baseline written"
        + (f" to {output}" if output else "")
        + f": {len(inventory['packages'])} packages, {len(inventory['vendor_tree'])} vendor files\n",
        None,
    )
    return 0


def run_check(args: argparse.Namespace) -> int:
    root = Path(args.root)
    try:
        baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        if type(baseline) is not dict or baseline.get("schema") != SCHEMA_VERSION:
            raise ValueError("unsupported baseline schema")
        for section in ("lock", "project", "input_hashes", "packages", "docker", "windows_components", "vendor_tree"):
            if type(baseline.get(section)) is not dict:
                raise ValueError("invalid baseline section")
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read baseline {args.baseline}: {exc}", file=sys.stderr)
        return 2
    try:
        actual, problems = build_inventory(root)
    except InventoryError as exc:
        emit(render_report("ERROR", None, [str(exc)]), args.report)
        return 2
    if problems:
        emit(render_report("ERROR", None, problems), args.report)
        return 2
    drift = diff_inventories(baseline, actual)
    if drift:
        emit(render_report("DRIFT", actual, drift), args.report)
        return 1
    emit(render_report("OK", actual, []), args.report)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="compute the baseline inventory from the repository tree")
    build.add_argument("--root", required=True, help="repository root")
    build.add_argument("--output", default=None, help="baseline JSON output path")
    build.set_defaults(func=run_build)
    check = sub.add_parser("check", help="compare the repository tree against a baseline")
    check.add_argument("--root", required=True, help="repository root")
    check.add_argument("--baseline", required=True, help="baseline inventory JSON path")
    check.add_argument("--report", default=None, help="optional report file (stdout always shows the report)")
    check.set_defaults(func=run_check)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"error: malformed or unavailable inventory input ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
