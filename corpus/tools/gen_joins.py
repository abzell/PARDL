#!/usr/bin/env python3
"""Corpus cases for the joins of shells and drafts (spec/features.md § Shell geometry, § Draft
geometry): shl_*, drf_* and ext_draft_* cases.

The expected values follow the chapter's definition directly. A body with planar faces is a list of side
planes between two level planes; a shell moves each plane by the thickness, a draft turns it about
its line, and the corners are where neighbouring planes intersect. Volume, area and centre of mass are
sums over the resulting polygons (divergence theorem), and every published wall is one of them. Bodies
with rounded corners add the difference between a square corner and a quarter circle, integrated over
the height by Simpson's rule, which is exact for these polynomials. Every value is asserted against a
build123d model that subtracts solids drawn at the computed sizes. Invalid cases give the code and its
line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_joins.py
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


# The reference model measures the published faces itself: `look` gives for each name its kind and a
# point (and the normal or the radius) that tells it apart, and the model reports the nearest face it has.
assert REF_TAIL.count("print(json.dumps({") == 1 and REF_TAIL.endswith("}))\n")
TAIL = REF_TAIL.replace("print(json.dumps({", "out = ({")[:-len("}))\n")] + (
    "})\n"
    "flat, bores = [], []\n"
    "for f in shape.faces():\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        flat.append((f.center(CenterOf.MASS), f.normal_at(), f.area))\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        ax, b = f.axis_of_rotation, f.bounding_box()\n"
    "        bores.append((ax.position.X, ax.position.Y, f.radius, b.min.Z, b.max.Z, abs(ax.direction.Z)))\n"
    "for name, (kind, p, q) in look.items():\n"
    "    if kind == 'plane':\n"
    "        c, n, a = min(flat, key=lambda x: (x[0] - Vector(*p)).length + (x[1] - Vector(*q)).length)\n"
    "        got = {'type': kind, 'normal': list(n), 'point_mm': list(c), 'area_mm2': a}\n"
    "    else:\n"
    "        x, y, r, lo, hi, dz = min(bores, key=lambda b: abs(b[0] - p[0]) + abs(b[1] - p[1]) + abs(b[2] - q))\n"
    "        got = {'type': kind, 'axis': [0.0, 0.0, dz], 'axis_point_mm': [x, y, 0.0], 'radius_mm': r,\n"
    "               'span_mm': [lo, hi]}\n"
    "    out.setdefault('published', {})[name] = [got]\n"
    "print(json.dumps(out))\n"
)


def look(published):
    """What the reference model needs to find the published faces."""
    return "look = " + repr({k: ("plane", f["point_mm"], f["normal"]) if f["type"] == "plane"
                             else ("cylinder", f["axis_point_mm"], f["radius_mm"])
                             for k, f in published.items()}) + "\n"


# --- planar bodies ----------------------------------------------------------------------------------
class Prism:
    """A body between z0 and z1 whose sides are planes (n, d), n . x = d with n outward, in
    counterclockwise order. `names` are the sides' names, then bottom and top."""

    def __init__(self, sides, z0, z1, names):
        self.sides, self.z0, self.z1, self.names = sides, z0, z1, names

    @staticmethod
    def of(points, z0, z1, names, angles=None, neutral=0.0):
        """Over a polygon at z = `neutral`; side i leans by angles[i] degrees against +Z."""
        sides = []
        for i, a in enumerate(points):
            b = points[(i + 1) % len(points)]
            t = np.subtract(b, a) / math.dist(a, b)
            al = math.radians(angles[i]) if angles else 0.0
            n = np.array([t[1] * math.cos(al), -t[0] * math.cos(al), math.sin(al)])
            sides.append((n, float(n @ [*a, neutral])))
        return Prism(sides, z0, z1, names)

    def moved(self, t, opened):
        """The solid that the walls and the opened faces bound: every plane that is not opened moved
        by t along its outward normal."""
        k = len(self.sides)
        by = [0.0 if n in opened else t for n in self.names]
        return Prism([(n, d + by[i]) for i, (n, d) in enumerate(self.sides)],
                     self.z0 - by[k], self.z1 + by[k + 1], self.names)

    def loops(self):
        """The corners of each face, counterclockwise from outside, by name."""
        k = len(self.sides)

        def corner(i, z):
            (n, d), (m, e) = self.sides[i - 1], self.sides[i]
            xy = np.linalg.solve([n[:2], m[:2]], [d - n[2] * z, e - m[2] * z])
            return np.array([*xy, z])
        lo, hi = [corner(i, self.z0) for i in range(k)], [corner(i, self.z1) for i in range(k)]
        out = {self.names[i]: [lo[i], lo[(i + 1) % k], hi[(i + 1) % k], hi[i]] for i in range(k)}
        out[self.names[k]] = lo[::-1]
        out[self.names[k + 1]] = hi
        for i, (n, _) in enumerate(self.sides):
            assert vector_area(out[self.names[i]]) @ n > 0, "a side turned over"
        assert self.z1 > self.z0
        return out


def vector_area(loop):
    return sum(np.cross(np.subtract(b, loop[0]), np.subtract(c, loop[0])) for b, c in zip(loop[1:], loop[2:])) / 2


