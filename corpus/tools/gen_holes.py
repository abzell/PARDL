#!/usr/bin/env python3
"""Corpus cases for hole extras (spec/holes.md, draft): hole_* cases.

Valid cases have closed-form volumes and boxes, asserted against an independent build123d model; the
area and centre of mass are integrated from the definition (defined.py). The diameters are read here
from spec/tables/holes.toml, and the values the cases use are asserted against the table, so a change
to the table shows here. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_holes.py
"""
import json
import math
import os
import shutil
import sys
import tomllib

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, ROOT, emit, write  # noqa: E402

with open(os.path.join(ROOT, "..", "spec", "tables", "holes.toml"), "rb") as f:
    TABLE = tomllib.load(f)
FITS = {"close": 0, "normal": 1, "loose": 2}


def clearance(size, fit="normal"):
    return TABLE["clearance"][size][FITS[fit]]


# the values the cases rely on, so that the notes below stay true
assert clearance("M8", "close") == 8.4 and clearance("M8") == 9.0 and clearance("M8", "loose") == 10.0
assert clearance("M1.6", "close") == 1.7 and clearance("M6") == 6.6 and clearance("M5", "close") == 5.3
assert TABLE["counterbore"]["ISO 4762"]["M8"] == {"d": 15.0, "depth": 8.0}
assert TABLE["counterbore"]["ISO 4762"]["M5"] == {"d": 10.0, "depth": 5.0}
assert TABLE["countersink"]["ISO 10642"]["M6"] == {"d": 13.44}
assert "M36" not in TABLE["counterbore"]["ISO 4762"] and "M7" not in TABLE["clearance"]


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def plate(h):
    return ("  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n  }\n"
            f"  extrude plate from s.r distance={h} mm\n")


def plate_ref(h):
    return f"shape = Box(60, 40, {h}, align=(Align.MIN, Align.MIN, Align.MIN))\n"


def valid(name, title, h, body, note, volume, ref):
    emit(name, title, None, note, volume, [0, 0, 0], [60, 40, h], plate_ref(h) + ref,
         source=source(name, title, plate(h) + body))


