#!/usr/bin/env python3
"""Corpus cases for the places where rounded edges end, continue and meet (spec/features.md § Fillet geometry):
fil_chain*, fil_miter*, fil_corner*, and imp_* for the results the format leaves open there.

A round or a chamfer along the top edges of a prism removes, at the distance u from the side and the depth v below the
top, the region between the edge and the section's arc or line. Along a straight edge the strip at u is as
long as the edge, less or more what its ends take: the bisector of the corner where the next edge is
rounded as well (the mitre), the next side's plane where it is not. Around a vertical round of radius R that
continues the edge it is an arc of radius R - u. Volume, centre of mass and area are integrals of these closed
forms over the section, by Gauss quadrature, asserted against build123d. Three equal rounds between planes meet in a
ball, whose part of the corner has a closed form. Where the result is
implementation-defined (spec/kernel.md) the values are the model's, for information, and marked.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_corners.py
"""
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import LOOK_TAIL, PI, REF_TAIL, SPLIT_TAIL, chain, clean, line, look, run_reference, sketch, write_case  # noqa: E402

GX, GW = np.polynomial.legendre.leggauss(24)
UX, UW = (GX + 1) / 2, GW / 2


def section(kind, r):
    """Points (u, v), weights of the region between the edge and the arc or the line, and the boundary's
    points (u, v) with weights of its length."""
    region, rim = [], []
    for q, w in zip(UX, UW):
        if kind == "arc":  # from the side (0, r) to the top (r, 0) around (r, r)
            a = q * PI / 2
            p, d = np.array([r - r * math.cos(a), r - r * math.sin(a)]), np.array([r * math.sin(a), -r * math.cos(a)]) * PI / 2
        else:
            p, d = np.array([r * q, r - r * q]), np.array([r, -r])
        rim.append((p[0], p[1], w * float(np.hypot(*d))))
        jac = abs(p[0] * d[1] - p[1] * d[0])
        region += [(t * p[0], t * p[1], w * wt * t * jac) for t, wt in zip(UX, UW)]
    return region, rim


def shoelace(pts):
    a = c = 0.0
    for p, q in zip(pts, pts[1:] + pts[:1]):
        k = p[0] * q[1] - q[0] * p[1]
        a, c = a + k / 2, c + k / 6 * (np.array(p) + np.array(q))
    return a, c / a


def rounded_prism(points, height, rounded, kind, r):
    """A prism over a counterclockwise polygon with the top edges `rounded` (indices) rounded."""
    n = len(points)
    pts = [np.array(p, float) for p in points]
    t = [(pts[(i + 1) % n] - pts[i]) for i in range(n)]
    length = [float(np.hypot(*v)) for v in t]
    t = [v / l for v, l in zip(t, length)]
    inward = [np.array([-v[1], v[0]]) for v in t]
    base, middle = shoelace(points)
    volume, moment = base * height, base * height * np.array([*middle, height / 2])
    top, sides, new = base, [height * l for l in length], 0.0
    region, rim = section(kind, r)

    def ends(i, u):
        """Where the strip at the distance u begins and ends along edge i."""
        out = []
        for j, sign, corner in ((i - 1) % n, 1, i), ((i + 1) % n, -1, (i + 1) % n):
            # the angle inside the polygon at the corner; the strip loses u / tan of it, or of its half
            a, b = -t[(corner - 1) % n], t[corner]
            ang = math.atan2(b[0] * a[1] - b[1] * a[0], a @ b) % (2 * PI)
            assert j in rounded or ang < PI  # the ends at other corners are not needed here
            out.append(sign * u / math.tan(ang / 2 if j in rounded else ang))
        return out[0], length[i] + out[1]

    for i in rounded:
        for u, v, w in region:
            s0, s1 = ends(i, u)
            volume -= w * (s1 - s0)
            moment -= w * (s1 - s0) * np.array([*(pts[i] + t[i] * (s0 + s1) / 2 + inward[i] * u), height - v])
        new += sum(w * (ends(i, u)[1] - ends(i, u)[0]) for u, v, w in rim)
        top -= sum(r * w * (ends(i, r * q)[1] - ends(i, r * q)[0]) for q, w in zip(UX, UW))
        sides[i] -= r * length[i]
        for j, corner in ((i - 1) % n, i), ((i + 1) % n, (i + 1) % n):
            if j not in rounded:  # the next side ends at the round
                a, b = -t[(corner - 1) % n], t[corner]
                ang = math.atan2(b[0] * a[1] - b[1] * a[0], a @ b)
                sides[j] -= sum(w for *_, w in region) / math.sin(ang)
    return volume, base + top + sum(sides) + new, moment / volume


