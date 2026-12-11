#!/usr/bin/env python3
"""Corpus cases for 3D curves and helices (spec/curves.md): crv_* and hlx_* cases.

A section whose centroid lies on the path, swept along it, has volume A L and side area P L (A the
section's area, P its perimeter, L the path's length), and its centre of mass is
(A int C ds - int kappa S N ds) / (A L), with S the section's second-moment tensor in the moving frame
and N the curve's normal: for a round section, (int C ds - (I / A)(T1 - T0)) / L, as int kappa N ds is
the change of the unit tangent. The generator builds each path (polyline pieces, the spline from its
conditions, the helix from its formula), integrates these by Gauss quadrature, and finds each box as
the extreme of the section's points along the path. Every value is asserted against an independent
build123d sweep: of lines and three-point arcs, of Bezier pieces with the spline's poles, and of
build123d's own helix (a dense interpolation of the formula for the conical one). Invalid cases give
the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_curves.py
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
from framelib import REF_FRAMES, REF_PUBLISHED, check_published  # noqa: E402

GX, GW = np.polynomial.legendre.leggauss(24)

REF_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)\n"
    "BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)\n"
    "bb = shape.bounding_box()\n"
    "c = _v.CentreOfMass()\n"
    "print(json.dumps({\n"
    '    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),\n'
    '    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],\n'
    '    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},\n'
    '    "published": globals().get("published", {}),\n'
    "}))\n"
)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def rot(axis, ang, v):
    """v rotated about the unit axis by ang (Rodrigues)."""
    k = unit(axis)
    return v * math.cos(ang) + np.cross(k, v) * math.sin(ang) + k * np.dot(k, v) * (1 - math.cos(ang))


def hole_x(z):
    """The hole-frame rule: x = world Z x z normalized, or world X when z is parallel to Z."""
    c = np.cross([0, 0, 1.0], z)
    return np.array([1.0, 0, 0]) if np.linalg.norm(c) < 1e-9 else unit(c)


# --- paths --------------------------------------------------------------------------------------
# A path is a list of pieces, each a function u in [0, 1] -> (C, T, kappa N, ds/du) and its kind.

def polyline(Q, bends):
    """Pieces (name, kind, data) of spec/curves.md § polyline; bends: one radius per corner."""
    Q = [np.array(q, float) for q in Q]
    n = len(Q) - 1
    d = [unit(Q[k] - Q[k - 1]) for k in range(1, n + 1)]
    t = [0.0] * (n + 1)
    th = [0.0] * (n + 1)
    for k in range(1, n):
        th[k] = math.acos(max(-1.0, min(1.0, float(np.dot(d[k - 1], d[k])))))
        t[k] = bends[k - 1] * math.tan(th[k] / 2) if th[k] > 1e-9 else 0.0
    pieces = []
    for k in range(1, n + 1):
        a = Q[k - 1] + d[k - 1] * t[k - 1]
        b = Q[k] - d[k - 1] * t[k]
        if np.linalg.norm(b - a) > 1e-6:
            pieces.append((f"s{k}", "line", (a, b)))
        if k < n and th[k] > 1e-9:
            r = bends[k - 1]
            axis = unit(np.cross(d[k - 1], d[k]))
            p0 = Q[k] - d[k - 1] * t[k]
            centre = p0 + np.cross(axis, d[k - 1]) * r
            pieces.append((f"b{k}", "arc", (centre, axis, r, th[k], p0)))
    return pieces


def piece_eval(piece, u):
    """(C, T, kappa N, ds/du) of a polyline piece at u in [0, 1]."""
    _, kind, data = piece
    if kind == "line":
        a, b = data
        return a + (b - a) * u, unit(b - a), np.zeros(3), np.linalg.norm(b - a)
    centre, axis, r, theta, p0 = data
    v = rot(axis, theta * u, p0 - centre)
    T = unit(np.cross(axis, v))
    return centre + v, T, -v / (r * r), r * theta


def length(piece):
    if piece[1] == "line":
        return float(np.linalg.norm(piece[2][1] - piece[2][0]))
    return piece[2][2] * piece[2][3]


def spline(P, t0=None, t1=None):
    """The cubic of spline § spec/curves.md: points, chord-length parameters, Hermite derivatives."""
    P = np.array(P, float)
    n = len(P) - 1
    u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    h = np.diff(u)
    M = np.zeros((n + 1, n + 1))
    rhs = np.zeros((n + 1, 3))
    for i in range(1, n):
        M[i, i - 1], M[i, i], M[i, i + 1] = 1 / h[i - 1], 2 / h[i - 1] + 2 / h[i], 1 / h[i]
        rhs[i] = 3 * ((P[i] - P[i - 1]) / h[i - 1] ** 2 + (P[i + 1] - P[i]) / h[i] ** 2)
    if t0 is None:
        M[0, 0], M[0, 1], rhs[0] = 2 / h[0], 1 / h[0], 3 * (P[1] - P[0]) / h[0] ** 2
    else:
        M[0, 0], rhs[0] = 1, unit(t0)
    if t1 is None:
        M[n, n - 1], M[n, n], rhs[n] = 1 / h[n - 1], 2 / h[n - 1], 3 * (P[n] - P[n - 1]) / h[n - 1] ** 2
    else:
        M[n, n], rhs[n] = 1, unit(t1)
    D = np.linalg.solve(M, rhs)
    return P, u, D


def spline_pieces(P, u, D):
    """One evaluator per interval: (C, T, kappa N, |s'|) at a fraction of it."""
    out = []
    for i in range(len(P) - 1):
        hh = u[i + 1] - u[i]

        def f(x, i=i, hh=hh):
            a, b, da, db = P[i], P[i + 1], D[i] * hh, D[i + 1] * hh
            p = (2 * x ** 3 - 3 * x ** 2 + 1) * a + (x ** 3 - 2 * x ** 2 + x) * da \
                + (-2 * x ** 3 + 3 * x ** 2) * b + (x ** 3 - x ** 2) * db
            d1 = ((6 * x ** 2 - 6 * x) * a + (3 * x ** 2 - 4 * x + 1) * da
                  + (-6 * x ** 2 + 6 * x) * b + (3 * x ** 2 - 2 * x) * db) / hh
            d2 = ((12 * x - 6) * a + (6 * x - 4) * da + (-12 * x + 6) * b + (6 * x - 2) * db) / hh ** 2
            sp = np.linalg.norm(d1)
            T = d1 / sp
            kN = (d2 - np.dot(d2, T) * T) / sp ** 2
            return p, T, kN, sp * hh
        out.append(f)
    return out


def helix(O, x, a, r0, p, turns, hand=1, taper=0.0):
    """P(phi) of spec/curves.md § helix as one evaluator over [0, 1]."""
    O, x, a = np.array(O, float), unit(x), unit(a)
    y = np.cross(a, x)
    Phi = 2 * PI * turns
    k = math.tan(taper)

    def f(w):
        ph = w * Phi
        r = r0 + p * ph / (2 * PI) * k
        cs, sn = math.cos(hand * ph), math.sin(hand * ph)
        e = cs * x + sn * y
        de = hand * (-sn * x + cs * y)
        d1 = (p / (2 * PI) * k) * e + r * de + p / (2 * PI) * a          # dP/dphi
        d2 = 2 * (p / (2 * PI) * k) * de - r * e                          # d2P/dphi2
        sp = np.linalg.norm(d1)
        T = d1 / sp
        kN = (d2 - np.dot(d2, T) * T) / sp ** 2
        return O + r * e + p * ph / (2 * PI) * a, T, kN, sp * Phi
    return f


def evaluators(pieces):
    return [(lambda u, pc=pc: piece_eval(pc, u)) for pc in pieces]


def integrate(evs, g):
    """sum over the pieces of int g(C, T, kappa N) ds, by Gauss quadrature (2 x 24 points a piece)."""
    tot = 0.0
    for f in evs:
        for lo, hi in ((0, 0.5), (0.5, 1)):
            for x, w in zip(GX, GW):
                u = lo + (hi - lo) * (x + 1) / 2
                C, T, kN, ds = f(u)
                tot = tot + w * (hi - lo) / 2 * ds * g(C, T, kN)
    return tot


def extremes(evs, points_of):
    """Box of the points points_of(C, T) gives along the path: dense samples, then golden refinement."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for f in evs:
        us = np.linspace(0, 1, 801)
        vals = [points_of(*f(u)[:2]) for u in us]          # each: array (k, 3)
        for axis in range(3):
            for sign in (1, -1):
                for j in range(len(vals[0])):
                    seq = [sign * v[j][axis] for v in vals]
                    i = int(np.argmax(seq))
                    a, b = us[max(i - 1, 0)], us[min(i + 1, len(us) - 1)]
                    g = lambda u: sign * points_of(*f(u)[:2])[j][axis]  # noqa: E731
                    for _ in range(80):
                        m1, m2 = a + (b - a) * 0.382, a + (b - a) * 0.618
                        if g(m1) < g(m2):
                            a = m1
                        else:
                            b = m2
                    best = max(seq[i], g((a + b) / 2), g(0.0) if i == 0 else -np.inf,
                               g(1.0) if i == len(us) - 1 else -np.inf)
                    if sign > 0:
                        hi[axis] = max(hi[axis], best)
                    else:
                        lo[axis] = min(lo[axis], -best)
    return lo, hi


def round_points(r, n=0):
    """Extreme points of a circle of radius r normal to T, along each axis: C +- r sqrt(1 - T_i^2)."""
    def f(C, T):
        out = []
        for i in range(3):
            e = np.zeros(3)
            e[i] = 1
            w = e - np.dot(e, T) * T
            nw = np.linalg.norm(w)
            w = w / nw if nw > 1e-15 else np.zeros(3)
            out += [C + r * w, C - r * w]
        return np.array(out)
    return f


# --- writing cases ------------------------------------------------------------------------------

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
    return d


def bundle(d, name):
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')


def lst(v):
    return [float(x) for x in v]


def with_published(ref, pub_code):
    """reference.py body that also prints the published entities, found in the build123d model."""
    if not pub_code:
        return ref
    return REF_FRAMES + REF_PUBLISHED + ref + "published = {}\n" + pub_code


def valid(name, title, body, note, vol, area, com, lo, hi, faces, curves, ref, published=None, vol_tol=1e-9,
          pub_code=None):
    ref = with_published(ref, pub_code)
    got = run_reference(ref)
    if published:
        check_published(name, published, got["published"])
    if abs(got["volume_mm3"] - vol) > vol_tol * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']} ({(got['volume_mm3'] - vol) / vol:.2e})")
    if abs(got["area_mm2"] - area) > vol_tol * area:
        sys.exit(f"{name}: area {area} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"], com):
        if abs(a - b) > 1e-6:
            sys.exit(f"{name}: centre {com} vs build123d {got['center_of_mass_mm']}")
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], list(lo) + list(hi)):
        if abs(a - b) > 5e-6:
            sys.exit(f"{name}: box {lo, hi} vs build123d {got['bbox_min_mm'], got['bbox_max_mm']}")
    topo = {"solids": 1}
    if faces is not None:
        if got["topology"]["faces"] != faces:
            sys.exit(f"{name}: {faces} faces vs build123d {got['topology']['faces']}")
        topo["faces"] = faces
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area, "center_of_mass_mm": lst(com),
        "bbox_min_mm": lst(lo), "bbox_max_mm": lst(hi), "topology": topo,
        "curves": {k: {"length_mm": v} for k, v in curves.items()},
    }
    if published:
        expected["published"] = published
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def invalid(name, title, body, code, at, note, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": True, "note": note}, indent=2) + "\n")
    print("wrote", name)


def mm(v):
    return f"{v:g} mm"


def pt(p):
    return "(" + ", ".join(mm(c) for c in p) + ")"


def ref_path(pieces):
    """build123d wire of the polyline's pieces (lines and three-point arcs)."""
    parts = []
    for name, kind, data in pieces:
        if kind == "line":
            parts.append(f"Line({tuple(lst(data[0]))}, {tuple(lst(data[1]))})")
        else:
            centre, axis, r, theta, p0 = data
            mid = centre + rot(axis, theta / 2, p0 - centre)
            end = centre + rot(axis, theta, p0 - centre)
            parts.append(f"ThreePointArc({tuple(lst(p0))}, {tuple(lst(mid))}, {tuple(lst(end))})")
    return "path = Wire([\n    " + ",\n    ".join(parts) + ",\n])\n"


def round_measures(evs, ro, ri=0.0):
    """Volume, area, centre of mass of an annulus (ri = 0: a disc) along the path, closed forms."""
    A = PI * (ro * ro - ri * ri)
    L = integrate(evs, lambda C, T, kN: 1.0)
    first = integrate(evs, lambda C, T, kN: C)
    T0, T1 = evs[0](0.0)[1], evs[-1](1.0)[1]
    k = (ro * ro + ri * ri) / 4
    com = (first - k * (T1 - T0)) / L
    # second method: the curvature integral directly
    com2 = (first - k * integrate(evs, lambda C, T, kN: kN)) / L
    assert np.allclose(com, com2, atol=1e-9), (com, com2)
    area = 2 * PI * (ro + ri) * L + 2 * A
    return A * L, area, com, L


# --- 1. a tube along a polyline -------------------------------------------------------------------
Q1 = [(0, 0, 0), (0, 0, 80), (120, 0, 80), (120, 60, 80)]
P1 = polyline(Q1, [20, 20])
assert [p[0] for p in P1] == ["s1", "b1", "s2", "b2", "s3"]
E1 = evaluators(P1)
v1, a1, c1, L1 = round_measures(E1, 6, 4.5)
assert abs(L1 - (60 + 80 + 40 + PI * 20)) < 1e-9
lo1, hi1 = extremes(E1, round_points(6))
valid(
    "crv_tube_bends", "A tube along a polyline with two bends",
    "  sketch s on plane.XY {\n    circle outer center=(0 mm, 0 mm) r=6 mm\n"
    "    circle inner center=(0 mm, 0 mm) r=4.5 mm\n  }\n"
    "  curve3d hose polyline points=[" + ", ".join(pt(q) for q in Q1) + "] bend=20 mm\n"
    "  sweep tube from s path=hose\n"
    "  publish elbow = tube.side(s.outer, hose.b1)\n",
    "A tube (outer radius 6, inner 4.5) along legs +Z, +X and +Y with bends of radius 20: the "
    "centreline is 60 + 80 + 40 straight plus two quarter circles, L = 180 + 20 pi. Volume A L, area "
    "2 pi (6 + 4.5) L + 2 A, centre of mass (int C ds - (6^2 + 4.5^2)/4 (T1 - T0)) / L (Pappus for a "
    "curved path). The first bend's outer face is a torus about +Y through (20, 0, 60). Each leg and "
    "bend gives an outer and an inner face: 10 faces and the two end rings.",
    v1, a1, c1, lo1, hi1, 12, {"hose": L1},
    "sec = Plane.XY * (Circle(6) - Circle(4.5))\n" + ref_path(P1)
    + "shape = sweep(sec, path=path, transition=Transition.RIGHT)\n",
    published={"elbow": [{"type": "torus", "centre_mm": [20.0, 0.0, 60.0], "axis": [0.0, 1.0, 0.0],
                         "major_radius_mm": 20.0, "minor_radius_mm": 6.0}]},
    pub_code="published['elbow'] = [pub_face(nearest([f for f in shape.faces() if f.geom_type == GeomType.TORUS\n"
    "    and abs(BRepAdaptor_Surface(f.wrapped).Torus().MinorRadius() - 6) < 1e-6], (20, 0, 60)))]\n",
)

# --- 2. a flat duct placed at the start, with a bend per corner ----------------------------------
Q2 = [(0, 0, 0), (60, 0, 0), (60, 0, 80), (60, 90, 80)]
P2 = polyline(Q2, [20, 15])
E2 = evaluators(P2)
z0 = unit(np.subtract(Q2[1], Q2[0]))
U0 = hole_x(z0)
V0 = np.cross(z0, U0)


def frames(pieces, U, V):
    """The rotation-minimizing frame: unchanged along a leg, turned about a bend's axis."""
    out = []
    for p in pieces:
        out.append((U, V))
        if p[1] == "arc":
            U, V = rot(p[2][1], p[2][3], U), rot(p[2][1], p[2][3], V)
    return out


F2 = frames(P2, U0, V0)
W, H = 10.0, 4.0                       # along the sketch's x (U) and y (V)
corners = [(-W / 2, -H / 2), (W / 2, -H / 2), (W / 2, H / 2), (-W / 2, H / 2)]


def frame_at(pieces, fr, i, u):
    U, V = fr[i]
    if pieces[i][1] == "arc":
        ang = pieces[i][2][3] * u
        U, V = rot(pieces[i][2][1], ang, U), rot(pieces[i][2][1], ang, V)
    return U, V


A2 = W * H
L2 = integrate(E2, lambda C, T, kN: 1.0)
first2 = integrate(E2, lambda C, T, kN: C)
# int kappa S N ds piece by piece, S = (W^3 H / 12) U U^T + (W H^3 / 12) V V^T
Iu, Iv = W ** 3 * H / 12, W * H ** 3 / 12
corr = np.zeros(3)
for i, f in enumerate(E2):
    for lo_, hi_ in ((0, 0.5), (0.5, 1)):
        for x, w in zip(GX, GW):
            u = lo_ + (hi_ - lo_) * (x + 1) / 2
            C, T, kN, ds = f(u)
            U, V = frame_at(P2, F2, i, u)
            corr = corr + w * (hi_ - lo_) / 2 * ds * (Iu * U * np.dot(U, kN) + Iv * V * np.dot(V, kN))
c2 = (A2 * first2 - corr) / (A2 * L2)
lo2, hi2 = np.full(3, np.inf), np.full(3, -np.inf)
for i, f in enumerate(E2):
    for u in np.linspace(0, 1, 2001):
        C = f(u)[0]
        U, V = frame_at(P2, F2, i, u)
        for cu, cv in corners:
            p = C + cu * U + cv * V
            lo2, hi2 = np.minimum(lo2, p), np.maximum(hi2, p)
lo2, hi2 = np.round(lo2, 9), np.round(hi2, 9)   # the extremes lie at piece ends: exact numbers
# the merged face of `right` (U = +5): plane y = 5 over s1, b1, s2
R_o, R_i = 20 + H / 2, 20 - H / 2
sector = PI / 4 * (R_o ** 2 - R_i ** 2)
rbar = 2 / 3 * (R_o ** 3 - R_i ** 3) / (R_o ** 2 - R_i ** 2) * math.sin(PI / 4) / (PI / 4)
sec_c = np.array([40.0, 20.0]) + rbar * np.array([1, -1]) / math.sqrt(2)     # (x, z), about (40, 20)
parts_ = [(40 * H, np.array([20.0, 0.0])), (sector, sec_c), (45 * H, np.array([60.0, 42.5]))]
right_area = sum(a for a, _ in parts_)
right_xz = sum(a * c for a, c in parts_) / right_area
assert abs(L2 - (40 + 45 + 75 + PI / 2 * 35)) < 1e-9
valid(
    "crv_duct_frame", "A flat duct moved to the start of a polyline, carried without twist",
    "  sketch s on plane.XY {\n    rect r center=(0 mm, 0 mm) w=10 mm h=4 mm\n  }\n"
    "  curve3d path polyline points=[" + ", ".join(pt(q) for q in Q2) + "] bend=[20 mm, 15 mm]\n"
    "  sweep duct from s.r path=path align=start\n"
    "  publish wall = duct.side(s.r.right, path.b1)\n",
    "A 10 x 4 rectangle drawn on plane.XY, moved to the start of a path that leaves along +X: the start "
    "frame has x = Z cross X = +Y and y = +Z, so the 10 mm side lies along Y. The rotation-minimizing "
    "frame keeps it along Y around the first bend (about -Y) and turns it to -Z around the second "
    "(about -X). Volume A L, side area 28 L. The right side (U = +5) lies in the plane y = 5 along s1, "
    "b1 and s2: one face, named side(s.r.right, path.s1), so side(s.r.right, path.b1) is its alias; "
    "each of the four sides is three faces (a plane over two pieces and a bend, or a bend and a plane "
    "over two pieces), and the two ends: 14 faces.",
    A2 * L2, 2 * (W + H) * L2 + 2 * A2, c2, lo2, hi2, 14, {"path": L2},
    "sec = Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * Rectangle(10, 4)\n" + ref_path(P2)
    + "shape = sweep(sec, path=path, transition=Transition.RIGHT)\n",
    published={"wall": [{"type": "plane", "normal": [0.0, 1.0, 0.0],
                         "point_mm": [float(right_xz[0]), 5.0, float(right_xz[1])], "area_mm2": right_area}]},
    pub_code="published['wall'] = [planar_face(shape, [0, 1, 0], (" + f"{float(right_xz[0])!r}, 5.0, {float(right_xz[1])!r}" + "))]\n"
    "published['wall'] = [pub_plane(f) for f in published['wall']]\n",
)

PIPE = (
    "from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell\n\n\n"
    "def pipe(path, section, frenet=False):\n"
    "    # the swept surface to 1e-6 mm (build123d's sweep approximates it to about 1e-4)\n"
    "    mk = BRepOffsetAPI_MakePipeShell(Wire([path]).wrapped if isinstance(path, Edge) else path.wrapped)\n"
    "    mk.SetMode(frenet)\n"
    "    mk.SetTolerance(1e-6, 1e-6, 1e-6)\n"
    "    mk.SetMaxDegree(14)\n"
    "    mk.SetMaxSegments(200)\n"
    "    mk.Add(section.wire().wrapped)\n"
    "    mk.Build()\n"
    "    mk.MakeSolid()\n"
    "    return Solid(mk.Shape())\n\n\n"
)

# --- 3. a rod along a spline --------------------------------------------------------------------
PS = [(0, 0, 0), (50, 20, 10), (90, 0, 40), (120, 30, 60)]
SP = spline(PS, (1, 0, 0), (0, 0, 1))
E3 = spline_pieces(*SP)
# the spline's conditions: through the points, C2 inside, the end derivatives
for i, f in enumerate(E3[:-1]):
    a_, b_ = f(1.0), E3[i + 1](0.0)
    assert np.allclose(a_[0], b_[0]) and np.allclose(a_[1], b_[1]) and np.allclose(a_[2], b_[2], atol=1e-12)
assert np.allclose(E3[0](0.0)[1], [1, 0, 0]) and np.allclose(E3[-1](1.0)[1], [0, 0, 1])
v3, a3, c3, L3 = round_measures(E3, 3)
lo3, hi3 = extremes(E3, round_points(3))
poles = [SP[0][0]]
for i in range(len(PS) - 1):
    hh = SP[1][i + 1] - SP[1][i]
    poles += [SP[0][i] + SP[2][i] * hh / 3, SP[0][i + 1] - SP[2][i + 1] * hh / 3, SP[0][i + 1]]
bez = ",\n    ".join("Edge.make_bezier(" + ", ".join(str(tuple(lst(p))) for p in poles[3 * k:3 * k + 4]) + ")"
                    for k in range(len(PS) - 1))
valid(
    "crv_rod_spline", "A rod along a spline with end tangents",
    "  sketch s on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=3 mm\n  }\n"
    "  curve3d cable spline through=[" + ", ".join(pt(q) for q in PS) + "] start_tangent=+X end_tangent=+Z\n"
    "  sweep rod from s.c path=cable\n",
    "A disc of radius 3 on plane.YZ (normal +X, the start tangent) swept along the cubic spline through "
    "four points at chord-length parameters, with unit end derivatives +X and +Z. Its length L is the "
    "integral of |s'|; volume 9 pi L, area 6 pi L + 18 pi, centre of mass (int C ds - (9/4)(Z - X)) / L. "
    "The build123d model sweeps Bezier pieces with the spline's poles.",
    v3, a3, c3, lo3, hi3, None, {"cable": L3},
    PIPE + "path = Wire([\n    " + bez + ",\n])\n"
    "shape = pipe(path, Plane.YZ * Circle(3))\n",
)

# --- 4. springs ---------------------------------------------------------------------------------
H4 = helix((0, 0, 0), (1, 0, 0), (0, 0, 1), 12, 5, 4.5)
v4, a4, c4, L4 = round_measures([H4], 1.5)
assert abs(L4 - 4.5 * math.hypot(2 * PI * 12, 5)) < 1e-9
lo4, hi4 = extremes([H4], round_points(1.5))
valid(
    "hlx_spring", "A spring: a round wire along a right-hand helix",
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=1.5 mm\n  }\n"
    "  helix coil axis=axis.Z radius=12 mm pitch=5 mm turns=4.5\n"
    "  sweep spring from s.c path=coil align=start\n",
    "A wire of radius 1.5 along a helix of radius 12 about Z from (12, 0, 0), pitch 5, 4.5 turns, "
    "right hand (counter-clockwise seen from +Z). L = 4.5 sqrt((24 pi)^2 + 25); volume 2.25 pi L; "
    "area 3 pi L + 4.5 pi; the centre of mass lies off the axis toward +Y, as the last half turn ends at "
    "-X: (int C ds - (2.25/4)(T1 - T0)) / L. align=start puts the circle at the helix's start, normal "
    "to its tangent.",
    v4, a4, c4, lo4, hi4, 3, {"coil": L4},
    PIPE + "h = Helix(pitch=5, height=22.5, radius=12)\n"
    "shape = pipe(h, Plane(origin=h @ 0, z_dir=h % 0) * Circle(1.5), frenet=True)\n",
)

