#!/usr/bin/env python3
"""Corpus cases for point and curve patterns (spec/patterns.md): pat_* cases.

Every instance is placed by the rules of the chapter, worked out here: offsets from the first point,
and lengths along a circle or a polyline with a bend, with the frame of a sweep. The parts are
unions or differences of disjoint pieces, so volumes, areas, centres of mass and boxes are sums of
cylinders, boxes and a quarter torus in closed form. Every case is asserted against a build123d model
that places the same pieces directly. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_point_patterns.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402

REF_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)\n"
    "BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)\n"
    "from OCP.Bnd import Bnd_Box\n"
    "from OCP.BRepBndLib import BRepBndLib\n"
    "_b = Bnd_Box()\n"
    "BRepBndLib.AddOptimal_s(shape.wrapped, _b, False, False)\n"
    "_p0, _p1 = _b.CornerMin(), _b.CornerMax()\n"
    "c = _v.CentreOfMass()\n"
    "print(json.dumps({\n"
    '    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),\n'
    '    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '    "bbox_min_mm": [_p0.X(), _p0.Y(), _p0.Z()], "bbox_max_mm": [_p1.X(), _p1.Y(), _p1.Z()],\n'
    '    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},\n'
    "}))\n"
)


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + REF_TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    return d


class Mass:
    """Volume, area and first moments, built from pieces."""

    def __init__(self):
        self.v = 0.0
        self.a = 0.0
        self.m = [0.0, 0.0, 0.0]

    def add(self, vol, centroid, area=0.0):
        self.v += vol
        self.a += area
        for i in range(3):
            self.m[i] += vol * centroid[i]

    def com(self):
        return [x / self.v for x in self.m]


def valid(name, title, body, note, mass, lo, hi, faces, ref):
    vol, area, com = mass.v, mass.a, mass.com()
    got = run_reference(ref)
    if abs(got["volume_mm3"] - vol) > 1e-9 * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']}")
    if abs(got["area_mm2"] - area) > 1e-9 * area:
        sys.exit(f"{name}: area {area} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"],
                    list(com) + list(lo) + list(hi)):
        if abs(a - b) > 1e-6:
            sys.exit(f"{name}: centre or box {com, lo, hi} vs build123d {got}")
    if got["topology"] != {"solids": 1, "faces": faces}:
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area,
        "center_of_mass_mm": [float(x) for x in com], "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi], "topology": {"solids": 1, "faces": faces},
    }
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at, note, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": True, "note": note}, indent=2) + "\n")
    print("wrote", name)


# --- 1. bosses at points -------------------------------------------------------------------------
PLATE = ("  sketch base on plane.XY {\n    rect r corner=(-10 mm, -20 mm) w=100 mm h=40 mm\n  }\n"
         "  extrude plate from base.r distance=10 mm\n")
pts = [(0, 0), (40, 10), (80, 0)]
m = Mass()
m.add(100 * 40 * 10, (40, 0, 5), 2 * (100 * 40 + 100 * 10 + 40 * 10))
for x, y in pts:
    # instance k is the boss moved by P_k - P_1; P_1 is where the boss is
    m.add(PI * 25 * 8, (x, y, 14), 2 * PI * 5 * 8)
valid(
    "pat_points", "Bosses at a list of points",
    PLATE + "  sketch b on plate.cap_end {\n    circle c center=(0 mm, 0 mm) r=5 mm\n  }\n"
    "  extrude boss from b.c distance=8 mm\n"
    "  point_pattern bosses of=boss on=plane.XY points=[(0 mm, 0 mm), (40 mm, 10 mm), (80 mm, 0 mm)]\n",
    "A plate 100 x 40 x 10 and a boss of diameter 10 and height 8 at the origin; the pattern moves it "
    "by P_k - P_1, to (40, 10) and (80, 0). Each boss adds its volume and its side; its top replaces "
    "the plate's top under it.",
    m, (-10, -20, 0), (90, 20, 18), 6 + 3 * 2,
    "shape = Pos(40, 0, 0) * Box(100, 40, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    + "".join(f"shape = shape + Pos({x}, {y}, 10) * Cylinder(5, 8, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
              for x, y in pts),
)

# --- 2. holes at the points of a sketch, one skipped -----------------------------------------------
PLATE0 = ("  sketch base on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=100 mm h=40 mm\n  }\n"
          "  extrude plate from base.r distance=10 mm\n")
layout = [(10, 10), (30, 10), (50, 20), (90, 30)]
kept = [p for k, p in enumerate(layout, 1) if k != 3]
m = Mass()
m.add(100 * 40 * 10, (50, 20, 5), 2 * (100 * 40 + 100 * 10 + 40 * 10))
for x, y in kept:
    m.add(-PI * 9 * 10, (x, y, 5), 2 * PI * 3 * 10 - 2 * PI * 9)
valid(
    "pat_sketch_points", "Holes at the points of a sketch, one skipped",
    PLATE0 + "  hole h on=plate.cap_end at=(10 mm, 10 mm) d=6 mm end=through_all\n"
    "  sketch layout on plane.XY {\n"
    + "".join(f"    point p{k} at=({x} mm, {y} mm)\n" for k, (x, y) in enumerate(layout, 1))
    + "  }\n"
    "  point_pattern vents of=h from=layout skip=[3]\n",
    "The hole at (10, 10) is repeated at the sketch's points in order; instance k moves it by "
    "P_k - P_1, and instance 3 (at (50, 20)) is skipped: through holes of diameter 6 at (10, 10), "
    "(30, 10) and (90, 30).",
    m, (0, 0, 0), (100, 40, 10), 6 + 3,
    "shape = Box(100, 40, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    + "".join(f"shape = shape - Pos({x}, {y}, 5) * Cylinder(3, 10)\n" for x, y in kept),
)

# --- 3. tabs round a circle, turned with it ----------------------------------------------------------
# the circle of radius 40 starts at (40, 0) and runs counterclockwise about +Z; closed, so 4 instances
# are 90 deg apart; the tab is off the path (centre at radius 44), so turning it moves its centroid
m = Mass()
m.add(PI * 2500 * 10, (0, 0, 5), 2 * PI * 50 * 10 + 2 * PI * 2500)
angles = [90 * (k - 1) for k in (1, 3, 4)]  # instance 2 skipped
for ang in angles:
    a = math.radians(ang)
    m.add(4 * 10 * 5, (44 * math.cos(a), 44 * math.sin(a), 12.5), 2 * (4 + 10) * 5)
valid(
    "pat_circle_tangent", "Tabs round a circle, turned with it",
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=50 mm\n  }\n"
    "  extrude disc from s.c distance=10 mm\n"
    "  sketch t on disc.cap_end {\n    rect r center=(44 mm, 0 mm) w=4 mm h=10 mm\n  }\n"
    "  extrude tab from t.r distance=5 mm\n"
    "  sketch ring on plane.XY {\n    circle c center=(0 mm, 0 mm) r=40 mm\n  }\n"
    "  curve_pattern tabs of=tab path=ring.c count=4 orient=tangent skip=[2]\n",
    "A disc of radius 50 and a tab 4 x 10 x 5 centred at (44, 0), off the path. The circle of radius "
    "40 starts at (40, 0) and is closed: 4 instances at 0, 90, 180 and 270 deg, the second skipped. "
    "orient=tangent turns each tab about Z with the path, so its centroid is at radius 44 at its angle "
    "(a fixed tab would sit at (44, 0) + C(s_k) - C(s_1)).",
    m, (-50, -50, 0), (50, 50, 15), 3 + 3 * 5,
    "shape = Cylinder(50, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    + "".join(f"shape = shape + Rot(0, 0, {ang}) * Pos(44, 0, 10) * Box(4, 10, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
              for ang in angles),
)

# --- 4. collars along a polyline, through its bend ---------------------------------------------------
# legs (0,0,0)-(0,0,60) and (20,0,80)-(80,0,80), the bend of radius 20 about (20, 0, 60) between
R, RB = 5.0, 20.0
L1, LA = 60.0, PI / 2 * RB
L = L1 + LA + 60.0
starts = [15 + 40 * (k - 1) for k in (1, 2, 3)]
assert starts[-1] <= L


def at_len(s):
    """The point at the length s along the path and its tangent."""
    if s <= L1:
        return (0.0, 0.0, s), (0, 0, 1)
    if s <= L1 + LA:
        th = (s - L1) / RB
        return (20 - RB * math.cos(th), 0.0, 60 + RB * math.sin(th)), (math.sin(th), 0, math.cos(th))
    return (20 + s - L1 - LA, 0.0, 80.0), (1, 0, 0)


m = Mass()
m.add(PI * R * R * L1, (0, 0, 30))
d = (RB * RB + R * R / 4) / RB * math.sin(PI / 4) / (PI / 4)
m.add(PI * R * R * LA, (20 - d / math.sqrt(2), 0, 60 + d / math.sqrt(2)))
m.add(PI * R * R * 60, (50, 0, 80))
m.a += 2 * PI * R * L + 2 * PI * R * R
for s in starts:
    c, t = at_len(s)
    assert s + 1 <= L1 or s - 1 >= L1 + LA, "a collar on a straight leg"
    m.add(PI * (64 - 25) * 2, c, 2 * PI * 8 * 2 + 2 * PI * (64 - 25) - 2 * PI * R * 2)
x3 = at_len(starts[2])[0][0]
valid(
    "pat_polyline_collars", "Collars along a hose, through its bend",
    "  curve3d hose polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 80 mm), (80 mm, 0 mm, 80 mm)] bend=20 mm\n"
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=5 mm\n  }\n"
    "  sweep rod from s.c path=hose\n"
    "  plane low from=plane.XY offset=14 mm\n"
    "  sketch k on low {\n    circle c center=(0 mm, 0 mm) r=8 mm\n  }\n"
    "  extrude collar from k.c distance=2 mm\n"
    "  curve_pattern collars of=collar path=hose count=3 spacing=40 mm start=15 mm orient=tangent\n",
    "A rod of radius 5 along a polyline: up Z to 60, a bend of radius 20, along X at z = 80 (length "
    "120 + 10 pi). A collar of radius 8, 2 thick, centred at the length 15; the pattern puts instances "
    f"at 15, 55 and 95, the last past the bend at x = {x3:.6f} and turned with the path to face along X. "
    "Rod: pi r^2 L, its bend a quarter torus (centroid at (R^2 + r^2/4)/R sin(pi/4)/(pi/4) from the "
    "bend's centre); each collar adds an annulus 2 thick.",
    m, (-8, -8, 0), (80, 8, 88), 17,
    "h = 20 * sin(pi / 4)\n"
    "path = Wire([Line((0, 0, 0), (0, 0, 60)), ThreePointArc((0, 0, 60), (20 - h, 0, 60 + h), (20, 0, 80)),\n"
    "             Line((20, 0, 80), (80, 0, 80))])\n"
    "shape = sweep(Plane.XY * Circle(5), path=path)\n"
    "ring = Cylinder(8, 2) - Cylinder(5, 2)\n"
    "shape = shape + Pos(0, 0, 15) * ring + Pos(0, 0, 55) * ring"
    f" + Pos({x3!r}, 0, 80) * Rot(0, 90, 0) * ring\n",
)

# --- errors --------------------------------------------------------------------------------------------
BOSS = PLATE + "  sketch b on plate.cap_end {\n    circle c center=(0 mm, 0 mm) r=5 mm\n  }\n  extrude boss from b.c distance=8 mm\n"
ARC = "  sketch path on plane.XY {\n    arc a center=(0 mm, 0 mm) start=(40 mm, 0 mm) end=(0 mm, 40 mm)\n  }\n"
diag("pat_err_one_point", "A point pattern of one point",
     BOSS + "  point_pattern p of=boss on=plane.XY points=[(0 mm, 0 mm)]\n",
     "E5001", "point_pattern p", "A point pattern needs at least two positions.")
diag("pat_err_points_on", "Points without a plane",
     BOSS + "  point_pattern p of=boss points=[(0 mm, 0 mm), (20 mm, 0 mm)]\n",
     "E5001", "point_pattern p", "points= needs on=.")
diag("pat_err_points_from", "Points and a sketch",
     BOSS + "  sketch l on plane.XY {\n    point a at=(0 mm, 0 mm)\n    point b at=(20 mm, 0 mm)\n  }\n"
     "  point_pattern p of=boss on=plane.XY points=[(0 mm, 0 mm), (20 mm, 0 mm)] from=l\n",
     "E5001", "point_pattern p", "points= and from= exclude each other.")
diag("pat_err_count", "A curve pattern of one instance",
     BOSS + ARC + "  curve_pattern p of=boss path=path.a count=1\n",
     "E5001", "curve_pattern p", "count is at least 2.")
diag("pat_err_too_long", "Spacing past the end of the path",
     BOSS + ARC + "  curve_pattern p of=boss path=path.a count=4 spacing=25 mm\n",
     "E5001", "curve_pattern p", "The arc is 20 pi = 62.83 long; 3 x 25 = 75 passes it (3 instances fit).")
diag("pat_err_start", "start= with equal spacing",
     BOSS + ARC + "  curve_pattern p of=boss path=path.a count=3 start=5 mm\n",
     "E5001", "curve_pattern p", "start= goes with a length spacing=.")
diag("pat_err_orient", "An unknown orientation",
     BOSS + ARC + "  curve_pattern p of=boss path=path.a count=3 orient=normal\n",
     "E2501", "curve_pattern p", "orient= is fixed or tangent.")
diag("pat_err_path", "A path that is not a curve",
     BOSS + "  sketch e on plane.XY {\n    ellipse q center=(0 mm, 0 mm) a=30 mm b=20 mm\n  }\n"
     "  curve_pattern p of=boss path=e.q count=3\n",
     "E5002", "curve_pattern p", "An ellipse is not a path of a curve pattern.")
diag("pat_err_version", "point_pattern under format 0.1",
     BOSS + "  point_pattern p of=boss on=plane.XY points=[(0 mm, 0 mm), (20 mm, 0 mm)]\n",
     "E0103", "point_pattern p", "point_pattern is a keyword from format 0.2.", version="0.1")
