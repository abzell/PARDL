#!/usr/bin/env python3
"""Corpus cases for fillets (spec/features.md § Fillet geometry, spec/fillets.md): feat_fillet_variable,
feat_fillet_faces and fil_* cases.

A round along a straight edge between two faces at a right angle has, in every plane normal to the
edge, the section of the corner square of side r less the quarter disk: area (1 - pi/4) r^2, its
centroid c(r) = r (5/6 - pi/4) / (1 - pi/4) from the corner along each face. With the radius r(s)
piecewise linear in the arc length s, the volume, its moments, the strips the faces lose and the area
of the round itself are integrals over s, computed by Gauss-Legendre quadrature on each linear piece
(exact for the polynomials, to rounding for the round's area). A face blend and a full round remove or
add a prism over a region of lines and an arc, measured in closed form. Every case is asserted
against build123d: variable fillets built by OpenCASCADE from the radius at many stations, oriented by
the start rule; blends and rounds by the fillets or regions they equal. Invalid cases give the code
and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_fillets.py
"""
import json
import math
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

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

# a variable fillet in the independent model: OpenCASCADE interpolates the radius through stations, so
# many stations of the piecewise-linear law make it linear to rounding
VAR_FILLET = (
    "from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet\n"
    "from OCP.OCP.collections import Array1_gp_Pnt2d\n"
    "from OCP.gp import gp_Pnt2d\n"
    "from OCP.BRep import BRep_Tool\n"
    "from OCP.TopExp import TopExp\n"
    "def var_fillet(shape, edge, start, law, n=3201):\n"
    "    # the kernel's spine starts at the edge's first vertex, its orientation in the shape ignored\n"
    "    p = BRep_Tool.Pnt_s(TopExp.FirstVertex_s(edge.wrapped, False))\n"
    "    flip = (p.X() - start[0]) ** 2 + (p.Y() - start[1]) ** 2 + (p.Z() - start[2]) ** 2 > 1e-12\n"
    "    arr = Array1_gp_Pnt2d(1, n)\n"
    "    for i in range(n):\n"
    "        t = i / (n - 1)\n"
    "        arr.SetValue(i + 1, gp_Pnt2d(t, law(1 - t if flip else t)))\n"
    "    mk = BRepFilletAPI_MakeFillet(shape.wrapped)\n"
    "    mk.Add(arr, edge.wrapped)\n"
    "    mk.Build()\n"
    "    return Solid(mk.Shape())\n"
)

XS, WS = np.polynomial.legendre.leggauss(40)
K = 1 - PI / 4
CK = (5 / 6 - PI / 4) / K


def gl(f, a, b):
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
    def __init__(self):
        self.v, self.a, self.m = 0.0, 0.0, [0.0, 0.0, 0.0]

    def add(self, vol, centroid):
        self.v += vol
        for i in range(3):
            self.m[i] += vol * centroid[i]

    def addm(self, vol, moment):
        self.v += vol
        for i in range(3):
            self.m[i] += moment[i]

    def com(self):
        return [x / self.v for x in self.m]


JOBS = []


def valid(*args, **kwargs):
    """Queues a valid case; `finish` checks the queued cases side by side and writes them."""
    JOBS.append((args, kwargs))


def finish():
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for job in [pool.submit(write_valid, *a, **k) for a, k in JOBS]:
            job.result()


def write_valid(name, title, body, note, m, lo, hi, faces, ref, version="0.2", rtol=1e-9):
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
        "center_of_mass_mm": [float(x) for x in com], "bbox_min_mm": [float(x) for x in lo],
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


def box(m, lo, hi):
    """A box's volume, centroid and area."""
    s = [hi[i] - lo[i] for i in range(3)]
    m.add(s[0] * s[1] * s[2], [(lo[i] + hi[i]) / 2 for i in range(3)])
    m.a += 2 * (s[0] * s[1] + s[1] * s[2] + s[0] * s[2])


