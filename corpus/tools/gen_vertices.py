#!/usr/bin/env python3
"""Corpus cases for vertex references (spec/vertices.md): vtx_* cases.

The valid case is a block with a boss and a hole after it; every vertex form of the chapter sets a
connector origin (directly or through a datum point). The expected frames are closed form for every
swept length and height; at the nominal values each origin is checked against the nearest vertex of the
independent build123d model, which must lie on it. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_vertices.py
"""
import itertools
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402
from framelib import IDENTITY, REF_FRAMES, check_frames, clean, frame, ref_tail  # noqa: E402


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def bundle(d, name):
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')


BLOCK = (
    "  param l = 60 mm range(40 mm, 80 mm)\n"
    "  param h = 20 mm range(10 mm, 30 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=l h=40 mm\n  }\n"
    "  extrude block from s.r distance=h\n"
    "  sketch c on block.cap_end {\n    circle k center=(l / 2, 20 mm) r=8 mm\n  }\n"
    "  extrude boss from c.k distance=10 mm\n"
    "  hole pin on=block.cap_end at=(10 mm, 10 mm) d=4 mm end=through_all\n"
)
CORNER = "vertex(block.cap_end & block.side(s.r.right) & block.side(s.r.top))"
BOTTOM_EDGE = "edge(block.cap_end & block.side(s.r.bottom))"


def frames(l, h):
    return {
        "corner": frame([l, 40, h], [0, 0, 1]),
        "tip": frame([l, 0, h], [0, 0, 1]),
        "start": frame([0, 0, h], [0, -1, 0]),
        "low": frame([0, 0, h], [1, 0, 0]),
        "far": frame([l, 40, 0], [0, 0, 1]),
        "base": frame([0, 0, 0], [0, 0, 1]),
        "origin": IDENTITY,
    }


def volume(l, h):
    return l * 40 * h + PI * 64 * 10 - PI * 4 * h


def bbox(l, h):
    return [0, 0, 0], [l, 40, h + 10]


BODY = (
    BLOCK
    + "  point p at=vertex(block.cap_start & block.side(s.r.left) & block.side(s.r.bottom))\n\n"
    + f"  connector corner origin={CORNER} z=+Z\n"
    + f"  connector tip origin=vertex({BOTTOM_EDGE}, end) z=+Z\n"
    + f"  connector start origin=vertex({BOTTOM_EDGE}, start) z=-Y\n"
    + "  connector low origin=vertex(block.side(s.r.left))#2 z=+X\n"
    + "  connector far origin=query(vertices, adjacent_to=block.side(s.r.top), nearest=(100 mm, 100 mm, 0 mm)) z=+Z\n"
    + "  connector base origin=p z=+Z\n"
)
REF = (
    "shape = Box(60, 40, 20, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "shape = shape + Pos(30, 20, 25) * Cylinder(8, 10)\n"
    "shape = shape - Pos(10, 10, 10) * Cylinder(2, 20)\n"
)
# each origin is the build123d vertex nearest the closed-form point, which must lie on it
FRAMES_CODE = (
    "def _vertex(p):\n"
    "    v = min(shape.vertices(), key=lambda v: (Vector(v.X, v.Y, v.Z) - Vector(*p)).length)\n"
    "    assert (Vector(v.X, v.Y, v.Z) - Vector(*p)).length < 1e-6, (p, v)\n"
    "    return (v.X, v.Y, v.Z)\n"
    "for key, p, z in (('corner', (60, 40, 20), (0, 0, 1)), ('tip', (60, 0, 20), (0, 0, 1)),\n"
    "                  ('start', (0, 0, 20), (0, -1, 0)), ('low', (0, 0, 20), (1, 0, 0)),\n"
    "                  ('far', (60, 40, 0), (0, 0, 1)), ('base', (0, 0, 0), (0, 0, 1))):\n"
    "    connectors[key] = _frame(_vertex(p), z)\n"
)