def chain_block(w, d, h, big, kind, r):
    """A block with its vertical edge at (w, 0) rounded by `big`, and the top edge around it by r."""
    region, rim = section(kind, r)
    c = np.array([w - big, big])
    corner = (1 - PI / 4) * big * big
    e = big * (5 / 6 - PI / 4) / (1 - PI / 4)
    volume = (w * d - corner) * h
    moment = h * h / 2 * np.array([0, 0, w * d - corner]) + h * np.array([w * d * w / 2 - corner * (w - e), w * d * d / 2 - corner * e, 0])
    la, lb = w - big, d - big
    for u, v, q in region:
        volume -= q * (la + lb + (big - u) * PI / 2)
        z = h - v
        moment -= q * la * np.array([la / 2, u, z]) + q * lb * np.array([w - u, big + lb / 2, z])
        # an arc of radius big - u from -90 deg to 0 about c
        rho = big - u
        moment -= q * rho * np.array([PI / 2 * c[0] + rho, PI / 2 * c[1] - rho, PI / 2 * z])
    base = w * d - corner
    top = base - r * (la + lb) - PI / 4 * (big ** 2 - (big - r) ** 2)
    a = sum(q for *_, q in region)
    walls = h * (la + lb + w + d) + PI / 2 * big * h - r * (la + lb + PI / 2 * big) - 2 * a
    new = sum(q * (la + lb + PI / 2 * (big - u)) for u, v, q in rim)
    return volume, base + top + walls + new, moment / volume


def check(name, values, box, faces, code):
    v, a, c = values
    got = run_reference(code)
    assert abs(v - got["volume_mm3"]) < 2e-7 * v and abs(a - got["area_mm2"]) < 2e-7 * a, (name, v, a, got)
    assert np.allclose(c, got["center_of_mass_mm"], atol=2e-6), (name, c, got)
    assert np.allclose([*box[0], *box[1]], got["bbox_min_mm"] + got["bbox_max_mm"], atol=1e-5), (name, got)
    assert got["topology"]["faces"] == faces, (name, got)


JOBS = []


def queued(f):
    """Puts the calls of f off to the end, where they run side by side."""
    return lambda *a, **k: JOBS.append((f, a, k))


@queued
def valid(name, title, body, note, values, box, faces, code, sweeps=(), published=None, info=None):
    check(name, values, box, faces, code)
    expected = {"note": note, "codes": [], "volume_mm3": float(values[0]), "area_mm2": float(values[1]),
                "center_of_mass_mm": clean(values[2]), "bbox_min_mm": clean(box[0]), "bbox_max_mm": clean(box[1]),
                "topology": {"solids": 1, "faces": faces}}
    if info:  # that a defined corner has no I5011
        expected["info"] = info
    for text, vals, ref in sweeps:
        check(name, vals, box, faces, ref)
        expected.setdefault("sweeps", []).append({"set": text, "volume_mm3": float(vals[0]), "bbox_min_mm": clean(box[0]),
                                                  "bbox_max_mm": clean(box[1])})
    if published:
        expected["published"] = {k: [v] for k, v in published.items()}
        write_case(name, title, body, expected, code + "\n" + look(published) + LOOK_TAIL, tail="")
    else:
        write_case(name, title, body, expected, code)


BLOCK = sketch("s", "plane.XY", "rect r corner=(0 mm, 0 mm) w=40 mm h=30 mm") + "  extrude b from s.r distance=20 mm\n"
BOX = ([0, 0, 0], [40, 30, 20])
FRONT, SIDE, TOP = "b.side(s.r.bottom)", "b.side(s.r.right)", "b.cap_end"


