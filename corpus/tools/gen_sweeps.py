#!/usr/bin/env python3
"""Corpus cases for sweeps along a sketch and their guides (spec/features.md § Sweep geometry): swp_*.

The expected values follow the chapter's definition directly. The path is plane, so a point of the profile
is (n, b) along the path's normal in its plane and across it; a guide turns these coordinates by the change of
the angle of its direction. Volume and centre of mass are integrals over the path of the section's
moments, the sides' area an integral of |dS/du x dS/dt|, both by Gauss quadrature of closed-form
integrands. Where the guide crosses the section's plane is written down for each case in closed form.
Every value is asserted against a build123d model that joins ruled faces between the paths of the
profile's corners. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_sweeps.py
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
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402

GX, GW = np.polynomial.legendre.leggauss(24)


def quad(f, a, b, panels=12):
    h = (b - a) / panels
    return sum(w * h / 2 * f(a + h * (k + (x + 1) / 2)) for k in range(panels) for x, w in zip(GX, GW))


# --- paths: pieces with the point, the tangent, the normal N in the path's plane and the signed curvature
class Line:
    def __init__(self, a, t, n, length):
        self.a, self.t, self.n, self.length = (np.array(v, float) if not np.isscalar(v) else v for v in (a, t, n, length))
        self.k = 0.0

    def at(self, s):
        return self.a + s * self.t, self.t, self.n


class Arc:
    """Around c in the plane of e and f, from e towards f, by `angle`; N points to the centre."""

    def __init__(self, c, e, f, r, angle):
        self.c, self.e, self.f = (np.array(v, float) for v in (c, e, f))
        self.r, self.length, self.k = r, r * angle, 1 / r

    def at(self, s):
        q = s / self.r
        out = math.cos(q) * self.e + math.sin(q) * self.f
        return self.c + self.r * out, math.cos(q) * self.f - math.sin(q) * self.e, -out


# --- sections: straight sides and round holes, in coordinates (n, b) at the start
def moments(poly, holes):
    """Area, first and second moments of a polygon less its round holes (x, y, r)."""
    a, m, q = 0.0, np.zeros(2), np.zeros((2, 2))
    for u, v in zip(poly, poly[1:] + poly[:1]):
        u, v = np.array(u, float), np.array(v, float)
        c = u[0] * v[1] - v[0] * u[1]
        a += c / 2
        m += c * (u + v) / 6
        q += c * (np.outer(u, u) + np.outer(v, v) + np.outer(u + v, u + v)) / 24
    for x, y, r in holes:
        c, w = np.array([x, y], float), PI * r * r
        a -= w
        m -= w * c
        q -= w * (np.outer(c, c) + np.eye(2) * r * r / 4)
    return a, m, q


def solid(pieces, poly, holes=(), guide=None, closed=False, faces=None):
    """The sweep. `guide(i, s)` is the direction (n, b) from the path to the guide on piece i, or None."""
    s = 1 if sum(u[0] * v[1] - v[0] * u[1] for u, v in zip(poly, poly[1:] + poly[:1])) > 0 else -1
    poly = poly[::s]
    a, m, q = moments(poly, holes)
    vol, mom, area = 0.0, np.zeros(3), 0.0 if closed else 2 * a
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    base = math.atan2(*np.real(guide(0, 0.0))[::-1]) if guide else 0.0
    for i, p in enumerate(pieces):
        def turn(z, i=i):
            """The section's rotation at z and its rate."""
            if guide is None:
                return np.eye(2), 0.0
            n, b = guide(i, z)
            dn, db = (np.imag(x) / 1e-30 for x in guide(i, complex(z, 1e-30)))
            w = math.atan2(b, n) - base
            return np.array([[math.cos(w), -math.sin(w)], [math.sin(w), math.cos(w)]]), (n * db - b * dn) / (n * n + b * b)

        def ring(z):
            """Rates of volume, moments (3) and side area along the path."""
            c, t, n = p.at(z)
            b = np.cross(t, n)
            r, w = turn(z)
            m1, q1 = r @ m, r @ q @ r.T
            dv = a - p.k * m1[0]
            dm = c * dv + n * (m1[0] - p.k * q1[0, 0]) + b * (m1[1] - p.k * q1[0, 1])
            side = 0.0
            for u, v in zip(poly, poly[1:] + poly[:1]):
                u, v = r @ u, r @ v
                d = v - u
                g = u + np.outer((GX + 1) / 2, d)
                f = 1 - p.k * g[:, 0]
                assert (f > -1e-12).all()
                side += GW / 2 @ np.sqrt(f * f * (d @ d) + (w * (g @ d)) ** 2)
            for x, y, h in holes:
                o = np.linspace(0, 2 * PI, 64, endpoint=False)
                e = np.stack([np.cos(o), np.sin(o)], 1)
                g = r @ np.array([x, y]) + h * e
                d = h * np.stack([-e[:, 1], e[:, 0]], 1)
                f = 1 - p.k * g[:, 0]
                side += np.sqrt(f * f * h * h + (w * (g * d).sum(1)) ** 2).mean() * 2 * PI
            return np.array([dv, *dm, side])
        v, mx, my, mz, side = quad(ring, 0, p.length)
        vol += v
        mom += [mx, my, mz]
        area += side
        for z in np.linspace(0, p.length, 4001):
            c, t, n = p.at(z)
            pts = np.array(poly) @ turn(z)[0].T
            pts = c + np.outer(pts[:, 0], n) + np.outer(pts[:, 1], np.cross(t, n))
            lo, hi = np.minimum(lo, pts.min(0)), np.maximum(hi, pts.max(0))
    return vol, area, mom / vol, (lo, hi), faces


