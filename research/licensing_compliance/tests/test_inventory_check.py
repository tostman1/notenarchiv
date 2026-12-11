"""Synthetic mutation tests; no external downloads or private artifacts."""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "check_distribution.py"
ROOT = SCRIPT.parents[2]
spec = importlib.util.spec_from_file_location("distribution_inventory", SCRIPT)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


@pytest.fixture
def tree(tmp_path):
    for name in ("uv.lock", "pyproject.toml", "Dockerfile", "deploy/windows/components.json"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    shutil.copytree(ROOT / "static/vendor", tmp_path / "static/vendor")
    inventory, problems = tool.build_inventory(tmp_path)
    assert not problems
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps(inventory), encoding="utf-8")
    return tmp_path, baseline


def check(tree):
    root, baseline = tree
    return tool.main(["check", "--root", str(root), "--baseline", str(baseline)])


def test_real_repository_anchor():
    baseline = SCRIPT.parent / "baseline_inventory.json"
    assert tool.main(["check", "--root", str(ROOT), "--baseline", str(baseline)]) == 0


def test_reproducible_build_and_report(tree, capsys):
    root, _ = tree
    first, problems = tool.build_inventory(root)
    second, _ = tool.build_inventory(root)
    assert not problems and first == second
    assert check(tree) == 0
    report = capsys.readouterr().out
    assert check(tree) == 0
    assert report == capsys.readouterr().out
    outputs = [root / "first.json", root / "second.json"]
    for output in outputs:
        assert tool.main(["build", "--root", str(root), "--output", str(output)]) == 0
    assert outputs[0].read_bytes() == outputs[1].read_bytes()


@pytest.mark.parametrize("name", ["uv.lock", "pyproject.toml", "Dockerfile"])
def test_input_byte_drift(tree, name):
    path = tree[0] / name
    with path.open("ab") as stream:
        stream.write(b"\n# synthetic change\n")
    assert check(tree) == 1


@pytest.mark.parametrize("action", ["add", "remove", "modify"])
def test_vendor_drift(tree, action):
    path = tree[0] / "static/vendor/htmx/LICENSE"
    if action == "add":
        path.with_name("synthetic.txt").write_text("synthetic", encoding="utf-8")
    elif action == "remove":
        path.unlink()
    else:
        path.write_text("synthetic", encoding="utf-8")
    assert check(tree) == 1


def test_windows_component_drift(tree):
    path = tree[0] / "deploy/windows/components.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["components"][0]["version"] = "synthetic"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert check(tree) == 1


@pytest.mark.parametrize(
    "section,key,value",
    [
        ("packages", "django", {"version": "0", "scope": "dev", "markers": []}),
        ("packages", "synthetic", {"version": "0", "scope": "runtime", "markers": []}),
        ("docker", "base_image", "synthetic"),
    ],
)
def test_baseline_structured_drift(tree, section, key, value):
    baseline = tree[1]
    data = json.loads(baseline.read_text(encoding="utf-8"))
    data[section][key] = value
    baseline.write_text(json.dumps(data), encoding="utf-8")
    assert check(tree) == 1


def test_pdfjs_internal_manifest_mismatch(tree):
    path = tree[0] / "static/vendor/pdfjs/SHA256.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data[next(iter(data))] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    assert check(tree) == 2


@pytest.mark.parametrize("value", ["{", "null", "[]", '{"packages": [1]}'])
def test_malformed_baseline(tree, value):
    tree[1].write_text(value, encoding="utf-8")
    assert check(tree) == 2


def test_missing_lock(tree):
    (tree[0] / "uv.lock").unlink()
    assert check(tree) == 2


def test_unsupported_lock(tree):
    path = tree[0] / "uv.lock"
    path.write_text(path.read_text(encoding="utf-8").replace("version = 1", "version = 999", 1), encoding="utf-8")
    assert check(tree) == 2


def test_htmx_checkout_line_endings(tree):
    path = tree[0] / "static/vendor/htmx/LICENSE"
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert check(tree) == 0


@pytest.mark.parametrize("name", ["uv.lock", "pyproject.toml", "Dockerfile"])
def test_repository_text_checkout_line_endings(tree, name):
    root, _ = tree
    path = root / name
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    path.write_bytes(lf)
    first, problems = tool.build_inventory(root)
    assert not problems and check(tree) == 0
    path.write_bytes(lf.replace(b"\n", b"\r\n"))
    second, problems = tool.build_inventory(root)
    assert not problems and check(tree) == 0
    assert first == second
    assert tool.render_report("OK", first, []) == tool.render_report("OK", second, [])