def edge(a, b):
    return f"edge({a} & {b})"


# --- a chain: the round of the vertical edge makes the top edge continue around the corner
def chain_ref(op, r):
    return ("b = Pos(20, 15, 10) * Box(40, 30, 20)\n"
            "b = fillet(b.edges().filter_by(Axis.Z).sort_by_distance((40, 0, 10))[0], 8)\n"
            f"e = b.edges().sort_by_distance((0, 0, 20))\n"
            "e = [x for x in b.edges() if abs(x.center().Z - 20) < 1e-6 and (x.center().Y < 8 - 1e-6 or x.center().X > 40 - 1e-6)]\n"
            f"shape = {op}(e, {r})\n")


CHAIN = "  fillet corner edges=[" + edge(FRONT, SIDE) + "] r=8 mm\n"
AROUND = "corner.face(b.side(s.r.bottom) & b.side(s.r.right))"
for op, kind, arg, what in (("fillet", "arc", "r", "chain"), ("chamfer", "line", "d", "chain_chamfer")):
    valid(f"fil_{what}", f"A {op} that continues along a smooth chain",
          "  param t = 3 mm range(1 mm, 5 mm)\n" + BLOCK + CHAIN + f"  {op} f edges=[" + edge(TOP, FRONT) + f"] {arg}=t\n"
          "\n  tag along = f.face(b.cap_end & b.side(s.r.bottom))\n"
          f"  tag around = f.face(b.cap_end & {AROUND})\n"
          "  tag after = f.face(b.cap_end & b.side(s.r.right))\n",
          "Only the front edge is named. The edge goes on without a corner around the vertical round and along the right side, "
          "so all three are worked, each with a face named after it.",
          chain_block(40, 30, 20, 8, kind, 3), BOX, 10, chain_ref(op, 3),
          [({"t": "5 mm"}, chain_block(40, 30, 20, 8, kind, 5), chain_ref(op, 5))])


# --- mitres: two rounds at a corner of three edges
def prism_ref(points, edges, r, op="fillet"):
    keep = "" if edges is None else f"mids = {[tuple(m) for m in edges]!r}\ne = [x for x in e if any((x.center() - Vector(*m)).length < 1e-6 for m in mids)]\n"
    return (f"b = extrude(Polygon(*{points!r}, align=None), amount=20)\n"
            "e = b.edges().group_by(Axis.Z)[-1]\n" + keep + f"shape = {op}(e, {r})\n")


LEAN = [(0, 0), (40, 0), (55, 30), (0, 30)]
EL = [(0, 0), (40, 0), (40, 12), (12, 12), (12, 30), (0, 30)]
for op, kind, arg, what in (("fillet", "arc", "r", "miter"), ("chamfer", "line", "d", "miter_chamfer")):
    valid(f"fil_{what}", f"Two edges of a {op} at a corner",
          "  param t = 3 mm range(1 mm, 5 mm)\n" + sketch("s", "plane.XY", *chain("l", LEAN)) + "  extrude b from s distance=20 mm\n"
          f"  {op} f edges=[" + edge(TOP, "b.side(s.l0)") + ", " + edge(TOP, "b.side(s.l1)") + f"] {arg}=t\n"
          "\n  tag front = f.face(b.cap_end & b.side(s.l0))\n  tag right = f.face(b.cap_end & b.side(s.l1))\n",
          "The sides meet at 116.6 deg and the edge between them stays sharp: the two faces meet in a mitre over the bisector, "
          "and no face is added. The other ends are cut by the next sides, one of them at a slant.",
          rounded_prism(LEAN, 20, [0, 1], kind, 3), ([0, 0, 0], [55, 30, 20]), 8,
          prism_ref(LEAN, [(20, 0, 20), (47.5, 15, 20)], 3, op),
          [({"t": "5 mm"}, rounded_prism(LEAN, 20, [0, 1], kind, 5), prism_ref(LEAN, [(20, 0, 20), (47.5, 15, 20)], 5, op))])