def edge_round(m, start, axis, in1, in2, length, stations):
    """Rounds a straight edge at a right angle: `start` the start point, `axis` the unit direction
    along it, `in1` and `in2` the unit directions into the two faces (along each face, away from the
    edge), `stations` the radius law [(t, r), ...]. Subtracts the round's region and changes the area:
    the faces lose a strip of width r(s), the end faces lose the corner region, the round adds its own
    area."""
    a, u, w = np.array(axis, float), np.array(in1, float), np.array(in2, float)
    p0 = np.array(start, float)
    vol = mom = strips = rarea = 0.0
    mom = np.zeros(3)
    for (t0, r0), (t1, r1) in zip(stations, stations[1:]):
        s0, s1 = t0 * length, t1 * length
        rp = (r1 - r0) / (s1 - s0)

        def r(s, r0=r0, s0=s0, rp=rp):
            return r0 + rp * (s - s0)
        vol += gl(lambda s: K * r(s) ** 2, s0, s1)
        # first moment: the region's centroid is at the corner + c(r) (u + w) + s a
        mom += np.array([gl(lambda s, i=i: K * r(s) ** 2 * (p0[i] + s * a[i] + CK * r(s) * (u[i] + w[i])), s0, s1)
                         for i in range(3)])
        strips += 2 * gl(r, s0, s1)

        # the round: P(s, th) = p0 + s a + r(s) ((1 - sin th) u + (1 - cos th) w), the arc about the
        # centre p0 + s a + r (u + w), touching the face along u at th = 0 and the other at pi/2
        def dA(s, th, r=r, rp=rp):
            rr = r(s)
            ps = a + rp * ((1 - math.sin(th)) * u + (1 - math.cos(th)) * w)
            pt = rr * (-math.cos(th) * u + math.sin(th) * w)
            return float(np.linalg.norm(np.cross(ps, pt)))
        rarea += gl(lambda s: gl(lambda th: dA(s, th), 0, PI / 2), s0, s1)
    m.addm(-vol, -mom)
    m.a += rarea - strips - K * stations[0][1] ** 2 - K * stations[-1][1] ** 2


# --- variable radius ------------------------------------------------------------------------------
BLOCK = ("  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=50 mm h=30 mm\n  }\n"
         "  extrude boss from s.r distance=12 mm\n")
BLOCK_REF = "shape = Box(50, 30, 12, align=(Align.MIN, Align.MIN, Align.MIN))\n"
EDGE_X = "[e for e in shape.edges() if abs(e.center().Y) < 1e-6 and abs(e.center().Z - 12) < 1e-6][0]"
EDGE_Z = "[e for e in shape.edges() if abs(e.center().X - 50) < 1e-6 and abs(e.center().Y - 30) < 1e-6][0]"


def law_code(stations):
    return ("lambda t: float(__import__('numpy').interp(t, " + repr([t for t, _ in stations]) + ", "
            + repr([r for _, r in stations]) + "))")


# 1. format 0.1: r=(2, 5) from the end that sorts first, (0, 0, 12)
m = Mass()
box(m, (0, 0, 0), (50, 30, 12))
edge_round(m, (0, 0, 12), (1, 0, 0), (0, 0, -1), (0, 1, 0), 50, [(0, 2.0), (1, 5.0)])
valid(
    "feat_fillet_variable", "Block with a variable-radius fillet",
    BLOCK + "  fillet taper edges=[edge(boss.cap_end & boss.side(s.r.bottom))] r=(2 mm, 5 mm)\n",
    "One edge rounded with a radius growing linearly from 2 mm at its start to 5 mm at its end. The "
    "start is the end that sorts first by (x, y, z), (0, 0, 12), so the round is narrow at x = 0 and the "
    "centre of mass moves toward it. Each section normal to the edge loses (1 - pi/4) r^2.",
    m, (0, 0, 0), (50, 30, 12), 7,
    VAR_FILLET + BLOCK_REF + f"shape = var_fillet(shape, {EDGE_X}, (0, 0, 12), {law_code([(0, 2.0), (1, 5.0)])})\n",
    version="0.1",
)

