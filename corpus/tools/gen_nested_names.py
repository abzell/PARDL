#!/usr/bin/env python3
"""Corpus cases for the names of nested copies (spec/naming.md § Nested patterns and mirrors):
nam_nested_* and nam_err_nested_*.

Each part is a plate with holes that patterns and mirrors repeat, to a depth of three. The generator
carries every copy through the levels with its position and its label at each level, writes the
name by the chapter's rule and publishes each wall under it, so that a case fails when a name denotes
another copy than it should. Volume, area and centre of mass are those of a plate less its holes, in closed form,
and are asserted against a build123d model that drills the holes at the computed positions. The sweeps
move the copies past each other: the names must not follow the order in space.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_nested_names.py
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402

ORIGINAL = ("i1", "m1")

# the reference model measures its own bores: each published wall is the cylinder it has at that place
assert REF_TAIL.count("print(json.dumps({") == 1 and REF_TAIL.endswith("}))\n")
TAIL = REF_TAIL.replace("print(json.dumps({", "out = ({")[:-len("}))\n")] + (
    "})\n"
    "bores = []\n"
    "for f in shape.faces().filter_by(GeomType.CYLINDER):\n"
    "    ax, b = f.axis_of_rotation, f.bounding_box()\n"
    "    bores.append((ax.position.X, ax.position.Y, f.radius, b.min.Z, b.max.Z, abs(ax.direction.Z)))\n"
    "out['published'] = {}\n"
    "for i, (x, y) in enumerate(at):\n"
    "    x0, y0, r, lo, hi, dz = min(bores, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)\n"
    "    out['published'][f'w{i + 1}'] = [{'type': 'cylinder', 'axis': [0.0, 0.0, dz],\n"
    "                                      'axis_point_mm': [x0, y0, 0.0], 'radius_mm': r, 'span_mm': [lo, hi]}]\n"
    "print(json.dumps(out))\n"
)


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


class Copy:
    """A hole's axis at (x, y): the feature that made the copy, its labels from that level inwards,
    the role of its wall, and the labels of every level (for the levels outside it)."""

    def __init__(self, x, y, feature, role, labels=(), path=()):
        self.x, self.y, self.feature, self.role = x, y, feature, role
        self.labels, self.path = tuple(labels), tuple(path)

    def name(self):
        labels = list(self.labels)
        if labels and labels[0] == "m2":
            labels = labels[1:]
        while labels and labels[-1] in ORIGINAL:
            labels.pop()
        return ".".join([self.feature, *labels, self.role])


def repeat(feature, seeds, maps):
    """The copies of `seeds` under `maps`, a list of (label, function of (x, y)), the first the
    original: it keeps the names it has."""
    out = []
    for i, (label, f) in enumerate(maps):
        for s in seeds:
            x, y = f(s.x, s.y)
            path = (label, *s.path)
            out.append(Copy(x, y, s.feature, s.role, s.labels, path) if i == 0
                       else Copy(x, y, feature, s.role, path, path))
    return out


def linear(feature, seeds, count, dx=0.0, dy=0.0, skip=()):
    return repeat(feature, seeds, [(f"i{k}", lambda x, y, k=k: (x + (k - 1) * dx, y + (k - 1) * dy))
                                   for k in range(1, count + 1) if k not in skip])


def mirror(feature, seeds, x0=None, y0=None):
    """About the plane x = x0 or y = y0."""
    def f(x, y):
        return (2 * x0 - x, y) if x0 is not None else (x, 2 * y0 - y)
    return repeat(feature, seeds, [("m1", lambda x, y: (x, y)), ("m2", f)])


def clean(v):
    return [float(x) + 0.0 for x in v]


def plate(lo, hi, t, d, holes):
    """Volume, area and centre of mass of the plate lo ... hi, 0 ... t, less through holes of
    diameter d; the holes lie inside it and apart from each other."""
    for i, a in enumerate(holes):
        assert lo[0] + d / 2 < a.x < hi[0] - d / 2 and lo[1] + d / 2 < a.y < hi[1] - d / 2, a.name()
        for b in holes[:i]:
            assert (a.x - b.x) ** 2 + (a.y - b.y) ** 2 > (d + 0.5) ** 2, (a.name(), b.name())
    w, h, n = hi[0] - lo[0], hi[1] - lo[1], len(holes)
    v = w * h * t - n * PI * d * d / 4 * t
    a = 2 * w * h + 2 * t * (w + h) + n * (PI * d * t - PI * d * d / 2)
    c = [((lo[i] + hi[i]) / 2 * w * h * t - sum(PI * d * d / 4 * t * (q.x, q.y)[i] for q in holes)) / v
         for i in range(2)]
    return v, a, [*c, t / 2]


def wall(c, t, d):
    return {"type": "cylinder", "axis": [0.0, 0.0, 1.0], "axis_point_mm": clean([c.x, c.y, 0]),
            "radius_mm": d / 2, "span_mm": [0.0, float(t)]}


def write_part(name, title, body, expected, reference=None, version="0.2"):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n')
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), REF_HEAD + reference + "\n" + TAIL)
    print("wrote", name)


def valid(name, title, params, body, note, lo, hi, t, d, holes, sweeps):
    """`params` is the parameters' defaults, `holes(**params)` every wall, `sweeps` parameter sets."""
    hs = holes(**params)
    names = [h.name() for h in hs]
    assert len(set(names)) == len(names), sorted(n for n in names if names.count(n) > 1)
    v, a, com = plate(lo, hi, t, d, hs)
    ref = (f"shape = Pos({lo[0]}, {lo[1]}, 0) * Box({hi[0] - lo[0]}, {hi[1] - lo[1]}, {t}, "
           "align=(Align.MIN, Align.MIN, Align.MIN))\n"
           f"at = {[(h.x, h.y) for h in hs]}\n"
           "for x, y in at:\n"
           f"    shape = shape - Pos(x, y, {t} / 2) * Cylinder({d} / 2, {t})\n")
    got = run_reference(ref)
    for w, g in [(v, got["volume_mm3"]), (a, got["area_mm2"])]:
        assert abs(w - g) < 1e-9 * w, (name, w, g)
    assert all(abs(x - y) < 1e-6 for x, y in zip(com, got["center_of_mass_mm"])), (name, com, got)
    assert got["topology"]["faces"] == 6 + len(hs), (name, got["topology"])
    order = None
    for s in [params, *sweeps]:
        swept = holes(**(params | s))
        assert [h.name() for h in swept] == names
        plate(lo, hi, t, d, swept)
        rank = [h.name() for h in sorted(swept, key=lambda h: (round(h.x, 6), round(h.y, 6)))]
        order = order or rank
    assert rank != order, f"{name}: the last sweep keeps the order of the copies"
    pub = "".join(f"  publish w{i + 1} = {n}\n" for i, n in enumerate(names))
    box = {"bbox_min_mm": clean([*lo, 0]), "bbox_max_mm": clean([*hi, t])}
    write_part(name, title, body + "\n" + pub, {
        "note": note, "codes": [], "volume_mm3": v, "area_mm2": a, "center_of_mass_mm": clean(com), **box,
        "topology": {"solids": 1, "faces": 6 + len(hs)},
        "published": {f"w{i + 1}": [wall(h, t, d)] for i, h in enumerate(hs)},
        "sweeps": [{"set": {k: f"{x} mm" for k, x in s.items()}, "volume_mm3": v, **box} for s in sweeps],
    }, ref)