valid("fil_miter_loop", "Every top edge of an L",
      sketch("s", "plane.XY", *chain("l", EL)) + "  extrude b from s distance=20 mm\n  fillet f edges=[b.cap_end] r=3 mm\n",
      "Six mitres: five at corners that point out and one at the corner that points in, where the rounds are longer than their edges.",
      rounded_prism(EL, 20, list(range(6)), "arc", 3), ([0, 0, 0], [40, 30, 20]), 14, prism_ref(EL, None, 3))


# --- a corner of three equal rounds: a ball
def ball_corner(planes, r):
    """What three rounds of radius r take at the corner of three planes (n, d), n outward and n . x <= d inside, up to
    the planes through the ball's centre normal to the edges: volume, moment, area of the ball, the area
    taken from each plane, and for each edge (i, j) the corner's distance to the end of its round."""
    n = [np.array(a, float) for a, _ in planes]
    top = np.linalg.solve(n, [d for _, d in planes])
    c = np.linalg.solve(n, [d - r for _, d in planes])
    turn = np.linalg.det(n)
    assert turn > 0
    feet, reach = {}, {}
    for i, j in ((0, 1), (1, 2), (2, 0)):
        e = np.cross(n[i], n[j])
        e = -e / np.linalg.norm(e)  # from the corner into the body: e . n_k < 0 for the third plane
        assert e @ n[3 - i - j] < 0
        reach[i, j] = float((c - top) @ e)
        feet[i, j] = top + e * reach[i, j]
    volume, moment, taken = 0.0, np.zeros(3), []
    for k in range(3):
        kite = [top, feet[(k - 1) % 3, k], c + r * n[k], feet[k, (k + 1) % 3]]
        area = 0.0
        for a, b in ((1, 2), (2, 3)):
            t = np.linalg.norm(np.cross(kite[a] - kite[0], kite[b] - kite[0])) / 2
            area += t
            volume += t * r / 3
            moment += t * r / 3 * (kite[0] + kite[a] + kite[b] + c) / 4
        taken.append(area)
    # the solid angle of the three normals, and the integral of the normal over it
    omega = 2 * math.atan2(turn, 1 + n[0] @ n[1] + n[1] @ n[2] + n[2] @ n[0])
    mean = sum(math.acos(np.clip(n[i] @ n[j], -1, 1)) / 2 * np.cross(n[i], n[j]) / np.linalg.norm(np.cross(n[i], n[j])) for i, j in reach)
    volume -= omega * r ** 3 / 3
    moment -= omega * r ** 3 / 3 * c + r ** 4 / 4 * mean
    return volume, moment, omega * r * r, taken, reach, c, top


def strip(ni, nj, r):
    """The section a round takes at the edge of two planes with the outward normals ni, nj: its area, its centroid
    seen from the edge, the width of its strip on each plane, and the length of its arc."""
    turn = math.acos(np.clip(ni @ nj, -1, 1))
    s = r * math.tan(turn / 2)
    b = -(ni + nj) / np.linalg.norm(ni + nj)
    far = r / math.cos(turn / 2)
    whole, sector = r * s, r * r * turn / 2
    area = whole - sector
    # the kite of edge, contacts and centre: two right triangles; the sector's centroid from its centre
    mid = whole * (far + s * math.sin(turn / 2)) / 3 - sector * (far - 4 * r * math.sin(turn / 2) / (3 * turn))
    return area, b * mid / area, s, r * turn


