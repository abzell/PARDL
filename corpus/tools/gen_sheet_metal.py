#!/usr/bin/env python3
"""Corpus cases for sheet metal (spec/sheet-metal.md): sm_* cases.

Each case is built twice. The sheet model (smlib.py) unrolls the part into its blank, folds every
piece into place and gives the volume (flat areas times the thickness, bend sectors in closed form)
and the bounding box (the extremes of the folded lines and arcs); area and centre of mass are the sums over the
pieces (profiles3d.py), less the faces where a bend meets its neighbours; the flat pattern comes from the
blank. A build123d model of the same part, made of a solid per piece, checks the volume and the box
and the area and the centre of mass. The flat pattern's sizes and bend allowances are asserted
against hand formulas written out per case (bend allowance BA = theta (R + K t), the flat length of
an L as the sum of its flats and one BA, and so on), so that the gate (flat lengths within 0.01 mm of
the analytic bend allowance) is checked twice. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_sheet_metal.py
"""
import json
import math
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import profiles3d as P3  # noqa: E402
import smlib  # noqa: E402
from corpuslib import ROOT, run_reference, settle, write  # noqa: E402
from smlib import PI, P, Sheet, SheetError, app, frame, poly, seg_end, seg_start  # noqa: E402

DEG = PI / 180


# --- the build123d model of a sheet ---------------------------------------------------------------

def fmt(v):
    return repr(round(float(v), 12))


def p3(p, z):
    return f"({fmt(p[0])}, {fmt(p[1])}, {fmt(z)})"


def loop_code(loop, z):
    out = []
    for s in loop:
        if s[0] == "L":
            out.append(f"('L', {p3(s[1], z)}, {p3(s[2], z)})")
        else:
            c, r, a0, a1 = s[1], s[2], s[3], s[4]
            am = (a0 + a1) / 2
            mid = c + r * np.array([math.cos(am), math.sin(am)])
            if abs(abs(a1 - a0) - 2 * PI) < 1e-9:
                out.append(f"('C', {p3(c, z)}, {fmt(r)})")
            else:
                out.append(f"('A', {p3(seg_start(s), z)}, {p3(mid, z)}, {p3(seg_end(s), z)})")
    return "[" + ", ".join(out) + "]"


def mat_code(M):
    return "[" + ", ".join("[" + ", ".join(fmt(x) for x in row) + "]" for row in M[:3]) + "]"


REF_HELPERS = """\
from OCP.gp import gp_Trsf


def place(s, M):
    tr = gp_Trsf()
    tr.SetValues(*M[0], *M[1], *M[2])
    return s.moved(Location(tr))


def wire(segs):
    if segs[0][0] == 'C':
        return Wire([Edge.make_circle(segs[0][2], Plane((segs[0][1][0], segs[0][1][1], segs[0][1][2])))])
    es = []
    for s in segs:
        if s[0] == 'L':
            es.append(Line(s[1], s[2]))
        else:
            es.append(ThreePointArc(s[1], s[2], s[3]))
    return Wire(es)


def plate(loops, t):
    return extrude(Face(wire(loops[0]), [wire(lp) for lp in loops[1:]]), amount=t)


def bevel(la, lb):
    return Solid(loft([Face(wire(la)), Face(wire(lb))], ruled=True).wrapped)


def sector(pts, c, ax, deg):
    f = Face(Wire.make_polygon([Vector(*p) for p in pts], close=True))
    return revolve(f, axis=Axis(c, ax), revolution_arc=deg)


parts = []
"""


def ref_code(sh, extra=""):
    t = sh.t
    code = [REF_HELPERS]
    for r in sh.regions:
        if r.loops_b is r.loops:
            code.append(f"parts.append(place(plate([{', '.join(loop_code(lp, 0) for lp in r.loops)}], "
                        f"{fmt(t)}), {mat_code(r.G)}))")
        else:
            code.append(f"parts.append(place(bevel({loop_code(r.loops[0], 0)}, "
                        f"{loop_code(r.loops_b[0], t)}), {mat_code(r.G)}))")
    for b in sh.bends:
        c, ax = sh.bend_axis(b)
        z = np.array([0, 0, 1.0])
        r0 = -z if b.up else z
        dd = np.append(smlib.unit(b.q1 - b.q0), 0.0)
        pts = [c + r0 * b.R, c + r0 * (b.R + t), c + dd * b.width() + r0 * (b.R + t),
               c + dd * b.width() + r0 * b.R]
        pl = ", ".join(f"({fmt(p[0])}, {fmt(p[1])}, {fmt(p[2])})" for p in pts)
        code.append(f"parts.append(place(sector([{pl}], ({fmt(c[0])}, {fmt(c[1])}, {fmt(c[2])}), "
                    f"({fmt(ax[0])}, {fmt(ax[1])}, {fmt(ax[2])}), {fmt(math.degrees(b.theta))}), "
                    f"{mat_code(sh.regions[0].G @ np.linalg.inv(sh.regions[0].G) @ b.parent.G)}))")
    code.append(extra)
    code.append("shape = parts[0]\nfor _p in parts[1:]:\n    shape = shape.fuse(_p)\nshape = shape.clean()\n")
    return "\n".join(code)


def measure(sh, extra=None):
    """Volume, area and centre of mass of the folded sheet from its pieces."""
    t, z = sh.t, np.array([0, 0, 1.0])
    m = extra or P3.Measure()

    def loop2(loop):
        out = []
        for s in loop:
            out.append(("L", s[1], s[2]) if s[0] == "L" else ("P", s[1], s[2], s[3], s[4]))
        return out
    for r in sh.regions:
        if r.loops_b is r.loops:
            piece = P3.slab(P3.Profile([loop2(lp) for lp in r.loops]), np.zeros(3), [1, 0, 0], [0, 1, 0], t)
        else:
            assert len(r.loops) == 1 and all(s[0] == "L" for lp in (r.loops[0], r.loops_b[0]) for s in lp)
            piece = P3.ruled([(*s[1], 0) for s in r.loops[0]], [(*s[1], t) for s in r.loops_b[0]])
        m += piece.moved(r.G)
    for b in sh.bends:
        c, ax = sh.bend_axis(b)
        r0, d = (-z if b.up else z), np.append(smlib.unit(b.q1 - b.q0), 0.0)
        w = b.width()
        q = [(b.R, 0), (b.R + t, 0), (b.R + t, w), (b.R, w)]
        m += P3.sector(P3.Profile([[("L", p, n) for p, n in zip(q, q[1:] + q[:1])]]), c, r0, d, c, ax, b.theta).moved(b.parent.G)
        m = m.touching(2 * w * t)
    return m