class Face:
    """A planar face: loops counterclockwise from outside, holes clockwise."""

    def __init__(self, *loops):
        self.loops = loops
        v = sum(vector_area(lp) for lp in loops)
        self.area = float(np.linalg.norm(v))
        self.normal = v / self.area
        m = np.zeros(3)
        for lp in loops:
            for b, c in zip(lp[1:], lp[2:]):
                a = np.cross(np.subtract(b, lp[0]), np.subtract(c, lp[0])) @ self.normal / 2
                m += a * (np.array(lp[0]) + b + c) / 3
        self.centre = m / self.area

    def published(self):
        return {"type": "plane", "normal": clean(self.normal), "point_mm": clean(self.centre), "area_mm2": self.area}


def clean(v):
    return [float(round(x, 12)) + 0.0 for x in v]


def measure(faces):
    """Volume, area and centre of mass of the solid with these faces."""
    v, m = 0.0, np.zeros(3)
    for f in faces:
        for lp in f.loops:
            for b, c in zip(lp[1:], lp[2:]):
                t = float(np.dot(lp[0], np.cross(b, c))) / 6
                v += t
                m += t * (np.array(lp[0]) + b + c) / 4
    return v, sum(f.area for f in faces), m / v


def rev(loop):
    return loop[::-1]


def shell_faces(body, t, opened=(), outward=False):
    """The faces of the shelled body by name: the faces that stayed and the rims under their names,
    the walls as `inner(<face>)` or `outer(<face>)`."""
    mv = body.moved(t if outward else -t, opened)
    out, inn = (mv, body) if outward else (body, mv)
    lo, li = out.loops(), inn.loops()
    faces = {}
    for n in body.names:
        if n in opened:
            faces[n] = Face(lo[n], rev(li[n]))
        else:
            faces[n] = Face(rev(li[n])) if outward else Face(lo[n])
            faces[f"outer({n})" if outward else f"inner({n})"] = Face(lo[n]) if outward else Face(rev(li[n]))
    return faces


# --- cases --------------------------------------------------------------------------------------------
def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"build123d failed:\n{code}\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


JOBS = []


def write_part(name, title, body, expected, reference=None):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n')
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), REF_HEAD + reference + "\n" + TAIL)
    print("wrote", name)


def valid(name, title, body, note, model, reference, publish=(), sweeps=()):
    """`model(**set)` returns (volume, area, centre, box, faces of the solid, published by name);
    `reference(**set)` the build123d model; `sweeps` are parameter sets."""
    JOBS.append((name, title, body, note, model, reference, publish, sweeps))


def write_valid(job):
    name, title, body, note, model, reference, publish, sweeps = job

    def check(p):
        v, a, c, box, count, pub = model(**p)
        code = reference(**p) + look({k: pub[f] for k, (f, _) in publish.items()})
        got = run_reference(code)
        for k, (f, _) in publish.items():
            for key, x in pub[f].items():
                y = got["published"][k][0][key]
                assert x == y or np.allclose(x, y, rtol=1e-8, atol=1e-6), (name, p, k, key, x, y)
        for w, g in [(v, got["volume_mm3"]), (a, got["area_mm2"])]:
            assert abs(w - g) < 1e-8 * w, (name, p, w, g)
        assert np.allclose(c, got["center_of_mass_mm"], atol=1e-6), (name, p, c, got)
        assert np.allclose([*box[0], *box[1]], got["bbox_min_mm"] + got["bbox_max_mm"], atol=1e-5), (name, box, got)
        assert got["topology"]["faces"] == count, (name, count, got["topology"])
        return v, a, c, box, count, pub, code

    v, a, c, box, count, pub, code = check({})
    expected = {
        "note": note, "codes": [], "volume_mm3": v, "area_mm2": a, "center_of_mass_mm": clean(c),
        "bbox_min_mm": clean(box[0]), "bbox_max_mm": clean(box[1]), "topology": {"solids": 1, "faces": count},
    }
    if publish:
        expected["published"] = {k: [pub[f]] for k, (f, _) in publish.items()}
        body += "\n" + "".join(f"  publish {k} = {ref}\n" for k, (_, ref) in publish.items())
    if sweeps:
        expected["sweeps"] = []
        for units, p in sweeps:
            w = check(p)
            expected["sweeps"].append({"set": {k: f"{x} {units[k]}" for k, x in p.items()}, "volume_mm3": w[0],
                                       "bbox_min_mm": clean(w[3][0]), "bbox_max_mm": clean(w[3][1])})
    write_part(name, title, body, expected, code)


def invalid(name, title, body, code, line, note):
    text = f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'
    lines = [i + 1 for i, x in enumerate(text.split("\n")) if line in x]
    assert len(lines) == 1, (name, lines)
    write_part(name, title, body, {"codes": [code], "lines": lines, "fails": True, "note": note})


def planar(faces):
    """The result of a model whose faces are all planar."""
    pts = np.array([p for f in faces.values() for lp in f.loops for p in lp])
    return (*measure(faces.values()), (pts.min(0), pts.max(0)), len(faces),
            {n: f.published() for n, f in faces.items()})


MM = {"t": "mm", "a": "deg", "z": "mm"}
RECT = [(0, 0), (40, 0), (40, 30), (0, 30)]
SIDES = ["b.side(s.r.bottom)", "b.side(s.r.right)", "b.side(s.r.top)", "b.side(s.r.left)"]
CAPS = ["b.cap_start", "b.cap_end"]
BLOCK = ("  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=30 mm\n  }\n"
         "  extrude b from s.r distance=20 mm\n")
