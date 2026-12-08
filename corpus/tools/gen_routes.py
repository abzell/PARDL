#!/usr/bin/env python3
"""Routed part cases (spec/assembly.md § Routed parts, draft; issue #49).
Writes `asm_hose_route` and `asm_err_route_*`.

The centreline is computed in closed form: legs between the points, every corner rounded by an arc of
the bend radius tangent to both legs, `L = sum |legs| - sum (2 t - R theta)` with `t = R tan(theta/2)`.
It is checked against build123d independently: a `FilletPolyline` through the same points with the
same radius gives the length, and the section swept along it gives the volume (area times length).

    python3 corpus/tools/gen_routes.py    (needs numpy and build123d)
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from gen_assemblies import bundle  # noqa: E402
from gen_mates import as_json, placement  # noqa: E402

import build123d as bd  # noqa: E402

REL = 1e-9

PORT_BLOCK = """pardl 0.2

part port_block "Port block 40 x 40 x 40" {
  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=40 mm h=40 mm
  }
  extrude body from profile.r distance=40 mm

  connector port origin=(0 mm, 0 mm, 40 mm) z=+Z
}
"""
PORT_V = 40.0 ** 3

CLIP = """pardl 0.2

part clip "Clip" {
  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=10 mm h=10 mm
  }
  extrude body from profile.r distance=10 mm

  connector eye origin=(0 mm, 0 mm, 30 mm) z=+Z
}
"""
CLIP_V = 10.0 ** 3


def close(a, b, what, rel=REL):
    assert abs(a - b) <= rel * max(1.0, abs(b)), (what, a, b)


def centreline(points, r):
    """The length of the rounded polyline; raises ValueError where the spec gives E6402."""
    p = [np.asarray(q, float) for q in points]
    legs = [p[i + 1] - p[i] for i in range(len(p) - 1)]
    lengths = [float(np.linalg.norm(v)) for v in legs]
    if min(lengths) < 1e-9:
        raise ValueError("two consecutive points coincide")
    t = [0.0]
    arcs = 0.0
    for i in range(1, len(p) - 1):
        u, w = legs[i - 1] / lengths[i - 1], legs[i] / lengths[i]
        theta = math.acos(max(-1.0, min(1.0, float(u @ w))))
        if theta > math.pi - 1e-9:
            raise ValueError(f"corner {i} turns back")
        t.append(r * math.tan(theta / 2))
        arcs += r * theta
    t.append(0.0)
    for i, n in enumerate(lengths):
        if t[i] + t[i + 1] > n + 1e-9:
            raise ValueError(f"leg {i + 1} is {n} long, its arcs need {t[i] + t[i + 1]}")
    return sum(lengths) - 2 * sum(t) + arcs


def path(start, z_start, via, end, z_end, lead):
    s, e = np.asarray(start, float), np.asarray(end, float)
    return [s, s + lead * np.asarray(z_start, float), *[np.asarray(v, float) for v in via],
            e + lead * np.asarray(z_end, float), e]


def reference(points, r, d, wall):
    """Length and volume from build123d."""
    w = bd.FilletPolyline(*[tuple(map(float, q)) for q in points], radius=r)
    z = points[1] - points[0]
    plane = bd.Plane(origin=tuple(map(float, points[0])), z_dir=tuple(map(float, z)))
    section = plane * bd.Circle(d / 2)
    if wall is not None:
        section = section - plane * bd.Circle(d / 2 - wall)
    return w.length, bd.sweep(section, path=w).volume


# --- 1. a hose between two ports, through a clip and a point ------------------------------------

HOSE = """pardl 0.2