def emit(name, source, sh, flat, note, extra_ref="", extra_volume=0.0, files=None,
         touching=0.0):
    """Writes a valid case: the values of the sheet model, checked against build123d.
    `touching`: the area where a closed hem's return lies on its wall, less the free end of a rolled one."""
    vol = sh.volume() + extra_volume
    lo, hi = sh.box()
    code = ref_code(sh, extra_ref)
    got = run_reference(code)
    if abs(got["volume_mm3"] - vol) > 1e-6 * max(1.0, vol):
        sys.exit(f"{name}: sheet-model volume {vol} disagrees with build123d {got['volume_mm3']}")
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], list(lo) + list(hi)):
        if abs(a - b) > 1e-5:
            sys.exit(f"{name}: sheet-model box {lo} {hi} disagrees with build123d "
                     f"{got['bbox_min_mm']} {got['bbox_max_mm']}")
    if got["topology"]["solids"] != 1:
        sys.exit(f"{name}: build123d makes {got['topology']['solids']} solids")
    expected = {
        "note": note,
        "volume_mm3": vol,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi],
        "topology": {"solids": 1},
        "flat_pattern": clean(flat),
    }
    m = measure(sh).touching(touching)
    assert abs(m.volume - vol) < 1e-9 * vol, (name, m.volume, vol)
    settle(name, expected, None, m.area, m.centre)
    write_case(name, source, expected, code, files)


def clean(v):
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x) for x in v]
    if isinstance(v, (float, np.floating)):
        x = float(v)
        return 0.0 if abs(x) < 1e-12 else x
    return v


def write_case(name, source, expected, code=None, files=None):
    d = os.path.join(ROOT, name)
    if os.path.isdir(d):
        shutil.rmtree(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source)
    for path, text in (files or {}).items():
        write(os.path.join(d, path), text)
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if code is not None:
        from corpuslib import REF_HEAD, REF_TAIL
        write(os.path.join(d, "reference.py"), REF_HEAD + code + "\n" + REF_TAIL)
    print("wrote", name)


def invalid(name, source, codes, note, files=None):
    lines = []
    src = source.splitlines()
    for c, needle in codes:
        lines.append(next(i + 1 for i, ln in enumerate(src) if needle in ln))
    expected = {"codes": [c for c, _ in codes], "lines": lines, "fails": True, "note": note}
    write_case(name, source, expected, None, files)


def part(name, title, body):
    return f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'


def close(a, b, tol=1e-9, what=""):
    if abs(a - b) > tol:
        sys.exit(f"{what}: {a} != {b}")


# --- cases ----------------------------------------------------------------------------------------

def bracket_l():
    """A contour flange: an L of two legs."""
    t, R, K, W = 2.0, 3.0, 0.44, 50.0
    sh = Sheet(t, R, K)
    # chain in the XZ sketch: x along X, y along Z (plane.XZ has normal -Y)
    regs = sh.contour("base", [(0, 40), (0, 0), (60, 0)], W, np.zeros(3), [1, 0, 0], [0, 0, 1],
                      segnames=["s.l1", "s.l2"])
    fl = sh.flat(regs[1], "a")
    # hand formulas: the chain is face_a's trace; the legs turn left, toward the material
    th = PI / 2
    ba = th * (R + K * t)
    sb = (R + t) * math.tan(th / 2)
    flat_len = (40 - sb) + (60 - sb) + ba
    close(fl["bends"][0]["allowance_mm"], ba, what="BA")
    close(max(fl["size_mm"]), flat_len, what="flat length")
    close(min(fl["size_mm"]), W, what="flat width")
    vol = ((40 - sb) + (60 - sb)) * W * t + th / 2 * ((R + t) ** 2 - R ** 2) * W
    close(sh.volume(), vol, 1e-9, "volume")
    src = part("sm_bracket_l", "L bracket: a contour flange with one bend", f"""\
  sheet_metal thickness=2 mm bend_radius=3 mm k_factor=0.44
  sketch s on plane.XZ {{
    line l1 start=(0 mm, 40 mm) end=(0 mm, 0 mm)
    line l2 start=(0 mm, 0 mm) end=(60 mm, 0 mm)
  }}
  flange base from s width=50 mm
  flat_pattern fp fixed=base.face_a(s.l2)
""")
    emit("sm_bracket_l", src, sh, fl,
         "Contour flange of two legs, 40 and 60 mm to face_a's virtual sharp: the flat is "
         f"(40 - sb) + (60 - sb) + BA = {flat_len:.6f} mm, sb = (R + t) tan 45 deg, BA = pi/2 (R + K t).")


def rect_base(sh, w, h, x0=0.0, y0=0.0, name="base", sk="s.r"):
    pts = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    return sh.base(name, [poly(pts, [f"{name}.side({sk}.{r})" for r in ("bottom", "right", "top", "left")])])


def face_frame(sh, r, face):
    """The hole frame of a region's face (spec/features.md § Hole frames)."""
    G = r.G
    z = 0.0 if face == "a" else sh.t
    n = smlib.vec(G, [0, 0, 1])
    normal = -n if face == "a" else n
    o3 = app(G, [0, 0, z])
    origin = normal * float(np.dot(o3, normal))
    if abs(normal[2]) > 1 - 1e-12:
        x = np.array([1.0, 0, 0])
    else:
        x = smlib.unit(np.cross([0, 0, 1.0], normal))
    return origin, x, np.cross(normal, x), normal


def on_face(sh, r, face, at):
    o, x, y, _ = face_frame(sh, r, face)
    return o + x * at[0] + y * at[1]


def flat_len_chain(lengths, turns, R, t, bas):
    """Hand formula: the flat length of a chain given to face_a's virtual sharps."""
    tot = 0.0
    for i, L in enumerate(lengths):
        f = L
        if i > 0:
            th, up = turns[i - 1]
            f -= (R + t) * math.tan(th / 2) if up else R * math.tan(th / 2)
        if i < len(lengths) - 1:
            th, up = turns[i]
            f -= (R + t) * math.tan(th / 2) if up else R * math.tan(th / 2)
        tot += f
    return tot + sum(bas)


