#!/usr/bin/env python3
"""Corpus cases for guided lofts (spec/features.md § Guided loft): feat_loft_guided and lft_* cases.

A guided loft carries its sections along a line or an arc in the guide's moving frame (T, N, B),
and at the fraction t of the guide the section is made of the points (1 - t) a + t b of corresponding
points. Its volume and first moments are integrals over t of the section's moments, weighted by the
Jacobian 1 - kappa n of the frame (kappa the guide's curvature), with the polygon moments exact by
Green's theorem and the circle moments in closed form, and t integrated by Gauss-Legendre quadrature.
The side area integrates |X_t x X_lambda| over each side by two-dimensional quadrature. The box is the
largest extent over t, found by sampling and refined by golden-section search. Every case is asserted
against build123d's multi-section sweep (to 1e-6: its B-spline faces approximate the exact surface to
about 1e-7). A loft between circles leaves the face count out: a kernel cuts the side at seams as it
likes (spec/naming.md § One face, several kernel faces). Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_loft_guides.py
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

XS, WS = np.polynomial.legendre.leggauss(120)


def gl(f, a, b):
    """The integral of f over [a, b] by 120-point Gauss-Legendre quadrature."""
    h = (b - a) / 2
    return float(sum(w * f(a + h * (x + 1)) for x, w in zip(XS, WS)) * h)


class Guide:
    """A line (start p0, direction T, length L, fixed normal N) or an arc (centre O, radius R, start
    angle th0 and angle th in the plane of e1, e2, counterclockwise about B = e1 x e2)."""

    def __init__(self, kind, **k):
        self.kind = kind
        for key, v in k.items():
            setattr(self, key, np.array(v, float) if isinstance(v, (list, tuple)) else v)

    def length(self):
        return self.L if self.kind == "line" else self.R * self.th

    def kappa(self):
        return 0.0 if self.kind == "line" else 1.0 / self.R

    def frame(self, t):
        """C, T, N, B at the fraction t of the guide."""
        if self.kind == "line":
            return self.p0 + t * self.L * self.T, self.T, self.N, np.cross(self.T, self.N)
        a = self.th0 + t * self.th
        e = math.cos(a) * self.e1 + math.sin(a) * self.e2
        tan = -math.sin(a) * self.e1 + math.cos(a) * self.e2
        return self.O + self.R * e, tan, -e, np.cross(self.e1, self.e2)

    def frame_dt(self, t):
        """dC/dt, dN/dt, dB/dt."""
        if self.kind == "line":
            return self.L * self.T, np.zeros(3), np.zeros(3)
        a = self.th0 + t * self.th
        de = (-math.sin(a) * self.e1 + math.cos(a) * self.e2) * self.th
        return self.R * de, -de, np.zeros(3)


def poly_moments(p):
    """Area and the integrals of n, w, n^2 and n w over the polygon p of (n, w), by Green."""
    a = sn = sw = snn = snw = 0.0
    for i in range(len(p)):
        (x0, y0), (x1, y1) = p[i], p[(i + 1) % len(p)]
        c = x0 * y1 - x1 * y0
        a += c / 2
        sn += (x0 + x1) * c / 6
        sw += (y0 + y1) * c / 6
        snn += (x0 * x0 + x0 * x1 + x1 * x1) * c / 12
        snw += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * c / 24
    return a, sn, sw, snn, snw


def circle_moments(cn, cw, r):
    a = PI * r * r
    return a, a * cn, a * cw, a * cn * cn + a * r * r / 4, a * cn * cw


def measures(g, moments):
    """Volume and centroid of the solid whose section at t has the moments `moments(t)`."""
    L, k = g.length(), g.kappa()

    def dens(t):
        a, sn, sw, snn, snw = moments(t)
        c, _, n, b = g.frame(t)
        m0, mn, mw = a - k * sn, sn - k * snn, sw - k * snw
        return m0, c * m0 + n * mn + b * mw

    vol = gl(lambda t: dens(t)[0] * L, 0, 1)
    mom = [gl(lambda t, i=i: dens(t)[1][i] * L, 0, 1) for i in range(3)]
    return vol, [m / vol for m in mom]


def side_area(g, pt, dpt, pieces):
    """The area of the side swept by the points pt(t, lam) = (n, w), with their derivatives
    dpt(t, lam) = ((n_t, w_t), (n_lam, w_lam)), over the lam ranges `pieces`."""
    def dens(t, lam):
        (n, w), ((nt, wt), (nl, wl)) = pt(t, lam), dpt(t, lam)
        _, _, nn, bb = g.frame(t)
        dc, dn, db = g.frame_dt(t)
        xt = dc + n * dn + w * db + nt * nn + wt * bb
        xl = nl * nn + wl * bb
        return float(np.linalg.norm(np.cross(xt, xl)))
    return sum(gl(lambda t: gl(lambda lam: dens(t, lam), a, b), 0, 1) for a, b in pieces)


def golden_max(f, a, b):
    phi = (math.sqrt(5) - 1) / 2
    c, d = b - phi * (b - a), a + phi * (b - a)
    for _ in range(200):
        if f(c) > f(d):
            b = d
        else:
            a = c
        c, d = b - phi * (b - a), a + phi * (b - a)
    return f(0.5 * (a + b))


def extent(f):
    """The largest value of the smooth f over t in [0, 1]: sampled, then refined."""
    ts = np.linspace(0, 1, 2001)
    vals = [f(t) for t in ts]
    i = int(np.argmax(vals))
    lo, hi = ts[max(i - 1, 0)], ts[min(i + 1, len(ts) - 1)]
    return max(vals[0], vals[-1], golden_max(f, lo, hi))


def box(g, extremes):
    """extremes(t, j) is the largest value of the j-th world coordinate over the section at t."""
    hi = [extent(lambda t, j=j: extremes(t, j, 1)) for j in range(3)]
    lo = [-extent(lambda t, j=j: extremes(t, j, -1)) for j in range(3)]
    return lo, hi


def correspond(a, b):
    """The vertices of b matched to those of a (spec/features.md § Guided loft): b read in the sense of
    a, shifted by the k that makes the sum of squared distances least; None if two shifts tie."""
    def sense(p):
        return math.copysign(1, poly_moments(p)[0])
    if sense(a) != sense(b):
        b = [b[0]] + b[:0:-1]
    sums = []
    for k in range(len(b)):
        sums.append(sum((a[i][0] - b[(i + k) % len(b)][0]) ** 2 + (a[i][1] - b[(i + k) % len(b)][1]) ** 2
                        for i in range(len(a))))
    best = min(sums)
    if sum(1 for s in sums if abs(s - best) <= 1e-9 * max(1.0, best)) > 1:
        return None
    k = sums.index(best)
    return [b[(i + k) % len(b)] for i in range(len(a))]


def circle_case(g, c0, r0, c1, r1):
    """Measures of a loft between circles: centres c0, c1 in (n, w) and radii."""
    def at(t):
        return ((1 - t) * c0[0] + t * c1[0], (1 - t) * c0[1] + t * c1[1]), (1 - t) * r0 + t * r1
    vol, com = measures(g, lambda t: circle_moments(*at(t)[0], at(t)[1]))

    def pt(t, phi):
        (cn, cw), r = at(t)
        return (cn + r * math.cos(phi), cw + r * math.sin(phi))

    def dpt(t, phi):
        dr = r1 - r0
        return ((c1[0] - c0[0] + dr * math.cos(phi), c1[1] - c0[1] + dr * math.sin(phi)),
                (-at(t)[1] * math.sin(phi), at(t)[1] * math.cos(phi)))
    area = side_area(g, pt, dpt, [(0, PI), (PI, 2 * PI)]) + PI * (r0 * r0 + r1 * r1)

    def ext(t, j, s):
        (cn, cw), r = at(t)
        c, _, n, b = g.frame(t)
        return s * (c[j] + cn * n[j] + cw * b[j]) + r * math.hypot(n[j], b[j])
    lo, hi = box(g, ext)
    return vol, area, com, lo, hi


def polygon_case(g, a, b):
    """Measures of a loft between polygons a and b of (n, w), b already matched to a."""
    m = len(a)

    def poly(t):
        return [((1 - t) * a[i][0] + t * b[i][0], (1 - t) * a[i][1] + t * b[i][1]) for i in range(m)]
    vol, com = measures(g, lambda t: poly_moments(poly(t)))

    def pt(t, lam):
        i = min(int(lam), m - 1)
        f = lam - i
        p = poly(t)
        q, r = p[i], p[(i + 1) % m]
        return ((1 - f) * q[0] + f * r[0], (1 - f) * q[1] + f * r[1])

    def dpt(t, lam):
        i = min(int(lam), m - 1)
        f = lam - i
        d = [(b[j][0] - a[j][0], b[j][1] - a[j][1]) for j in range(m)]
        dq, dr = d[i], d[(i + 1) % m]
        p = poly(t)
        q, r = p[i], p[(i + 1) % m]
        return (((1 - f) * dq[0] + f * dr[0], (1 - f) * dq[1] + f * dr[1]), (r[0] - q[0], r[1] - q[1]))
    area = side_area(g, pt, dpt, [(i, i + 1) for i in range(m)])
    area += abs(poly_moments(a)[0]) + abs(poly_moments(b)[0])

    def ext(t, j, s):
        c, _, n, bb = g.frame(t)
        return max(s * (c[j] + p[0] * n[j] + p[1] * bb[j]) for p in poly(t))
    lo, hi = box(g, ext)
    return vol, area, com, lo, hi


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + REF_TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def source(name, title, body):
    return f'pardl 0.1\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    return d


def valid(name, title, body, note, got, faces, ref):
    vol, area, com, lo, hi = got
    ref_got = run_reference(ref)
    if abs(ref_got["volume_mm3"] - vol) > 1e-6 * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {ref_got['volume_mm3']}")
    if abs(ref_got["area_mm2"] - area) > 1e-6 * area:
        sys.exit(f"{name}: area {area} vs build123d {ref_got['area_mm2']}")
    for x, y in zip(ref_got["center_of_mass_mm"] + ref_got["bbox_min_mm"] + ref_got["bbox_max_mm"],
                    list(com) + list(lo) + list(hi)):
        if abs(x - y) > 1e-5:
            sys.exit(f"{name}: centre or box {com, lo, hi} vs build123d {ref_got}")
    if ref_got["topology"]["solids"] != 1 or (faces is not None and ref_got["topology"]["faces"] != faces):
        sys.exit(f"{name}: {faces} faces vs build123d {ref_got['topology']}")
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area,
        "center_of_mass_mm": [float(x) for x in com], "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi],
        "topology": {"solids": 1} if faces is None else {"solids": 1, "faces": faces},
    }
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at, note):
    text = source(name, title, body)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": True, "note": note}, indent=2) + "\n")
    print("wrote", name)


# --- 1. circles along a quarter circle ------------------------------------------------------------
# the arc from (0, 0) to (50, 50) about (0, 50): at the start T = +X, N = +Y, B = +Z; at the end
# T = +Y, N = -X. plane.YZ has x = +Y, y = +Z: (n, w) = (x, y). `stop` (plane.XZ moved to y = 50) has
# x = +X, y = +Z, so about the end point (50, 50, 0): (n, w) = (50 - x, y).
ARC50 = Guide("arc", O=(0, 50, 0), R=50.0, th0=-PI / 2, th=PI / 2, e1=(1, 0, 0), e2=(0, 1, 0))
valid(
    "feat_loft_guided", "Tapered tube along a curved guide",
    "  plane stop from=plane.XZ offset=-50 mm\n"
    "  sketch start on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
    "  sketch end on stop {\n    circle c center=(50 mm, 0 mm) r=5 mm\n  }\n"
    "  sketch spine on plane.XY {\n    arc a center=(0 mm, 50 mm) start=(0 mm, 0 mm) end=(50 mm, 50 mm)\n  }\n"
    "  loft tube sections=[start.c, end.c] guides=[spine.a]\n",
    "Circles of radius 10 and 5 on the guide, a quarter circle of radius 50: every section is a circle "
    "on the guide, its radius 10 - 5 t at the fraction t, so the volume is pi L (r0^2 + r0 r1 + r1^2) / 3 "
    "with L = 25 pi. Centre of mass by the moments of each section weighted by 1 - n / 50; area by "
    "quadrature of the side and the two discs; box by the largest extent over t.",
    circle_case(ARC50, (0, 0), 10, (0, 0), 5), None,
    "arc = CenterArc((0, 50), 50, -90, 90)\n"
    "c1 = Plane.YZ * Circle(10)\n"
    "c2 = Pos(50, 50, 0) * (Plane.XZ * Circle(5))\n"
    "shape = sweep(sections=[c1, c2], path=arc, multisection=True)\n",
)

# --- 2. circles off a straight guide --------------------------------------------------------------
# the line from (0, 0, 0) to (0, 0, 40); T = +Z, N = +X, B = +Y; both sketches have x = +X, y = +Y.
LINE = Guide("line", p0=(0, 0, 0), T=(0, 0, 1), L=40.0, N=(1, 0, 0))
valid(
    "lft_guide_line", "A loft between circles off a straight guide",
    "  plane top from=plane.XY offset=40 mm\n"
    "  sketch bottom on plane.XY {\n    circle c center=(5 mm, 0 mm) r=8 mm\n  }\n"
    "  sketch upper on top {\n    circle c center=(0 mm, 3 mm) r=4 mm\n  }\n"
    "  sketch spine on plane.XZ {\n    line a start=(0 mm, 0 mm) end=(0 mm, 40 mm)\n  }\n"
    "  loft cone sections=[bottom.c, upper.c] guides=[spine.a]\n",
    "The guide runs up the Z axis and the circles are off it: at the fraction t the section is the circle "
    "of centre (5 - 5 t, 3 t) and radius 8 - 4 t at z = 40 t, an oblique cone's frustum. The frame does "
    "not turn along a line, so the result is the loft of the two circles; its volume is "
    "pi h (r0^2 + r0 r1 + r1^2) / 3.",
    circle_case(LINE, (5, 0), 8, (0, 3), 4), None,
    "c1 = Pos(5, 0, 0) * Circle(8)\n"
    "c2 = Pos(0, 3, 40) * Circle(4)\n"
    "shape = sweep(sections=[c1, c2], path=Line((0, 0, 0), (0, 0, 40)), multisection=True)\n",
)

# --- 3. squares along a quarter circle, the last turned by 30 deg ----------------------------------
ARC60 = Guide("arc", O=(0, 60, 0), R=60.0, th0=-PI / 2, th=PI / 2, e1=(1, 0, 0), e2=(0, 1, 0))
sq0 = [(10 * math.cos(math.radians(45 + 90 * i)), 10 * math.sin(math.radians(45 + 90 * i))) for i in range(4)]
# on `stop` the polygon's vertices are at 105 + 90 i deg about (60, 0); (n, w) = (60 - x, y) turns
# the angle a into 180 - a: 75 deg and on, so the last square is the first turned by 30 deg, smaller
sq1_sketch = [(60 + 5 * math.cos(math.radians(105 + 90 * i)), 5 * math.sin(math.radians(105 + 90 * i)))
              for i in range(4)]
sq1 = [(60 - x, y) for x, y in sq1_sketch]
m1 = correspond(sq0, sq1)
assert m1 is not None
for (n, w), k in zip(m1, range(4)):
    assert abs(math.degrees(math.atan2(w, n)) % 360 - (75 + 90 * k) % 360) < 1e-9
valid(
    "lft_guide_twist", "A square loft along an arc that turns by 30 deg",
    "  plane stop from=plane.XZ offset=-60 mm\n"
    "  sketch start on plane.YZ {\n    polygon g center=(0 mm, 0 mm) sides=4 r=10 mm angle=45 deg\n  }\n"
    "  sketch end on stop {\n    polygon g center=(60 mm, 0 mm) sides=4 r=5 mm angle=105 deg\n  }\n"
    "  sketch spine on plane.XY {\n    arc a center=(0 mm, 60 mm) start=(0 mm, 0 mm) end=(60 mm, 60 mm)\n  }\n"
    "  loft elbow sections=[start.g, end.g] guides=[spine.a]\n",
    "A square with its corners 10 from the guide at 45 + 90 i deg about T, and one with corners 5 from it "
    "at 75 + 90 i deg (read in the sense of the first: the end sketch's x is -N). The shift that pairs "
    "each corner with the nearest is a turn of 30 deg; the sides between are ruled in the moving frame. "
    "Volume and centre of mass from the moments of the interpolated quadrilaterals, weighted by "
    "1 - n / 60; area by quadrature of the four sides and the two squares.",
    polygon_case(ARC60, sq0, m1), 6,
    "arc = CenterArc((0, 60), 60, -90, 90)\n"
    "p0 = Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))\n"
    "p1 = Plane(origin=(60, 60, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))\n"
    "s0 = p0 * RegularPolygon(10, 4, rotation=45)\n"
    "s1 = p1 * RegularPolygon(5, 4, rotation=105)\n"
    "shape = sweep(sections=[s0, s1], path=arc, multisection=True)\n",
)

# --- errors --------------------------------------------------------------------------------------------
CIRCLES = ("  plane top from=plane.XY offset=40 mm\n"
           "  plane mid from=plane.XY offset=20 mm\n"
           "  sketch bottom on plane.XY {\n    circle c center=(0 mm, 0 mm) r=8 mm\n  }\n"
           "  sketch middle on mid {\n    circle c center=(0 mm, 0 mm) r=6 mm\n  }\n"
           "  sketch upper on top {\n    circle c center=(0 mm, 0 mm) r=4 mm\n  }\n"
           "  sketch box on top {\n    rect r center=(0 mm, 0 mm) w=6 mm h=6 mm\n  }\n"
           "  sketch tri on top {\n    polygon g center=(0 mm, 0 mm) sides=3 r=4 mm\n  }\n"
           "  sketch square on plane.XY {\n    rect r center=(0 mm, 0 mm) w=10 mm h=10 mm\n  }\n"
           "  sketch turned on top {\n    polygon g center=(0 mm, 0 mm) sides=4 r=5 mm angle=0 deg\n  }\n"
           "  sketch up on plane.XZ {\n    line a start=(0 mm, 0 mm) end=(0 mm, 40 mm)\n  }\n"
           "  sketch lean on plane.XZ {\n    line a start=(0 mm, 0 mm) end=(10 mm, 40 mm)\n  }\n"
           "  sketch high on plane.XZ {\n    line a start=(0 mm, 5 mm) end=(0 mm, 40 mm)\n  }\n"
           "  sketch wave on plane.XZ {\n    spline s through=[(0 mm, 0 mm), (2 mm, 20 mm), (0 mm, 40 mm)]\n  }\n")
diag("lft_err_three", "A guided loft through three sections",
     CIRCLES + "  loft l sections=[bottom.c, middle.c, upper.c] guides=[up.a]\n",
     "E5003", "loft l", "A guided loft has exactly two sections.")
diag("lft_err_two_guides", "A loft with two guides",
     CIRCLES + "  loft l sections=[bottom.c, upper.c] guides=[up.a, high.a]\n",
     "E5003", "loft l", "A loft follows one guide.")
diag("lft_err_ruled", "A ruled loft with a guide",
     CIRCLES + "  loft l sections=[bottom.c, upper.c] guides=[up.a] ruled\n",
     "E5003", "loft l", "ruled does not combine with a guide.")
diag("lft_err_spline", "A loft along a spline",
     CIRCLES + "  loft l sections=[bottom.c, upper.c] guides=[wave.s]\n",
     "E5003", "loft l", "A guide is a line or an arc.")
diag("lft_err_mixed", "A guided loft from a circle to a square",
     CIRCLES + "  loft l sections=[bottom.c, box.r] guides=[up.a]\n",
     "E5003", "loft l", "The sections are both circles or both polygons of the same number of sides.")
diag("lft_err_sides", "A guided loft from a square to a triangle",
     CIRCLES + "  loft l sections=[square.r, tri.g] guides=[up.a]\n",
     "E5003", "loft l", "A square and a triangle have different numbers of sides.")
diag("lft_err_tie", "A guided loft between squares turned by 45 deg",
     CIRCLES + "  loft l sections=[square.r, turned.g] guides=[up.a]\n",
     "E5003", "loft l",
     "The last square's corners lie halfway between the first's: two shifts pair them equally well.")
diag("lft_err_normal", "A guide oblique to the sections",
     CIRCLES + "  loft l sections=[bottom.c, upper.c] guides=[lean.a]\n",
     "E5002", "loft l", "The guide leans from Z, so the sections' planes are not normal to it.")
diag("lft_err_start", "A guide that starts above the first section",
     CIRCLES + "  loft l sections=[bottom.c, upper.c] guides=[high.a]\n",
     "E5002", "loft l", "The guide starts at z = 5, not in the plane of the first section.")
# the tie case is a tie by the rule
_sq = [(-5, -5), (5, -5), (5, 5), (-5, 5)]
_tn = [(5 * math.cos(math.radians(90 * i)), 5 * math.sin(math.radians(90 * i))) for i in range(4)]
assert correspond(_sq, _tn) is None
