"""Export saved manifests to a fresh directory and compare structural GLB metrics.

Run from the repository root: python -m scripts.verify_manifest_exports
No inference or texture regeneration; source manifests/assets are read-only.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import io
from PIL import Image
import json
from pathlib import Path
import struct
import statistics
import tempfile
import time

import numpy as np
import trimesh

from src.manifest_validation import inspect_manifest
from src.room_builder import build_scene_from_manifest
from src.glb_resources import share_textures


def metrics(path: Path) -> dict:
    with path.open("rb") as stream:
        magic, version, _ = struct.unpack("<III", stream.read(12))
        assert magic == 0x46546C67 and version == 2, f"Not GLB v2: {path}"
        length, kind = struct.unpack("<II", stream.read(8))
        assert kind == 0x4E4F534A
        document = json.loads(stream.read(length))
        stream.read(8)
        binary = stream.read()
    sizes = {}
    decoded = 0
    for img in document.get("images",[]):
        view = document["bufferViews"][img["bufferView"]]
        offset = view.get("byteOffset",0)
        encoded = binary[offset:offset+view["byteLength"]]
        digest = hashlib.sha256(encoded).digest()
        if digest not in sizes:
            with Image.open(io.BytesIO(encoded)) as im:
                sizes[digest] = im.width*im.height*4
                im.verify()
        decoded += sizes[digest]
    return {
        "bytes": path.stat().st_size,
        "triangles": sum(document["accessors"][primitive["indices"]]["count"] // 3
                         for mesh in document.get("meshes", []) for primitive in mesh["primitives"]
                         if "indices" in primitive),
        "images": len(document.get("images", [])),
        "textures": len(document.get("textures", [])),
        "unique_images":len(sizes), "rgba_bytes_per_image_entry_total":decoded,
        "rgba_bytes_unique":sum(sizes.values()),"materials":len(document.get("materials",[])),
        "texture_bindings":sum(key.endswith("Texture") for mat in document.get("materials",[])
                               for group in [mat,mat.get("pbrMetallicRoughness",{})] for key in group),
        "nodes": sorted(node.get("name", "") for node in document.get("nodes", [])),
    }


def resolved_document(path: Path) -> tuple[dict, str]:
    """Resolve descriptor indices so only the actual material bindings matter."""
    with path.open("rb") as stream:
        stream.seek(12)
        size, _ = struct.unpack("<II", stream.read(8))
        doc = json.loads(stream.read(size))
        payload = hashlib.sha256(stream.read()).hexdigest()
    images = doc.pop("images", [])
    textures = doc.pop("textures", [])
    for tex in textures:
        tex["source"] = images[tex["source"]]
    for mat in doc.get("materials", []):
        for group in [mat, mat.get("pbrMetallicRoughness", {})]:
            for key, value in group.items():
                if key.endswith("Texture"):
                    value["index"] = textures[value["index"]]
    return doc, payload


def load_medians(before: Path, after: Path, repeats: int) -> dict:
    results = {before: [], after: []}
    for i in range(repeats):
        for path in ([before, after] if i % 2 == 0 else [after, before]):
            gc.collect()
            start = time.perf_counter()
            scene = trimesh.load(path, force="scene")
            results[path].append(time.perf_counter() - start)
            del scene
    return {label: round(statistics.median(results[path]), 5)
            for label, path in [("before", before), ("after", after)]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict-resources", action="store_true",
                        help="Require unchanged binary payloads and resolved material assignments")
    parser.add_argument("--load-repeats", type=int, default=0)
    parser.add_argument("rooms", nargs="*", type=Path, default=[Path("outputs/phase0"), Path("outputs/room_02")])
    args = parser.parse_args()
    targets = {"greybox": "room_scene.glb", "realistic": "room_realistic.glb", "stylized": "room_stylized.glb"}
    # Hash only the inputs being compared; never write to their directories.
    source_files = [room / name for room in args.rooms for name in ["scene_manifest.json", *targets.values()]]
    before = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files}
    Path("outputs").mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="validation_", dir="outputs"))
    rows = []
    for index, room in enumerate(args.rooms):
        source = room / "scene_manifest.json"
        manifest = json.loads(source.read_text(encoding="utf-8"))
        validation = inspect_manifest(manifest, base_dir=room, assets_dir="assets_cc0")
        validation.raise_for_errors()
        for mode, name in targets.items():
            out = destination / f"{index}_{room.name}" / name
            start = time.perf_counter()
            built = build_scene_from_manifest(manifest, mode=mode, base_dir=room)
            out.parent.mkdir(exist_ok=True,parents=True)
            serialize = {}
            for label,hook in [("before",None),("after",share_textures)]:
                tick = time.perf_counter()
                payload = built.export(file_type="glb",include_normals=True,tree_postprocessor=hook)
                serialize[label] = round(time.perf_counter()-tick,4)
                if hook is None:
                    del payload
            out.write_bytes(payload)
            elapsed = time.perf_counter() - start
            previous, current = metrics(room / name), metrics(out)
            scene = trimesh.load(out, force="scene")
            assert all(np.isfinite(mesh.vertices).all() and len(mesh.faces) > 0 for mesh in scene.geometry.values())
            assert all(np.isfinite(scene.graph[node][0]).all() for node in scene.graph.nodes)
            # Byte size/image encoding can change with dependency versions; topology
            # and semantic identities must remain stable for a validation-only batch.
            assert previous["triangles"] == current["triangles"], (room, mode, previous, current)
            assert previous["nodes"] == current["nodes"], (room, mode, "semantic nodes changed")
            same = resolved_document(room / name) == resolved_document(out)
            if args.strict_resources:
                assert same, (room, mode, "resolved documents or binary data differ")
            rows.append({"room": str(room), "mode": mode, "before": previous, "after": current,
                         "serialization_seconds":serialize,
                         "resolved_documents_equal": same,
                         "median_load_seconds": load_medians(room / name, out, args.load_repeats)
                         if args.load_repeats > 0 else None,
                         "export_seconds": round(elapsed-serialize["before"], 3), "validation": validation.to_dict()})
    unchanged = all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in before.items())
    assert unchanged, "A source manifest or GLB changed during verification"
    report = {"source_files_unchanged": unchanged, "source_sha256": before,
              "load_repeats": args.load_repeats, "results": rows}
    report_path = destination / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"report": str(report_path), "source_files_unchanged": unchanged,
                      "results": [{k: v for k, v in row.items() if k not in {"before", "after", "validation"}}
                                  | {"before": {k: v for k, v in row["before"].items() if k != "nodes"},
                                     "after": {k: v for k, v in row["after"].items() if k != "nodes"}}
                                  for row in rows]}, indent=2))


if __name__ == "__main__":
    main()