H5 = helix((0, 0, 5), (0, 1, 0), (0, 0, 1), 10, 4, 5, hand=-1)
v5, a5, c5, L5 = round_measures([H5], 1)
lo5, hi5 = extremes([H5], round_points(1))
valid(
    "hlx_left_start", "A left-hand spring that starts at a given point",
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=1 mm\n  }\n"
    "  helix coil axis=axis.Z start=(0 mm, 10 mm, 5 mm) pitch=4 mm height=20 mm hand=left\n"
    "  sweep spring from s.c path=coil align=start\n",
    "start= gives the radius (10, its distance to Z), the height (z = 5 at the start) and the start "
    "angle (+Y); height 20 at pitch 4 is 5 turns; left hand turns clockwise seen from +Z, so the helix "
    "goes from +Y toward +X. A wire of radius 1: volume pi L, L = 5 sqrt((20 pi)^2 + 16).",
    v5, a5, c5, lo5, hi5, 3, {"coil": L5},
    PIPE + "h = Pos(0, 0, 5) * Rot(0, 0, 90) * Helix(pitch=4, height=20, radius=10, lefthand=True)\n"
    "shape = pipe(h, Plane(origin=h @ 0, z_dir=h % 0) * Circle(1), frenet=True)\n",
)

H6 = helix((0, 0, 0), (1, 0, 0), (0, 0, 1), 8, 6, 4, taper=math.radians(10))
v6, a6, c6, L6 = round_measures([H6], 1.2)
lo6, hi6 = extremes([H6], round_points(1.2))
valid(
    "hlx_conical", "A conical spring",
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=1.2 mm\n  }\n"
    "  helix coil axis=axis.Z radius=8 mm pitch=6 mm turns=4 taper=10 deg\n"
    "  sweep spring from s.c path=coil align=start\n",
    "A helix whose radius grows by tan 10 deg per unit of height, from 8 at z = 0 to 8 + 24 tan 10 deg "
    "at z = 24, 4 turns of pitch 6 measured along the axis. Its length is the integral of |P'(phi)|; a "
    "round wire of radius 1.2 gives volume 1.44 pi L. The build123d model sweeps a dense interpolation "
    "of the same helix (build123d's conical helix measures its pitch differently).",
    v6, a6, c6, lo6, hi6, None, {"coil": L6},
    PIPE + "# the helix of spec/curves.md, r = 8 + 6 phi / (2 pi) tan 10 deg, sampled densely\n"
    "k = tan(radians(10))\n"
    "pts = [((8 + 6 * f / (2 * pi) * k) * cos(f), (8 + 6 * f / (2 * pi) * k) * sin(f), 6 * f / (2 * pi))\n"
    "       for f in (8 * pi * i / 1920 for i in range(1921))]\n"
    "h = Edge.make_spline(pts)\n"
    "shape = pipe(h, Plane(origin=h @ 0, z_dir=h % 0) * Circle(1.2), frenet=True)\n",
    # the interpolated reference is within about 3e-8 of the exact helix; the values are computed
    # here by quadrature on the helix itself, so only the cross-check is looser
    vol_tol=1e-7,
)