# 2. start_at a face and a point
m = Mass()
box(m, (0, 0, 0), (50, 30, 12))
edge_round(m, (50, 0, 12), (-1, 0, 0), (0, 0, -1), (0, 1, 0), 50, [(0, 2.0), (1, 5.0)])
edge_round(m, (50, 30, 12), (0, 0, -1), (-1, 0, 0), (0, -1, 0), 12, [(0, 1.0), (1, 3.0)])
valid(
    "fil_variable_start_at", "Variable fillets started where the model says",
    BLOCK + "  fillet taper edges=[edge(boss.cap_end & boss.side(s.r.bottom))] r=(2 mm, 5 mm) start_at=boss.side(s.r.right)\n"
    "  fillet post edges=[edge(boss.side(s.r.right) & boss.side(s.r.top))] r=(1 mm, 3 mm) start_at=(50 mm, 30 mm, 12 mm)\n",
    "The edge along X starts at the face x = 50 (its end there is nearest), so 2 mm is at x = 50 and 5 mm "
    "at x = 0, the reverse of feat_fillet_variable. The vertical edge at (50, 30) starts at the point "
    "(50, 30, 12): 1 mm at the top, 3 mm at the bottom (without start_at= the bottom would be the start).",
    m, (0, 0, 0), (50, 30, 12), 8,
    VAR_FILLET + BLOCK_REF
    + f"shape = var_fillet(shape, {EDGE_X}, (50, 0, 12), {law_code([(0, 2.0), (1, 5.0)])})\n"
    + f"shape = var_fillet(shape, {EDGE_Z}, (50, 30, 12), {law_code([(0, 1.0), (1, 3.0)])})\n",
)

# 3. a radius list
ST = [(0, 2.0), (0.5, 5.0), (1, 3.0)]
m = Mass()
box(m, (0, 0, 0), (50, 30, 12))
edge_round(m, (0, 0, 12), (1, 0, 0), (0, 0, -1), (0, 1, 0), 50, ST)
valid(
    "fil_variable_points", "A fillet with radii at three stations",
    BLOCK + "  fillet wave edges=[edge(boss.cap_end & boss.side(s.r.bottom))] r=[(0, 2 mm), (0.5, 5 mm), (1, 3 mm)]\n",
    "The radius is 2 mm at the start (x = 0, the end that sorts first), 5 mm halfway and 3 mm at the end, "
    "linear in the arc length between the stations.",
    m, (0, 0, 0), (50, 30, 12), 7,
    VAR_FILLET + BLOCK_REF + f"shape = var_fillet(shape, {EDGE_X}, (0, 0, 12), {law_code(ST)})\n",
    # the kernel's interpolation through the stations rounds the kink at t = 0.5 to about 1e-8
    rtol=1e-8,
)

# 3b. a curved edge: the law is linear in the arc length, not in the curve's parameter
def moments(r):
    """The corner region (the square of side r less the quarter disk) in (u, w), the distances from the
    corner along the two faces: its area and the integrals of u, u^2 and u w, in closed form."""
    # the disk's quarter about (r, r): u = r - a, w = r - b with a, b >= 0 and a^2 + b^2 <= r^2
    q, qa, qaa, qab = PI * r**2 / 4, r**3 / 3, PI * r**4 / 16, r**4 / 8
    return (r * r - q, r**3 / 2 - (r * q - qa), r**4 / 3 - (r * r * q - 2 * r * qa + qaa),
            r**4 / 4 - (r * r * q - 2 * r * qa + qab))


def curved_case(P, H, r0, r1, far):
    """The prism of height H over the region bounded by the quadratic Bezier curve P (its interior on
    the left) and the points `far`, its top edge along the curve rounded with the radius going from r0
    to r1 linearly in the arc length. The end faces are normal to the curve, so the planes normal to
    the edge sweep exactly the round. In (s, u, w), u along the inward normal, the volume element is
    1 - kappa u."""
    P = [np.array(p, float) for p in P]
    d1, d2 = 2 * (P[1] - P[0]), 2 * (P[2] - 2 * P[1] + P[0])

    def C(t):
        return P[0] + t * d1 + t * t * d2 / 2

    def speed(t):
        return float(np.linalg.norm(d1 + t * d2))
    L = gl(speed, 0, 1)

    # the prism: Green's theorem over the curve and the polygon
    a = np.zeros(3)
    ring = [P[2]] + [np.array(p, float) for p in far] + [P[0]]
    for p, q in zip(ring, ring[1:]):
        c = p[0] * q[1] - q[0] * p[1]
        a += [c / 2, (p[0] + q[0]) * c / 6, (p[1] + q[1]) * c / 6]

    def green(t, i):
        (x, y), (dx, dy) = C(t), d1 + t * d2
        c = x * dy - y * dx
        return [c / 2, x * c / 3, y * c / 3][i]
    a += [gl(lambda t, i=i: green(t, i), 0, 1) for i in range(3)]
    m = Mass()
    m.addm(a[0] * H, (a[1] * H, a[2] * H, a[0] * H * H / 2))
    m.a = 2 * a[0] + H * (L + sum(float(np.linalg.norm(q - p)) for p, q in zip(ring, ring[1:])))

    rp = (r1 - r0) / L

    def at(t):
        d = d1 + t * d2
        v = float(np.linalg.norm(d))
        return (C(t), np.array([-d[1], d[0]]) / v, float(d[0] * d2[1] - d[1] * d2[0]) / v**3,
                r0 + rp * gl(speed, 0, t), v)

    def lost(t):
        c, n, k, r, v = at(t)
        m0, mu, muu, muw = moments(r)
        w0, w1 = m0 - k * mu, mu - k * muu
        xy = c * w0 + n * w1
        return np.array([w0, xy[0], xy[1], H * w0 - (mu - k * muw), 2 * r - k * r * r / 2]) * v

    def round_area(t):
        _, _, k, r, v = at(t)

        def dA(th):
            u, w = r * (1 - math.sin(th)), r * (1 - math.cos(th))
            ps = np.array([1 - k * u, rp * u / r, rp * w / r])
            pt = np.array([0, -r * math.cos(th), r * math.sin(th)])
            return float(np.linalg.norm(np.cross(ps, pt)))
        return gl(dA, 0, PI / 2) * v
    cut = [gl(lambda t, i=i: lost(t)[i], 0, 1) for i in range(5)]
    m.addm(-cut[0], [-x for x in cut[1:4]])
    m.a += gl(round_area, 0, 1) - cut[4] - K * (r0 * r0 + r1 * r1)
    return m