def ball_prism(points, height, rounds, r):
    """A prism over a counterclockwise polygon with rounds on the top edges and vertical edges of its corners `rounds`:
    {corner: True} for a corner whose three edges are rounded. Every round ends at a ball or at a plane normal to its edge."""
    n = len(points)
    p = [np.array(q, float) for q in points]
    t = [(p[(i + 1) % n] - p[i]) for i in range(n)]
    length = [float(np.hypot(*v)) for v in t]
    out = [np.array([v[1], -v[0], 0.0]) / l for v, l in zip(t, length)]
    up = np.array([0, 0, 1.0])
    base, middle = shoelace(points)
    volume, moment = base * height, base * height * np.array([*middle, height / 2])
    top, bottom, sides, new, balls = base, base, [height * l for l in length], 0.0, []
    along = {}  # what the balls take of the top edges
    for k in rounds:
        i = (k - 1) % n
        v, m, ball, taken, reach, c, corner = ball_corner([(out[i], out[i] @ [*p[k], 0]), (out[k], out[k] @ [*p[k], 0]), (up, height)], r)
        assert np.allclose(corner, [*p[k], height])
        volume, moment, new = volume - v, moment - m, new + ball
        sides[i], sides[k], top = sides[i] - taken[0], sides[k] - taken[1], top - taken[2]
        balls.append(c)
        along.setdefault(k, [0, 0])[0] = reach[1, 2]
        along.setdefault(i, [0, 0])[1] = reach[2, 0]
        a, g, s, arc = strip(out[i], out[k], r)
        z = height - reach[0, 1]
        volume, moment = volume - a * z, moment - a * z * (np.array([*p[k], z / 2]) + g)
        sides[i], sides[k], new, bottom = sides[i] - s * z, sides[k] - s * z, new + arc * z, bottom - a
    for i, (lo, hi) in along.items():
        a, g, s, arc = strip(out[i], up, r)
        w = length[i] - lo - hi
        mid = p[i] + t[i] / length[i] * (lo + w / 2)
        volume, moment = volume - a * w, moment - a * w * (np.array([*mid, height]) + g)
        sides[i], top, new = sides[i] - s * w, top - s * w, new + arc * w
        for end, j in ((lo, (i - 1) % n), (hi, (i + 1) % n)):
            if end == 0:  # it ends at the next side, which is normal to it
                assert abs(out[i] @ out[j]) < 1e-12
                sides[j] -= a
    return volume, bottom + top + sum(sides) + new, moment / volume, bottom, balls


CORNER_REF = "e = [x for x in b.edges() if any((x.center() - Vector(*m)).length < 1e-6 for m in mids)]\nshape = fillet(e, {r})\n"


def rounded_block(r):
    """A block of 40 x 30 x 20 with every edge rounded: the block of its balls' centres, grown by r."""
    a = np.array([40.0, 30.0, 20.0]) - 2 * r
    pairs, total = a[0] * a[1] + a[1] * a[2] + a[2] * a[0], sum(a)
    return (a.prod() + 2 * r * pairs + PI * r * r * total + 4 / 3 * PI * r ** 3, 2 * pairs + 2 * PI * r * total + 4 * PI * r * r,
            np.array([20.0, 15.0, 10.0]))


SIDES = ["bottom", "right", "top", "left"]
ALL = "".join(f"  tag t{i} = f.face(b.cap_end & b.side(s.r.{x}))\n  tag u{i} = f.face(b.cap_start & b.side(s.r.{x}))\n" for i, x in enumerate(SIDES))
EVERY = ("edges=[b.cap_end, b.cap_start, " + edge(FRONT, SIDE) + ", " + edge(SIDE, "b.side(s.r.top)") + ", "
         + edge("b.side(s.r.top)", "b.side(s.r.left)") + ", " + edge(FRONT, "b.side(s.r.left)") + "]")
valid("fil_corners", "A block with every edge under a fillet",
      "  param t = 3 mm range(1 mm, 5 mm)\n" + BLOCK + "  fillet f " + EVERY + " r=t\n\n" + ALL,
      "Three equal rounds meet at each corner in an eighth of a ball. The volume is that of the block of the balls' centres grown "
      "by r: with a, b, c its sides, abc + 2r(ab + bc + ca) + pi r^2 (a + b + c) + 4/3 pi r^3. No I5011.",
      rounded_block(3), BOX, 26, "b = Pos(20, 15, 10) * Box(40, 30, 20)\nshape = fillet(b.edges(), 3)\n",
      [({"t": "5 mm"}, rounded_block(5), "b = Pos(20, 15, 10) * Box(40, 30, 20)\nshape = fillet(b.edges(), 5)\n")], info=["I4201"])

