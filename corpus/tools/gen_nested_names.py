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
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from nested import Copy, clean, linear, mirror, plate, run_reference, wall, write_part  # noqa: E402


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