# --- the reference model ---------------------------------------------------------------------------
# Each side is a ruled face between the interpolated paths of two corners; a round hole is a loft of circles.
REF = (
    "from math import atan2\n"
    "from OCP.BRepFill import BRepFill\n"
    "from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing\n"
    "from OCP.TopExp import TopExp_Explorer\n"
    "from OCP.TopAbs import TopAbs_SHELL\n"
    "\n\n"
    "def swept(section, corners, holes, spans, closed, n=160):\n"
    "    '''section(t) is (point, x, y); spans the pieces of t, one face each.'''\n"
    "    def at(q, t):\n"
    "        c, x, y = section(t)\n"
    "        return c + x * q[0] + y * q[1]\n\n"
    "    def edge(q, a, b):\n"
    "        def slope(t, h):\n"
    "            return ((at(q, t + h) - at(q, t)) * 4 - (at(q, t + 2 * h) - at(q, t))) * ((b - a) / (2 * h))\n\n"
    "        h = (b - a) * 1e-4\n"
    "        pts = [at(q, a + (b - a) * i / n) for i in range(n + 1)]\n"
    "        tangents = [slope(a, h), slope(b, -h)]\n"
    "        return Edge.make_spline(pts, tangents, parameters=[i / n for i in range(n + 1)], scale=False, tol=1e-9).wrapped\n\n"
    "    sew = BRepBuilderAPI_Sewing(1e-5)\n"
    "    for a, b in spans:\n"
    "        for p, q in zip(corners, corners[1:] + corners[:1]):\n"
    "            sew.Add(BRepFill.Face_s(edge(p, a, b), edge(q, a, b)))\n"
    "    if not closed:\n"
    "        for t in (spans[0][0], spans[-1][1]):\n"
    "            sew.Add(make_face(Polyline(*[at(q, t) for q in corners], close=True)).wrapped)\n"
    "    sew.Perform()\n"
    "    shape = Solid(Shell(TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL).Current()))\n"
    "    if shape.volume < 0:\n"
    "        shape = Solid(shape.wrapped.Reversed())\n"
    "    for x, y, r in holes:\n"
    "        rings = []\n"
    "        for i in range(41):\n"
    "            c, u, v = section(spans[0][0] + (spans[-1][1] - spans[0][0]) * i / 40)\n"
    "            rings.append(Plane(c + u * x + v * y, x_dir=u, z_dir=u.cross(v)) * Circle(r))\n"
    "        shape = shape - loft(rings)\n"
    "    return shape\n\n\n"
)


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + REF_TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"build123d failed:\n{code}\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


# --- cases --------------------------------------------------------------------------------------------
JOBS = []


def clean(v):
    return [0.0 if abs(x) < 1e-12 else float(x) for x in v]


def write_part(name, title, body, expected, reference=None):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n')
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), REF_HEAD + reference + "\n" + REF_TAIL)
    print("wrote", name)


def valid(name, title, body, note, model, reference, sweeps=()):
    """`model(**set)` returns `solid(...)`; `reference(**set)` the build123d model."""
    JOBS.append((name, title, body, note, model, reference, sweeps))