ALL = "[" + ", ".join(SIDES) + "]"
THICK = "  param t = 2 mm range(1 mm, 4 mm)\n\n"

# an L, 40 x 30 outside, with arms 12 wide: its concave corner is at (12, 12)
ELL = [(0, 0), (40, 0), (40, 12), (12, 12), (12, 30), (0, 30)]
ELL_SIDES = [f"b.side(s.l{i})" for i in range(1, 7)]


def lines(points):
    return "".join(f"    line l{i + 1} start=({a[0]} mm, {a[1]} mm) end=({b[0]} mm, {b[1]} mm)\n"
                   for i, (a, b) in enumerate(zip(points, points[1:] + points[:1])))


ELL_SRC = "  sketch s on plane.XY {\n" + lines(ELL) + "  }\n  extrude b from s distance=20 mm\n"


def box(lo, hi):
    return (f"Pos({lo[0]}, {lo[1]}, {lo[2]}) * Box({hi[0] - lo[0]}, {hi[1] - lo[1]}, {hi[2] - lo[2]}, "
            "align=(Align.MIN, Align.MIN, Align.MIN))")


def prism_ref(points, z0, z1):
    pts = ", ".join(f"({x}, {y})" for x, y in points)
    return f"Pos(0, 0, {z0}) * extrude(make_face(Polyline({pts}, close=True)), amount={z1 - z0})"


def ell_at(d):
    """The L with every side moved out by d."""
    return [(-d, -d), (40 + d, -d), (40 + d, 12 + d), (12 + d, 12 + d), (12 + d, 30 + d), (-d, 30 + d)]


def pub(prefix, names):
    return {f"w{i + 1}": (n, n if not n.startswith(("inner", "outer")) else f"{prefix}.{n}")
            for i, n in enumerate(names)}


def shell_case(name, title, src, points, sides, note, opened, outward, reference, wall_names, sweeps, angles=None):
    kind = "outer" if outward else "inner"

    def model(t=2):
        return planar(shell_faces(Prism.of(points, 0, 20, sides + CAPS, angles), t, opened, outward))
    faces = f" faces=[{', '.join(opened)}]" if opened else ""
    valid(name, title, THICK + src + f"  shell t1{faces} thickness=t{' outward' if outward else ''}\n", note, model,
          reference, pub("t1", [f"{kind}({n})" for n in wall_names] + list(opened)), [(MM, {"t": t}) for t in sweeps])


shell_case(
    "shl_outward", "An open box shelled outward", BLOCK, RECT, SIDES,
    "A 40 x 30 x 20 block is the cavity of an open box: the walls lie outside it and meet in sharp edges, "
    "(40 + 2 t) (30 + 2 t) (20 + t) less the block. The walls are outer(<face>); the block's faces keep "
    "their IDs, and what is left of the opened face is one rim under that face's ID.",
    ["b.cap_end"], True,
    lambda t=2: f"shape = {box((-t, -t, -t), (40 + t, 30 + t, 20))} - {box((0, 0, 0), (40, 30, 20))}\n",
    SIDES + CAPS[:1], [1, 4])
shell_case(
    "shl_outward_two", "Two neighbouring faces opened, outward", BLOCK, RECT, SIDES,
    "The top and the right side are opened: the walls end on both planes, and each opened face leaves "
    "a rim of its own.",
    ["b.cap_end", "b.side(s.r.right)"], True,
    lambda t=2: f"shape = {box((-t, -t, -t), (40, 30 + t, 20))} - {box((0, 0, 0), (40, 30, 20))}\n",
    [SIDES[0], SIDES[2], SIDES[3], CAPS[0]], [1, 4])
shell_case(
    "shl_closed", "A closed cavity", BLOCK, RECT, SIDES,
    "Without faces= nothing is opened: the block keeps its six faces and gets six inside, a cavity of "
    "(40 - 2 t) (30 - 2 t) (20 - 2 t).",
    [], False,
    lambda t=2: f"shape = {box((0, 0, 0), (40, 30, 20))} - {box((t, t, t), (40 - t, 30 - t, 20 - t))}\n",
    SIDES + CAPS, [1, 4])
shell_case(
    "shl_closed_outward", "A closed cavity, outward", BLOCK, RECT, SIDES,
    "The block becomes the cavity of a closed box with walls outside it.",
    [], True,
    lambda t=2: f"shape = {box((-t, -t, -t), (40 + t, 30 + t, 20 + t))} - {box((0, 0, 0), (40, 30, 20))}\n",
    SIDES + CAPS, [1, 4])
shell_case(
    "shl_concave", "A shell around a concave edge", ELL_SRC, ELL, ELL_SIDES,
    "An L with a concave edge at (12, 12). The walls of its two faces come apart there and are extended to a "
    "sharp edge at (12 - t, 12 - t): the wall's corner is square, not rounded about the edge.",
    ["b.cap_end"], False,
    lambda t=2: f"shape = {prism_ref(ELL, 0, 20)} - {prism_ref(ell_at(-t), t, 20)}\n",
    ELL_SIDES + CAPS[:1], [1, 4])
