"""Consolidate repeated glTF descriptors in the Trimesh GLB export hook."""
import json


def _unique(items):
    indices, unique, remap = {}, [], []
    for item in items:
        key = json.dumps(item, sort_keys=True, separators=(",", ":"))
        if key not in indices:
            indices[key] = len(unique)
            unique.append(item)
        remap.append(indices[key])
    return unique, remap


def share_textures(tree: dict) -> None:
    """Preserve all binary data, samplers, material identities and UV settings.

    Trimesh already reuses identical image bufferViews. Multiple images and
    textures can still refer to that one view. Keep extension-specific texture
    slots untouched by declining to rewrite documents using extensions.
    """
    if not tree.get("images") or not tree.get("textures") or tree.get("extensionsUsed"):
        return
    if any("source" not in t or "extensions" in t for t in tree["textures"]):
        return
    if any("extensions" in mat for mat in tree.get("materials", [])):
        return
    images, image_ids = _unique(tree["images"])
    textures, texture_ids = _unique([
        dict(tex, source=image_ids[tex["source"]]) for tex in tree["textures"]
    ])
    for mat in tree.get("materials", []):
        pbr = mat.get("pbrMetallicRoughness", {})
        for slot in (mat.get("normalTexture"), mat.get("occlusionTexture"),
                     mat.get("emissiveTexture"), pbr.get("baseColorTexture"),
                     pbr.get("metallicRoughnessTexture")):
            if slot is not None:
                slot["index"] = texture_ids[slot["index"]]
    tree.update(images=images, textures=textures)
