#!/usr/bin/env python3
"""Corpus cases for lofts without a guide (spec/features.md § Loft geometry): lft_* but the guided ones.

A ruled loft, and any loft of two sections, is bounded by surfaces S(f, t) = (1 - t) a(f) + t b(f)
between corresponding points of two sections, and by its caps, which are such surfaces too: from a
point of the plane to the section. Volume, area and centre of mass are surface integrals (divergence
theorem) of these closed forms by Gauss quadrature. The sections are written down here in the pairing the
chapter gives; that it has the least sum of squared distances is asserted. Every value is asserted against
a build123d model that joins the paired curves by ruled faces, or by a loft of polygons given in that
order. The sides of a smooth loft are S(f, u) = sum N_k(u) P_k(f), N_k the natural cubic splines over the
distances of the sections' centroids: their values are the same integrals over every span, and the model is
the B-spline surface through poles that follow the same splines. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_lofts.py
"""
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, SPLIT_TAIL, chain, clean, look, look_tail, run_reference, sketch, write_case, write_error  # noqa: E402

GX, GW = np.polynomial.legendre.leggauss(20)
UX, UW = (GX + 1) / 2, GW / 2


# --- curves over f in [0, 1], the fraction of the length: arrays of points for arrays of f
class Seg:
    panels = 1

    def __init__(self, a, b):
        self.a, self.b = np.array(a, float), np.array(b, float)

    def p(self, f):
        return self.a + np.multiply.outer(f, self.b - self.a)

    def d(self, f):
        return np.broadcast_to(self.b - self.a, (len(f), 3))


class Arc:
    panels = 4

    def __init__(self, c, x, y, r, a0, a1):
        self.c, self.x, self.y, self.r, self.a0, self.a1 = np.array(c, float), np.array(x, float), np.array(y, float), r, a0, a1

    def p(self, f):
        a = self.a0 + (self.a1 - self.a0) * f
        return self.c + self.r * (np.multiply.outer(np.cos(a), self.x) + np.multiply.outer(np.sin(a), self.y))

    def d(self, f):
        a = self.a0 + (self.a1 - self.a0) * f
        return self.r * (self.a1 - self.a0) * (np.multiply.outer(-np.sin(a), self.x) + np.multiply.outer(np.cos(a), self.y))


class Ellipse:
    """Around c with half axes u and v, read by the fraction of its length from the parameter t0 on."""
    panels = 16

    def __init__(self, c, u, v, t0=0.0):
        self.c, self.u, self.v, self.t0 = (np.array(q, float) if not np.isscalar(q) else q for q in (c, u, v, t0))
        # the length up to each of many stations, each panel by Gauss quadrature
        self.t = np.linspace(0.0, 2 * PI, 401)
        h = self.t[1]
        self.s = np.concatenate([[0.0], np.cumsum([h * sum(UW * self.speed(t + h * UX)) for t in self.t[:-1]])])

    def speed(self, t):
        t = t + self.t0
        return np.linalg.norm(np.multiply.outer(-np.sin(t), self.u) + np.multiply.outer(np.cos(t), self.v), axis=-1)

    def param(self, f):
        want = np.asarray(f) * self.s[-1]
        i = np.clip(np.searchsorted(self.s, want) - 1, 0, 399)
        t0 = self.t[i]
        t = t0 + (want - self.s[i]) / self.speed(t0)
        for _ in range(6):
            h = t - t0
            length = h * np.sum(UW * self.speed(t0[:, None] + np.multiply.outer(h, UX)), axis=1)
            t = t - (self.s[i] + length - want) / self.speed(t)
        return t

    def p(self, f):
        t = self.param(f) + self.t0
        return self.c + np.multiply.outer(np.cos(t), self.u) + np.multiply.outer(np.sin(t), self.v)

    def d(self, f):
        t = self.param(f)
        v = np.multiply.outer(-np.sin(t + self.t0), self.u) + np.multiply.outer(np.cos(t + self.t0), self.v)
        return v * (self.s[-1] / self.speed(t))[:, None]


class Point:
    panels = 1

    def __init__(self, c):
        self.c = np.array(c, float)

    def p(self, f):
        return np.broadcast_to(self.c, (len(f), 3))

    def d(self, f):
        return np.zeros((len(f), 3))