# the closed forms of `moments` against a quadrature over the region
for r in (1.0, 2.5):
    for got_m, f in zip(moments(r), (lambda u, w: 1, lambda u, w: u, lambda u, w: u * u, lambda u, w: u * w)):
        # polar about the disk's centre: the region lies between the circle and the square's sides
        num = 0.0
        for lo_a, hi_a in ((0, PI / 4), (PI / 4, PI / 2)):
            num += gl(lambda th: gl(lambda q: f(r - q * math.cos(th), r - q * math.sin(th)) * q,
                                    r, r / max(math.cos(th), math.sin(th))), lo_a, hi_a)
        assert abs(num - got_m) < 1e-12 * max(1, r**4), (r, num, got_m)

BEZ = [(0, 0), (40, 0), (60, 20)]
m = curved_case(BEZ, 20.0, 2.0, 6.0, [(30, 50), (0, 50)])
valid(
    "fil_variable_curved", "A variable-radius fillet on a curved edge",
    "  sketch s on plane.XY {\n    spline c points=[(0 mm, 0 mm), (40 mm, 0 mm), (60 mm, 20 mm)]\n"
    "    line a start=(60 mm, 20 mm) end=(30 mm, 50 mm)\n    line b start=(30 mm, 50 mm) end=(0 mm, 50 mm)\n"
    "    line d start=(0 mm, 50 mm) end=(0 mm, 0 mm)\n  }\n"
    "  extrude boss from s distance=20 mm\n"
    "  fillet taper edges=[edge(boss.cap_end & boss.side(s.c))] r=(2 mm, 6 mm)\n",
    "The rounded edge is a quadratic Bezier curve, along which the arc length and the parameter differ "
    "(the speed falls from 80 to 57). The radius goes from 2 mm at (0, 0, 20), the end that sorts first, "
    "to 6 mm at (60, 20, 20), linearly in the arc length. Both end faces are normal to the edge. In each "
    "normal plane the section is the corner square less the quarter disk; volumes and moments integrate "
    "it with the weight 1 - kappa u, u the distance from the edge towards the centre of curvature.",
    m, (0, 0, 0), (60, 50, 20), 7,
    VAR_FILLET
    + "sec = make_face([Bezier((0, 0), (40, 0), (60, 20)), Line((60, 20), (30, 50)), Line((30, 50), (0, 50)), Line((0, 50), (0, 0))])\n"
    "shape = extrude(sec, amount=20)\n"
    "shape = shape if isinstance(shape, Solid) else shape.solids()[0]\n"
    "edge = [e for e in shape.edges() if e.geom_type in (GeomType.BEZIER, GeomType.BSPLINE) and abs(e.center().Z - 20) < 1e-6][0]\n"
    # the kernel's stations are at fractions of the curve's parameter: the law converts them to
    # fractions of the length, of which the speed |(80 - 40 t, 40 t)| is the derivative
    "import numpy as np\n"
    "ts = np.linspace(0, 1, 20001)\n"
    "speed = np.hypot(80 - 40 * ts, 40 * ts)\n"
    "run = np.concatenate([[0], np.cumsum((speed[1:] + speed[:-1]) / 2)])\n"
    "shape = var_fillet(shape, edge, (0, 0, 20), lambda t: float(2 + 4 * np.interp(t, ts, run / run[-1])), n=201)\n",
    rtol=1e-8,
)

