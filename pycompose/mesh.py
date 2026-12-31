"""Smooth 3D mesh builders, .obj loader, and procedural tileable textures for PyCompose v3.0."""

from __future__ import annotations

import math
import random
from array import array
from pathlib import Path
from typing import Callable


def _norm3(x: float, y: float, z: float) -> tuple[float, float, float]:
    l = math.sqrt(x * x + y * y + z * z)
    if l < 1e-6:
        return 0.0, 1.0, 0.0
    return x / l, y / l, z / l


def _push_v(buf: array, p, n, uv) -> None:
    buf.extend((p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1]))


def build_terrain_mesh(
    height_fn: Callable[[float, float], float],
    half_size: float = 48.0,
    segments: int = 56,
    uv_scale: float = 0.16,
) -> array:
    """Build a continuous smooth heightmap mesh with analytic smooth normals."""
    buf = array("f")
    step = (half_size * 2.0) / segments
    eps = step * 0.35

    def h_and_n(wx: float, wz: float):
        h = height_fn(wx, wz)
        hx = height_fn(wx + eps, wz) - height_fn(wx - eps, wz)
        hz = height_fn(wx, wz + eps) - height_fn(wx, wz - eps)
        n = _norm3(-hx, 2.0 * eps, -hz)
        return (wx, h, wz), n, (wx * uv_scale, wz * uv_scale)

    grid = [[h_and_n(-half_size + ix * step, -half_size + iz * step) for iz in range(segments + 1)] for ix in range(segments + 1)]
    for ix in range(segments):
        for iz in range(segments):
            v00 = grid[ix][iz]
            v10 = grid[ix + 1][iz]
            v01 = grid[ix][iz + 1]
            v11 = grid[ix + 1][iz + 1]
            _push_v(buf, *v00); _push_v(buf, *v01); _push_v(buf, *v11)
            _push_v(buf, *v00); _push_v(buf, *v11); _push_v(buf, *v10)
    return buf


def build_cylinder_mesh(segs: int = 12, radius_bottom: float = 0.5, radius_top: float = 0.42, height: float = 1.0) -> array:
    """Build an interleaved [px,py,pz, nx,ny,nz, u,v] cylinder mesh."""
    buf = array("f")
    for i in range(segs):
        a0 = (i / segs) * math.tau
        a1 = ((i + 1) / segs) * math.tau
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        u0, u1 = i / segs, (i + 1) / segs
        p00 = (c0 * radius_bottom, 0.0, s0 * radius_bottom)
        p10 = (c1 * radius_bottom, 0.0, s1 * radius_bottom)
        p01 = (c0 * radius_top, height, s0 * radius_top)
        p11 = (c1 * radius_top, height, s1 * radius_top)
        n0, n1 = (c0, 0.0, s0), (c1, 0.0, s1)
        _push_v(buf, p00, n0, (u0, 0.0)); _push_v(buf, p01, n0, (u0, 1.0)); _push_v(buf, p11, n1, (u1, 1.0))
        _push_v(buf, p00, n0, (u0, 0.0)); _push_v(buf, p11, n1, (u1, 1.0)); _push_v(buf, p10, n1, (u1, 0.0))
    return buf


def build_cone_mesh(segs: int = 12, radius: float = 1.0, height: float = 2.0) -> array:
    """Build an interleaved [px,py,pz, nx,ny,nz, u,v] cone mesh."""
    buf = array("f")
    slope = radius / max(0.01, height)
    for i in range(segs):
        a0 = (i / segs) * math.tau
        a1 = ((i + 1) / segs) * math.tau
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (c0 * radius, 0.0, s0 * radius)
        p1 = (c1 * radius, 0.0, s1 * radius)
        pt = (0.0, height, 0.0)
        n0 = _norm3(c0, slope, s0)
        n1 = _norm3(c1, slope, s1)
        nt = _norm3((c0 + c1) * 0.5, slope, (s0 + s1) * 0.5)
        _push_v(buf, p0, n0, (i / segs, 0.0)); _push_v(buf, pt, nt, ((i + 0.5) / segs, 1.0)); _push_v(buf, p1, n1, ((i + 1) / segs, 0.0))
    return buf


def build_sphere_mesh(lat_segs: int = 10, lon_segs: int = 14, wobble: float = 0.0, seed: int = 1) -> array:
    """Build a smooth sphere (or sculpted organic boulder when wobble > 0)."""
    rng = random.Random(seed)
    phase = rng.uniform(0.0, math.tau)
    buf = array("f")

    def pt(la: int, lo: int):
        v = la / lat_segs
        u = lo / lon_segs
        theta = v * math.pi
        phi = u * math.tau
        sx = math.sin(theta) * math.cos(phi)
        sy = math.cos(theta)
        sz = math.sin(theta) * math.sin(phi)
        rad = 1.0
        if wobble > 0.0:
            rad += wobble * (
                0.55 * math.sin(phi * 3.0 + phase) * math.sin(theta * 2.0)
                + 0.45 * math.cos(theta * 4.0 + phi * 2.0 - phase)
            )
            if sy < -0.35:
                sy *= 0.72
        return (sx * rad, sy * rad, sz * rad), _norm3(sx, sy, sz), (u * 2.0, v * 2.0)

    grid = [[pt(la, lo) for lo in range(lon_segs + 1)] for la in range(lat_segs + 1)]
    for la in range(lat_segs):
        for lo in range(lon_segs):
            a = grid[la][lo]
            b = grid[la + 1][lo]
            c = grid[la + 1][lo + 1]
            d = grid[la][lo + 1]
            _push_v(buf, *a); _push_v(buf, *b); _push_v(buf, *c)
            _push_v(buf, *a); _push_v(buf, *c); _push_v(buf, *d)
    return buf