def patch(a, b):
    """Area, volume and first moments of the surface from curve a to curve b by the divergence theorem."""
    n = max(a.panels, b.panels) * 4
    f = (np.add.outer(np.arange(n), UX) / n).ravel()
    w = np.tile(UW / n, n)
    pa, pb, da, db = a.p(f), b.p(f), a.d(f), b.d(f)
    area, vol, mom = 0.0, 0.0, np.zeros(3)
    for t, wt in zip(UX, UW):
        x = (1 - t) * pa + t * pb
        nn = np.cross((1 - t) * da + t * db, pb - pa)
        area += wt * np.sum(w * np.linalg.norm(nn, axis=1))
        vol += wt * np.sum(w * np.einsum("ij,ij->i", x, nn)) / 3
        mom += wt * np.sum(w[:, None] * x * x * nn, axis=0) / 2
    return np.array([area, vol, *mom])


def solid(sections):
    """Area, volume and centre of mass of the ruled loft of sections given as lists of paired curves."""
    total = sum(patch(a, b) for s, t in zip(sections, sections[1:]) for a, b in zip(s, t))
    first, last = sections[0], sections[-1]
    total = total + sum(patch(Point(first[0].p(np.zeros(1))[0]), c) for c in first)
    total = total + sum(patch(c, Point(last[0].p(np.zeros(1))[0])) for c in last)
    area, vol, mom = total[0], total[1], total[2:]
    return abs(vol), area, mom / vol


def nearest(a, b):
    """Asserts that vertex i of b belongs to vertex i of a: no other shift is as near."""
    p, q = (np.array([c.p(np.zeros(1))[0] for c in s]) for s in (a, b))
    sums = [np.sum((p - np.roll(q, -k, axis=0)) ** 2) for k in range(len(p))]
    assert all(sums[0] < s - 1e-6 for s in sums[1:]), sums


def polygon(points):
    return [Seg(p, points[(i + 1) % len(points)]) for i, p in enumerate(points)]


def box_points(w, h, z, turn=0.0):
    """The corners of a rectangle from its lower left one, turned about its centre."""
    c, s = math.cos(turn), math.sin(turn)
    return [(x * c - y * s, x * s + y * c, z) for x, y in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]]


# --- the reference models --------------------------------------------------------------------------------
def polygons_ref(sections):
    return ("sections = " + repr([[tuple(float(x) for x in p) for p in s] for s in sections]) + "\n"
            "faces = [Face(Wire.make_polygon(s)) for s in (sections[0], sections[-1])]\n"
            "for a, b in zip(sections, sections[1:]):\n"
            "    for i in range(len(a)):\n"
            "        j = (i + 1) % len(a)\n"
            "        faces.append(Face.make_surface_from_curves(Edge.make_line(a[i], a[j]), Edge.make_line(b[i], b[j])))\n"
            "shape = Solid(Shell(faces))\n"
            "shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())\n")


# --- cases ------------------------------------------------------------------------------------------------
JOBS = []
UP = "  plane up from=plane.XY offset=20 mm\n"
UPPER = "  plane high from=plane.XY offset=40 mm\n"


def valid(*job):
    JOBS.append(job)


def extent(box, points):
    lo, hi = np.min(points, axis=0), np.max(points, axis=0)
    assert np.allclose([lo, hi], box, atol=1e-4), (box, lo, hi)


def write_valid(job):
    name, title, body, note, sections, box, faces, reference, sweeps = job

    def check(s, bx, code):
        for a, b in zip(s, s[1:]):
            if len(a) > 1:
                nearest(a, b)
        f = np.linspace(0, 1, 2001)
        extent(bx, np.concatenate([c.p(f) for x in s for c in x]))
        v, a, c = solid(s)
        got = run_reference(code)
        assert abs(v - got["volume_mm3"]) < 5e-7 * v, (name, v, got)
        assert abs(a - got["area_mm2"]) < 5e-7 * a, (name, a, got)
        assert np.allclose(c, got["center_of_mass_mm"], atol=3e-6), (name, c, got)
        return v, a, c

    v, a, c = check(sections, box, reference)
    expected = {"note": note, "codes": [], "volume_mm3": float(v), "area_mm2": float(a), "center_of_mass_mm": clean(c),
                "bbox_min_mm": clean(box[0]), "bbox_max_mm": clean(box[1]), "topology": {"solids": 1, "faces": faces}}
    if sweeps:
        expected["sweeps"] = []
        for text, s, bx, code in sweeps:
            w = check(s, bx, code)
            expected["sweeps"].append({"set": text, "volume_mm3": float(w[0]), "bbox_min_mm": clean(bx[0]), "bbox_max_mm": clean(bx[1])})
    write_case(name, title, body, expected, reference)


def tilted(points):
    return "[" + ", ".join(repr(p) for p in points) + "]"


