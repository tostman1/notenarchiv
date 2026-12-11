"""Build a package from the generation worker's already resolved reading inputs."""

from importlib.metadata import version

from core.forscore import digest, document_name, package

# Revise when page-copy behavior changes. The pypdf version is part of the proof.
RENDERER = "forscore-native-1"


def build(snapshot, person, pieces, processor):
    payload = snapshot.payload
    conductor = snapshot.kind == "CONDUCTOR"
    cells = {c["position_id"]: c for c in payload["cells"] if c["participant_id"] == person["id"]}
    dependencies = payload["dependencies"]
    arrangements = {row["id"]: row for row in dependencies.get("arrangements", [])}
    arrangements.update(payload.get("piece_metadata", {}))
    works = {row["id"]: row for row in dependencies.get("works", [])}
    sources = {row["id"]: row["source_file_id"] for row in dependencies.get("versions", [])}
    manifest = {
        "schema": 1,
        "renderer": RENDERER,
        "kind": snapshot.kind,
        "project_id": payload["project"],
        "snapshot_id": str(snapshot.pk),
        "snapshot_sha256": snapshot.sha256,
        "participant_id": None if conductor else person["id"],
        "conductor_id": person["id"] if conductor else None,
        "participant_name": person["name"],
        "setlist_title": f"{payload['project_name']} – {person['name']}",
        "positions": [],
        "documents": {},
    }
    documents = {}
    total = 0
    renderer = f"{RENDERER}/pypdf/{version('pypdf')}".encode()
    for position, piece in zip(payload["positions"], pieces, strict=True):
        processor.checkpoint()
        cell = cells[position["id"]]
        item = {
            "position_id": position["id"],
            "number": piece["number"],
            "title": piece["title"],
            "state": piece["state"],
            "input": cell,
        }
        manifest["positions"].append(item)
        if piece["state"] != "MUSIC":
            continue
        content = cell.get("content") or {}
        role = content.get("score_metadata", {}).get("score_role")
        if conductor and role is None:
            role = person["score_role"]
        work_id = position.get("work_id") or arrangements.get(position["arrangement"], {}).get("work_id")
        identity = {
            "work_id": work_id,
            "arrangement_id": position["arrangement"],
            "part_id": content.get("part_id") or cell.get("effective_part_id"),
            "score_role": role,
            "edition_id": content.get("edition_id"),
            "legacy_source_id": sources.get(cell.get("source_version_id")) if not content else None,
        }
        layout_sha256 = digest(renderer + bytes.fromhex(digest(piece["data"])))
        stable_id, name = document_name(identity, layout_sha256)
        item["filename"] = name
        if name in documents:
            continue
        # Position number and personal names belong to the setlist, not the PDF.
        data = processor.standalone(
            piece["data"],
            title=piece["title"],
            author=position.get("composer")
            or works.get(work_id, {}).get("composer", "")
            or arrangements.get(position["arrangement"], {}).get("composer", ""),
            subject=role or "",
            keywords=f"Notenarchiv {stable_id}",
        )
        total += len(data)
        if total > processor.limits.max_output_bytes:
            raise ValueError("forScore document bytes exceed the package limit")
        documents[name] = data
        manifest["documents"][name] = {
            "identity": stable_id,
            "title": piece["title"],
            "music": identity,
            "layout_sha256": layout_sha256,
            "sha256": digest(data),
            "size": len(data),
        }
    data = package(manifest, documents, maximum=processor.limits.max_output_bytes, checkpoint=processor.checkpoint)
    return data, manifest
