#!/usr/bin/env python3
"""Corpus cases for edges that are neither lines nor circles (spec/naming.md § Edges) and for queries inside
queries (spec/naming.md and spec/vertices.md § Queries): edg_* cases.

edg_bar_ports is a round bar with two cross bores, the upper one cut open by the bar's end. Where a bore of radius r meets the bar of radius R
the edge is x = ±√(R² − r² cos² t), y = r cos t, z = z₀ + r sin t: one closed edge on each side of the
lower bore, one open edge on each side of the upper. Kernels cut these at the seams of both cylinders. The
ends of the open ones, the lengths and which one an ordinal means are closed form, for every swept height
and radius. edg_cross is two equal bars that cross, whose edges stay cut where they meet. edg_split_corners names the
corners of the pieces of a split face by queries. Volume, area and centre of mass are computed from the definition
(tools/defined.py) and checked against the build123d model, which also gives counts, ends and lengths.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_smooth_edges.py
"""
import itertools
import json
import math
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, sketch, topology_rule, write_case, write_error  # noqa: E402
from defined import settled  # noqa: E402
from framelib import IDENTITY, REF_FRAMES, REF_PUBLISHED, check_frames, check_published, clean, frame, ref_tail  # noqa: E402

XS, WS = np.polynomial.legendre.leggauss(200)


def integral(f, a, b):
    """Gauss-Legendre with 200 points; every integrand here is analytic on the closed interval."""
    return float((b - a) / 2 * np.sum(WS * f((a + b) / 2 + (b - a) / 2 * XS)))


def emit(name, title, body, note, volume, lo, hi, ref, frames_code, connectors, topology, sweeps, published=None):
    code = REF_HEAD + REF_FRAMES + REF_PUBLISHED + ref + topology_rule() + EDGES + ref_tail(frames_code)
    code = code.replace('"solids": len(shape.solids()), "faces": len(shape.faces()),\n'
                        '                 "edges": len(shape.edges()), "vertices": len(shape.vertices())}', "**topology(shape)}", 1)
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"{name}: build123d failed:\n{out.stderr}")
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert abs(got["volume_mm3"] - volume) < 1e-6 * volume, (name, volume, got["volume_mm3"])
    assert all(abs(a - b) < 1e-5 for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], lo + hi)), (name, got)
    assert got["topology"] == topology, (name, topology, got["topology"])
    check_frames(name, {k: f for k, f in connectors.items() if k != "origin"}, got["connectors"])
    check_published(name, published or {}, got["published"])
    expected = {
        "note": note,
        "volume_mm3": volume,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": lo,
        "bbox_max_mm": hi,
        "topology": topology,
        "connectors": {k: clean(f) for k, f in connectors.items()},
        "absent": [],
        "baseline": ["area_mm2", "center_of_mass_mm"],
        **({"published": published} if published else {}),
        "sweeps": sweeps,
    }
    write_case(name, title, body, settled(name, expected, code), code.removeprefix(REF_HEAD).removesuffix("\n"), "")


# the reference model's own vertices and edges
EDGES = '''

def vertex_at(p):
    """The vertex at p: the end of an edge there."""
    v = min(shape.vertices(), key=lambda v: (Vector(v.X, v.Y, v.Z) - Vector(*p)).length)
    assert (Vector(v.X, v.Y, v.Z) - Vector(*p)).length < 1e-5, (p, v)
    return [v.X, v.Y, v.Z]


def length_at(test):
    """The length of the edges that are no lines or circles and whose points all pass a test."""
    return sum(e.length for e in shape.edges() if e.geom_type not in (GeomType.LINE, GeomType.CIRCLE)
               and all(test(e.position_at(t / 8)) for t in range(9)))


'''

R = 20  # of the bar


# --- a bar with two cross bores -------------------------------------------------------------------------------------

def side_length(r, t0, t1):
    """The length of the edge on one side from t0 to t1."""
    def speed(t):
        x = np.sqrt(R * R - (r * np.cos(t)) ** 2)
        dx = r * r * np.cos(t) * np.sin(t) / x
        return np.sqrt(dx * dx + r * r)
    n = 8  # in pieces, so that the quadrature is exact to 1e-12
    cuts = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    return sum(integral(speed, a, b) for a, b in zip(cuts, cuts[1:]))


