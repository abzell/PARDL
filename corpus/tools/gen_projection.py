#!/usr/bin/env python3
"""Corpus cases for projected geometry in sketches (spec/projection.md): sketch_project and prj_*.

Each valid case projects edges or the silhouette of a curved face onto a sketch plane and builds from
the pieces. The expected measures are computed here in closed form, or by Gauss-Legendre quadrature
where a section varies along an axis (the cone), from the geometry the chapter defines: a tilted circle
projects to an ellipse with semi-axes r and r |a . n|, a cylinder's silhouette is two generators, a
cone's two generators from the apex, a sphere's a great circle, a torus's two circles. Every case is
asserted against build123d, which builds the solids from boxes, cylinders, cones, spheres, tori,
ellipses and Bezier edges directly. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_projection.py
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


def _topology_rule():
    """The counting rule of corpus/README.md § Topology, as gen_primitives.py gives it to its reference
    models (read from its source, so that importing it does not run that generator)."""
    import ast
    with open(os.path.join(os.path.dirname(__file__), "gen_primitives.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "TOPOLOGY_RULE":
            return ast.literal_eval(node.value)
    sys.exit("gen_primitives.py has no TOPOLOGY_RULE")


TOPOLOGY_RULE = _topology_rule()

REF_TAIL = TOPOLOGY_RULE + (
    "shape = shape.clean()\n"
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "from OCP.BRepAdaptor import BRepAdaptor_Surface\n"
    "from OCP.GeomAbs import GeomAbs_SurfaceOfExtrusion, GeomAbs_Ellipse\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)\n"
    "# OCCT's adaptive area integration is wrong on a surface extruded from an ellipse (by about 2e-4);\n"
    "# its Gauss integration is right to about 3e-7 there\n"
    "for _f in shape.faces():\n"
    "    _s, _g = BRepAdaptor_Surface(_f.wrapped), GProp_GProps()\n"
    "    if _s.GetType() == GeomAbs_SurfaceOfExtrusion and _s.BasisCurve().GetType() == GeomAbs_Ellipse:\n"
    "        BRepGProp.SurfaceProperties_s(_f.wrapped, _g)\n"
    "    else:\n"
    "        BRepGProp.SurfaceProperties_s(_f.wrapped, _g, 1e-12)\n"
    "    _a.Add(_g)\n"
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
    '    "topology": {k: v for k, v in topology(shape).items() if k in ("solids", "faces")},\n'
    "}))\n"
)

XS, WS = np.polynomial.legendre.leggauss(60)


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


class Mass:
    """Volume, area and first moments, added and taken away piece by piece."""

    def __init__(self):
        self.v, self.a, self.m = 0.0, 0.0, np.zeros(3)

    def add(self, vol, centroid):
        self.v += vol
        self.m += vol * np.array(centroid, float)

    def com(self):
        return [float(x) for x in self.m / self.v]


def check(name, m, lo, hi, faces, ref, rtol=1e-9):
    got = run_reference(ref)
    if abs(got["volume_mm3"] - m.v) > rtol * m.v:
        sys.exit(f"{name}: volume {m.v} vs build123d {got['volume_mm3']}")
    if abs(got["area_mm2"] - m.a) > rtol * m.a:
        sys.exit(f"{name}: area {m.a} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"],
                    m.com() + list(lo) + list(hi)):
        if abs(a - b) > 1e-6:
            sys.exit(f"{name}: centre or box {m.com(), lo, hi} vs build123d {got}")
    if got["topology"] != {"solids": 1, "faces": faces}:
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")


def measures(m, lo, hi):
    return {"volume_mm3": m.v, "area_mm2": m.a, "center_of_mass_mm": m.com(),
            "bbox_min_mm": [float(x) for x in lo], "bbox_max_mm": [float(x) for x in hi]}


def valid(name, title, body, note, m, lo, hi, faces, ref, sweeps=(), rtol=1e-9):
    """`sweeps`: (set, mass, lo, hi, reference) for further parameter sets, each checked too."""
    check(name, m, lo, hi, faces, ref, rtol)
    expected = {"note": note, "codes": [], **measures(m, lo, hi),
                "topology": {"solids": 1, "faces": faces}}
    if sweeps:
        expected["sweeps"] = []
        for st, sm, slo, shi, sref in sweeps:
            check(f"{name} {st}", sm, slo, shi, faces, sref)
            expected["sweeps"].append({"set": st, **measures(sm, slo, shi)})
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at, note, version="0.2", fails=True):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": fails, "note": note}, indent=2) + "\n")
    print("wrote", name)


def segment(r, d):
    """Area of the part of a disk of radius r beyond a chord at distance d from its center, and the
    distance of that part's centroid from the center."""
    c = 2 * math.sqrt(r * r - d * d)
    a = r * r * math.acos(d / r) - d * math.sqrt(r * r - d * d)
    return a, c ** 3 / (12 * a)