low = box_points(20, 30, 0)


def start(w):
    up = box_points(w, 16, 20)
    return [polygon(low), polygon(up)], ([-10, -15, 0], [10, 15, 20]), polygons_ref([low, up])


sections, box, ref = start(16)
turned_wide = start(12)
valid("lft_start", "A loft whose second section starts elsewhere",
      "  param w = 16 mm range(10 mm, 18 mm)\n" + UP + sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=20 mm h=30 mm")
      + "  sketch b on up {\n    line l0 start=(w / 2, 8 mm) end=(w / 2, -8 mm)\n    line l1 start=(w / 2, -8 mm) end=(-w / 2, -8 mm)\n"
      "    line l2 start=(-w / 2, -8 mm) end=(-w / 2, 8 mm)\n    line l3 start=(-w / 2, 8 mm) end=(w / 2, 8 mm)\n  }\n"
      "  loft l sections=[a.r, b]\n"
      "\n  publish front = l.side(a.r.bottom)\n",
      "The second section is drawn clockwise from its upper right corner; each corner still belongs to the nearest one of the "
      "first. Two sections give straight sides without `ruled`: 20/6 (600 + 4 x 18 x 23 + 256).",
      sections, box, 6, ref, [({"w": "12 mm"}, *turned_wide)])

twist = box_points(16, 16, 20, PI / 6)
square = box_points(16, 16, 0)
half = 8 * (math.cos(PI / 6) + math.sin(PI / 6))
valid("lft_twist", "A square lofted to one turned by 30 deg",
      UP + sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=16 mm h=16 mm")
      + sketch("b", "up", *chain("l", [(round(x, 12), round(y, 12)) for x, y, _ in twist])) + "  loft l sections=[a.r, b] ruled\n",
      "Each corner belongs to the one 30 deg further, not to the one 60 deg back. The sides are hyperbolic paraboloids.",
      [polygon(square), polygon(twist)], ([-half, -half, 0], [half, half, 20]), 6, polygons_ref([square, twist]), None)

side = [(30, y, z) for y, z in [(-8, 45), (-8, 35), (8, 35), (8, 45)]]
foot = [(-10, -8, 0), (10, -8, 0), (10, 8, 0), (-10, 8, 0)]
valid("lft_elbow", "A loft between planes at a right angle",
      "  plane side from=plane.YZ offset=30 mm\n" + sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=20 mm h=16 mm")
      + sketch("b", "side", "rect r center=(0 mm, 40 mm) w=16 mm h=10 mm") + "  loft l sections=[a.r, b.r]\n",
      "Both sections are read counterclockwise about the way the loft goes: up at the first, along +X at the second. The first's "
      "outer edge (x = -10) belongs to the second's upper one.",
      [polygon(foot), polygon(side)], ([-10, -8, 0], [30, 8, 45]), 6, polygons_ref([foot, side]), None)

steps = [box_points(20, 30, 0), box_points(12, 30, 20), box_points(16, 30, 40)]
valid("lft_ruled_three", "A ruled loft of three sections",
      UP + UPPER + "".join(sketch(n, p, f"rect r center=(0 mm, 0 mm) w={w} mm h=30 mm") for n, p, w in [("a", "plane.XY", 20), ("b", "up", 12), ("c", "high", 16)])
      + "  loft l sections=[a.r, b.r, c.r] ruled\n",
      "The sides at y = -15 and y = 15 stay in one plane past the middle section and are one face each; those at x have two: 8 faces. 480 x 20 + 420 x 20.",
      [polygon(s) for s in steps], ([-10, -15, 0], [10, 15, 40]), 8, polygons_ref(steps) + "shape = shape.clean()\n", None)