shell_case(
    "shl_concave_outward", "An outward shell around a concave edge", ELL_SRC, ELL, ELL_SIDES,
    "The same L shelled outward: sharp at its five convex edges, trimmed at the concave one.",
    ["b.cap_end"], True,
    lambda t=2: f"shape = {prism_ref(ell_at(t), -t, 20)} - {prism_ref(ELL, 0, 20)}\n",
    ELL_SIDES + CAPS[:1], [1, 4])

K5, S5 = math.tan(math.radians(5)), 1 / math.cos(math.radians(5))
LEAN = f"  draft d faces={ALL} angle=5 deg pull=+Z neutral=b.cap_start\n"


def frustum_ref(d, z0, z1):
    """The block leaning by 5 deg with its sides moved out by d, between z0 and z1."""
    e = d * S5 - z0 * K5
    return (f"Pos(20, 15, {z0}) * extrude(Rectangle({40 + 2 * e!r}, {30 + 2 * e!r}), amount={z1 - z0}, taper=5)")


shell_case(
    "shl_drafted", "A shell of a drafted block", BLOCK + LEAN, RECT, SIDES,
    "The sides lean by 5 deg; each wall is its side moved by t along the side's own normal, so it is "
    "t / cos(5 deg) thick at any height.",
    ["b.cap_end"], False, lambda t=2: f"shape = {frustum_ref(0, 0, 20)} - {frustum_ref(-t, t, 20)}\n",
    SIDES + CAPS[:1], [1, 4], [5] * 4)
shell_case(
    "shl_drafted_outward", "An outward shell of a drafted block", BLOCK + LEAN, RECT, SIDES,
    "The leaning walls are extended down to the plane of the outer bottom, t below the block, and end on the "
    "plane of the opened top.",
    ["b.cap_end"], True, lambda t=2: f"shape = {frustum_ref(t, -t, 20)} - {frustum_ref(0, 0, 20)}\n",
    SIDES + CAPS[:1], [1, 4], [5] * 4)

# --- rounded corners ------------------------------------------------------------------------------------
SQ = 1 - PI / 4  # a square corner of side 1 less the quarter disk, and its centroid's distance
SC = (5 / 6 - PI / 4) / SQ  # from the corner along each side


def region(points, rounds):
    """Area, first moments and perimeter of a polygon whose right-angled corners i have rounds r."""
    n = len(points)
    a, m, p = 0.0, np.zeros(2), 0.0
    for q, r in zip(points, points[1:] + points[:1]):
        x = q[0] * r[1] - r[0] * q[1]
        a += x / 2
        m += x * np.add(q, r) / 6
        p += math.dist(q, r)
    for i, r in rounds.items():
        v = np.array(points[i], float)
        e = [np.subtract(points[(i + k) % n], v) for k in (-1, 1)]
        e = [x / np.linalg.norm(x) for x in e]
        turn = e[0][1] * e[1][0] - e[0][0] * e[1][1]  # +1 at a convex corner, -1 at a concave one
        assert abs(abs(turn) - 1) < 1e-12 and r > 0
        s = -turn * SQ * r * r
        a += s
        m += s * (v + SC * r * (e[0] + e[1]))
        p += (PI / 2 - 2) * r
    return a, m, p


def layer(at, z0, z1, slope=0.0):
    """Volume, moments and lateral area of the solid with the section `at(z)` (region) from z0 to z1,
    all of whose sides lean by `slope` radians."""
    v, m, s = 0.0, np.zeros(3), 0.0
    for z, w in ((z0, 1), ((z0 + z1) / 2, 4), (z1, 1)):
        a, (mx, my), p = region(*at(z))
        w *= (z1 - z0) / 6
        v += w * a
        m += w * np.array([mx, my, a * z])
        s += w * p / math.cos(slope)
    return v, m, s


# the L with its outer corner at (40, 0) rounded by 4 and its concave corner by 3
ROUND = {1: 4, 3: 3}
ELL_ROUND = (ELL_SRC + f"  fillet f1 edges=[edge({ELL_SIDES[0]} & {ELL_SIDES[1]})] r=4 mm\n"
             f"  fillet f2 edges=[edge({ELL_SIDES[2]} & {ELL_SIDES[3]})] r=3 mm\n")


def ell_round(d):
    return ell_at(d), {1: 4 + d, 3: 3 - d}


def cylinder(x, y, r, z0, z1):
    return {"type": "cylinder", "axis": [0.0, 0.0, 1.0], "axis_point_mm": clean([x, y, 0]), "radius_mm": float(r),
            "span_mm": [float(z0), float(z1)]}


def round_ref(d, z0, z1):
    pts, rs = ell_round(d)
    return (f"extrude_rounded({[tuple(map(float, p)) for p in pts]}, {rs[1]}, {rs[3]}, {z0}, {z1})")


ROUND_REF = (
    "def extrude_rounded(pts, r1, r3, z0, z1):\n"
    "    s = Pos(0, 0, z0) * extrude(make_face(Polyline(*pts, close=True)), amount=z1 - z0)\n"
    "    for i, r in ((1, r1), (3, r3)):\n"
    "        e = [x for x in s.edges().filter_by(Axis.Z) if (x.center() - Vector(*pts[i], (z0 + z1) / 2)).length < 1e-6]\n"
    "        s = fillet(e, r)\n"
    "    return s\n\n\n"
)