KITE = [(0, 0), (40, 0), (58, 24), (0, 67.5)]


def slant(r):
    v, a, c, bottom, balls = ball_prism(KITE, 20, [1], r)
    code = f"b = extrude(Polygon(*{KITE!r}, align=None), amount=20)\nmids = [(20, 0, 20), (49, 12, 20), (40, 0, 10)]\n" + CORNER_REF.format(r=r)
    return (v, a, c), code, balls


RIM = [edge(TOP, "b.side(s.l0)"), edge(TOP, "b.side(s.l1)"), edge("b.side(s.l0)", "b.side(s.l1)")]
vals, code, balls = slant(3)
wide, wide_code, _ = slant(6)
valid("fil_corner_slant", "Three rounds at a corner that is not square",
      "  param t = 3 mm range(1 mm, 8 mm)\n" + sketch("s", "plane.XY", *chain("l", KITE)) + "  extrude b from s distance=20 mm\n"
      "  fillet f edges=[" + ", ".join(RIM) + "] r=t\n\n  publish ball = f.extra\n",
      "The sides meet at 126.9 deg. A ball of radius 3 that touches the top and both sides closes the corner; each round ends in the "
      "plane through its centre normal to the edge.",
      vals, ([0, 0, 0], [58, 67.5, 20]), 10, code, [({"t": "6 mm"}, wide, wide_code)],
      {"ball": {"type": "sphere", "centre_mm": clean(balls[0]), "radius_mm": 3.0}}, ["I4201"])


def pocket(r):
    """A block of 80 x 90 x 30 with a pocket of the prism above, upside down: its corner is concave."""
    v, a, c, bottom, balls = ball_prism(KITE, 20, [1], r)
    block, centre = 80 * 90 * 30.0, np.array([40.0, 45.0, 15.0])
    c = np.array([c[0] + 10, c[1] + 10, 30 - c[2]])
    volume = block - v
    code = (f"b = Pos(40, 45, 15) * Box(80, 90, 30) - Pos(10, 10, 10) * extrude(Polygon(*{KITE!r}, align=None), amount=20)\n"
            "mids = [(30, 10, 10), (59, 22, 10), (50, 10, 20)]\n" + CORNER_REF.format(r=r))
    ball = np.array([balls[0][0] + 10, balls[0][1] + 10, 30 - balls[0][2]])
    return (volume, 2 * (80 * 90 + 80 * 30 + 90 * 30) - 2 * bottom + a, (block * centre - v * c) / volume), code, ball


MOVED = [(x + 10, y + 10) for x, y in KITE]
FLOOR = "p.cap_start"
vals, code, ball = pocket(3)
wide, wide_code, _ = pocket(6)
valid("fil_corner_concave", "Three rounds at the inner corner of a pocket",
      "  param t = 3 mm range(1 mm, 8 mm)\n" + sketch("s", "plane.XY", "rect r corner=(0 mm, 0 mm) w=80 mm h=90 mm") + "  extrude b from s.r distance=30 mm\n"
      "  plane low from=plane.XY offset=10 mm\n" + sketch("o", "low", *chain("l", MOVED)) + "  extrude p from o distance=20 mm op=subtract\n"
      "  fillet f edges=[" + ", ".join([edge(FLOOR, "p.side(o.l0)"), edge(FLOOR, "p.side(o.l1)"), edge("p.side(o.l0)", "p.side(o.l1)")]) + "] r=t\n"
      "\n  publish ball = f.extra\n",
      "All three edges are concave: the ball lies in the pocket and the material fills up to it.",
      vals, ([0, 0, 0], [80, 90, 30]), 15, code, [({"t": "6 mm"}, wide, wide_code)],
      {"ball": {"type": "sphere", "centre_mm": clean(ball), "radius_mm": 3.0}}, ["I4201"] * 2)


