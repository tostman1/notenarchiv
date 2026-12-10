"""Local Open Setlist transport with stable ASCII member names."""

import hashlib
import json
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def digest(data):
    return hashlib.sha256(data).hexdigest()


def document_name(identity, source_sha256):
    stable_id = digest(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode())
    return stable_id, f"notenarchiv-{stable_id}-{source_sha256}.pdf"


def _xml_text(value):
    # XML 1.0 disallows control and surrogate characters even in attributes.
    return "".join(
        char
        for char in value
        if char in "\t\n\r" or 0x20 <= ord(char) <= 0xD7FF or 0xE000 <= ord(char) <= 0xFFFD or ord(char) >= 0x10000
    )


def setlist(title, positions):
    root = ElementTree.Element("forScore", kind="setlist", version="1.0", title=_xml_text(title))
    for position in positions:
        title = _xml_text(f"{position['number']}. {position['title']}")
        if path := position.get("filename"):
            ElementTree.SubElement(root, "score", title=title, path=path)
        else:
            suffix = "Noten fehlen" if position["state"] == "MISSING" else "Reserve"
            ElementTree.SubElement(root, "placeholder", title=f"{title} ({suffix})")
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)


def package(manifest, documents, *, maximum, checkpoint):
    output = BytesIO()
    files = [
        *documents.items(),
        ("Setlist.4ss", setlist(manifest["setlist_title"], manifest["positions"])),
        ("manifest.json", json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode()),
    ]
    # The uncompressed bound also limits the memory used for subsequent validation.
    if sum(len(data) for _, data in files) > maximum:
        raise ValueError("forScore package input exceeds its byte limit")
    with ZipFile(output, "w") as archive:
        for name, data in files:
            checkpoint()
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    if output.tell() > maximum:
        raise ValueError("forScore package exceeds its byte limit")
    return output.getvalue()


def compare(previous, current):
    """Compare two package manifests; removed references are informational only."""
    for field in ("project_id", "participant_id", "conductor_id"):
        if previous.get(field) != current.get(field):
            raise ValueError("forScore manifests must belong to the same project and recipient")
    before = previous["documents"]
    before_ids = {row["identity"] for row in before.values()}
    changes = []
    for filename, row in current["documents"].items():
        old = before.get(filename)
        if old is not None and row["sha256"] == old["sha256"]:
            state = "UNCHANGED"
        elif old is not None and row["layout_sha256"] == old["layout_sha256"]:
            state = "COMPATIBLE_LAYOUT"
        elif old is not None:
            raise ValueError("Conflicting forScore document identity")
        else:
            state = "NEW_VERSION" if row["identity"] in before_ids else "NEW"
        changes.append({"filename": filename, "title": row["title"], "status": state})
    current_refs = {row["position_id"]: row.get("filename") for row in current["positions"]}
    removed = [
        {key: row[key] for key in ("position_id", "number", "title", "filename")}
        for row in previous["positions"]
        if row.get("filename") and current_refs.get(row["position_id"]) != row["filename"]
    ]
    return {"documents": changes, "removed_references": removed}