def rounded_shell(outward):
    def model(t=2):
        d = t if outward else -t
        b, w = lambda z: ell_round(0), lambda z: ell_round(d)
        z0 = -d
        vb, mb, sb = layer(b, 0, 20)
        vw, mw, sw = layer(w, z0, 20)
        ab, aw = region(*ell_round(0))[0], region(*ell_round(d))[0]
        sign = 1 if outward else -1
        v, m = sign * (vw - vb), sign * (mw - mb)
        area = sb + sw + ab + aw + sign * (aw - ab)
        lo, hi = (-t, -t, -t) if outward else (0, 0, 0), (40 + t, 30 + t, 20) if outward else (40, 30, 20)
        k = "outer" if outward else "inner"
        return v, area, m / v, (np.array(lo, float), np.array(hi, float)), 9 + 9 + 1, {
            f"{k}(f1)": cylinder(36, 4, 4 + d, z0, 20), f"{k}(f2)": cylinder(15, 15, 3 - d, z0, 20)}
    return model


F1 = f"f1.face({ELL_SIDES[0]} & {ELL_SIDES[1]})"
F2 = f"f2.face({ELL_SIDES[2]} & {ELL_SIDES[3]})"
for out in (False, True):
    k = "outer" if out else "inner"
    valid("shl_rounded" + ("_outward" if out else ""),
          "A shell of rounded corners" + (", outward" if out else ""),
          "  param t = 2 mm range(1 mm, " + ("2.5" if out else "3.5") + " mm)\n\n" + ELL_ROUND
          + f"  shell t1 faces=[b.cap_end] thickness=t{' outward' if out else ''}\n",
          "The L with a round of 4 mm at a convex corner and of 3 mm at the concave one. The walls of the rounds are "
          "coaxial cylinders, " + ("4 + t and 3 - t" if out else "4 - t and 3 + t") + " in radius, and meet their "
          "neighbours smoothly.",
          rounded_shell(out),
          (lambda t=2: ROUND_REF + f"shape = {round_ref(t, -t, 20)} - {round_ref(0, 0, 20)}\n") if out else
          (lambda t=2: ROUND_REF + f"shape = {round_ref(0, 0, 20)} - {round_ref(-t, t, 20)}\n"),
          {"convex": (f"{k}(f1)", f"t1.{k}({F1})"), "concave": (f"{k}(f2)", f"t1.{k}({F2})")},
          [(MM, {"t": 1}), (MM, {"t": 2.5 if out else 3.5})])


def shaft(t=2):
    """A stepped shaft, radius 20 to z = 10 and 10 to z = 30, hollowed from the top."""
    v = PI * (400 * 10 + 100 * 20) - PI * ((20 - t) ** 2 * (10 - 2 * t) + (10 - t) ** 2 * (20 + t))
    mz = PI * (400 * 50 + 100 * 20 * 20) - PI * ((20 - t) ** 2 * (10 - 2 * t) * 5
                                                 + (10 - t) ** 2 * (20 + t) * (30 + 10 - t) / 2)
    a = (PI * 400 + 2 * PI * 200 + PI * 300 + 2 * PI * 200 + PI * (100 - (10 - t) ** 2)
         + PI * (20 - t) ** 2 + 2 * PI * (20 - t) * (10 - 2 * t) + PI * ((20 - t) ** 2 - (10 - t) ** 2)
         + 2 * PI * (10 - t) * (20 + t))
    return v, a, [0, 0, mz / v], (np.array([-20.0, -20, 0]), np.array([20.0, 20, 30])), 9, {
        "low": cylinder(0, 0, 20 - t, t, 10 - t), "high": cylinder(0, 0, 10 - t, 10 - t, 30)}


valid("shl_shaft", "A shell of a stepped shaft",
      THICK + "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) d=40 mm\n  }\n"
      "  sketch u on plane.XY {\n    circle c center=(0 mm, 0 mm) d=20 mm\n  }\n"
      "  extrude b from s.c distance=10 mm\n  extrude top from u.c distance=30 mm\n"
      "  shell t1 faces=[top.cap_end] thickness=t\n",
      "The shaft's shoulder joins the upper cylinder in a concave circle. The shoulder's wall is trimmed "
      "by the upper wall, which is extended down to it: a sharp circle at radius 10 - t, z = 10 - t.",
      shaft,
      lambda t=2: ("shape = Pos(0, 0, 5) * Cylinder(20, 10) + Pos(0, 0, 15) * Cylinder(10, 30)\n"
                   f"shape = shape - (Pos(0, 0, 5) * Cylinder({20 - t}, {10 - 2 * t}) + "
                   f"Pos(0, 0, {(30 + t) / 2}) * Cylinder({10 - t}, {30 - t}))\n"),
      {"low": ("low", "t1.inner(b.side(s.c))"), "high": ("high", "t1.inner(top.side(u.c))")},
      [(MM, {"t": 1}), (MM, {"t": 4})])


# --- drafts -------------------------------------------------------------------------------------------
def draft_case(name, title, src, points, sides, note, angles, neutral, reference, sweeps, param):
    def model(a=5):
        return planar({n: Face(lp) for n, lp in
                       Prism.of(points, 0, 20, sides + CAPS, [a if x else 0 for x in angles], neutral).loops().items()})
    valid(name, title, param + src, note, model, reference, pub("d", sides), [(MM, {"a": a}) for a in sweeps])


