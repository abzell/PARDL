#!/usr/bin/env python3
"""Corpus cases for ribs and webs (spec/ribs.md): feat_rib_arc and rib_* cases.

A rib along a direction is the region between its centerline and the foot, extruded symmetrically
about the sketch plane; a web is the union of bands about the chain's segments and disks at its
joints, extruded along the sketch normal. Each region's area and first moments come from Green's
theorem along its boundary (lines, arcs, a quadratic Bezier), by Gauss-Legendre quadrature, which is
exact for the polynomials and to rounding for the arcs; drafted ribs are trapezoidal prisms in closed
form. A rib that stands on the plate's top shares its foot with it: the plate's top loses that area and
the rib's foot face is gone. Every case is asserted against build123d, which builds the same solids
from boxes, cylinders, arcs and Bezier edges rather than from offsets. Invalid cases give the code and
its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_ribs.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

import numpy as np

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

XS, WS = np.polynomial.legendre.leggauss(40)
PLATE_SRC = ("  sketch base on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm\n  }\n"
             "  extrude plate from base.r distance=5 mm\n")
PLATE_REF = "shape = Box(100, 60, 5, align=(Align.MIN, Align.MIN, Align.MIN))\n"


def gl(f, a=0.0, b=1.0):
    h = (b - a) / 2
    return float(sum(w * f(a + h * (x + 1)) for x, w in zip(XS, WS)) * h)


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


# ---- pieces of a boundary in a plane: p(s), p'(s) for s in [0, 1] ----

def line(a, b):
    a, b = np.array(a, float), np.array(b, float)
    return lambda s: (a + s * (b - a), b - a)


def arc(c, r, t0, t1):
    """The arc about c of radius r from angle t0 to t1 (radians, either way round)."""
    c = np.array(c, float)
    return lambda s: (c + r * np.array([math.cos(t0 + s * (t1 - t0)), math.sin(t0 + s * (t1 - t0))]),
                      r * (t1 - t0) * np.array([-math.sin(t0 + s * (t1 - t0)), math.cos(t0 + s * (t1 - t0))]))


def bezier2(p0, p1, p2):
    p0, p1, p2 = (np.array(p, float) for p in (p0, p1, p2))
    return lambda s: ((1 - s) ** 2 * p0 + 2 * s * (1 - s) * p1 + s * s * p2,
                      2 * (1 - s) * (p1 - p0) + 2 * s * (p2 - p1))


def length(piece):
    return gl(lambda s: float(np.linalg.norm(piece(s)[1])))


def region(pieces):
    """Area and centroid of the region a closed counterclockwise boundary encloses (Green)."""
    a = gl(lambda s: sum(0.5 * (p(s)[0][0] * p(s)[1][1] - p(s)[0][1] * p(s)[1][0]) for p in pieces))
    mx = gl(lambda s: sum(0.5 * p(s)[0][0] ** 2 * p(s)[1][1] for p in pieces))
    my = gl(lambda s: sum(-0.5 * p(s)[0][1] ** 2 * p(s)[1][0] for p in pieces))
    assert a > 0, "the boundary must run counterclockwise"
    return a, (mx / a, my / a)


class Mass:
    def __init__(self):
        self.v, self.a, self.m = 0.0, 0.0, np.zeros(3)

    def add(self, vol, centroid):
        self.v += vol
        self.m += vol * np.array(centroid, float)

    def com(self):
        return [float(x) for x in self.m / self.v]


def plate(m):
    m.add(100 * 60 * 5, (50, 30, 2.5))
    m.a += 2 * (100 * 60 + 100 * 5 + 60 * 5)


def prism(m, pieces, to3, normal, offset, depth, contact):
    """Adds the region of `pieces` (in a plane mapped by `to3`) extruded along `normal` from `offset`
    by `depth`; `contact` is the area of its faces that lie on the plate's top (they and as much of the
    plate's top are gone)."""
    a, (cx, cy) = region(pieces)
    c3 = np.array(to3((cx, cy)), float) + np.array(normal, float) * (offset + depth / 2)
    m.add(a * depth, c3)
    m.a += 2 * a + depth * sum(length(p) for p in pieces) - 2 * contact