def channel():
    """A contour flange with three bends both ways, on the right of its chain (flip), with its own
    radius."""
    t, R, K, W = 1.5, 4.0, 0.33, 30.0
    sh = Sheet(t, 2.0, K)
    pts = [(0, 30), (0, 0), (40, 0), (40, 25), (60, 25)]
    regs = sh.contour("ch", pts, W, np.zeros(3), [1, 0, 0], [0, 1, 0], flip=True, R=R,
                      segnames=["s.a", "s.b", "s.c", "s.d"])
    fl = sh.flat(regs[1], "b")
    # hand formula: with flip the material is right of the chain; a right turn bends toward it
    e = [smlib.unit(np.subtract(pts[i + 1], pts[i])) for i in range(4)]
    turns = []
    for i in range(3):
        crs = e[i][0] * e[i + 1][1] - e[i][1] * e[i + 1][0]
        turns.append((PI / 2, crs < 0))
    ba = PI / 2 * (R + K * t)
    L = [30, 40, 25, 20]
    close(max(fl["size_mm"]), flat_len_chain(L, turns, R, t, [ba] * 3), what="channel flat")
    close(min(fl["size_mm"]), W, what="channel width")
    src = part("sm_channel", "Channel: a contour flange with three bends", """\
  sheet_metal thickness=1.5 mm bend_radius=2 mm k_factor=0.33
  sketch s on plane.XY {
    line a start=(0 mm, 30 mm) end=(0 mm, 0 mm)
    line b start=(0 mm, 0 mm) end=(40 mm, 0 mm)
    line c start=(40 mm, 0 mm) end=(40 mm, 25 mm)
    line d start=(40 mm, 25 mm) end=(60 mm, 25 mm)
  }
  flange ch from s width=30 mm radius=4 mm flip
  flat_pattern fp fixed=ch.face_b(s.b)
""")
    emit("sm_channel", src, sh, fl,
         "Contour flange of four lines with the sheet on the right of the chain (flip) and a radius "
         "of 4 mm instead of the part's 2 mm: two bends turn toward the material, one away; the "
         "flat is the sum of the lines less their setbacks plus three BA.")


TABLE = """\
# Bend allowances measured on a press brake for 1.5 mm sheet (an example, not a standard).
format = "0.2"
kind = "allowance"

[[bend]]
thickness = "1.5 mm"
radius = "2 mm"
angles = ["30 deg", "60 deg", "90 deg", "120 deg"]
values = ["1.3 mm", "2.6 mm", "3.9 mm", "5.3 mm"]

[[bend]]
thickness = "1.5 mm"
radius = "3 mm"
angles = ["90 deg"]
values = ["5.4 mm"]
"""


def z_table():
    """A Z of two 45 deg bends whose allowance comes from a bend table, interpolated in angle."""
    t, R = 1.5, 2.0
    table = ("allowance", {(1.5, 2.0): ([30, 60, 90, 120], [1.3, 2.6, 3.9, 5.3]),
                           (1.5, 3.0): ([90], [5.4])})
    sh = Sheet(t, R, 0.5, table=table)
    c45 = math.cos(PI / 4)
    pts = [(0, 0), (40, 0), (40 + 30 * c45, 30 * c45), (100 + 30 * c45, 30 * c45)]
    regs = sh.contour("z", pts, 40.0, np.zeros(3), [1, 0, 0], [0, 0, 1], segnames=["s.a", "s.b", "s.c"])
    fl = sh.flat(regs[0], "a")
    ba = 1.3 + (45 - 30) / 30 * (2.6 - 1.3)
    close(fl["bends"][0]["allowance_mm"], ba, what="table BA")
    turns = [(PI / 4, False), (PI / 4, True)]
    # the first turn is to the right of a chain whose material lies left: away from it
    close(max(fl["size_mm"]), flat_len_chain([40, 30, 60], turns, R, t, [ba, ba]), what="z flat")
    src = part("sm_z_table", "Z bend with allowances from a bend table", """\
  sheet_metal thickness=1.5 mm bend_radius=2 mm bend_table="../tables/bends.toml"
  sketch s on plane.XZ {
    line a start=(0 mm, 0 mm) end=(40 mm, 0 mm)
    line b start=(40 mm, 0 mm) end=(40 mm + 30 mm * cos(45 deg), 30 mm * sin(45 deg))
    line c start=(40 mm + 30 mm * cos(45 deg), 30 mm * sin(45 deg)) end=(100 mm + 30 mm * cos(45 deg), 30 mm * sin(45 deg))
  }
  flange z from s width=40 mm
  flat_pattern fp fixed=z.face_a(s.a)
""")
    emit("sm_z_table", src, sh, fl,
         "Two 45 deg bends of radius 2 mm in 1.5 mm sheet: the bend table has no row at 45 deg, so "
         "BA is interpolated between 30 and 60 deg: 1.3 + 0.5 (2.6 - 1.3) = 1.95 mm.",
         files={"tables/bends.toml": TABLE})


DTABLE = """\
# Bend deductions for 2 mm sheet (an example, not a standard).
format = "0.2"
kind = "deduction"

[[bend]]
thickness = "2 mm"
radius = "2 mm"
angles = ["45 deg", "90 deg", "135 deg"]
values = ["1.2 mm", "3.6 mm", "7.9 mm"]
"""


def u_deduction():
    """A U of a base flange and two edge flanges, with bend deductions from a table."""
    t, R = 2.0, 2.0
    table = ("deduction", {(2.0, 2.0): ([45, 90, 135], [1.2, 3.6, 7.9])})
    sh = Sheet(t, R, 0.5, table=table)
    b = rect_base(sh, 60, 40)
    sh.edge_flange("f1", b, "base.side(s.r.bottom)", 25)
    sh.edge_flange("f2", b, "base.side(s.r.top)", 25)
    fl = sh.flat(b, "b")
    ossb = (R + t) * math.tan(PI / 4)
    ba = 2 * ossb - 3.6
    close(fl["bends"][0]["allowance_mm"], ba, what="BD")
    # flat across: 40 + 2 (25 - OSSB + BA) = 40 + 2 (25 + OSSB - BD)
    close(max(fl["size_mm"]), 40 + 2 * (25 + ossb - 3.6), what="U flat")
    src = part("sm_u_deduction", "U channel with bend deductions from a table", """\
  sheet_metal thickness=2 mm bend_radius=2 mm bend_table="../tables/deductions.toml"
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm
  }
  flange base from s.r
  edge_flange f1 edge=base.side(s.r.bottom) length=25 mm
  edge_flange f2 edge=base.side(s.r.top) length=25 mm
  flat_pattern fp fixed=base.face_b
""")
    emit("sm_u_deduction", src, sh, fl,
         "Two 90 deg flanges 25 mm to the outer virtual sharp; the table gives BD = 3.6 mm, so "
         "BA = 2 (R + t) tan 45 deg - BD = 4.4 mm and the flat is 40 + 2 (25 + 4 - 3.6) mm long.",
         files={"tables/deductions.toml": DTABLE})


