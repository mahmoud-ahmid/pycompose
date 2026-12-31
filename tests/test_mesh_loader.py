import base64
import json
import struct
import tempfile
from pathlib import Path

from pycompose.mesh_loader import load_mesh, upload_model


def test_obj_quad_and_mtl() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "mat.mtl").write_text(
            "newmtl Steel\nKd 0.5 0.6 0.8\nmap_Kd steel.png\nmap_Bump steel_n.png\n",
            encoding="utf-8",
        )
        (d / "quad.obj").write_text(
            "mtllib mat.mtl\nusemtl Steel\n"
            "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
            "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\n"
            "f 1/1 2/2 3/3 4/4\n",
            encoding="utf-8",
        )
        parts = load_mesh(d / "quad.obj")
        assert len(parts) == 1
        assert parts[0].triangle_count == 2
        assert parts[0].color == (128, 153, 204, 255)
        assert parts[0].diffuse_path is not None and parts[0].diffuse_path.name == "steel.png"
        assert parts[0].normal_path is not None and parts[0].normal_path.name == "steel_n.png"


def test_glb_binary_triangle() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "tri.glb"
        vbin = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
        ibin = struct.pack("<3H", 0, 1, 2) + b"\x00\x00"  # 4-byte align
        raw_bin = vbin + ibin
        gltf = {
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": len(raw_bin)}],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": len(vbin)},
                {"buffer": 0, "byteOffset": len(vbin), "byteLength": 6},
            ],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
            ],
            "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1.0, 0.5, 0.0, 1.0]}}],
            "meshes": [{"name": "Tri", "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        }
        jbytes = json.dumps(gltf).encode("utf-8")
        while len(jbytes) % 4 != 0:
            jbytes += b" "
        total = 12 + 8 + len(jbytes) + 8 + len(raw_bin)
        glb = (
            struct.pack("<III", 0x46546C67, 2, total)
            + struct.pack("<II", len(jbytes), 0x4E4F534A)
            + jbytes
            + struct.pack("<II", len(raw_bin), 0x004E4942)
            + raw_bin
        )
        p.write_bytes(glb)
        parts = load_mesh(p)
        assert len(parts) == 1
        assert parts[0].triangle_count == 1
        assert parts[0].color == (255, 128, 0, 255)


if __name__ == "__main__":
    test_obj_quad_and_mtl()
    test_glb_binary_triangle()
    print("ALL MESH LOADER TESTS PASSED!")
