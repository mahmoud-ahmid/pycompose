"""Zero-dependency 3D mesh loader for PyCompose (.obj/.mtl and glTF 2.0/.glb).

Converts static 3D meshes into flat interleaved vertex arrays:
    [px, py, pz, nx, ny, nz, u, v, ...]
ready for engine.upload_mesh() and engine.draw_mesh() / draw_mesh_normal().
"""

from __future__ import annotations

import base64
import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

Vec3 = Tuple[float, float, float]
Vec2 = Tuple[float, float]


@dataclass
class MeshPart:
    """One drawable sub-mesh with optional material/texture metadata."""

    name: str
    vertices: List[float]
    color: Tuple[int, int, int, int] = (255, 255, 255, 255)
    diffuse_path: Optional[Path] = None
    normal_path: Optional[Path] = None
    meta: Dict[str, str] = field(default_factory=dict)

    @property
    def vertex_count(self) -> int:
        return len(self.vertices) // 8

    @property
    def triangle_count(self) -> int:
        return len(self.vertices) // 24


def _face_normal(p0: Vec3, p1: Vec3, p2: Vec3) -> Vec3:
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / ln, ny / ln, nz / ln)


def _resolve_idx(raw: str, length: int) -> int:
    idx = int(raw)
    return idx - 1 if idx > 0 else length + idx


def _parse_mtl(path: Path) -> Dict[str, Dict[str, object]]:
    mats: Dict[str, Dict[str, object]] = {}
    if not path.exists():
        return mats
    cur: Optional[Dict[str, object]] = None
    base = path.parent
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        cmd = parts[0]
        if cmd == "newmtl" and len(parts) >= 2:
            cur = {"color": (255, 255, 255, 255), "diffuse": None, "normal": None}
            mats[parts[1]] = cur
        elif cur is None:
            continue
        elif cmd == "Kd" and len(parts) >= 4:
            r, g, b = float(parts[1]), float(parts[2]), float(parts[3])
            cur["color"] = (
                max(0, min(255, int(round(r * 255)))),
                max(0, min(255, int(round(g * 255)))),
                max(0, min(255, int(round(b * 255)))),
                255,
            )
        elif cmd == "map_Kd" and len(parts) >= 2:
            cur["diffuse"] = (base / parts[-1]).resolve()
        elif cmd in ("map_Bump", "bump", "norm") and len(parts) >= 2:
            cur["normal"] = (base / parts[-1]).resolve()
    return mats


def load_obj(path: str | Path) -> List[MeshPart]:
    """Load a Wavefront .obj file (with optional .mtl materials) into MeshParts."""
    p = Path(path).resolve()
    positions: List[Vec3] = []
    normals: List[Vec3] = []
    uvs: List[Vec2] = []
    materials: Dict[str, Dict[str, object]] = {}
    buckets: Dict[str, List[float]] = {}
    cur_mtl = "default"
    buckets[cur_mtl] = []

    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        cmd = parts[0]
        if cmd == "v" and len(parts) >= 4:
            positions.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif cmd == "vn" and len(parts) >= 4:
            normals.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif cmd == "vt" and len(parts) >= 3:
            uvs.append((float(parts[1]), 1.0 - float(parts[2])))
        elif cmd == "mtllib" and len(parts) >= 2:
            materials.update(_parse_mtl(p.parent / " ".join(parts[1:])))
        elif cmd == "usemtl" and len(parts) >= 2:
            cur_mtl = parts[1]
            buckets.setdefault(cur_mtl, [])
        elif cmd == "f" and len(parts) >= 4:
            tokens = parts[1:]
            out = buckets.setdefault(cur_mtl, [])
            verts: List[Tuple[Vec3, Optional[Vec3], Vec2]] = []
            for tok in tokens:
                segs = tok.split("/")
                vi = _resolve_idx(segs[0], len(positions))
                ti = _resolve_idx(segs[1], len(uvs)) if len(segs) > 1 and segs[1] else None
                ni = _resolve_idx(segs[2], len(normals)) if len(segs) > 2 and segs[2] else None
                pos = positions[vi]
                uv = uvs[ti] if ti is not None else (0.0, 0.0)
                nrm = normals[ni] if ni is not None else None
                verts.append((pos, nrm, uv))
            # Fan triangulation for quads and n-gons
            for i in range(1, len(verts) - 1):
                tri = (verts[0], verts[i], verts[i + 1])
                fn = _face_normal(tri[0][0], tri[1][0], tri[2][0])
                for pos, nrm, uv in tri:
                    n = nrm if nrm is not None else fn
                    out.extend((pos[0], pos[1], pos[2], n[0], n[1], n[2], uv[0], uv[1]))

    results: List[MeshPart] = []
    for name, verts in buckets.items():
        if not verts:
            continue
        mat = materials.get(name, {})
        results.append(
            MeshPart(
                name=name,
                vertices=verts,
                color=mat.get("color", (255, 255, 255, 255)),  # type: ignore[arg-type]
                diffuse_path=mat.get("diffuse"),  # type: ignore[arg-type]
                normal_path=mat.get("normal"),  # type: ignore[arg-type]
            )
        )
    return results


