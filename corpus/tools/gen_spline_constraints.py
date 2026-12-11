#!/usr/bin/env python3
"""Corpus cases for splines as constrained curves (spec/spline-constraints.md, spec/sketch.md § Splines):
spl_*.

The splines are evaluated with scipy, independently of the piecewise Bezier form the generator also
writes: `CubicSpline` with chord-length parameters for `through=` (natural, clamped to a unit tangent,
or periodic) and `BSpline` for `points=` (clamped, or uniform periodic). The Bezier form of every span
is asserted against them. Solved coordinates come from a Newton solve of each case's own equations,
written here from the chapter's definitions with finite-difference Jacobians; every case is fully
constrained, so the solution is the root nearest the starting values. Profiles are extruded and their
measures, computed by Green's theorem over the boundary, are asserted against build123d, which builds
each spline as one B-spline edge from the Bezier spans. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_spline_constraints.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

import numpy as np
from scipy.interpolate import BSpline, CubicSpline
from scipy.optimize import minimize_scalar

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PY, REF_HEAD, ROOT, write  # noqa: E402

XS, WS = np.polynomial.legendre.leggauss(40)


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


REF_SPLINE = (
    "def bezier_spans(poles):\n"
    '    """One B-spline edge of degree 3 from the poles of its cubic Bezier spans, end to end."""\n'
    "    n = (len(poles) - 1) // 3\n"
    "    knots = [0.0] * 4 + [float(i) for i in range(1, n) for _ in range(3)] + [float(n)] * 4\n"
    "    return Edge.make_bspline([Vector(x, y, 0) for x, y in poles], knots, 3)\n\n\n"
)

REF_TAIL = _topology_rule() + (
    "shape = shape.clean()\n"
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "from OCP.GeomAbs import GeomAbs_C3\n"
    "from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideContinuity\n"
    "# OCCT integrates a face swept from a B-spline of several spans wrongly (by about 4e-5); split at the\n"
    "# knots into polynomial patches, it is right\n"
    "_d = ShapeUpgrade_ShapeDivideContinuity(shape.wrapped)\n"
    "_d.SetBoundaryCriterion(GeomAbs_C3)\n"
    "_d.SetPCurveCriterion(GeomAbs_C3)\n"
    "_d.SetSurfaceCriterion(GeomAbs_C3)\n"
    "_d.Perform()\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(_d.Result(), _v, 1e-12, False)\n"
    "BRepGProp.SurfaceProperties_s(_d.Result(), _a, 1e-12)\n"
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


# --- splines (spec/sketch.md § Splines) ---------------------------------------------------------------

class Spline:
    """A sketch spline as scipy evaluates it: `f(u)`, its derivatives, and the parameters where its
    polynomial pieces meet (`breaks`)."""

    def __init__(self, f, breaks):
        self.f, self.breaks = f, np.asarray(breaks, float)
        self.d1, self.d2 = f.derivative(1), f.derivative(2)
        self.lo, self.hi = float(self.breaks[0]), float(self.breaks[-1])

    def at(self, u):
        return np.asarray(self.f(u), float)

    def bezier(self):
        """Poles of the cubic Bezier spans, end to end (shared poles once): B0 = s(a),
        B1 = s(a) + s'(a) h / 3, B2 = s(b) - s'(b) h / 3, B3 = s(b), exact for pieces of degree <= 3."""
        poles = [self.at(self.lo)]
        for a, b in zip(self.breaks[:-1], self.breaks[1:]):
            h = b - a
            db = np.asarray(self.d1(b), float)  # s' is continuous at the breaks
            poles += [self.at(a) + np.asarray(self.d1(a), float) * h / 3, self.at(b) - db * h / 3,
                      self.at(b)]
        poles = [np.array(p, float) for p in poles]
        # every span reproduces the spline
        for k, (a, b) in enumerate(zip(self.breaks[:-1], self.breaks[1:])):
            b0, b1, b2, b3 = poles[3 * k:3 * k + 4]
            for t in np.linspace(0, 1, 9):
                bez = (1 - t) ** 3 * b0 + 3 * t * (1 - t) ** 2 * b1 + 3 * t * t * (1 - t) * b2 + t ** 3 * b3
                assert np.linalg.norm(bez - self.at(a + t * (b - a))) < 1e-9, (k, t)
        return poles

    def piece(self):
        return [(self.at, lambda u: np.asarray(self.d1(u), float), a, b)
                for a, b in zip(self.breaks[:-1], self.breaks[1:])]


def through(pts, closed=False, start=None, end=None):
    """`through=`: chord-length parameters; natural ends, a unit tangent at an angle (radians), or
    periodic."""
    q = np.array(pts, float)
    if closed:
        q = np.vstack([q, q[:1]])
    u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    if closed:
        bc = "periodic"
    else:
        ends = [(1, np.array([math.cos(a), math.sin(a)])) if a is not None else (2, np.zeros(2))
                for a in (start, end)]
        bc = tuple(ends)
    return Spline(CubicSpline(u, q, bc_type=bc), u)


def control(pts, closed=False):
    """`points=`: the clamped B-spline of degree min(3, m - 1), or the uniform periodic cubic one."""
    p = np.array(pts, float)
    m = len(p)
    if closed:
        c = np.vstack([p[-1:], p, p[:2]])
        s = Spline(BSpline(np.arange(-3, m + 4, dtype=float), c, 3), np.arange(m + 1, dtype=float))
        # span k is the Bezier curve of spec/sketch.md § Splines
        poles = s.bezier()
        for k in range(m):
            a, b, c2, d = p[(k - 1) % m], p[k], p[(k + 1) % m], p[(k + 2) % m]
            want = [(a + 4 * b + c2) / 6, (2 * b + c2) / 3, (b + 2 * c2) / 3, (b + 4 * c2 + d) / 6]
            for x, y in zip(poles[3 * k:3 * k + 4], want):
                assert np.linalg.norm(x - y) < 1e-12
        return s
    d = min(3, m - 1)
    knots = [0.0] * (d + 1) + [float(i) for i in range(1, m - d)] + [float(m - d)] * (d + 1)
    return Spline(BSpline(np.array(knots), p, d), np.arange(m - d + 1, dtype=float))


def cross(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def curvature(s, u):
    d1, d2 = np.asarray(s.d1(u), float), np.asarray(s.d2(u), float)
    return cross(d1, d2) / np.linalg.norm(d1) ** 3


def stationary(g, lo, hi, guess, h=1e-7):
    """The root of g (a scalar function of the curve parameter) nearest `guess` in [lo, hi]: a scan
    for sign changes, then bisection."""
    us = np.linspace(lo, hi, 4001)
    vals = [g(u) for u in us]
    roots = []
    for a, b, fa, fb in zip(us[:-1], us[1:], vals[:-1], vals[1:]):
        if fa == 0:
            roots.append(a)
        elif fa * fb < 0:
            for _ in range(200):
                mid = 0.5 * (a + b)
                if g(mid) * fa <= 0:
                    b = mid
                else:
                    a, fa = mid, g(mid)
            roots.append(0.5 * (a + b))
    assert roots, "no stationary point"
    return min(roots, key=lambda r: abs(r - guess))


def newton(x0, f, tol=1e-13):
    """Solves f(x) = 0 (as many equations as unknowns) from x0 by Newton's method with a
    finite-difference Jacobian, halving a step that does not reduce the residual; asserts that it
    converges and that the Jacobian is regular there."""
    x = np.array(x0, float)

    def jac(x):
        r = np.asarray(f(x), float)
        j = np.zeros((len(r), len(x)))
        for k in range(len(x)):
            h = 1e-7 * max(1.0, abs(x[k]))
            xp, xm = x.copy(), x.copy()
            xp[k] += h
            xm[k] -= h
            j[:, k] = (np.asarray(f(xp)) - np.asarray(f(xm))) / (2 * h)
        return r, j

    for _ in range(200):
        r, j = jac(x)
        if np.max(np.abs(r)) < tol:
            break
        step = np.linalg.lstsq(j, -r, rcond=None)[0]
        t = 1.0
        while t > 1e-6 and np.linalg.norm(f(x + t * step)) >= np.linalg.norm(r):
            t /= 2
        x = x + t * step
    r, j = jac(x)
    assert np.max(np.abs(r)) < 1e-11, r
    assert np.linalg.matrix_rank(j) == len(x)
    return x


# --- measures of an extruded profile --------------------------------------------------------------------

def line_piece(a, b):
    a, b = np.array(a, float), np.array(b, float)
    return [(lambda t: a + t * (b - a), lambda t: b - a, 0.0, 1.0)]


def arc_piece(c, r, t0, t1):
    c = np.array(c, float)
    return [(lambda t: c + r * np.array([math.cos(t), math.sin(t)]),
             lambda t: r * np.array([-math.sin(t), math.cos(t)]), t0, t1)]


def profile_measures(loops, height):
    """Volume, area, centre of mass and box of a profile extruded `height` along +Z. `loops` are lists
    of pieces (point and derivative functions over a range), the outer loop counterclockwise and
    holes clockwise."""
    area = mx = my = perim = 0.0
    lo, hi = np.array([np.inf, np.inf]), np.array([-np.inf, -np.inf])
    for loop in loops:
        for f, df, a, b in loop:
            h = (b - a) / 2
            for x, w in zip(XS, WS):
                u = a + h * (x + 1)
                p, d = f(u), df(u)
                area += w * h * 0.5 * (p[0] * d[1] - p[1] * d[0])
                mx += w * h * 0.5 * p[0] * p[0] * d[1]
                my -= w * h * 0.5 * p[1] * p[1] * d[0]
                perim += w * h * float(np.linalg.norm(d))
            for k in range(2):
                for sign in (1, -1):
                    us = np.linspace(a, b, 801)
                    vals = [sign * f(u)[k] for u in us]
                    i = int(np.argmin(vals))
                    l, r = us[max(i - 1, 0)], us[min(i + 1, len(us) - 1)]
                    best = minimize_scalar(lambda u: sign * f(u)[k], bounds=(l, r), method="bounded",
                                           options={"xatol": 1e-13})
                    v = min(sign * f(best.x)[k], vals[i])
                    if sign == 1:
                        lo[k] = min(lo[k], v)
                    else:
                        hi[k] = max(hi[k], -v)
    assert area > 0
    return {"volume_mm3": area * height, "area_mm2": 2 * area + perim * height,
            "center_of_mass_mm": [mx / area, my / area, height / 2],
            "bbox_min_mm": [float(lo[0]), float(lo[1]), 0.0],
            "bbox_max_mm": [float(hi[0]), float(hi[1]), float(height)]}


# --- writing ----------------------------------------------------------------------------------------------

def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    return d


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + REF_SPLINE + code + "\n" + REF_TAIL], capture_output=True,
                         text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def check(name, m, faces, ref, rtol=1e-9):
    got = run_reference(ref)
    for k in ("volume_mm3", "area_mm2"):
        if abs(got[k] - m[k]) > rtol * m[k]:
            sys.exit(f"{name}: {k} {m[k]} vs build123d {got[k]}")
    for k in ("center_of_mass_mm", "bbox_min_mm", "bbox_max_mm"):
        for a, b in zip(got[k], m[k]):
            if abs(a - b) > 1e-6:
                sys.exit(f"{name}: {k} {m[k]} vs build123d {got[k]}")
    if got["topology"] != {"solids": 1, "faces": faces}:
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")


def points_json(pts):
    return {k: [round(float(v[0]), 12) + 0.0, round(float(v[1]), 12) + 0.0] for k, v in pts.items()}


def sketch_case(name, title, body, note, points, dof=0, solid=None):
    """`solid`: (measures, faces, reference) of the part, checked against build123d."""
    expected = {"note": note, "codes": [], "dof": dof, "points": points_json(points)}
    if solid:
        m, faces, ref = solid
        check(name, m, faces, ref)
        expected.update(m)
        expected["topology"] = {"solids": 1, "faces": faces}
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if solid:
        write(os.path.join(d, "reference.py"), REF_HEAD + REF_SPLINE + solid[2] + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at, note, version="0.2", fails=True, conflict=None, info=None):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at, lines)
    expected = {"codes": [code], "lines": lines, "fails": fails, "note": note}
    if conflict:
        expected["conflict"] = conflict
    if info:
        expected["info"] = info
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def poles_text(poles):
    return "[" + ", ".join(f"({float(p[0])!r}, {float(p[1])!r})" for p in poles) + "]"


# 1. spl_profile: a plate whose flank is a spline through three points, tangent to the base line at
# its start and to the top arc at its end (G1 joins); the middle point is solved
def profile_flank(p1):
    return through([(40, 0), tuple(p1), (62, 30)])


def g1_equations(x):
    s = profile_flank(x)
    return [cross(s.d1(s.lo), (1, 0)), float(np.dot(s.d1(s.hi), (1, 0)))]


p1 = newton([55, 3], g1_equations)
flank = profile_flank(p1)
profile = [line_piece((0, 0), (40, 0)) + flank.piece() + arc_piece((50, 30), 12, 0, math.pi)
           + line_piece((38, 30), (0, 30)) + line_piece((0, 30), (0, 0))]
sketch_case(
    "spl_profile", "A spline flank with tangent joins",
    "  sketch s on plane.XY {\n"
    "    line base start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n"
    "    spline flank through=[base.end, (55 mm, 3 mm), (62 mm, 30 mm)]\n"
    "    arc top center=(50 mm, 30 mm) start=flank.p2 end=(38 mm, 30 mm)\n"
    "    line back start=top.end end=(0 mm, 30 mm)\n"
    "    line side start=back.end end=base.start\n"
    "    constrain fix(base.start)\n"
    "    constrain fix(base.end)\n"
    "    constrain fix(top.center)\n"
    "    constrain fix(top.start)\n"
    "    constrain fix(top.end)\n"
    "    constrain fix(back.end)\n"
    "    constrain tangent(base, flank)\n"
    "    constrain tangent(flank, top)\n"
    "  }\n"
    "  extrude plate from s distance=10 mm\n",
    "The flank is the natural cubic spline with chord-length parameters through (40, 0), its middle "
    "point and (62, 30). Tangent to the base, it leaves horizontally; tangent to the arc about (50, 30), "
    "it arrives vertically. Those two equations fix the middle point (spec/spline-constraints.md "
    "§ Tangent at a shared end). The plate is the profile extruded 10 mm.",
    {"flank.p1": p1, "flank.p0": (40, 0), "flank.p2": (62, 30)},
    solid=(profile_measures(profile, 10), 7,
           f"flank = bezier_spans({poles_text(flank.bezier())})\n"
           "base = Face(Wire([Edge.make_line((0, 0), (40, 0)), flank,\n"
           "                  Edge.make_three_point_arc(Vector(62, 30), Vector(50, 42), Vector(38, 30)),\n"
           "                  Edge.make_line((38, 30), (0, 30)), Edge.make_line((0, 30), (0, 0))]))\n"
           "shape = extrude(base, 10)\n"),
)

# 2. spl_on_curve: points on a quadratic control spline, an interpolating spline and a closed control
# spline, each at a given x
quad = control([(0, 0), (20, 30), (40, 0)])
fit = through([(0, 40), (20, 65), (45, 50), (60, 70)])
ring = control([(80, 0), (110, 0), (110, 30), (80, 30)], closed=True)


def on_at_x(s, x, start):
    u = stationary(lambda u: s.at(u)[0] - x, s.lo, s.hi,
                   min(np.linspace(s.lo, s.hi, 2001), key=lambda u: np.linalg.norm(s.at(u) - start)))
    return s.at(u)


q1 = on_at_x(quad, 15, (15, 12))
assert abs(q1[1] - 14.0625) < 1e-12  # x = 40 t, y = 60 t (1 - t)
q2 = on_at_x(fit, 30, (30, 60))
q3 = on_at_x(ring, 95, (95, 28))
assert q3[1] > 15
sketch_case(
    "spl_on_curve", "Points on splines",
    "  sketch s on plane.XY {\n"
    "    spline quad points=[(0 mm, 0 mm), (20 mm, 30 mm), (40 mm, 0 mm)]\n"
    "    spline fit through=[(0 mm, 40 mm), (20 mm, 65 mm), (45 mm, 50 mm), (60 mm, 70 mm)]\n"
    "    spline ring points=[(80 mm, 0 mm), (110 mm, 0 mm), (110 mm, 30 mm), (80 mm, 30 mm)] closed\n"
    "    point q1 at=(15 mm, 12 mm)\n"
    "    point q2 at=(30 mm, 60 mm)\n"
    "    point q3 at=(95 mm, 28 mm)\n"
    + "".join(f"    constrain fix({e}.p{i})\n" for e, n in (("quad", 3), ("fit", 4), ("ring", 4))
              for i in range(n)) +
    "    constrain on_curve(q1, quad)\n"
    "    constrain on_curve(q2, fit)\n"
    "    constrain on_curve(q3, ring)\n"
    "    constrain hdistance(quad.p0, q1) = 15 mm\n"
    "    constrain hdistance(fit.p0, q2) = 30 mm\n"
    "    constrain hdistance(ring.p3, q3) = 15 mm\n"
    "  }\n",
    "Each point keeps its x and lies on its spline: on the quadratic Bezier curve x = 40 t, "
    "y = 60 t (1 - t), so y = 14.0625 at x = 15; on the natural chord-length cubic through four points; "
    "on the periodic cubic B-spline of a 30 mm square, on its upper side, where the point starts "
    "(spec/sketch.md § Splines, spec/spline-constraints.md § A point on a spline).",
    {"q1.at": q1, "q2.at": q2, "q3.at": q3},
)

# 3. spl_tangent_along: lines and a circle tangent to splines away from their ends
arch = control([(0, 0), (10, 30), (30, 30), (40, 0)])
hill = through([(60, 0), (70, 20), (85, 25), (100, 5)])


def top_of(s):
    u = stationary(lambda u: float(s.d1(u)[1]), s.lo, s.hi, 0.5 * (s.lo + s.hi))
    return s.at(u)


arch_top = top_of(arch)
assert abs(arch_top[1] - 22.5) < 1e-12  # y = 90 t (1 - t)
hill_top = top_of(hill)


def circle_on(s, cx, r, y0):
    """The centre (cx, y) of a circle of radius r tangent to s from below, nearest y0."""
    def gap(y):
        c = np.array([cx, y])
        u = stationary(lambda u: float(np.dot(s.at(u) - c, s.d1(u))), s.lo, s.hi,
                       min(np.linspace(s.lo, s.hi, 2001), key=lambda u: np.linalg.norm(s.at(u) - c)))
        return float(np.linalg.norm(s.at(u) - c)) - r
    y = newton([y0], lambda v: [gap(v[0])])[0]
    return np.array([cx, y])


k_center = circle_on(arch, 30, 6, 10)
sketch_case(
    "spl_tangent_along", "Lines and a circle tangent along splines",
    "  sketch s on plane.XY {\n"
    "    spline arch points=[(0 mm, 0 mm), (10 mm, 30 mm), (30 mm, 30 mm), (40 mm, 0 mm)]\n"
    "    spline hill through=[(60 mm, 0 mm), (70 mm, 20 mm), (85 mm, 25 mm), (100 mm, 5 mm)]\n"
    "    line l start=(0 mm, 25 mm) end=(40 mm, 25 mm) construction\n"
    "    line m start=(60 mm, 30 mm) end=(100 mm, 30 mm) construction\n"
    "    circle k center=(30 mm, 10 mm) r=6 mm\n"
    + "".join(f"    constrain fix({e}.p{i})\n" for e in ("arch", "hill") for i in range(4)) +
    "    constrain horizontal(l)\n"
    "    constrain vertical(l.start, arch.p0)\n"
    "    constrain vertical(l.end, arch.p3)\n"
    "    constrain tangent(l, arch)\n"
    "    constrain horizontal(m)\n"
    "    constrain vertical(m.start, hill.p0)\n"
    "    constrain vertical(m.end, hill.p3)\n"
    "    constrain tangent(m, hill)\n"
    "    constrain vertical(k.center, arch.p2)\n"
    "    constrain tangent(k, arch)\n"
    "  }\n",
    "A horizontal line tangent to a spline touches it at its highest point: y = 22.5 on the cubic "
    "Bezier arch (y = 90 t (1 - t)), and the top of the natural chord-length cubic through four points. "
    "The circle of radius 6 under the arch, its centre at x = 30, rises until the arch is 6 from it "
    "(spec/spline-constraints.md § Tangent along a spline).",
    {"l.start": (0, arch_top[1]), "l.end": (40, arch_top[1]), "m.start": (60, hill_top[1]),
     "m.end": (100, hill_top[1]), "k.center": k_center},
)

# 4. spl_end_tangent: a spline through three fixed points with given end tangents; a line along its
# top and a line leaving its end tangentially
bow = through([(0, 0), (30, 10), (60, 0)], start=math.radians(60), end=math.radians(-30))
bow_top = top_of(bow)
exit_end = np.array([60, 0]) + 20 * np.array([math.cos(math.radians(-30)), math.sin(math.radians(-30))])
assert np.linalg.norm(unit(bow.d1(bow.hi)) - unit(exit_end - (60, 0))) < 1e-12
sketch_case(
    "spl_end_tangent", "End tangents of an interpolating spline",
    "  sketch s on plane.XY {\n"
    "    spline bow through=[(0 mm, 0 mm), (30 mm, 10 mm), (60 mm, 0 mm)] start_tangent=60 deg end_tangent=-30 deg\n"
    "    line top start=(0 mm, 20 mm) end=(60 mm, 20 mm) construction\n"
    "    line exit start=bow.p2 end=(75 mm, -12 mm)\n"
    "    constrain fix(bow.p0)\n"
    "    constrain fix(bow.p1)\n"
    "    constrain fix(bow.p2)\n"
    "    constrain horizontal(top)\n"
    "    constrain vertical(top.start, bow.p0)\n"
    "    constrain vertical(top.end, bow.p2)\n"
    "    constrain tangent(top, bow)\n"
    "    constrain tangent(bow, exit)\n"
    "    constrain distance(exit) = 20 mm\n"
    "  }\n",
    "The spline leaves at 60 deg and arrives at -30 deg, with unit derivatives there "
    "(spec/sketch.md § Splines). The horizontal line touches its highest point. The 20 mm line "
    "continues it from its end at -30 deg (spec/spline-constraints.md § End tangents).",
    {"top.start": (0, bow_top[1]), "top.end": (60, bow_top[1]), "exit.end": exit_end},
)

# 5. spl_curvature: G2 joins. A line, a cubic control spline and an arc of radius 100; and two cubic
# control splines


def g2_line_arc(x):
    s = control([(20, 0), (x[0], x[1]), (x[2], x[3]), (50, 20)])
    c = np.array([-30, 80])
    return [cross(s.d1(s.lo), (1, 0)), curvature(s, s.lo),
            float(np.dot(s.d1(s.hi), np.array([50, 20]) - c)), curvature(s, s.hi) - 1 / 100]


g2 = newton([24, 1, 34, 1], g2_line_arc)
assert np.linalg.norm(g2 - [23.28125, 0, 35, 0]) < 1e-9
lead = control([(0, 40), (10, 40), (20, 45), (30, 55)])


def g2_splines(x):
    t = control([(30, 55), (x[0], x[1]), (50, 80), (55, 95)])
    return [cross(lead.d1(lead.hi), t.d1(t.lo)), curvature(lead, lead.hi) - curvature(t, t.lo)]


v1 = newton([38, 62], g2_splines)
assert np.linalg.norm(v1 - [40, 65]) < 1e-9  # 5 / (3 sqrt2 t^2) = 1 / (60 sqrt2) along (1, 1)
sketch_case(
    "spl_curvature", "Curvature-continuous joins",
    "  sketch s on plane.XY {\n"
    "    line l start=(0 mm, 0 mm) end=(20 mm, 0 mm)\n"
    "    spline s points=[l.end, (24 mm, 1 mm), (34 mm, 1 mm), (50 mm, 20 mm)]\n"
    "    arc a center=(-30 mm, 80 mm) start=s.p3 end=(70 mm, 80 mm)\n"
    "    spline u points=[(0 mm, 40 mm), (10 mm, 40 mm), (20 mm, 45 mm), (30 mm, 55 mm)]\n"
    "    spline v points=[u.p3, (38 mm, 62 mm), (50 mm, 80 mm), (55 mm, 95 mm)]\n"
    "    constrain fix(l.start)\n"
    "    constrain fix(l.end)\n"
    "    constrain fix(a.center)\n"
    "    constrain fix(a.start)\n"
    "    constrain fix(a.end)\n"
    + "".join(f"    constrain fix(u.p{i})\n" for i in range(4)) +
    "    constrain fix(v.p2)\n"
    "    constrain fix(v.p3)\n"
    "    constrain curvature(l, s)\n"
    "    constrain curvature(s, a)\n"
    "    constrain curvature(u, v)\n"
    "  }\n",
    "The cubic Bezier from the line's end leaves along the line with zero curvature, so its next two "
    "points lie on y = 0. At the arc it is tangent (the last leg is perpendicular to the radius, so the "
    "third point is (35, 0)) and has the arc's curvature 1/100 counterclockwise, which puts the second "
    "point at x = 20 + 1181.25 / 360 = 23.28125. The second spline continues the first with the same "
    "tangent and curvature: its second point lies on the first one's last leg, 10 sqrt2 along it, where "
    "both curvatures are 1 / (60 sqrt2) (spec/spline-constraints.md § Curvature at a join).",
    {"s.p1": g2[:2], "s.p2": g2[2:], "v.p1": v1},
)

# 6. spl_closed: a plate bounded by a closed interpolating spline with a hole bounded by a closed
# control spline
outer_pts = [(0, 0), (60, -5), (70, 30), (20, 45)]
inner_pts = [(20, 10), (45, 10), (45, 25), (20, 25)]
outer = through(outer_pts, closed=True)
inner = control(inner_pts, closed=True)


def reversed_pieces(s):
    out = []
    for a, b in zip(s.breaks[:-1], s.breaks[1:]):
        out.append((lambda t, a=a, b=b: s.at(a + b - t), lambda t, a=a, b=b: -np.asarray(s.d1(a + b - t), float),
                    a, b))
    return out[::-1]


sketch_case(
    "spl_closed", "Closed splines as a profile",
    "  sketch s on plane.XY {\n"
    "    spline outer through=[" + ", ".join(f"({x} mm, {y} mm)" for x, y in outer_pts) + "] closed\n"
    "    spline inner points=[" + ", ".join(f"({x} mm, {y} mm)" for x, y in inner_pts) + "] closed\n"
    + "".join(f"    constrain fix({e}.p{i})\n" for e in ("outer", "inner") for i in range(4)) +
    "  }\n"
    "  extrude plate from s distance=8 mm\n",
    "The outline is the periodic chord-length cubic through four points, the hole the uniform periodic "
    "cubic B-spline of a rectangle's corners (spec/sketch.md § Splines); the plate is 8 mm thick.",
    {"outer.p2": (70, 30), "inner.p0": (20, 10)},
    solid=(profile_measures([outer.piece(), reversed_pieces(inner)], 8), 4,
           f"outer = bezier_spans({poles_text(outer.bezier())})\n"
           f"inner = bezier_spans({poles_text(inner.bezier())})\n"
           "base = Face(Wire([outer]), [Wire([inner])])\n"
           "shape = extrude(base, 8)\n"),
)

# --- errors ---------------------------------------------------------------------------------------------
FIT = "    spline s through=[(0 mm, 0 mm), (30 mm, 10 mm), (60 mm, 0 mm)]\n"

diag("spl_err_conflict", "A tangent against an end tangent and an angle",
     "  sketch k on plane.XY {\n"
     "    spline s through=[(0 mm, 0 mm), (30 mm, 10 mm), (60 mm, 0 mm)] start_tangent=0 deg\n"
     "    line l start=(-20 mm, -5 mm) end=s.p0\n"
     "    line ref start=(0 mm, -20 mm) end=(60 mm, -20 mm)\n"
     "    constrain horizontal(ref)\n"
     "    constrain tangent(l, s)\n"
     "    constrain angle(l, ref) = 30 deg\n"
     "  }\n",
     "E4101", "constrain angle", "The spline leaves at 0 deg, the line must continue it, and the line is "
     "at 30 deg to a horizontal line. Without any one of the four, the rest can hold; the spline's points "
     "are only starting values (spec/spline-constraints.md § End tangents).",
     conflict=["start_tangent=0 deg", "tangent(l, s)", "angle(l, ref) = 30 deg", "horizontal(ref)"])
diag("spl_err_degenerate", "A tangent at an end with no direction",
     "  sketch k on plane.XY {\n"
     "    spline s points=[(0 mm, 0 mm), (0 mm, 0 mm), (20 mm, 10 mm), (30 mm, 0 mm)]\n"
     "    line l start=(-10 mm, 0 mm) end=s.p0\n"
     "    constrain tangent(l, s)\n"
     "  }\n",
     "E4003", "constrain tangent", "The first two control points are the same, so s' is zero at the "
     "start (spec/spline-constraints.md § Degenerate splines).")
diag("spl_err_two_splines", "Two splines tangent without a shared end",
     "  sketch k on plane.XY {\n" + FIT +
     "    spline t through=[(0 mm, 20 mm), (30 mm, 30 mm), (60 mm, 20 mm)]\n"
     "    constrain tangent(s, t)\n"
     "  }\n",
     "E4003", "constrain tangent", "Two splines are tangent only at a shared end "
     "(spec/spline-constraints.md § Tangent along a spline).")
diag("spl_err_ellipse", "A spline tangent to an ellipse",
     "  sketch k on plane.XY {\n" + FIT +
     "    ellipse e center=(30 mm, 30 mm) a=10 mm b=5 mm angle=0 deg\n"
     "    constrain tangent(e, s)\n"
     "  }\n",
     "E4003", "constrain tangent", "A spline is constrained with lines, arcs, circles and splines only "
     "(spec/spline-constraints.md § Constraints with splines).")
diag("spl_err_parallel", "A spline as a line",
     "  sketch k on plane.XY {\n" + FIT +
     "    line l start=(0 mm, 20 mm) end=(60 mm, 20 mm)\n"
     "    constrain parallel(l, s)\n"
     "  }\n",
     "E4003", "constrain parallel", "`parallel` takes two lines (spec/spline-constraints.md § Constraints "
     "with splines).")
diag("spl_err_curvature_apart", "Curvature without a shared end",
     "  sketch k on plane.XY {\n" + FIT +
     "    line l start=(-20 mm, 0 mm) end=(-5 mm, 0 mm)\n"
     "    constrain curvature(l, s)\n"
     "  }\n",
     "E4003", "constrain curvature", "Curvature is matched at an end point the curves share "
     "(spec/spline-constraints.md § Curvature at a join).")
diag("spl_err_curvature_arc", "Curvature between a line and an arc",
     "  sketch k on plane.XY {\n"
     "    line l start=(0 mm, 0 mm) end=(20 mm, 0 mm)\n"
     "    arc a center=(20 mm, 10 mm) start=l.end end=(30 mm, 10 mm)\n"
     "    constrain curvature(l, a)\n"
     "  }\n",
     "E4003", "constrain curvature", "A line and an arc never have the same curvature; `curvature` needs "
     "a spline (spec/spline-constraints.md § Curvature at a join).")
diag("spl_err_closed_two", "A closed spline of two points",
     "  sketch k on plane.XY {\n"
     "    spline s points=[(0 mm, 0 mm), (30 mm, 10 mm)] closed\n"
     "  }\n",
     "E4001", "spline s", "A closed spline needs three points (spec/sketch.md § Splines).")
diag("spl_err_repeat", "An interpolating spline through the same point twice",
     "  sketch k on plane.XY {\n"
     "    spline s through=[(0 mm, 0 mm), (30 mm, 10 mm), (30 mm, 10 mm), (60 mm, 0 mm)]\n"
     "  }\n",
     "E4001", "spline s", "Consecutive equal points have no chord-length parameter between them "
     "(spec/sketch.md § Splines).")
diag("spl_err_tangent_points", "An end tangent on a control spline",
     "  sketch k on plane.XY {\n"
     "    spline s points=[(0 mm, 0 mm), (30 mm, 10 mm), (60 mm, 0 mm)] start_tangent=0 deg\n"
     "  }\n",
     "E4001", "spline s", "End tangents are for open `through=` splines (spec/spline-constraints.md "
     "§ End tangents).")
diag("spl_err_tangent_closed", "An end tangent on a closed spline",
     "  sketch k on plane.XY {\n"
     "    spline s through=[(0 mm, 0 mm), (30 mm, 10 mm), (60 mm, 0 mm)] end_tangent=0 deg closed\n"
     "  }\n",
     "E4001", "spline s", "A closed spline has no ends (spec/spline-constraints.md § End tangents).")
diag("spl_warn_redundant", "A tangent after a curvature at the same join",
     "  sketch k on plane.XY {\n"
     "    line l start=(-20 mm, -5 mm) end=(0 mm, 0 mm)\n"
     "    spline s points=[l.end, (10 mm, 2 mm), (20 mm, 6 mm), (30 mm, 0 mm)]\n"
     "    constrain curvature(l, s)\n"
     "    constrain tangent(l, s)\n"
     "  }\n",
     "W4102", "constrain tangent", "Curvature continuity includes the tangent (spec/spline-constraints.md "
     "§ Curvature at a join); the sketch stays under-constrained.", fails=False, info=["I4201"])
diag("spl_err_version_tangent", "A spline tangent under format 0.1",
     "  sketch k on plane.XY {\n" + FIT +
     "    line l start=(-20 mm, 0 mm) end=s.p0\n"
     "    constrain tangent(l, s)\n"
     "  }\n",
     "E4003", "constrain tangent", "Under format 0.1 a spline enters constraints only through its points "
     "(spec/spline-constraints.md § Format 0.1).", version="0.1")
diag("spl_err_version_curvature", "Curvature under format 0.1",
     "  sketch k on plane.XY {\n" + FIT +
     "    line l start=(-20 mm, 0 mm) end=s.p0\n"
     "    constrain curvature(l, s)\n"
     "  }\n",
     "E4002", "constrain curvature", "`curvature` is format 0.2 (spec/spline-constraints.md § Format 0.1).",
     version="0.1")
diag("spl_err_version_end_tangent", "An end tangent under format 0.1",
     "  sketch k on plane.XY {\n"
     "    spline s through=[(0 mm, 0 mm), (30 mm, 10 mm), (60 mm, 0 mm)] start_tangent=0 deg\n"
     "  }\n",
     "E5001", "start_tangent", "End tangents are format 0.2 (spec/spline-constraints.md § Format 0.1).",
     version="0.1")