def bored(r, top):
    """The volume a bore takes from the bar between z = −r and z = top, from its axis: at every z the bar's
    section, 2 √(R² − y²) long, between y = ±√(r² − z²)."""
    def strip(z):
        y = np.sqrt(np.maximum(r * r - z * z, 0.0))
        return 2 * (y * np.sqrt(R * R - y * y) + R * R * np.arcsin(y / R))
    # z = r sin t takes the square root out of the ends
    return integral(lambda t: strip(r * np.sin(t)) * r * np.cos(t), -PI / 2, math.asin(top / r))


BAR = (
    "  param h = 50 mm range(46 mm, 54 mm)\n"
    "  param r = 8 mm range(6 mm, 10 mm)\n\n"
    + sketch("s", "plane.XY", f"circle c center=(0 mm, 0 mm) r={R} mm")
    + "  extrude bar from s.c distance=h\n"
    + sketch("k", "plane.YZ", "circle low center=(0 mm, 20 mm) r=r", "circle high center=(0 mm, 48 mm) r=r")
    + "  extrude lower from k.low distance=60 mm op=subtract symmetric\n"
    + "  extrude upper from k.high distance=60 mm op=subtract symmetric\n\n"
)
OPEN, CLOSED = "edge(upper.side(k.high) & bar.side(s.c))", "edge(lower.side(k.low) & bar.side(s.c))"
BAR_BODY = BAR + (
    f"  connector left_a origin=vertex({OPEN}#1, start) z=-X\n"
    f"  connector left_b origin=vertex({OPEN}#1, end) z=-X\n"
    f"  connector right_a origin=vertex({OPEN}#2, start) z=+X\n"
    f"  connector right_b origin=vertex({OPEN}#2, end) z=+X\n"
    "  connector by_query origin=query(vertices, adjacent_to=query(edges, adjacent_to=upper.side(k.high), "
    "adjacent_to=bar.side(s.c), nearest=(20 mm, 0 mm, 40 mm)), nearest=(0 mm, 20 mm, 50 mm)) z=+Z\n\n"
    f"  publish mouth = {CLOSED}#2\n"
    f"  publish groove = {OPEN}#1\n"
)


def bar(h, r):
    """Volume, connectors, lengths of the mouth and the groove."""
    dz = h - 48
    t = math.asin(dz / r)
    y = math.sqrt(r * r - dz * dz)
    x = math.sqrt(R * R - y * y)
    volume = PI * R * R * h - bored(r, r) - bored(r, dz)
    f = {
        "left_a": frame([-x, -y, h], [-1, 0, 0]), "left_b": frame([-x, y, h], [-1, 0, 0]),
        "right_a": frame([x, -y, h], [1, 0, 0]), "right_b": frame([x, y, h], [1, 0, 0]),
        "by_query": frame([x, y, h], [0, 0, 1]), "origin": IDENTITY,
    }
    mouth = side_length(r, 0, 2 * PI)
    # what is left of the upper curve runs under the end face, from t around the bottom to π − t
    groove = side_length(r, PI - t, 2 * PI + t)
    pub = {k: [{"type": "bspline", "length_mm": v}] for k, v in (("mouth", mouth), ("groove", groove))}
    return volume, f, pub


