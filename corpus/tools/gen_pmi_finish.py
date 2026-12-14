#!/usr/bin/env python3
"""Corpus cases for surface texture, treatments, flagged notes and threads as PMI (spec/pmi.md
§ Notes, § Surface texture, § Treatments, § Threads): pmi_finish_rod (ISO) and pmi_finish_block (ASME),
and one invalid case per rule.

Two hydraulic parts. The piston rod has a ground and chromed rod, an M20x1.5 thread on its stud and an
M8 tapped hole in its end; the manifold block has a honed bore, blind M10 ports and through M8 tapped
mounting holes. The rules of the sections are coded once in `check_finish`, `check_treatment` and
`check_block`, which every valid item passes and every invalid case fails with exactly its code. The
geometry behind every target, the tap drills from the thread table and the length of each thread are
checked against the independent build123d models (cylinder radii, axes and areas, planes by position);
volumes are closed-form. A configuration suppresses the ports (their items: I7001, their thread left
out) and sweeps of the length keep every name.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_pmi_finish.py
"""
import json
import math
import os
import subprocess
import sys
import tomllib

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT  # noqa: E402
import gen_pmi_gdt as G  # noqa: E402

UM = {"um": 1.0, "uin": 0.0254, "mm": 1000.0}
PROCESS = {"any", "removal", "no_removal"}
LAY = {"parallel", "perpendicular", "crossed", "multidirectional", "circular", "radial", "particulate"}
THROUGH = {"hardening", "annealing", "normalizing", "stress_relieving", "tempering"}
CASE = {"case_hardening", "carburizing", "induction_hardening", "flame_hardening", "nitriding",
        "nitrocarburizing"}
COATING = {"hard_chrome", "zinc_plating", "nickel_plating", "anodizing", "hard_anodizing", "phosphating",
           "black_oxide", "painting"}
SCALES = {"hrc", "hrb", "hra", "hv", "hbw"}
ROCKWELL = {"hrc", "hrb", "hra"}

with open(os.path.join(ROOT, "..", "spec", "tables", "threads.toml"), "rb") as fh:
    THREADS = tomllib.load(fh)


def metric(designation):
    """(d, P) of a metric designation from the table (spec/threads.md § Designations)."""
    size, _, pitch = designation.partition("x")
    row = THREADS["metric"][size]
    p = float(pitch) if pitch else row["coarse"]
    assert p == row["coarse"] or p in row["fine"], designation
    return float(size[1:]), p


def tap_radius(designation):
    d, p = metric(designation)
    return (d - p) / 2   # spec/features.md: nominal - pitch


def um(v):
    """A length 'value unit' in micrometres."""
    if v is None:
        return None
    n, u = v.split()
    return round(float(n) * UM[u], 10)


def mm(v):
    return None if v is None else round(um(v) / 1000, 10)


# --- the rules ---------------------------------------------------------------------------------------

def check_finish(f):
    """The code a finish fails with, or None (spec/pmi.md § Surface texture)."""
    if f.get("on_kind") == "connectors":
        return "E7003"
    for k in ("ra", "rz", "rmax", "allowance"):
        if isinstance(f.get(k), str) and f[k].startswith('"'):
            return "E2202"
    if f.get("process", "any") not in PROCESS or (f.get("lay") is not None and f["lay"] not in LAY):
        return "E2501"
    vals = [um(f.get(k)) for k in ("ra", "rz", "rmax")]
    if all(v is None for v in vals) or any(v is not None and v <= 0 for v in vals):
        return "E7001"
    if vals[1] is not None and vals[2] is not None and vals[2] < vals[1]:
        return "E7001"
    if f.get("method") == "":
        return "E7001"
    if f.get("allowance") is not None and (f.get("process") != "removal" or mm(f["allowance"]) <= 0):
        return "E7001"
    return None


