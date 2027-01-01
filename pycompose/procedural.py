"""Procedural 3D modeling primitives for PyCompose (zero external assets).

All builders output flat interleaved vertex lists:
    [px, py, pz, nx, ny, nz, u, v, ...]
ready for engine.upload_mesh() and engine.draw_mesh().
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: Vec3) -> Vec3:
    ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (v[0] / ln, v[1] / ln, v[2] / ln)


def _tri(
    out: List[float],
    p0: Vec3, p1: Vec3, p2: Vec3,
    n0: Vec3, n1: Vec3, n2: Vec3,
    u0: Vec2 = (0.0, 0.0), u1: Vec2 = (1.0, 0.0), u2: Vec2 = (0.5, 1.0),
) -> None:
    out.extend((*p0, *n0, *u0, *p1, *n1, *u1, *p2, *n2, *u2))


def _flat_tri(out: List[float], p0: Vec3, p1: Vec3, p2: Vec3, u0: Vec2 = (0, 0), u1: Vec2 = (1, 0), u2: Vec2 = (0.5, 1)) -> None:
    n = _norm(_cross(_sub(p1, p0), _sub(p2, p0)))
    _tri(out, p0, p1, p2, n, n, n, u0, u1, u2)


def compute_smooth_normals(verts: Sequence[float], quant: int = 4) -> List[float]:
    """Recompute smooth averaged normals across coincident vertices."""
    out = list(verts)
    accum: Dict[Tuple[float, float, float], List[float]] = {}
    n_verts = len(out) // 8
    for t in range(0, n_verts, 3):
        b0, b1, b2 = t * 8, (t + 1) * 8, (t + 2) * 8
        p0 = (out[b0], out[b0 + 1], out[b0 + 2])
        p1 = (out[b1], out[b1 + 1], out[b1 + 2])
        p2 = (out[b2], out[b2 + 1], out[b2 + 2])
        fn = _norm(_cross(_sub(p1, p0), _sub(p2, p0)))
        for p in (p0, p1, p2):
            key = (round(p[0], quant), round(p[1], quant), round(p[2], quant))
            acc = accum.get(key)
            if acc is None:
                accum[key] = [fn[0], fn[1], fn[2]]
            else:
                acc[0] += fn[0]
                acc[1] += fn[1]
                acc[2] += fn[2]
    for i in range(n_verts):
        b = i * 8
        key = (round(out[b], quant), round(out[b + 1], quant), round(out[b + 2], quant))
        nx, ny, nz = _norm(tuple(accum[key]))  # type: ignore[arg-type]
        out[b + 3], out[b + 4], out[b + 5] = nx, ny, nz
    return out


def make_lathe(profile: Sequence[Vec2], segs: int = 24, smooth: bool = True) -> List[float]:
    """Revolve a 2D (radius, y) profile around the Y axis.

    Great for helmets, curved breastplates, towers, columns, vases, and domes.
    """
    if len(profile) < 2:
        raise ValueError("profile must contain at least 2 (radius, y) points")
    out: List[float] = []
    rings = len(profile)
    for r_idx in range(rings - 1):
        r0, y0 = profile[r_idx]
        r1, y1 = profile[r_idx + 1]
        v0 = r_idx / (rings - 1)
        v1 = (r_idx + 1) / (rings - 1)
        for s in range(segs):
            u0, u1 = s / segs, (s + 1) / segs
            a0, a1 = u0 * 2.0 * math.pi, u1 * 2.0 * math.pi
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            p00 = (c0 * r0, y0, s0 * r0)
            p10 = (c1 * r0, y0, s1 * r0)
            p01 = (c0 * r1, y1, s0 * r1)
            p11 = (c1 * r1, y1, s1 * r1)
            _flat_tri(out, p00, p10, p11, (u0, v0), (u1, v0), (u1, v1))
            _flat_tri(out, p00, p11, p01, (u0, v0), (u1, v1), (u0, v1))
    return compute_smooth_normals(out) if smooth else out


def make_bevel_box(sx: float = 1.0, sy: float = 1.0, sz: float = 1.0, bevel: float = 0.08) -> List[float]:
    """Chamfered box whose angled edges catch PBR specular & Fresnel highlights."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    b = max(0.005, min(bevel, hx * 0.45, hy * 0.45, hz * 0.45))
    # Build as a smooth scaled octagonal super-ellipsoid approximation via lathe-free cube subdivision
    out: List[float] = []
    # Core 6 inset faces
    faces = [
        ((-(hx - b), -(hy - b),  hz), ((hx - b), -(hy - b),  hz), ((hx - b),  (hy - b),  hz), (-(hx - b),  (hy - b),  hz)),
        (((hx - b), -(hy - b), -hz), (-(hx - b), -(hy - b), -hz), (-(hx - b),  (hy - b), -hz), ((hx - b),  (hy - b), -hz)),
        (( hx, -(hy - b),  (hz - b)), ( hx, -(hy - b), -(hz - b)), ( hx,  (hy - b), -(hz - b)), ( hx,  (hy - b),  (hz - b))),
        ((-hx, -(hy - b), -(hz - b)), (-hx, -(hy - b),  (hz - b)), (-hx,  (hy - b),  (hz - b)), (-hx,  (hy - b), -(hz - b))),
        ((-(hx - b),  hy,  (hz - b)), ((hx - b),  hy,  (hz - b)), ((hx - b),  hy, -(hz - b)), (-(hx - b),  hy, -(hz - b))),
        ((-(hx - b), -hy, -(hz - b)), ((hx - b), -hy, -(hz - b)), ((hx - b), -hy,  (hz - b)), (-(hx - b), -hy,  (hz - b))),
    ]
    for p0, p1, p2, p3 in faces:
        _flat_tri(out, p0, p1, p2, (0, 0), (1, 0), (1, 1))
        _flat_tri(out, p0, p2, p3, (0, 0), (1, 1), (0, 1))

    # 12 chamfered edge strips
    def _quad(a: Vec3, b1: Vec3, c: Vec3, d: Vec3) -> None:
        _flat_tri(out, a, b1, c)
        _flat_tri(out, a, c, d)

    # Vertical edges
    _quad(( hx - b, -(hy - b),  hz), ( hx, -(hy - b),  hz - b), ( hx,  hy - b,  hz - b), ( hx - b,  hy - b,  hz))
    _quad(( hx, -(hy - b), -(hz - b)), ( hx - b, -(hy - b), -hz), ( hx - b,  hy - b, -hz), ( hx,  hy - b, -(hz - b)))
    _quad((-(hx - b), -(hy - b), -hz), (-hx, -(hy - b), -(hz - b)), (-hx,  hy - b, -(hz - b)), (-(hx - b),  hy - b, -hz))
    _quad((-hx, -(hy - b),  hz - b), (-(hx - b), -(hy - b),  hz), (-(hx - b),  hy - b,  hz), (-hx,  hy - b,  hz - b))
    # Top edges
    _quad((-(hx - b),  hy - b,  hz), ( hx - b,  hy - b,  hz), ( hx - b,  hy,  hz - b), (-(hx - b),  hy,  hz - b))
    _quad(( hx - b,  hy - b, -hz), (-(hx - b),  hy - b, -hz), (-(hx - b),  hy, -(hz - b)), ( hx - b,  hy, -(hz - b)))
    _quad(( hx,  hy - b,  hz - b), ( hx,  hy - b, -(hz - b)), ( hx - b,  hy, -(hz - b)), ( hx - b,  hy,  hz - b))
    _quad((-hx,  hy - b, -(hz - b)), (-hx,  hy - b,  hz - b), (-(hx - b),  hy,  hz - b), (-(hx - b),  hy, -(hz - b)))
    # Bottom edges
    _quad(( hx - b, -(hy - b),  hz), (-(hx - b), -(hy - b),  hz), (-(hx - b), -hy,  hz - b), ( hx - b, -hy,  hz - b))
    _quad((-(hx - b), -(hy - b), -hz), ( hx - b, -(hy - b), -hz), ( hx - b, -hy, -(hz - b)), (-(hx - b), -hy, -(hz - b)))
    _quad(( hx, -(hy - b), -(hz - b)), ( hx, -(hy - b),  hz - b), ( hx - b, -hy,  hz - b), ( hx - b, -hy, -(hz - b)))
    _quad((-hx, -(hy - b),  hz - b), (-hx, -(hy - b), -(hz - b)), (-(hx - b), -hy, -(hz - b)), (-(hx - b), -hy,  hz - b))

    # 8 triangular corners
    for sx_s in (-1.0, 1.0):
        for sy_s in (-1.0, 1.0):
            for sz_s in (-1.0, 1.0):
                px = (sx_s * (hx - b), sy_s * (hy - b), sz_s * hz)
                py = (sx_s * (hx - b), sy_s * hy, sz_s * (hz - b))
                pz = (sx_s * hx, sy_s * (hy - b), sz_s * (hz - b))
                if sx_s * sy_s * sz_s > 0:
                    _flat_tri(out, px, pz, py)
                else:
                    _flat_tri(out, px, py, pz)
    return out