def edge_lengths():
    """Edge flanges measured to the outer and inner virtual sharp and the tangent line, with a K of
    their own, at 90, 120 and 45 deg, up and down."""
    t, R, K = 1.0, 1.5, 0.42
    sh = Sheet(t, R, K)
    b = rect_base(sh, 80, 60)
    sh.edge_flange("f1", b, "base.side(s.r.bottom)", 20, k=0.3)
    sh.edge_flange("f2", b, "base.side(s.r.top)", 20, theta=120 * DEG, up=False,
                   length_ref="inner_virtual_sharp")
    sh.edge_flange("f3", b, "base.side(s.r.right)", 15, theta=45 * DEG, length_ref="tangent")
    fl = sh.flat(b, "a")
    ba1 = PI / 2 * (R + 0.3 * t)
    ba2 = 2 * PI / 3 * (R + K * t)
    ba3 = PI / 4 * (R + K * t)
    f1 = 20 - (R + t)
    f2 = 20 - R * math.tan(PI / 3)
    close(fl["size_mm"][1], f1 + ba1 + 60 + ba2 + f2, what="flat across f1, f2")
    close(fl["size_mm"][0], 80 + ba3 + 15, what="flat across f3")
    src = part("sm_edge_lengths", "Edge flanges measured three ways", """\
  sheet_metal thickness=1 mm bend_radius=1.5 mm k_factor=0.42
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=80 mm h=60 mm
  }
  flange base from s.r
  edge_flange f1 edge=base.side(s.r.bottom) length=20 mm k_factor=0.3
  edge_flange f2 edge=base.side(s.r.top) length=20 mm angle=120 deg direction=down length_ref=inner_virtual_sharp
  edge_flange f3 edge=base.side(s.r.right) length=15 mm angle=45 deg length_ref=tangent
  flat_pattern fp fixed=base.face_a
""")
    emit("sm_edge_lengths", src, sh, fl,
         "f1 is 20 mm to its outer virtual sharp with K = 0.3; f2 bends 120 deg down, 20 mm to its "
         "inner virtual sharp (flat 20 - R tan 60 deg); f3 bends 45 deg, 15 mm from its tangent line.")


def edge_positions():
    """Edge flanges inside the outline, with rectangular, obround and tear reliefs."""
    t, R = 2.0, 2.0
    sh = Sheet(t, R, 0.4, relief_w=2.0, relief_d=1.5)
    b = rect_base(sh, 120, 80)
    sh.edge_flange("f2", b, "base.side(s.r.top)", 20, position="material_outside")
    sh.edge_flange("f1", b, "base.side(s.r.bottom)", 20, position="material_inside", trim_start=20,
                   trim_end=20)
    sh.edge_flange("f3", b, "base.side(s.r.right)", 15, position="material_inside", trim_start=10,
                   trim_end=10, relief="obround", relief_w=4, relief_d=3)
    sh.edge_flange("f4", b, "base.side(s.r.left)", 15, position="material_outside", trim_start=15,
                   trim_end=15, relief="tear")
    fl = sh.flat(b, "b")
    ba = PI / 2 * (R + 0.4 * t)
    # across f1 and f2: the base loses R + t at f1 and R at f2; each flange adds BA and its flat
    c1, lf = R + t, 20 - (R + t)
    close(fl["size_mm"][1], 80 - R - c1 + 2 * ba + 2 * lf, 1e-9, "flat across f1, f2")
    src = part("sm_edge_positions", "Edge flanges set into the outline with bend reliefs", """\
  sheet_metal thickness=2 mm bend_radius=2 mm k_factor=0.4 relief_w=2 mm relief_d=1.5 mm
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=120 mm h=80 mm
  }
  flange base from s.r
  edge_flange f2 edge=base.side(s.r.top) length=20 mm position=material_outside
  edge_flange f1 edge=base.side(s.r.bottom) length=20 mm position=material_inside trim_start=20 mm trim_end=20 mm
  edge_flange f3 edge=base.side(s.r.right) length=15 mm position=material_inside trim_start=10 mm trim_end=10 mm relief=obround relief_w=4 mm relief_d=3 mm
  edge_flange f4 edge=base.side(s.r.left) length=15 mm position=material_outside trim_start=15 mm trim_end=15 mm relief=tear
  flat_pattern fp fixed=base.face_b
""")
    emit("sm_edge_positions", src, sh, fl,
         "material_inside sets the flange's outer face on the old edge (the base loses R + t), "
         "material_outside its inner face (the base loses R); trimmed spans get rectangular, obround "
         "and tear reliefs, an untrimmed one shortens the sides beside it.")


def box_flanges(sh, b, length, prefix="f"):
    for i, side in enumerate(("bottom", "right", "top", "left"), 1):
        sh.edge_flange(f"{prefix}{i}", b, f"base.side(s.r.{side})", length)


def enclosure():
    """A box: four edge flanges, corner reliefs at the corners and a closed hem."""
    t, R = 1.0, 1.0
    sh = Sheet(t, R, 0.45, corner_relief_size=3.0)
    b = rect_base(sh, 100, 70)
    box_flanges(sh, b, 25)
    sh.corner("c1", "f1", "f2", "square")
    sh.corner("c2", "f2", "f3", "square", size=4.0)
    sh.corner("c3", "f3", "f4", "circular")
    sh.corner("c4", "f4", "f1", "circular", size=2.5)
    sh.hem("h1", sh.features["f1"]["child"], "f1.tip", "closed", length=6)
    fl = sh.flat(b, "a")
    ba = PI / 2 * (R + 0.45 * t)
    lf = 25 - (R + t)
    close(fl["size_mm"][0], 100 + 2 * (ba + lf), what="box flat x")
    bah = PI * (0.45 * t)
    close(fl["size_mm"][1], 70 + 2 * (ba + lf) + bah + (6 - t), what="box flat y")
    src = part("sm_enclosure", "Enclosure: four flanges, corner reliefs and a hem", """\
  sheet_metal thickness=1 mm bend_radius=1 mm k_factor=0.45 corner_relief_size=3 mm
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=100 mm h=70 mm
  }
  flange base from s.r
  edge_flange f1 edge=base.side(s.r.bottom) length=25 mm
  edge_flange f2 edge=base.side(s.r.right) length=25 mm
  edge_flange f3 edge=base.side(s.r.top) length=25 mm
  edge_flange f4 edge=base.side(s.r.left) length=25 mm
  corner c1 flanges=[f1, f2] type=square
  corner c2 flanges=[f2, f3] type=square size=4 mm
  corner c3 flanges=[f3, f4] type=circular
  corner c4 flanges=[f4, f1] type=circular size=2.5 mm
  hem h1 edge=f1.tip type=closed length=6 mm
  flat_pattern fp fixed=base.face_a
""")
    emit("sm_enclosure", src, sh, fl,
         "A tray of four 25 mm flanges: square and circular corner reliefs shorten the flanges at "
         "each corner and notch the base; a closed hem (R = 0, BA = pi K t) folds f1's tip back.",
         touching=(100 - 3 - 2.5) * (6 - t))