ANGLE = "  param a = 5 deg range(-10 deg, 20 deg)\n\n"


def wedge_ref(a):
    """The block with the sides y = 0 and x = 0 leaning by a > 0 or a < 0, as a prism of its corners."""
    k = 20 * math.tan(math.radians(a))
    top = [(k, k), (40, k), (40, 30), (k, 30)]
    lo = ", ".join(f"({x}, {y}, 0)" for x, y in RECT)
    hi = ", ".join(f"({x!r}, {y!r}, 20)" for x, y in top)
    return (f"lo = [{lo}]\nhi = [{hi}]\n"
            "faces = [Face(Wire.make_polygon(p)) for p in (lo, hi, *[[lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]]\n"
            "         for i in range(4)])]\n"
            "shape = Solid(Shell(faces))\n")


draft_case(
    "drf_corner", "Two drafted faces that meet",
    BLOCK + f"  draft d faces=[{SIDES[0]}, {SIDES[3]}] angle=a pull=+Z neutral=b.cap_start\n", RECT, SIDES,
    "Two neighbouring sides lean by a about the bottom; their common edge is where the two planes meet, "
    "and the other two sides are trimmed or, for a < 0, extended.",
    [1, 0, 0, 1], 0, lambda a=5: wedge_ref(a), [-10, 20], ANGLE)


def ell_leaning(a):
    """The L leaning on every side about z = 10, sewn from the polygons between its corners."""
    k = math.tan(math.radians(a))

    def ring(z):
        return ell_at(-k * (z - 10))
    lo = ", ".join(f"({x!r}, {y!r}, 0)" for x, y in ring(0))
    hi = ", ".join(f"({x!r}, {y!r}, 20)" for x, y in ring(20))
    return (f"lo = [{lo}]\nhi = [{hi}]\n"
            "faces = [Face(Wire.make_polygon(p)) for p in (lo, hi, *[[lo[i], lo[(i + 1) % 6], hi[(i + 1) % 6], hi[i]]\n"
            "         for i in range(6)])]\n"
            "shape = Solid(Shell(faces))\n")


draft_case(
    "drf_concave", "A draft around a concave edge",
    ELL_SRC + "  plane mid from=plane.XY offset=10 mm\n"
    f"  draft d faces=[{', '.join(ELL_SIDES)}] angle=a pull=+Z neutral=mid\n", ELL, ELL_SIDES,
    "Every side of an L leans about the plane z = 10 through its middle: wider below, narrower above, with "
    "sharp edges at the convex corners and at the concave one.",
    [1] * 6, 10, lambda a=5: ell_leaning(a), [-10, 20], ANGLE)
draft_case(
    "drf_again", "A second draft of the same faces",
    BLOCK + f"  draft d faces={ALL} angle=2 deg pull=+Z neutral=b.cap_start\n"
    f"  draft e faces={ALL} angle=a pull=+Z neutral=b.cap_start\n", RECT, SIDES,
    "The angle is measured from the pull direction: after a draft of 2 deg, one by a makes the sides lean by a, not "
    "by a + 2 deg. With a = 0 deg the block is square again.",
    [1] * 4, 0,
    lambda a=5: f"shape = Pos(20, 15, 0) * extrude(Rectangle(40, 30), amount=20{f', taper={a}' if a else ''})\n",
    [0, 20], "  param a = 5 deg range(0 deg, 20 deg)\n\n")


def oblique(a=5):
    """The side y = 0 turns about its line in the plane through the y axis at 20 deg: z = -x tan(20 deg)."""
    p, b = math.sin(math.radians(a)), math.radians(20)
    line = np.array([math.cos(b), 0, -math.sin(b)])
    nx = p * math.sin(b) / math.cos(b)  # n . line = 0 with n_z = sin(a)
    n = np.array([nx, -math.sqrt(1 - nx * nx - p * p), p])
    assert abs(n @ line) < 1e-15
    body = Prism.of(RECT, 0, 20, SIDES + CAPS)
    body.sides[0] = (n, 0.0)
    return planar({k: Face(lp) for k, lp in body.loops().items()})


def oblique_ref(a=5):
    p, b = math.sin(math.radians(a)), math.radians(20)
    nx = p * math.tan(b)
    n = (nx, -math.sqrt(1 - nx * nx - p * p), p)
    return (f"shape = Pos(0, -20, 0) * Box(40, 50, 20, align=(Align.MIN, Align.MIN, Align.MIN))\n"
            f"shape = split(shape, bisect_by=Plane(origin=(0, 0, 0), z_dir={n!r}), keep=Keep.BOTTOM)\n")


valid("drf_oblique", "A neutral plane at an angle to the pull direction",
      ANGLE + BLOCK + "  plane m from=plane.XY angle=20 deg about=axis.Y\n"
      f"  draft d faces=[{SIDES[0]}] angle=a pull=+Z neutral=m\n",
      "The neutral plane is z = -x tan(20 deg), so the side y = 0 turns about a sloping line through the origin. "
      "Its normal still makes the angle a with the horizontal: n . z = sin(a).",
      oblique, oblique_ref, pub("d", SIDES), [(MM, {"a": -10}), (MM, {"a": 20})])