def bar_ports():
    assert abs(bored(8, 8) - 2 * bored(8, 0)) < 1e-9 * bored(8, 8)
    volume, f, pub = bar(50, 8)
    ref = (
        f"shape = Cylinder({R}, 50, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
        "shape = shape - Pos(0, 0, 20) * Rot(0, 90, 0) * Cylinder(8, 60)\n"
        "shape = shape - Pos(0, 0, 48) * Rot(0, 90, 0) * Cylinder(8, 60)\n"
    )
    ends = {k: v["origin_mm"] for k, v in f.items() if k != "origin"}
    z = {k: v["z"] for k, v in f.items() if k != "origin"}
    code = (
        f"for key, p, z in {[(k, tuple(ends[k]), tuple(z[k])) for k in ends]!r}:\n"
        "    connectors[key] = _frame(vertex_at(p), z)\n"
        "for key, test in (('mouth', lambda p: p.X > 0 and p.Z < 30), ('groove', lambda p: p.X < 0 and p.Z > 30)):\n"
        "    published[key] = [{'type': 'bspline', 'length_mm': length_at(test)}]\n"
    )
    sweeps = []
    for h, r in itertools.product((46, 54), (7, 10)):
        v, fs, _ = bar(h, r)
        sweeps.append({"set": {"h": f"{h} mm", "r": f"{r} mm"}, "volume_mm3": v, "bbox_min_mm": [-R, -R, 0],
                       "bbox_max_mm": [R, R, h], "connectors": {k: clean(x) for k, x in fs.items()}})
    # faces: the side, the bottom, the top in two pieces, two bores; edges: the bottom circle, the two closed mouths, and
    # at the top two open curves, two lines where the bore opens and two arcs of the rim
    emit("edg_bar_ports", "A round bar with a cross bore and an open one", BAR_BODY,
         "A bar of radius 20 and height h with two cross bores of radius r at z = 20 and z = 48; the upper one is open "
         "at the top. Each bore meets the bar's side in an edge x = ±√(R² − y²) on either side, one edge each "
         "however a kernel cuts it: closed at the lower bore, open at the upper. left_*, right_*: their ends, x² + y² = R² and "
         "y² + (h − 48)² = r², start at y < 0; #1 is the one at x < 0, by the centroid; by_query: the end at "
         "y > 0 of the edge nearest a point. mouth, groove: their lengths, integrated from the curve, one entity each. The sweep moves the end face to both sides of "
         "the bore's axis.",
         volume, [-R, -R, 0], [R, R, 50], ref, code, f,
         {"solids": 1, "faces": 6, "edges": 9, "vertices": 4}, sweeps, pub)


# --- two equal bars that cross ------------------------------------------------------------------------------------------

def cross():
    a = 15

    def values(n):
        return 2 * PI * a * a * n - 16 / 3 * a ** 3, [-n / 2, -a, -n / 2], [n / 2, a, n / 2]
    volume, lo, hi = values(80)
    pair = "edge(up.side(s.c) & over.side(k.c))"
    body = (
        "  param n = 80 mm range(60 mm, 100 mm)\n\n"
        + sketch("s", "plane.XY", f"circle c center=(0 mm, 0 mm) r={a} mm")
        + "  extrude up from s.c distance=n symmetric\n"
        + sketch("k", "plane.YZ", f"circle c center=(0 mm, 0 mm) r={a} mm")
        + "  extrude over from k.c distance=n symmetric\n\n"
        + "".join(f"  connector c{i} origin=vertex({pair}#{i}, {w}) z={z}\n"
                  for i, w, z in ((1, "start", "-X"), (2, "end", "-X"), (3, "start", "+X"), (4, "end", "+X")))
    )
    f = {f"c{i}": frame([0, y, 0], [x, 0, 0]) for i, y, x in ((1, -a, -1), (2, a, -1), (3, -a, 1), (4, a, 1))}
    f["origin"] = IDENTITY
    ref = f"shape = Cylinder({a}, 80) + Rot(0, 90, 0) * Cylinder({a}, 80)\n"
    code = (f"for key, y, x in (('c1', -{a}, -1), ('c2', {a}, -1), ('c3', -{a}, 1), ('c4', {a}, 1)):\n"
            "    connectors[key] = _frame(vertex_at((0, y, 0)), (x, 0, 0))\n")
    sweeps = [{"set": {"n": f"{n} mm"}, "volume_mm3": values(n)[0], "bbox_min_mm": values(n)[1], "bbox_max_mm": values(n)[2],
               "connectors": {k: clean(x) for k, x in f.items()}} for n in (60, 100)]
    # each side is cut in two by the other bar: 4 sides and 4 ends; 4 half ellipses and 4 circles
    emit("edg_cross", "Two equal bars that cross", body,
         "Two bars of radius 15 and length n about Z and X. Their sides meet in two ellipses that cross at (0, ±15, 0): four "
         "edges, since other edges end where they cross, each a half ellipse from (0, −15, 0) to (0, 15, 0). "
         "Volume 2πa²n − 16a³/3.",
         volume, lo, hi, ref, code, f, {"solids": 1, "faces": 8, "edges": 8, "vertices": 2}, sweeps)


# --- the corners of the pieces of a split face --------------------------------------------------------------------------