def make_swept_tube(points: Sequence[Vec3], radii: Sequence[float], segs: int = 12, cap: bool = True) -> List[float]:
    """Sweep a circular cross-section along a 3D polyline with variable radius."""
    if len(points) < 2 or len(points) != len(radii):
        raise ValueError("points and radii must match and have length >= 2")
    rings: List[List[Vec3]] = []
    for i, p in enumerate(points):
        if i == 0:
            tang = _norm(_sub(points[1], points[0]))
        elif i == len(points) - 1:
            tang = _norm(_sub(points[-1], points[-2]))
        else:
            tang = _norm(_sub(points[i + 1], points[i - 1]))
        ref = (0.0, 1.0, 0.0) if abs(tang[1]) < 0.92 else (1.0, 0.0, 0.0)
        side = _norm(_cross(tang, ref))
        up = _norm(_cross(side, tang))
        r = radii[i]
        ring: List[Vec3] = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ca, sa = math.cos(a) * r, math.sin(a) * r
            ring.append((
                p[0] + side[0] * ca + up[0] * sa,
                p[1] + side[1] * ca + up[1] * sa,
                p[2] + side[2] * ca + up[2] * sa,
            ))
        rings.append(ring)

    out: List[float] = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            _flat_tri(out, r0[s], r0[sn], r1[sn])
            _flat_tri(out, r0[s], r1[sn], r1[s])
    if cap:
        for s in range(segs):
            sn = (s + 1) % segs
            _flat_tri(out, points[0], rings[0][sn], rings[0][s])
            _flat_tri(out, points[-1], rings[-1][s], rings[-1][sn])
    return compute_smooth_normals(out)