def smooth(a=5):
    """The block's corner at the origin rounded by 3; the sides y = 0 and x = 0 and the round lean by a."""
    al = math.radians(a)
    k = math.tan(al)

    def at(z):
        return [(k * z, k * z), (40, k * z), (40, 30), (k * z, 30)], {0: 3 - k * z}
    v, m, _ = layer(at, 0, 20)
    e = 20 * k
    r0, r1 = 3.0, 3 - e
    lean = ((40 - 3) + (40 - 3) + (30 - 3) + (30 - 3)) / 2 * 20 / math.cos(al)  # 40 - x - r = 37 at every z
    cone = PI / 2 * (r0 + r1) / 2 * 20 / math.cos(al)
    right, top = (30 + 30 - e) / 2 * 20, (40 + 40 - e) / 2 * 20
    area = lean + cone + right + top + region(*at(0))[0] + region(*at(20))[0]
    lo = min(0.0, e)
    return v, area, m / v, (np.array([lo, lo, 0]), np.array([40.0, 30, 20])), 7, {}


def smooth_ref(a=5):
    k = math.tan(math.radians(a))
    return wedge_ref(a) + (
        "# the round's cone, with its axis at (3, 3)\n"
        f"r0, r1 = 3, {3 - 20 * k!r}\n"
        f"c = Pos(3, 3, 10) * Cone(r0, r1, 20)\n"
        f"q = shape & (Pos(3, 3, 10) * Box(20, 20, 20, align=(Align.MAX, Align.MAX, Align.CENTER)))\n"
        "shape = (shape - q) + (q & c)\n")


valid("drf_smooth", "A drafted face with a round beside it",
      "  param a = 5 deg range(-10 deg, 7 deg)\n\n" + BLOCK
      + f"  fillet f edges=[edge({SIDES[0]} & {SIDES[3]})] r=3 mm\n"
      f"  draft d faces=[{SIDES[0]}] angle=a pull=+Z neutral=b.cap_start\n",
      "Only the side y = 0 is named. The round joins it smoothly and becomes a cone about its own axis, "
      "3 mm in radius at the bottom, and the side x = 0 joins the round smoothly and leans too. The other "
      "two sides stay upright.",
      smooth, smooth_ref, {}, [(MM, {"a": -10}), (MM, {"a": 7})])


def frustum(r0, r1, h):
    return PI * h / 3 * (r0 * r0 + r0 * r1 + r1 * r1), PI * h * h / 12 * (r0 * r0 + 2 * r0 * r1 + 3 * r1 * r1)


def bore(a=5, r=5, neutral=0.0):
    al = math.radians(a)
    r0, r1 = r - math.tan(al) * neutral, r + math.tan(al) * (20 - neutral)
    v, mz = frustum(r0, r1, 20)
    vol = 24000 - v
    area = 2 * 1200 + 2 * 20 * 70 - PI * (r0 * r0 + r1 * r1) + PI * (r0 + r1) * 20 / math.cos(al)
    return vol, area, [20, 15, (240000 - mz) / vol], (np.zeros(3), np.array([40.0, 30, 20])), 7, {}


def bore_ref(a=5, r=5):
    r1 = r + 20 * math.tan(math.radians(a))
    tool = f"Cone({r}, {r1!r}, 20)" if a else f"Cylinder({r}, 20)"
    return f"shape = {box((0, 0, 0), (40, 30, 20))} - Pos(20, 15, 10) * {tool}\n"


valid("drf_bore", "A drafted bore",
      ANGLE + BLOCK + "  hole h on=b.cap_end at=(20 mm, 15 mm) d=10 mm end=through_all\n"
      "  draft d faces=[h.wall] angle=a pull=+Z neutral=b.cap_start\n",
      "The wall of a hole becomes a cone, 5 mm in radius in the neutral plane at the bottom. A positive angle "
      "makes the body narrower along the pull direction, so the hole gets wider.",
      bore, bore_ref, {}, [(MM, {"a": -10}), (MM, {"a": 20})])


def ext_bore(a=5):
    k = math.tan(math.radians(a))
    al = math.radians(a)
    v, m, s = layer(lambda z: ([(k * z, k * z), (40 - k * z, k * z), (40 - k * z, 30 - k * z), (k * z, 30 - k * z)], {}),
                    0, 20, al)
    r1 = 5 + 20 * k
    hv, hz = frustum(5, r1, 20)
    vol = v - hv
    e = 20 * k
    area = s + PI * (5 + r1) * 20 / math.cos(al) + 1200 - 25 * PI + (40 - 2 * e) * (30 - 2 * e) - PI * r1 * r1
    lo, hi = np.array([min(0, e)] * 2 + [0]), np.array([max(40, 40 - e), max(30, 30 - e), 20.0])
    return vol, area, (m - np.array([20 * hv, 15 * hv, hz])) / vol, (lo, hi), 7, {}


