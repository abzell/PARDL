#!/usr/bin/env python3
"""Weld cases (spec/assembly.md § Welds, draft; issue #50).
Writes `asm_welded_bracket`, `asm_weld_tube` and `asm_err_weld_*`.

The common edges, path lengths, welded lengths and bead volumes are computed in closed form from the
parts' dimensions and placements: the edges of each contact area at which both solids continue, the
bead `1/2 s^2 sin(phi)` times the edge length on a straight edge, times `alpha rho` on a circular one.
The bead volumes are checked against build123d independently: the triangles are drawn and swept with
build123d, and the volume of their union is measured.

    python3 corpus/tools/gen_welds.py    (needs build123d)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_assemblies import bundle  # noqa: E402
from gen_mates import as_json, placement  # noqa: E402

import build123d as bd  # noqa: E402

REL = 1e-9
STEEL = 7.85e-6  # kg/mm^3


def close(a, b, what, rel=REL):
    assert abs(a - b) <= rel * max(1.0, abs(b)), (what, a, b)


def block(name, title, w, d, h, number):
    """A block centred on the origin in x and y, from z = 0 to h."""
    return f"""pardl 0.2

part {name} "{title}" {{
  material "S235" density=7.85 g/cm^3
  meta number="{number}"

  sketch profile on plane.XY {{
    rect r center=(0 mm, 0 mm) w={w:g} mm h={d:g} mm
  }}
  extrude body from profile.r distance={h:g} mm
}}
"""


def intermittent(edges, length, pitch):
    """The welded length of `length` segments at `pitch` on each edge (spec: per common edge)."""
    total = 0.0
    for e in edges:
        if e >= length:
            n = 1 if pitch is None else math.floor((e - length) / pitch + 1e-9) + 1
            total += n * length
    return total


def rectangle_edges(w, d):
    """The common edges of a block standing inside the top face of a larger one: its footprint."""
    return [w, w, d, d]


def prism_beads(w, d, s, z0):
    """build123d: the beads around a w x d footprint at height z0, as right triangles swept along
    each side (legs on the floor and up the block's wall)."""
    beads = []
    for (x0, y0, dx, dy, ox, oy) in ((-w / 2, d / 2, 1, 0, 0, 1), (-w / 2, -d / 2, 1, 0, 0, -1),
                                     (w / 2, -d / 2, 0, 1, 1, 0), (-w / 2, -d / 2, 0, 1, -1, 0)):
        length = w if dx else d
        p0 = bd.Vector(x0, y0, z0)
        tri = bd.Polyline(p0, p0 + bd.Vector(ox * s, oy * s, 0), p0 + bd.Vector(0, 0, s), close=True)
        face = bd.make_face(tri)
        beads.append(bd.extrude(face, amount=length, dir=(dx, dy, 0)))
    out = beads[0]
    for b in beads[1:]:
        out = out + b
    return out.volume


def ring_bead(r, s, z0, outward):
    """build123d: a bead around a circle of radius r at height z0, outside (outward) or inside."""
    sgn = 1 if outward else -1
    p0 = bd.Vector(r, 0, z0)
    tri = bd.Polyline(p0, p0 + bd.Vector(sgn * s, 0, 0), p0 + bd.Vector(0, 0, s), close=True)
    face = bd.make_face(tri)
    return bd.revolve(face, bd.Axis.Z, 360).volume


# --- 1. a welded bracket: a weldment of a base and two gussets, and a loose clip ------------------

BASE = block("base", "Base plate 200 x 100 x 10", 200, 100, 10, "BP-1")
GUSSET = block("gusset", "Gusset 80 x 8 x 60", 80, 8, 60, "GU-1")
CLIP = block("clip", "Clip 20 x 20 x 10", 20, 20, 10, "CL-1")

BRACKET = """pardl 0.2

assembly asm_welded_bracket "A base and two gussets welded into one item, and a loose clip" {
  instance base = part("../parts/base.pdlprt") weldment=frame
  instance g1 = part("../parts/gusset.pdlprt") at=(0 mm, 30 mm, 10 mm) weldment=frame
  instance g2 = part("../parts/gusset.pdlprt") at=(0 mm, -30 mm, 10 mm) weldment=frame
  instance clip = part("../parts/clip.pdlprt") at=(300 mm, 0 mm, 0 mm)

  ground base
  ground g1
  ground g2
  ground clip

  weld w1 between=[g1, base] type=fillet size=6 mm side=both bead
  weld w2 between=[g2, base] type=fillet throat=4 mm length=30 mm pitch=50 mm field
}
"""


def line(item, quantity, kind, file, number, description, material, mass, children=None):
    ln = {"item": item, "quantity": quantity, "kind": kind, "file": file, "config": None,
          "overrides": {}, "mirrored": False, "machined": [], "number": number, "revision": None,
          "description": description, "material": material, "mass_kg": mass, "length_mm": None,
          "vendor": None, "vendor_number": None}
    if children is not None:
        ln["lines"] = children
    return ln


def bracket():
    case = "asm_welded_bracket"
    asm = f"assemblies/{case}.pdlasm"
    v_base, v_gusset, v_clip = 200 * 100 * 10.0, 80 * 8 * 60.0, 20 * 20 * 10.0
    edges = rectangle_edges(80, 8)
    path = sum(edges)
    # w1: a 6 mm fillet all along, with a bead; the corners are right angles
    s1 = 6.0
    bead = 0.5 * s1 ** 2 * math.sin(math.pi / 2) * path
    close(bead, prism_beads(80, 8, s1, 10.0), "w1 bead", 1e-9)
    # w2: a 4 mm throat, 30 mm segments at a 50 mm pitch: two on each long side, none on the ends
    s2 = 4.0 * math.sqrt(2.0)
    l2 = intermittent(edges, 30.0, 50.0)
    assert l2 == 120.0
    welds = [
        {"name": "w1", "type": "fillet", "size_mm": s1, "throat_mm": s1 / math.sqrt(2.0),
         "length_mm": path, "path_mm": path, "pitch_mm": None, "side": "both",
         "all_around": False, "field": False, "bead": True, "bead_volume_mm3": bead,
         "between": ["g1", "base"]},
        {"name": "w2", "type": "fillet", "size_mm": s2, "throat_mm": 4.0, "length_mm": l2,
         "path_mm": path, "pitch_mm": 50.0, "side": "arrow", "all_around": False, "field": True,
         "bead": False, "bead_volume_mm3": None, "between": ["g2", "base"]},
    ]
    m_base, m_gusset, m_clip = v_base * STEEL, v_gusset * STEEL, v_clip * STEEL
    # the weldment: its members' masses and the bead of w1 (both its instances are members),
    # in the density of g1, the first instance of `between=`
    m_frame = m_base + 2 * m_gusset + bead * STEEL
    cut = [line(1, 1, "made", "parts/base.pdlprt", "BP-1", "Base plate 200 x 100 x 10", "S235",
                m_base),
           line(2, 2, "made", "parts/gusset.pdlprt", "GU-1", "Gusset 80 x 8 x 60", "S235",
                m_gusset)]
    indented = [line(1, 1, "made", asm, None, "frame", None, m_frame, cut),
                line(2, 1, "made", "parts/clip.pdlprt", "CL-1", "Clip 20 x 20 x 10", "S235",
                     m_clip)]
    flat = [dict(cut[0]), dict(cut[1]),
            line(3, 1, "made", "parts/clip.pdlprt", "CL-1", "Clip 20 x 20 x 10", "S235", m_clip)]
    doc = {"format": "0.2", "assembly": asm, "config": None, "structure": "indented",
           "numbering": "first_appearance", "columns": ["item", "number", "description", "quantity"],
           "lines": indented}
    expected = {
        "note": "Two gussets stand on a base plate. Their common edges are the four sides of each "
                "footprint (176 mm): `w1` welds them all and adds a bead of 1/2 s^2 L; `w2` lays 30 mm "
                "segments at a 50 mm pitch, two on each 80 mm side and none on the 8 mm ends. The base "
                "and the gussets are the weldment `frame`, one BOM line with its cut list and the "
                "bead's mass; a flat BOM dissolves it into its members.",
        "codes": [], "fails": False, "dof": 0,
        "instances": {
            "base": {"file": "parts/base.pdlprt", "config": None, **as_json(placement())},
            "g1": {"file": "parts/gusset.pdlprt", "config": None,
                   **as_json(placement(at=(0, 30, 10)))},
            "g2": {"file": "parts/gusset.pdlprt", "config": None,
                   **as_json(placement(at=(0, -30, 10)))},
            "clip": {"file": "parts/clip.pdlprt", "config": None,
                     **as_json(placement(at=(300, 0, 0)))},
            "w1": {"file": asm, "config": None, **as_json(placement())},
        },
        "volumes_mm3": {"base": v_base, "g1": v_gusset, "g2": v_gusset, "clip": v_clip,
                        "w1": bead},
        "welds": welds,
        "bom": {"default": {"indented": doc,
                            "flat": dict(doc, structure="flat", lines=flat)}},
    }
    bundle(case, {asm: BRACKET, "parts/base.pdlprt": BASE, "parts/gusset.pdlprt": GUSSET,
                  "parts/clip.pdlprt": CLIP}, asm, expected)


# --- 2. a tube welded all around to a mounting plate, outside and inside --------------------------------

MOUNT = block("mount", "Mounting plate 120 x 120 x 12", 120, 120, 12, "MP-1")
TUBE = """pardl 0.2

part tube "Tube 60 x 5" {
  material "S235" density=7.85 g/cm^3
  meta number="TU-60"

  sketch s on plane.XY {
    circle o center=(0 mm, 0 mm) r=30 mm
    circle i center=(0 mm, 0 mm) r=25 mm
  }
  extrude body from s.o distance=80 mm
  extrude bore from s.i distance=80 mm op=subtract
}
"""

TUBE_ASM = """pardl 0.2

assembly asm_weld_tube "A tube standing on a mounting plate, welded all around outside and inside" {
  instance mount = part("../parts/mount.pdlprt")
  instance tube = part("../parts/tube.pdlprt") at=(0 mm, 0 mm, 12 mm)

  ground mount
  ground tube

  weld w between=[tube, mount] type=fillet throat=4 mm all_around bead
}
"""


def tube():
    case = "asm_weld_tube"
    asm = f"assemblies/{case}.pdlasm"
    ro, ri, h = 30.0, 25.0, 80.0
    s = 4.0 * math.sqrt(2.0)
    path = 2 * math.pi * (ro + ri)
    # the outer ring's centroid lies s/3 outside the tube, the inner one's s/3 inside it
    outer = 0.5 * s * s * 2 * math.pi * (ro + s / 3)
    inner = 0.5 * s * s * 2 * math.pi * (ri - s / 3)
    close(outer, ring_bead(ro, s, 12.0, True), "outer bead", 1e-9)
    close(inner, ring_bead(ri, s, 12.0, False), "inner bead", 1e-9)
    bead = outer + inner
    welds = [{"name": "w", "type": "fillet", "size_mm": s, "throat_mm": 4.0, "length_mm": path,
              "path_mm": path, "pitch_mm": None, "side": "arrow", "all_around": True,
              "field": False, "bead": True, "bead_volume_mm3": bead,
              "between": ["tube", "mount"]}]
    v_mount = 120 * 120 * 12.0
    v_tube = math.pi * (ro * ro - ri * ri) * h
    lines = [line(1, 1, "made", "parts/mount.pdlprt", "MP-1", "Mounting plate 120 x 120 x 12",
                  "S235", v_mount * STEEL),
             line(2, 1, "made", "parts/tube.pdlprt", "TU-60", "Tube 60 x 5", "S235",
                  v_tube * STEEL)]
    doc = {"format": "0.2", "assembly": asm, "config": None, "structure": "indented",
           "numbering": "first_appearance", "columns": ["item", "number", "description", "quantity"],
           "lines": lines}
    expected = {
        "note": "A tube stands on a mounting plate. Its end touches the plate in an annulus whose "
                "two circles are both common edges, the plate continuing outside and inside the tube; "
                "the weld runs along both, and its bead is two rings (Pappus). The bead is excluded "
                "from the BOM.",
        "codes": [], "fails": False, "dof": 0,
        "instances": {
            "mount": {"file": "parts/mount.pdlprt", "config": None, **as_json(placement())},
            "tube": {"file": "parts/tube.pdlprt", "config": None,
                     **as_json(placement(at=(0, 0, 12)))},
            "w": {"file": asm, "config": None, **as_json(placement())},
        },
        "volumes_mm3": {"mount": v_mount, "tube": v_tube, "w": bead},
        "welds": welds,
        "bom": {"default": {"indented": doc, "flat": dict(doc, structure="flat")}},
    }
    bundle(case, {asm: TUBE_ASM, "parts/mount.pdlprt": MOUNT, "parts/tube.pdlprt": TUBE}, asm,
           expected)


# --- diagnostics ----------------------------------------------------------------------------------

PLATE = block("plate", "Plate 40 x 40 x 10", 40, 40, 10, "PL-1")


def err(case, b_at, stmt, code, note, a_args=""):
    asm = (f'pardl 0.2\n\nassembly {case} "Invalid" {{\n'
           f'  instance a = part("../parts/plate.pdlprt"){a_args}\n'
           f'  instance b = part("../parts/plate.pdlprt") at={b_at}\n\n'
           f'  ground a\n  ground b\n' + (f'\n  {stmt}\n' if stmt else '') + '}\n')
    bundle(case, {f"assemblies/{case}.pdlasm": asm, "parts/plate.pdlprt": PLATE},
           f"assemblies/{case}.pdlasm", {"note": note, "codes": [code], "fails": True})


def diagnostics():
    on_top = "(0 mm, 0 mm, 10 mm)"
    err("asm_err_weld_apart", "(100 mm, 0 mm, 0 mm)",
        "weld w between=[a, b] type=fillet size=4 mm", "E6403",
        "The plates are 60 mm apart: they have no common edge.")
    err("asm_err_weld_flush", on_top, "weld w between=[a, b] type=fillet size=4 mm", "E6403",
        "The plates are stacked flush: every side of the contact area is a flat face, no corner.")
    err("asm_err_weld_type", on_top, "weld w between=[a, b] type=braze size=4 mm", "E5001",
        "`braze` is not a weld type.")
    err("asm_err_weld_size", on_top, "weld w between=[a, b] type=fillet", "E5001",
        "A fillet weld needs `size=` or `throat=`.")
    err("asm_err_weld_throat", on_top, "weld w between=[a, b] type=butt throat=3 mm", "E5001",
        "`throat=` is for fillet welds.")
    err("asm_err_weld_bead", on_top,
        "weld w between=[a, b] type=fillet size=4 mm length=10 mm pitch=20 mm bead", "E5001",
        "A bead is built only along the whole path (`length=all`).")
    err("asm_err_weld_same", on_top, "weld w between=[a, a] type=fillet size=4 mm", "E5001",
        "A weld joins two different instances.")
    err("asm_err_weld_unknown", on_top, "weld w between=[a, c] type=fillet size=4 mm", "E6001",
        "There is no instance `c`.")
    err("asm_err_weld_weldment", "(100 mm, 0 mm, 0 mm)", "", "E5001",
        "An excluded instance cannot be part of a weldment.", " bom=exclude weldment=f")


def main():
    bracket()
    tube()
    diagnostics()


if __name__ == "__main__":
    main()