def check_treatment(t):
    """The code a treatment fails with, or None (spec/pmi.md § Treatments)."""
    if t.get("on_kind") == "connectors":
        return "E7003"
    if "process" not in t:
        return "E7001"
    if t["process"] not in THROUGH | CASE | COATING or (t.get("scale") is not None and t["scale"] not in SCALES):
        return "E2501"
    if t.get("depth") is not None and (t["process"] not in CASE or mm(t["depth"]) <= 0):
        return "E7001"
    if t.get("thickness") is not None and (t["process"] not in COATING or mm(t["thickness"]) <= 0):
        return "E7001"
    h = t.get("hardness")
    if (h is None) != (t.get("scale") is None):
        return "E7001"
    if h is not None:
        if len(h) not in (1, 2) or any(x <= 0 for x in h) or (len(h) == 2 and h[1] < h[0]):
            return "E7001"
        if t["scale"] in ROCKWELL and max(h) > 100:
            return "E7001"
    if t.get("text") == "":
        return "E7001"
    return None


def check_note(n):
    flag = n.get("flag")
    if flag is not None and (not isinstance(flag, int) or not 1 <= flag <= 99):
        return "E7001"
    return None


def check_block(items, faces_of):
    """Codes across items: (index, code) of the first failure, or None. `faces_of` maps an item to the
    set of faces it names (None for the part default)."""
    defaults, seen, flags = 0, set(), set()
    for i, it in enumerate(items):
        if it["kind"] == "finish":
            fs = faces_of(it)
            if fs is None:
                defaults += 1
                if defaults > 1:
                    return i, "E7021"
            else:
                if seen & fs:
                    return i, "E7021"
                seen |= fs
        if it["kind"] == "note" and it.get("flag") is not None:
            if it["flag"] in flags:
                return i, "E7022"
            flags.add(it["flag"])
    return None


# --- source and results ------------------------------------------------------------------------------

def render(it):
    """The item's line in canonical order (spec/pmi.md § Canonical form)."""
    k = it["kind"]
    out = [k, it["name"]]

    def arg(key, val):
        if val is not None:
            out.append(f"{key}={val}")
    if k == "note":
        arg("text", f'"{it["text"]}"')
        arg("on", it.get("on"))
        arg("flag", it.get("flag"))
    elif k == "finish":
        for key in ("on", "ra", "rz", "rmax", "process", "lay"):
            arg(key, it.get(key))
        arg("method", None if it.get("method") is None else f'"{it["method"]}"')
        arg("allowance", it.get("allowance"))
    else:
        arg("on", it.get("on"))
        arg("process", it.get("process"))
        h = it.get("hardness")
        arg("hardness", None if h is None else "[" + ", ".join(f"{x:g}" for x in h) + "]")
        for key in ("scale", "depth", "thickness"):
            arg(key, it.get(key))
        arg("text", None if it.get("text") is None else f'"{it["text"]}"')
    return " ".join(out)


def result(it, on):
    k = it["kind"]
    r = {"name": it["name"], "kind": k}
    if k == "note":
        r |= {"text": it["text"], "flag": it.get("flag")}
    elif k == "finish":
        r |= {"ra_um": um(it.get("ra")), "rz_um": um(it.get("rz")), "rmax_um": um(it.get("rmax")),
              "process": it.get("process", "any"), "lay": it.get("lay"), "method": it.get("method"),
              "allowance_mm": mm(it.get("allowance"))}
    else:
        h = it.get("hardness")
        r |= {"process": it["process"], "hardness_min": None if h is None else float(h[0]),
              "hardness_max": None if h is None or len(h) == 1 else float(h[1]), "scale": it.get("scale"),
              "depth_mm": mm(it.get("depth")), "thickness_mm": mm(it.get("thickness")), "text": it.get("text")}
    r["on"] = on
    return r


