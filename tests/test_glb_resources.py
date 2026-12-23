from copy import deepcopy
from src.glb_resources import share_textures


def test_image_and_texture_sharing_preserves_sampler_and_all_core_slots():
    tree = {
        "images": [{"bufferView": 3}, {"bufferView": 3}, {"bufferView": 8}],
        "textures": [{"source": 0}, {"source": 1}, {"source": 1, "sampler": 1}, {"source": 2}],
        "materials": [{
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 1, "texCoord": 2},
                "metallicRoughnessTexture": {"index": 2}
            },
            "normalTexture": {"index": 3, "scale": .9},
            "occlusionTexture": {"index": 2, "strength": .5},
            "emissiveTexture": {"index": 1}
        }]
    }
    share_textures(tree)
    assert tree["images"] == [{"bufferView": 3}, {"bufferView": 8}]
    assert tree["textures"] == [{"source": 0}, {"source": 0, "sampler": 1}, {"source": 1}]
    mat = tree["materials"][0]
    assert mat["pbrMetallicRoughness"]["baseColorTexture"] == {"index": 0, "texCoord": 2}
    assert mat["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"] == 1
    assert mat["normalTexture"] == {"index": 2, "scale": .9}
    assert mat["occlusionTexture"] == {"index": 1, "strength": .5}
    assert mat["emissiveTexture"]["index"] == 0
    once = deepcopy(tree)
    share_textures(tree)
    assert tree == once


def test_unknown_extension_references_are_untouched():
    tree = {"extensionsUsed": ["EXT_custom"], "images": [{"bufferView": 0}]*2,
            "textures": [{"source": 0}, {"source": 1}]}
    original = deepcopy(tree)
    share_textures(tree)
    assert tree == original