q = 6 * math.sqrt(0.5)
corners = [(q, -q), (q, q), (-q, q), (-q, -q)]
rounds = [Arc((0, 0, 20), (1, 0, 0), (0, 1, 0), 6.0, -0.75 * PI + i * PI / 2, -0.25 * PI + i * PI / 2) for i in range(4)]
valid("lft_square_round", "A rectangle lofted to a circle of four arcs",
      UP + sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=20 mm h=30 mm")
      + sketch("b", "up", *(f"arc q{i} center=(0 mm, 0 mm) start=({corners[i][0]!r} mm, {corners[i][1]!r} mm) "
                            f"end=({corners[(i + 1) % 4][0]!r} mm, {corners[(i + 1) % 4][1]!r} mm)" for i in range(4)))
      + "  loft l sections=[a.r, b]\n",
      "A side of the rectangle belongs to a quarter of the circle, a point of one to the point of the other at the same fraction of the length.",
      [polygon(low), rounds], ([-10, -15, 0], [10, 15, 20]), 6,
      "import numpy as np\n"
      "low = [(-10, -15), (10, -15), (10, 15), (-10, 15)]\n"
      "faces, ups = [Face(Wire.make_polygon([(x, y, 0) for x, y in low]))], []\n"
      "from OCP.GeomAPI import GeomAPI_PointsToBSpline\n"
      "for i in range(4):\n"
      "    a, b = low[i], low[(i + 1) % 4]\n"
      "    f = np.linspace(0, 1, 61)\n"
      "    t = -0.75 * pi + (i + f) * pi / 2\n"
      "    up = Edge.make_spline([(6 * cos(x), 6 * sin(x), 20) for x in t], parameters=[float(x) for x in f],\n"
      "                          tangents=[(-3 * pi * sin(x), 3 * pi * cos(x), 0) for x in (t[0], t[-1])], scale=False)\n"
      "    ups.append(up)\n"
      "    faces.append(Face.make_surface_from_curves(Edge.make_line((*a, 0), (*b, 0)), up))\n"
      "faces.append(Face(Wire(ups)))\n"
      "shape = Solid(Shell(faces))\n"
      "shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())\n", None)

c, r1, r2, h = 5.0, 10.0, 6.0, 20.0
valid("lft_circles", "A circle lofted to one off its axis",
      UP + sketch("a", "plane.XY", "circle c center=(0 mm, 0 mm) r=10 mm") + sketch("b", "up", "circle c center=(5 mm, 0 mm) r=6 mm")
      + "  loft l sections=[a.c, b.c]\n",
      "Points at the same angle belong together: an oblique cone, 20 pi / 3 (100 + 60 + 36).",
      [[Arc((0, 0, 0), (1, 0, 0), (0, 1, 0), r1, 0, 2 * PI)], [Arc((c, 0, h), (1, 0, 0), (0, 1, 0), r2, 0, 2 * PI)]],
      ([-10, -10, 0], [11, 10, 20]), 3,
      "shape = loft([Face(Wire.make_circle(10)), Pos(5, 0, 20) * Face(Wire.make_circle(6))], ruled=True)\n", None)

ex = math.hypot(9 * math.cos(PI / 6), 5 * math.sin(PI / 6))
assert ex < 10


def ellipse_start():
    """Where the ellipse's point belongs to the circle's at angle 0: the shift with the least mean distance."""
    u, v = 9 * np.array([math.cos(PI / 6), math.sin(PI / 6), 0]), 5 * np.array([-math.sin(PI / 6), math.cos(PI / 6), 0])
    f = (np.arange(400) + 0.5) / 400
    circle = Arc((0, 0, 0), (1, 0, 0), (0, 1, 0), 10, 0, 2 * PI).p(f)

    def far(t0):
        return np.mean(np.sum((Ellipse((0, 0, 0), u, v, t0).p(f) - circle) ** 2, axis=1))
    grid = np.linspace(-PI, PI, 73)
    best = grid[int(np.argmin([far(t) for t in grid]))]
    # the distance is quadratic at its least value: the middle of two points as far as each other
    t0, h = best, 0.05
    for _ in range(40):
        lo, mid, hi = far(t0 - h), far(t0), far(t0 + h)
        t0 += h * (lo - hi) / (2 * (lo + hi - 2 * mid))
        h = max(h / 2, 1e-3)
    return Ellipse((0, 0, 20), u, v, t0)


ellipse = ellipse_start()
valid("lft_ellipse", "A circle lofted to an ellipse",
      UP + sketch("a", "plane.XY", "circle c center=(0 mm, 0 mm) r=10 mm")
      + sketch("b", "up", "ellipse e center=(0 mm, 0 mm) a=9 mm b=5 mm angle=30 deg") + "  loft l sections=[a.c, b.e]\n",
      "One segment each: the points at the fractions f and f + j of the two lengths belong together, with the j that brings them nearest on average.",
      [[Arc((0, 0, 0), (1, 0, 0), (0, 1, 0), 10, 0, 2 * PI)], [ellipse]], ([-10, -10, 0], [10, 10, 20]), 3,
      "sides = " + repr([[[float(x) for x in p] for p in s.p(np.linspace(0, 1, 481))] for s in
                         (Arc((0, 0, 0), (1, 0, 0), (0, 1, 0), 10, 0, 2 * PI), ellipse)]).replace("], [[", "],\n         [[") + "\n"
      "f = [k / 480 for k in range(481)]\n"
      "low, up = (Edge.make_spline(s[:-1], periodic=True, parameters=f) for s in sides)\n"
      "side = Face.make_surface_from_curves(low, up)\n"
      "faces = [side, Face(Wire([low])), Face(Wire([up]))]\n"
      "shape = Solid(Shell(faces))\n"
      "shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())\n", None)