def valid(name, title, body, note, m, lo, hi, faces, ref, version="0.2", rtol=1e-9):
    vol, area, com = m.v, m.a, m.com()
    got = run_reference(ref)
    if abs(got["volume_mm3"] - vol) > rtol * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']}")
    if abs(got["area_mm2"] - area) > rtol * area:
        sys.exit(f"{name}: area {area} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"],
                    list(com) + list(lo) + list(hi)):
        if abs(a - b) > 1e-6:
            sys.exit(f"{name}: centre or box {com, lo, hi} vs build123d {got}")
    if got["topology"] != {"solids": 1, "faces": faces}:
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area,
        "center_of_mass_mm": com, "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi], "topology": {"solids": 1, "faces": faces},
    }
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body, version))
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


def xz_at(y):
    """The sketch plane `plane.XZ` moved to y: sketch (x, y) is world (x, y0, z)."""
    return lambda p: (p[0], y, p[1])


def xy_at(z):
    return lambda p: (p[0], p[1], z)


# 1. an arc rib along -Z and an arc web, on one plate
# the rib: in the plane y = 10, the arc about (50, 5) of radius 25 from (35, 25) over (50, 30) to
# (65, 25), dropped onto the plate's top z = 5; 4 thick
m = Mass()
plate(m)
ta, tb = math.atan2(20, -15), math.atan2(20, 15)
rib_b = [arc((50, 5), 25, tb, ta), line((35, 25), (35, 5)), line((35, 5), (65, 5)), line((65, 5), (65, 25))]
prism(m, rib_b, xz_at(10), (0, -1, 0), -2, 4, 30 * 4)
# the web: on the top, the arc about (50, 30) of radius 20 from 30 to 150 deg, 4 thick, 15 high: an
# annular sector from radius 18 to 22
t30, t150 = PI / 6, 5 * PI / 6
web_b = [arc((50, 30), 22, t30, t150), line((50 + 22 * math.cos(t150), 30 + 22 * math.sin(t150)),
                                            (50 + 18 * math.cos(t150), 30 + 18 * math.sin(t150))),
         arc((50, 30), 18, t150, t30), line((50 + 18 * math.cos(t30), 30 + 18 * math.sin(t30)),
                                           (50 + 22 * math.cos(t30), 30 + 22 * math.sin(t30)))]
sector = (t150 - t30) / 2 * (22 ** 2 - 18 ** 2)
prism(m, web_b, xy_at(5), (0, 0, 1), 0, 15, sector)
assert abs(region(web_b)[0] - sector) < 1e-9
valid(
    "feat_rib_arc", "A plate with an arc rib and an arc web",
    PLATE_SRC
    + "  plane top from=plane.XY offset=5 mm\n"
    "  plane front from=plane.XZ offset=-10 mm\n"
    "  sketch g on front {\n    arc a start=(65 mm, 25 mm) end=(35 mm, 25 mm) through=(50 mm, 30 mm)\n  }\n"
    "  rib gusset profile=g thickness=4 mm direction=-Z to=top\n"
    "  sketch w on plate.cap_end {\n    arc a center=(50 mm, 30 mm) start=(50 mm + 20 mm * sqrt(3) / 2, 40 mm) "
    "end=(50 mm - 20 mm * sqrt(3) / 2, 40 mm)\n  }\n"
    "  rib wall profile=w thickness=4 mm thicken=normal reach=15 mm\n"
    "  tag crown = gusset.side(top0)\n  tag foot_left = gusset.side(end0)\n"
    "  tag outside = wall.side(offset_a0)\n  tag inside = wall.side(offset_b0)\n  tag start = wall.side(end0)\n",
    "The rib is the region under an arc of radius 25 about (50, 5) between x = 35 and 65, down to the "
    "plate's top, 4 thick about y = 10. The web follows the arc of radius 20 about (50, 30) from 30 to 150 "
    "deg; thickened by 4 in the plate's top it is the annular sector from radius 18 to 22, 15 high. The "
    "chain starts at the end with the smaller x, so it runs clockwise: its left, offset_a, is the outside.",
    m, (0, 0, 0), (100, 60, 30), 16,
    "import math\n" + PLATE_REF
    + "rib = make_face(Plane.XZ.offset(-10) * Wire([CenterArc((50, 5), 25, math.degrees(math.atan2(20, 15)), "
    "math.degrees(math.atan2(20, -15) - math.atan2(20, 15))), Line((35, 25), (35, 5)), Line((35, 5), (65, 5)), "
    "Line((65, 5), (65, 25))]))\n"
    "shape = shape + extrude(rib, amount=2, both=True)\n"
    "ring = Pos(50, 30, 5) * (Cylinder(22, 15, align=(Align.CENTER, Align.CENTER, Align.MIN)) - "
    "Cylinder(18, 15, align=(Align.CENTER, Align.CENTER, Align.MIN)))\n"
    "keep = Pos(50, 30, 5) * extrude(Polygon((0, 0), (40 * math.cos(math.pi / 6), 40 * math.sin(math.pi / 6)), "
    "(0, 40), (-40 * math.cos(math.pi / 6), 40 * math.sin(math.pi / 6)), align=None), amount=15)\n"
    "shape = shape + (ring & keep)\n",
)

