#!/usr/bin/env python3
"""Corpus cases for surfaces, blends and continuity fillets (spec/surfaces.md): srf_* cases.

The expected values are computed from the chapter's formulas (corpus/tools/surflib.py), without a CAD
kernel: areas and centroids of formula surfaces by Gauss-Legendre quadrature of |S_u x S_v| (checked to
agree between two orders to 1e-11), boxes by sampling the surface and refining each extreme,
volumes and areas of analytic results (an offset cylinder, a frustum, a ring, a drafted block, the
rounds' cross-sections) in closed form or by quadrature of the cross-section. A build123d model of each
part checks them: it fits the same formulas with the kernel's surface approximation, or builds the
analytic shapes directly, and measures the bodies with the kernel's own integration. Continuity
measures of blends and continuity fillets are 0 for the exact constructions. Invalid cases give the
code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_surfaces.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PY, REF_HEAD, ROOT, write  # noqa: E402
import surflib as SL  # noqa: E402

PI = math.pi
DEG = PI / 180
SURFLIB = open(os.path.join(os.path.dirname(__file__), "surflib.py")).read()

# --- the reference model's helpers: fit a formula, measure bodies -------------------------------------

FIT = ("import math\nimport types\n_SRC = " + repr(SURFLIB) + "\nSL = types.ModuleType('surflib')\nexec(_SRC, SL.__dict__)\nnp = SL.np\n") + '''

from OCP.OCP.collections import Array2_gp_Pnt
from OCP.Approx import Approx_ParametrizationType
from OCP.gp import gp_Pnt
from OCP.GeomAPI import GeomAPI_PointsToBSplineSurface
from OCP.GeomAbs import GeomAbs_C2
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing


def fit(S, n=61):
    """The kernel's B-spline approximation of a formula surface, through an n x n grid."""
    arr = Array2_gp_Pnt(1, n, 1, n)
    for i in range(n):
        for j in range(n):
            p = S(i / (n - 1), j / (n - 1))
            arr.SetValue(i + 1, j + 1, gp_Pnt(float(p[0]), float(p[1]), float(p[2])))
    srf = GeomAPI_PointsToBSplineSurface(arr, Approx_ParametrizationType.Approx_IsoParametric, 3, 8,
                                         GeomAbs_C2, 1e-8).Surface()
    return Face(BRepBuilderAPI_MakeFace(srf, 1e-7).Face())


def sew(*faces):
    """Faces sewn along their common edges into one shell."""
    s = BRepBuilderAPI_Sewing(1e-6)
    for f in faces:
        s.Add(f.wrapped)
    s.Perform()
    return Shell(s.SewedShape())

'''

TAIL = '''
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRep import BRep_Tool


def box(s):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(s.wrapped, b, False, False)
    p, q = b.CornerMin(), b.CornerMax()
    return [p.X(), p.Y(), p.Z()], [q.X(), q.Y(), q.Z()]


def free_edges(s):
    """Edges bounding one face only, a face's seam excluded."""
    count = {}
    for f in s.faces():
        for e in f.edges():
            if BRep_Tool.IsClosed_s(e.wrapped, f.wrapped):
                continue
            count[e] = count.get(e, 0) + 1
    return sum(1 for n in count.values() if n == 1)


def measure(s, kind):
    v, a = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(s.wrapped, v, 1e-12, False)
    BRepGProp.SurfaceProperties_s(s.wrapped, a, 1e-12)
    lo, hi = box(s)
    if kind == "sheet":
        c = a.CentreOfMass()
        return {"kind": "sheet", "area_mm2": a.Mass(), "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
                "bbox_min_mm": lo, "bbox_max_mm": hi,
                "topology": {"faces": len(s.faces()), "free_edges": free_edges(s)},
                "_a": a.Mass(), "_v": 0.0, "_vc": [0, 0, 0], "_ac": [c.X(), c.Y(), c.Z()]}
    c, ac = v.CentreOfMass(), a.CentreOfMass()
    return {"volume_mm3": v.Mass(), "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
            "bbox_min_mm": lo, "bbox_max_mm": hi, "topology": {"solids": len(s.solids())},
            "_a": a.Mass(), "_v": v.Mass(), "_vc": [c.X(), c.Y(), c.Z()], "_ac": [ac.X(), ac.Y(), ac.Z()]}


ms = {n: measure(s, k) for n, (s, k) in bodies.items()}
vol = sum(m["_v"] for m in ms.values())
area = sum(m["_a"] for m in ms.values())
if vol > 0:
    com = [sum(m["_v"] * m["_vc"][i] for m in ms.values()) / vol for i in range(3)]
else:
    com = [sum(m["_a"] * m["_ac"][i] for m in ms.values()) / area for i in range(3)]