SLOTTED = (
    "  param pos = 25 mm range(15 mm, 45 mm)\n"
    "  param w = 60 mm range(55 mm, 80 mm)\n\n"
    + sketch("s", "plane.XY", "rect r corner=(0 mm, 0 mm) w=w h=40 mm")
    + "  extrude block from s.r distance=20 mm\n"
    + sketch("k", "block.cap_end", "rect r corner=(pos, 0 mm) w=8 mm h=40 mm")
    + "  extrude slot from k.r distance=-10 mm op=subtract\n\n"
)


def split_corners():
    def piece(side):
        return f"query(faces, normal=+Z, created_by=block, adjacent_to=slot.side(k.r.{side}))"
    front, back, left, right = (f"block.side(s.r.{x})" for x in ("bottom", "top", "left", "right"))
    body = SLOTTED + (
        f"  connector a origin=query(vertices, adjacent_to={piece('left')}, adjacent_to={front}, adjacent_to=slot.side(k.r.left)) z=+Z\n"
        f"  connector b origin=query(vertices, adjacent_to={piece('right')}, adjacent_to={back}, adjacent_to={right}) z=+Z\n"
        f"  connector c origin=query(vertices, adjacent_to=query(edges, adjacent_to={piece('left')}, adjacent_to={back}), "
        f"adjacent_to={left}) z=+Z\n"
        f"  connector d origin=query(vertices, adjacent_to=query(edges, adjacent_to={piece('right')}, adjacent_to={front}), "
        f"adjacent_to=slot.side(k.r.right)) z=+Z\n"
    )

    def values(at, w):
        f = {"a": [at, 0, 20], "b": [w, 40, 20], "c": [0, 40, 20], "d": [at + 8, 0, 20]}
        return w * 40 * 20 - 8 * 40 * 10, [0, 0, 0], [w, 40, 20], {**{k: frame(p, [0, 0, 1]) for k, p in f.items()}, "origin": IDENTITY}
    volume, lo, hi, f = values(25, 60)
    ref = ("shape = Box(60, 40, 20, align=(Align.MIN, Align.MIN, Align.MIN))\n"
           "shape = shape - Pos(25, 0, 10) * Box(8, 40, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n")
    code = ("for key, p in (('a', (25, 0, 20)), ('b', (60, 40, 20)), ('c', (0, 40, 20)), ('d', (33, 0, 20))):\n"
            "    connectors[key] = _frame(vertex_at(p), (0, 0, 1))\n")
    sweeps = []
    for at, w in itertools.product((15, 45), (55, 80)):
        v, a, b, fs = values(at, w)
        sweeps.append({"set": {"pos": f"{at} mm", "w": f"{w} mm"}, "volume_mm3": v, "bbox_min_mm": a, "bbox_max_mm": b,
                       "connectors": {k: clean(x) for k, x in fs.items()}})
    emit("edg_split_corners", "Corners of the pieces of a split face", body,
         "A slot 8 wide splits the top of a block w by 40 by 20 into two pieces with one name. a, b: corners of either piece, by a query for the "
         "piece among the filters of a query for vertices; c: by a query for its back edge; d: an "
         "end of its front edge. The larger piece changes sides over the sweep, the names do not follow it.",
         volume, lo, hi, ref, code, f, {"solids": 1, "faces": 10, "edges": 24, "vertices": 16}, sweeps)


bar_ports()
cross()
split_corners()
write_error("edg_err_closed", "The end of a closed curve", BAR + f"  connector v origin=vertex({CLOSED}#1, start) z=+Z\n",
            "E3005", "connector v", "The bore meets the bar's side in a closed edge, which has no ends though kernels cut it.")
write_error("edg_err_ordinal", "A third edge of two", BAR + f"  connector v origin=vertex({CLOSED}#3) z=+Z\n",
            "E3001", "connector v", "The bore meets the bar's side in two edges, whatever the number of pieces a kernel stores.")
write_error("edg_err_two", "One edge of two without an ordinal", BAR + f"  connector v origin=vertex({OPEN}, start) z=+Z\n",
            "E3002", "connector v", "The open bore meets the bar's side in two edges; one is meant.")
write_error("edg_err_nothing", "A query inside a query that matches nothing",
            SLOTTED + "  connector v origin=query(vertices, adjacent_to=query(faces, type=cylinder, created_by=slot), nearest=(0 mm, 0 mm, 0 mm)) z=+Z\n",
            "E3003", "connector v", "The slot has no cylindrical face.")