def invalid(name, title, body, line, note):
    text = f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'
    lines = [i + 1 for i, x in enumerate(text.split("\n")) if line in x]
    assert len(lines) == 1, (name, lines)
    write_part(name, title, body, {"codes": ["E3001"], "lines": lines, "fails": True, "note": note})


# --- patterns three deep ----------------------------------------------------------------------------
def patterns(p):
    a = linear("cols", [Copy(10, 10, "h", "wall")], 3, dx=p)
    b = linear("rows", a, 2, dy=15)
    return linear("banks", b, 2, dx=50)


PATTERNS = ("  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=180 mm h=40 mm\n  }\n"
            "  extrude plate from s.r distance=8 mm\n"
            "  hole h on=plate.cap_end at=(10 mm, 10 mm) d=4 mm end=through_all\n"
            "  linear_pattern cols of=h dir=+X count=3 spacing=p\n"
            "  linear_pattern rows of=cols dir=+Y count=2 spacing=15 mm\n"
            "  linear_pattern banks of=rows dir=+X count=2 spacing=50 mm\n")
valid(
    "nam_nested_patterns", "A pattern of a pattern of a pattern", {"p": 12},
    "  param p = 12 mm range(8 mm, 60 mm)\n\n" + PATTERNS,
    "Twelve holes from one, by three patterns. Labels run from the outermost level inwards, originals at "
    "the end add nothing (banks.i2.wall), and an original with a copy inside it is written "
    "(banks.i2.i1.i3.wall is not banks.i2.i3.wall, which names nothing). With p = 32 mm the banks "
    "overlap, so the order of the copies along x changes; the names do not.",
    (0, 0), (180, 40), 8, 4, patterns, [{"p": 8}, {"p": 16}, {"p": 32}],
)


