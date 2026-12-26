#!/usr/bin/env python3
"""Assembly-level feature cases (spec/assembly.md § Assembly-level features; issue #48).
Writes `asm_match_drill`, `asm_cut_relief`, `asm_feature_nested`, `asm_feature_grid`, `asm_warn_feature_miss` and `asm_err_feature_*`.

The cut volumes are closed forms (boxes minus cylinders and slots that do not overlap), checked
against build123d solids built independently: each part as a box, each tool as a cylinder or box
placed in the assembly frame from the solved poses, subtracted per affected instance. The BOM lines
follow § BOM with each machined instance on a line of its own.

    python3 corpus/tools/gen_asm_features.py    (needs numpy and build123d)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_assemblies import bundle  # noqa: E402
from gen_mates import as_json, placement  # noqa: E402

import build123d as bd  # noqa: E402

DENSITY = 7.85e-6  # kg/mm^3 (7.85 g/cm^3)
REL = 1e-9


def close(a, b, what):
    assert abs(a - b) <= REL * max(1.0, abs(b)), (what, a, b)


# --- parts ----------------------------------------------------------------------------------------

PLATE = """pardl 0.2

part plate "Plate 100 x 60 x 10" {
  material "S235" density=7.85 g/cm^3
  meta number="PL-10"

  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=100 mm h=60 mm
  }
  extrude body from profile.r distance=10 mm

  connector upper origin=(0 mm, 0 mm, 10 mm) z=+Z
  connector under origin=(0 mm, 0 mm, 0 mm) z=+Z

  publish upper_face = body.cap_end
}
"""
PLATE_V = 100.0 * 60.0 * 10.0

BLOCK = """pardl 0.2

part block "Block 40 x 40 x 20" {
  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=40 mm h=40 mm
  }
  extrude body from profile.r distance=20 mm

  connector top origin=(0 mm, 0 mm, 20 mm) z=+Z
}
"""
BLOCK_V = 40.0 * 40.0 * 20.0


def box(cx, cy, z0, w, h, t):
    return bd.Pos(cx, cy, z0 + t / 2) * bd.Box(w, h, t)


def cyl(x, y, z0, z1, d):
    return bd.Pos(x, y, (z0 + z1) / 2) * bd.Cylinder(d / 2, z1 - z0)


def volume(solid):
    return solid.volume


# --- 1. match drilling: holes through two stacked plates, on a connector plane and a published face

MATCH = """pardl 0.2

assembly asm_match_drill "Dowel and pin holes drilled through two stacked plates" {
  instance base = part("../parts/plate.pdlprt")
  instance top = part("../parts/plate.pdlprt")
  instance spare = part("../parts/plate.pdlprt") at=(0 mm, 100 mm, 0 mm)

  ground base
  ground spare

  mate stacked fastened(top.under, base.upper)

  hole dowel on=top.upper at=[(-30 mm, 0 mm), (30 mm, 0 mm)] d=8 mm depth=15 mm affects=[top, base]
  hole pin on=top.upper_face at=(0 mm, -15 mm) d=6 mm affects=[top, base]
  linear_pattern pins of=pin dir=+Y count=2 spacing=30 mm

  config default standard { }
}
"""


def match_drill():
    case = "asm_match_drill"
    # top sits on base: z 10..20; dowels from z=20 down 15 mm (top through, base 5 mm deep);
    # pins (published face, through) at y = -15 and +15, through both
    dowel_a, pin_a = math.pi * 4.0 ** 2, math.pi * 3.0 ** 2
    v_top = PLATE_V - 2 * dowel_a * 10 - 2 * pin_a * 10
    v_base = PLATE_V - 2 * dowel_a * 5 - 2 * pin_a * 10
    # build123d: the plates in the assembly frame, the tools subtracted
    tools = [cyl(x, 0, 5, 20, 8) for x in (-30, 30)] + [cyl(0, y, -1, 21, 6) for y in (-15, 15)]
    top = box(0, 0, 10, 100, 60, 10)
    base = box(0, 0, 0, 100, 60, 10)
    for t in tools:
        top = top - t
        base = base - t
    close(volume(top), v_top, "top")
    close(volume(base), v_base, "base")
    inst = {"base": {"file": "parts/plate.pdlprt", "config": None, **as_json(placement())},
            "top": {"file": "parts/plate.pdlprt", "config": None, **as_json(placement(at=(0, 0, 10)))},
            "spare": {"file": "parts/plate.pdlprt", "config": None,
                      **as_json(placement(at=(0, 100, 0)))}}

    def line(item, machined, v):
        return {"item": item, "quantity": 1, "kind": "made",
                "file": "parts/plate.pdlprt", "config": None, "overrides": {}, "mirrored": False,
                "machined": machined, "number": "PL-10", "revision": None,
                "description": "Plate 100 x 60 x 10", "material": "S235", "mass_kg": v * DENSITY, "length_mm": None,
                "vendor": None, "vendor_number": None}

    cuts = ["dowel", "pin", "pins"]
    lines = [line(1, cuts, v_base), line(2, cuts, v_top), line(3, [], PLATE_V)]
    doc = {"format": "0.2", "assembly": "assemblies/asm_match_drill.pdlasm", "config": "standard",
           "structure": "indented", "numbering": "first_appearance",
           "columns": ["item", "number", "description", "quantity"], "lines": lines}
    flat = dict(doc, structure="flat")
    expected = {
        "note": "Two plates stacked by a mate, drilled together after the solve: two 8 mm dowel holes "
                "15 mm deep from the top plate's upper connector plane (through the top plate, 5 mm into "
                "the base) and a 6 mm pin hole through both from the top plate's published upper face, "
                "repeated by a linear pattern. The spare plate is not affected. In the BOM each machined "
                "plate is a line of its own with the features that cut it and the mass of its cut solid.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "volumes_mm3": {"base": v_base, "top": v_top, "spare": PLATE_V},
        "bom": {"standard": {"indented": doc, "flat": flat}},
    }
    bundle(case, {"assemblies/asm_match_drill.pdlasm": MATCH, "parts/plate.pdlprt": PLATE},
           "assemblies/asm_match_drill.pdlasm", expected)


# --- 2. a relief across two blocks from an assembly sketch, and a circular pattern of vents --------

RELIEF = """pardl 0.2