def corners():
    """Closed corners: overlap, underlap and butt."""
    t, R = 1.2, 1.0
    sh = Sheet(t, R, 0.4)
    b = rect_base(sh, 80, 60)
    box_flanges(sh, b, 20)
    sh.corner("c1", "f1", "f2", "overlap", gap=0.5)
    sh.corner("c2", "f2", "f3", "underlap", gap=0.5)
    sh.corner("c3", "f3", "f4", "butt", gap=0.3)
    fl = sh.flat(b, "b")
    src = part("sm_corners", "Closed corners: overlap, underlap, butt", """\
  sheet_metal thickness=1.2 mm bend_radius=1 mm k_factor=0.4
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=80 mm h=60 mm
  }
  flange base from s.r
  edge_flange f1 edge=base.side(s.r.bottom) length=20 mm
  edge_flange f2 edge=base.side(s.r.right) length=20 mm
  edge_flange f3 edge=base.side(s.r.top) length=20 mm
  edge_flange f4 edge=base.side(s.r.left) length=20 mm
  corner c1 flanges=[f1, f2] type=overlap gap=0.5 mm
  corner c2 flanges=[f2, f3] type=underlap gap=0.5 mm
  corner c3 flanges=[f3, f4] type=butt gap=0.3 mm
  flat_pattern fp fixed=base.face_b
""")
    # hand check: f1 reaches f2's outer face, R + t past the corner
    w1 = sh.features["f1"]["child"].loops[0]
    xs = [s_[1][0] for s_ in w1]
    close(max(xs), 80 + R + t, what="overlap reach")
    emit("sm_corners", src, sh, fl,
         "Four 90 deg flanges whose walls are extended across three corners: overlap (the first "
         "wall reaches the second's outer face), underlap (the reverse) and butt (both stop short "
         "of the other's inner face by the gap); the fourth corner stays open.")


def hems():
    """The four hems."""
    t, R = 1.0, 1.0
    sh = Sheet(t, R, 0.4)
    b = rect_base(sh, 100, 60)
    sh.edge_flange("f1", b, "base.side(s.r.right)", 20)
    sh.edge_flange("f2", b, "base.side(s.r.left)", 20)
    sh.hem("h1", b, "base.side(s.r.bottom)", "closed", length=8)
    sh.hem("h2", b, "base.side(s.r.top)", "open", length=10, gap=1.0)
    sh.hem("h3", sh.features["f1"]["child"], "f1.tip", "teardrop", length=3, radius=1.5, angle=220 * DEG)
    sh.hem("h4", sh.features["f2"]["child"], "f2.tip", "rolled", radius=3.0, angle=270 * DEG, up=False)
    fl = sh.flat(b, "b")
    ba1 = PI * 0.4 * t
    ba2 = PI * (0.5 + 0.4 * t)
    close(fl["size_mm"][1], 60 + ba1 + (8 - t) + ba2 + (10 - 0.5 - t), what="hems flat y")
    src = part("sm_hems", "Closed, open, teardrop and rolled hems", """\
  sheet_metal thickness=1 mm bend_radius=1 mm k_factor=0.4
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm
  }
  flange base from s.r
  edge_flange f1 edge=base.side(s.r.right) length=20 mm
  edge_flange f2 edge=base.side(s.r.left) length=20 mm
  hem h1 edge=base.side(s.r.bottom) type=closed length=8 mm
  hem h2 edge=base.side(s.r.top) type=open length=10 mm gap=1 mm
  hem h3 edge=f1.tip type=teardrop length=3 mm radius=1.5 mm angle=220 deg
  hem h4 edge=f2.tip type=rolled radius=3 mm angle=270 deg direction=down
  flat_pattern fp fixed=base.face_b
""")
    emit("sm_hems", src, sh, fl,
         "A closed hem (R = 0, return 8 - t), an open hem (R = gap / 2), a teardrop (220 deg, "
         "return 3 mm from its tangent line) and a rolled edge (270 deg, no return).", touching=100 * (8 - t) - 60 * t)


def sketched_bend():
    """A bend along a sketched line, with a hole on each side."""
    t, R, K = 1.5, 2.0, 0.4
    sh = Sheet(t, R, K)
    b = rect_base(sh, 100, 60)
    sh.add_hole(b, smlib.circle((25, 30), 5, "h1.wall"))
    sh.add_hole(b, smlib.circle((75, 30), 5, "h2.wall"))
    sh.sketched_bend("b1", b, P(50, 0), P(0, 1), P(1, 0), 60 * DEG, up=False)
    fl = sh.flat(b, "b")
    ba = PI / 3 * (R + K * t)
    close(fl["bends"][0]["allowance_mm"], ba, what="sketched BA")
    close(fl["size_mm"][0], 100, what="sketched flat")
    src = part("sm_sketched_bend", "A bend along a sketched line", """\
  sheet_metal thickness=1.5 mm bend_radius=2 mm k_factor=0.4
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm
  }
  flange base from s.r
  hole h1 on=base.face_b at=(25 mm, 30 mm) d=10 mm
  hole h2 on=base.face_b at=(75 mm, 30 mm) d=10 mm
  sketch k on base.face_b {
    line fold start=(50 mm, 0 mm) end=(50 mm, 60 mm)
  }
  bend b1 line=k.fold angle=60 deg direction=down
  flat_pattern fp fixed=base.face_b
""")
    emit("sm_sketched_bend", src, sh, fl,
         "A 60 deg bend down along x = 50: the line is the middle of the bend zone, so the flat is "
         "the 100 mm blank; the side right of the line moves, and its hole with it.")


def jog():
    t, R, K = 1.0, 1.0, 0.5
    sh = Sheet(t, R, K)
    b = rect_base(sh, 120, 50)
    sh.jog("j1", b, P(40, 0), P(0, 1), P(1, 0), 8.0, position="outside")
    fl = sh.flat(b, "a")
    ba = PI / 2 * (R + K * t)
    d = 8.0 - t
    lw = d - 2 * R - t
    close(sum(e["allowance_mm"] for e in fl["bends"]), 2 * ba, what="jog BA")
    close(fl["size_mm"][0], 120, what="jog flat")
    close(lw, 4.0, what="web")
    src = part("sm_jog", "A jog of 8 mm overall", """\
  sheet_metal thickness=1 mm bend_radius=1 mm
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=120 mm h=50 mm
  }
  flange base from s.r
  sketch k on base.face_b {
    line l start=(40 mm, 0 mm) end=(40 mm, 50 mm)
  }
  jog j1 line=k.l offset=8 mm position=outside
  flat_pattern fp fixed=base.face_a
""")
    emit("sm_jog", src, sh, fl,
         "Two opposite 90 deg bends raise the part right of x = 40 so that the outer faces are 8 mm "
         "apart: the web between the bends is 8 - t - 2 R - t = 4 mm (K = 0.5 by default).")