# --- smooth lofts: cubic splines through the corresponding points
class Smooth:
    """The splines N_k(u) with natural ends, 1 at u_k and 0 at the other parameters, on every span."""

    def __init__(self, centres):
        c = np.array(centres, float)
        self.u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        n, h = len(self.u), np.diff(self.u)
        a, b = np.eye(n), np.zeros((n, n))  # a s'' = b P
        for i in range(1, n - 1):
            a[i, i - 1:i + 2] = h[i - 1] / 6, (h[i - 1] + h[i]) / 3, h[i] / 6
            b[i, i - 1:i + 2] = 1 / h[i - 1], -1 / h[i - 1] - 1 / h[i], 1 / h[i]
        self.bend = np.linalg.solve(a, b)

    def at(self, u):
        """N_k(u) and its derivative as arrays over k."""
        i = min(max(int(np.searchsorted(self.u, u)) - 1, 0), len(self.u) - 2)
        h = self.u[i + 1] - self.u[i]
        q, one = (u - self.u[i]) / h, np.eye(len(self.u))
        p = 1 - q
        m, k = self.bend[i], self.bend[i + 1]
        return (p * one[i] + q * one[i + 1] + h * h / 6 * ((p ** 3 - p) * m + (q ** 3 - q) * k),
                (one[i + 1] - one[i]) / h + h / 6 * ((1 - 3 * p * p) * m + (3 * q * q - 1) * k))


def smooth_solid(sections, centres):
    """Volume, area and centre of mass of the smooth loft of paired sections, and the area of every side."""
    s = Smooth(centres)
    total, sides = np.zeros(5), []
    for curves in zip(*sections):
        n = curves[0].panels * 4
        f, w = (np.add.outer(np.arange(n), UX) / n).ravel(), np.tile(UW / n, n)
        p, d = np.array([c.p(f) for c in curves]), np.array([c.d(f) for c in curves])
        side = np.zeros(5)
        for lo, hi in zip(s.u, s.u[1:]):
            for t, wt in zip(UX, UW):
                v, dv = s.at(lo + (hi - lo) * t)
                x, nn = np.tensordot(v, p, 1), np.cross(np.tensordot(v, d, 1), np.tensordot(dv, p, 1))
                k = w * wt * (hi - lo)
                side += [np.sum(k * np.linalg.norm(nn, axis=1)), np.sum(k * np.einsum("ij,ij->i", x, nn)) / 3,
                         *(np.sum(k[:, None] * x * x * nn, axis=0) / 2)]
        total, sides = total + side, sides + [side[0]]
    first, last = sections[0], sections[-1]
    total = total + sum(patch(Point(first[0].p(np.zeros(1))[0]), c) for c in first)
    total = total + sum(patch(c, Point(last[0].p(np.zeros(1))[0])) for c in last)
    return total[1], total[0], total[2:] / total[1], sides


def smooth_box(sections, centres):
    """The box of the sides, by a grid that closes in on each extreme."""
    s, box = Smooth(centres), []
    for sign in (-1, 1):
        for axis in range(3):
            best = -np.inf
            for curves in zip(*sections):
                (f0, f1), (u0, u1) = (0.0, 1.0), (0.0, s.u[-1])
                for _ in range(12):
                    f, u = np.linspace(f0, f1, 81), np.linspace(u0, u1, 81)
                    x = sign * np.array([s.at(k)[0] for k in u]) @ np.array([c.p(f)[:, axis] for c in curves])
                    i, j = np.unravel_index(int(np.argmax(x)), x.shape)
                    best = max(best, x[i, j])
                    df, du = (f1 - f0) / 20, (u1 - u0) / 20
                    f0, f1, u0, u1 = max(f[j] - df, 0.0), min(f[j] + df, 1.0), max(u[i] - du, 0.0), min(u[i] + du, s.u[-1])
            box.append(sign * best)
    return clean(box[:3]), clean(box[3:])