assembly asm_cut_relief "A relief milled across two blocks and vents drilled in one" {
  param relief_depth = 5 mm

  instance a = part("../parts/block.pdlprt")
  instance b = part("../parts/block.pdlprt") at=(50 mm, 0 mm, 0 mm)

  ground a
  ground b

  sketch relief_s on a.top {
    rect r corner=(-10 mm, -18 mm) w=70 mm h=6 mm
  }
  extrude relief from relief_s.r distance=-relief_depth op=subtract affects=[a, b]
  hole vent on=b.top at=(0 mm, 8 mm) d=4 mm affects=[b]
  circular_pattern vents of=vent axis=b.top count=4

  config default shallow { }
  config deep { relief_depth = 8 mm }
}
"""


def cut_relief():
    case = "asm_cut_relief"
    out = {}
    for config, depth in (("shallow", 5.0), ("deep", 8.0)):
        slot = 30.0 * 6.0 * depth  # x -10..20 in a, 30..60 in b; y -18..-12
        vents = 4 * math.pi * 2.0 ** 2 * 20.0
        va, vb = BLOCK_V - slot, BLOCK_V - slot - vents
        a = box(0, 0, 0, 40, 40, 20) - box(25, -15, 20 - depth, 70, 6, depth)
        b = box(50, 0, 0, 40, 40, 20) - box(25, -15, 20 - depth, 70, 6, depth)
        for k in range(4):
            ang = math.radians(90 + 90 * k)
            b = b - cyl(50 + 8 * math.cos(ang), 8 * math.sin(ang), -1, 21, 4)
        close(volume(a), va, "a")
        close(volume(b), vb, "b")
        out[config] = {"a": va, "b": vb}
    inst = {"a": {"file": "parts/block.pdlprt", "config": None, **as_json(placement())},
            "b": {"file": "parts/block.pdlprt", "config": None, **as_json(placement(at=(50, 0, 0)))}}
    expected = {
        "note": "A sketch on block a's top connector plane spans both blocks; a subtracting extrude 5 mm "
                "down (8 mm in the configuration `deep`) mills a 6 mm relief across both. A 4 mm vent "
                "through block b, 8 mm off b's top axis, is repeated four times about that axis by a "
                "circular pattern; vents and relief do not overlap.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "volumes_mm3": out["shallow"],
        "volumes_configs": {"deep": out["deep"]},
    }
    bundle(case, {"assemblies/asm_cut_relief.pdlasm": RELIEF, "parts/block.pdlprt": BLOCK},
           "assemblies/asm_cut_relief.pdlasm", expected)


NESTED = """pardl 0.2

assembly asm_feature_nested "A grid of vents drilled by a pattern of a pattern" {
  instance a = part("../parts/block.pdlprt")

  ground a

  hole vent on=a.top at=(-12 mm, -10 mm) d=4 mm affects=[a]
  linear_pattern row of=vent dir=+X count=3 spacing=12 mm
  linear_pattern grid of=row dir=+Y count=2 spacing=20 mm
}
"""


def feature_nested():
    case = "asm_feature_nested"
    va = BLOCK_V - 6 * math.pi * 2.0 ** 2 * 20.0
    a = box(0, 0, 0, 40, 40, 20)
    for x in (-12, 0, 12):
        for y in (-10, 10):
            a = a - cyl(x, y, -1, 21, 4)
    close(volume(a), va, "a")
    expected = {
        "note": "A pattern of a pattern repeats every instance of the first, its original included: the "
                "2 x 3 grid has six vents, three of them at y = 10.",
        "codes": [], "fails": False, "dof": 0,
        "instances": {"a": {"file": "parts/block.pdlprt", "config": None, **as_json(placement())}},
        "volumes_mm3": {"a": va},
    }
    bundle(case, {"assemblies/asm_feature_nested.pdlasm": NESTED, "parts/block.pdlprt": BLOCK},
           "assemblies/asm_feature_nested.pdlasm", expected)


GRID = """pardl 0.2