# --- face blends and full rounds ----------------------------------------------------------------------
PLATE = ("  sketch base on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm\n  }\n"
         "  extrude plate from base.r distance=10 mm\n")
RIB = ("  sketch k on plate.cap_end {\n    rect r corner=(10 mm, 26 mm) w=80 mm h=8 mm\n  }\n"
       "  extrude web from k.r distance=20 mm\n")


def corner_region(r):
    """The corner square of side r less the quarter disk: area and the centroid's distance from the
    corner along each side."""
    return K * r * r, CK * r


# 4. a full round and a concave blend on a rib
m = Mass()
box(m, (0, 0, 0), (100, 60, 10))
box(m, (10, 26, 10), (90, 34, 30))
m.a -= 2 * 80 * 8
# the full round: r = 4, centre (y, z) = (30, 26); the rectangle above it less the half disk
rr = 4.0
half = 8 * rr - PI * rr * rr / 2
zc = (8 * rr * (26 + rr / 2) - PI * rr * rr / 2 * (26 + 4 * rr / (3 * PI))) / half
m.add(-80 * half, (50, 30, zc))
m.a += -80 * 8 - 2 * 80 * rr - 2 * half + PI * rr * 80
# the concave blend: r = 3 at the corner (y, z) = (34, 10), from x = 10 to 90
a3, c3 = corner_region(3.0)
m.add(80 * a3, (50, 34 + c3, 10 + c3))
m.a += -2 * 80 * 3 + PI / 2 * 3 * 80 + 2 * a3
valid(
    "feat_fillet_faces", "A rib with a full round and a blend at its foot",
    PLATE + RIB
    + "  fillet crest side_a=web.side(k.r.bottom) middle=web.cap_end side_b=web.side(k.r.top) full_round\n"
    "  fillet root faces=[web.side(k.r.top)] to=[plate.cap_end] r=3 mm\n"
    "  tag crest_round = crest.face(web.side(k.r.bottom) & web.side(k.r.top))\n"
    "  tag root_round = root.face(web.side(k.r.top) & plate.cap_end)\n",
    "A rib 8 thick and 20 high on a plate. The full round replaces its top by a half cylinder of radius "
    "4 (half the thickness), tangent to both sides and to the top's plane. The blend rounds the concave "
    "corner between the side y = 34 and the plate's top with r = 3 over x = 10 ... 90, where both reach; "
    "it adds the corner square less the quarter disk.",
    m, (0, 0, 0), (100, 60, 30), 12,
    "shape = Box(100, 60, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "rib = Pos(10, 26, 10) * Box(80, 8, 16, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "rib = rib + Pos(10, 30, 26) * Rot(0, 90, 0) * Cylinder(4, 80, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape = shape + rib\n"
    "edge = [e for e in shape.edges() if abs(e.center().Y - 34) < 1e-6 and abs(e.center().Z - 10) < 1e-6][0]\n"
    "shape = shape.fillet(3, [edge])\n",
)

# 5. a convex blend that removes a chamfer: the same as a fillet of the edge
m = Mass()
box(m, (0, 0, 0), (100, 60, 10))
a5, c5 = corner_region(5.0)
m.add(-60 * a5, (100 - c5, 30, 10 - c5))
m.a += -2 * 60 * 5 - 2 * a5 + PI / 2 * 5 * 60
valid(
    "fil_blend_convex", "A blend that rounds over a chamfer",
    PLATE + "  chamfer c edges=[edge(plate.cap_end & plate.side(base.r.right))] d=2 mm\n"
    "  fillet blend faces=[plate.cap_end] to=[plate.side(base.r.right)] r=5 mm\n"
    "  tag blend_round = blend.face(plate.cap_end & plate.side(base.r.right))\n",
    "The top and the end x = 100 no longer share an edge: a 2 mm chamfer lies between them. The blend "
    "rounds the convex corner of their planes with r = 5 over the whole width; its region holds the "
    "chamfer, which goes with it, so the plate ends as if the edge had been filleted.",
    m, (0, 0, 0), (100, 60, 10), 7,
    "shape = Box(100, 60, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "edge = [e for e in shape.edges() if abs(e.center().X - 100) < 1e-6 and abs(e.center().Z - 10) < 1e-6][0]\n"
    "shape = shape.fillet(5, [edge])\n",
)

# 6. a full round on a tapered rib: the circle tangent to three lines
# section (y, z): left side (25, 10)-(27, 30), top (27, 30)-(33, 30), right side (33, 30)-(35, 10)
s404 = math.sqrt(404.0)
rt = 60 / (s404 - 2)
O = np.array([30.0, 30 - rt])
nr = np.array([20.0, 2.0]) / s404          # outward normal of the right side
nl = np.array([-20.0, 2.0]) / s404
TB, TA = O + rt * nr, O + rt * nl
CA, CB = np.array([27.0, 30.0]), np.array([33.0, 30.0])
assert 10 < TA[1] < 30 and 10 < TB[1] < 30
pent = [O, TB, CB, CA, TA]   # counterclockwise in (y, z)


def shoelace(pts):
    a = cx = cy = 0.0
    for p, q in zip(pts, pts[1:] + pts[:1]):
        c = p[0] * q[1] - q[0] * p[1]
        a += c
        cx += (p[0] + q[0]) * c
        cy += (p[1] + q[1]) * c
    return a / 2, np.array([cx / (3 * a), cy / (3 * a)])


pa, pc = shoelace(pent)
phi = math.acos(float(np.dot(nl, nr)))     # the angle of the arc TA -> TM -> TB at O
sa = rt * rt * phi / 2
sc = O + np.array([0, 1]) * (2 * rt * math.sin(phi / 2) / (3 * phi / 2))
ra = pa - sa
rcen = (pa * pc - sa * sc) / ra
m = Mass()
box(m, (0, 0, 0), (100, 60, 10))
trap = (10 + 6) / 2 * 20
m.add(80 * trap, (50, 30, 10 + 20 * (10 + 2 * 6) / (3 * (10 + 6))))
# the rib's sides, ends and top; its foot joins the plate's top
m.a += 2 * 80 * math.hypot(2, 20) + 2 * trap + 80 * 6 - 80 * 10
m.add(-80 * ra, (50, rcen[0], rcen[1]))
m.a += -80 * 6 - 2 * 80 * float(np.linalg.norm(CA - TA)) - 2 * ra + 80 * rt * phi
LINES = ("    line a start=(25 mm, 10 mm) end=(35 mm, 10 mm)\n    line b start=(35 mm, 10 mm) end=(33 mm, 30 mm)\n"
         "    line c start=(33 mm, 30 mm) end=(27 mm, 30 mm)\n    line d start=(27 mm, 30 mm) end=(25 mm, 10 mm)\n")
valid(
    "fil_round_taper", "A full round on a tapered rib",
    PLATE + "  plane far from=plane.YZ offset=10 mm\n"
    "  sketch p on far {\n" + LINES + "  }\n"
    "  extrude web from p distance=80 mm\n"
    "  fillet crest side_a=web.side(p.d) middle=web.side(p.c) side_b=web.side(p.b) full_round\n"
    "  tag crest_round = crest.face(web.side(p.d) & web.side(p.b))\n",
    f"A rib whose section narrows from 10 at the plate to 6 at its top. The round is tangent to both "
    f"sides and to the top's plane: r = 60 / (sqrt(404) - 2) = {rt:.9f}, its centre on the middle "
    f"plane. It removes the pentagon O, TA, CA, CB, TB less the sector of the disk.",
    m, (0, 0, 0), (100, 60, 30), 11,
    "shape = Box(100, 60, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "sec = Polyline((25, 10), (35, 10), (33, 30), (27, 30), close=True)\n"
    "rib = extrude(Plane.YZ.offset(10) * make_face(sec), amount=80)\n"
    f"cut = Plane.YZ.offset(10) * make_face(Polyline({tuple(map(float, O))}, {tuple(map(float, TA))}, (27, 30), (33, 30), {tuple(map(float, TB))}, close=True))\n"
    f"disk = Plane.YZ.offset(10) * Pos({float(O[0])}, {float(O[1])}) * Circle({rt!r})\n"
    "rib = rib - extrude(cut, amount=80) + (extrude(cut, amount=80) & extrude(disk, amount=80))\n"
    "shape = shape + rib\n",
)

# --- errors --------------------------------------------------------------------------------------------
EX = "edges=[edge(boss.cap_end & boss.side(s.r.bottom))]"
diag("fil_err_start_constant", "start_at= with a constant radius",
     BLOCK + f"  fillet f {EX} r=2 mm start_at=boss.side(s.r.right)\n",
     "E5001", "fillet f", "start_at= chooses the start of a variable radius.")
diag("fil_err_start_tie", "A start point as near both ends",
     BLOCK + f"  fillet f {EX} r=(2 mm, 5 mm) start_at=(25 mm, 0 mm, 12 mm)\n",
     "E5001", "fillet f", "(25, 0, 12) is 25 mm from both ends.")
diag("fil_err_list_order", "Stations out of order",
     BLOCK + f"  fillet f {EX} r=[(0, 2 mm), (0.6, 3 mm), (0.4, 4 mm), (1, 2 mm)]\n",
     "E5001", "fillet f", "The fractions must increase.")
diag("fil_err_list_ends", "A list that does not start at 0",
     BLOCK + f"  fillet f {EX} r=[(0.1, 2 mm), (1, 3 mm)]\n",
     "E5001", "fillet f", "The list runs from t = 0 to t = 1.")
diag("fil_err_list_radius", "A zero radius in a list",
     BLOCK + f"  fillet f {EX} r=[(0, 0 mm), (1, 3 mm)]\n",
     "E5001", "fillet f", "Every radius is above 0.")
diag("fil_err_closed", "A variable radius on a circle",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n  }\n"
     "  extrude boss from s.c distance=12 mm\n"
     "  fillet f edges=[edge(boss.cap_end & boss.side(s.c))] r=(1 mm, 3 mm)\n",
     "E5001", "fillet f", "A closed edge has no start and end for a variable radius.")