def write_valid(job):
    name, title, body, note, model, reference, sweeps = job

    def check(p):
        v, a, c, box, count = model(**p)
        code = reference(**p)
        got = run_reference(code)
        for what, w, g in [("volume", v, got["volume_mm3"]), ("area", a, got["area_mm2"])]:
            assert abs(w - g) < 2e-7 * w, (name, p, what, w, g)
        assert np.allclose(c, got["center_of_mass_mm"], atol=2e-6), (name, p, c, got)
        assert np.allclose([*box[0], *box[1]], got["bbox_min_mm"] + got["bbox_max_mm"], atol=1e-5), (name, box, got)
        assert got["topology"]["faces"] == count, (name, count, got["topology"])
        return v, a, c, box, count, code

    v, a, c, box, count, code = check({})
    expected = {
        "note": note, "codes": [], "volume_mm3": float(v), "area_mm2": float(a), "center_of_mass_mm": clean(c),
        "bbox_min_mm": clean(box[0]), "bbox_max_mm": clean(box[1]), "topology": {"solids": 1, "faces": count},
    }
    if sweeps:
        expected["sweeps"] = []
        for p in sweeps:
            w = check(p)
            expected["sweeps"].append({"set": {k: f"{x} mm" for k, x in p.items()}, "volume_mm3": float(w[0]),
                                       "bbox_min_mm": clean(w[3][0]), "bbox_max_mm": clean(w[3][1])})
    write_part(name, title, body, expected, code)


def invalid(name, title, body, code, line, note):
    text = f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'
    lines = [i + 1 for i, x in enumerate(text.split("\n")) if line in x]
    assert len(lines) == 1, (name, lines)
    write_part(name, title, body, {"codes": [code], "lines": lines, "fails": True, "note": note})


