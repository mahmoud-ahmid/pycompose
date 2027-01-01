from pycompose.procedural import (
    make_bevel_box,
    make_curved_shield,
    make_lathe,
    make_swept_tube,
    make_tapered_blade,
)


def _check(name: str, verts: list[float]) -> None:
    assert len(verts) > 0, f"{name} is empty"
    assert len(verts) % 24 == 0, f"{name} length {len(verts)} not divisible by 24"
    print(f"OK {name}: {len(verts) // 24} triangles")


if __name__ == "__main__":
    helmet_profile = [(0.34, 0.0), (0.36, 0.25), (0.34, 0.50), (0.24, 0.68), (0.06, 0.76)]
    _check("lathe_helmet", make_lathe(helmet_profile, segs=24))
    _check("bevel_box", make_bevel_box(1.0, 1.0, 0.6, bevel=0.09))
    _check("swept_tube", make_swept_tube([(0, 0, 0), (0.1, 0.3, -0.1), (0.0, 0.6, -0.35)], [0.12, 0.09, 0.03]))
    _check("tapered_blade", make_tapered_blade())
    _check("curved_shield", make_curved_shield())
    print("ALL PROCEDURAL 3D TESTS PASSED!")