out = {
    "volume_mm3": vol, "area_mm2": area, "center_of_mass_mm": com,
    "bbox_min_mm": [min(m["bbox_min_mm"][i] for m in ms.values()) for i in range(3)],
    "bbox_max_mm": [max(m["bbox_max_mm"][i] for m in ms.values()) for i in range(3)],
    "topology": {"solids": sum(m["topology"].get("solids", 0) for m in ms.values())},
    "bodies": {n: {k: v for k, v in m.items() if not k.startswith("_")} for n, m in ms.items()},
}
print(json.dumps(out))
'''


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + FIT + code + "\n" + TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


# --- quadrature and boxes of formula surfaces ---------------------------------------------------------

def partials(S, u, v, h=1e-4):
    def du(x):
        return S(x, v)

    def dv(y):
        return S(u, y)
    return SL.deriv(du, u, h), SL.deriv(dv, v, h)


def integrate(S, n):
    x, w = np.polynomial.legendre.leggauss(n)
    x, w = (x + 1) / 2, w / 2
    area, mom = 0.0, np.zeros(3)
    for i, (u, wu) in enumerate(zip(x, w)):
        for v, wv in zip(x, w):
            su, sv = partials(S, u, v)
            j = float(np.linalg.norm(np.cross(su, sv)))
            area += wu * wv * j
            mom += wu * wv * j * S(u, v)
    return area, mom / area


def sheet_props(S):
    """Area and centroid of a formula surface over [0, 1]^2, by Gauss-Legendre quadrature."""
    a1, c1 = integrate(S, 40)
    a2, c2 = integrate(S, 56)
    assert abs(a1 - a2) <= 1e-11 * a2, (a1, a2)
    assert np.linalg.norm(c1 - c2) <= 1e-9, (c1, c2)
    return a2, list(c2)


def sheet_box(S, n=101):
    """The box of a formula surface: the extremes of a grid, refined by successive finer grids."""
    lo, hi = [0.0] * 3, [0.0] * 3
    g = np.linspace(0, 1, n)
    P = np.array([[S(u, v) for v in g] for u in g])
    for k in range(3):
        for sign, out in ((-1, lo), (1, hi)):
            i, j = np.unravel_index(np.argmax(sign * P[:, :, k]), P.shape[:2])
            u, v, h = g[i], g[j], 1.0 / (n - 1)
            best = P[i, j, k]
            for _ in range(12):
                us = np.clip(np.linspace(u - h, u + h, 9), 0, 1)
                vs = np.clip(np.linspace(v - h, v + h, 9), 0, 1)
                for a in us:
                    for b in vs:
                        val = S(a, b)[k]
                        if sign * val > sign * best:
                            best, u, v = val, a, b
                h /= 4
            out[k] = float(best)
    return lo, hi


# --- writing cases -----------------------------------------------------------------------------------

def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    return d


def bundle(d, name):
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')


def sheet(area, com, lo, hi, faces=1, free=4):
    return {"kind": "sheet", "area_mm2": area, "center_of_mass_mm": list(com), "bbox_min_mm": list(lo),
            "bbox_max_mm": list(hi), "topology": {"faces": faces, "free_edges": free}}


def solid(volume, com, lo, hi):
    return {"volume_mm3": volume, "center_of_mass_mm": list(com), "bbox_min_mm": list(lo),
            "bbox_max_mm": list(hi), "topology": {"solids": 1}}


def close(a, b, tol):
    return abs(a - b) <= tol


def valid(name, title, body, note, bodies, ref, extra=None, area=None):
    """`bodies`: name -> the dict of sheet() or solid(), from the formulas, in body order. A solid's
    area is not given per body; `area` is that of all the solids, and the part's is it plus the sheets'."""
    got = run_reference(ref)
    if list(got["bodies"]) != list(bodies):
        sys.exit(f"{name}: bodies {list(got['bodies'])} vs {list(bodies)}")
    for n, e in bodies.items():
        g = got["bodies"][n]
        key = "area_mm2" if e.get("kind") == "sheet" else "volume_mm3"
        if not close(g[key], e[key], 1e-7 * e[key]):
            sys.exit(f"{name}.{n}: {key} {e[key]} disagrees with build123d {g[key]}")
        for a, b in zip(g["center_of_mass_mm"] + g["bbox_min_mm"] + g["bbox_max_mm"],
                        e["center_of_mass_mm"] + e["bbox_min_mm"] + e["bbox_max_mm"]):
            if not close(a, b, 2e-6):
                sys.exit(f"{name}.{n}: centre or box disagrees with build123d:\n{g}\n{e}")
        if g["topology"] != e["topology"]:
            sys.exit(f"{name}.{n}: topology {g['topology']} vs {e['topology']}")
    sol = {n: e for n, e in bodies.items() if e.get("kind") != "sheet"}
    vol = sum(e["volume_mm3"] for e in sol.values())
    sheet_area = sum(e["area_mm2"] for e in bodies.values() if e.get("kind") == "sheet")
    if vol > 0:
        com = [sum(e["volume_mm3"] * e["center_of_mass_mm"][i] for e in sol.values()) / vol for i in range(3)]
    else:
        com = [sum(e["area_mm2"] * e["center_of_mass_mm"][i] for e in bodies.values()) / sheet_area
               for i in range(3)]
    lo = [min(e["bbox_min_mm"][i] for e in bodies.values()) for i in range(3)]
    hi = [max(e["bbox_max_mm"][i] for e in bodies.values()) for i in range(3)]
    expected = {"note": note, "codes": [], "volume_mm3": vol}
    if sol:
        expected["area_mm2"] = float(area + sheet_area)
        # within T2 only: the reference model's integration of a face along a quartic curve, asked for a
        # precision of 1e-12, is 4e-6 off (the round of srf_g2_blend, 3e-7 of the block's area)
        if not close(got["area_mm2"], area + sheet_area, 1e-6 * (area + sheet_area)):
            sys.exit(f"{name}: area {area + sheet_area} disagrees with build123d {got['area_mm2']}")
    else:
        expected["area_mm2"] = sheet_area
        if not close(got["area_mm2"], sheet_area, 1e-7 * sheet_area):
            sys.exit(f"{name}: area {sheet_area} disagrees with build123d {got['area_mm2']}")
    expected.update({"center_of_mass_mm": com, "bbox_min_mm": lo, "bbox_max_mm": hi,
                     "topology": {"solids": len(sol)}, "bodies": bodies})
    if extra:
        expected.update(extra)
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + FIT + ref + "\n" + TAIL)
    print("wrote", name)


def invalid(name, title, body, code, at, note, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    expected = {"codes": [code], "lines": lines, "fails": True, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def zero_joins(*names, g="G2"):
    """The continuity measures of exact joins."""
    out = {}
    for n in names:
        out[n] = {"continuity": g, "gap_mm": 0.0, "angle_deg": 0.0}
        if g == "G2":
            out[n]["curvature_jump_per_mm"] = 0.0
    return out


X, Y, Z = np.eye(3)

# --- 1. the offset of a cylinder (exact) -------------------------------------------------------------

R, Hc, D = 20.0, 50.0, 3.0
valid(
    "srf_offset_cylinder", "The offset of a cylinder's side",
    "  sketch h on plane.XY {\n    circle c1 center=(0 mm, 0 mm) r=20 mm\n  }\n"
    "  extrude housing from h.c1 distance=50 mm\n"
    "  surface s1 offset of=[housing.side(h.c1)] distance=3 mm\n",
    "A cylinder of radius 20 mm and height 50 mm (body main) and the offset of its side by 3 mm along "
    "the outward normal (sheet s1): exactly a cylinder of radius 23 mm, area 2 pi 23 x 50, its two "
    "circles free edges s1.edge(housing.cap_start) and s1.edge(housing.cap_end).",
    {"main": solid(PI * R * R * Hc, [0, 0, Hc / 2], [-R, -R, 0], [R, R, Hc]),
     "s1": sheet(2 * PI * (R + D) * Hc, [0, 0, Hc / 2], [-R - D, -R - D, 0], [R + D, R + D, Hc], 1, 2)},
    "main = Cylinder(20, 50, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "s1 = Cylinder(23, 50, align=(Align.CENTER, Align.CENTER, Align.MIN)).faces().filter_by(GeomType.CYLINDER)[0]\n"
    "bodies = {'main': (main, 'solid'), 's1': (Shell([s1]), 'sheet')}\n",
    area=2 * PI * R * R + 2 * PI * R * Hc,
)

# --- 2. a ruled frustum ------------------------------------------------------------------------------

R1, R2, Hf = 30.0, 15.0, 60.0
slant = math.hypot(Hf, R1 - R2)
fr_area = PI * (R1 + R2) * slant
fr_z = Hf * (R1 + 2 * R2) / (3 * (R1 + R2))
lo_c = SL.circle([0, 0, 0], X, Y, R1)
hi_c = SL.circle([0, 0, Hf], X, Y, R2)
ruled = lambda u, v: (1 - v) * lo_c.p(u) + v * hi_c.p(u)  # noqa: E731
a, c = sheet_props(ruled)
assert close(a, fr_area, 1e-9 * fr_area) and close(c[2], fr_z, 1e-9), (a, fr_area, c, fr_z)
FRUSTUM = (
    "  plane top from=plane.XY offset=60 mm\n"
    "  sketch lo on plane.XY {\n    circle c center=(0 mm, 0 mm) r=30 mm\n  }\n"
    "  sketch hi on top {\n    circle c center=(0 mm, 0 mm) r=15 mm\n  }\n"
)
valid(
    "srf_ruled_frustum", "A ruled surface between two circles",
    FRUSTUM + "  surface s2 ruled from=[lo.c, hi.c]\n",
    "Two circles of radii 30 mm (z = 0) and 15 mm (z = 60) on one axis, both starting on +X: the ruled "
    "surface is the frustum's side, area pi (r1 + r2) s with s the slant height, its centroid at "
    "h (r1 + 2 r2) / (3 (r1 + r2)). The part has only the sheet: volume 0, centre of mass the centroid "
    "of the area.",
    {"s2": sheet(fr_area, [0, 0, fr_z], [-R1, -R1, 0], [R1, R1, Hf], 1, 2)},
    "f = Solid.make_cone(30, 15, 60)\n"
    "s2 = f.faces().filter_by(GeomType.CONE)[0]\n"
    "bodies = {'s2': (Shell([s2]), 'sheet')}\n",
)

# --- 3. a boundary patch over four arcs --------------------------------------------------------------

L = 80.0
c1 = SL.arc3([0, 0, 0], [40, 0, 15], [L, 0, 0])
c2 = SL.arc3([0, L, 0], [40, L, 15], [L, L, 0])
c3 = SL.arc3([0, 0, 0], [0, 40, 10], [0, L, 0])
c4 = SL.arc3([L, 0, 0], [L, 40, 10], [L, L, 0])
coons = SL.Coons(c1, c2, c3, c4)
a, c = sheet_props(coons)
lo, hi = sheet_box(coons)
assert close(hi[2], 25.0, 1e-9), hi
valid(
    "srf_boundary_arcs", "A boundary patch over four arcs",
    "  csys front origin=(0 mm, 0 mm, 0 mm) x=(1, 0, 0) y=(0, 0, -1)\n"
    "  csys back origin=(0 mm, 80 mm, 0 mm) x=(1, 0, 0) y=(0, 0, -1)\n"
    "  csys left origin=(0 mm, 0 mm, 0 mm) x=(0, 1, 0) y=(0, 0, -1)\n"
    "  csys right origin=(80 mm, 0 mm, 0 mm) x=(0, 1, 0) y=(0, 0, -1)\n"
    "  sketch f on front {\n    arc a start=(0 mm, 0 mm) end=(80 mm, 0 mm) through=(40 mm, -15 mm)\n  }\n"
    "  sketch b on back {\n    arc a start=(0 mm, 0 mm) end=(80 mm, 0 mm) through=(40 mm, -15 mm)\n  }\n"
    "  sketch l on left {\n    arc a start=(0 mm, 0 mm) end=(80 mm, 0 mm) through=(40 mm, -10 mm)\n  }\n"
    "  sketch r on right {\n    arc a start=(0 mm, 0 mm) end=(80 mm, 0 mm) through=(40 mm, -10 mm)\n  }\n"
    "  surface s3 boundary u=[f.a, b.a] v=[l.a, r.a]\n",
    "Four arcs over the square 80 x 80: rising 15 mm along x (planes y = 0 and y = 80) and 10 mm along y "
    "(x = 0 and x = 80), each sketched on a frame whose y axis points down, so that the arc drawn "
    "counterclockwise from x = 0 (or y = 0) rises. The bilinear Coons patch of § Boundary separates into x(u), y(v) and "
    "z = z1(u) + z3(v), highest (25 mm) at the centre; area and centroid by Gauss-Legendre quadrature, "
    "checked against the kernel's fit of the same formula.",
    {"s3": sheet(a, c, lo, hi, 1, 4)},
    "c1 = SL.arc3([0, 0, 0], [40, 0, 15], [80, 0, 0])\n"
    "c2 = SL.arc3([0, 80, 0], [40, 80, 15], [80, 80, 0])\n"
    "c3 = SL.arc3([0, 0, 0], [0, 40, 10], [0, 80, 0])\n"
    "c4 = SL.arc3([80, 0, 0], [80, 40, 10], [80, 80, 0])\n"
    "bodies = {'s3': (Shell([fit(SL.Coons(c1, c2, c3, c4))]), 'sheet')}\n",
)

# --- 4. a three-sided fill ----------------------------------------------------------------------------

S3 = math.sqrt(3)
P0, P1, P2 = np.array([0, 0, 0.0]), np.array([60, 0, 0.0]), np.array([30, 30 * S3, 0.0])


def bulge(a, b, h):
    return SL.arc3(a, (a + b) / 2 + h * Z, b)


# each sketch arc runs counterclockwise from its start, so the loop runs P1, P0, P2: a.a, c.a, b.a
t1, t2, t3 = bulge(P1, P0, 8), bulge(P0, P2, 8), bulge(P2, P1, 8)
tri = SL.fill_patch([t1, t2, t3])
a, c = sheet_props(tri)
lo, hi = sheet_box(tri)
valid(
    "srf_fill_three", "A three-sided fill",
    "  csys k2 origin=(60 mm, 0 mm, 0 mm) x=(-0.5, sqrt(3) / 2, 0) y=(0, 0, 1)\n"
    "  csys k3 origin=(30 mm, 30 mm * sqrt(3), 0 mm) x=(-0.5, -sqrt(3) / 2, 0) y=(0, 0, 1)\n"
    "  sketch a on plane.XZ {\n    arc a start=(60 mm, 0 mm) end=(0 mm, 0 mm) through=(30 mm, 8 mm)\n  }\n"
    "  sketch b on k2 {\n    arc a start=(60 mm, 0 mm) end=(0 mm, 0 mm) through=(30 mm, 8 mm)\n  }\n"
    "  sketch c on k3 {\n    arc a start=(60 mm, 0 mm) end=(0 mm, 0 mm) through=(30 mm, 8 mm)\n  }\n"
    "  surface s4 fill boundary=[a.a, c.a, b.a]\n",
    "Three arcs over the sides of an equilateral triangle of side 60 mm, each rising 8 mm in its "
    "vertical plane, chained end to end (a.a from (60, 0) to the origin, c.a on to the apex, b.a back). The fill is the Coons patch of § Fill with its side v = 1 "
    "collapsed into the third corner; area and centroid by quadrature, checked against the kernel's "
    "fit of the same formula.",
    {"s4": sheet(a, c, lo, hi, 1, 3)},
    "S3 = 3 ** 0.5\n"
    "P0, P1, P2 = np.array([0, 0, 0.0]), np.array([60, 0, 0.0]), np.array([30, 30 * S3, 0.0])\n"
    "b = lambda a, c: SL.arc3(a, (a + c) / 2 + np.array([0, 0, 8.0]), c)\n"
    "bodies = {'s4': (Shell([fit(SL.fill_patch([b(P1, P0), b(P0, P2), b(P2, P1)]))]), 'sheet')}\n",
)

# --- 5. knit to a solid, and thicken ------------------------------------------------------------------

fr_v = PI * Hf * (R1 * R1 + R1 * R2 + R2 * R2) / 3
fr_cz = Hf * (R1 * R1 + 2 * R1 * R2 + 3 * R2 * R2) / (4 * (R1 * R1 + R1 * R2 + R2 * R2))
valid(
    "srf_knit_solid", "A frustum knit from three sheets",
    FRUSTUM
    + "  surface side ruled from=[lo.c, hi.c]\n"
    "  surface cap_lo fill boundary=[lo.c]\n"
    "  surface cap_hi fill boundary=[hi.c]\n"
    "  knit k1 surfaces=[side, cap_lo, cap_hi] tolerance=0.01 mm solid\n",
    "The ruled frustum side and two planar fills of its circles, knit along the circles into a closed "
    "sheet and made a solid: the frustum, volume pi h (r1^2 + r1 r2 + r2^2) / 3. The caps' normals are "
    "turned to agree with the side's (outward).",
    {"k1": solid(fr_v, [0, 0, fr_cz], [-R1, -R1, 0], [R1, R1, Hf])},
    "bodies = {'k1': (Solid.make_cone(30, 15, 60), 'solid')}\n",
    area=PI * (R1 ** 2 + R2 ** 2 + (R1 + R2) * math.hypot(Hf, R1 - R2)),
)

Rt, Ht, T = 30.0, 40.0, 4.0
ring_v = PI * ((Rt + T / 2) ** 2 - (Rt - T / 2) ** 2) * Ht
valid(
    "srf_thicken", "Thickened sheets",
    "  plane top from=plane.XY offset=40 mm\n"
    "  plane high from=plane.XY offset=100 mm\n"
    "  sketch lo on plane.XY {\n    circle c center=(0 mm, 0 mm) r=30 mm\n  }\n"
    "  sketch hi on top {\n    circle c center=(0 mm, 0 mm) r=30 mm\n  }\n"
    "  sketch p on high {\n    rect r corner=(-25 mm, -15 mm) w=50 mm h=30 mm\n  }\n"
    "  surface wall ruled from=[lo.c, hi.c]\n"
    "  surface lid fill boundary=[p.r]\n"
    "  thicken th1 surface=wall thickness=4 mm side=both\n"
    "  thicken th2 surface=lid thickness=3 mm side=back\n",
    "A cylinder's side (ruled between two circles of radius 30 mm, 40 mm apart; normal outward) "
    "thickened by 4 mm on both sides: a ring from r = 28 to 32 mm. A planar fill of a 50 x 30 rectangle "
    "at z = 100 (normal +Z, the rectangle counterclockwise about it) thickened by 3 mm to its back: a "
    "block from z = 97 to 100. Both sheets end.",
    {"th1": solid(ring_v, [0, 0, Ht / 2], [-32, -32, 0], [32, 32, Ht]),
     "th2": solid(50 * 30 * 3.0, [0, 0, 98.5], [-25, -15, 97], [25, 15, 100])},
    "ring = Cylinder(32, 40, align=(Align.CENTER, Align.CENTER, Align.MIN)) - "
    "Cylinder(28, 40, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "slab = Pos(0, 0, 98.5) * Box(50, 30, 3)\n"
    "bodies = {'th1': (ring, 'solid'), 'th2': (slab, 'solid')}\n",
    # the ring's two sides and two ends; the block
    area=2 * PI * (32 + 28) * Ht + 2 * PI * (32 ** 2 - 28 ** 2) + 2 * (50 * 30 + 50 * 3 + 30 * 3),
)

# --- 6. a split line used by a draft -----------------------------------------------------------------

A = 5 * DEG
w_t = 10 * math.tan(A)
box_v = 60 * 40 * 30.0
wedge_v = 0.5 * 10 * w_t * 60
v = box_v + wedge_v
# centroids: the block's and the wedge's (a triangular prism with corners y = 0 at z = 10 and z = 0,
# y = -w_t at z = 0)
cy = (box_v * 20 + wedge_v * (-w_t / 3)) / v
cz = (box_v * 15 + wedge_v * (10 / 3)) / v
valid(
    "srf_split_draft", "A split line used by a draft",
    "  plane mid from=plane.XY offset=10 mm\n"
    "  sketch b on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n  }\n"
    "  extrude box from b.r distance=30 mm\n"
    "  sketch w on plane.XZ {\n    line l start=(-10 mm, 10 mm) end=(70 mm, 10 mm)\n  }\n"
    "  split_line sl1 face=box.side(b.r.bottom) with=w.l\n"
    "  draft d1 faces=[sl1.below] angle=5 deg pull=+Z neutral=mid\n",
    "A 60 x 40 x 30 block whose front face (y = 0) is split at z = 10 by a sketch line projected along "
    "the sketch's normal (-Y): the cutting surface's normal is n x T = +Z, so sl1.above is the upper "
    "piece and sl1.below the lower. The draft turns the lower piece about z = 10 by 5 deg so that the "
    "body is narrower along +Z: at z = 0 the face stands 10 tan 5 deg in front of y = 0. The volume "
    "grows by that wedge, 60 x 10 x 10 tan 5 deg / 2.",
    {"main": solid(v, [30, cy, cz], [0, -w_t, 0], [60, 40, 30])},
    f"w_t = 10 * tan(radians(5))\n"
    "box = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "wedge = extrude(Plane.YZ * Polygon((0, 0), (0, 10), (-w_t, 0), align=None), 60)\n"
    "bodies = {'main': (box + wedge, 'solid')}\n",
    # the block's, with the lower piece 10 / cos 5 deg high, a longer bottom and a triangle at each end
    area=2 * (60 * 40 + 60 * 30 + 40 * 30) + 600 / math.cos(A) - 600 + 60 * w_t + 10 * w_t,
)

# --- 7. trims: a side, a point's side, the piece holding a point --------------------------------------

Rc = 25.0
cyl_cut = 2 * PI * Rc * 25
# side_of tests each piece at its centroid of area: g's rectangle runs x = -30 to 70, so the piece
# outside the cylinder has its centroid outside it too, and only the disc is on (0, 0, 60)'s side
g_out_x = (6000 * 20) / (6000 - PI * 400)
assert g_out_x > 20 + 1
valid(
    "srf_trim", "Trimmed sheets",
    "  plane top from=plane.XY offset=40 mm\n"
    "  plane cut from=plane.XY offset=25 mm\n"
    "  plane deck from=plane.XY offset=50 mm\n"
    "  plane deck2 from=plane.XY offset=60 mm\n"
    "  plane low from=plane.XY offset=30 mm\n"
    "  plane high from=plane.XY offset=70 mm\n"
    "  sketch lo on plane.XY {\n    circle c center=(0 mm, 0 mm) r=25 mm\n  }\n"
    "  sketch hi on top {\n    circle c center=(0 mm, 0 mm) r=25 mm\n  }\n"
    "  sketch ca on low {\n    circle c center=(0 mm, 0 mm) r=20 mm\n  }\n"
    "  sketch cb on high {\n    circle c center=(0 mm, 0 mm) r=20 mm\n  }\n"
    "  sketch p on deck {\n    rect r corner=(-50 mm, -30 mm) w=100 mm h=60 mm\n  }\n"
    "  sketch q on deck2 {\n    rect r corner=(-30 mm, -30 mm) w=100 mm h=60 mm\n  }\n"
    "  surface s1 ruled from=[lo.c, hi.c]\n"
    "  trim t1 surface=s1 with=[cut] keep=side(-Z)\n"
    "  surface s2 ruled from=[ca.c, cb.c]\n"
    "  surface f fill boundary=[p.r]\n"
    "  surface g fill boundary=[q.r]\n"
    "  trim t2 surface=f with=[s2] keep=contains((40 mm, 20 mm, 50 mm))\n"
    "  trim t3 surface=g with=[s2] keep=side_of((0 mm, 0 mm, 60 mm))\n",
    "t1: a cylinder's side (r = 25 mm, z = 0 to 40) cut by the plane z = 25, the piece toward -Z kept. "
    "t2 and t3: rectangles 100 x 60 at z = 50 and z = 60 cut by the cylinder s2 (r = 20, z = 30 to 70, "
    "normal outward), which stays; g's rectangle runs x = -30 to 70. t2 keeps the piece nearest (40, 20, 50), "
    "the rectangle less the disc; t3 the pieces whose centroid of area is on the side of s2 where "
    "(0, 0, 60) lies: the disc, since the other piece's centroid is at x = 25.3, outside. s1, f and g end.",
    {"t1": sheet(cyl_cut, [0, 0, 12.5], [-Rc, -Rc, 0], [Rc, Rc, 25], 1, 2),
     "s2": sheet(2 * PI * 20 * 40, [0, 0, 50], [-20, -20, 30], [20, 20, 70], 1, 2),
     "t2": sheet(6000 - PI * 400, [0, 0, 50], [-50, -30, 50], [50, 30, 50], 1, 5),
     "t3": sheet(PI * 400, [0, 0, 60], [-20, -20, 60], [20, 20, 60], 1, 1)},
    "side = lambda r, z0, h: Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.MIN)).moved(Location((0, 0, z0))).faces().filter_by(GeomType.CYLINDER)[0]\n"
    "t2 = Pos(0, 0, 50) * (Rectangle(100, 60) - Circle(20))\n"
    "t3 = Pos(0, 0, 60) * Circle(20)\n"
    "bodies = {'t1': (Shell([side(25, 0, 25)]), 'sheet'), 's2': (Shell([side(20, 30, 40)]), 'sheet'),\n"
    "          't2': (Shell(t2.faces()), 'sheet'), 't3': (Shell(t3.faces()), 'sheet')}\n",
)

# --- 8. extensions ------------------------------------------------------------------------------------

# e3: the L (2700 mm^2, centroid (25, 25)) and two strips, each the rectangle 30 x 10 (centroid
# (45, 35) for the strip along y = 30) less the triangle (30, 30), (30, 40), (40, 40) beyond x = y
strip_a = 300 - 50
strip_x = (300 * 45 - 50 * (100 / 3)) / strip_a
strip_y = (300 * 35 - 50 * (110 / 3)) / strip_a
L_area = 2700 + 2 * strip_a
L_cx = (2700 * 25 + strip_a * (strip_x + strip_y)) / L_area  # the other strip is its mirror in x = y
assert close(L_area, 3200, 1e-12)

valid(
    "srf_extend", "Extended sheets",
    "  sketch h on plane.XY {\n    circle c1 center=(0 mm, 0 mm) r=20 mm\n  }\n"
    "  extrude housing from h.c1 distance=50 mm\n"
    "  surface s1 offset of=[housing.side(h.c1)] distance=3 mm\n"
    "  extend e1 surface=s1 edges=[s1.edge(housing.cap_end)] distance=5 mm type=natural\n"
    "  plane side_p from=plane.XY offset=-20 mm\n"
    "  sketch k on side_p {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=20 mm\n  }\n"
    "  surface p fill boundary=[k.r.bottom, k.r.right, k.r.top, k.r.left]\n"
    "  extend e2 surface=p edges=[p.edge(k.r.top)] distance=5 mm type=linear\n"
    "  plane low_p from=plane.XY offset=-40 mm\n"
    "  sketch l on low_p {\n    line a start=(0 mm, 0 mm) end=(60 mm, 0 mm)\n    line b start=(60 mm, 0 mm) end=(60 mm, 30 mm)\n"
    "    line c start=(60 mm, 30 mm) end=(30 mm, 30 mm)\n    line d start=(30 mm, 30 mm) end=(30 mm, 60 mm)\n"
    "    line e start=(30 mm, 60 mm) end=(0 mm, 60 mm)\n    line f start=(0 mm, 60 mm) end=(0 mm, 0 mm)\n  }\n"
    "  surface q fill boundary=[l.a, l.b, l.c, l.d, l.e, l.f]\n"
    "  extend e3 surface=q edges=[q.edge(l.c), q.edge(l.d)] distance=10 mm type=linear\n",
    "e1: the offset of a cylinder's side (radius 23 mm, z = 0 to 50) continued along its own surface "
    "past its top edge by 5 mm: radius 23 mm, z = 0 to 55. e2: a planar 40 x 20 fill at z = -20 "
    "extended linearly across its top side (y = 20) by 5 mm: a strip 40 x 5 added in its plane, a "
    "face of its own, e2.face(p.edge(k.r.top)). e3: an L-shaped fill at z = -40 (the square 60 x 60 "
    "less its corner x, y > 30) extended linearly by 10 mm across the two sides that meet at the inner "
    "corner (30, 30); the strips overlap there and the plane x = y through the corner cuts both: each "
    "strip is 30 x 10 less a triangle of 50 mm^2.",
    {"main": solid(PI * R * R * Hc, [0, 0, Hc / 2], [-R, -R, 0], [R, R, Hc]),
     "e1": sheet(2 * PI * 23 * 55, [0, 0, 27.5], [-23, -23, 0], [23, 23, 55], 1, 2),
     "e2": sheet(40 * 25.0, [20, 12.5, -20], [0, 0, -20], [40, 25, -20], 2, 6),
     "e3": sheet(L_area, [L_cx, L_cx, -40], [0, 0, -40], [60, 60, -40], 3, 8)},
    "main = Cylinder(20, 50, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "e1 = Cylinder(23, 55, align=(Align.CENTER, Align.CENTER, Align.MIN)).faces().filter_by(GeomType.CYLINDER)[0]\n"
    "a = Pos(20, 10, -20) * Rectangle(40, 20)\n"
    "b = Pos(20, 22.5, -20) * Rectangle(40, 5)\n"
    "e2 = sew(a.faces()[0], b.faces()[0])\n"
    "L = Pos(0, 0, -40) * Polygon((0, 0), (60, 0), (60, 30), (30, 30), (30, 60), (0, 60), align=None)\n"
    "sc = Pos(0, 0, -40) * Polygon((30, 30), (60, 30), (60, 40), (40, 40), align=None)\n"
    "sd = Pos(0, 0, -40) * Polygon((30, 30), (40, 40), (40, 60), (30, 60), align=None)\n"
    "e3 = sew(L.faces()[0], sc.faces()[0], sd.faces()[0])\n"
    "bodies = {'main': (main, 'solid'), 'e1': (Shell([e1]), 'sheet'), 'e2': (e2, 'sheet'), 'e3': (e3, 'sheet')}\n",
    area=2 * PI * R * R + 2 * PI * R * Hc,
)

# --- 9. a solid split by a sheet; an extrusion up to a sheet ------------------------------------------

inner_a = 600 + 1250 * math.asin(0.8)          # the rectangle 60 x 40 within the circle of radius 50
inner_mx = 1250 * 40 - 40**3 / 6               # its first moments
inner_my = (2500**1.5 - 900**1.5) / 3
outer_a = 2400 - inner_a


def split_body_case():
    # the post stands under the ramp: rect x 0..20 at y 0..20 is under the ramp (x -10..70)
    post_v = 400 * (50 + (10 + 10) / 3)
    # the post: height h(y) = 50 + (y + 10) / 3 over the square x -30..-10, y 0..20
    hy = lambda y: 50 + (y + 10) / 3  # noqa: E731
    xs, ws = np.polynomial.legendre.leggauss(20)
    ys, wy = (xs + 1) * 10, ws * 10
    vol = sum(w * 20 * hy(y) for y, w in zip(ys, wy))
    my = sum(w * 20 * hy(y) * y for y, w in zip(ys, wy))
    mz = sum(w * 20 * hy(y) ** 2 / 2 for y, w in zip(ys, wy))
    assert close(vol, post_v, 1e-9 * vol)
    post_cz = mz / vol
    post = solid(vol, [-20, my / vol, post_cz], [-30, 0, 0], [-10, 20, hy(20)])
    above_v, below_v = outer_a * 30, inner_a * 30
    below = solid(below_v, [inner_mx / inner_a, inner_my / inner_a, 15], [0, 0, 0], [50, 40, 30])
    ax = (2400 * 30 - inner_mx) / outer_a
    ay = (2400 * 20 - inner_my) / outer_a
    above = solid(above_v, [ax, ay, 15], [30, 0, 0], [60, 40, 30])
    ramp_a = 110 * math.hypot(60, 20)
    ramp = sheet(ramp_a, [15, 20, 60], [-40, -10, 50], [70, 50, 70], 1, 4)
    # the block's halves meet on the arc of the circle from (50, 0) to (30, 40); the post has a sloping top
    arc = 50 * math.asin(0.8)
    halves_a = 2 * 2400 + 30 * (50 + 30 + 40 + arc) + 30 * (10 + 40 + 30 + arc)
    post_a = 400 + 400 * math.hypot(1, 1 / 3) + 2 * vol / 20 + 20 * (hy(0) + hy(20))
    cyl = sheet(2 * PI * 50 * 50, [0, 0, 15], [-50, -50, -10], [50, 50, 40], 1, 2)
    valid(
        "srf_split_body", "A solid split by a sheet, and an extrusion up to one",
        "  plane under from=plane.XY offset=-10 mm\n"
        "  plane over from=plane.XY offset=40 mm\n"
        "  plane pa from=plane.XZ offset=10 mm\n"
        "  plane pb from=plane.XZ offset=-50 mm\n"
        "  sketch b on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n  }\n"
        "  extrude block from b.r distance=30 mm\n"
        "  sketch ca on under {\n    circle c center=(0 mm, 0 mm) r=50 mm\n  }\n"
        "  sketch cb on over {\n    circle c center=(0 mm, 0 mm) r=50 mm\n  }\n"
        "  surface s ruled from=[ca.c, cb.c]\n"
        "  split halves body=main with=s\n"
        "  sketch la on pa {\n    line l start=(-40 mm, 50 mm) end=(70 mm, 50 mm)\n  }\n"
        "  sketch lb on pb {\n    line l start=(-40 mm, 70 mm) end=(70 mm, 70 mm)\n  }\n"
        "  surface ramp ruled from=[la.l, lb.l]\n"
        "  sketch q on plane.XY {\n    rect r corner=(-30 mm, 0 mm) w=20 mm h=20 mm\n  }\n"
        "  extrude post from q.r to=ramp new_body=post\n",
        "A 60 x 40 x 30 block split by a cylinder of radius 50 about the z axis (a ruled sheet with "
        "outward normal, reaching past the block): halves.above is the part outside the cylinder, "
        "halves.below the part inside; the sheet s stays. A ramp, ruled between two lines (y = -10, "
        "z = 50 and y = 50, z = 70, from x = -40 to 70: the plane z = 50 + (y + 10) / 3), ends a "
        "20 x 20 post (x = -30 to -10) extruded from z = 0, a body of its own.",
        {"halves.above": above, "halves.below": below, "s": cyl, "ramp": ramp, "post": post},
        "blk = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))\n"
        "cy = Cylinder(50, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
        "s = Cylinder(50, 50, align=(Align.CENTER, Align.CENTER, Align.MIN)).moved(Location((0, 0, -10))).faces().filter_by(GeomType.CYLINDER)[0]\n"
        "ramp = Face(Polyline((-40, -10, 50), (70, -10, 50), (70, 50, 70), (-40, 50, 70), close=True))\n"
        "post = Pos(-30, 0, 0) * extrude(Rectangle(20, 20, align=(Align.MIN, Align.MIN)), 100)\n"
        "post = split(post, bisect_by=Plane(origin=(0, -10, 50), z_dir=(0, -1 / 3, 1)), keep=Keep.BOTTOM)\n"
        "bodies = {'halves.above': (blk - cy, 'solid'), 'halves.below': (blk & cy, 'solid'),\n"
        "          's': (Shell([s]), 'sheet'), 'ramp': (Shell([ramp]), 'sheet'), 'post': (post, 'solid')}\n",
        area=halves_a + post_a,
    )


split_body_case()

# --- 10. a boundary patch with a G1 side ---------------------------------------------------------------

base_edge = SL.Line([0, 0, 0], [60, 0, 0])
top_line = SL.Line([0, 40, 20], [60, 40, 20])
# the sides u = 0 and u = 1: arcs leaving the base's plane along +Y (centre 50 mm above the corner)
left_line = SL.arc3([0, 0, 0], [0, 50 * math.sin(0.5 * math.atan2(40, 30)), 50 - 50 * math.cos(0.5 * math.atan2(40, 30))], [0, 40, 20])
right_line = SL.arc3([60, 0, 0], [60, 50 * math.sin(0.5 * math.atan2(40, 30)), 50 - 50 * math.cos(0.5 * math.atan2(40, 30))], [60, 40, 20])
assert np.linalg.norm(unit_t := left_line.d(0.0) / np.linalg.norm(left_line.d(0.0)) - Y) < 1e-12, unit_t
g1 = SL.Coons(base_edge, top_line, left_line, right_line, g1={1: lambda t: Y})
a, c = sheet_props(g1)
lo, hi = sheet_box(g1)
# the formula keeps its sides and its cross derivative on the G1 side
for t in (0.0, 0.3, 1.0):
    assert np.linalg.norm(g1(t, 0.0) - base_edge.p(t)) < 1e-12
    assert np.linalg.norm(g1(t, 1.0) - top_line.p(t)) < 1e-12
    sv = SL.deriv(lambda s: g1(t, s), 0.0)
    assert np.linalg.norm(sv / np.linalg.norm(sv) - Y) < 1e-9, sv
valid(
    "srf_boundary_g1", "A boundary patch tangent to a sheet along one side",
    "  plane far from=plane.XZ offset=-40 mm\n"
    "  plane right from=plane.YZ offset=60 mm\n"
    "  sketch sb on plane.XY {\n    rect r corner=(0 mm, -30 mm) w=60 mm h=30 mm\n  }\n"
    "  surface base fill boundary=[sb.r.bottom, sb.r.right, sb.r.top, sb.r.left]\n"
    "  sketch c2 on far {\n    line l start=(0 mm, 20 mm) end=(60 mm, 20 mm)\n  }\n"
    "  sketch c3 on plane.YZ {\n    arc a center=(0 mm, 50 mm) start=(0 mm, 0 mm) end=(40 mm, 20 mm)\n  }\n"
    "  sketch c4 on right {\n    arc a center=(0 mm, 50 mm) start=(0 mm, 0 mm) end=(40 mm, 20 mm)\n  }\n"
    "  surface s5 boundary u=[base.edge(sb.r.top), c2.l] v=[c3.a, c4.a] continuity=[G1, G0, G0, G0]\n",
    "A planar sheet (y = -30 to 0 at z = 0) and a patch from its edge y = 0 to a line 40 mm away and 20 mm "
    "up between two arcs of radius 50 mm that leave the sheet's plane along +Y, its side C1 tangent to the sheet (G1: the cross derivative along +Y, the sheet's outward "
    "conormal, of length the distance to the opposite side), the others G0. The cubically blended "
    "Coons patch with Gregory's twists; area and centroid by quadrature. Its join with the sheet: "
    "gap and normal angle 0.",
    {"base": sheet(1800.0, [30, -15, 0], [0, -30, 0], [60, 0, 0], 1, 4),
     "s5": sheet(a, c, lo, hi, 1, 4)},
    "base = Pos(30, -15, 0) * Rectangle(60, 30)\n"
    "h = 0.5 * math.atan2(40, 30)\n"
    "m = lambda x: [x, 50 * math.sin(h), 50 - 50 * math.cos(h)]\n"
    "g = SL.Coons(SL.Line([0, 0, 0], [60, 0, 0]), SL.Line([0, 40, 20], [60, 40, 20]), SL.arc3([0, 0, 0], m(0), [0, 40, 20]),\n"
    "          SL.arc3([60, 0, 0], m(60), [60, 40, 20]), g1={1: lambda t: np.array([0, 1.0, 0])})\n"
    "bodies = {'base': (Shell(base.faces()), 'sheet'), 's5': (Shell([fit(g)]), 'sheet')}\n",
    extra={"continuity": {"s5": zero_joins("s5.edge(base.edge(sb.r.top))", g="G1")}},
)

# --- 11. a G2 blend between two sheets ----------------------------------------------------------------

A_e = SL.Line([60, 20, 0], [0, 20, 0])
B_e = SL.Line([60, 40, 30], [0, 40, 30])
bl = SL.Blend(A_e, B_e, ("G2", lambda u: Y, lambda u: Z, lambda u: 0.0),
              ("G2", lambda u: -Y, lambda u: Z, lambda u: 0.0))
a, c = sheet_props(bl)
lo, hi = sheet_box(bl)
valid(
    "srf_blend", "A curvature-continuous blend between two sheets",
    "  plane up from=plane.XY offset=30 mm\n"
    "  sketch sa on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=20 mm\n  }\n"
    "  sketch sb on up {\n    rect r corner=(0 mm, 40 mm) w=60 mm h=20 mm\n  }\n"
    "  surface a fill boundary=[sa.r.bottom, sa.r.right, sa.r.top, sa.r.left]\n"
    "  surface b fill boundary=[sb.r.bottom, sb.r.right, sb.r.top, sb.r.left]\n"
    "  blend b1 between=[a.face, b.face] edges=[a.edge(sa.r.top), b.edge(sb.r.bottom)] "
    "continuity=[G2, G2] tangent_magnitude=[1, 1]\n",
    "Two planar sheets, y = 0 to 20 at z = 0 and y = 40 to 60 at z = 30, joined by the quintic blend of "
    "§ Blends from a's side y = 20 (read with a on its left seen from +Z: toward -X) to b's side y = 40 "
    "(from its end nearer, x = 60). Both sides G2 on planes: the derivatives are m (0, 1, 0) with m the "
    "distance between the edges, the second derivatives 0. Every section x = const is the same curve; "
    "area and centroid by quadrature. Gap, normal angle and curvature jump are 0 at both joins.",
    {"a": sheet(1200.0, [30, 10, 0], [0, 0, 0], [60, 20, 0], 1, 4),
     "b": sheet(1200.0, [30, 50, 30], [0, 40, 30], [60, 60, 30], 1, 4),
     "b1": sheet(a, c, lo, hi, 1, 4)},
    "Y, Z = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])\n"
    "bl = SL.Blend(SL.Line([60, 20, 0], [0, 20, 0]), SL.Line([60, 40, 30], [0, 40, 30]),\n"
    "           ('G2', lambda u: Y, lambda u: Z, lambda u: 0.0), ('G2', lambda u: -Y, lambda u: Z, lambda u: 0.0))\n"
    "a = Pos(30, 10, 0) * Rectangle(60, 20)\n"
    "b = Pos(30, 50, 30) * Rectangle(60, 20)\n"
    "bodies = {'a': (Shell(a.faces()), 'sheet'), 'b': (Shell(b.faces()), 'sheet'), 'b1': (Shell([fit(bl)]), 'sheet')}\n",
    extra={"continuity": {"b1": zero_joins("b1.edge(a.edge(sa.r.top))", "b1.edge(b.edge(sb.r.bottom))")}},
)


# --- 12. a G2 fillet and conic fillets on a block -----------------------------------------------------

def round_area(Ta, C, Tb, continuity, shape):
    """The area of the round region C, Ta, the cross-section, Tb (Green's theorem, Gauss-Legendre on
    the polynomial or rational curve; exact to rounding)."""
    P, w = SL.section(Ta, C, Tb, continuity, shape)
    xs, ws = np.polynomial.legendre.leggauss(40)
    ts, wt = (xs + 1) / 2, ws / 2

    def pt(t):
        return SL.bezier(P, t, w)

    def integral():
        s = 0.0
        for t, wi in zip(ts, wt):
            p = pt(t)
            dp = SL.bezier_d(P, t, w)
            s += wi * (p[0] * dp[1] - p[1] * dp[0]) / 2
        return s
    seg = lambda a, b: (a[0] * b[1] - a[1] * b[0]) / 2  # noqa: E731
    return abs(seg(C, Ta) + integral() + seg(Tb, C))


def round_centroid(Ta, C, Tb, continuity, shape):
    P, w = SL.section(Ta, C, Tb, continuity, shape)
    xs, ws = np.polynomial.legendre.leggauss(40)
    ts, wt = (xs + 1) / 2, ws / 2
    pt = lambda t: SL.bezier(P, t, w)  # noqa: E731
    # Green: A = 1/2 \oint x dy - y dx, Mx = 1/2 \oint x^2 dy, My = -1/2 \oint y^2 dx
    a, mx, my = 0.0, 0.0, 0.0
    pieces = [(lambda t: C + t * (Ta - C), lambda t: Ta - C)]
    for f, df in pieces + [(pt, lambda t: SL.bezier_d(P, t, w))] + [(lambda t: Tb + t * (C - Tb), lambda t: C - Tb)]:
        for t, wi in zip(ts, wt):
            p, d = f(t), df(t)
            a += wi * (p[0] * d[1] - p[1] * d[0]) / 2
            mx += wi * p[0] ** 2 * d[1] / 2
            my += -wi * p[1] ** 2 * d[0] / 2
    return abs(a), mx / a, my / a


def round_length(Ta, C, Tb, continuity, shape):
    """The length of the cross-section."""
    P, w = SL.section(Ta, C, Tb, continuity, shape)
    xs, ws = np.polynomial.legendre.leggauss(100)
    return sum(wi / 2 * np.linalg.norm(SL.bezier_d(P, (x + 1) / 2, w)) for x, wi in zip(xs, ws))


def rounded_block_area(*rounds):
    """The area of the block with edges along x rounded: each round (r, region, length) takes a strip r
    wide off both faces and its region off both ends."""
    return 2 * (BX * BY + BX * BZ + BY * BZ) + sum(BX * (length - 2 * r) - 2 * region for r, region, length in rounds)


BX, BY, BZ = 60.0, 40.0, 30.0
r_f = 8.0
# the edge y = 40, z = 30 along x: in the (y, z) plane C = (40, 30), Ta on the top face, Tb on the back
C = np.array([BY, BZ])
Ta, Tb = C + r_f * np.array([-1.0, 0]), C + r_f * np.array([0, -1.0])
g2_a, g2_y, g2_z = round_centroid(Ta, C, Tb, "G2", 0.5)
assert close(g2_a, round_area(Ta, C, Tb, "G2", 0.5), 1e-12)
box_v = BX * BY * BZ
v = box_v - g2_a * BX
cy = (box_v * BY / 2 - g2_a * BX * g2_y) / v
cz = (box_v * BZ / 2 - g2_a * BX * g2_z) / v
FACE = "soft.face(box.cap_end & box.side(b.r.top))"
valid(
    "srf_g2_blend", "A curvature-continuous fillet on a block edge",
    "  sketch b on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n  }\n"
    "  extrude box from b.r distance=30 mm\n"
    "  fillet soft edges=[edge(box.cap_end & box.side(b.r.top))] r=8 mm continuity=G2 shape=0.5\n",
    "A 60 x 40 x 30 block whose top back edge (y = 40, z = 30) is rounded with continuity G2: the "
    "quartic Bezier curve through the circular round's contact points 8 mm from the edge (d = r / "
    "tan 45 deg), control points (32, 30), (36, 30), (40, 30), (40, 26), (40, 22) in (y, z) with rho "
    "0.5. It leaves both faces with zero curvature. The volume loses the region between the corner and "
    "the curve times 60; gap, normal angle and curvature jump are 0 at both joins.",
    {"main": solid(v, [BX / 2, cy, cz], [0, 0, 0], [BX, BY, BZ])},
    "P = [(32, 30), (36, 30), (40, 30), (40, 26), (40, 22)]\n"
    "blk = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "pts = [Vector(0, y, z) for y, z in P]\n"
    "w = Wire([Line(Vector(0, 40, 30), pts[0]), Bezier(*pts), Line(pts[-1], Vector(0, 40, 30))])\n"
    "cut = Pos(-1, 0, 0) * extrude(Face(w), 62, dir=(1, 0, 0))\n"
    "bodies = {'main': (blk - cut, 'solid')}\n",
    area=rounded_block_area((r_f, g2_a, round_length(Ta, C, Tb, "G2", 0.5))),
    extra={"continuity": {"soft": zero_joins(f"edge({FACE} & box.cap_end)",
                                             f"edge({FACE} & box.side(b.r.top))")}},
)

# two conic rounds on the two top edges along x: rho 0.5 (a parabola) at the back, rho 0.7 at the front
Cb, Cf = np.array([BY, BZ]), np.array([0.0, BZ])
Ta_b, Tb_b = Cb + r_f * np.array([-1.0, 0]), Cb + r_f * np.array([0, -1.0])
Ta_f, Tb_f = Cf + 6 * np.array([1.0, 0]), Cf + 6 * np.array([0, -1.0])
pa, py_b, pz_b = round_centroid(Ta_b, Cb, Tb_b, "G1", 0.5)
assert close(pa, r_f * r_f / 2 / 3, 1e-12), (pa, r_f * r_f / 6)   # a parabola's corner: a third of the triangle
qa, py_f, pz_f = round_centroid(Ta_f, Cf, Tb_f, "G1", 0.7)
v = box_v - (pa + qa) * BX
cy = (box_v * BY / 2 - pa * BX * py_b - qa * BX * py_f) / v
cz = (box_v * BZ / 2 - pa * BX * pz_b - qa * BX * pz_f) / v
w7 = 0.7 / 0.3
valid(
    "srf_conic_fillet", "Conic fillets",
    "  sketch b on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n  }\n"
    "  extrude box from b.r distance=30 mm\n"
    "  fillet back edges=[edge(box.cap_end & box.side(b.r.top))] r=8 mm shape=0.5\n"
    "  fillet front edges=[edge(box.cap_end & box.side(b.r.bottom))] r=6 mm shape=0.7\n",
    "The two top edges along x of a 60 x 40 x 30 block rounded by conics (continuity G1): at the back "
    "with r = 8 mm and rho 0.5, a parabola from (32, 30) to (40, 22) in (y, z) with its control point "
    "at the corner, whose corner region is a third of the triangle (32/3 mm^2); at the front with "
    "r = 6 mm and rho 0.7, the rational quadratic of weight 0.7/0.3. Volumes from the regions' areas "
    "by Green's theorem.",
    {"main": solid(v, [BX / 2, cy, cz], [0, 0, 0], [BX, BY, BZ])},
    f"w7 = {w7!r}\n"
    "blk = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "def cut(C, Ta, Tb, w):\n"
    "    p = [Vector(0, *Ta), Vector(0, *C), Vector(0, *Tb)]\n"
    "    wire = Wire([Line(Vector(0, *C), p[0]), Bezier(*p, weights=[1, w, 1]), Line(p[2], Vector(0, *C))])\n"
    "    return Pos(-1, 0, 0) * extrude(Face(wire), 62, dir=(1, 0, 0))\n"
    "res = blk - cut((40, 30), (32, 30), (40, 22), 1.0) - cut((0, 30), (6, 30), (0, 24), w7)\n"
    "bodies = {'main': (res, 'solid')}\n",
    area=rounded_block_area((r_f, pa, round_length(Ta_b, Cb, Tb_b, "G1", 0.5)), (6, qa, round_length(Ta_f, Cf, Tb_f, "G1", 0.7))),
)

# --- invalid cases ------------------------------------------------------------------------------------

CYL = "  sketch h on plane.XY {\n    circle c1 center=(0 mm, 0 mm) r=20 mm\n  }\n  extrude housing from h.c1 distance=50 mm\n"
BLOCK = "  sketch b on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n  }\n  extrude box from b.r distance=30 mm\n"
RECT = ("  sketch k on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=20 mm\n  }\n"
        "  surface p fill boundary=[k.r.bottom, k.r.right, k.r.top, k.r.left]\n")

invalid("srf_err_version", "A surface under format 0.1",
        CYL + "  surface s1 offset of=[housing.side(h.c1)] distance=3 mm\n", "E0001", "surface s1",
        "`surface` is a reserved word under a `pardl 0.1` header.", version="0.1")
invalid("srf_err_ruled_open_closed", "A ruled surface between a circle and a line",
        "  plane top from=plane.XY offset=20 mm\n"
        "  sketch lo on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n  }\n"
        "  sketch hi on top {\n    line l start=(0 mm, 0 mm) end=(20 mm, 0 mm)\n  }\n"
        "  surface s ruled from=[lo.c, hi.l]\n", "E8201", "surface s ruled",
        "A closed curve and an open one cannot be ruled together.")
invalid("srf_err_corner", "A boundary whose corners do not meet",
        "  plane right from=plane.YZ offset=40 mm\n"
        "  plane far from=plane.XZ offset=-40 mm\n"
        "  sketch f on plane.XZ {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch b on far {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch l on plane.YZ {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch r on right {\n    line l start=(0 mm, 0 mm) end=(30 mm, 0 mm)\n  }\n"
        "  surface s boundary u=[f.l, b.l] v=[l.l, r.l]\n", "E8201", "surface s boundary",
        "The side C4 ends 10 mm short of C2's end: the corner P11 is not met.")
invalid("srf_err_sheet_fillet", "A fillet on a sheet's edge",
        RECT + "  fillet f edges=[p.edge(k.r.top)] r=2 mm\n", "E8202", "fillet f",
        "Detail features do not act on sheets.")
invalid("srf_err_offset_centre", "An offset through the axis of a cylinder",
        CYL + "  surface s1 offset of=[housing.side(h.c1)] distance=-20 mm\n", "E8203", "surface s1",
        "Offsetting a cylinder of radius 20 mm by -20 mm reaches its axis: 1 - d kappa = 0.")
invalid("srf_err_trim_nothing", "A trim whose cutter crosses nothing",
        RECT + "  plane cut from=plane.XY offset=-5 mm\n  trim t surface=p with=[cut] keep=side(+Z)\n",
        "E8204", "trim t",
        "The plane z = -5 does not cross the sheet at z = 0: nothing to cut.")
invalid("srf_err_extend_natural", "A natural extension of a fitted patch",
        "  plane far from=plane.XZ offset=-40 mm\n"
        "  plane right from=plane.YZ offset=40 mm\n"
        "  sketch f on plane.XZ {\n    arc a start=(40 mm, 0 mm) end=(0 mm, 0 mm) through=(20 mm, 5 mm)\n  }\n"
        "  sketch b on far {\n    arc a start=(40 mm, 0 mm) end=(0 mm, 0 mm) through=(20 mm, 5 mm)\n  }\n"
        "  sketch l on plane.YZ {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch r on right {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  surface s boundary u=[f.a, b.a] v=[r.l, l.l]\n"
        "  extend e surface=s edges=[s.edge(b.a)] distance=5 mm type=natural\n", "E8205", "extend e",
        "A boundary patch is no plane, cylinder, cone, sphere or torus: only a linear extension.")
invalid("srf_err_knit_open", "A solid knit with a free edge",
        FRUSTUM + "  surface side ruled from=[lo.c, hi.c]\n  surface cap_lo fill boundary=[lo.c]\n"
        "  knit k surfaces=[side, cap_lo] solid\n", "E8206", "knit k",
        "Without the top cap the knit sheet keeps the circle hi.c as a free edge.")
invalid("srf_err_boundary_g2", "G2 in a boundary patch",
        "  plane far from=plane.XZ offset=-40 mm\n"
        "  plane right from=plane.YZ offset=40 mm\n"
        "  sketch f on plane.XZ {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch b on far {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch l on plane.YZ {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  sketch r on right {\n    line l start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n  }\n"
        "  surface s boundary u=[f.l, b.l] v=[l.l, r.l] continuity=G2\n", "E8207", "surface s boundary",
        "Curvature-continuous joins are blends: a boundary patch takes G0 or G1.")
invalid("srf_err_fillet_curved", "A G2 fillet on a circular edge",
        CYL + "  fillet f edges=[edge(housing.cap_end & housing.side(h.c1))] r=3 mm continuity=G2\n",
        "E8207", "fillet f",
        "A G2 fillet's cross-section is defined on a straight edge between planar faces.")
invalid("srf_err_split_line", "A split line that misses its face",
        BLOCK + "  sketch w on plane.XZ {\n    line l start=(-10 mm, 40 mm) end=(70 mm, 40 mm)\n  }\n"
        "  split_line s face=box.side(b.r.bottom) with=w.l\n", "E8208", "split_line s",
        "The line at z = 40 lies above the 30 mm high face: it divides nothing.")
invalid("srf_err_blend_edge", "A blend edge of another face",
        "  plane up from=plane.XY offset=30 mm\n"
        "  sketch sa on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=20 mm\n  }\n"
        "  sketch sb on up {\n    rect r corner=(0 mm, 40 mm) w=60 mm h=20 mm\n  }\n"
        "  surface a fill boundary=[sa.r.bottom, sa.r.right, sa.r.top, sa.r.left]\n"
        "  surface b fill boundary=[sb.r.bottom, sb.r.right, sb.r.top, sb.r.left]\n"
        "  blend b1 between=[a.face, b.face] edges=[b.edge(sb.r.top), b.edge(sb.r.bottom)]\n",
        "E8209", "blend b1",
        "The first edge belongs to b, not to a.")