def miter():
    t, R = 1.0, 1.0
    sh = Sheet(t, R, 0.45)
    b = rect_base(sh, 100, 60)
    sh.miter("m1", b, ["base.side(s.r.bottom)", "base.side(s.r.right)", "base.side(s.r.top)"], 20,
             gap=1.0)
    fl = sh.flat(b, "a")
    src = part("sm_miter", "A miter flange around three sides", """\
  sheet_metal thickness=1 mm bend_radius=1 mm k_factor=0.45
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm
  }
  flange base from s.r
  miter_flange m1 edges=[base.side(s.r.bottom), base.side(s.r.right), base.side(s.r.top)] length=20 mm gap=1 mm
  flat_pattern fp fixed=base.face_a
""")
    emit("sm_miter", src, sh, fl,
         "Three 90 deg walls along a chain of sides: the bends end square at the corners and the "
         "walls meet on the planes that halve the corners, 0.5 mm back from each (gap 1 mm).")


DIMPLE = """\
pardl 0.2

part dimple "Forming tool: a round boss with a hole" {
  sketch s on plane.XY {
    circle c center=(0 mm, 0 mm) r=6 mm
  }
  extrude boss from s.c distance=3 mm new_body=form
  sketch u on plane.XY {
    circle c center=(0 mm, 0 mm) r=2 mm
  }
  extrude bore from u.c distance=6 mm new_body=cut symmetric
}
"""


def form():
    t, R = 1.0, 1.0
    sh = Sheet(t, R, 0.5)
    b = rect_base(sh, 100, 60)
    o, x, y, nrm = face_frame(sh, b, "b")
    extra_v = 0.0
    code = []
    sh.bosses = []
    for nm, at, ang in (("d1", (30, 30), 0.0), ("d2", (70, 30), 30 * DEG)):
        c = o + x * at[0] + y * at[1]
        # boss: r 6 from the face up 3; cut: r 2 from 3 below to 3 above the face
        extra_v += PI * 36 * 3 - PI * 4 * 3 - PI * 4 * t
        sh.extra_box += [c + nrm * 3 + x * 6, c - x * 6, c + y * 6, c - y * 6]
        sh.bosses.append((np.array(c, float), np.array(nrm, float)))
        sh.forms.append((nm, "dimple.pdlprt", b, smlib.to_blank(b, c), ang))
        code.append(f"parts.append(Pos({c[0]}, {c[1]}, {c[2]}) * Cylinder(6, 3, align=(Align.CENTER, Align.CENTER, Align.MIN)))")
        code.append(f"cuts.append(Pos({c[0]}, {c[1]}, {c[2]}) * Cylinder(2, 6, align=(Align.CENTER, Align.CENTER, Align.CENTER)))")
    sh.extra = extra_v
    fl = sh.flat(b, "b")
    ref_extra = "cuts = []\n" + "\n".join(code)
    src = part("sm_form", "Two dimples from a forming tool", """\
  sheet_metal thickness=1 mm bend_radius=1 mm
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm
  }
  flange base from s.r
  form d1 tool="dimple.pdlprt" on=base.face_b at=(30 mm, 30 mm)
  form d2 tool="dimple.pdlprt" on=base.face_b at=(70 mm, 30 mm) angle=30 deg
  flat_pattern fp fixed=base.face_b
""")
    emit_form(src, sh, fl, ref_extra)


def emit_form(src, sh, fl, ref_extra):
    # the forming tools' cuts are subtracted after the union
    name = "sm_form"
    vol = sh.volume()
    lo, hi = sh.box()
    code = ref_code(sh, ref_extra).replace(
        "shape = shape.clean()\n",
        "for _c in cuts:\n    shape = shape.cut(_c)\nshape = shape.clean()\n")
    got = run_reference(code)
    if abs(got["volume_mm3"] - vol) > 1e-6 * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']}")
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], list(lo) + list(hi)):
        if abs(a - b) > 1e-5:
            sys.exit(f"{name}: box disagrees")
    expected = {
        "note": "A forming tool (a part with the bodies form and cut) placed twice on face_b: each "
                "adds a boss of r 6 mm and cuts a hole of r 2 mm. Formed shapes are not unfolded; the "
                "flat pattern has a marker per form.",
        "volume_mm3": vol, "area_mm2": got["area_mm2"], "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [float(x) for x in lo], "bbox_max_mm": [float(x) for x in hi],
        "topology": {"solids": 1},
        "flat_pattern": clean(fl),
    }
    # each form: a boss of radius 6 and height 3 on the face, less a hole of radius 2 through both
    m = measure(sh)
    for c, nrm in sh.bosses:
        m += P3.Measure(108 * PI, -4 * PI, 108 * PI * (c + 1.5 * nrm))
        m = m.less(P3.Measure(12 * PI + 4 * PI * sh.t, 0, (12 * PI + 4 * PI * sh.t) * (c + (3 - sh.t) / 2 * nrm)))
        # the disk under the boss, its side, the hole in its top and in the far face, the hole's side
        m.area += -36 * PI + 36 * PI + 36 * PI - 4 * PI + 4 * PI * (3 + sh.t)
    assert abs(m.volume - vol) < 1e-9 * vol, (name, m.volume, vol)
    settle(name, expected, None, m.area, m.centre)
    write_case(name, src, expected, code, {"parts/dimple.pdlprt": DIMPLE})