SMOOTH_REF = """
import numpy as np
from scipy.interpolate import CubicSpline
from OCP.Geom import Geom_BSplineSurface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.collections import Array1_double, Array1_int, Array2_double, Array2_gp_Pnt
from OCP.gp import gp_Pnt


def row(kind, values):
    a = kind(1, len(values))
    for i, v in enumerate(values):
        a.SetValue(i + 1, v)
    return a


def smooth_side(rows, weights, knots, mults, degree):
    # a cubic Bezier piece per span, from the values and slopes of the spline through each row of poles
    s = CubicSpline(u, np.array(rows), axis=0, bc_type='natural')
    q = [s(u[0])]
    for lo, hi in zip(u, u[1:]):
        q += [s(lo) + s(lo, 1) * (hi - lo) / 3, s(hi) - s(hi, 1) * (hi - lo) / 3, s(hi)]
    poles, w = Array2_gp_Pnt(1, len(weights), 1, len(q)), Array2_double(1, len(weights), 1, len(q))
    for j, r in enumerate(q):
        for i, p in enumerate(r):
            poles.SetValue(i + 1, j + 1, gp_Pnt(*map(float, p)))
            w.SetValue(i + 1, j + 1, weights[i])
    surface = Geom_BSplineSurface(poles, w, row(Array1_double, knots), row(Array1_double, u), row(Array1_int, mults),
                                  row(Array1_int, [4] + [3] * (len(u) - 2) + [4]), degree, 3)
    for k in range(2, len(u)):
        assert surface.RemoveVKnot(k, 1, 1e-9)
    side = Face(BRepBuilderAPI_MakeFace(surface, 1e-7).Face())
    flat = np.linalg.matrix_rank(np.concatenate(q) - q[0][0], tol=1e-9) == 2
    return Face(side.outer_wire()) if flat else side


faces = [smooth_side(*x) for x in sides] + caps
shape = Solid(Shell(faces))
shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())
"""


def smooth_ref(sections, centres):
    sides, caps = [], []
    for curves in zip(*sections):
        if isinstance(curves[0], Seg):
            sides.append(([[c.a.tolist(), c.b.tolist()] for c in curves], [1.0, 1.0], [0.0, 1.0], [2, 2], 1))
        else:  # whole circles: the square around each
            w = math.sqrt(0.5)
            ring = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0)]
            sides.append(([[(c.c + c.r * (x * c.x + y * c.y)).tolist() for x, y in ring] for c in curves],
                          [1.0, w] * 4 + [1.0], [0.0, 0.25, 0.5, 0.75, 1.0], [3, 2, 2, 2, 3], 2))
    for s in (sections[0], sections[-1]):
        if isinstance(s[0], Seg):
            caps.append(f"Face(Wire.make_polygon({[tuple(c.a.tolist()) for c in s]!r}))")
        else:
            caps.append(f"Pos{tuple(s[0].c.tolist())!r} * Face(Wire.make_circle({s[0].r!r}))")
    return f"u = {Smooth(centres).u.tolist()!r}\nsides = {sides!r}\ncaps = [{', '.join(caps)}]" + SMOOTH_REF


def write_smooth(job):
    name, title, body, note, sections, centres, faces, published, sweeps = job

    def check(s, c):
        for a, b in zip(s, s[1:]):
            if len(a) > 1:
                nearest(a, b)
        v, a, m, sides = smooth_solid(s, c)
        lo, hi = smooth_box(s, c)
        code = smooth_ref(s, c)
        got = run_reference(code, SPLIT_TAIL)
        assert abs(v - got["volume_mm3"]) < 5e-7 * v, (name, v, got)
        assert abs(a - got["area_mm2"]) < 5e-7 * a, (name, a, got)
        assert np.allclose(m, got["center_of_mass_mm"], atol=3e-6), (name, m, got)
        assert np.allclose([*lo, *hi], got["bbox_min_mm"] + got["bbox_max_mm"], atol=2e-5), (name, lo, hi, got)
        return {"volume_mm3": float(v), "area_mm2": float(a), "center_of_mass_mm": clean(m), "bbox_min_mm": lo, "bbox_max_mm": hi}, code, sides

    values, code, sides = check(sections, centres)
    expected = {"note": note, "codes": [], "info": ["I4201"] * len(sections), **values, "topology": {"solids": 1, "faces": faces}}
    if published:
        expected["published"] = {k: [v if isinstance(v, dict) else {"type": "bspline", "area_mm2": float(sides[v])}] for k, v in published.items()}
    if sweeps:
        expected["sweeps"] = [{"set": text, **check(s, c)[0]} for text, s, c in sweeps]
    if published:
        seen = look({k: v[0] for k, v in expected["published"].items()})
        write_case(name, title, body, expected, code + "\n" + seen + look_tail(SPLIT_TAIL), tail="")
    else:
        write_case(name, title, body, expected, code, tail=SPLIT_TAIL)