# --- mirrors three deep -----------------------------------------------------------------------------
def mirrors(u, v):
    a = mirror("a", [Copy(u, v, "h", "wall")], x0=0)
    b = mirror("b", a, y0=0)
    return mirror("c", b, x0=60)


MIRRORS = ("  sketch s on plane.XY {\n    rect r corner=(-30 mm, -30 mm) w=180 mm h=60 mm\n  }\n"
           "  extrude plate from s.r distance=8 mm\n"
           "  plane mid from=plane.YZ offset=60 mm\n"
           "  hole h on=plate.cap_end at=(u, v) d=5 mm end=through_all\n"
           "  mirror a of=h plane=plane.YZ\n"
           "  mirror b of=a plane=plane.XZ\n"
           "  mirror c of=b plane=mid\n")
PARAMS = "  param u = 20 mm range(-25 mm, 25 mm)\n  param v = 12 mm range(-25 mm, 25 mm)\n\n"
valid(
    "nam_nested_mirrors", "A mirror of a mirror of a mirror", {"u": 20, "v": 12}, PARAMS + MIRRORS,
    "Eight holes from one, by three mirrors. A mirror's own copy adds no label for that mirror (c.wall is "
    "the copy of the first hole); inside it m2 is a mirrored copy and m1 an original with a copy inside. "
    "The sweeps put the first hole in each quadrant, so every copy changes its place in the order of "
    "positions, and the names stay with the copies.",
    (-30, -30), (150, 30), 8, 5, mirrors, [{"u": -20, "v": 12}, {"u": 20, "v": -12}, {"u": -20, "v": -12}],
)


# --- patterns of mirrors and mirrors of patterns ------------------------------------------------------
def mixed(u):
    two = [Copy(u, 10, "h", "p1.wall"), Copy(u, 20, "h", "p2.wall")]
    row = linear("row", two, 4, dx=14, skip=(3,))
    pair = mirror("pair", [Copy(u, -10, "k", "wall")], x0=0)
    line = linear("line", pair, 2, dy=-12)
    return mirror("both", row, x0=0) + mirror("last", line, x0=65)


valid(
    "nam_nested_mixed", "Mirrors of patterns and patterns of mirrors", {"u": 8},
    "  param u = 8 mm range(-15 mm, 15 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(-60 mm, -30 mm) w=210 mm h=60 mm\n  }\n"
    "  extrude plate from s.r distance=8 mm\n"
    "  plane mid from=plane.YZ offset=65 mm\n"
    "  hole h on=plate.cap_end at=[(u, 10 mm), (u, 20 mm)] d=4 mm end=through_all\n"
    "  linear_pattern row of=h dir=+X count=4 spacing=14 mm skip=[3]\n"
    "  mirror both of=row plane=plane.YZ\n"
    "  hole k on=plate.cap_end at=(u, -10 mm) d=4 mm end=through_all\n"
    "  mirror pair of=k plane=plane.YZ\n"
    "  linear_pattern line of=pair dir=-Y count=2 spacing=12 mm\n"
    "  mirror last of=line plane=mid\n",
    "A mirror of a pattern of a hole with two positions (both.i4.p2.wall: the mirrored copy of the "
    "fourth instance's second hole; instance 3 is skipped), and a mirror of a pattern of a mirror "
    "(last.i1.m2.wall: the copy of the mirrored hole in the pattern's original). In the last sweep u is "
    "negative, which swaps each hole with its mirror image along x.",
    (-60, -30), (150, 30), 8, 4, mixed, [{"u": 10}, {"u": 4}, {"u": -10}],
)

# --- errors ---------------------------------------------------------------------------------------------
two = mirror("b", mirror("a", [Copy(20, 12, "h", "wall")], x0=0), y0=0)
assert [c.name() for c in two] == ["h.wall", "a.wall", "b.wall", "b.m2.wall"]
invalid(
    "nam_err_nested_ordinal", "An ordinal on the ID of a nested copy",
    PARAMS + MIRRORS.replace("  mirror c of=b plane=mid\n", "") + "\n  publish w = b.wall#1\n", "publish w",
    "b.wall is one face, the copy of h.wall; the copy of a.wall is b.m2.wall. An ordinal cannot choose "
    "between them.",
)
invalid(
    "nam_err_nested_label", "An original between two copies left out",
    "  param p = 12 mm range(8 mm, 60 mm)\n\n" + PATTERNS + "\n  publish w = banks.i2.i3.wall\n", "publish w",
    "Two copies come to mind for banks.i2.i3.wall; the one of cols' instance 3 in rows' original is "
    "banks.i2.i1.i3.wall, and rows has no instance 3.",
)