def holes():
    t, R = 1.5, 1.5
    sh = Sheet(t, R, 0.44)
    b = rect_base(sh, 100, 60)
    for x in (20, 30, 40):
        for y in (20, 40):
            sh.add_hole(b, smlib.circle((x, y), 3, "h"))
    sh.add_hole(b, poly([(60, 20), (80, 20), (80, 40), (60, 40)], ["c1.side"] * 4))
    w = sh.edge_flange("f1", b, "base.side(s.r.bottom)", 25)
    c = on_face(sh, w, "b", (0, 0))
    del c
    # a hole in the wall, at its middle: blank point of the wall's face_b centre
    o, x, y, nrm = face_frame(sh, w, "b")
    lp = w.loops[0]
    cen = np.mean([s_[1] for s_ in lp], axis=0)
    wc = app(w.G, [cen[0], cen[1], t])
    at = (float(np.dot(wc - o, x)), float(np.dot(wc - o, y)))
    sh.add_hole(w, smlib.circle(cen, 4, "h3"))
    fl = sh.flat(b, "b")
    close(fl["holes"], 8, what="holes")
    src = part("sm_holes", "Holes, a cut and a pattern in a sheet", f"""\
  sheet_metal thickness=1.5 mm bend_radius=1.5 mm k_factor=0.44
  sketch s on plane.XY {{
    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm
  }}
  flange base from s.r
  hole h on=base.face_b at=[(20 mm, 20 mm), (20 mm, 40 mm)] d=6 mm
  linear_pattern p of=h dir=+X count=3 spacing=10 mm
  sketch k on base.face_b {{
    rect r corner=(60 mm, 20 mm) w=20 mm h=20 mm
  }}
  extrude c1 from k.r op=subtract through_all
  edge_flange f1 edge=base.side(s.r.bottom) length=25 mm
  hole h3 on=f1.face_b at=({at[0]:.10g} mm, {at[1]:.10g} mm) d=8 mm
  flat_pattern fp fixed=base.face_b
""")
    emit("sm_holes", src, sh, fl,
         "Through holes (a pattern of two by three), a square cut and a hole in a flange's wall: "
         "each goes through its own flat region and is an inner loop of the flat pattern.")


def orient():
    t, R = 1.0, 1.0
    for name, kw, note in (
            ("sm_orient_min", dict(orient="min_area", grain="x"), "orient=min_area"),
            ("sm_orient_edge", dict(x_along=True, grain="y"), "x_along=")):
        sh = Sheet(t, R, 0.4)
        a = 30 * DEG
        c, s_ = math.cos(a), math.sin(a)
        pts = [(0, 0), (80 * c, 80 * s_), (80 * c - 50 * s_, 80 * s_ + 50 * c), (-50 * s_, 50 * c)]
        names = [f"base.side(s.p.e{i})" for i in range(4)]
        b = sh.base("base", [poly(pts, names)])
        sh.edge_flange("f1", b, "base.side(s.p.e0)", 20)
        if kw.get("x_along"):
            fl = sh.flat(b, "b", x_along=(b, 1), grain=kw["grain"])
            arg = "x_along=base.side(s.p.e1) grain=y"
            close(fl["size_mm"][0], 50 + PI / 2 * (R + 0.4 * t) + 20 - (R + t), what="x_along")
        else:
            fl = sh.flat(b, "b", orient="min_area", grain=kw["grain"])
            arg = "orient=min_area grain=x"
            close(fl["size_mm"][0] * fl["size_mm"][1], 80 * (50 + PI / 2 * (R + 0.4 * t) + 20 - (R + t)),
                  1e-6, "min area")
        src = part(name, f"Flat pattern orientation: {note}", f"""\
  sheet_metal thickness=1 mm bend_radius=1 mm k_factor=0.4
  sketch s on plane.XY {{
    line e0 start=(0 mm, 0 mm) end=(80 mm * cos(30 deg), 80 mm * sin(30 deg))
    line e1 start=(80 mm * cos(30 deg), 80 mm * sin(30 deg)) end=(80 mm * cos(30 deg) - 50 mm * sin(30 deg), 80 mm * sin(30 deg) + 50 mm * cos(30 deg))
    line e2 start=(80 mm * cos(30 deg) - 50 mm * sin(30 deg), 80 mm * sin(30 deg) + 50 mm * cos(30 deg)) end=(-50 mm * sin(30 deg), 50 mm * cos(30 deg))
    line e3 start=(-50 mm * sin(30 deg), 50 mm * cos(30 deg)) end=(0 mm, 0 mm)
  }}
  flange base from s
  edge_flange f1 edge=base.side(s.e0) length=20 mm
  flat_pattern fp fixed=base.face_b {arg}
""".replace("s.p.e", "s.e"))
        # the names in the model follow the source
        emit(name, src, sh, fl,
             f"A rectangle turned 30 deg with one flange; {note} turns the flat pattern so that "
             "it is aligned with the axes, and the bends report their angle to the grain.")


def flip():
    t, R = 2.0, 3.0
    sh = Sheet(t, R, 0.38)
    G = frame(np.zeros(3), [1, 0, 0], [0, -1, 0])
    pts = [(0, 0), (70, 0), (70, -40), (0, -40)]
    b = sh.base("base", [poly(pts, ["base.side(s.r.bottom)", "base.side(s.r.right)",
                                    "base.side(s.r.top)", "base.side(s.r.left)"])], G)
    sh.edge_flange("f1", b, "base.side(s.r.right)", 30, up=False)
    fl = sh.flat(b, "b")
    close(fl["size_mm"][0], 70 + PI / 2 * (R + 0.38 * t) + 30 - (R + t), what="flip")
    src = part("sm_flip", "A base flange thickened below its sketch, with a flange down", """\
  sheet_metal thickness=2 mm bend_radius=3 mm k_factor=0.38
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=70 mm h=40 mm
  }
  flange base from s.r flip
  edge_flange f1 edge=base.side(s.r.right) length=30 mm direction=down
  flat_pattern fp fixed=base.face_b
""")
    emit("sm_flip", src, sh, fl,
         "With flip the sheet lies below the sketch plane (face_a on the plane, face_b at z = -2); "
         "a flange down bends toward face_a's side, which is now +Z.")

RECT = """\
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm
  }
  flange base from s.r
"""

L_SHAPE = """\
  sketch s on plane.XY {
    line a start=(0 mm, 0 mm) end=(100 mm, 0 mm)
    line b start=(100 mm, 0 mm) end=(100 mm, 50 mm)
    line c start=(100 mm, 50 mm) end=(50 mm, 50 mm)
    line d start=(50 mm, 50 mm) end=(50 mm, 100 mm)
    line e start=(50 mm, 100 mm) end=(0 mm, 100 mm)
    line f start=(0 mm, 100 mm) end=(0 mm, 0 mm)
  }
  flange base from s
"""


def l_shape(sh):
    pts = [(0, 0), (100, 0), (100, 50), (50, 50), (50, 100), (0, 100)]
    return sh.base("base", [poly(pts, [f"base.side(s.{c})" for c in "abcdef"])])