def valid():
    name, title = "vtx_corners", "Connectors on the corners of a block"
    code = REF_HEAD + REF_FRAMES + REF + "\n" + ref_tail(FRAMES_CODE)
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"{name}: build123d failed:\n{out.stderr}")
    got = json.loads(out.stdout.strip().splitlines()[-1])
    v, (lo, hi) = volume(60, 20), bbox(60, 20)
    if abs(got["volume_mm3"] - v) > 1e-6 * v:
        sys.exit(f"{name}: closed-form volume {v} disagrees with build123d {got['volume_mm3']}")
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], lo + hi):
        if abs(a - b) > 1e-5:
            sys.exit(f"{name}: closed-form box disagrees with build123d")
    nominal = frames(60, 20)
    check_frames(name, {k: f for k, f in nominal.items() if k != "origin"}, got["connectors"])
    sweeps = []
    for l, h in itertools.product([40, 80], [10, 30]):
        s_lo, s_hi = bbox(l, h)
        sweeps.append({
            "set": {"l": f"{l} mm", "h": f"{h} mm"},
            "volume_mm3": volume(l, h),
            "bbox_min_mm": s_lo,
            "bbox_max_mm": s_hi,
            "connectors": {k: clean(f) for k, f in frames(l, h).items()},
        })
    expected = {
        "note": "A block l by 40 by h with a boss and a hole after it. corner: the vertex of three faces; "
                "tip and start: the ends of the top front edge (start first in position order, x then y "
                "then z); low: the second vertex of the left face in position order, (0, 0, h); far: the "
                "vertex of the back face nearest (100, 100, 0); base: a datum point at a vertex. The boss "
                "and the hole add faces and edges but no vertex these names denote, and every origin "
                "follows the sweep of l and h.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": lo,
        "bbox_max_mm": hi,
        "topology": {"solids": 1},
        "connectors": {k: clean(f) for k, f in nominal.items()},
        "absent": [],
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, BODY))
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, code), indent=2) + "\n")
    write(os.path.join(d, "reference.py"), code)
    print("wrote", name)


def invalid(name, title, line, code, note, version="0.2"):
    text = source(name, title, BLOCK + line + "\n", version)
    at = line.strip()
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if t.strip() == at]
    assert len(lines) == 1, (name, lines)
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    expected = {"codes": [code], "lines": lines, "fails": True, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


valid()
invalid("vtx_err_kind", "A vertex where edges are wanted",
        f"  fillet f edges=[{CORNER}] r=1 mm", "E3005", "fillet takes edges; a vertex is the wrong kind.")
invalid("vtx_err_missing", "Faces that share no vertex",
        "  connector v origin=vertex(block.cap_end & block.cap_start) z=+Z", "E3001",
        "The top and bottom faces have no vertex in common.")
invalid("vtx_err_ordinal", "A face's vertices without an ordinal",
        "  connector v origin=vertex(block.side(s.r.left)) z=+Z", "E3002",
        "The left face has four vertices; one is needed, so an ordinal must choose.")
invalid("vtx_err_count", "A vertex query that matches eight",
        "  connector v origin=query(vertices, created_by=block) z=+Z", "E3003",
        "The block's faces have eight vertices; an origin needs one.")
invalid("vtx_err_filter", "A vertex query by size",
        "  connector v origin=query(vertices, largest) z=+Z", "E3004",
        "largest and smallest do not apply to vertices.")
invalid("vtx_err_closed", "The end of a closed edge",
        "  connector v origin=vertex(edge(boss.cap_end & boss.side(c.k)), start) z=+Z", "E3005",
        "The boss's top circle is a closed edge and has no ends.")
invalid("vtx_err_end_word", "An edge end that is neither start nor end",
        f"  connector v origin=vertex({BOTTOM_EDGE}, middle) z=+Z", "E2501",
        "The second argument of vertex(<edge>, ...) is start or end.")
invalid("vtx_err_mixed", "A face and an edge as generators",
        f"  connector v origin=vertex(block.side(s.r.left) & {BOTTOM_EDGE}) z=+Z", "E3005",
        "The generators are faces, or one edge, not both.")
invalid("vtx_err_version", "A vertex under format 0.1",
        f"  point p at={CORNER}", "E5003",
        "Format 0.1 does not support vertex references.", version="0.1")