SMOOTH = []


def rects(*items):
    """Sections (w, h, z) about the z axis, and their centroids."""
    return [polygon(box_points(*q)) for q in items], [(0, 0, q[2]) for q in items]


SMOOTH.append(("lft_smooth", "A smooth loft of three sections",
               "  param h = 40 mm range(32 mm, 44 mm)\n" + UP + UPPER + sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=20 mm h=30 mm")
               + "  sketch b on up {\n    line l0 start=(15 mm, h / 2) end=(-15 mm, h / 2)\n    line l1 start=(-15 mm, h / 2) end=(-15 mm, -h / 2)\n"
               "    line l2 start=(-15 mm, -h / 2) end=(15 mm, -h / 2)\n    line l3 start=(15 mm, -h / 2) end=(15 mm, h / 2)\n  }\n"
               + sketch("c", "high", "rect r center=(0 mm, 0 mm) w=16 mm h=24 mm") + "  loft l sections=[a.r, b, c.r]\n"
               "\n  publish bottom = l.cap_start\n  publish top = l.cap_end\n  publish front = l.side(a.r.bottom)\n",
               "The middle section is drawn from another corner. The width at the height z is the natural cubic spline through 20, 30 and 16, "
               "the depth the one through 30, 40 and 24; both are a little larger somewhere than at the middle section. No I5011.",
               *rects((20, 30, 0), (30, 40, 20), (16, 24, 40)), 6,
               {"bottom": {"type": "plane", "normal": [0.0, 0.0, -1.0], "point_mm": [0.0, 0.0, 0.0], "area_mm2": 600.0},
                "top": {"type": "plane", "normal": [0.0, 0.0, 1.0], "point_mm": [0.0, 0.0, 40.0], "area_mm2": 384.0}, "front": 0},
               [({"h": "36 mm"}, *rects((20, 30, 0), (30, 36, 20), (16, 24, 40)))]))


def flat_front(sections):
    """The front side (y = -10) of sections whose depth is the same: its area and centroid."""
    s = Smooth([(0, 0, z) for _, z in sections])
    w = np.array([q[0] for q in sections], float)
    a = m = 0.0
    for lo, hi in zip(s.u, s.u[1:]):
        for t, wt in zip(UX, UW):
            z = lo + (hi - lo) * t
            v = wt * (hi - lo) * (s.at(z)[0] @ w)
            a, m = a + v, m + v * z
    return {"type": "plane", "normal": [0.0, -1.0, 0.0], "point_mm": [0.0, -10.0, float(m / a)], "area_mm2": float(a)}


STEPS = [(20, 0), (28, 10), (12, 40), (18, 55)]
SMOOTH.append(("lft_smooth_flat", "A smooth loft of four sections with two flat sides",
               "".join(f"  plane p{i} from=plane.XY offset={z} mm\n" for i, (_, z) in enumerate(STEPS) if i)
               + "".join(sketch(f"s{i}", f"p{i}" if i else "plane.XY", f"rect r center=(0 mm, 0 mm) w={w} mm h=20 mm") for i, (w, _) in enumerate(STEPS))
               + "  loft l sections=[s0.r, s1.r, s2.r, s3.r]\n\n  publish front = l.side(s0.r.bottom)\n  publish right = l.side(s0.r.right)\n",
               "The sections lie 10, 30 and 15 mm apart, and so do the parameters of the splines. The depth stays 20 mm: the front and "
               "the back are planes with curved edges.",
               *rects(*[(w, 20, z) for w, z in STEPS]), 6, {"front": flat_front(STEPS), "right": 1}, None))

R, Q = 40.0, math.sqrt(0.5)


def bend_section(o, y, centre, out):
    """A rectangle 2o by 2y about `centre`, its first axis pointing out of the bend."""
    return polygon([np.array(centre) + s * o * np.array(out) + np.array([0, t * y, 0]) for s, t in ((1, -1), (-1, -1), (-1, 1), (1, 1))])