GEOMETRY = (
    "faces = []\n"
    "for f in shape.faces():\n"
    "    c = f.center(CenterOf.MASS)\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        n = f.normal_at(c)\n"
    "        faces.append({'type': 'plane', 'center': [c.X, c.Y, c.Z], 'normal': [n.X, n.Y, n.Z], 'area': f.area})\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        ax = f.axis_of_rotation\n"
    "        faces.append({'type': 'cylinder', 'radius': f.radius, 'center': [c.X, c.Y, c.Z], 'area': f.area,\n"
    "                      'axis': [ax.position.X, ax.position.Y, ax.position.Z,\n"
    "                               ax.direction.X, ax.direction.Y, ax.direction.Z]})\n"
)


def run(ref):
    code = REF_HEAD + ref + "\n" + GEOMETRY + REF_TAIL.replace("print(json.dumps({", "print(json.dumps({'faces': faces, ")
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1]), REF_HEAD + ref + "\n" + REF_TAIL


def wall(faces, x, y, r):
    """The one cylinder of radius r on the axis through (x, y), parallel to Z; its length from its area."""
    out = [f for f in G.cylinders(faces, x, y, r)
           if abs(f["axis"][3]) < 1e-9 and abs(f["axis"][4]) < 1e-9]
    assert len(out) == 1, (x, y, r, out)
    return out[0], out[0]["area"] / (2 * PI * r)


def side(faces, axis, value, sign):
    out = G.planes(faces, axis, value, sign)
    assert len(out) == 1, (axis, value, sign, out)
    return out[0]


def build(items, targets):
    """Check every item and return their results; `targets[name]` is (on, face set)."""
    for it in items:
        rule = {"finish": check_finish, "treatment": check_treatment, "note": check_note}[it["kind"]]
        assert rule(it) is None, (it, rule(it))
    assert check_block(items, lambda it: targets[it["name"]][1]) is None
    return [result(it, targets[it["name"]][0]) for it in items]


def block(standard, items):
    return f"  pmi standard={standard} {{\n" + "".join(f"    {render(i)}\n" for i in items) + "  }\n"


# --- the piston rod (ISO) ----------------------------------------------------------------------------

R_ROD, R_STUD, STUD = 12.5, 10.0, 30.0
ROD = (
    "  param l = 200 mm range(150 mm, 250 mm)\n\n"
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=12.5 mm\n  }\n"
    "  extrude rod from s.c distance=l\n"
    "  sketch t on rod.cap_end {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
    "  extrude stud from t.c distance=30 mm\n"
    "  thread rod_end on=stud.side(t.c) spec=\"M20x1.5\" length=25 mm from=stud.cap_end class=\"6g\"\n"
    "  hole tap on=rod.cap_start at=(0 mm, 0 mm) thread=\"M8\" depth=20 mm thread_depth=16 mm\n"
)
ROD_ITEMS = [
    {"kind": "finish", "name": "base", "ra": "3.2 um", "process": "removal"},
    {"kind": "finish", "name": "rod_f", "on": "rod.side(s.c)", "ra": "0.2 um", "rz": "1.6 um", "rmax": "2.5 um",
     "process": "removal", "lay": "parallel", "method": "ground"},
    {"kind": "finish", "name": "ends", "on": "[rod.cap_start, stud.cap_end]", "ra": "1.6 um", "process": "removal",
     "lay": "circular", "method": "faced"},
    {"kind": "finish", "name": "tap_f", "on": "tap", "ra": "6.3 um"},
    {"kind": "treatment", "name": "hard", "on": "rod.side(s.c)", "process": "induction_hardening",
     "hardness": [55, 60], "scale": "hrc", "depth": "1.5 mm"},
    {"kind": "treatment", "name": "chrome", "on": "rod.side(s.c)", "process": "hard_chrome", "hardness": [850],
     "scale": "hv", "thickness": "25 um", "text": "ISO 6158"},
    {"kind": "treatment", "name": "relief", "process": "stress_relieving", "text": "2 h at 600 degC"},
    {"kind": "note", "name": "burrs", "text": "Remove all burrs and sharp edges", "flag": 1},
    {"kind": "note", "name": "polish", "text": "Polish after plating", "on": "rod.side(s.c)", "flag": 2},
    {"kind": "note", "name": "mark", "text": "Mark the part number here", "on": "rod.cap_start"},
]


