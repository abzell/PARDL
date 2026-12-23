#!/usr/bin/env python3
"""Corpus cases for multi-body parts (spec/bodies.md): body_* cases.

Valid cases give the part's total volume, area, centre of mass, box and solid count, and `bodies`:
per body its volume, centre of mass, box and solid count. Volumes, boxes and centres of mass are
closed-form and asserted against an independent build123d model of every body (the area is
integrated from the definition, defined.py). Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_bodies.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402

BODY_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n\n\n"
    "def measure(s):\n"
    "    # integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)\n"
    "    v, a = GProp_GProps(), GProp_GProps()\n"
    "    BRepGProp.VolumeProperties_s(s.wrapped, v, 1e-12, False)\n"
    "    BRepGProp.SurfaceProperties_s(s.wrapped, a, 1e-12)\n"
    "    bb = s.bounding_box()\n"
    "    c = v.CentreOfMass()\n"
    "    return {\n"
    '        "volume_mm3": v.Mass(), "area_mm2": a.Mass(),\n'
    '        "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '        "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],\n'
    '        "topology": {"solids": len(s.solids())},\n'
    "    }\n\n\n"
    "# the part is its bodies side by side (no boolean between them: overlaps count once per body)\n"
    "shape = Compound(children=list(bodies.values()))\n"
    "out = measure(shape)\n"
    'out["bodies"] = {n: {k: v for k, v in measure(b).items() if k != "area_mm2"} for n, b in bodies.items()}\n'
    "print(json.dumps(out))\n"
)


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + BODY_TAIL], capture_output=True, text=True)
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


def box(lo, hi):
    """Volume, centre and box of an axis-aligned block."""
    v = (hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2])
    return v, [(a + b) / 2 for a, b in zip(lo, hi)]


def combine(*parts):
    """Volume and centre of mass of solids given as (volume, centre); a negative volume removes."""
    v = sum(p[0] for p in parts)
    return v, [sum(p[0] * p[1][i] for p in parts) / v for i in range(3)]


def close(a, b, tol):
    return abs(a - b) <= tol


def valid(name, title, body, note, bodies, ref):
    """`bodies`: name -> (volume, centre of mass, box min, box max), closed-form, in body order."""
    got = run_reference(ref)
    if list(got["bodies"]) != list(bodies):
        sys.exit(f"{name}: bodies {list(got['bodies'])} vs {list(bodies)}")
    out = {}
    for n, (v, c, lo, hi) in bodies.items():
        g = got["bodies"][n]
        if not close(g["volume_mm3"], v, 1e-7 * v):
            sys.exit(f"{name}.{n}: closed-form volume {v} disagrees with build123d {g['volume_mm3']}")
        for a, b in zip(g["center_of_mass_mm"] + g["bbox_min_mm"] + g["bbox_max_mm"], c + lo + hi):
            if not close(a, b, 1e-6):
                sys.exit(f"{name}.{n}: closed-form centre or box disagrees with build123d: {g}")
        out[n] = {"volume_mm3": v, "center_of_mass_mm": c, "bbox_min_mm": lo, "bbox_max_mm": hi,
                  "topology": {"solids": 1}}
        if g["topology"]["solids"] != 1:
            sys.exit(f"{name}.{n}: {g['topology']['solids']} solids")
    total, com = combine(*[(v, c) for v, c, _, _ in bodies.values()])
    lo = [min(b[2][i] for b in bodies.values()) for i in range(3)]
    hi = [max(b[3][i] for b in bodies.values()) for i in range(3)]
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"], com + lo + hi):
        if not close(a, b, 1e-6):
            sys.exit(f"{name}: closed-form centre or box of the part disagrees with build123d")
    expected = {
        "note": note,
        "codes": [],
        "volume_mm3": total,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": com,
        "bbox_min_mm": lo,
        "bbox_max_mm": hi,
        "topology": {"solids": len(bodies)},
        "bodies": out,
        "baseline": ["area_mm2"],
    }
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, ref), indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + BODY_TAIL)
    print("wrote", name)


def invalid(name, title, body, code, at, note, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    expected = {"codes": [code], "lines": lines, "fails": True, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def sk(name, entity):
    return f"  sketch {name} on plane.XY {{\n    {entity}\n  }}\n"


# --- 1. bodies, a kept union, a subtraction that consumes its tool, a split -----------------------

BLOCK = sk("s", "rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm") + "  extrude base from s.r distance=10 mm\n"
POST = sk("t", "circle c center=(30 mm, 20 mm) r=5 mm") + "  extrude boss from t.c distance=30 mm new_body=post\n"
CUTTER = (sk("u", "rect r corner=(50 mm, 30 mm) w=20 mm h=20 mm")
          + "  extrude block from u.r distance=10 mm new_body=cutter\n")
half_cyl = 25 * PI * 20 / 2      # the half of the post above the block on each side of x = 30
off = 4 * 5 / (3 * PI)           # centroid of a half disc of radius 5 from its diameter
below = combine(box([0, 0, 0], [30, 40, 10]), (half_cyl, [30 - off, 20, 20]))
above = combine(box([30, 0, 0], [60, 40, 10]), (-1000, [55, 35, 5]), (half_cyl, [30 + off, 20, 20]))
valid(
    "body_boolean_split", "Bodies united, subtracted and split",
    BLOCK + POST + CUTTER
    + "  boolean join target=main tools=[post] keep\n"
    + "  boolean trim op=subtract target=main tools=[cutter]\n"
    + "  plane mid from=plane.YZ offset=30 mm\n"
    + "  split halves body=main plane=mid\n",
    "A block (main), a post and a cutter started as bodies of their own; the post is united with main "
    "and kept, the cutter subtracted and consumed, and main split at x = 30 into halves.above (x > 30, "
    "the side the plane's normal +X points to) and halves.below. Bodies in order: the halves where main "
    "stood, then post; the part's volume is the sum, the post counted in its own body and in main.",
    {
        "halves.above": (above[0], above[1], [30, 0, 0], [60, 40, 30]),
        "halves.below": (below[0], below[1], [0, 0, 0], [30, 40, 30]),
        "post": (750 * PI, [30, 20, 15], [25, 15, 0], [35, 25, 30]),
    },
    "block = Box(60, 40, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "post = Pos(30, 20, 15) * Cylinder(5, 30)\n"
    "cutter = Pos(60, 40, 5) * Box(20, 20, 10)\n"
    "main = (block + post) - cutter\n"
    "above = main & Pos(60, 20, 20) * Box(60, 80, 80)\n"
    "below = main & Pos(0, 20, 20) * Box(60, 80, 80)\n"
    'bodies = {"halves.above": above, "halves.below": below, "post": post}\n',
)

# --- 2. move: translate, rotate, frame to frame, copy ----------------------------------------------

valid(
    "body_move_copy", "A bar moved three ways and copied",
    sk("s", "rect r corner=(0 mm, 0 mm) w=40 mm h=40 mm") + "  extrude base from s.r distance=10 mm\n"
    + sk("t", "rect r corner=(0 mm, 0 mm) w=20 mm h=4 mm")
    + "  extrude bar_x from t.r distance=4 mm new_body=bar\n"
    + "  move lift body=bar translate=(0 mm, 0 mm, 10 mm)\n"
    + "  move turn body=bar rotate=90 deg axis=axis.Z\n"
    + "  csys src origin=(0 mm, 0 mm, 0 mm) x=(1, 0, 0) y=(0, 1, 0)\n"
    + "  csys dst origin=(40 mm, 0 mm, 0 mm) x=(0, 1, 0) y=(-1, 0, 0)\n"
    + "  move place body=bar from=src to=dst\n"
    + "  move twin body=bar translate=(0 mm, 10 mm, 0 mm) copy=bar2\n",
    "A 20 x 4 x 4 bar lifted onto the plate (z 10..14), turned 90 deg about +Z (counterclockwise seen "
    "from above: x -4..0, y 0..20), moved from the world frame to a frame at (40, 0, 0) turned 90 deg "
    "(x 20..40, y -4..0), then copied 10 mm along +Y as bar2 (y 6..10); the bar stays.",
    {
        "main": (16000, [20, 20, 5], [0, 0, 0], [40, 40, 10]),
        "bar": (320, [30, -2, 12], [20, -4, 10], [40, 0, 14]),
        "bar2": (320, [30, 8, 12], [20, 6, 10], [40, 10, 14]),
    },
    "main = Box(40, 40, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "bar = Box(20, 4, 4, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "bar = Pos(0, 0, 10) * bar\n"
    "bar = Rot(0, 0, 90) * bar\n"
    "bar = Pos(40, 0, 0) * Rot(0, 0, 90) * bar\n"
    "bar2 = Pos(0, 10, 0) * bar\n"
    'bodies = {"main": main, "bar": bar, "bar2": bar2}\n',
)

# --- 3. detail features find their body; split and delete_body -----------------------------------

fillet_cut = (4 - PI) * 20                    # (r^2 - pi r^2 / 4) along a 20 mm edge, r = 2
# the region between a square corner and a quarter circle of radius r has its centroid
# r (5/6 - pi/4) / (1 - pi/4) from the corner along both sides
dist = 2 * (5 / 6 - PI / 4) / (1 - PI / 4)
corner = (fillet_cut, [40 - dist, 10, 10 - dist])
chamfer_cut = 0.5 * 2 * PI * (6 - 1 / 3)      # triangle 1 x 1 / 2 turned about the axis at radius 6 - 1/3
lug_v = 360 * PI - chamfer_cut
# the ring's height centre weights the triangle by radius: z = int r z dA / int r dA over the
# triangle (r, z) = (6, 10), (5, 10), (6, 9), with int r z dA = A/12 (sum r_i z_i + sum r_i sum z_i)
tri = [(6, 10), (5, 10), (6, 9)]
tri_rz = 0.5 / 12 * (sum(a * b for a, b in tri) + sum(a for a, _ in tri) * sum(b for _, b in tri))
tri_r = 0.5 * sum(a for a, _ in tri) / 3
lug_c = combine((360 * PI, [60, 10, 5]), (-chamfer_cut, [60, 10, tri_rz / tri_r]))
right_half = combine(box([20, 0, 0], [40, 20, 10]), (-corner[0], corner[1]))
valid(
    "body_detail_delete", "Detail features on two bodies, a split and a deleted half",
    sk("s", "rect r corner=(0 mm, 0 mm) w=40 mm h=20 mm") + "  extrude base from s.r distance=10 mm\n"
    + sk("t", "circle c center=(60 mm, 10 mm) r=6 mm") + "  extrude lug from t.c distance=10 mm new_body=ear\n"
    + "  fillet blend edges=[edge(base.cap_end & base.side(s.r.right))] r=2 mm\n"
    + "  chamfer bevel edges=[edge(lug.cap_end & lug.side(t.c))] d=1 mm\n"
    + "  plane mid from=plane.YZ offset=20 mm\n"
    + "  split cut body=main plane=mid\n"
    + "  delete_body drop body=cut.below\n",
    "The fillet acts on main and the chamfer on ear, each the body that holds its edges; main is split at "
    "x = 20 and its lower half deleted. Closed form: the fillet removes (4 - pi) * 20 mm^3, the chamfer "
    "a 1 x 1 triangle turned at radius 6 - 1/3 (Pappus).",
    {
        "cut.above": (right_half[0], right_half[1], [20, 0, 0], [40, 20, 10]),
        "ear": (lug_v, lug_c[1], [54, 4, 0], [66, 16, 10]),
    },
    "main = Box(40, 20, 10, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "main = fillet(main.edges().filter_by(Axis.Y).group_by(Axis.Z)[-1].sort_by(Axis.X)[-1], 2)\n"
    "ear = Pos(60, 10, 5) * Cylinder(6, 10)\n"
    "ear = chamfer(ear.edges().group_by(Axis.Z)[-1], 1)\n"
    "above = main & Pos(40, 10, 5) * Box(40, 40, 20)\n"
    'bodies = {"cut.above": above, "ear": ear}\n',
)

# --- invalid cases ---------------------------------------------------------------------------------

invalid("body_err_unknown", "A body that does not exist",
        BLOCK + sk("t", "circle c center=(30 mm, 20 mm) r=5 mm")
        + "  extrude boss from t.c distance=30 mm body=pots\n",
        "E3001", "body=pots", "No body is called pots; the message gives the nearest body (main).")
invalid("body_err_ended", "A body consumed by a boolean",
        BLOCK + POST + "  boolean join target=main tools=[post]\n"
        + sk("u", "circle c center=(30 mm, 20 mm) r=2 mm")
        + "  extrude cap from u.c distance=40 mm body=post\n",
        "E3001", "extrude cap", "The boolean consumed post (no keep); the message names `join`.")
invalid("body_err_self", "A body combined with itself",
        BLOCK + "  boolean twice target=main tools=[main]\n",
        "E5001", "boolean twice", "The target of a boolean cannot be one of its tools.")
invalid("body_err_name_taken", "A body name given twice",
        BLOCK + POST + sk("u", "circle c center=(10 mm, 10 mm) r=2 mm")
        + "  extrude peg from u.c distance=20 mm new_body=post\n",
        "E5001", "extrude peg", "post is already a body of the part.")
invalid("body_err_both", "body= and new_body= together",
        BLOCK + sk("t", "circle c center=(30 mm, 20 mm) r=5 mm")
        + "  extrude boss from t.c distance=30 mm body=main new_body=post\n",
        "E5001", "new_body=post", "A feature either adds to a body or starts one.")
invalid("body_err_move_args", "A move with two motions",
        BLOCK + "  move m body=main translate=(1 mm, 0 mm, 0 mm) rotate=10 deg axis=axis.Z\n",
        "E5001", "move m", "A move takes exactly one of translate=, rotate= with axis=, or from= with to=.")
invalid("body_err_split_miss", "A split plane that misses the body",
        BLOCK + "  plane far from=plane.YZ offset=100 mm\n  split halves body=main plane=far\n",
        "E5004", "split halves", "The plane x = 100 leaves no solid above it.")
invalid("body_err_ambiguous", "A name in both halves of a split",
        BLOCK + "  plane mid from=plane.YZ offset=30 mm\n  split halves body=main plane=mid\n"
        + "  fillet f edges=[edge(base.cap_end & base.side(s.r.bottom))] r=1 mm\n",
        "E3002", "fillet f", "The edge was cut in two by the split and stands in both halves; body= says which.")
invalid("body_err_across", "One chamfer on two bodies",
        BLOCK + POST
        + "  chamfer c edges=[edge(base.cap_end & base.side(s.r.bottom)), edge(boss.cap_end & boss.side(t.c))] d=1 mm\n",
        "E3005", "chamfer c", "The two edges lie in main and in post; a detail feature acts on one body.")
invalid("body_err_version", "A body statement under format 0.1",
        BLOCK + "  move m body=main translate=(1 mm, 0 mm, 0 mm)\n",
        "E0103", "move m", "move is a keyword from format 0.2.", version="0.1")
invalid("body_err_arg_version", "body= under format 0.1",
        BLOCK + sk("t", "circle c center=(30 mm, 20 mm) r=5 mm")
        + "  extrude boss from t.c distance=30 mm new_body=post\n",
        "E5001", "new_body=post", "new_body= is an argument from format 0.2.", version="0.1")