ELBOW = [((0, 0, 0), (-1, 0, 0), 10, 8), ((R - R * Q, 0, R * Q), (-Q, 0, Q), 7, 6), ((R, 0, R), (0, 0, 1), 10, 8)]
SMOOTH.append(("lft_smooth_bend", "A smooth loft around a bend",
               f"  plane mid from=plane.XY offset={R * Q!r} mm angle=45 deg about=axis.Y\n  plane side from=plane.YZ offset=40 mm\n"
               + sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=20 mm h=16 mm")
               + sketch("b", "mid", f"rect r center=({R * Q - R!r} mm, 0 mm) w=14 mm h=12 mm")
               + sketch("c", "side", "rect r center=(0 mm, 40 mm) w=16 mm h=20 mm") + "  loft l sections=[a.r, b.r, c.r]\n",
               "The sections stand at 0, 45 and 90 deg of a quarter circle. The parameters of the splines are the distances of the "
               "sections' centroids, the same for the outer edges, which are longer, and the inner ones.",
               [bend_section(o, y, c, out) for c, out, o, y in ELBOW], [q[0] for q in ELBOW], 6, None, None))

ROUND = [((0, 0, 0), 10), ((5, 0, 15), 6), ((2, 3, 40), 9)]
SMOOTH.append(("lft_smooth_round", "A smooth loft of three circles",
               "  plane mid from=plane.XY offset=15 mm\n" + UPPER
               + "".join(sketch(n, p, f"circle c center=({c[0]} mm, {c[1]} mm) r={r} mm") for n, p, (c, r) in zip("abc", ("plane.XY", "mid", "high"), ROUND))
               + "  loft l sections=[a.c, b.c, c.c]\n\n  publish side = l.side(a.c)\n",
               "Points at the same angle belong together, so every level is a circle; its centre and radius follow the splines, whose parameters "
               "are the distances of the centres, sqrt(250) and sqrt(643).",
               [[Arc(c, (1, 0, 0), (0, 1, 0), float(r), 0, 2 * PI)] for c, r in ROUND], [q[0] for q in ROUND], 3, {"side": 0}, None))


def errors():
    rect_a = sketch("a", "plane.XY", "rect r center=(0 mm, 0 mm) w=16 mm h=16 mm")
    write_error("lft_err_count", "Sections with different numbers of segments",
                UP + rect_a + sketch("b", "up", "circle c center=(0 mm, 0 mm) r=6 mm") + "  loft l sections=[a.r, b.c]\n",
                "E5003", "loft l", "Four segments and one; a circle of four arcs would do.")
    write_error("lft_err_hole", "A section with a hole",
                UP + sketch("a", "plane.XY", "circle c center=(0 mm, 0 mm) r=10 mm", "circle d center=(0 mm, 0 mm) r=4 mm")
                + sketch("b", "up", "circle c center=(0 mm, 0 mm) r=8 mm") + "  loft l sections=[a, b.c]\n",
                "E5005", "loft l", "A section is one closed profile without holes.")
    write_error("lft_err_turned", "A square and the same turned by 45 deg",
                UP + rect_a + sketch("b", "up", *chain("l", [(8, 0), (0, 8), (-8, 0), (0, -8)])) + "  loft l sections=[a.r, b] ruled\n",
                "E5003", "loft l", "Each corner is as near to the one before as to the one after.")
    write_error("lft_err_back", "A loft that turns back",
                UP + UPPER + rect_a + sketch("b", "high", "rect r center=(0 mm, 0 mm) w=16 mm h=16 mm")
                + sketch("c", "up", "rect r center=(0 mm, 0 mm) w=10 mm h=10 mm") + "  loft l sections=[a.r, b.r, c.r] ruled\n",
                "E5002", "loft l", "The third section lies between the first two.")
    write_error("lft_err_beside", "A section beside the plane of the other",
                "  plane side from=plane.YZ offset=30 mm\n" + rect_a + sketch("b", "side", "rect r center=(0 mm, 0 mm) w=16 mm h=10 mm")
                + "  loft l sections=[a.r, b.r]\n",
                "E5002", "loft l", "The centre of the second section lies in the plane of the first, so there is no way to leave it.")
    dip = Smooth([(0, 0, 0), (0, 0, 10), (0, 0, 40)])
    assert min(dip.at(u)[0] @ [30, 2, 20] for u in np.linspace(0, 40, 81)) < -5
    write_error("lft_err_cross", "A smooth loft whose sides cross",
                "  plane near from=plane.XY offset=10 mm\n" + UPPER
                + "".join(sketch(n, p, f"rect r center=(0 mm, 0 mm) w={w} mm h=30 mm") for n, p, w in [("a", "plane.XY", 30), ("b", "near", 2), ("c", "high", 20)])
                + "  loft l sections=[a.r, b.r, c.r]\n",
                "E5004", "loft l", "The spline through the widths 30, 2 and 20 falls below 0 after the second section.")


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        list(pool.map(write_valid, JOBS))
        list(pool.map(write_smooth, SMOOTH))
    errors()