# --- 5. a rod that starts at a hole's connector --------------------------------------------------
# The connector `seat` of a through hole at (10, 0) on the block's top: origin (10, 0, 20), z = +Z (out
# of the material), x = +X by the hole-frame rule. The curve starts there, so the rod rests on the top
# face around the hole, closing it.
Q7 = [(10, 0, 20), (10, 0, 60), (50, 0, 60)]
P7 = polyline(Q7, [15])
E7 = evaluators(P7)
vr7, ar7, cr7, L7 = round_measures(E7, 6)
assert abs(L7 - (40 - 15 + 40 - 15 + PI * 15 / 2)) < 1e-9
v_box, c_box = 60.0 * 40 * 20, np.array([0.0, 0, 10])
v_hole, c_hole = PI * 16 * 20, np.array([10.0, 0, 10])
v7 = v_box - v_hole + vr7
c7 = (v_box * c_box - v_hole * c_hole + vr7 * cr7) / v7
# box faces, less the two hole openings and the top annulus under the rod, plus the hole's wall, the
# rod's side, its end disc and the disc that closes the hole from above
a7 = 8800 - 16 * PI - 36 * PI + 160 * PI + (ar7 - 72 * PI) + 36 * PI + 16 * PI
assert abs(a7 - (8800 + 160 * PI + 12 * PI * L7)) < 1e-9
lo_r, hi_r = extremes(E7, round_points(6))
lo7, hi7 = np.minimum(lo_r, [-30, -20, 0]), np.maximum(hi_r, [30, 20, 20])
valid(
    "crv_from_connector", "A rod that starts at the connector of a hole",
    "  sketch b on plane.XY {\n    rect r corner=(-30 mm, -20 mm) w=60 mm h=40 mm\n  }\n"
    "  extrude base from b.r distance=20 mm\n"
    "  hole port on=base.cap_end at=(10 mm, 0 mm) d=8 mm end=through_all\n"
    "  connector seat from=port\n"
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=6 mm\n  }\n"
    "  curve3d line polyline points=[seat, " + ", ".join(pt(q) for q in Q7[1:]) + "] bend=15 mm\n"
    "  sweep rod from s.c path=line align=start\n",
    "The connector seat of the through hole port is at the centre of its entry, (10, 0, 20), z out of "
    "the material. It is the curve's first point: the connector is declared before the curve and rests "
    "only on features before it, so it is evaluated there. align=start puts the disc of radius 6 at "
    "(10, 0, 20) normal to +Z; it covers the hole (radius 4) and rests on the top face. The centreline "
    "is 25 + 25 straight plus a quarter circle of radius 15. Volume 60 x 40 x 20 - 320 pi + 36 pi L; "
    "area 8800 + 160 pi + 12 pi L.",
    v7, a7, c7, lo7, hi7, None, {"line": L7},
    "block = Box(60, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "block -= Pos(10, 0, 0) * Cylinder(4, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "sec = Plane((10, 0, 20)) * Circle(6)\n" + ref_path(P7)
    + "shape = block + sweep(sec, path=path, transition=Transition.RIGHT)\n",
)