# 2. a rib under a quadratic Bezier: control points (20, 15), (50, 45), (80, 15) in the plane y = 30;
# x = 20 + 60 s, so the curve never turns back along -Z
m = Mass()
plate(m)
bz = bezier2((20, 15), (50, 45), (80, 15))
sp_b = [bezier2((80, 15), (50, 45), (20, 15)), line((20, 15), (20, 5)), line((20, 5), (80, 5)), line((80, 5), (80, 15))]
prism(m, sp_b, xz_at(30), (0, -1, 0), -3, 6, 60 * 6)
assert abs(region(sp_b)[0] - 1200) < 1e-9
valid(
    "rib_spline", "A rib under a spline",
    PLATE_SRC
    + "  plane top from=plane.XY offset=5 mm\n"
    "  plane mid from=plane.XZ offset=-30 mm\n"
    "  sketch s on mid {\n    spline c points=[(20 mm, 15 mm), (50 mm, 45 mm), (80 mm, 15 mm)]\n  }\n"
    "  rib arch profile=s thickness=6 mm direction=-Z to=top\n"
    "  tag crown = arch.side(top0)\n",
    "The centerline is the quadratic Bezier of the three control points, z = 15 + 60 s (1 - s) over x = 20 "
    "+ 60 s. The region down to the plate's top has area 60 * (10 + 30 - 20) = 1200; the rib is 6 thick.",
    m, (0, 0, 0), (100, 60, 30), 11,
    PLATE_REF
    + "sk = make_face(Plane.XZ.offset(-30) * Wire([Bezier((20, 15), (50, 45), (80, 15)), Line((80, 15), (80, 5)), "
    "Line((80, 5), (20, 5)), Line((20, 5), (20, 15))]))\n"
    "shape = shape + Pos(0, -3, 0) * extrude(sk, amount=6)\n",
)

# 3. a web with a corner: (20, 10) -> (80, 10) -> (80, 50) on the top, 6 thick, 12 high. Area
# 6 * (60 + 40) - 9 + 9 pi / 4: the bands overlap in a 3 x 3 square inside the corner and the join adds
# a quarter disk of radius 3 outside it
m = Mass()
plate(m)
h = 3.0
corner_b = [line((20, 7), (80, 7)), arc((80, 10), 3, -PI / 2, 0), line((83, 10), (83, 50)),
            line((83, 50), (77, 50)), line((77, 50), (77, 13)), line((77, 13), (20, 13)), line((20, 13), (20, 7))]
