import json
from io import BytesIO
from types import SimpleNamespace
from xml.etree import ElementTree
from zipfile import ZipFile

from pypdf import PdfReader

from apps.exports.forscore_services import build
from core.forscore import compare, digest
from core.pdf import Processor
from tests.pdf_fixtures import A3, A4, pdf


def sample(processor, *, title='Übung & "Takt"', sizes=(A3,), revised=False):
    states = ("MUSIC", "MISSING", "RESERVE", "MUSIC")
    positions = [
        {"id": f"position-{n}", "arrangement": "arrangement", "work_id": "work", "composer": "Édith"}
        for n in range(1, len(states) + 1)
    ]
    cells = [
        {"position_id": position["id"], "participant_id": "person", "effective_part_id": "part"}
        for position in positions
    ]
    snapshot = SimpleNamespace(
        pk="snapshot",
        sha256="0" * 64,
        kind="FULL",
        payload={
            "project": "project",
            "project_name": "A < B",
            "positions": positions,
            "cells": cells,
            "dependencies": {},
        },
    )
    original = pdf(sizes=sizes)
    pieces = [
        {"number": n, "title": title, "state": state, "data": original if state == "MUSIC" else None}
        for n, state in enumerate(states, 1)
    ]
    if revised:
        pieces.pop()
        positions.pop()
        cells.pop()
    return build(snapshot, {"id": "person", "name": "Änne"}, pieces, processor)


def test_forscore_local_zip_reuses_filename_and_keeps_native_geometry(tmp_path):
    processor = Processor(tmp_path)
    archive, manifest = sample(processor)
    assert sample(processor) == (archive, manifest)
    (filename,) = manifest["documents"]
    with ZipFile(BytesIO(archive)) as bundle:
        assert set(bundle.namelist()) == {filename, "Setlist.4ss", "manifest.json"}
        assert bundle.testzip() is None
        assert json.loads(bundle.read("manifest.json")) == manifest
        xml = ElementTree.fromstring(bundle.read("Setlist.4ss"))
        assert xml.attrib == {"kind": "setlist", "version": "1.0", "title": "A < B – Änne"}
        assert [node.tag for node in xml] == ["score", "placeholder", "placeholder", "score"]
        assert xml[0].attrib["path"] == xml[3].attrib["path"] == filename
        assert "Noten fehlen" in xml[1].attrib["title"]
        assert "Reserve" in xml[2].attrib["title"]
        document = bundle.read(filename)
    assert processor.inspect(document).pages[0].paper == "A3"
    assert digest(document) == manifest["documents"][filename]["sha256"]
    with PdfReader(BytesIO(document)) as reader:
        assert reader.metadata.title == 'Übung & "Takt"'
        assert reader.metadata.author == "Édith"


def test_manifest_distinguishes_metadata_versions_and_removed_references(tmp_path):
    processor = Processor(tmp_path)
    _data, original = sample(processor)
    _data, renamed = sample(processor, title="Neuer Titel", revised=True)
    _data, changed = sample(processor, sizes=(A4, A3))
    assert compare(original, original)["documents"][0]["status"] == "UNCHANGED"
    result = compare(original, renamed)
    assert result["documents"][0]["status"] == "COMPATIBLE_LAYOUT"
    assert [row["number"] for row in result["removed_references"]] == [4]
    assert compare(original, changed)["documents"][0]["status"] == "NEW_VERSION"
    assert compare({**original, "documents": {}}, changed)["documents"][0]["status"] == "NEW"