def ellipse_perimeter(a, b):
    return gl(lambda t: math.hypot(a * math.sin(t), b * math.cos(t)), 0, 2 * PI)


# 1. sketch_project: a boss on a slotted plate, kept 7 mm inside the plate's rounded end by a
# construction circle tangent to the projected end arc; a sweep of the plate's length moves it
def slot_boss(span):
    m = Mass()
    plate = 40 * span + PI * 400
    m.add(plate * 10, (span / 2, 0, 5))
    m.a += 2 * plate + 10 * (2 * span + 40 * PI)
    m.add(PI * 64 * 15, (span - 7, 0, 17.5))
    m.a += 2 * PI * 8 * 15
    return m, (-20, -20, 0), (span + 20, 20, 25)


def slot_ref(span):
    return (f"plate = extrude(SlotCenterToCenter({span}, 40).moved(Location(({span / 2}, 0, 0))), 10)\n"
            f"boss = Pos({span - 7}, 0, 10) * Cylinder(8, 15, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "shape = plate + boss\n")


m1, lo1, hi1 = slot_boss(60)
m2, lo2, hi2 = slot_boss(80)
valid(
    "sketch_project", "A boss kept inside a plate's rounded end",
    "  param len = 60 mm\n"
    "  sketch base on plane.XY {\n"
    "    slot s start=(0 mm, 0 mm) end=(len, 0 mm) w=40 mm\n"
    "    constrain fix(s.start)\n"
    "    constrain fix(s.end)\n"
    "  }\n"
    "  extrude plate from base.s distance=10 mm\n"
    "  sketch top on plate.cap_end {\n"
    "    project rim edges=[edge(plate.cap_end & plate.side(base.s.end_cap))]\n"
    "    circle clear center=(len - 10 mm, 0 mm) r=13 mm construction\n"
    "    circle boss center=(len - 10 mm, 0 mm) r=8 mm\n"
    "    constrain concentric(clear, boss)\n"
    "    constrain tangent(clear, rim)\n"
    "    constrain horizontal(boss.center, rim.center)\n"
    "  }\n"
    "  extrude post from top.boss distance=15 mm\n",
    "The plate is a slot of width 40 from (0, 0) to (len, 0), 10 thick. Its top's edge along the round "
    "end projects onto the top's own plane as the arc of radius 20 about (len, 0). The construction "
    "circle of radius 13 is tangent to it inside (its starting center is 10 from the arc's, nearer 7 "
    "than 33), so the boss of radius 8 stands at (len - 7, 0), 15 high. The sweep moves the end, and "
    "the boss follows it.",
    m1, lo1, hi1, 8, slot_ref(60),
    sweeps=[({"len": "80 mm"}, m2, lo2, hi2, slot_ref(80))],
)

# 2. prj_ellipse: a boss on a slope of 3:4; its top circle projects onto plane.XY as an ellipse with
# semi-axes 10 (along Y, the projection of a x n) and 10 * 4/5, which a pocket cuts from below
m = Mass()
wedge = [(0, 0), (60, 0), (60, 5), (0, 50)]
area = 0.5 * sum(wedge[i][0] * wedge[(i + 1) % 4][1] - wedge[(i + 1) % 4][0] * wedge[i][1] for i in range(4))
cx = sum((wedge[i][0] + wedge[(i + 1) % 4][0]) * (wedge[i][0] * wedge[(i + 1) % 4][1] - wedge[(i + 1) % 4][0] * wedge[i][1])
         for i in range(4)) / (6 * area)
cz = sum((wedge[i][1] + wedge[(i + 1) % 4][1]) * (wedge[i][0] * wedge[(i + 1) % 4][1] - wedge[(i + 1) % 4][0] * wedge[i][1])
         for i in range(4)) / (6 * area)
assert abs(area - 1650) < 1e-9
m.add(area * 50, (cx, 0, cz))
m.a += 2 * area + 50 * (60 + 5 + 75 + 50)
# the slope's frame: n = (0.6, 0, 0.8), origin 40 n = (24, 0, 32); the boss is 10 long along n
m.add(PI * 100 * 10, (24 + 5 * 0.6, 0, 32 + 5 * 0.8))
m.a += 2 * PI * 10 * 10
m.add(-PI * 10 * 8 * 4, (30, 0, 2))
m.a += 4 * ellipse_perimeter(10, 8)
valid(
    "prj_ellipse", "A tilted circle projected as an ellipse",
    "  sketch side on plane.XZ {\n"
    "    line a start=(0 mm, 0 mm) end=(60 mm, 0 mm)\n"
    "    line b start=a.end end=(60 mm, 5 mm)\n"
    "    line c start=b.end end=(0 mm, 50 mm)\n"
    "    line d start=c.end end=a.start\n"
    "    constrain fix(a.start)\n"
    "    constrain fix(a.end)\n"
    "    constrain fix(b.end)\n"
    "    constrain fix(c.end)\n"
    "  }\n"
    "  extrude wedge from side distance=50 mm symmetric\n"
    "  sketch pad on wedge.side(side.c) {\n"
    "    circle c center=(0 mm, 0 mm) r=10 mm\n"
    "    constrain fix(c.center)\n"
    "  }\n"
    "  extrude boss from pad.c distance=10 mm\n"
    "  sketch low on plane.XY {\n"
    "    project rim edges=boss.cap_end profile\n"
    "  }\n"
    "  extrude pocket from low distance=4 mm op=subtract\n",
    "A wedge 50 wide whose top falls 3 in 4 carries a boss of radius 10, 10 long along the slope's "
    "normal n = (0.6, 0, 0.8) from the face frame's origin (24, 0, 32). The boss's top circle, about "
    "(30, 0, 40) with axis n, projects onto plane.XY as the ellipse about (30, 0) with semi-axes 10 along "
    "Y and 8 along X (r |a . n| = 10 * 0.8). With `profile` it is the profile of a pocket 4 deep cut "
    "from the wedge's bottom. Its wall's area is 4 times the ellipse's perimeter.",
    m, (0, -25, 0), (60, 25, 50), 10,
    "wedge = extrude(Face(Wire.make_polygon([Vector(0, 0, 0), Vector(60, 0, 0), Vector(60, 0, 5),\n"
    "                                         Vector(0, 0, 50)], close=True)), amount=25, dir=(0, 1, 0), both=True)\n"
    "boss = Solid.make_cylinder(10, 10, Plane(origin=(24, 0, 32), z_dir=(0.6, 0, 0.8)))\n"
    "ell = Face(Wire([Edge.make_ellipse(10, 8, Plane(origin=(30, 0, 0), x_dir=(0, 1, 0), z_dir=(0, 0, 1)))]))\n"
    "pocket = Solid.extrude(ell, Vector(0, 0, 4))\n"
    "shape = wedge + boss - pocket\n",
    rtol=1e-8,  # the reference's Gauss area of the elliptic wall is good to about 3e-7 of that face
)

# 3. prj_silhouette_rod: a rod of radius 10 along X at z = 16; its silhouette seen from +Z is the
# two lines y = -10 and y = 10 from x = 0 to 40, closed by two lines into a pad 8 high
m = Mass()
seg_a, seg_d = segment(10, 8)  # the rod's section below z = 8, inside the pad
section = 160 + 100 * PI - seg_a
moment_z = 160 * 4 + 100 * PI * 16 - seg_a * (16 - seg_d)
m.add(40 * section, (20, 0, moment_z / section))
below = 2 * math.acos(0.8)
perimeter = 20 + 8 + 8 + 4 + 4 + 10 * (2 * PI - below)
m.a += 2 * section + 40 * perimeter
valid(
    "prj_silhouette_rod", "A pad under a rod's outline",
    "  sketch rs on plane.YZ {\n"
    "    circle c center=(0 mm, 16 mm) r=10 mm\n"
    "    constrain fix(c.center)\n"
    "  }\n"
    "  extrude rod from rs.c distance=40 mm\n"
    "  sketch base on plane.XY {\n"
    "    project s edges=[rod.side(rs.c)] mode=silhouette profile\n"
    "    line a start=s.start0 end=s.start1\n"
    "    line b start=s.end0 end=s.end1\n"
    "  }\n"
    "  extrude pad from base distance=8 mm\n",
    "The rod's axis (along X at z = 16) is perpendicular to the sketch normal, so its silhouette is the "
    "two generators through the axis moved by 10 along +-(a x n) = -+Y, from x = 0 to 40. Sorted by their "
    "first points (0, -10) and (0, 10) they are e0 and e1; the lines a and b close them into the "
    "rectangle under the rod. The pad, 8 high, meets the rod below z = 8: the union's section is the "
    "rectangle and the disk less the disk's segment below the chord 8 from its center.",
    m, (0, -10, 0), (40, 10, 26), 8,
    "rod = Solid.make_cylinder(10, 40, Plane(origin=(0, 0, 16), z_dir=(1, 0, 0)))\n"
    "pad = Box(40, 20, 8, align=(Align.MIN, Align.CENTER, Align.MIN))\n"
    "shape = rod + pad\n",
)

# 4. prj_silhouette_cone: a cone with its apex at (0, 0, 12), axis +X, radius 10 at x = 40; seen from
# +Z its silhouette is the two lines from the apex to (40, -10) and (40, 10); a triangular pad 6 high
TA = 0.25  # tan of the half angle
cos_a = 4 / math.sqrt(17)


def cone_slice(x):
    """The cone's section at x below z = 6: its area, centroid z and the width of its top chord."""
    r = TA * x
    if r <= 6:
        return 0.0, 0.0, 0.0
    a, dd = segment(r, 6)
    return a, 12 - dd, 2 * math.sqrt(r * r - 36)


# substitution x = 24 + 16 s^2 keeps the integrands smooth where the segment starts
def over(f):
    return gl(lambda s: f(24 + 16 * s * s) * 32 * s, 0, 1)


ov = over(lambda x: cone_slice(x)[0])
ov_x = over(lambda x: x * cone_slice(x)[0])
ov_z = over(lambda x: cone_slice(x)[0] * cone_slice(x)[1])
top_cut = over(lambda x: cone_slice(x)[2])
lateral_cut = over(lambda x: 2 * math.acos(6 / (TA * x)) * TA * x / cos_a)
m = Mass()
m.add(2400, (40 * 2 / 3, 0, 3))
m.add(PI * 100 * 40 / 3, (30, 0, 12))
m.v -= ov
m.m -= np.array([ov_x, 0, ov_z])
end_seg, _ = segment(10, 6)
m.a += 400 + (400 - top_cut) + 2 * math.sqrt(40 ** 2 + 10 ** 2) * 6 + (120 + 100 * PI - end_seg)
m.a += PI * 10 * math.sqrt(40 ** 2 + 10 ** 2) - lateral_cut
valid(
    "prj_silhouette_cone", "A pad under a cone's outline",
    "  axis ca through=[(0 mm, 0 mm, 12 mm), (40 mm, 0 mm, 12 mm)]\n"
    "  sketch cs on plane.XZ {\n"
    "    line a start=(0 mm, 12 mm) end=(40 mm, 12 mm)\n"
    "    line b start=a.end end=(40 mm, 22 mm)\n"
    "    line c start=b.end end=a.start\n"
    "    constrain fix(a.start)\n"
    "    constrain fix(a.end)\n"
    "    constrain fix(b.end)\n"
    "  }\n"
    "  revolve cone from cs axis=ca\n"
    "  sketch base on plane.XY {\n"
    "    project s edges=[cone.side(cs.c)] mode=silhouette profile\n"
    "    line a start=s.end0 end=s.end1\n"
    "  }\n"
    "  extrude pad from base distance=6 mm\n",
    "The cone's axis a = +X is perpendicular to n = +Z, so cos phi = tan(alpha) (n . a) / |n - (n . a) a| "
    "= 0 and the silhouette is the two generators in the directions cos(alpha) a -+ sin(alpha) Y: the lines "
    "from the apex (0, 0) to (40, -10) and (40, 10). Both start at the apex; the end breaks the tie, so "
    "e0 ends at (40, -10). Closed by a line they bound the pad, 6 high. The cone dips below z = 6 where "
    "its radius x/4 exceeds 6; that part, a disk segment at each x, is integrated along x.",
    m, (0, -10, 0), (40, 10, 22), 6,
    "cone = Solid.make_cone(0, 10, 40, Plane(origin=(0, 0, 12), z_dir=(1, 0, 0)))\n"
    "pad = extrude(Face(Wire.make_polygon([Vector(0, 0, 0), Vector(40, -10, 0), Vector(40, 10, 0)], close=True)), 6)\n"
    "shape = cone + pad\n",
)

# 5. prj_silhouette_ball: a ball of radius 12 on a post of radius 5; the ball's silhouette from +Z is
# the circle of radius 12, the profile of a foot 4 high
m = Mass()
s119 = math.sqrt(119)
ps = 2 * PI / 3 * (144 ** 1.5 - 119 ** 1.5)  # the post inside the ball
ps_z = gl(lambda r: 2 * PI * r * (900 - (30 - math.sqrt(144 - r * r)) ** 2) / 2, 0, 5)
m.add(144 * PI * 4, (0, 0, 2))
m.add(25 * PI * 30, (0, 0, 15))
m.add(4 / 3 * PI * 1728, (0, 0, 30))
m.add(-25 * PI * 4, (0, 0, 2))
m.v -= ps
m.m[2] -= ps_z
m.a += 144 * PI + 2 * PI * 12 * 4 + PI * (144 - 25) + 2 * PI * 5 * (30 - s119 - 4)
m.a += 4 * PI * 144 - 2 * PI * 12 * (12 - s119)
valid(
    "prj_silhouette_ball", "A foot under a ball's outline",
    "  sketch ps on plane.XY {\n"
    "    circle c center=(0 mm, 0 mm) r=5 mm\n"
    "    constrain fix(c.center)\n"
    "  }\n"
    "  extrude post from ps.c distance=30 mm\n"
    "  sketch bs on plane.XZ {\n"
    "    arc a center=(0 mm, 30 mm) start=(0 mm, 18 mm) end=(0 mm, 42 mm)\n"
    "    line l start=a.end end=a.start\n"
    "    constrain fix(a.center)\n"
    "    constrain fix(a.start)\n"
    "    constrain fix(a.end)\n"
    "  }\n"
    "  revolve ball from bs axis=axis.Z\n"
    "  sketch foot on plane.XY {\n"
    "    project rim edges=[ball.side(bs.a)] mode=silhouette profile\n"
    "  }\n"
    "  extrude base from foot distance=4 mm\n",
    "A ball of radius 12 about (0, 0, 30) on a post of radius 5. The ball's silhouette from +Z is its "
    "great circle in the plane z = 30, which lies on the face: the circle of radius 12 about (0, 0). As a "
    "profile it makes a foot 4 high. The post's part inside the ball is the integral of "
    "sqrt(144 - rho^2) over the post's disk.",
    m, (-12, -12, 0), (12, 12, 42), 5,
    "post = Cylinder(5, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "ball = Pos(0, 0, 30) * Sphere(12)\n"
    "foot = Cylinder(12, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape = post + ball + foot\n",
)

# 6. prj_silhouette_torus: a ring (major radius 20, minor 4, about Z at z = 5); seen along its axis
# the silhouette is the circles of radius 24 and 16, an annulus that a plate 3 high fills
m = Mass()
seg_a, seg_d = segment(4, 2)  # the tube's section below z = 3
m.add(PI * (576 - 256) * 3, (0, 0, 1.5))
m.add(2 * PI ** 2 * 20 * 16, (0, 0, 5))
m.add(-2 * PI * 20 * seg_a, (0, 0, 5 - seg_d))
rho = math.sqrt(12)
m.a += 320 * PI + 2 * PI * 24 * 3 + 2 * PI * 16 * 3 + (320 * PI - PI * ((20 + rho) ** 2 - (20 - rho) ** 2))
m.a += 4 * PI ** 2 * 20 * 4 - 2 * PI * 20 * 4 * (2 * PI / 3)
valid(
    "prj_silhouette_torus", "A plate under a ring's outline",
    "  sketch ts on plane.XZ {\n"
    "    circle c center=(20 mm, 5 mm) r=4 mm\n"
    "    constrain fix(c.center)\n"
    "  }\n"
    "  revolve ring from ts.c axis=axis.Z\n"
    "  sketch foot on plane.XY {\n"
    "    project rims edges=[ring.side(ts.c)] mode=silhouette profile\n"
    "  }\n"
    "  extrude plate from foot distance=3 mm\n",
    "The torus's axis is parallel to n, so its silhouette is the circles of radius R + r = 24 and "
    "R - r = 16 in its middle plane. Both are centered at the origin; the radius orders them (e0 is the "
    "inner). As a profile they bound an annulus, extruded 3 high. The tube dips below z = 3 by a disk "
    "segment, which Pappus's theorem revolves about the axis at radius 20.",
    m, (-24, -24, 0), (24, 24, 9), 6,
    "ring = Torus(20, 4).moved(Location((0, 0, 5)))\n"
    "plate = Cylinder(24, 3, align=(Align.CENTER, Align.CENTER, Align.MIN)) - "
    "Cylinder(16, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape = ring + plate\n",
)

# 7. prj_spline: the top edge of a plate's curved side (a quadratic Bezier from (60, 30) over
# (30, 50) to (0, 30)) projected onto the plate's bottom plane as a curve; with a line it bounds a step
# cut 4 deep under the hump
m = Mass()
hump = 2 / 3 * 60 * 10
m.add(60 * 30 * 10, (30, 15, 5))
m.add(hump * 10, (30, 30 + 0.4 * 10, 5))
p0, p1, p2 = np.array([60.0, 30.0]), np.array([30.0, 50.0]), np.array([0.0, 30.0])
bez = gl(lambda s: float(np.linalg.norm(2 * (1 - s) * (p1 - p0) + 2 * s * (p2 - p1))))
m.a += 2 * (1800 + hump) + 10 * (60 + 30 + 30 + bez)
m.add(-hump * 4, (30, 34, 2))
m.a += 60 * 4 - 4 * bez
valid(
    "prj_spline", "A curved edge projected as a curve",
    "  sketch base on plane.XY {\n"
    "    line a start=(0 mm, 0 mm) end=(60 mm, 0 mm)\n"
    "    line b start=a.end end=(60 mm, 30 mm)\n"
    "    spline sp points=[(60 mm, 30 mm), (30 mm, 50 mm), (0 mm, 30 mm)]\n"
    "    line d start=(0 mm, 30 mm) end=a.start\n"
    "    constrain fix(a.start)\n"
    "    constrain fix(a.end)\n"
    "    constrain fix(b.end)\n"
    "    constrain fix(sp.p0)\n"
    "    constrain fix(sp.p1)\n"
    "    constrain fix(sp.p2)\n"
    "    constrain fix(d.start)\n"
    "  }\n"
    "  extrude plate from base distance=10 mm\n"
    "  sketch under on plane.XY {\n"
    "    project top edges=[edge(plate.cap_end & plate.side(base.sp))] profile\n"
    "    line l start=top.start end=top.end\n"
    "  }\n"
    "  extrude step from under distance=4 mm op=subtract\n",
    "The plate's curved side is a quadratic Bezier (a spline of three control points) rising to y = 40. "
    "Its top edge projects onto plane.XY as the same curve: a curve piece, running from its end that comes "
    "first by x, (0, 30). The line from its start to its end closes it: the parabolic segment of area "
    "2/3 * 60 * 10 with its centroid at y = 30 + 2/5 * 10, cut 4 deep from below.",
    m, (0, 0, 0), (60, 40, 10), 8,
    "base = Face(Wire([Edge.make_line((0, 0), (60, 0)), Edge.make_line((60, 0), (60, 30)),\n"
    "                  Edge.make_bezier(Vector(60, 30), Vector(30, 50), Vector(0, 30)),\n"
    "                  Edge.make_line((0, 30), (0, 0))]))\n"
    "plate = extrude(base, 10)\n"
    "hump = Face(Wire([Edge.make_bezier(Vector(60, 30), Vector(30, 50), Vector(0, 30)),\n"
    "                  Edge.make_line((0, 30), (60, 30))]))\n"
    "shape = plate - extrude(hump, 4)\n",
)

# --- errors ---------------------------------------------------------------------------------------
BLOCK = ("  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n"
         "    constrain fix(r.bottom_left)\n  }\n  extrude base from s.r distance=20 mm\n")
ROD = ("  sketch rs on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=10 mm\n    constrain fix(c.center)\n  }\n"
       "  extrude rod from rs.c distance=40 mm symmetric\n")

diag("prj_err_mode", "An unknown projection mode",
     BLOCK + "  sketch u on base.cap_end {\n    project p edges=base.cap_end mode=outline\n  }\n",
     "E2501", "mode=outline", "edges and silhouette are the only modes (spec/projection.md § The statement).")
diag("prj_err_kind", "A datum plane projected",
     BLOCK + "  plane d from=plane.XY offset=5 mm\n  sketch u on base.cap_end {\n    project p edges=d\n  }\n",
     "E3005", "project p", "A projection takes edges and faces of the part, not a datum (spec/projection.md "
     "§ The statement).")
diag("prj_err_silhouette_edge", "The silhouette of an edge",
     BLOCK + "  sketch u on base.cap_end {\n"
     "    project p edges=[edge(base.cap_end & base.side(s.r.top))] mode=silhouette\n  }\n",
     "E3005", "project p", "With mode=silhouette every reference must be a face (spec/projection.md § The "
     "statement).")
diag("prj_err_plane", "The silhouette of a plane",
     BLOCK + "  sketch u on plane.XY {\n    project p edges=base.side(s.r.top) mode=silhouette\n  }\n",
     "E5002", "project p", "A plane has no silhouette (spec/projection.md § Silhouettes).")
diag("prj_err_cone_axis", "A cone seen along its axis",
     "  sketch cs on plane.XZ {\n    line a start=(0 mm, 0 mm) end=(10 mm, 0 mm)\n"
     "    line b start=a.end end=(0 mm, 20 mm)\n    line c start=b.end end=a.start\n"
     "    constrain fix(a.start)\n    constrain fix(a.end)\n    constrain fix(b.end)\n  }\n"
     "  revolve cone from cs axis=axis.Z\n"
     "  sketch u on plane.XY {\n    project p edges=cone.side(cs.b) mode=silhouette\n  }\n",
     "E5002", "project p", "Along its axis a cone's normal is never perpendicular to n: |cos phi| = "
     "tan(alpha) / 0 exceeds 1 (spec/projection.md § Silhouettes).")
diag("prj_err_torus", "A torus seen across its axis",
     "  sketch ts on plane.XY {\n    circle c center=(0 mm, 20 mm) r=4 mm\n    constrain fix(c.center)\n  }\n"
     "  revolve ring from ts.c axis=axis.X\n"
     "  sketch u on plane.XY {\n    project p edges=ring.side(ts.c) mode=silhouette\n  }\n",
     "E5002", "project p", "Only a torus seen along its axis has a silhouette of circles (spec/projection.md "
     "§ Silhouettes).")
diag("prj_err_miss", "A silhouette that misses the face",
     "  sketch bs on plane.XZ {\n    arc a center=(0 mm, 0 mm) start=(5 mm, 12 mm) end=(0 mm, 13 mm)\n"
     "    line l start=a.end end=(0 mm, 0 mm)\n    line m start=l.end end=a.start\n"
     "    constrain fix(a.center)\n    constrain fix(a.start)\n    constrain fix(a.end)\n  }\n"
     "  revolve cap from bs axis=axis.Z\n"
     "  sketch u on plane.XY {\n    project p edges=cap.side(bs.a) mode=silhouette\n  }\n",
     "E5002", "project p", "The sphere's great circle normal to Z lies at z = 0; the face is the cap above "
     "asin(12/13) of latitude and does not reach it (spec/projection.md § Silhouettes).")
diag("prj_err_twice", "A curve traced twice",
     ROD + "  sketch hs on plane.XY {\n    circle c center=(0 mm, 0 mm) r=5 mm\n    constrain fix(c.center)\n  }\n"
     "  extrude bore from hs.c distance=30 mm op=subtract symmetric\n"
     "  sketch u on plane.XZ {\n    project p edges=[edge(rod.side(rs.c) & bore.side(hs.c))#1]\n  }\n",
     "E5002", "project p", "Where the bore meets the rod the edge is a saddle: x^2 + y^2 = 25 with "
     "y^2 + z^2 = 100. Seen along Y, its points (x, y) and (x, -y) fall together, so the projection passes "
     "through each point twice (spec/projection.md § Projecting an edge).")
diag("prj_err_construction", "A projection marked construction",
     BLOCK + "  sketch u on base.cap_end {\n    project p edges=base.cap_end construction\n  }\n",
     "E4001", "project p", "Projected geometry is construction unless `profile` (spec/projection.md § The "
     "statement).")
diag("prj_err_conflict", "A dimension on a projected circle",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n    constrain fix(c.center)\n  }\n"
     "  extrude disk from s.c distance=10 mm\n"
     "  sketch u on disk.cap_end {\n    project rim edges=disk.cap_end\n    constrain radius(rim) = 5 mm\n  }\n",
     "E4101", "constrain radius", "The projected rim is fixed at radius 20 (spec/projection.md § Referring "
     "to the pieces).")
