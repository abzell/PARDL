#!/usr/bin/env python3
"""Corpus cases for cosmetic threads (spec/threads.md): thr_* cases.

A thread does not change the solid, so each valid case's geometry is that of the body without it: a
cylinder or a block with a bore, in closed form, asserted against a build123d model of the same body.
The thread data comes from spec/tables/threads.toml and the formulas of spec/threads.md § Designations,
worked out here from the table; the start and the direction along the axis from the body's dimensions.
Invalid cases give the code and its line; the warning case gives W5009 and builds.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_threads.py
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tomllib

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402

with open(os.path.join(ROOT, "..", "spec", "tables", "threads.toml"), "rb") as f:
    TABLE = tomllib.load(f)

REF_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)\n"
    "BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)\n"
    "bb = shape.bounding_box()\n"
    "c = _v.CentreOfMass()\n"
    "print(json.dumps({\n"
    '    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),\n'
    '    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],\n'
    '    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},\n'
    "}))\n"
)

S3 = math.sqrt(3.0)


def designation(spec):
    """(family, d, P) of a designation, by spec/threads.md § Designations; None if the table lacks it."""
    m = re.fullmatch(r"(M[0-9.]+)(?:x([0-9.]+))?", spec)
    if m:
        row = TABLE["metric"].get(m.group(1))
        if row is None:
            return None
        p = float(m.group(2)) if m.group(2) else row["coarse"]
        if p != row["coarse"] and p not in row["fine"]:
            return None
        return "metric", float(m.group(1)[1:]), p
    m = re.fullmatch(r"(#\d+|\d+(?:-\d+/\d+)?|\d+/\d+)-(\d+) (UNC|UNF|UNEF)", spec)
    if m:
        row = TABLE["unified"].get(m.group(1))
        if row is None or row.get(m.group(3)) != int(m.group(2)):
            return None
        return "unified", 25.4 * row["d_in"], 25.4 / int(m.group(2))
    row = TABLE["pipe"].get(spec)
    if row is not None:
        return "pipe", row["d"], 25.4 / row["tpi"]
    return None


def diameters(family, d, p):
    """(d2, d1): the pitch and minor diameters."""
    if family == "pipe":
        h = 0.640327 * p
        return d - h, d - 2 * h
    return d - 3 * S3 / 8 * p, d - 5 * S3 / 8 * p


def thread(spec, kind, length, start, axis, cls=None, hand="right", face_d=None):
    family, d, p = designation(spec)
    d2, d1 = diameters(family, d, p)
    if face_d is not None:
        lo, hi = (d2, d) if kind == "external" else (d1, d2)
        assert lo - 1e-9 <= face_d <= hi + 1e-9, (spec, face_d, lo, hi)
    return {"designation": spec, "family": family, "kind": kind, "major_diameter_mm": d,
            "pitch_diameter_mm": d2, "minor_diameter_mm": d1, "pitch_mm": p, "length_mm": float(length),
            "start_mm": [float(x) for x in start], "axis": [float(x) for x in axis], "class": cls,
            "hand": hand}


# the designations the corpus's tapped holes use, and a few that the table must refuse
assert designation("M8") == ("metric", 8.0, 1.25) and designation("M18x1.5") == ("metric", 18.0, 1.5)
_u = designation("7/8-14 UNF")
assert _u[0] == "unified" and abs(_u[1] - 22.225) < 1e-12 and abs(_u[2] - 25.4 / 14) < 1e-12
assert designation("M24x1.75") is None and designation("1/2-20 UNC") is None and designation("m8") is None
assert abs(diameters("metric", 24, 2)[0] - 22.701) < 1e-3 and abs(diameters("metric", 24, 2)[1] - 21.835) < 1e-3
# ISO 228-1 lists d2 = 19.793 and d1 = 18.631 for G1/2
assert abs(diameters("pipe", 20.955, 25.4 / 14)[0] - 19.793) < 1e-3
assert abs(diameters("pipe", 20.955, 25.4 / 14)[1] - 18.631) < 1e-3


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + REF_TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    return d


def valid(name, title, body, note, vol, area, com, lo, hi, faces, threads, ref):
    got = run_reference(ref)
    if abs(got["volume_mm3"] - vol) > 1e-9 * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']}")
    if abs(got["area_mm2"] - area) > 1e-9 * area:
        sys.exit(f"{name}: area {area} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"],
                    list(com) + list(lo) + list(hi)):
        if abs(a - b) > 1e-6:
            sys.exit(f"{name}: centre or box {com, lo, hi} vs build123d {got}")
    if got["topology"]["faces"] != faces or got["topology"]["solids"] != 1:
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area,
        "center_of_mass_mm": [float(x) for x in com], "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi], "topology": {"solids": 1, "faces": faces},
        "threads": threads,
    }
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at, note, fails=True, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": fails, "note": note}, indent=2) + "\n")
    print("wrote", name)


def cylinder(r, h):
    """Volume and area of a solid cylinder."""
    return PI * r * r * h, 2 * PI * r * h + 2 * PI * r * r


ROD = "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=12 mm\n  }\n  extrude rod from s.c distance=60 mm\n"

# --- 1. an external metric thread from the rod's end cap ------------------------------------------
v1, a1 = cylinder(12, 60)
valid(
    "thr_external_metric", "An external metric thread on a rod",
    '  param thread = "M24x2"\n' + ROD
    + '  thread rod_end on=rod.side(s.c) spec=thread length=30 mm from=rod.cap_end class="6g"\n',
    "thread is a soft keyword (spec/versioning.md): the parameter thread holds the designation and "
    "spec=thread reads it. A rod of diameter 24 and length 60 along +Z. The thread M24x2 (ISO 261 fine) starts at the end cap, "
    "(0, 0, 60), and runs 30 mm down the axis, a = (0, 0, -1). d = 24, P = 2, d2 = d - 3 sqrt(3)/8 P = "
    "22.701, d1 = d - 5 sqrt(3)/8 P = 21.835; the rod's diameter, 24, lies between d2 and d. The thread "
    "is cosmetic: the solid is the plain cylinder.",
    v1, a1, (0, 0, 30), (-12, -12, 0), (12, 12, 60), 3,
    {"rod_end": thread("M24x2", "external", 30, (0, 0, 60), (0, 0, -1), "6g", face_d=24)},
    "shape = Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- 2. an internal Unified thread in a hole, from the edge at its entry ---------------------------
v2 = 40 * 40 * 20 - PI * 8.75 ** 2 * 20
a2 = 2 * (1600 + 800 + 800) - 2 * PI * 8.75 ** 2 + 2 * PI * 8.75 * 20
valid(
    "thr_internal_unified", "An internal UNF thread in a port",
    "  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
    "  extrude block from b.r distance=20 mm\n"
    "  hole port on=block.cap_end at=(0 mm, 0 mm) d=17.5 mm end=through_all\n"
    '  thread port_t on=port.wall spec="3/4-16 UNF" length=14 mm from=edge(port.wall & block.cap_end) '
    'class="2B"\n',
    "A block 40 x 40 x 20 with a through hole of diameter 17.5. The hole's wall faces its axis, so the "
    "thread is internal. 3/4-16 UNF: d = 0.75 in = 19.05, P = 1/16 in = 1.5875, d2 = 18.019, d1 = 17.331; "
    "17.5 lies between d1 and d2. The circle where the wall meets the top gives the start (0, 0, 20); "
    "the thread runs 14 mm down, a = (0, 0, -1).",
    v2, a2, (0, 0, 10), (-20, -20, 0), (20, 20, 20), 7,
    {"port_t": thread("3/4-16 UNF", "internal", 14, (0, 0, 20), (0, 0, -1), "2B", face_d=17.5)},
    "shape = Box(40, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Cylinder(8.75, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- 3. a full-length left-hand G thread along -X -------------------------------------------------
v3, a3 = cylinder(10.3, 25)
valid(
    "thr_full_pipe", "A full-length left-hand G thread",
    "  sketch s on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=10.3 mm\n  }\n"
    "  extrude stud from s.c distance=-25 mm\n"
    '  thread g on=stud.side(s.c) spec="G1/2" length=full class="A" hand=left\n',
    "A stud of diameter 20.6 from x = -25 to 0. length=full covers the face; without from= the thread "
    "starts at the end with the lower coordinate along the axis oriented with its first nonzero "
    "component positive, +X: S = (-25, 0, 0), a = (1, 0, 0), length 25. G1/2 (ISO 228-1): d = 20.955, "
    "14 threads per inch, h = 0.640327 P, d2 = 19.793, d1 = 18.631; 20.6 lies between d2 and d.",
    v3, a3, (-12.5, 0, 0), (-25, -10.3, -10.3), (0, 10.3, 10.3), 3,
    {"g": thread("G1/2", "external", 25, (-25, 0, 0), (1, 0, 0), "A", "left", face_d=20.6)},
    "shape = Pos(-25, 0, 0) * Rot(0, 90, 0) * Cylinder(10.3, 25, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- warnings and errors --------------------------------------------------------------------------
family, d, p = designation("M24")
assert 20 < diameters(family, d, p)[0]
diag("thr_warn_diameter", "A thread larger than its rod",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
     "  extrude rod from s.c distance=60 mm\n"
     '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end\n',
     "W5009", "thread t",
     "An M24 external thread needs a diameter from d2 = 22.051 to 24; the rod is 20. The part builds.",
     fails=False)
diag("thr_err_face", "A thread on a flat face",
     ROD + '  thread t on=rod.cap_end spec="M24" length=20 mm from=rod.cap_start\n',
     "E5002", "thread t", "on= must be a cylindrical face.")
diag("thr_err_designation", "A pitch the table does not list",
     ROD + '  thread t on=rod.side(s.c) spec="M24x1.75" length=20 mm from=rod.cap_end\n',
     "E2501", "thread t", "ISO 261 gives M24 the pitches 3 (coarse), 2, 1.5 and 1; 1.75 is none of them.")
diag("thr_err_class", "An internal class on an external thread",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end class="6H"\n',
     "E5001", "thread t", "6H, with an uppercase position, is a class for internal threads.")
diag("thr_err_length", "A thread longer than its face",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=70 mm from=rod.cap_end\n',
     "E5001", "thread t", "The face is 60 mm long along its axis.")
diag("thr_err_from", "A thread that starts away from its face",
     ROD + "  sketch q on rod.cap_end {\n    circle c center=(0 mm, 0 mm) r=8 mm\n  }\n"
     "  extrude pin from q.c distance=20 mm\n"
     '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=pin.cap_end\n',
     "E5001", "thread t",
     "pin.cap_end is the plane z = 80; the rod's side runs from z = 0 to 60, so the thread would not start "
     "at an end of it.")
diag("thr_err_no_from", "A length without a start",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm\n',
     "E5001", "thread t", "from= is required unless length=full.")
diag("thr_err_hand", "A hand other than right or left",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end hand=both\n',
     "E2501", "thread t", "hand= is right or left.")
diag("thr_err_version", "thread under format 0.1",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end\n',
     "E0103", "thread t", "thread is a keyword from format 0.2.", version="0.1")