# --- implementation-defined results
@queued
def open_case(name, title, body, note, code, marked, topology, box=None, open_counts=(), tail=REF_TAIL):
    got = run_reference(code, tail)
    values = {k: got[k] for k in ("volume_mm3", "area_mm2", "center_of_mass_mm", "bbox_min_mm", "bbox_max_mm")}
    if box:
        assert np.allclose([*box[0], *box[1]], values["bbox_min_mm"] + values["bbox_max_mm"], atol=1e-5), (name, got)
        values["bbox_min_mm"], values["bbox_max_mm"] = clean(box[0]), clean(box[1])
    counts = {**topology, **{k: got["topology"][k] for k in open_counts}}
    assert all(got["topology"][k] == v for k, v in topology.items()), (name, got)
    write_case(name, title, body,
               {"note": note, "codes": [], "info": ["I4201", "I5011"], **values, "topology": counts,
                "implementation_defined": marked + [f"topology.{k}" for k in open_counts], "baseline": marked}, code, tail)


MARKED = ["volume_mm3", "area_mm2", "center_of_mass_mm"]
open_case("imp_corners_chamfer", "A block with every edge under a chamfer",
          BLOCK + "  chamfer f " + EVERY + " d=3 mm\n\n" + ALL,
          "Three worked edges meet at each corner, whose patch is implementation-defined for a chamfer: its shape and number of faces, and with "
          "them volume, area and centre of mass. The box and the names of the twelve faces along the edges are not.",
          "b = Pos(20, 15, 10) * Box(40, 30, 20)\nshape = chamfer(b.edges(), 3)\n", MARKED, {"solids": 1}, BOX, ("faces", "edges", "vertices"))
open_case("imp_corner_mixed", "A convex round that meets a concave one",
          sketch("s", "plane.XY", *chain("l", EL)) + "  extrude b from s distance=20 mm\n  fillet f edges=["
          + edge(TOP, "b.side(s.l2)") + ", " + edge("b.side(s.l2)", "b.side(s.l3)") + "] r=3 mm\n"
          "\n  tag convex = f.face(b.cap_end & b.side(s.l2))\n  tag concave = f.face(b.side(s.l2) & b.side(s.l3))\n",
          "Two of the three edges at the inner corner are rounded, a convex and a concave one: the format leaves the patch between them open.",
          f"b = extrude(Polygon(*{EL!r}, align=None), amount=20)\n"
          "mids = [(26, 12, 20), (12, 12, 10)]\n"
          "e = [x for x in b.edges() if any((x.center() - Vector(*m)).length < 1e-6 for m in mids)]\n"
          "shape = fillet(e, 3)\n", MARKED, {"solids": 1}, ([0, 0, 0], [40, 30, 20]), ("faces", "edges", "vertices"))
open_case("imp_shell_spline", "An outward shell with a spline side",
          "  sketch s on plane.XY {\n    " + line("a", (0, 0), (40, 0)) + "\n    " + line("b", (40, 0), (40, 20))
          + "\n    spline c points=[(40 mm, 20 mm), (20 mm, 28 mm), (0 mm, 20 mm)]\n    " + line("d", (0, 20), (0, 0)) + "\n  }\n"
          "  extrude b from s distance=15 mm\n  shell h faces=[b.cap_end] thickness=2 mm outward\n"
          "\n  tag curved = h.outer(b.side(s.c))\n  tag right = h.outer(b.side(s.b))\n",
          "The wall of the spline side has to go on past the side's edges to meet its neighbours, and how is implementation-defined. The faces and "
          "their names are not.",
          "p = Wire([Edge.make_line((40, 0), (40, 20)), Edge.make_bezier((40, 20), (20, 28), (0, 20)),\n"
          "          Edge.make_line((0, 20), (0, 0)), Edge.make_line((0, 0), (40, 0))])\n"
          "b = extrude(Face(p), amount=15)\n"
          "shape = offset(b, amount=2, openings=[b.faces().sort_by(Axis.Z)[-1]], kind=Kind.INTERSECTION)\n",
          MARKED, {"solids": 1, "faces": 11}, ([-2, -2, -2], [42, 26, 15]), tail=SPLIT_TAIL)

if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        for done in [pool.submit(f, *a, **k) for f, a, k in JOBS]:
            done.result()