diag("prj_warn_redundant", "A projected center fixed again",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n    constrain fix(c.center)\n  }\n"
     "  extrude disk from s.c distance=10 mm\n"
     "  sketch u on disk.cap_end {\n    project rim edges=disk.cap_end\n    constrain fix(rim.center)\n  }\n",
     "W4102", "fix(rim.center)", "Projected geometry has no degrees of freedom: fixing it adds nothing "
     "(spec/projection.md § Referring to the pieces).", fails=False)
diag("prj_err_role", "A piece the projection does not have",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n    constrain fix(c.center)\n  }\n"
     "  extrude disk from s.c distance=10 mm\n"
     "  sketch u on disk.cap_end {\n    project rim edges=disk.cap_end\n"
     "    line l start=rim.center end=(5 mm, 5 mm)\n    constrain fix(l.end)\n"
     "    constrain on_curve(l.end, rim.e1)\n  }\n",
     "E4003", "on_curve", "The cap's boundary is one circle: the projection has only e0 (spec/projection.md "
     "§ Referring to the pieces).")
diag("prj_err_after", "A projection of a later feature",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n    constrain fix(c.center)\n  }\n"
     "  extrude disk from s.c distance=10 mm\n"
     "  sketch u on disk.cap_end {\n    project p edges=[lid.cap_end]\n  }\n"
     "  extrude lid from s.c distance=12 mm\n",
     "E2103", "project p", "A projection sees the part as built by the features before its sketch; "
     "a later feature is a name used before its declaration (spec/projection.md § When a sketch is solved).")
diag("prj_err_version", "A projection mode under format 0.1",
     BLOCK + "  sketch u on base.cap_end {\n    project p edges=base.cap_end mode=edges\n  }\n",
     "E5001", "mode=edges", "mode= is format 0.2 (spec/projection.md § The statement).", version="0.1")