diag("fil_err_forms", "edges= with faces=",
     PLATE + "  fillet f edges=[edge(plate.cap_end & plate.side(base.r.right))] faces=[plate.cap_end] "
     "to=[plate.side(base.r.right)] r=2 mm\n",
     "E5001", "fillet f", "The forms exclude each other.")
diag("fil_err_blend_curved", "A blend from a cylinder",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=20 mm\n  }\n"
     "  extrude boss from s.c distance=12 mm\n"
     "  fillet f faces=[boss.side(s.c)] to=[boss.cap_end] r=2 mm\n",
     "E5002", "fillet f", "A face blend joins planar faces.")
diag("fil_err_blend_parallel", "A blend between parallel faces",
     PLATE + "  fillet f faces=[plate.cap_end] to=[plate.cap_start] r=2 mm\n",
     "E5002", "fillet f", "Parallel planes have no corner.")
diag("fil_err_blend_side", "A face of faces= on both sides of the other plane",
     PLATE + RIB + "  fillet f faces=[plate.cap_end] to=[web.side(k.r.top)] r=2 mm\n",
     "E5002", "fillet f", "The plate's top, given as faces=, reaches both sides of the plane y = 34: neither convex nor concave.")
diag("fil_err_round_r", "A full round with a radius",
     PLATE + RIB + "  fillet f side_a=web.side(k.r.bottom) middle=web.cap_end side_b=web.side(k.r.top) r=4 mm full_round\n",
     "E5001", "fillet f", "A full round's radius follows from its faces.")
diag("fil_err_round_missing", "A full round without side_b",
     PLATE + RIB + "  fillet f side_a=web.side(k.r.bottom) middle=web.cap_end full_round\n",
     "E5001", "fillet f", "A full round needs side_a=, middle= and side_b=.")
diag("fil_err_round_apart", "A side that does not meet the middle",
     PLATE + RIB + "  fillet f side_a=plate.side(base.r.bottom) middle=web.cap_end side_b=web.side(k.r.top) full_round\n",
     "E5002", "fillet f", "side_a must meet middle along a straight edge.")
diag("fil_err_version", "start_at= under format 0.1",
     BLOCK + f"  fillet f {EX} r=(2 mm, 5 mm) start_at=boss.side(s.r.right)\n",
     "E5001", "fillet f", "start_at= is format 0.2.", version="0.1")

finish()