def load_obj(path: str | Path) -> array:
    """Pure-Python Wavefront .obj loader returning interleaved [px,py,pz, nx,ny,nz, u,v] floats."""
    verts: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    norms: list[tuple[float, float, float]] = []
    buf = array("f")

    for raw in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        cmd = parts[0]
        if cmd == "v" and len(parts) >= 4:
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif cmd == "vt" and len(parts) >= 3:
            uvs.append((float(parts[1]), 1.0 - float(parts[2])))
        elif cmd == "vn" and len(parts) >= 4:
            norms.append(_norm3(float(parts[1]), float(parts[2]), float(parts[3])))
        elif cmd == "f" and len(parts) >= 4:
            face = []
            for tok in parts[1:]:
                idx = tok.split("/")
                vi = int(idx[0]) - 1
                ti = int(idx[1]) - 1 if len(idx) > 1 and idx[1] else -1
                ni = int(idx[2]) - 1 if len(idx) > 2 and idx[2] else -1
                p = verts[vi]
                uv = uvs[ti] if 0 <= ti < len(uvs) else (0.0, 0.0)
                n = norms[ni] if 0 <= ni < len(norms) else None
                face.append((p, n, uv))
            for k in range(1, len(face) - 1):
                a, b, c = face[0], face[k], face[k + 1]
                fn = None
                if a[1] is None or b[1] is None or c[1] is None:
                    e1 = (b[0][0] - a[0][0], b[0][1] - a[0][1], b[0][2] - a[0][2])
                    e2 = (c[0][0] - a[0][0], c[0][1] - a[0][1], c[0][2] - a[0][2])
                    fn = _norm3(
                        e1[1] * e2[2] - e1[2] * e2[1],
                        e1[2] * e2[0] - e1[0] * e2[2],
                        e1[0] * e2[1] - e1[1] * e2[0],
                    )
                for p, n, uv in (a, b, c):
                    _push_v(buf, p, n if n is not None else fn, uv)
    return buf


def make_noise_texture(
    size: int,
    base_rgb: tuple[int, int, int],
    var_rgb: tuple[int, int, int],
    seed: int = 1,
    streak_y: bool = False,
) -> bytes:
    """Fast procedural tileable RGBA texture (grass, granite rock, bark, foliage)."""
    rng = random.Random(seed)
    out = bytearray(size * size * 4)
    br, bg, bb = base_rgb
    vr, vg, vb = var_rgb
    # Smooth coarse noise grid for natural organic patches
    gs = 8
    coarse = [[rng.random() for _ in range(gs)] for _ in range(gs)]
    idx = 0
    for y in range(size):
        fy = (y / size) * gs
        y0 = int(fy) % gs
        y1 = (y0 + 1) % gs
        ty = fy - int(fy)
        for x in range(size):
            fx = (x / size) * (gs * 2 if streak_y else gs)
            x0 = int(fx) % gs
            x1 = (x0 + 1) % gs
            tx = fx - int(fx)
            c00, c10 = coarse[y0][x0], coarse[y0][x1]
            c01, c11 = coarse[y1][x0], coarse[y1][x1]
            top = c00 + (c10 - c00) * tx
            bot = c01 + (c11 - c01) * tx
            n = top + (bot - top) * ty
            fine = (rng.random() - 0.5) * 0.28
            t = max(0.0, min(1.0, n + fine))
            out[idx] = max(0, min(255, int(br + (t - 0.5) * 2.0 * vr)))
            out[idx + 1] = max(0, min(255, int(bg + (t - 0.5) * 2.0 * vg)))
            out[idx + 2] = max(0, min(255, int(bb + (t - 0.5) * 2.0 * vb)))
            out[idx + 3] = 255
            idx += 4
    return bytes(out)


def make_normal_map(size: int = 64, strength: float = 2.6, seed: int = 1, streak_y: bool = False) -> bytes:
    """Generate a tileable tangent-space RGBA normal map for rock, bark, or grass."""
    rng = random.Random(seed)
    gs = 8
    coarse = [[rng.random() for _ in range(gs)] for _ in range(gs)]
    h = [[0.0] * size for _ in range(size)]
    for y in range(size):
        fy = (y / size) * gs
        y0, y1, ty = int(fy) % gs, (int(fy) + 1) % gs, fy - int(fy)
        for x in range(size):
            fx = (x / size) * (gs * 2 if streak_y else gs)
            x0, x1, tx = int(fx) % gs, (int(fx) + 1) % gs, fx - int(fx)
            top = coarse[y0][x0] + (coarse[y0][x1] - coarse[y0][x0]) * tx
            bot = coarse[y1][x0] + (coarse[y1][x1] - coarse[y1][x0]) * tx
            h[y][x] = top + (bot - top) * ty + (rng.random() - 0.5) * 0.22

    out = bytearray(size * size * 4)
    idx = 0
    for y in range(size):
        ym = (y - 1) % size
        yp = (y + 1) % size
        for x in range(size):
            xm = (x - 1) % size
            xp = (x + 1) % size
            dx = (h[y][xp] - h[y][xm]) * strength
            dy = (h[yp][x] - h[ym][x]) * strength
            nx, ny, nz = _norm3(-dx, -dy, 1.0)
            out[idx] = max(0, min(255, int((nx * 0.5 + 0.5) * 255)))
            out[idx + 1] = max(0, min(255, int((ny * 0.5 + 0.5) * 255)))
            out[idx + 2] = max(0, min(255, int((nz * 0.5 + 0.5) * 255)))
            out[idx + 3] = 255
            idx += 4
    return bytes(out)