# --- invalid cases ------------------------------------------------------------------------------
SK = "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=2 mm\n  }\n"
invalid("crv_err_bend", "A bend too large for its leg",
        "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 30 mm), (40 mm, 0 mm, 30 mm)] bend=40 mm\n",
        "E5008", "curve3d p",
        "The corner turns 90 deg, so the bend needs t = 40 mm on each leg; the first leg is 30 mm. The "
        "message names corner Q1 and the largest radius that fits, 30 mm.")
invalid("crv_err_same", "Two consecutive points that are the same",
        "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 0 mm), (40 mm, 0 mm, 30 mm)]\n",
        "E5008", "curve3d p", "Q0 and Q1 coincide: the first leg has no direction.")
invalid("crv_err_no_bend", "A corner that turns without a bend radius",
        "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 30 mm), (40 mm, 0 mm, 30 mm)]\n",
        "E5001", "curve3d p", "bend= is required when a corner turns.")
invalid("crv_err_bend_count", "A bend list of the wrong length",
        "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 30 mm), (40 mm, 0 mm, 30 mm)] "
        "bend=[5 mm, 5 mm]\n",
        "E5001", "curve3d p", "Three points have one corner: the list must have one radius.")
invalid("crv_err_tangent", "A zero tangent",
        "  curve3d p spline through=[(0 mm, 0 mm, 0 mm), (20 mm, 0 mm, 30 mm)] start_tangent=(0, 0, 0)\n",
        "E5001", "curve3d p", "A tangent must have a direction.")