assembly asm_feature_grid "A grid of vents drilled by one pattern, one left out" {
  param n = 3 range(2, 4)

  instance a = part("../parts/block.pdlprt")

  ground a

  hole vent on=a.top at=(-12 mm, -12 mm) d=4 mm affects=[a]
  linear_pattern grid of=vent dir=+X count=n spacing=8 mm dir2=a.top.y count2=3 spacing2=12 mm skip=[(2, 2)]
}
"""


def feature_grid():
    case = "asm_feature_grid"
    va = BLOCK_V - 8 * math.pi * 2.0 ** 2 * 20.0
    a = box(0, 0, 0, 40, 40, 20)
    for i in range(3):
        for j in range(3):
            if (i, j) != (1, 1):
                a = a - cyl(-12 + 8 * i, -12 + 12 * j, -1, 21, 4)
    close(volume(a), va, "a")
    expected = {
        "note": "A pattern in two directions in an assembly, the second along a connector's y axis: 3 x 3 vents "
                "less (2, 2), the one in the middle.",
        "codes": [], "fails": False, "dof": 0,
        "instances": {"a": {"file": "parts/block.pdlprt", "config": None, **as_json(placement())}},
        "volumes_mm3": {"a": va},
    }
    bundle(case, {"assemblies/asm_feature_grid.pdlasm": GRID, "parts/block.pdlprt": BLOCK},
           "assemblies/asm_feature_grid.pdlasm", expected)


# --- 3. a listed instance the tool misses ---------------------------------------------------------

MISS = """pardl 0.2

assembly asm_warn_feature_miss "A hole that misses one of the instances it affects" {
  instance a = part("../parts/block.pdlprt")
  instance b = part("../parts/block.pdlprt") at=(100 mm, 0 mm, 0 mm)

  ground a
  ground b

  hole h on=a.top at=(0 mm, 0 mm) d=10 mm affects=[a, b]
}
"""


def warn_miss():
    va = BLOCK_V - math.pi * 25.0 * 20.0
    close(volume(box(0, 0, 0, 40, 40, 20) - cyl(0, 0, -1, 21, 10)), va, "a")
    inst = {"a": {"file": "parts/block.pdlprt", "config": None, **as_json(placement())},
            "b": {"file": "parts/block.pdlprt", "config": None, **as_json(placement(at=(100, 0, 0)))}}
    expected = {
        "note": "The hole through block a does not reach block b, 100 mm away: W6017, and b is left uncut.",
        "codes": ["W6017"], "fails": False, "dof": 0,
        "instances": inst,
        "volumes_mm3": {"a": va, "b": BLOCK_V},
    }
    bundle("asm_warn_feature_miss", {"assemblies/asm_warn_feature_miss.pdlasm": MISS,
                                     "parts/block.pdlprt": BLOCK},
           "assemblies/asm_warn_feature_miss.pdlasm", expected)


# --- diagnostics ----------------------------------------------------------------------------------

def err(case, stmt, code, note):
    asm = (f'pardl 0.2\n\nassembly {case} "Invalid" {{\n  instance a = part("../parts/block.pdlprt")\n\n'
           f'  ground a\n\n  {stmt}\n}}\n')
    bundle(case, {f"assemblies/{case}.pdlasm": asm, "parts/block.pdlprt": BLOCK},
           f"assemblies/{case}.pdlasm", {"note": note, "codes": [code], "fails": True})


def diagnostics():
    err("asm_err_feature_kind", "fillet blend edges=[a] r=2 mm", "E5003",
        "Only holes, subtracting extrudes and patterns of them are assembly features; a fillet is not.")
    err("asm_err_feature_add",
        "sketch s on a.top {\n    rect r corner=(0 mm, 0 mm) w=10 mm h=10 mm\n  }\n"
        "  extrude boss from s.r distance=5 mm affects=[a]", "E5003",
        "An extrude that adds material: an assembly feature only subtracts.")
    err("asm_err_feature_affects", "hole h on=a.top at=(0 mm, 0 mm) d=5 mm", "E5001",
        "A hole in an assembly needs `affects=`.")
    err("asm_err_feature_unknown", "hole h on=a.top at=(0 mm, 0 mm) d=5 mm affects=[a, c]", "E6001",
        "`affects=` names an instance `c` the assembly does not have.")


def main():
    match_drill()
    cut_relief()
    feature_nested()
    feature_grid()
    warn_miss()
    diagnostics()


if __name__ == "__main__":
    main()