def _read_accessor(
    gltf: Dict,
    buffers: List[bytes],
    accessor_idx: int,
) -> List[Tuple[float, ...]]:
    acc = gltf["accessors"][accessor_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    buf = buffers[bv["buffer"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"]
    ctype = acc["componentType"]
    atype = acc["type"]

    fmt_map = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    n_map = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    code, csize = fmt_map[ctype]
    ncomp = n_map[atype]
    stride = bv.get("byteStride") or (csize * ncomp)
    st = struct.Struct("<" + code * ncomp)

    out: List[Tuple[float, ...]] = []
    for i in range(count):
        base = offset + i * stride
        out.append(st.unpack_from(buf, base))
    return out


def load_gltf(path: str | Path) -> List[MeshPart]:
    """Load static meshes from a glTF 2.0 (.gltf) or binary GLB (.glb) file."""
    p = Path(path).resolve()
    data = p.read_bytes()
    bin_chunk: Optional[bytes] = None

    if data[:4] == b"glTF":
        # Binary GLB container
        _magic, version, _total_len = struct.unpack_from("<III", data, 0)
        if version != 2:
            raise ValueError(f"Unsupported GLB version: {version}")
        pos = 12
        gltf: Dict = {}
        while pos + 8 <= len(data):
            clen, ctype = struct.unpack_from("<II", data, pos)
            pos += 8
            chunk = data[pos : pos + clen]
            pos += clen
            if ctype == 0x4E4F534A:  # JSON
                gltf = json.loads(chunk.decode("utf-8"))
            elif ctype == 0x004E4942:  # BIN
                bin_chunk = chunk
    else:
        gltf = json.loads(data.decode("utf-8"))

    buffers: List[bytes] = []
    for buf_def in gltf.get("buffers", []):
        uri = buf_def.get("uri")
        if not uri:
            if bin_chunk is None:
                raise ValueError("Missing GLB BIN chunk for buffer")
            buffers.append(bin_chunk)
        elif uri.startswith("data:"):
            b64 = uri.split(",", 1)[1]
            buffers.append(base64.b64decode(b64))
        else:
            buffers.append((p.parent / uri).read_bytes())

    results: List[MeshPart] = []
    for mesh in gltf.get("meshes", []):
        mname = mesh.get("name", "mesh")
        for pi, prim in enumerate(mesh.get("primitives", [])):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            pos_list = _read_accessor(gltf, buffers, attrs["POSITION"])
            nrm_list = _read_accessor(gltf, buffers, attrs["NORMAL"]) if "NORMAL" in attrs else None
            uv_list = _read_accessor(gltf, buffers, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else None
            if "indices" in prim:
                indices = [int(x[0]) for x in _read_accessor(gltf, buffers, prim["indices"])]
            else:
                indices = list(range(len(pos_list)))

            col = (255, 255, 255, 255)
            mat_idx = prim.get("material")
            if mat_idx is not None:
                mat = gltf.get("materials", [])[mat_idx]
                bcf = mat.get("pbrMetallicRoughness", {}).get("baseColorFactor")
                if bcf and len(bcf) >= 3:
                    col = (
                        max(0, min(255, int(round(bcf[0] * 255)))),
                        max(0, min(255, int(round(bcf[1] * 255)))),
                        max(0, min(255, int(round(bcf[2] * 255)))),
                        max(0, min(255, int(round((bcf[3] if len(bcf) > 3 else 1.0) * 255)))),
                    )

            verts: List[float] = []
            for t in range(0, len(indices) - 2, 3):
                i0, i1, i2 = indices[t], indices[t + 1], indices[t + 2]
                p0 = (float(pos_list[i0][0]), float(pos_list[i0][1]), float(pos_list[i0][2]))
                p1 = (float(pos_list[i1][0]), float(pos_list[i1][1]), float(pos_list[i1][2]))
                p2 = (float(pos_list[i2][0]), float(pos_list[i2][1]), float(pos_list[i2][2]))
                fn = _face_normal(p0, p1, p2)
                for idx, pos in ((i0, p0), (i1, p1), (i2, p2)):
                    n = (float(nrm_list[idx][0]), float(nrm_list[idx][1]), float(nrm_list[idx][2])) if nrm_list else fn
                    u, v = (float(uv_list[idx][0]), float(uv_list[idx][1])) if uv_list else (0.0, 0.0)
                    verts.extend((pos[0], pos[1], pos[2], n[0], n[1], n[2], u, v))

            results.append(MeshPart(name=f"{mname}_{pi}", vertices=verts, color=col))
    return results


def load_mesh(path: str | Path) -> List[MeshPart]:
    """Dispatch loader by file extension (.obj, .gltf, .glb)."""
    ext = Path(path).suffix.lower()
    if ext == ".obj":
        return load_obj(path)
    if ext in (".gltf", ".glb"):
        return load_gltf(path)
    raise ValueError(f"Unsupported mesh format: {ext}")


def upload_model(eng, path: str | Path) -> List[Dict[str, object]]:
    """Load a 3D model and upload all sub-meshes (and textures if present)."""
    parts = load_mesh(path)
    uploaded: List[Dict[str, object]] = []
    for part in parts:
        mid = eng.upload_mesh(part.vertices) if hasattr(eng, "upload_mesh") else 0
        tid = 0
        nid = 0
        if part.diffuse_path and part.diffuse_path.exists() and hasattr(eng, "load_image"):
            res = eng.load_image(str(part.diffuse_path))
            tid = int(res[0]) if isinstance(res, tuple) else int(res)
        if part.normal_path and part.normal_path.exists() and hasattr(eng, "load_image"):
            res = eng.load_image(str(part.normal_path))
            nid = int(res[0]) if isinstance(res, tuple) else int(res)
        uploaded.append({
            "name": part.name,
            "mesh_id": mid,
            "tex_id": tid,
            "normal_id": nid,
            "color": part.color,
            "triangles": part.triangle_count,
        })
    return uploaded