invalid("crv_err_normal", "A profile not normal to the path at its start",
        SK + "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (40 mm, 0 mm, 0 mm)]\n"
        "  sweep w from s.c path=p\n",
        "E5002", "sweep w",
        "The path leaves along +X and the circle lies in plane.XY: without align=start the profile must "
        "lie in the plane normal to the path at its start.")
invalid("crv_err_align", "align= with a value other than start",
        SK + "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 40 mm)]\n"
        "  sweep w from s.c path=p align=end\n",
        "E2501", "sweep w", "align= takes only start: another value is unknown, as for any enumerated argument.")
invalid("hlx_err_three", "pitch, turns and height all given",
        "  helix h axis=axis.Z radius=10 mm pitch=4 mm turns=5 height=20 mm\n",
        "E5001", "helix h", "Exactly two of pitch=, turns= and height=.")
invalid("hlx_err_on_axis", "A helix that starts on its axis",
        "  helix h axis=axis.Z start=(0 mm, 0 mm, 5 mm) pitch=4 mm turns=5\n",
        "E5008", "helix h", "start= on the axis gives a radius of zero.")
invalid("hlx_err_taper", "A taper that closes the helix to its axis",
        "  helix h axis=axis.Z radius=4 mm pitch=10 mm turns=3 taper=-10 deg\n",
        "E5008", "helix h",
        "The radius 4 - 30 tan 10 deg reaches zero at z = 22.7, before the end at z = 30.")
invalid("crv_err_connector_later", "A curve through a connector declared after it",
        "  sketch b on plane.XY {\n    rect r corner=(-30 mm, -20 mm) w=60 mm h=40 mm\n  }\n"
        "  extrude base from b.r distance=20 mm\n"
        "  hole port on=base.cap_end at=(10 mm, 0 mm) d=8 mm end=through_all\n"
        "  curve3d line polyline points=[seat, (10 mm, 0 mm, 60 mm)]\n"
        "  connector seat from=port\n",
        "E2103", "curve3d line",
        "A connector that a curve uses is evaluated where the curve is declared, so it must be declared "
        "before the curve.")
invalid("crv_err_version", "curve3d under format 0.1",
        "  curve3d p polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 40 mm)]\n",
        "E0103", "curve3d p", "curve3d is a keyword from format 0.2.", version="0.1")