def invalid_cases():
    SM = "  sheet_metal thickness=1 mm bend_radius=1 mm\n"
    invalid("sm_err_feature", part("sm_err_feature", "A fillet in a sheet-metal part", SM + RECT + """\
  fillet r1 edges=[base.side(s.r.right)] r=2 mm
"""), [("E8001", "fillet r1")], "A sheet-metal part takes only the statements of spec/sheet-metal.md, "
         "holes, cuts and their patterns; a fillet is E8001.")
    invalid("sm_err_no_sheet", part("sm_err_no_sheet", "A flange in a part without sheet_metal", RECT),
            [("E8001", "flange base")], "flange needs a sheet_metal statement before it.")
    invalid("sm_err_twice", part("sm_err_twice", "Two sheet_metal statements", SM + SM.replace("1 mm", "2 mm")
                                 + RECT),
            [("E2303", "thickness=2 mm")], "sheet_metal may appear once.")
    invalid("sm_err_reserved", part("sm_err_reserved", "sheet_metal under a 0.1 header",
                                    SM + RECT).replace("pardl 0.2", "pardl 0.1"),
            [("E0001", "sheet_metal thickness"), ("E0001", "flange base")],
            "Under a pardl 0.1 header sheet_metal and flange stay reserved words (E0001).")
    invalid("sm_err_edge", part("sm_err_edge", "An edge flange on a face that is not a side", SM + RECT + """\
  edge_flange f1 edge=base.face_b length=20 mm
"""), [("E8002", "edge_flange f1")], "edge= must name a straight side of a flat region; face_b is "
       "the sheet's face.")
    # two flanges up at the inside corner of an L: their bends overlap
    sh = Sheet(1.0, 1.0)
    b = l_shape(sh)
    v0 = sh.volume()
    sh.edge_flange("f1", b, "base.side(s.c)", 20)
    v1 = sh.volume()
    sh.edge_flange("f2", b, "base.side(s.d)", 20)
    got = run_reference(ref_code(sh))
    if not got["volume_mm3"] < sh.volume() - 1e-3:
        sys.exit("sm_err_overlap: the flanges do not overlap")
    del v0, v1
    invalid("sm_err_overlap", part("sm_err_overlap", "Two flanges up at an inside corner", SM + L_SHAPE + """\
  edge_flange f1 edge=base.side(s.c) length=20 mm
  edge_flange f2 edge=base.side(s.d) length=20 mm
"""), [("E8003", "edge_flange f2")], "At the inside corner of the L both bends start on the corner "
       f"and run into each other: the union is {sh.volume() - got['volume_mm3']:.4f} mm^3 short of "
       "the pieces' sum.")
    invalid("sm_err_short", part("sm_err_short", "A flange shorter than its setback", SM + RECT + """\
  edge_flange f1 edge=base.side(s.r.top) length=1.5 mm
"""), [("E8004", "edge_flange f1")], "To the outer virtual sharp a 90 deg flange needs more than "
       "R + t = 2 mm.")
    invalid("sm_err_line", part("sm_err_line", "A bend line across a corner", SM + RECT + """\
  sketch k on base.face_b {
    line l start=(0 mm, 0 mm) end=(100 mm, 60 mm)
  }
  bend b1 line=k.l angle=90 deg
"""), [("E8005", "bend b1")], "The region's outline crosses the bend zone in sides that are not "
       "normal to the line.")
    invalid("sm_err_relief", part("sm_err_relief", "A relief past the end of its edge", SM + RECT + """\
  edge_flange f1 edge=base.side(s.r.top) length=20 mm position=material_inside trim_start=0.5 mm
"""), [("E8006", "edge_flange f1")], "The relief beside the span is relief_w = t = 1 mm wide and "
       "would start 0.5 mm before the edge does.")
    invalid("sm_err_table", part("sm_err_table", "An angle the bend table does not cover", """\
  sheet_metal thickness=1.5 mm bend_radius=2 mm bend_table="../tables/bends.toml"
""" + RECT + """\
  edge_flange f1 edge=base.side(s.r.top) length=20 mm angle=150 deg
"""), [("E8007", "edge_flange f1")], "The table's row for t = 1.5 mm, R = 2 mm ends at 120 deg.",
            files={"tables/bends.toml": TABLE})
    invalid("sm_err_hole", part("sm_err_hole", "A hole across the edge of the sheet", SM + RECT + """\
  hole h on=base.face_b at=(50 mm, 58 mm) d=6 mm
"""), [("E8008", "hole h")], "The hole reaches past the side y = 60: it does not lie inside one "
       "flat region.")
    invalid("sm_err_corner", part("sm_err_corner", "A corner of flanges on opposite sides", SM + RECT + """\
  edge_flange f1 edge=base.side(s.r.bottom) length=20 mm
  edge_flange f2 edge=base.side(s.r.top) length=20 mm
  corner c1 flanges=[f1, f2] type=overlap
"""), [("E8009", "corner c1")], "The flanges' edges share no vertex.")
    # one flange up, one down, at the inside corner of an L, both trimmed: they pass each other in
    # the part but their walls overlap in the flat pattern
    sh = Sheet(1.0, 1.0)
    b = l_shape(sh)
    sh.edge_flange("f1", b, "base.side(s.c)", 40, trim_end=10)
    sh.edge_flange("f2", b, "base.side(s.d)", 40, up=False, trim_start=10)
    got = run_reference(ref_code(sh))
    if abs(got["volume_mm3"] - sh.volume()) > 1e-6 * sh.volume():
        sys.exit("sm_err_flat: the part itself overlaps")
    try:
        sh.flat(b, "b")
        sys.exit("sm_err_flat: the flat pattern does not overlap")
    except ValueError:
        pass
    invalid("sm_err_flat", part("sm_err_flat", "A flat pattern that overlaps itself", SM + L_SHAPE + """\
  edge_flange f1 edge=base.side(s.c) length=40 mm trim_end=10 mm
  edge_flange f2 edge=base.side(s.d) length=40 mm direction=down trim_start=10 mm
  flat_pattern fp fixed=base.face_b
"""), [("E8010", "flat_pattern fp")], "At the inside corner of the L one wall goes up and one down, "
       "so the part is valid, but unfolded both walls lie in the corner's square.")
    invalid("sm_err_form", part("sm_err_form", "A forming tool without a form body", SM + RECT + """\
  form d1 tool="notool.pdlprt" on=base.face_b at=(50 mm, 30 mm)
"""), [("E8011", "form d1")], "The tool part has only the body main.", files={"parts/notool.pdlprt": """\
pardl 0.2

part notool "Not a forming tool" {
  sketch s on plane.XY {
    circle c center=(0 mm, 0 mm) r=5 mm
  }
  extrude boss from s.c distance=2 mm
}
"""})


def main():
    for name in sorted(os.listdir(ROOT)):
        if name.startswith("sm_"):
            shutil.rmtree(os.path.join(ROOT, name))
    bracket_l()
    channel()
    z_table()
    u_deduction()
    edge_lengths()
    edge_positions()
    enclosure()
    corners()
    hems()
    sketched_bend()
    jog()
    miter()
    form()
    holes()
    orient()
    flip()
    invalid_cases()


if __name__ == "__main__":
    main()