def invalid(name, title, h, body, code, at, note, version="0.2"):
    text = source(name, title, plate(h) + body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t]
    assert len(lines) == 1, (name, at, lines)
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    expected = {"codes": [code], "lines": lines, "fails": True, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def cone_height(r, angle_deg):
    return r / math.tan(math.radians(angle_deg) / 2)


def frustum(h, r1, r2):
    return PI * h / 3 * (r1 * r1 + r1 * r2 + r2 * r2)


# --- 1. drill points ---------------------------------------------------------------------------------
r = 4.25  # d=8.5, and the M10 tap drill 10 - 1.5
t1, t2 = cone_height(r, 118), cone_height(r, 90)
valid(
    "hole_point_angle", "Blind holes with a drill point", 30,
    "  hole h1 on=plate.cap_end at=(15 mm, 20 mm) d=8.5 mm depth=20 mm point_angle=118 deg\n"
    "  hole h2 on=plate.cap_end at=(45 mm, 20 mm) thread=\"M10\" depth=16 mm thread_depth=12 mm "
    "point_angle=90 deg\n",
    "A 60 x 40 x 30 plate with two blind holes from the top. h1: d = 8.5 to the shoulder 20 deep, then a "
    "118 deg point, 4.25 / tan(59 deg) deeper. h2: tapped M10 (tap drill 8.5), 16 deep with a 90 deg "
    "point (4.25 deeper) and 12 of thread (metadata). Volume 72000 - pi r^2 (20 + 16) - "
    "pi r^3 / 3 (1 / tan(59 deg) + 1).",
    72000 - PI * r * r * 36 - PI * r ** 3 / 3 * (1 / math.tan(math.radians(59)) + 1),
    f"shape = shape - Pos(15, 20, 20.5) * Cylinder({r}, 21)\n"
    f"shape = shape - Pos(15, 20, 10 - {t1} / 2) * Cone(0, {r}, {t1})\n"
    f"shape = shape - Pos(45, 20, 22.5) * Cylinder({r}, 17)\n"
    f"shape = shape - Pos(45, 20, 14 - {t2} / 2) * Cone(0, {r}, {t2})\n",
)

# --- 2. clearance fits -------------------------------------------------------------------------------
rs = [4.2, 4.5, 5.0, 0.85]
valid(
    "hole_clearance", "Clearance holes for M8 in the three fits, and M1.6 close", 10,
    "  hole close on=plate.cap_end at=(10 mm, 20 mm) clearance=\"M8\" fit=close end=through_all\n"
    "  hole normal on=plate.cap_end at=(25 mm, 20 mm) clearance=\"M8\" end=through_all\n"
    "  hole loose on=plate.cap_end at=(40 mm, 20 mm) clearance=\"M8\" fit=loose end=through_all\n"
    "  hole tiny on=plate.cap_end at=(52 mm, 20 mm) clearance=\"M1.6\" fit=close end=through_all\n",
    "Through holes sized from ISO 273 (spec/tables/holes.toml): M8 close 8.4, normal (the default) 9, "
    "loose 10; M1.6 close 1.7.",
    24000 - PI * 10 * sum(x * x for x in rs),
    "".join(f"shape = shape - Pos({x}, 20, 5) * Cylinder({q}, 10)\n" for x, q in zip([10, 25, 40, 52], rs)),
)

# --- 3. counterbore and countersink from the tables ---------------------------------------------------
hc = 6.72 - 3.3  # 90 deg: the cone goes in as far as its radius shrinks
valid(
    "hole_screw_seats", "A counterbore and a countersink for screws, and an overridden depth", 20,
    "  hole cb on=plate.cap_end at=(15 mm, 20 mm) clearance=\"M8\" cbore_for=\"ISO 4762\" end=through_all\n"
    "  hole cs on=plate.cap_end at=(45 mm, 20 mm) clearance=\"M6\" csk_for=\"ISO 10642\" end=through_all\n"
    "  hole deep on=plate.cap_end at=(30 mm, 32 mm) clearance=\"M5\" fit=close cbore_for=\"ISO 4762\" "
    "cbore_depth=8 mm end=through_all\n",
    "A 60 x 40 x 20 plate. cb: M8 normal clearance 9 with the ISO 4762 counterbore 15 by 8. cs: M6 "
    "clearance 6.6 with the ISO 10642 countersink 13.44 at 90 deg (3.42 deep). deep: M5 close 5.3 with "
    "the ISO 4762 counterbore diameter 10 and an explicit depth 8 instead of 5.",
    48000
    - PI * (4.5 ** 2 * 12 + 7.5 ** 2 * 8)
    - (PI * 3.3 ** 2 * (20 - hc) + frustum(hc, 6.72, 3.3))
    - PI * (2.65 ** 2 * 12 + 5 ** 2 * 8),
    "shape = shape - Pos(15, 20, 10) * Cylinder(4.5, 20)\n"
    "shape = shape - Pos(15, 20, 16) * Cylinder(7.5, 8)\n"
    "shape = shape - Pos(45, 20, 10) * Cylinder(3.3, 20)\n"
    f"shape = shape - Pos(45, 20, 20 - {hc} / 2) * Cone(3.3, 6.72, {hc})\n"
    "shape = shape - Pos(30, 32, 10) * Cylinder(2.65, 20)\n"
    "shape = shape - Pos(30, 32, 16) * Cylinder(5, 8)\n",
)

# --- invalid cases ---------------------------------------------------------------------------------
AT = "on=plate.cap_end at=(20 mm, 20 mm)"
invalid("hole_err_point_through", "A drill point on a through hole", 10,
        f"  hole h {AT} d=6 mm point_angle=118 deg end=through_all\n",
        "E5001", "hole h", "point_angle= goes with a blind hole.")
invalid("hole_err_point_range", "A drill point of 180 degrees", 10,
        f"  hole h {AT} d=6 mm depth=5 mm point_angle=180 deg\n",
        "E5001", "hole h", "The included angle lies strictly between 0 and 180 deg.")
invalid("hole_err_d_clearance", "A diameter and a clearance size", 10,
        f"  hole h {AT} d=6 mm clearance=\"M8\" end=through_all\n",
        "E5001", "hole h", "clearance= chooses the diameter; d= with it is a conflict.")
invalid("hole_err_size", "A clearance size not in the table", 10,
        f"  hole h {AT} clearance=\"M7\" end=through_all\n",
        "E2501", "hole h", "ISO 273 has no M7; the message lists the nearest sizes (M6, M8).")
invalid("hole_err_fit", "A fit that is not close, normal or loose", 10,
        f"  hole h {AT} clearance=\"M8\" fit=snug end=through_all\n",
        "E2501", "hole h", "fit= is close, normal or loose.")
invalid("hole_err_fit_alone", "A fit without a clearance size", 10,
        f"  hole h {AT} d=9 mm fit=close end=through_all\n",
        "E5001", "hole h", "fit= goes with clearance=.")
invalid("hole_err_cbore_alone", "A counterbore for a screw without a size", 10,
        f"  hole h {AT} d=9 mm cbore_for=\"ISO 4762\" end=through_all\n",
        "E5001", "hole h", "cbore_for= takes the screw size from clearance=.")
invalid("hole_err_standard", "A counterbore for a standard not in the table", 10,
        f"  hole h {AT} clearance=\"M8\" cbore_for=\"ISO 4017\" end=through_all\n",
        "E2501", "hole h", "The counterbore table has ISO 4762 only; the message lists it.")
invalid("hole_err_cbore_size", "A counterbore size not in the table", 40,
        f"  hole h {AT} clearance=\"M36\" cbore_for=\"ISO 4762\" end=through_all\n",
        "E2501", "hole h", "ISO 273 has M36, but the ISO 4762 counterbore table ends at M24.")
invalid("hole_err_thread_depth", "A thread deeper than the hole", 20,
        f"  hole h {AT} thread=\"M8\" depth=10 mm thread_depth=12 mm\n",
        "E5001", "hole h", "thread_depth is at most depth.")
invalid("hole_err_thread_alone", "A thread depth without a thread", 20,
        f"  hole h {AT} d=8 mm depth=10 mm thread_depth=8 mm\n",
        "E5001", "hole h", "thread_depth= goes with thread=.")
invalid("hole_err_version", "A drill point under format 0.1", 10,
        f"  hole h {AT} d=6 mm depth=5 mm point_angle=118 deg\n",
        "E5001", "hole h", "point_angle= is an argument from format 0.2.", version="0.1")