def make_tapered_blade(length: float = 1.6, width: float = 0.16, thickness: float = 0.06, tip_len: float = 0.30) -> List[float]:
    """Diamond-section forged sword blade with crisp central ridge and sharp tip."""
    out: List[float] = []
    body = max(0.2, length - tip_len)
    hw, ht = width * 0.5, thickness * 0.5
    # Cross-section: 4 diamond points (right, front-ridge, left, back-ridge)
    base = [(hw, 0.0, 0.0), (0.0, 0.0, ht), (-hw, 0.0, 0.0), (0.0, 0.0, -ht)]
    mid = [(hw * 0.72, body, 0.0), (0.0, body, ht * 0.75), (-hw * 0.72, body, 0.0), (0.0, body, -ht * 0.75)]
    tip = (0.0, length, 0.0)
    for i in range(4):
        ni = (i + 1) % 4
        _flat_tri(out, base[i], base[ni], mid[ni])
        _flat_tri(out, base[i], mid[ni], mid[i])
        _flat_tri(out, mid[i], mid[ni], tip)
    _flat_tri(out, base[0], base[2], base[1])
    _flat_tri(out, base[0], base[3], base[2])
    return out


def make_curved_shield(width: float = 0.94, height: float = 1.18, curve: float = 0.18, thickness: float = 0.06) -> List[float]:
    """Curved cylindrical heater shield with solid beveled back and sides."""
    cols, rows = 8, 8
    out: List[float] = []

    def _pt(u: float, v: float, z_off: float) -> Vec3:
        # Taper bottom into classic heater shield point
        taper = 1.0 if v >= 0.42 else max(0.0, (v / 0.42) ** 0.72)
        x = (u - 0.5) * width * taper
        y = (v - 0.5) * height
        z = math.cos((u - 0.5) * math.pi) * curve + z_off
        return (x, y, z)

    for r in range(rows):
        v0, v1 = r / rows, (r + 1) / rows
        for c in range(cols):
            u0, u1 = c / cols, (c + 1) / cols
            f00, f10, f11, f01 = _pt(u0, v0, thickness * 0.5), _pt(u1, v0, thickness * 0.5), _pt(u1, v1, thickness * 0.5), _pt(u0, v1, thickness * 0.5)
            b00, b10, b11, b01 = _pt(u0, v0, -thickness * 0.5), _pt(u1, v0, -thickness * 0.5), _pt(u1, v1, -thickness * 0.5), _pt(u0, v1, -thickness * 0.5)
            _flat_tri(out, f00, f10, f11, (u0, v0), (u1, v0), (u1, v1))
            _flat_tri(out, f00, f11, f01, (u0, v0), (u1, v1), (u0, v1))
            _flat_tri(out, b00, b11, b10, (u0, v0), (u1, v1), (u1, v0))
            _flat_tri(out, b00, b01, b11, (u0, v0), (u0, v1), (u1, v1))
    return compute_smooth_normals(out)