a_c = region(corner_b)[0]
assert abs(a_c - (6 * 100 - 9 + 9 * PI / 4)) < 1e-9
prism(m, corner_b, xy_at(5), (0, 0, 1), 0, 12, a_c)
valid(
    "rib_web_corner", "A web around a corner",
    PLATE_SRC
    + "  sketch w on plate.cap_end {\n    line a start=(20 mm, 10 mm) end=(80 mm, 10 mm)\n"
    "    line b start=(80 mm, 10 mm) end=(80 mm, 50 mm)\n  }\n"
    "  rib wall profile=w thickness=6 mm thicken=normal reach=12 mm\n"
    "  tag outer_first = wall.side(offset_b0)\n  tag inner_first = wall.side(offset_a0)\n"
    "  tag outer_second = wall.side(offset_b1)\n  tag corner = wall.side(join1)\n"
    "  tag start = wall.side(end0)\n  tag finish = wall.side(end1)\n",
    "The chain starts at (20, 10) and turns left at (80, 10): the bands of half width 3 overlap inside the "
    "corner (a 3 x 3 square counted twice) and the round join adds a quarter disk outside it. The ends are "
    "square.",
    m, (0, 0, 0), (100, 60, 17), 14,
    PLATE_REF
    + "w = Pos(20, 7, 5) * Box(60, 6, 12, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "w = w + Pos(77, 10, 5) * Box(6, 40, 12, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "w = w + Pos(80, 10, 5) * Cylinder(3, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape = shape + w\n",
)

# 4. a ring web: a circle thickened to the annulus from 18 to 22, 10 high
m = Mass()
plate(m)
ring_area = PI * (22 ** 2 - 18 ** 2)
m.add(ring_area * 10, (50, 30, 10))
m.a += 2 * PI * (22 + 18) * 10
valid(
    "rib_web_ring", "A ring web",
    PLATE_SRC
    + "  sketch w on plate.cap_end {\n    circle c center=(50 mm, 30 mm) r=20 mm\n  }\n"
    "  rib ring profile=w thickness=4 mm thicken=normal reach=10 mm\n"
    "  tag inner = ring.side(offset_a0)\n  tag outer = ring.side(offset_b0)\n",
    "A closed chain runs counterclockwise, so its left is the inside: offset_a0 is the face of radius 18, "
    "offset_b0 that of radius 22. The ring splits the plate's top in two.",
    m, (0, 0, 0), (100, 60, 15), 10,
    PLATE_REF
    + "shape = shape + Pos(50, 30, 5) * (Cylinder(22, 10, align=(Align.CENTER, Align.CENTER, Align.MIN)) - "
    "Cylinder(18, 10, align=(Align.CENTER, Align.CENTER, Align.MIN)))\n",
)

# 5. a web up to a sloping plane z = 30 + x / 10: from (20, 30) to (80, 30), 4 thick; the height above
# the top is 25 + x / 10
m = Mass()
plate(m)
hgt = lambda x: 25 + x / 10  # noqa: E731
vol = 4 * gl(hgt, 20, 80)
mx = 4 * gl(lambda x: x * hgt(x), 20, 80)
mz = 4 * gl(lambda x: hgt(x) * (5 + hgt(x) / 2), 20, 80)
m.v += vol
m.m += np.array([mx, 30 * vol, mz])
# the sides, the ends and the sloping top; the plate's top loses the foot
m.a += 2 * vol / 4 + 4 * (hgt(20) + hgt(80)) + 4 * 60 * math.sqrt(1.01) - 4 * 60
assert abs(vol - 7200) < 1e-9
valid(
    "rib_web_slope", "A web up to a sloping plane",
    PLATE_SRC
    + "  plane roof through=[(0 mm, 0 mm, 30 mm), (100 mm, 0 mm, 40 mm), (0 mm, 60 mm, 30 mm)]\n"
    "  sketch w on plate.cap_end {\n    line l start=(20 mm, 30 mm) end=(80 mm, 30 mm)\n  }\n"
    "  rib vane profile=w thickness=4 mm thicken=normal to=roof\n"
    "  tag top = vane.cap_end\n",
    "The web rises from the plate's top to the plane z = 30 + x / 10: 4 thick, 60 long, 27 to 33 high.",
    m, (0, 0, 0), (100, 60, 38), 11,
    PLATE_REF
    + "w = Pos(20, 28, 5) * Box(60, 4, 40, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "w = split(w, bisect_by=Plane(origin=(0, 0, 30), z_dir=(-0.1, 0, 1)), keep=Keep.BOTTOM)\n"
    "shape = shape + w\n",
)

# 6. a drafted web: (20, 30) -> (80, 30), 6 thick at the top of the plate, 20 high, 5 deg: the section
# is a trapezoid 6 wide at z = 5 and 6 - 40 tan 5 deg wide at z = 25; the ends stay square
m = Mass()
plate(m)
ta5 = math.tan(math.radians(5))
w0, w1 = 6.0, 6.0 - 40 * ta5
trap = (w0 + w1) / 2 * 20
zc = 5 + 20 * (w0 + 2 * w1) / (3 * (w0 + w1))
m.add(60 * trap, (50, 30, zc))
m.a += 2 * trap + 60 * w1 + 2 * 60 * 20 / math.cos(math.radians(5)) - 60 * w0
valid(
    "rib_draft_web", "A drafted web",
    PLATE_SRC
    + "  sketch w on plate.cap_end {\n    line l start=(20 mm, 30 mm) end=(80 mm, 30 mm)\n  }\n"
    "  rib vane profile=w thickness=6 mm thicken=normal reach=20 mm draft=5 deg\n",
    "The sides lean 5 deg toward each other above the plate's top, the neutral plane: 6 thick at the top "
    "of the plate and 6 - 40 tan 5 deg at the top of the web.",
    m, (0, 0, 0), (100, 60, 25), 11,
    PLATE_REF
    + f"sec = Plane.YZ.offset(20) * Polygon((27, 5), (33, 5), (30 + {w1 / 2!r}, 25), (30 - {w1 / 2!r}, 25), align=None)\n"
    "shape = shape + extrude(sec, amount=60)\n",
)

# 7. a drafted rib along a direction: the centerline z = 25 from x = 20 to 80 in the plane y = 30,
# dropped onto z = 5, 6 thick at the foot and leaning 3 deg
m = Mass()
plate(m)
ta3 = math.tan(math.radians(3))
w0, w1 = 6.0, 6.0 - 40 * ta3
trap = (w0 + w1) / 2 * 20
zc = 5 + 20 * (w0 + 2 * w1) / (3 * (w0 + w1))
m.add(60 * trap, (50, 30, zc))
m.a += 2 * trap + 60 * w1 + 2 * 60 * 20 / math.cos(math.radians(3)) - 60 * w0
valid(
    "rib_draft_direction", "A drafted rib along a direction",
    PLATE_SRC
    + "  plane top from=plane.XY offset=5 mm\n"
    "  plane mid from=plane.XZ offset=-30 mm\n"
    "  sketch s on mid {\n    line l start=(20 mm, 25 mm) end=(80 mm, 25 mm)\n  }\n"
    "  rib stiffener profile=s thickness=6 mm direction=-Z to=top draft=3 deg\n"
    "  tag face_a = stiffener.cap_start\n",
    "The rib's sides turn about their lines in the plate's top, the neutral plane through the foot, and lean "
    "3 deg toward each other away from it.",
    m, (0, 0, 0), (100, 60, 25), 11,
    PLATE_REF
    + f"sec = Plane.YZ.offset(20) * Polygon((27, 5), (33, 5), (30 + {w1 / 2!r}, 25), (30 - {w1 / 2!r}, 25), align=None)\n"
    "shape = shape + extrude(sec, amount=60)\n",
)

# ---- errors ----
TOP = "  plane top from=plane.XY offset=5 mm\n  plane mid from=plane.XZ offset=-30 mm\n"
WEB = "  sketch w on plate.cap_end {\n    line l start=(20 mm, 30 mm) end=(80 mm, 30 mm)\n  }\n"
diag("rib_err_turns_back", "A centerline that turns back",
     PLATE_SRC + TOP + "  sketch s on mid {\n    arc a center=(50 mm, 30 mm) start=(70 mm, 30 mm) end=(40 mm, 30 mm - 10 mm * sqrt(3))\n  }\n"
     "  rib r profile=s thickness=4 mm direction=-Z to=top\n",
     "E5002", "rib r", "The arc passes x = 30 and comes back to x = 40: it turns back along the direction.")
diag("rib_err_crosses_foot", "A centerline below its foot",
     PLATE_SRC + TOP + "  sketch s on mid {\n    line l start=(20 mm, 15 mm) end=(80 mm, 2 mm)\n  }\n"
     "  rib r profile=s thickness=4 mm direction=-Z to=top\n",
     "E5002", "rib r", "The line dips below z = 5, the foot.")
diag("rib_err_closed", "A closed centerline along a direction",
     PLATE_SRC + TOP + "  sketch s on mid {\n    circle c center=(50 mm, 20 mm) r=5 mm\n  }\n"
     "  rib r profile=s thickness=4 mm direction=-Z to=top\n",
     "E5002", "rib r", "A rib along a direction needs an open chain.")
diag("rib_err_tight_arc", "A web around an arc tighter than half its thickness",
     PLATE_SRC + "  sketch w on plate.cap_end {\n    arc a center=(50 mm, 30 mm) start=(52 mm, 30 mm) end=(48 mm, 30 mm)\n  }\n"
     "  rib r profile=w thickness=6 mm thicken=normal reach=10 mm\n",
     "E5001", "rib r", "The arc's radius 2 does not exceed half the thickness, 3.")
diag("rib_err_overlap", "A web that overlaps itself",
     PLATE_SRC + "  sketch w on plate.cap_end {\n    line a start=(20 mm, 20 mm) end=(80 mm, 20 mm)\n"
     "    line b start=(80 mm, 20 mm) end=(80 mm, 24 mm)\n    line c start=(80 mm, 24 mm) end=(20 mm, 24 mm)\n  }\n"
     "  rib r profile=w thickness=6 mm thicken=normal reach=10 mm\n",
     "E5002", "rib r", "The bands of the first and third lines, 4 apart, overlap: 6 thick needs 6 apart.")
diag("rib_err_modes", "A web with a direction",
     PLATE_SRC + WEB + "  rib r profile=w thickness=4 mm direction=+X thicken=normal reach=10 mm\n",
     "E5001", "rib r", "direction= and thicken=normal exclude each other.")
diag("rib_err_thicken", "An unknown thicken= value",
     PLATE_SRC + WEB + "  rib r profile=w thickness=4 mm thicken=plane reach=10 mm\n",
     "E2501", "rib r", "normal is the only value of thicken=.")
diag("rib_err_no_end", "A web without an end",
     PLATE_SRC + WEB + "  rib r profile=w thickness=4 mm thicken=normal\n",
     "E5001", "rib r", "A web needs reach= or to=.")
diag("rib_err_zero_reach", "A web of no height",
     PLATE_SRC + WEB + "  rib r profile=w thickness=4 mm thicken=normal reach=0 mm\n",
     "E5001", "rib r", "reach= is not zero.")
diag("rib_err_draft_angle", "A draft of 90 deg",
     PLATE_SRC + WEB + "  rib r profile=w thickness=4 mm thicken=normal reach=10 mm draft=90 deg\n",
     "E5001", "rib r", "The draft lies between 0 and 90 deg.")
diag("rib_err_draft_closes", "A draft that closes the web",
     PLATE_SRC + WEB + "  rib r profile=w thickness=2 mm thicken=normal reach=20 mm draft=5 deg\n",
     "E5001", "rib r", "20 tan 5 deg = 1.75 exceeds the half thickness 1: the sides meet inside the web.")
diag("rib_err_version", "thicken= under format 0.1",
     PLATE_SRC + WEB + "  rib r profile=w thickness=4 mm thicken=normal reach=10 mm\n",
     "E5001", "rib r", "thicken= is format 0.2.", version="0.1")
diag("rib_err_arc_version", "An arc centerline under format 0.1",
     PLATE_SRC + TOP + "  sketch s on mid {\n    arc a start=(65 mm, 25 mm) end=(35 mm, 25 mm) through=(50 mm, 30 mm)\n  }\n"
     "  rib r profile=s thickness=4 mm direction=-Z to=top\n",
     "E5001", "rib r", "A centerline with an arc is format 0.2.", version="0.1")
