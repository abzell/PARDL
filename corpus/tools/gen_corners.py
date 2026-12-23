#!/usr/bin/env python3
"""Corpus cases for the places where rounded edges end, continue and meet (spec/features.md § Fillet geometry):
fil_chain*, fil_miter*, and imp_* for the results the format leaves open there.

A round or a chamfer along the top edges of a prism removes, at the distance u from the side and the depth v below the
top, the region between the edge and the section's arc or line. Along a straight edge the strip at u is as
long as the edge, less or more what its ends take: the bisector of the corner where the next edge is
rounded as well (the mitre), the next side's plane where it is not. Around a vertical round of radius R that
continues the edge it is an arc of radius R - u. Volume, centre of mass and area are integrals of these closed
forms over the section, by Gauss quadrature, asserted against build123d. Where the result is
implementation-defined (spec/kernel.md) the values are the model's, for information, and marked.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_corners.py
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, REF_TAIL, chain, clean, line, run_reference, sketch, write_case  # noqa: E402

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


def valid(name, title, body, note, values, box, faces, code, sweeps=()):
    check(name, values, box, faces, code)
    expected = {"note": note, "codes": [], "volume_mm3": float(values[0]), "area_mm2": float(values[1]),
                "center_of_mass_mm": clean(values[2]), "bbox_min_mm": clean(box[0]), "bbox_max_mm": clean(box[1]),
                "topology": {"solids": 1, "faces": faces}}
    for text, vals, ref in sweeps:
        check(name, vals, box, faces, ref)
        expected.setdefault("sweeps", []).append({"set": text, "volume_mm3": float(vals[0]), "bbox_min_mm": clean(box[0]),
                                                  "bbox_max_mm": clean(box[1])})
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


# --- implementation-defined results
# the integration is wrong on a surface of several spans (1e-3 of the volume); on its pieces it is right
SPLIT_TAIL = (
    "from OCP.GeomAbs import GeomAbs_C3\n"
    "from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideContinuity\n"
    "_d = ShapeUpgrade_ShapeDivideContinuity(shape.wrapped)\n"
    "_d.SetBoundaryCriterion(GeomAbs_C3)\n"
    "_d.SetPCurveCriterion(GeomAbs_C3)\n"
    "_d.SetSurfaceCriterion(GeomAbs_C3)\n"
    "_d.Perform()\n"
) + REF_TAIL.replace("Properties_s(shape.wrapped", "Properties_s(_d.Result()")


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
SIDES = ["bottom", "right", "top", "left"]
ALL = "".join(f"  tag t{i} = f.face(b.cap_end & b.side(s.r.{x}))\n  tag u{i} = f.face(b.cap_start & b.side(s.r.{x}))\n" for i, x in enumerate(SIDES))
for op, arg in (("fillet", "r"), ("chamfer", "d")):
    open_case(f"imp_corners_{op}", f"A block with every edge under a {op}",
              BLOCK + f"  {op} f edges=[b.cap_end, b.cap_start, " + edge(FRONT, SIDE) + ", " + edge(SIDE, "b.side(s.r.top)") + ", "
              + edge("b.side(s.r.top)", "b.side(s.r.left)") + ", " + edge(FRONT, "b.side(s.r.left)") + f"] {arg}=3 mm\n\n" + ALL,
              "Three worked edges meet at each corner, whose patch is implementation-defined: its shape and number of faces, and with "
              "them volume, area and centre of mass. The box and the names of the twelve faces along the edges are not.",
              f"b = Pos(20, 15, 10) * Box(40, 30, 20)\nshape = {op}(b.edges(), 3)\n", MARKED, {"solids": 1}, BOX, ("faces", "edges", "vertices"))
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