assembly asm_hose_route "A hose from a pump to a cylinder through a clip and a point" {
  param bend_r = 20 mm

  instance pump = part("../parts/port_block.pdlprt")
  instance cyl = part("../parts/port_block.pdlprt") at=(200 mm, 0 mm, 0 mm)
  instance clip = part("../parts/clip.pdlprt") at=(100 mm, 60 mm, 90 mm)

  ground pump
  ground cyl
  ground clip

  route p_hose from=pump.port to=cyl.port via=[clip.eye, (150 mm, 30 mm, 110 mm)] d=12 mm wall=1.5 mm bend=bend_r material="EN 853 2SN" density=1.2 g/cm^3 number="H-12" description="Hose DN8" kind=purchased

  config default standard { }
  config tight { bend_r = 15 mm }
}
"""


def hose():
    case = "asm_hose_route"
    d, wall = 12.0, 1.5
    area = math.pi * ((d / 2) ** 2 - (d / 2 - wall) ** 2)
    routes, volumes, boms = {}, {}, {}
    for config, r in (("standard", 20.0), ("tight", 15.0)):
        pts = path((0, 0, 40), (0, 0, 1), [(100, 60, 120), (150, 30, 110)], (200, 0, 40), (0, 0, 1),
                   2 * r)
        length = centreline(pts, r)
        ref_length, ref_volume = reference(pts, r, d, wall)
        close(length, ref_length, f"{config} length")
        close(area * length, ref_volume, f"{config} volume", 1e-7)
        routes[config] = [{"name": "p_hose", "length_mm": length,
                           "points_mm": [list(map(float, q)) for q in pts]}]
        volumes[config] = {"pump": PORT_V, "cyl": PORT_V, "clip": CLIP_V, "p_hose": area * length}

        def line(item, quantity, kind, file, number, description, material, mass, length_mm):
            return {"item": item, "quantity": quantity, "kind": kind, "file": file, "config": None,
                    "overrides": {}, "mirrored": False, "machined": [], "number": number,
                    "revision": None, "description": description, "material": material,
                    "mass_kg": mass, "length_mm": length_mm, "vendor": None, "vendor_number": None}

        lines = [line(1, 2, "made", "parts/port_block.pdlprt", None, "Port block 40 x 40 x 40",
                      None, None, None),
                 line(2, 1, "made", "parts/clip.pdlprt", None, "Clip", None, None, None),
                 line(3, 1, "purchased", "assemblies/asm_hose_route.pdlasm", "H-12", "Hose DN8",
                      "EN 853 2SN", area * length * 1.2e-6, length)]
        doc = {"format": "0.2", "assembly": "assemblies/asm_hose_route.pdlasm", "config": config,
               "structure": "indented", "numbering": "first_appearance",
               "columns": ["item", "number", "description", "quantity"], "lines": lines}
        boms[config] = {"indented": doc, "flat": dict(doc, structure="flat")}
    asm = "assemblies/asm_hose_route.pdlasm"
    inst = {"pump": {"file": "parts/port_block.pdlprt", "config": None, **as_json(placement())},
            "cyl": {"file": "parts/port_block.pdlprt", "config": None,
                    **as_json(placement(at=(200, 0, 0)))},
            "clip": {"file": "parts/clip.pdlprt", "config": None,
                     **as_json(placement(at=(100, 60, 90)))},
            "p_hose": {"file": asm, "config": None, **as_json(placement())}}
    expected = {
        "note": "A hose leaves the pump's port along its z axis (a lead of twice the bend radius), passes "
                "the clip's eye and a point, and enters the cylinder's port along its z axis; every "
                "corner is rounded to the bend radius, 20 mm (15 mm in the configuration `tight`, which "
                "also shortens the leads). The hose is a part instance of the assembly with its own BOM "
                "line: the centreline length and the mass from `density=`.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "volumes_mm3": volumes["standard"],
        "volumes_configs": {"tight": volumes["tight"]},
        "routes": routes,
        "bom": boms,
    }
    bundle(case, {asm: HOSE, "parts/port_block.pdlprt": PORT_BLOCK, "parts/clip.pdlprt": CLIP},
           asm, expected)


# --- diagnostics ----------------------------------------------------------------------------------

def err(case, stmt, code, note):
    asm = (f'pardl 0.2\n\nassembly {case} "Invalid" {{\n'
           f'  instance a = part("../parts/port_block.pdlprt")\n'
           f'  instance b = part("../parts/port_block.pdlprt") at=(100 mm, 0 mm, 0 mm)\n\n'
           f'  ground a\n  ground b\n\n  {stmt}\n}}\n')
    bundle(case, {f"assemblies/{case}.pdlasm": asm, "parts/port_block.pdlprt": PORT_BLOCK},
           f"assemblies/{case}.pdlasm", {"note": note, "codes": [code], "fails": True})


def diagnostics():
    # the corner at the lead's end and the via point both need more of the leg between them than
    # it has
    pts = path((0, 0, 40), (0, 0, 1), [(10, 0, 90)], (100, 0, 40), (0, 0, 1), 40)
    try:
        centreline(pts, 20)
        raise AssertionError("asm_err_route_bend must fail")
    except ValueError:
        pass
    err("asm_err_route_bend",
        "route r from=a.port to=b.port via=[(10 mm, 0 mm, 90 mm)] d=8 mm bend=20 mm", "E6402",
        "The arcs at both ends of the leg from the end of the first lead to the via point need more "
        "than its 14 mm.")
    err("asm_err_route_thin", "route r from=a.port to=b.port d=12 mm bend=5 mm", "E6402",
        "A bend radius of 5 mm is not more than half the 12 mm diameter.")
    err("asm_err_route_wall", "route r from=a.port to=b.port d=12 mm wall=6 mm bend=20 mm", "E5001",
        "A wall of half the diameter leaves no bore.")
    err("asm_err_route_args", "route r from=a.port to=b.port d=12 mm", "E5001",
        "A route needs `bend=`.")
    err("asm_err_route_unknown", "route r from=a.port to=b.inlet d=12 mm bend=20 mm", "E6001",
        "`b` has no connector `inlet`.")
    err("asm_err_route_mate",
        "route r from=a.port to=b.port d=12 mm bend=20 mm\n  mate m fastened(r.start, a.port)",
        "E6001", "A route is placed after the solve: a mate cannot name it.")


def main():
    hose()
    diagnostics()


if __name__ == "__main__":
    main()