valid("ext_draft_hole", "A drafted extrusion with a hole in its profile",
      "  param a = 5 deg range(-10 deg, 10 deg)\n\n"
      "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=30 mm\n"
      "    circle c center=(20 mm, 15 mm) d=10 mm\n  }\n"
      "  extrude b from s distance=20 mm draft=a\n",
      "The sides lean about the profile's plane: the outer ones close in along the extrusion and the hole opens "
      "up, as a draft of all of them would.",
      ext_bore,
      lambda a=5: (f"shape = Pos(20, 15, 0) * extrude(Rectangle(40, 30), amount=20, taper={a})"
                   f" - Pos(20, 15, 10) * Cone(5, {5 + 20 * math.tan(math.radians(a))!r}, 20)\n"),
      {}, [(MM, {"a": -10}), (MM, {"a": 10})])

if __name__ == "__main__":
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        list(pool.map(write_valid, JOBS))
    WIDE = [(0, 0), (40, 0), (40, 20), (10, 20), (10, 30), (0, 30)]
    WIDE_SRC = "  sketch s on plane.XY {\n" + lines(WIDE) + "  }\n  extrude b from s distance=20 mm\n"
    SLOT = [(0, 0), (40, 0), (40, 30), (22, 30), (22, 10), (20, 10), (20, 30), (0, 30)]
    SLOT_SRC = "  sketch s on plane.XY {\n" + lines(SLOT) + "  }\n  extrude b from s distance=20 mm\n"
    TOP = " faces=[b.cap_end]"
    CORNER = f"  fillet f edges=[edge({SIDES[0]} & {SIDES[3]})] r=3 mm\n"
    invalid("shl_err_thick", "Walls that fill the block", BLOCK + "  shell t1 thickness=12 mm\n", "E5010", "shell t1",
            "The block is 20 high: two walls of 12 cross.")
    invalid("shl_err_arm", "Walls that fill one arm", WIDE_SRC + f"  shell t1{TOP} thickness=7 mm\n", "E5010", "shell t1",
            "The arm x < 10, y > 20 is 10 wide and has no room for two walls of 7; the rest of the part has. "
            "The arm is not filled silently.")
    invalid("shl_err_round", "Walls thicker than a round", BLOCK + CORNER + f"  shell t1{TOP} thickness=4 mm\n",
            "E5010", "shell t1", "The wall of a convex round of 3 mm would have a radius of -1 mm.")
    invalid("shl_err_chamfer", "Walls that cut off a chamfer's wall",
            BLOCK + f"  chamfer f edges=[edge({SIDES[0]} & {SIDES[3]})] d=1 mm\n  shell t1{TOP} thickness=3 mm\n",
            "E5010", "shell t1", "The wall of the 1 mm chamfer vanishes for a thickness over 1 / (2 - sqrt(2)) = 1.707 mm.")
    invalid("shl_err_slot", "Walls that cross in a slot",
            SLOT_SRC + f"  shell t1{TOP} thickness=1.5 mm outward\n", "E5010", "shell t1",
            "The slot is 2 wide: the walls outside its two sides cross.")
    invalid("drf_err_closes", "Sides that meet inside the part",
            BLOCK + f"  draft d faces={ALL} angle=40 deg pull=+Z neutral=b.cap_start\n", "E5010", "draft d",
            "The sides 30 apart meet at 15 / tan(40 deg) = 17.9, below the top at 20.")
    NARROW = [(0, 0), (40, 0), (40, 12), (39, 12), (39, 30), (0, 30)]
    invalid("drf_err_vanishes", "A draft past a neighbouring step",
            "  sketch s on plane.XY {\n" + lines(NARROW) + "  }\n  extrude b from s distance=20 mm\n"
            "  draft d faces=[b.side(s.l2)] angle=5 deg pull=+Z neutral=b.cap_start\n", "E5010", "draft d",
            "The step between x = 39 and x = 40 is 1 wide; the side leans past it at z = 1 / tan(5 deg) = 11.4.")
    invalid("drf_err_parallel", "A face parallel to the neutral plane",
            BLOCK + "  draft d faces=[b.cap_end] angle=5 deg pull=+Z neutral=b.cap_start\n", "E5002", "draft d",
            "The top never meets the neutral plane, so there is no line to turn about.")
    invalid("drf_err_smooth", "A drafted face whose round cannot lean",
            BLOCK + f"  fillet f edges=[edge({SIDES[0]} & b.cap_end)] r=3 mm\n"
            f"  draft d faces=[{SIDES[0]}] angle=5 deg pull=+Z neutral=b.cap_start\n", "E5002", "draft d",
            "The round at the top joins the side smoothly, and its axis is not parallel to the pull direction.")
    invalid("drf_err_angle", "A draft of 90 deg",
            BLOCK + f"  draft d faces=[{SIDES[0]}] angle=90 deg pull=+Z neutral=b.cap_start\n", "E5001", "draft d",
            "The angle lies between -90 deg and 90 deg.")
    invalid("ext_err_draft_closes", "A drafted extrusion that closes",
            BLOCK.replace("distance=20 mm", "distance=20 mm draft=40 deg"), "E5010", "extrude b",
            "The sides 30 apart meet at 15 / tan(40 deg) = 17.9, before the end at 20.")
    invalid("ext_err_draft_ellipse", "A drafted ellipse",
            "  sketch s on plane.XY {\n    ellipse e center=(0 mm, 0 mm) a=20 mm b=10 mm\n  }\n"
            "  extrude b from s.e distance=10 mm draft=5 deg\n", "E5003", "extrude b",
            "The profile of a drafted extrusion has lines, arcs and circles only.")