def rod_ref(l):
    r = tap_radius("M8")
    return ("shape = Cylinder(12.5, %r, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "shape = shape + Pos(0, 0, %r) * Cylinder(10, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "shape = shape - Cylinder(%r, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n") % (l, l, r)


def rod_volume(l):
    return PI * (R_ROD ** 2 * l + R_STUD ** 2 * STUD - tap_radius("M8") ** 2 * 20)


def rod_pmi(l, faces):
    rod, rod_len = wall(faces, 0, 0, R_ROD)
    stud, stud_len = wall(faces, 0, 0, R_STUD)
    tap, tap_len = wall(faces, 0, 0, tap_radius("M8"))
    assert abs(rod_len - l) < 1e-6 and abs(stud_len - STUD) < 1e-6 and abs(tap_len - 20) < 1e-6
    assert abs(tap["center"][2] - 10) < 1e-6   # drilled from the start face
    side(faces, 2, 0.0, -1)                   # rod.cap_start
    side(faces, 2, l + STUD, +1)              # stud.cap_end
    d, p = metric("M20x1.5")                  # the stud lies between d2 and d (spec/threads.md)
    assert d - 3 * math.sqrt(3) / 8 * p - 1e-9 <= 2 * R_STUD <= d + 1e-9
    assert 25 <= stud_len
    rod_s, ends = {"rod.side(s.c)"}, {"rod.cap_start", "stud.cap_end"}
    targets = {
        "base": ({"part": True}, None),
        "rod_f": ({"faces": ["rod.side(s.c)"]}, rod_s),
        "ends": ({"faces": ["rod.cap_start", "stud.cap_end"]}, ends),
        "tap_f": ({"features": [["tap.wall"]]}, {"tap.wall"}),
        "hard": ({"faces": ["rod.side(s.c)"]}, rod_s),
        "chrome": ({"faces": ["rod.side(s.c)"]}, rod_s),
        "relief": ({"part": True}, None),
        "burrs": ({"part": True}, None),
        "polish": ({"faces": ["rod.side(s.c)"]}, rod_s),
        "mark": ({"faces": ["rod.cap_start"]}, {"rod.cap_start"}),
    }
    threads = [
        {"name": "rod_end", "on": {"faces": ["stud.side(t.c)"]}, "designation": "M20x1.5", "kind": "external",
         "class": "6g", "length_mm": 25.0},
        {"name": "tap", "on": {"features": [["tap.wall"]]}, "designation": "M8", "kind": "internal",
         "class": None, "length_mm": 16.0},
    ]
    return {"standard": "iso_1101_2017", "general": None, "datums": {}, "threads": threads,
            "items": build(ROD_ITEMS, targets)}


def pmi_finish_rod():
    name = "pmi_finish_rod"
    sweeps = []
    for l in (150.0, 250.0):
        got, _ = run(rod_ref(l))
        assert abs(got["volume_mm3"] - rod_volume(l)) < 1e-6 * rod_volume(l)
        sweeps.append({"set": {"l": f"{l:g} mm"}, "volume_mm3": rod_volume(l), "pmi": rod_pmi(l, got["faces"])})
    got, code = run(rod_ref(200.0))
    v = rod_volume(200.0)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    expected = {
        "note": "A piston rod in ISO. A part default finish with exceptions: the rod ground (Ra, Rz and Rmax, "
                "lay and method), both ends faced, the tapped hole as a feature of size. The rod induction "
                "hardened (a hardness range in HRC and a case depth) and hard chromed (a minimum in HV and a "
                "thickness); the part stress relieved. Flagged notes 1 and 2 and a plain note. The threads: "
                "the stud's M20x1.5 6g, 25 mm, and the M8 tapped hole, 16 mm of thread in 20 (tap drill 6.75). "
                "The sweep of the length keeps every name.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [-R_ROD, -R_ROD, 0],
        "bbox_max_mm": [R_ROD, R_ROD, 200.0 + STUD],
        "topology": {"solids": 1},
        "pmi": rod_pmi(200.0, got["faces"]),
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    G.bundle(name, G.source(name, "Finish, treatments and threads of a piston rod",
                            ROD + "\n" + block("iso_1101_2017", ROD_ITEMS)), expected, code)


# --- the manifold block (ASME) -----------------------------------------------------------------------

W, H, R_BORE = 60.0, 40.0, 10.0
BLOCK = (
    "  param l = 80 mm range(70 mm, 100 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=l h=60 mm\n  }\n"
    "  extrude block from s.r distance=40 mm\n"
    "  hole bore on=block.cap_end at=(l / 2, 30 mm) d=20 mm end=through_all\n"
    "  hole ports on=block.cap_end at=[(12 mm, 12 mm), (l - 12 mm, 12 mm)] thread=\"M10\" depth=20 mm "
    "thread_depth=15 mm\n"
    "  hole mounts on=block.cap_end at=[(12 mm, 48 mm), (l - 12 mm, 48 mm)] thread=\"M8\" end=through_all\n"
)
CONFIG = "\n  config bare { suppress ports }\n"
BLOCK_ITEMS = [
    {"kind": "finish", "name": "base", "ra": "125 uin", "process": "removal"},
    {"kind": "finish", "name": "bore_f", "on": "bore", "ra": "16 uin", "rz": "125 uin", "process": "removal",
     "lay": "crossed", "method": "honed", "allowance": "0.05 mm"},
    {"kind": "finish", "name": "seal", "on": "block.cap_end", "ra": "32 uin", "process": "removal",
     "lay": "multidirectional", "method": "lapped"},
    {"kind": "finish", "name": "raw", "on": "[block.side(s.r.left), block.side(s.r.right)]", "ra": "250 uin",
     "process": "no_removal"},
    {"kind": "finish", "name": "port_f", "on": "ports", "ra": "63 uin"},
    {"kind": "treatment", "name": "zinc", "process": "zinc_plating", "thickness": "8 um",
     "text": "Fe/Zn 8 per ISO 2081"},
    {"kind": "note", "name": "chips", "text": "Ports free of chips", "on": "ports", "flag": 1},
    {"kind": "note", "name": "test", "text": "Pressure test at 350 bar", "flag": 2},
]


def ports(l):
    return [(12.0, 12.0), (l - 12.0, 12.0)]


def mounts(l):
    return [(12.0, 48.0), (l - 12.0, 48.0)]


def block_ref(l, with_ports=True):
    r10, r8 = tap_radius("M10"), tap_radius("M8")
    out = ("shape = Box(%r, 60, 40, align=(Align.MIN, Align.MIN, Align.MIN))\n"
           "shape = shape - Pos(%r, 30, 0) * Cylinder(10, 40, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
           % (l, l / 2))
    if with_ports:
        for x, y in ports(l):
            out += ("shape = shape - Pos(%r, %r, 20) * Cylinder(%r, 20, align=(Align.CENTER, Align.CENTER, "
                    "Align.MIN))\n") % (x, y, r10)
    for x, y in mounts(l):
        out += ("shape = shape - Pos(%r, %r, 0) * Cylinder(%r, 40, align=(Align.CENTER, Align.CENTER, "
                "Align.MIN))\n") % (x, y, r8)
    return out


def block_volume(l, with_ports=True):
    r10, r8 = tap_radius("M10"), tap_radius("M8")
    return l * W * H - PI * R_BORE ** 2 * H - (2 * PI * r10 ** 2 * 20 if with_ports else 0) - 2 * PI * r8 ** 2 * H


PORTS_ON = {"features": [["ports.p1.wall"], ["ports.p2.wall"]]}
MOUNTS_ON = {"features": [["mounts.p1.wall"], ["mounts.p2.wall"]]}


def block_pmi(l, faces, with_ports=True):
    _, bore_len = wall(faces, l / 2, 30, R_BORE)
    assert abs(bore_len - H) < 1e-6
    if with_ports:
        for x, y in ports(l):
            _, n = wall(faces, x, y, tap_radius("M10"))
            assert abs(n - 20) < 1e-6
    for x, y in mounts(l):
        _, n = wall(faces, x, y, tap_radius("M8"))
        assert abs(n - H) < 1e-6   # the length of a through tapped hole's thread
    side(faces, 2, H, +1)
    side(faces, 0, 0.0, -1)        # left
    side(faces, 0, l, +1)          # right
    sides = ["block.side(s.r.left)", "block.side(s.r.right)"]
    targets = {
        "base": ({"part": True}, None),
        "bore_f": ({"features": [["bore.wall"]]}, {"bore.wall"}),
        "seal": ({"faces": ["block.cap_end"]}, {"block.cap_end"}),
        "raw": ({"faces": sides}, set(sides)),
        "port_f": (PORTS_ON, {"ports.p1.wall", "ports.p2.wall"}),
        "zinc": ({"part": True}, None),
        "chips": (PORTS_ON, {"ports.p1.wall", "ports.p2.wall"}),
        "test": ({"part": True}, None),
    }
    items = [i for i in BLOCK_ITEMS if with_ports or i.get("on") != "ports"]
    threads = [
        {"name": "ports", "on": PORTS_ON, "designation": "M10", "kind": "internal", "class": None,
         "length_mm": 15.0},
        {"name": "mounts", "on": MOUNTS_ON, "designation": "M8", "kind": "internal", "class": None,
         "length_mm": H},
    ]
    return {"standard": "asme_y14_5_2018", "general": None, "datums": {},
            "threads": threads if with_ports else threads[1:], "items": build(items, targets)}


def pmi_finish_block():
    name = "pmi_finish_block"
    sweeps = []
    for l in (70.0, 100.0):
        got, _ = run(block_ref(l))
        assert abs(got["volume_mm3"] - block_volume(l)) < 1e-6 * block_volume(l)
        sweeps.append({"set": {"l": f"{l:g} mm"}, "volume_mm3": block_volume(l), "pmi": block_pmi(l, got["faces"])})
    got, _ = run(block_ref(80.0, with_ports=False))
    bare_v = block_volume(80.0, with_ports=False)
    assert abs(got["volume_mm3"] - bare_v) < 1e-6 * bare_v
    bare = block_pmi(80.0, got["faces"], with_ports=False)
    got, code = run(block_ref(80.0))
    v = block_volume(80.0)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    expected = {
        "note": "A manifold block in ASME, roughness in microinches (reported in micrometres). A part default "
                "finish with exceptions: the bore honed with a machining allowance, the top lapped, two sides "
                "left as cast (removal prohibited), the ports as features of size; zinc plating on the whole "
                "part; flagged notes. The threads: the blind M10 ports (15 mm of thread, tap drill 8.5) and "
                "the through M8 mounting holes (the 40 mm of the wall). The configuration suppresses the "
                "ports: their finish and note are I7001 and their thread is left out.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [80.0, W, H],
        "topology": {"solids": 1},
        "pmi": block_pmi(80.0, got["faces"]),
        "configs": {"bare": {"volume_mm3": bare_v, "pmi": bare, "info": ["I7001", "I7001"]}},
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    G.bundle(name, G.source(name, "Finish, treatments and threads of a manifold block",
                            BLOCK + CONFIG + "\n" + block("asme_y14_5_2018", BLOCK_ITEMS)),
             expected, code)


# --- invalid cases -----------------------------------------------------------------------------------

INVALID_BODY = BLOCK + "  connector seat origin=block.cap_start z=-Z\n"


def invalid(name, title, items, bad, code, note_text, line=None):
    """`items` in the block; `bad` the index of the item the code is reported at. `line` replaces the
    rendered line of that item (for text that `render` cannot write)."""
    lines = [render(i) for i in items]
    if line is not None:
        lines[bad] = line
    text = G.source(name, title, INVALID_BODY + "\n  pmi standard=asme_y14_5_2018 {\n"
                    + "".join(f"    {t}\n" for t in lines) + "  }\n")
    found = [i + 1 for i, t in enumerate(text.split("\n")) if t.strip() == lines[bad]]
    assert len(found) == 1, (name, found)
    G.bundle(name, text, {"codes": [code], "lines": found, "fails": True, "note": note_text})


def fin(**kw):
    return {"kind": "finish", "name": "f", **kw}


def trt(**kw):
    return {"kind": "treatment", "name": "t", **kw}


def one(name, title, it, code, note_text, line=None):
    rule = {"finish": check_finish, "treatment": check_treatment, "note": check_note}[it["kind"]]
    assert rule(it) == code, (name, rule(it), code)
    invalid(name, title, [it], 0, code, note_text, line)


def pair(name, title, items, code, note_text):
    faces = {"block.cap_end": {"block.cap_end"}, "[block.cap_end]": {"block.cap_end"}, "bore": {"bore.wall"},
             "bore.wall": {"bore.wall"}, None: None}
    assert check_block(items, lambda it: faces[it.get("on")]) == (len(items) - 1, code), name
    invalid(name, title, items, len(items) - 1, code, note_text)


def invalid_cases():
    top = "block.cap_end"
    one("pmi_err_finish_none", "A finish without a value", fin(on=top, process="removal"), "E7001",
        "A finish needs at least one of ra=, rz= and rmax=: E7001.")
    one("pmi_err_finish_zero", "A roughness of zero", fin(on=top, ra="0 um"), "E7001",
        "Roughness values are greater than 0: E7001.")
    one("pmi_err_finish_rmax", "Rmax below Rz", fin(on=top, rz="6.3 um", rmax="3.2 um"), "E7001",
        "rmax= is not less than rz=: E7001.")
    one("pmi_err_finish_allowance", "An allowance where removal is prohibited",
        fin(on=top, ra="6.3 um", process="no_removal", allowance="0.5 mm"), "E7001",
        "allowance= goes only with process=removal: E7001.")
    one("pmi_err_finish_allowance_any", "An allowance without a process",
        fin(on=top, ra="6.3 um", allowance="0.5 mm"), "E7001",
        "allowance= goes only with process=removal, and the default is any: E7001.")
    one("pmi_err_finish_method", "An empty method", fin(on=top, ra="1.6 um", method=""), "E7001",
        "method= is a string, not empty: E7001.")
    one("pmi_err_finish_process", "An unknown process symbol", fin(on=top, ra="1.6 um", process="polished"),
        "E2501", "process= is any, removal or no_removal: E2501.")
    one("pmi_err_finish_lay", "An unknown lay", fin(on=top, ra="1.6 um", lay="spiral"), "E2501",
        "The lay is one of the seven symbols: E2501.")
    one("pmi_err_finish_text", "Text as a roughness", fin(on=top, ra='"0.8"'), "E2202",
        "ra= is a length: E2202.")
    one("pmi_err_finish_connector", "A finish on a connector", fin(on="seat", on_kind="connectors", ra="1.6 um"),
        "E7003", "A finish attaches to faces or features of size, not to frames: E7003.")
    pair("pmi_err_finish_defaults", "Two part defaults",
         [fin(ra="3.2 um"), {"kind": "finish", "name": "g", "ra": "6.3 um"}], "E7021",
         "A block has at most one finish without on=: E7021 at the second.")
    pair("pmi_err_finish_overlap", "A face with two finishes",
         [fin(on=top, ra="0.8 um"), {"kind": "finish", "name": "g", "on": "[block.cap_end]", "ra": "1.6 um"}],
         "E7021", "The same face named by two finishes: E7021 at the second.")
    pair("pmi_err_finish_overlap_hole", "A hole's wall with two finishes",
         [fin(on="bore", ra="0.4 um"), {"kind": "finish", "name": "g", "on": "bore.wall", "ra": "0.8 um"}],
         "E7021", "A feature of size and its wall named as a face are the same face: E7021 at the second.")
    one("pmi_err_treatment_none", "A treatment without a process", trt(on=top, text="Hardened"), "E7001",
        "process= is required: E7001.")
    one("pmi_err_treatment_process", "An unknown process", trt(process="boriding"), "E2501",
        "A process that is not in the list: E2501.")
    one("pmi_err_treatment_depth", "A case depth on a coating", trt(process="hard_chrome", depth="1 mm"), "E7001",
        "depth= goes only with a case process: E7001.")
    one("pmi_err_treatment_thickness", "A thickness on a case process",
        trt(process="nitriding", thickness="10 um"), "E7001", "thickness= goes only with a coating: E7001.")
    one("pmi_err_treatment_through", "A case depth on through hardening", trt(process="hardening", depth="2 mm"),
        "E7001", "A through process takes neither depth= nor thickness=: E7001.")
    one("pmi_err_treatment_scale", "A hardness without a scale", trt(process="hardening", hardness=[50, 55]),
        "E7001", "hardness= requires scale=: E7001.")
    one("pmi_err_treatment_no_hardness", "A scale without a hardness", trt(process="hardening", scale="hrc"),
        "E7001", "scale= requires hardness=: E7001.")
    one("pmi_err_treatment_order", "A hardness range the wrong way round",
        trt(process="hardening", hardness=[60, 55], scale="hrc"), "E7001",
        "The second number is not less than the first: E7001.")
    one("pmi_err_treatment_three", "Three hardness values",
        trt(process="hardening", hardness=[50, 55, 60], scale="hrc"), "E7001",
        "hardness= holds one or two numbers: E7001.")
    one("pmi_err_treatment_rockwell", "A Rockwell value above 100",
        trt(process="hardening", hardness=[120], scale="hrc"), "E7001",
        "Rockwell values are at most 100: E7001.")
    one("pmi_err_treatment_unknown_scale", "An unknown scale",
        trt(process="hardening", hardness=[80], scale="shore"), "E2501", "A scale that is not in the list: E2501.")
    one("pmi_err_treatment_connector", "A treatment on a connector",
        trt(on="seat", on_kind="connectors", process="zinc_plating"), "E7003",
        "A treatment attaches to faces or features of size, not to frames: E7003.")
    one("pmi_err_note_flag_zero", "A flag number of 0",
        {"kind": "note", "name": "n", "text": "Deburr", "flag": 0}, "E7001", "A flag is 1 to 99: E7001.")
    one("pmi_err_note_flag_large", "A flag number of 100",
        {"kind": "note", "name": "n", "text": "Deburr", "flag": 100}, "E7001", "A flag is 1 to 99: E7001.")
    one("pmi_err_note_flag_fraction", "A fractional flag number",
        {"kind": "note", "name": "n", "text": "Deburr", "flag": 1.5}, "E7001", "A flag is an integer: E7001.")
    pair("pmi_err_note_flag_twice", "Two notes with one flag",
         [{"kind": "note", "name": "n", "text": "Deburr", "flag": 1},
          {"kind": "note", "name": "m", "text": "Clean", "flag": 1}], "E7022",
         "Two notes with the same flag number: E7022 at the second.")


if __name__ == "__main__":
    pmi_finish_rod()
    pmi_finish_block()
    invalid_cases()
