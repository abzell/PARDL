#!/usr/bin/env python3
"""Corpus cases for `linear_pattern` in two directions (spec/features.md § Patterns): pat_grid_* and their errors.

Every copy (i, j) is placed at its offset and named by the rule of spec/naming.md § Nested patterns and mirrors: the
label of the second direction, then that of the first, without the originals at the end. The generator asserts that the
copies past the first row have the names and places that two patterns, one of the other, give. The parts
are plates less through holes, or with bosses that lie apart, in closed form, each asserted against a
build123d model that places the same cylinders directly.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_grid_patterns.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from nested import PI, TAIL, Copy, clean, linear, mirror, plate, run_reference, wall, write_part  # noqa: E402


# the reference model measures the rim of each hole in the face it was drilled from, which faces up
SEATS = TAIL.replace("print(json.dumps(out))\n", (
    "top = max(shape.faces().filter_by(GeomType.PLANE), key=lambda f: f.center().Z)\n"
    "rims = [e.arc_center for w in top.inner_wires() for e in w.edges()]\n"
    "z = top.normal_at()\n"
    "x = (Vector(1, 0, 0) - z * z.X).normalized()\n"
    "y = z.cross(x)\n"
    "out['connectors'] = {}\n"
    "for name, (x0, y0) in zip(seats, at):\n"
    "    o = min(rims, key=lambda q: (q.X - x0) ** 2 + (q.Y - y0) ** 2)\n"
    "    out['connectors'][name] = {'origin_mm': [*o], 'x': [*x], 'y': [*y], 'z': [*z]}\n"
    "print(json.dumps(out))\n"))
assert SEATS != TAIL


def grid(feature, seeds, n, m, d1, d2, skip=()):
    """Copy (i, j) at (i - 1) d1 + (j - 1) d2, the copies in the order of j, then of i."""
    assert (1, 1) not in skip and all(1 <= i <= n and 1 <= j <= m for i, j in skip)
    out = []
    for j in range(1, m + 1):
        for i in range(1, n + 1):
            if (i, j) in skip:
                continue
            for s in seeds:
                x = s.x + (i - 1) * d1[0] + (j - 1) * d2[0]
                y = s.y + (i - 1) * d1[1] + (j - 1) * d2[1]
                path = (f"i{j}", f"i{i}", *s.path)
                out.append(Copy(x, y, s.feature, s.role, s.labels, path) if i == j == 1
                           else Copy(x, y, feature, s.role, path, path))
    # what two statements give, past the first row
    row = linear("row", seeds, n, dx=d1[0], dy=d1[1])
    two = {c.name(): (c.x, c.y) for c in linear(feature, row, m, dx=d2[0], dy=d2[1]) if c.feature == feature}
    for c in out:
        if c.feature == feature and c.path[0] != "i1":
            p = two[c.name()]
            assert abs(p[0] - c.x) + abs(p[1] - c.y) < 1e-9, (c.name(), p, c.x, c.y)
    return out


def bosses(lo, hi, t, d, h, at):
    """The plate lo ... hi, 0 ... t, with a boss of diameter d and height h on its top at each place."""
    for i, a in enumerate(at):
        assert lo[0] + d / 2 < a.x < hi[0] - d / 2 and lo[1] + d / 2 < a.y < hi[1] - d / 2, a.name()
        for b in at[:i]:
            assert (a.x - b.x) ** 2 + (a.y - b.y) ** 2 > (d + 0.5) ** 2, (a.name(), b.name())
    w, l, one = hi[0] - lo[0], hi[1] - lo[1], PI * d * d / 4 * h
    v = w * l * t + len(at) * one
    # the top of a boss takes the place of what it covers
    a = 2 * w * l + 2 * t * (w + l) + len(at) * PI * d * h
    c = [((lo[i] + hi[i]) / 2 * w * l * t + sum(one * (q.x, q.y)[i] for q in at)) / v for i in range(2)]
    return v, a, [*c, (w * l * t * t / 2 + len(at) * one * (t + h / 2)) / v]


def valid(name, title, params, body, note, lo, hi, t, d, copies, sweeps=(), builds=(), boss=None, connectors=None):
    """`copies(**params)` gives every copy; `sweeps` keep the copies there are, `builds` change them."""
    def measure(hs):
        return bosses(lo, hi, t, d, boss, hs) if boss else plate(lo, hi, t, d, hs)

    hs = copies(**params)
    names = [h.name() for h in hs]
    assert len(set(names)) == len(names), sorted(n for n in names if names.count(n) > 1)
    v, a, com = measure(hs)
    ref = (f"shape = Pos({lo[0]}, {lo[1]}, 0) * Box({hi[0] - lo[0]}, {hi[1] - lo[1]}, {t}, "
           "align=(Align.MIN, Align.MIN, Align.MIN))\n"
           f"at = {[(float(h.x), float(h.y)) for h in hs]}\n"
           "for x, y in at:\n")
    ref += (f"    shape = shape + Pos(x, y, {t} + {boss} / 2) * Cylinder({d} / 2, {boss})\n" if boss
            else f"    shape = shape - Pos(x, y, {t} / 2) * Cylinder({d} / 2, {t})\n")
    got = run_reference(ref)
    faces = 6 + len(hs) * (2 if boss else 1)
    for w, g in [(v, got["volume_mm3"]), (a, got["area_mm2"])]:
        assert abs(w - g) < 1e-9 * w, (name, w, g)
    assert all(abs(x - y) < 1e-6 for x, y in zip(com, got["center_of_mass_mm"])), (name, com, got)
    assert got["topology"]["faces"] == faces, (name, got["topology"])
    box = {"bbox_min_mm": clean([*lo, 0]), "bbox_max_mm": clean([*hi, t + (boss or 0)])}

    def entry(s):
        swept = copies(**(params | s))
        assert (s in sweeps) == ([h.name() for h in swept] == names), (name, s)
        text = {k: str(x) if isinstance(x, int) else f"{x:g} mm" for k, x in s.items()}
        return {"set": text, "volume_mm3": measure(swept)[0], **box}

    # what is published is there in every build
    others = [{c.name() for c in copies(**(params | s))} for s in builds]
    kept = [(i, h) for i, h in enumerate(hs) if all(h.name() in o for o in others)]
    span = [t, t + boss] if boss else [0, t]
    expected = {
        "note": note, "codes": [], "volume_mm3": v, "area_mm2": a, "center_of_mass_mm": clean(com), **box,
        "topology": {"solids": 1, "faces": faces},
        "published": {f"w{i + 1}": [wall(h, t, d) | {"span_mm": [float(z) for z in span]}] for i, h in kept},
    }
    if connectors:
        # every label of a connector is written, the originals too
        expected["connectors"] = {
            "origin": {"origin_mm": [0.0] * 3, "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "z": [0.0, 0.0, 1.0]}} | {
            ".".join([connectors, *c.path]): {
                "origin_mm": clean([c.x, c.y, t]), "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "z": [0.0, 0.0, 1.0],
            } for c in hs}
    if sweeps:
        expected["sweeps"] = [entry(s) for s in sweeps]
    if builds:
        expected["builds"] = [entry(s) for s in builds]
    pub = "".join(f"  publish w{i + 1} = {n}\n" for i, n in ((i, h.name()) for i, h in kept))
    if connectors:
        ref += f"seats = {[k for k in expected['connectors'] if k != 'origin']}\n"
    write_part(name, title, body + "\n" + pub, expected, ref, tail=SEATS if connectors else TAIL)


def invalid(name, title, statement, note, version="0.2"):
    body = PLATE + f"  {statement}\n"
    text = f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'
    write_part(name, title, body, {"codes": ["E5001"], "lines": [text.split("\n").index("  " + statement) + 1],
                                   "fails": True, "note": note}, version=version)


# --- holes, with single copies left out ----------------------------------------------------------------
SKIP = ((3, 2), (4, 2), (2, 1), (1, 3))


def holes(a, b, n, m):
    return grid("grid", [Copy(10, 10, "h", "wall")], n, m, (a, 0), (0, b), SKIP)


valid(
    "pat_grid_holes", "A grid of holes with single ones left out", {"a": 20.0, "b": 15.0, "n": 5, "m": 4},
    "  param a = 20 mm range(8 mm, 24 mm)\n  param b = 15 mm range(8 mm, 18 mm)\n"
    "  param n = 5 range(4, 8)\n  param m = 4 range(3, 6)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=150 mm h=90 mm\n  }\n"
    "  extrude plate from s.r distance=8 mm\n"
    "  hole h on=plate.cap_end at=(10 mm, 10 mm) d=5 mm end=through_all\n"
    "  linear_pattern grid of=h dir=+X count=n spacing=a dir2=+Y count2=m spacing2=b "
    "skip=[(3, 2), (4, 2), (2, 1), (1, 3)]\n",
    "Five by four holes from one, less two in the middle, one of the first row, (2, 1), and one of the first column, "
    "(1, 3). Copy (i, j) is grid.i<j>.i<i>.wall; (1, 2) is grid.i2.wall and (3, 1) is grid.i1.i3.wall. The sweeps "
    "change the spacings, the builds the counts.",
    (0, 0), (150, 90), 8, 5, holes,
    sweeps=[{"a": 8.0}, {"b": 18.0}, {"a": 24.0, "b": 8.0}],
    builds=[{"n": 4}, {"m": 3}, {"n": 6, "m": 6}],
)


# --- bosses, the second direction oblique --------------------------------------------------------------
def leaning(p):
    # the unit vector along (3, 4, 0) is (0.6, 0.8, 0)
    return grid("grid", [Copy(10, 10, "boss", "side(b.c)")], 4, 3, (0, 15), (0.6 * p, 0.8 * p), ((3, 2), (4, 1)))


valid(
    "pat_grid_bosses", "A leaning grid of bosses", {"p": 20.0},
    "  param p = 20 mm range(10 mm, 50 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=80 mm h=150 mm\n  }\n"
    "  extrude plate from s.r distance=6 mm\n"
    "  sketch b on plate.cap_end {\n    circle c center=(10 mm, 10 mm) r=4 mm\n  }\n"
    "  extrude boss from b.c distance=9 mm\n"
    "  linear_pattern grid of=boss dir=(0, 1, 0) count=4 spacing=15 mm dir2=(3, 4, 0) count2=3 spacing2=p "
    "skip=[(3, 2), (4, 1)]\n",
    "Four by three bosses, the second direction along (0.6, 0.8), less (3, 2) and (4, 1). The spacing is measured along "
    "the direction, whatever its length as written.",
    (0, 0), (80, 150), 6, 8, leaning, sweeps=[{"p": 15.0}, {"p": 40.0}], boss=9,
)


# --- grids inside other patterns and mirrors -----------------------------------------------------------
def inside(a):
    pair = linear("pair", [Copy(a, 10, "h", "wall")], 2, dx=8)
    cells = grid("cells", pair, 3, 2, (20, 0), (0, 12), ((2, 2),))
    line = linear("line", cells, 2, dy=30)
    return mirror("both", line, x0=0)


valid(
    "pat_grid_nested", "A grid of a pattern, repeated and mirrored", {"a": 8.0},
    "  param a = 8 mm range(-70 mm, 12 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(-80 mm, 0 mm) w=160 mm h=70 mm\n  }\n"
    "  extrude plate from s.r distance=8 mm\n"
    "  hole h on=plate.cap_end at=(a, 10 mm) d=4 mm end=through_all\n"
    "  linear_pattern pair of=h dir=+X count=2 spacing=8 mm\n"
    "  linear_pattern cells of=pair dir=+X count=3 spacing=20 mm dir2=+Y count2=2 spacing2=12 mm skip=[(2, 2)]\n"
    "  linear_pattern line of=cells dir=+Y count=2 spacing=30 mm\n"
    "  mirror both of=line plane=plane.YZ\n\n"
    "  connector seat from=both\n",
    "A grid is two levels of labels: both.i2.i2.i3.i2.wall is the mirrored copy of the second line's cell (3, 2), its "
    "second hole. (2, 2) is left out of every copy. A connector from= the mirror writes every label "
    "(seat.m1.i1.i1.i1.i1 is the first hole). In the last sweep the grid lies on the other side of the mirror.",
    (-80, 0), (80, 70), 8, 4, inside, sweeps=[{"a": 5.0}, {"a": -70.0}], connectors="seat",
)

# --- errors ---------------------------------------------------------------------------------------------
PLATE = ("  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=100 mm h=60 mm\n  }\n"
         "  extrude plate from s.r distance=8 mm\n"
         "  hole h on=plate.cap_end at=(10 mm, 10 mm) d=5 mm end=through_all\n")
ROW = "linear_pattern grid of=h dir=+X count=3 spacing=20 mm"
GRID = ROW + " dir2=+Y count2=3 spacing2=15 mm"
invalid("pat_err_grid_alone", "A second direction without its count", ROW + " dir2=+Y spacing2=15 mm",
        "dir2=, count2= and spacing2= go together; count2= is missing.")
invalid("pat_err_grid_count", "A second count of none", ROW + " dir2=+Y count2=0 spacing2=15 mm",
        "count2= is at least 1.")
invalid("pat_err_grid_one", "A grid of the original alone",
        "linear_pattern grid of=h dir=+X count=1 spacing=20 mm dir2=+Y count2=1 spacing2=15 mm",
        "One of the counts of a grid is at least 2.")
invalid("pat_err_grid_parallel", "Both directions along one line", ROW + " dir2=-X count2=3 spacing2=15 mm",
        "dir2= is the opposite of dir=; the two directions of a grid are not parallel.")
invalid("pat_err_grid_skip_number", "A number in the skip list of a grid", GRID + " skip=[2]",
        "A copy of a grid is left out by its pair (i, j).")
invalid("pat_err_grid_skip_outside", "A copy outside the grid", GRID + " skip=[(2, 3), (4, 1)]",
        "The grid has three copies along dir=, so there is no (4, 1).")
invalid("pat_err_grid_skip_original", "The original of a grid left out", GRID + " skip=[(1, 1)]",
        "(1, 1) is the original feature.")
invalid("pat_err_skip_pair", "A pair in the skip list of a row", ROW + " skip=[(2, 1)]",
        "A pattern in one direction leaves copies out by number.")
invalid("pat_err_grid_version", "A second direction under format 0.1", GRID,
        "dir2=, count2= and spacing2= are arguments from format 0.2.", version="0.1")