def rect(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def sketch(name, plane, *items):
    return f"  sketch {name} on {plane} {{\n" + "".join(f"    {i}\n" for i in items) + "  }\n"


def line(n, a, b):
    return f"line {n} start=({a[0]} mm, {a[1]} mm) end=({b[0]} mm, {b[1]} mm)"


def arc(n, c, a, b):
    return f"arc {n} center=({c[0]} mm, {c[1]} mm) start=({a[0]} mm, {a[1]} mm) end=({b[0]} mm, {b[1]} mm)"


SECTION = sketch("s", "plane.XY", "rect r corner=(3 mm, -2 mm) w=6 mm h=4 mm")
UP = sketch("p", "plane.XZ", line("l", (0, 0), (0, 60)))
SIDE = "  plane gp from=plane.YZ offset=20 mm\n"
GUIDED = "  sweep w from s.r path=p guide=g\n"
PLAIN = "  sweep w from s.r path=p\n"

# --- along a line: the guide lies in the plane x = 20 and crosses the section's plane at z = s
STRAIGHT = [Line((0, 0, 0), (0, 0, 1), (1, 0, 0), 60.0)]


def straight_ref(corners, holes, y, spans=((0, 60),)):
    """`y` is the guide's y as an expression in z."""
    return (REF + f"def section(z):\n    w = atan2({y}, 20) - W0\n"
            "    return Vector(0, 0, z), Vector(cos(w), sin(w), 0), Vector(-sin(w), cos(w), 0)\n\n\n"
            f"z = 0\nW0 = atan2({y}, 20)\n"
            f"shape = swept(section, {corners}, {list(holes)}, {list(spans)}, False)\n")


BLADE = rect(3, -2, 6, 4)


def skew(y=20):
    return solid(STRAIGHT, BLADE, (), lambda i, z: (20.0, -10 + (y + 10) * z / 60), faces=6)


def skew_ref(y=20):
    return straight_ref(BLADE, (), f"-10 + {y + 10} * z / 60")


valid("swp_guide_line", "A blade turned by a guide",
      "  param y = 20 mm range(-10 mm, 60 mm)\n\n" + SECTION + UP + SIDE
      + sketch("g", "gp", "line l start=(-10 mm, 0 mm) end=(y, 60 mm)") + GUIDED,
      "A 6 x 4 rectangle beside a vertical path of 60. At the height z the guide is at (20, -10 + (y + 10) z / 60), "
      "and the section has turned about the path by the change of that direction. The volume is 24 x 60 for "
      "every guide.", skew, skew_ref, [{"y": 0}, {"y": 60}])
valid("swp_guide_long", "A guide longer than the path, drawn downwards",
      SECTION + UP + SIDE + sketch("g", "gp", line("l", (40, 100), (-20, -20))) + GUIDED,
      "The line of swp_guide_line extended past both ends of the path and drawn from the top: the same solid. Only where the "
      "guide crosses the section's plane counts.", skew, skew_ref)
valid("swp_guide_hole", "A turning profile with a hole",
      sketch("s", "plane.XY", "rect r corner=(-8 mm, -5 mm) w=16 mm h=10 mm", "circle h center=(4 mm, 0 mm) r=2 mm")
      + UP + SIDE + sketch("g", "gp", line("l", (0, 0), (20, 60))) + "  sweep w from s path=p guide=g\n",
      "The hole beside the path turns with the profile: 160 - 4 pi times 60.",
      lambda: solid(STRAIGHT, rect(-8, -5, 16, 10), [(4, 0, 2)], lambda i, z: (20.0, z / 3), faces=7),
      lambda: straight_ref(rect(-8, -5, 16, 10), [(4, 0, 2)], "z / 3"))

JOINT = [Line((0, 0, 0), (0, 0, 1), (1, 0, 0), 20.0), Line((0, 0, 20), (0, 0, 1), (1, 0, 0), 40.0)]
valid("swp_guide_joint", "A guide of a line and an arc",
      SECTION + UP + SIDE + sketch("g", "gp", line("l", (0, 0), (0, 20)), arc("a", (50, 20), (20, 60), (0, 20))) + GUIDED,
      "The guide is parallel to the path up to z = 20 and then follows an arc of radius 50: the section turns only above. "
      "Each side is two faces, a plane below the joint and a turning one above it.",
      lambda: solid(JOINT, BLADE, (), lambda i, z: (20.0, 0.0 * z if i == 0 else 50 - (2500 - z * z) ** 0.5), faces=10),
      lambda: straight_ref(BLADE, (), "(50 - (2500 - max(z - 20, 0) ** 2) ** 0.5)", ((0, 20), (20, 60))))

# --- along an arc of radius 40 about (0, 40), from the origin towards +X
BEND = [Arc((0, 40, 0), (0, -1, 0), (1, 0, 0), 40.0, PI / 2)]
BEND_SRC = sketch("p", "plane.XY", arc("a", (0, 40), (0, 0), (40, 40)))
# on plane.YZ the sketch's x is Y, towards the centre, and its y is Z = T x N
BAR = rect(-4, -3, 8, 5)


def bend_ref(rho, height):
    return (REF + f"def angle(q):\n    return atan2({height}, 40 - {rho})\n\n\n"
            "def section(q):\n    w = angle(q) - angle(0)\n"
            "    n, b = Vector(-sin(q), cos(q), 0), Vector(0, 0, 1)\n"
            "    return Vector(0, 40, 0) - n * 40, n * cos(w) + b * sin(w), b * cos(w) - n * sin(w)\n\n\n"
            f"shape = swept(section, {BAR}, [], [(0, pi / 2)], False)\n")


valid("swp_guide_arc", "A guide above a bend",
      sketch("s", "plane.YZ", "rect r corner=(-4 mm, -3 mm) w=8 mm h=5 mm") + BEND_SRC
      + "  plane gp from=plane.XY offset=15 mm\n" + sketch("g", "gp", line("l", (0, 0), (40, 40))) + GUIDED,
      "The guide is a straight line 15 above the ends of a bend of radius 40. At the angle q it is 40 cos(45 deg) / cos(q - 45 deg) "
      "from the bend's axis, so the bar leans inwards along the bend and is upright again at its end.",
      lambda: solid(BEND, BAR, (), lambda i, s: (40 - 40 * math.sqrt(0.5) / np.sin(s / 40 + PI / 4), 15.0 + 0 * s), faces=6),
      lambda: bend_ref("40 * 0.5 ** 0.5 / cos(q - pi / 4)", 15))

RING = [Arc((0, 0, 0), (1, 0, 0), (0, 1, 0), 30.0, 2 * PI)]


# on plane.XZ the sketch's x is X, away from the centre: n = -(x - 30), and B = T x N is +Z
LOOP = [(-x, z) for x, z in rect(-3, -2, 6, 4)]
valid("swp_guide_closed", "A closed path and a closed guide",
      sketch("s", "plane.XZ", "rect r corner=(27 mm, -2 mm) w=6 mm h=4 mm")
      + sketch("p", "plane.XY", "circle c center=(0 mm, 0 mm) r=30 mm") + "  plane gp from=plane.XY offset=12 mm\n"
      + sketch("g", "gp", "circle c center=(5 mm, 0 mm) r=30 mm") + GUIDED,
      "The path is a circle of radius 30, the guide a circle of the same radius 12 above it and 5 off its axis. Each plane "
      "through the axis crosses the guide twice, and the crossing nearer to the path at the start is followed all the way round. "
      "The section comes back to where it started, and there are no caps.",
      lambda: solid(RING, LOOP, (), lambda i, s: (30 - 5 * np.cos(s / 30) - (900 - 25 * np.sin(s / 30) ** 2) ** 0.5, 12.0 + 0 * s),
                    closed=True, faces=4),
      lambda: (REF + "def angle(q):\n    return atan2(12, 30 - 5 * cos(q) - (900 - 25 * sin(q) ** 2) ** 0.5)\n\n\n"
               "def section(q):\n    w = angle(q) - angle(0)\n    n, b = Vector(-cos(q), -sin(q), 0), Vector(0, 0, 1)\n"
               "    return n * -30, n * cos(w) + b * sin(w), b * cos(w) - n * sin(w)\n\n\n"
               f"shape = swept(section, {LOOP}, [], [(0, 2 * pi)], True)\n"))

HOLED = sketch("s", "plane.YZ", "rect r corner=(-6 mm, -4 mm) w=12 mm h=8 mm", "circle h center=(2 mm, 1 mm) r=2 mm")
valid("swp_guide_parallel", "A guide parallel to the path",
      HOLED + sketch("p", "plane.XY", arc("a", (0, 40), (0, 0), (40, 40)), arc("b", (0, 40), (0, 20), (20, 40)))
      + "  sweep w from s path=p.a guide=p.b\n",
      "The guide is concentric with the path in the same sketch. It turns nothing: the solid is the sweep without a guide, "
      "with planes, cylinders and a torus.",
      lambda: solid(BEND, rect(-6, -4, 12, 8), [(2, 1, 2)], None, faces=7),
      lambda: ("shape = revolve(Plane.YZ * (Rectangle(12, 8) - Pos(2, 1) * Circle(2)), axis=Axis((0, 40, 0), (0, 0, 1)), "
               "revolution_arc=90)\n"))

# --- without a guide
CHAIN = [Line((0, 0, 0), (0, 0, 1), (1, 0, 0), 30.0), Arc((20, 0, 30), (-1, 0, 0), (0, 0, 1), 20.0, PI / 2),
         Line((20, 0, 50), (1, 0, 0), (0, 0, -1), 25.0)]
CHAIN_SRC = sketch("p", "plane.XZ", line("a", (0, 0), (0, 30)), arc("b", (20, 30), (20, 50), (0, 30)),
                   line("c", (45, 50), (20, 50)))
valid("swp_chain", "A path of lines and an arc",
      SECTION + CHAIN_SRC + PLAIN,
      "Two lines joined smoothly by an arc of radius 20, the last line and the arc drawn backwards. The two sides parallel to the "
      "path's plane are one plane each, and the other two are plane, cylinder, plane.",
      lambda: solid(CHAIN, BLADE, (), None, faces=10),
      lambda: ("leg = Pos(6, 0, 15) * Box(6, 4, 30)\nbend = revolve(Plane((6, 0, 30)) * Rectangle(6, 4), "
               "axis=Axis((20, 0, 30), (0, 1, 0)), revolution_arc=90)\n"
               "end = Pos(32.5, 0, 44) * Box(25, 4, 6)\nshape = (leg + bend + end).clean()\n"))
valid("swp_touch", "A bend about the profile's edge",
      sketch("s", "plane.YZ", "rect r corner=(-6 mm, -2 mm) w=12 mm h=4 mm")
      + sketch("p", "plane.XY", arc("a", (0, 6), (0, 0), (6, 6))) + PLAIN,
      "The bend's axis runs along the inner edge of the profile: a quarter of a cylinder of radius 12. The solid only touches "
      "itself, which is allowed.",
      lambda: solid([Arc((0, 6, 0), (0, -1, 0), (1, 0, 0), 6.0, PI / 2)], rect(-6, -2, 12, 4), (), None, faces=5),
      lambda: "shape = Pos(0, 6, -2) * extrude(Rectangle(24, 24) & Circle(12) & Pos(12, -12) * Rectangle(24, 24), amount=4)\n")


def errors():
    def guided(name, title, plane, items, note, path=UP):
        invalid(name, title, SECTION + path + plane + sketch("g", "gp" if plane else "plane.XZ", *items) + GUIDED,
                "E5002", "sweep w", note)
    guided("swp_err_guide_short", "A guide that ends before the path", SIDE, [line("l", (0, 0), (10, 45))],
           "The path is 60 long and the guide ends at z = 45.")
    guided("swp_err_guide_late", "A guide that starts after the path", SIDE, [line("l", (0, 5), (10, 60))],
           "The guide does not cross the profile's plane.")
    guided("swp_err_guide_meets", "A guide that meets the path", "", [line("l", (15, 0), (-15, 60))],
           "The guide crosses the path at z = 30, where it gives no direction.")
    guided("swp_err_guide_back", "A guide that runs back", SIDE, [line("l", (0, 0), (0, 20)), arc("a", (10, 20), (20, 20), (0, 20))],
           "The guide turns down again at z = 30, where its tangent lies in the section's plane.")
    guided("swp_err_guide_corner", "A guide with a corner", SIDE, [line("a", (0, 0), (0, 30)), line("b", (0, 30), (20, 60))],
           "The section would turn at two rates at once at the corner.")
    invalid("swp_err_guide_open", "An open guide of a closed path",
            sketch("s", "plane.XZ", "rect r corner=(27 mm, -2 mm) w=6 mm h=4 mm")
            + sketch("p", "plane.XY", "circle c center=(0 mm, 0 mm) r=30 mm") + "  plane gp from=plane.XY offset=12 mm\n"
            + sketch("g", "gp", arc("a", (0, 0), (30, 0), (0, -30))) + GUIDED,
            "E5002", "sweep w", "The guide ends after three quarters of the path.")
    invalid("swp_err_guide_space", "A guide of a path in space",
            SECTION + "  curve3d q polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 60 mm)]\n" + SIDE
            + sketch("g", "gp", line("l", (0, 0), (10, 60))) + "  sweep w from s.r path=q guide=g\n",
            "E5003", "sweep w", "A guide goes with the path of a sketch.")
    invalid("swp_err_corner", "A path with a corner",
            SECTION + sketch("p", "plane.XZ", line("a", (0, 0), (0, 30)), line("b", (0, 30), (30, 30))) + PLAIN,
            "E5002", "sweep w", "The path turns by 90 deg at (0, 30) without an arc.")
    invalid("swp_err_oblique", "A path that leaves at an angle",
            SECTION + sketch("p", "plane.XZ", line("l", (0, 0), (10, 30))) + PLAIN,
            "E5002", "sweep w", "The profile's plane is not normal to the path at its start.")
    invalid("swp_err_apart", "A path that starts above the profile",
            SECTION + sketch("p", "plane.XZ", line("l", (0, 5), (0, 60))) + PLAIN,
            "E5002", "sweep w", "The path starts 5 above the profile's plane.")
    invalid("swp_err_tight", "A bend tighter than the profile",
            sketch("s", "plane.YZ", "rect r corner=(-6 mm, -2 mm) w=12 mm h=4 mm")
            + sketch("p", "plane.XY", arc("a", (0, 5), (0, 0), (5, 5))) + PLAIN,
            "E5004", "sweep w", "The profile reaches 6 towards the centre of a bend of radius 5.")
    invalid("swp_err_crossing", "A path that comes back through the solid",
            SECTION + sketch("p", "plane.XZ", line("a", (0, 0), (0, 40)), arc("b", (-20, 40), (0, 40), (-20, 20)),
                             line("c", (-20, 20), (6, 20))) + PLAIN,
            "E5004", "sweep w", "The last line runs back through the first one.")
    invalid("swp_err_spring", "A spring thicker than its pitch",
            "  helix q axis=axis.Z radius=10 mm pitch=3 mm turns=3\n"
            + sketch("s", "plane.XY", "circle c center=(0 mm, 0 mm) r=2 mm") + "  sweep w from s.c path=q align=start\n",
            "E5004", "sweep w", "The wire is 4 thick and the turns are 3 apart (spec/curves.md § Sweeping along a curve).")


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        list(pool.map(write_valid, JOBS))
    errors()
