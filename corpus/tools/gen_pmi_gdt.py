#!/usr/bin/env python3
"""Corpus cases for feature control frames (spec/pmi.md § Feature control frames): pmi_gdt_plate (ASME),
pmi_gdt_shaft and pmi_gdt_symmetry (ISO), and one invalid case per rule.

The rules of the section (the table of characteristic against feature, datum use, modifiers, the
standard-specific rules, composite frames and orientation in the model) are coded once in `verdict`,
which every valid frame must pass and every invalid case must fail with exactly its code. The datums,
the frames and the orientation angles are computed from the independent build123d models: planes and
their outward normals, cylinder axes, found by position; the frames by the rules of § Datum reference
frames (shared with gen_pmi_datums.py) and checked against values worked out by hand.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_pmi_gdt.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402
import gen_pmi_datums as D  # noqa: E402

FORM = {"straightness", "flatness", "circularity", "cylindricity"}
ORIENTATION = {"parallelism", "perpendicularity", "angularity"}
LOCATION = {"position", "concentricity", "symmetry"}
PROFILE = {"profile_line", "profile_surface"}
RUNOUT = {"circular_runout", "total_runout"}

# characteristic -> feature -> what it controls (spec/pmi.md § The toleranced feature)
TABLE = {
    "straightness": {"plane": "surface", "cylinder": "surface"},
    "flatness": {"plane": "surface", "width": "center_plane"},
    "circularity": {"cylinder": "surface"},
    "cylindricity": {"cylinder": "surface"},
    "position": {"cylinder": "axis", "width": "center_plane", "pattern": "axis"},
    "concentricity": {"cylinder": "axis"},
    "symmetry": {"width": "center_plane"},
    "circular_runout": {"plane": "surface", "cylinder": "surface"},
    "total_runout": {"plane": "surface", "cylinder": "surface"},
}
for c in ORIENTATION:
    TABLE[c] = {"plane": "surface", "cylinder": "axis", "width": "center_plane", "pattern": "axis"}
for c in PROFILE:
    TABLE[c] = {"plane": "surface", "cylinder": "surface", "width": "surface", "surface": "surface"}
SIZE_TYPES = {"axis", "center_plane", "pattern"}


def applies(char, feature, flags):
    a = TABLE[char].get(feature)
    if char == "straightness" and feature == "cylinder" and "dia" in flags:
        a = "axis"
    return a


def orientation_angle(f_dir, f_is_line, d_dir, d_is_line):
    c = min(1.0, abs(D.dot(f_dir, d_dir)))
    a = math.degrees(math.acos(c))
    return a if f_is_line == d_is_line else 90.0 - a


def verdict(g, standard, datums):
    """The code spec/pmi.md gives for a frame, or None. `g` holds what the source states and what its
    targets resolve to; `datums` the established datums by label."""
    char, feature, flags = g["char"], g["feature"], g["flags"]
    if feature == "connector":
        return "E7003"
    if g["tol"] <= 0 or {"mmc", "lmc"} <= flags:
        return "E7001"
    if g.get("unequal") is not None and not 0 <= g["unequal"] <= g["tol"]:
        return "E7001"
    if (char in ("concentricity", "symmetry") and standard == "asme") or \
            ("statistical" in flags and standard == "iso"):
        return "E7018"
    a = applies(char, feature, flags)
    if a is None:
        return "E7015"
    refs = g["datums"]
    for labels, _ in refs + [r for _, seg in g["composite"] for r in seg]:
        for lab in labels:
            if lab not in datums:
                return "E7013"
    if len(refs) > 3 or len({lab for ls, _ in refs for lab in ls}) < sum(len(ls) for ls, _ in refs):
        return "E7014"
    for labels, _ in refs:
        if len(labels) == 2:
            a1, a2 = datums[labels[0]], datums[labels[1]]
            if a1["type"] != a2["type"] or not same_place(a1, a2):
                return "E7016"
    if (char in FORM and refs) or ((char in ORIENTATION | LOCATION | RUNOUT) and not refs):
        return "E7016"
    if char in RUNOUT and datums[refs[0][0][0]]["type"] != "axis":
        return "E7016"
    if any(datums[lab].get("feature") == g["on"] for ls, _ in refs for lab in ls):
        return "E7016"
    if "dia" in flags and a != "axis":
        return "E7017"
    if flags & {"mmc", "lmc"} and (a not in ("axis", "center_plane")
                                   or char in {"concentricity", "symmetry"} | RUNOUT):
        return "E7017"
    if g.get("projected") is not None and not (char in ORIENTATION | {"position"}
                                               and feature in ("cylinder", "pattern")):
        return "E7017"
    if g.get("unequal") is not None and char not in PROFILE:
        return "E7017"
    if "tangent_plane" in flags and not (char in ORIENTATION and feature == "plane"):
        return "E7017"
    for labels, mod in refs + [r for _, seg in g["composite"] for r in seg]:
        if mod and any(datums[lab]["type"] not in SIZE_TYPES for lab in labels):
            return "E7017"
    if g["composite"]:
        if char not in PROFILE | {"position"}:
            return "E7019"
        above_tol, above = g["tol"], refs
        for tol, seg in g["composite"]:
            if not tol < above_tol or seg != above[:len(seg)] or (not seg and char != "position"):
                return "E7019"
            above_tol, above = tol, seg
    try:
        frame_of(refs, datums)
    except D.NotAFrame:
        return "E7014"
    if char in ORIENTATION:
        ang = g["angle"]
        want = {"parallelism": 0.0, "perpendicularity": 90.0}.get(char)
        if want is not None and abs(ang - want) > 1e-6:
            return "E7020"
        if want is None and not 1e-6 < ang < 90 - 1e-6:
            return "E7020"
    return None


def same_place(a, b):
    """Two axes on one line, or two planes in one plane."""
    if abs(abs(D.dot(a["direction"], b["direction"])) - 1) > 1e-9:
        return False
    if a["type"] == "axis":
        return D.norm(D.sub(a["point_mm"], b["point_mm"])) < 1e-9
    return abs(D.dot(D.sub(a["point_mm"], b["point_mm"]), a["direction"])) < 1e-9


def frame_of(refs, datums):
    if not refs:
        return None
    return D.frame([datums[labels[0]] for labels, _ in refs])


def label(labels):
    return "-".join(lab.upper() for lab in labels)


def result(name, on, g, datums):
    refs = g["datums"]
    a = applies(g["char"], g["feature"], g["flags"])
    material = "mmc" if "mmc" in g["flags"] else "lmc" if "lmc" in g["flags"] else None
    return {
        "name": name, "kind": "gdt", "on": on, "characteristic": g["char"], "feature": g["feature"],
        "count": g.get("count", 1), "applies_to": a, "tolerance_mm": g["tol"],
        "zone": "diameter" if "dia" in g["flags"] else "width", "material": material,
        "datums": [{"label": label(ls), "modifier": m} for ls, m in refs],
        "frame": frame_of(refs, datums),
        "angle_deg": g["angle"] if g["char"] in ORIENTATION else None,
        "composite": [{"tolerance_mm": t, "datums": [{"label": label(ls), "modifier": m} for ls, m in seg]}
                      for t, seg in g["composite"]],
        "projected_mm": g.get("projected"), "unequal_mm": g.get("unequal"),
        "free_state": "free_state" in g["flags"], "tangent_plane": "tangent_plane" in g["flags"],
        "statistical": "statistical" in g["flags"],
    }


def gdt(char, tol, feature, on_key, flags=(), datums=(), composite=(), count=1, angle=None, projected=None,
        unequal=None):
    """What a frame states and resolves to. `datums` is a list of (labels, modifier)."""
    return {"char": char, "tol": tol, "feature": feature, "on": on_key, "flags": set(flags),
            "datums": [(tuple(ls), m) for ls, m in datums],
            "composite": [(t, [(tuple(ls), m) for ls, m in seg]) for t, seg in composite], "count": count,
            "angle": angle, "projected": projected, "unequal": unequal}


# --- the independent geometry ------------------------------------------------------------------------

def run(ref):
    code = (REF_HEAD + ref + "\nPROBES = []\n" + D.GEOMETRY_CODE
            + REF_TAIL.replace("print(json.dumps({", "print(json.dumps({'faces': faces, "))
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1]), REF_HEAD + ref + "\n" + REF_TAIL


def planes(faces, axis, value, sign):
    return D.planes_at(faces, axis, value, sign)


def cylinders(faces, x, y, r=None):
    out = [f for f in faces if f["type"] == "cylinder" and abs(f["axis"][0] - x) < 1e-6
           and abs(f["axis"][1] - y) < 1e-6 and (r is None or abs(f["radius"] - r) < 1e-9)]
    assert out, (x, y, r)
    return out


def source(name, title, body):
    return f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'


def bundle(name, text, expected, reference=None):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, reference), indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), reference)
    print("wrote", name)


# --- the plate (ASME) --------------------------------------------------------------------------------

CH = 3.0
CH_FACE = "ch.face(base.cap_start & base.side(s.r.right))"
PLATE = D.BODY.replace(
    "  connector seat", "  chamfer ch edges=[edge(base.cap_start & base.side(s.r.right))] d=3 mm\n  connector seat")
SLOT = "[slot.side(g.c.left), slot.side(g.c.right)]"
SLOT_ON = {"faces": ["slot.side(g.c.left)", "slot.side(g.c.right)"]}
BOLTS_ON = {"features": [[f"bolts.p{i}.wall"] for i in range(1, 5)]}


def plate_ref(l, w):
    return D.ref(l, w) + (f"shape = shape - Pos({l}, {D.W / 2}, 0) * Rot(0, 45, 0) * "
                          f"Box({CH * math.sqrt(2)}, {D.W + 2}, {CH * math.sqrt(2)})\n")


def plate_volume(l, w):
    return D.volume(l, w) - CH * CH / 2 * D.W


def plate_geometry(l, w, faces):
    """The datums and the directions of the toleranced faces, from the model."""
    a = planes(faces, 2, 0.0, -1)
    x0 = l / 2 - w / 2
    c1, c2 = planes(faces, 0, x0, +1), planes(faces, 0, x0 + w, -1)
    e1, e2 = planes(faces, 0, 0.0, -1), planes(faces, 0, l, +1)
    pin = cylinders(faces, D.PIN[0], D.PIN[1], D.PIN[2] / 2)[0]
    bolt_axes = [cylinders(faces, x, y, D.R_BOLT)[0]["axis"] for x, y in D.bolts(l)]
    top = planes(faces, 2, D.T, +1)
    bevel = [f for f in faces if f["type"] == "plane" and abs(f["normal"][0] + f["normal"][2]) < 1e-9
             and f["normal"][0] > 0.5]
    assert len(a) == len(c1) == len(c2) == len(e1) == len(e2) == len(bevel) == 1 and len(top) == 2
    ds = {
        "a": D.plane_datum(a[0]["center"], outward=a[0]["normal"]) | {"feature": "base.cap_start"},
        "b": D.axis_datum(pin["axis"][:3], pin["axis"][3:]) | {"feature": "pin"},
        "c": D.plane_datum(D.mul(D.add(c1[0]["center"], c2[0]["center"]), 0.5), normal=c1[0]["normal"])
        | {"feature": SLOT},
        "e": D.plane_datum(D.mul(D.add(e1[0]["center"], e2[0]["center"]), 0.5), normal=e1[0]["normal"])
        | {"feature": "[base.side(s.r.left), base.side(s.r.right)]"},
    }
    dirs = {"top": top[0]["normal"], "left": e1[0]["normal"], "bevel": bevel[0]["normal"],
            "pin": pin["axis"][3:], "slot": c1[0]["normal"], "bolts": bolt_axes[0][3:]}
    for ax in bolt_axes:
        assert abs(abs(D.dot(ax[3:], [0, 0, 1])) - 1) < 1e-12
    return ds, dirs


def public(ds):
    return {k.upper(): {x: v for x, v in d.items() if x != "feature"} for k, d in ds.items()}


def angle_to(dirs, key, is_line, ds, label_):
    d = ds[label_]
    return orientation_angle(dirs[key], is_line, d["direction"], d["type"] == "axis")


def plate_items(ds, dirs):
    A, B, C = (("a",), None), (("b",), None), (("c",), None)
    ang = {k: angle_to(dirs, k, k in ("pin", "bolts"), ds, "a") for k in dirs}
    assert abs(ang["top"]) < 1e-9 and abs(ang["left"] - 90) < 1e-9 and abs(ang["bevel"] - 45) < 1e-9
    assert abs(ang["pin"] - 90) < 1e-9
    ang = {k: round(v, 9) for k, v in ang.items()}
    rows = [
        ("flat", "base.cap_start flatness=0.05 mm", {"faces": ["base.cap_start"]},
         gdt("flatness", 0.05, "plane", "base.cap_start")),
        ("flat_top", "base.cap_end flatness=0.1 mm free_state", {"faces": ["base.cap_end#1", "base.cap_end#2"]},
         gdt("flatness", 0.1, "plane", "base.cap_end", ["free_state"])),
        ("straight", "base.side(s.r.left) straightness=0.02 mm", {"faces": ["base.side(s.r.left)"]},
         gdt("straightness", 0.02, "plane", "base.side(s.r.left)")),
        ("straight_pin", "pin straightness=0.01 mm dia mmc statistical", {"features": [["pin.wall"]]},
         gdt("straightness", 0.01, "cylinder", "pin", ["dia", "mmc", "statistical"])),
        ("par", "base.cap_end parallelism=0.1 mm datums=[a]", {"faces": ["base.cap_end#1", "base.cap_end#2"]},
         gdt("parallelism", 0.1, "plane", "base.cap_end", datums=[A], angle=ang["top"])),
        ("perp_pin", "pin perpendicularity=0.02 mm dia mmc datums=[a]", {"features": [["pin.wall"]]},
         gdt("perpendicularity", 0.02, "cylinder", "pin", ["dia", "mmc"], [A], angle=ang["pin"])),
        ("perp_side", "base.side(s.r.left) perpendicularity=0.05 mm datums=[a] tangent_plane",
         {"faces": ["base.side(s.r.left)"]},
         gdt("perpendicularity", 0.05, "plane", "base.side(s.r.left)", ["tangent_plane"], [A], angle=ang["left"])),
        ("ang", f"{CH_FACE} angularity=0.1 mm datums=[a]", {"faces": [CH_FACE]},
         gdt("angularity", 0.1, "plane", CH_FACE, datums=[A], angle=ang["bevel"])),
        ("pos", "bolts position=0.2 mm dia mmc datums=[a, b max, c]", BOLTS_ON,
         gdt("position", 0.2, "pattern", "bolts", ["dia", "mmc"], [A, (("b",), "max"), C], count=4)),
        ("pattern", "bolts position=0.4 mm dia datums=[a, b, c] composite=[(0.1 mm, [a])]", BOLTS_ON,
         gdt("position", 0.4, "pattern", "bolts", ["dia"], [A, B, C], [(0.1, [A])], count=4)),
        ("proj", "bolts position=0.1 mm dia datums=[a, b, c] projected=15 mm", BOLTS_ON,
         gdt("position", 0.1, "pattern", "bolts", ["dia"], [A, B, C], count=4, projected=15.0)),
        ("pos_slot", f"{SLOT} position=0.1 mm mmc datums=[a, b]", SLOT_ON,
         gdt("position", 0.1, "width", SLOT, ["mmc"], [A, B])),
        ("prof", f"[base.side(s.r.right), {CH_FACE}] profile_surface=0.2 mm datums=[a, b, c] unequal=0.05 mm",
         {"faces": ["base.side(s.r.right)", CH_FACE]},
         gdt("profile_surface", 0.2, "surface", "prof", datums=[A, B, C], unequal=0.05)),
        ("prof_line", "base.side(s.r.top) profile_line=0.1 mm", {"faces": ["base.side(s.r.top)"]},
         gdt("profile_line", 0.1, "plane", "base.side(s.r.top)")),
    ]
    return rows


def plate_pmi(l, w, faces, check_frames=True):
    ds, dirs = plate_geometry(l, w, faces)
    ds.pop("e")
    rows = plate_items(ds, dirs)
    items = [{"name": n, "kind": "datum_feature", "label": n.upper(), "on": on} for n, on in
             (("a", {"faces": ["base.cap_start"]}), ("b", {"features": [["pin.wall"]]}), ("c", SLOT_ON))]
    for name, _, on, g in rows:
        assert verdict(g, "asme", ds) is None, (name, verdict(g, "asme", ds))
        items.append(result(name, on, g, ds))
    if check_frames:   # by hand: A alone; A|B; A|B|C
        fr = {i["name"]: i["frame"] for i in items if i["kind"] == "gdt"}
        assert fr["par"] == {"origin_mm": [0, 0, 0], "x": None, "y": None, "z": [0, 0, 1.0], "translations": 1,
                             "rotations": 2}, fr["par"]
        assert fr["pos_slot"]["origin_mm"] == [20, 30, 0] and fr["pos_slot"]["x"] is None
        assert fr["pos"]["origin_mm"] == [20, 30, 0] and fr["pos"]["x"] == [1.0, 0, 0] and fr["pos"]["y"] == [0, 1.0, 0]
        assert fr["flat"] is None
    return {"standard": "asme_y14_5_2018", "general": None, "datums": public(ds), "threads": [], "items": items}


def plate_block(rows, standard="asme_y14_5_2018", extra=()):
    return (f"  pmi standard={standard} {{\n"
            "    datum_feature a on=base.cap_start\n"
            "    datum_feature b on=pin\n"
            f"    datum_feature c on={SLOT}\n"
            + "".join(f"    {x}\n" for x in extra)
            + "".join(f"    gdt {n} on={src}\n" for n, src, _, _ in rows) + "  }\n")


def pmi_gdt_plate():
    name = "pmi_gdt_plate"
    sweeps = []
    for l, w in ((80.0, 12.0), (120.0, 8.0)):
        got, _ = run(plate_ref(l, w))
        v = plate_volume(l, w)
        assert abs(got["volume_mm3"] - v) < 1e-6 * v, (l, w, got["volume_mm3"], v)
        sweeps.append({"set": {"l": f"{l:g} mm", "w": f"{w:g} mm"}, "volume_mm3": v,
                       "pmi": plate_pmi(l, w, got["faces"])})
    got, code = run(plate_ref(100.0, 10.0))
    v = plate_volume(100.0, 10.0)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    pmi = plate_pmi(100.0, 10.0, got["faces"])
    ds, dirs = plate_geometry(100.0, 10.0, got["faces"])
    rows = plate_items(ds, dirs)
    expected = {
        "note": "The plate of pmi_datums with a chamfer, in ASME. Datums A (the bottom), B (the pin hole) and "
                "C (the slot's centre plane). Form: flatness of the bottom and, in the free state, of both "
                "pieces of the top; straightness of a side and, with dia, mmc and statistical, of the pin's "
                "axis. Orientation: parallelism of the top, perpendicularity of the pin's axis (dia, mmc) and "
                "of a side (tangent plane), angularity of the chamfer at 45 deg. Location: position of the "
                "four bolt holes with B at its maximum material boundary, as a composite frame, with a "
                "projected zone, and of the slot's centre plane at mmc. Profile of a surface over two faces "
                "with an unequal zone, and of a line. Every frame reports its datum reference frame.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [100.0, D.W, D.T],
        "topology": {"solids": 1},
        "pmi": pmi,
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    bundle(name, source(name, "Feature control frames on a plate", PLATE + "\n" + plate_block(rows)),
           expected, code)
    return ds, dirs


# --- the shaft (ISO) ---------------------------------------------------------------------------------

SHAFT = (
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
    "  extrude j1 from s.c distance=20 mm\n"
    "  sketch m on j1.cap_end {\n    circle c center=(0 mm, 0 mm) r=15 mm\n  }\n"
    "  extrude mid from m.c distance=40 mm\n"
    "  sketch t on mid.cap_end {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
    "  extrude j2 from t.c distance=20 mm\n"
)
SHAFT_REF = (
    "shape = Cylinder(10, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape = shape + Pos(0, 0, 20) * Cylinder(15, 40, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape = shape + Pos(0, 0, 60) * Cylinder(10, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
)


def shaft_geometry(faces):
    def cyl(r, z0, z1):
        out = [f for f in faces if f["type"] == "cylinder" and abs(f["radius"] - r) < 1e-9
               and z0 < f["center"][2] < z1]
        assert out and all(abs(f["axis"][0]) < 1e-9 and abs(f["axis"][1]) < 1e-9 for f in out), out
        return out[0]
    j1, mid, j2 = cyl(10, 0, 20), cyl(15, 20, 60), cyl(10, 60, 80)
    end = planes(faces, 2, 80.0, +1)
    start = planes(faces, 2, 0.0, -1)
    assert len(end) == len(start) == 1
    ds = {"a": D.axis_datum(j1["axis"][:3], j1["axis"][3:]) | {"feature": "j1.side(s.c)"},
          "b": D.axis_datum(j2["axis"][:3], j2["axis"][3:]) | {"feature": "j2.side(t.c)"}}
    assert same_place(ds["a"], ds["b"])
    return ds, {"end": end[0]["normal"], "start": start[0]["normal"]}


def shaft_rows(ds, dirs):
    A, AB = (("a",), None), (("a", "b"), None)
    perp = round(orientation_angle(dirs["end"], False, ds["a"]["direction"], True), 9)
    assert abs(perp - 90) < 1e-9
    return [
        ("circ", "mid.side(m.c) circularity=0.005 mm", {"faces": ["mid.side(m.c)"]},
         gdt("circularity", 0.005, "cylinder", "mid.side(m.c)")),
        ("cyl", "j1.side(s.c) cylindricity=0.01 mm", {"faces": ["j1.side(s.c)"]},
         gdt("cylindricity", 0.01, "cylinder", "j1.side(s.c)")),
        ("axis", "j2.side(t.c) straightness=0.01 mm dia", {"faces": ["j2.side(t.c)"]},
         gdt("straightness", 0.01, "cylinder", "j2.side(t.c)", ["dia"])),
        ("run", "mid.side(m.c) circular_runout=0.02 mm datums=[a - b]", {"faces": ["mid.side(m.c)"]},
         gdt("circular_runout", 0.02, "cylinder", "mid.side(m.c)", datums=[AB])),
        ("total", "j2.side(t.c) total_runout=0.03 mm datums=[a]", {"faces": ["j2.side(t.c)"]},
         gdt("total_runout", 0.03, "cylinder", "j2.side(t.c)", datums=[A])),
        ("face", "j1.cap_start circular_runout=0.02 mm datums=[a]", {"faces": ["j1.cap_start"]},
         gdt("circular_runout", 0.02, "plane", "j1.cap_start", datums=[A])),
        ("conc", "mid.side(m.c) concentricity=0.02 mm dia datums=[a - b]", {"faces": ["mid.side(m.c)"]},
         gdt("concentricity", 0.02, "cylinder", "mid.side(m.c)", ["dia"], [AB])),
        ("perp_end", "j2.cap_end perpendicularity=0.02 mm datums=[a]", {"faces": ["j2.cap_end"]},
         gdt("perpendicularity", 0.02, "plane", "j2.cap_end", datums=[A], angle=perp)),
        ("prof", "mid.side(m.c) profile_surface=0.05 mm", {"faces": ["mid.side(m.c)"]},
         gdt("profile_surface", 0.05, "cylinder", "mid.side(m.c)")),
    ]


def shaft_block(rows, standard="iso_1101_2017"):
    return (f"  pmi standard={standard} {{\n"
            "    datum_feature a on=j1.side(s.c)\n"
            "    datum_feature b on=j2.side(t.c)\n"
            + "".join(f"    gdt {n} on={src}\n" for n, src, _, _ in rows) + "  }\n")


def pmi_gdt_shaft():
    name = "pmi_gdt_shaft"
    got, code = run(SHAFT_REF)
    v = PI * (100 * 20 + 225 * 40 + 100 * 20)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    ds, dirs = shaft_geometry(got["faces"])
    rows = shaft_rows(ds, dirs)
    items = [{"name": "a", "kind": "datum_feature", "label": "A", "on": {"faces": ["j1.side(s.c)"]}},
             {"name": "b", "kind": "datum_feature", "label": "B", "on": {"faces": ["j2.side(t.c)"]}}]
    for n, _, on, g in rows:
        assert verdict(g, "iso", ds) is None, (n, verdict(g, "iso", ds))
        items.append(result(n, on, g, ds))
    fr = {i["name"]: i["frame"] for i in items if i["kind"] == "gdt"}
    axis_frame = {"origin_mm": [0, 0, 0], "x": None, "y": None, "z": [0, 0, 1.0], "translations": 2,
                  "rotations": 2}
    assert fr["run"] == axis_frame and fr["total"] == axis_frame, (fr["run"], fr["total"])
    expected = {
        "note": "A stepped shaft in ISO: journals j1 and j2 are datums A and B, coaxial, so A-B is a common "
                "datum axis. Circularity, cylindricity and straightness of an axis (dia); circular runout of "
                "the middle to A-B and of the end face to A; total runout of j2 to A; concentricity (ISO "
                "only) to A-B; perpendicularity of the far end to A (90 deg between a plane and an axis); "
                "profile of a surface without datums.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [-15.0, -15.0, 0],
        "bbox_max_mm": [15.0, 15.0, 80.0],
        "topology": {"solids": 1},
        "pmi": {"standard": "iso_1101_2017", "general": None, "datums": public(ds), "threads": [], "items": items},
        "baseline": ["area_mm2", "center_of_mass_mm"],
    }
    bundle(name, source(name, "Feature control frames on a shaft", SHAFT + "\n" + shaft_block(rows)),
           expected, code)
    return ds, dirs


# --- symmetry (ISO) ----------------------------------------------------------------------------------

def symmetry_rows(ds, dirs):
    A, E = (("a",), None), (("e",), None)
    perp = round(orientation_angle(dirs["slot"], False, ds["a"]["direction"], False), 9)
    assert abs(perp - 90) < 1e-9
    return [
        ("sym", f"{SLOT} symmetry=0.05 mm datums=[e]", SLOT_ON, gdt("symmetry", 0.05, "width", SLOT, datums=[E])),
        ("pos", f"{SLOT} position=0.1 mm datums=[a, e]", SLOT_ON, gdt("position", 0.1, "width", SLOT, datums=[A, E])),
        ("perp", f"{SLOT} perpendicularity=0.05 mm datums=[a]", SLOT_ON,
         gdt("perpendicularity", 0.05, "width", SLOT, datums=[A], angle=perp)),
    ]


SYM_DATUMS = ("    datum_feature a on=base.cap_start\n"
              "    datum_feature e on=[base.side(s.r.left), base.side(s.r.right)]\n")


def symmetry_pmi(l, w, faces):
    ds, dirs = plate_geometry(l, w, faces)
    ds = {"a": ds["a"], "e": ds["e"]}
    rows = symmetry_rows(ds, dirs)
    items = [{"name": "a", "kind": "datum_feature", "label": "A", "on": {"faces": ["base.cap_start"]}},
             {"name": "e", "kind": "datum_feature", "label": "E",
              "on": {"faces": ["base.side(s.r.left)", "base.side(s.r.right)"]}}]
    for n, _, on, g in rows:
        assert verdict(g, "iso", ds) is None, (n, verdict(g, "iso", ds))
        items.append(result(n, on, g, ds))
    fr = {i["name"]: i["frame"] for i in items if i["kind"] == "gdt"}
    assert fr["sym"] == {"origin_mm": [l / 2, 0, 0], "x": None, "y": None, "z": [1.0, 0, 0], "translations": 1,
                         "rotations": 2}, fr["sym"]
    assert fr["pos"] == {"origin_mm": [l / 2, 0, 0], "x": [1.0, 0, 0], "y": [0, 1.0, 0], "z": [0, 0, 1.0],
                         "translations": 2, "rotations": 3}, fr["pos"]
    return {"standard": "iso_1101_2017", "general": None, "datums": public(ds), "threads": [], "items": items}, rows


def pmi_gdt_symmetry():
    name = "pmi_gdt_symmetry"
    sweeps = []
    for l, w in ((80.0, 12.0), (120.0, 8.0)):
        got, _ = run(plate_ref(l, w))
        sweeps.append({"set": {"l": f"{l:g} mm", "w": f"{w:g} mm"}, "volume_mm3": plate_volume(l, w),
                       "pmi": symmetry_pmi(l, w, got["faces"])[0]})
    got, code = run(plate_ref(100.0, 10.0))
    v = plate_volume(100.0, 10.0)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v
    pmi, rows = symmetry_pmi(100.0, 10.0, got["faces"])
    block = ("  pmi standard=iso_1101_2017 {\n" + SYM_DATUMS
             + "".join(f"    gdt {n} on={src}\n" for n, src, _, _ in rows) + "  }\n")
    expected = {
        "note": "The plate in ISO: the slot's centre plane is symmetric to datum E, the centre plane of the "
                "plate's length (symmetry is ISO only), located to A and E, and perpendicular to A. The sweep "
                "moves E and the slot together.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [100.0, D.W, D.T],
        "topology": {"solids": 1},
        "pmi": pmi,
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    bundle(name, source(name, "Symmetry of a slot", PLATE + "\n" + block), expected, code)


# --- invalid cases -----------------------------------------------------------------------------------

def invalid(name, title, body, head_items, line, code, note_text):
    text = source(name, title, body + "\n" + head_items.replace("@@", f"    {line}\n"))
    found = [i + 1 for i, t in enumerate(text.split("\n")) if t.strip() == line.strip()]
    assert len(found) == 1, (name, found)
    bundle(name, text, {"codes": [code], "lines": found, "fails": True, "note": note_text})


def invalid_cases(pds, pdirs, sds, sdirs):
    A, B, C = (("a",), None), (("b",), None), (("c",), None)
    plate_head = ("  pmi standard=STD {\n    datum_feature a on=base.cap_start\n    datum_feature b on=pin\n"
                  "    datum_feature c on=" + SLOT + "\n@@  }\n")
    shaft_head = ("  pmi standard=STD {\n    datum_feature a on=j1.side(s.c)\n"
                  "    datum_feature b on=j2.side(t.c)\n@@  }\n")
    ang = {k: orientation_angle(pdirs[k], k in ("pin", "bolts"), pds["a"]["direction"], False) for k in pdirs}
    plate = [
        # (case, title, line, the frame as resolved, code, note)
        ("pmi_err_gdt_none", "A frame without a characteristic", "gdt x on=base.cap_start datums=[a]",
         None, "E7001", "A frame names one characteristic."),
        ("pmi_err_gdt_two", "A frame of two characteristics",
         "gdt x on=base.cap_start flatness=0.1 mm straightness=0.1 mm", None, "E7001",
         "One characteristic per frame; write two items."),
        ("pmi_err_gdt_zero", "A tolerance of zero", "gdt x on=base.cap_start flatness=0 mm",
         gdt("flatness", 0.0, "plane", "x"), "E7001", "The tolerance is positive."),
        ("pmi_err_gdt_on", "A frame without targets", "gdt x flatness=0.1 mm", None, "E7001", "A frame needs on=."),
        ("pmi_err_gdt_mmc_lmc", "Both material conditions", "gdt x on=pin position=0.1 mm dia mmc lmc datums=[a]",
         gdt("position", 0.1, "cylinder", "x", ["dia", "mmc", "lmc"], [A]), "E7001", "mmc or lmc, not both."),
        ("pmi_err_gdt_unequal_value", "An unequal zone larger than the tolerance",
         "gdt x on=base.side(s.r.top) profile_surface=0.1 mm unequal=0.2 mm",
         gdt("profile_surface", 0.1, "plane", "x", unequal=0.2), "E7001", "unequal= lies from 0 to the tolerance."),
        ("pmi_err_gdt_connector", "A frame on a connector", "gdt x on=seat flatness=0.1 mm",
         gdt("flatness", 0.1, "connector", "x"), "E7003", "A frame applies to faces or holes."),
        ("pmi_err_gdt_flat_cyl", "Flatness of a cylinder", "gdt x on=pin flatness=0.1 mm",
         gdt("flatness", 0.1, "cylinder", "x"), "E7015", "Flatness applies to a plane or a width."),
        ("pmi_err_gdt_cyl_plane", "Cylindricity of a plane", "gdt x on=base.cap_start cylindricity=0.1 mm",
         gdt("cylindricity", 0.1, "plane", "x"), "E7015", "Cylindricity applies to a cylinder."),
        ("pmi_err_gdt_pos_plane", "Position of a plane", "gdt x on=base.cap_end position=0.1 mm datums=[a]",
         gdt("position", 0.1, "plane", "x", datums=[A]), "E7015",
         "Position applies to features of size; a plane is located by profile."),
        ("pmi_err_gdt_prof_holes", "Profile of holes", "gdt x on=bolts profile_surface=0.1 mm",
         gdt("profile_surface", 0.1, "pattern", "x"), "E7015", "Profile applies to faces; name the walls."),
        ("pmi_err_gdt_orient_surface", "Parallelism of two faces that meet",
         "gdt x on=[base.cap_start, base.side(s.r.left)] parallelism=0.1 mm datums=[a]",
         gdt("parallelism", 0.1, "surface", "x", datums=[A]), "E7015",
         "Orientation applies to a plane, an axis or a centre plane."),
        ("pmi_err_gdt_form_datums", "Flatness with a datum", "gdt x on=base.cap_end flatness=0.1 mm datums=[a]",
         gdt("flatness", 0.1, "plane", "x", datums=[A]), "E7016", "Form tolerances take no datums."),
        ("pmi_err_gdt_no_datums", "Perpendicularity without a datum",
         "gdt x on=base.side(s.r.left) perpendicularity=0.1 mm",
         gdt("perpendicularity", 0.1, "plane", "x", angle=90.0), "E7016", "Orientation needs a datum."),
        ("pmi_err_gdt_pos_no_datums", "Position without a datum", "gdt x on=bolts position=0.1 mm dia",
         gdt("position", 0.1, "pattern", "x", ["dia"]), "E7016", "Position needs a datum."),
        ("pmi_err_gdt_runout_plane", "Runout to a plane",
         "gdt x on=pin circular_runout=0.1 mm datums=[a]",
         gdt("circular_runout", 0.1, "cylinder", "x", datums=[A]), "E7016", "Runout is measured about a datum axis."),
        ("pmi_err_gdt_self", "A face toleranced to itself",
         "gdt x on=base.cap_start parallelism=0.1 mm datums=[a]",
         gdt("parallelism", 0.1, "plane", "base.cap_start", datums=[A], angle=0.0), "E7016",
         "Datum A is the bottom face itself."),
        ("pmi_err_gdt_common", "A common datum of a plane and an axis",
         "gdt x on=bolts position=0.1 mm dia datums=[a - b]",
         gdt("position", 0.1, "pattern", "x", ["dia"], [(("a", "b"), None)]), "E7016",
         "A common datum joins two axes on one line or two planes in one plane."),
        ("pmi_err_gdt_dia_plane", "A diameter zone on a plane",
         "gdt x on=base.cap_end parallelism=0.1 mm dia datums=[a]",
         gdt("parallelism", 0.1, "plane", "x", ["dia"], [A], angle=0.0), "E7017", "A plane has no cylindrical zone."),
        ("pmi_err_gdt_mmc_plane", "MMC on a plane",
         "gdt x on=base.cap_end parallelism=0.1 mm mmc datums=[a]",
         gdt("parallelism", 0.1, "plane", "x", ["mmc"], [A], angle=0.0), "E7017",
         "Material conditions apply to features of size."),
        ("pmi_err_gdt_datum_max", "A plane datum at its maximum material boundary",
         "gdt x on=bolts position=0.1 mm dia datums=[a max, b]",
         gdt("position", 0.1, "pattern", "x", ["dia"], [(("a",), "max"), B]), "E7017", "A plane has no size."),
        ("pmi_err_gdt_unequal", "An unequal zone on a position",
         "gdt x on=bolts position=0.1 mm dia datums=[a, b] unequal=0.05 mm",
         gdt("position", 0.1, "pattern", "x", ["dia"], [A, B], unequal=0.05), "E7017", "UZ belongs to profile."),
        ("pmi_err_gdt_projected", "A projected zone on flatness",
         "gdt x on=base.cap_start flatness=0.1 mm projected=10 mm",
         gdt("flatness", 0.1, "plane", "x", projected=10.0), "E7017",
         "A projected zone belongs to position and orientation of holes."),
        ("pmi_err_gdt_tangent", "A tangent plane on a position",
         "gdt x on=bolts position=0.1 mm dia datums=[a, b] tangent_plane",
         gdt("position", 0.1, "pattern", "x", ["dia", "tangent_plane"], [A, B]), "E7017",
         "The tangent plane belongs to orientation of a plane."),
        ("pmi_err_gdt_symmetry_asme", "Symmetry under ASME", f"gdt x on={SLOT} symmetry=0.1 mm datums=[a]",
         gdt("symmetry", 0.1, "width", "x", datums=[A]), "E7018", "ASME Y14.5-2018 has no symmetry."),
        ("pmi_err_gdt_composite_flat", "A composite flatness", "gdt x on=base.cap_end flatness=0.1 mm "
         "composite=[(0.05 mm, [])]", gdt("flatness", 0.1, "plane", "x", composite=[(0.05, [])]), "E7019",
         "Composite frames are position and profile."),
        ("pmi_err_gdt_composite_tol", "A lower segment that is not smaller",
         "gdt x on=bolts position=0.1 mm dia datums=[a, b, c] composite=[(0.2 mm, [a])]",
         gdt("position", 0.1, "pattern", "x", ["dia"], [A, B, C], [(0.2, [A])]), "E7019",
         "Each lower segment is smaller."),
        ("pmi_err_gdt_composite_datums", "A lower segment with other datums",
         "gdt x on=bolts position=0.4 mm dia datums=[a, b, c] composite=[(0.1 mm, [b])]",
         gdt("position", 0.4, "pattern", "x", ["dia"], [A, B, C], [(0.1, [B])]), "E7019",
         "A lower segment repeats the first datums above it: [a], not [b]."),
        ("pmi_err_gdt_parallel", "Parallelism of a face that is perpendicular",
         "gdt x on=base.side(s.r.left) parallelism=0.1 mm datums=[a]",
         gdt("parallelism", 0.1, "plane", "x", datums=[A], angle=ang["left"]), "E7020",
         "The side is at 90 deg to A."),
        ("pmi_err_gdt_perpendicular", "Perpendicularity of a face that is parallel",
         "gdt x on=base.cap_end perpendicularity=0.1 mm datums=[a]",
         gdt("perpendicularity", 0.1, "plane", "x", datums=[A], angle=ang["top"]), "E7020", "The top is parallel to A."),
        ("pmi_err_gdt_angularity", "Angularity of a face at 90 deg",
         "gdt x on=base.side(s.r.left) angularity=0.1 mm datums=[a]",
         gdt("angularity", 0.1, "plane", "x", datums=[A], angle=ang["left"]), "E7020",
         "At 90 deg the tolerance is perpendicularity."),
        ("pmi_err_gdt_unknown", "A datum that is not established",
         "gdt x on=bolts position=0.1 mm dia datums=[a, z]",
         gdt("position", 0.1, "pattern", "x", ["dia"], [A, (("z",), None)]), "E7013", "There is no datum Z."),
        ("pmi_err_gdt_twice", "A datum referenced twice",
         "gdt x on=bolts position=0.1 mm dia datums=[a, a]",
         gdt("position", 0.1, "pattern", "x", ["dia"], [A, A]), "E7014", "A is listed twice."),
    ]
    for case, title, line, g, code, note_text in plate:
        if g is not None:
            got = verdict(g, "asme", pds)
            assert got == code, (case, got, code)
        invalid(case, title, PLATE, plate_head.replace("STD", "asme_y14_5_2018"), line, code, note_text)
    shaft = [
        ("pmi_err_gdt_statistical_iso", "A statistical tolerance under ISO",
         "gdt x on=mid.side(m.c) circularity=0.01 mm statistical",
         gdt("circularity", 0.01, "cylinder", "x", ["statistical"]), "E7018", "ISO 1101 has no statistical tolerance."),
        ("pmi_err_gdt_concentricity_asme", "Concentricity under ASME",
         "gdt x on=mid.side(m.c) concentricity=0.02 mm dia datums=[a]",
         gdt("concentricity", 0.02, "cylinder", "x", ["dia"], [A]), "E7018", "ASME Y14.5-2018 has no concentricity."),
        ("pmi_err_gdt_runout_mmc", "Runout at MMC",
         "gdt x on=mid.side(m.c) circular_runout=0.02 mm mmc datums=[a]",
         gdt("circular_runout", 0.02, "cylinder", "x", ["mmc"], [A]), "E7017", "Runout is regardless of size."),
    ]
    std = {"pmi_err_gdt_concentricity_asme": ("asme_y14_5_2018", "asme")}
    for case, title, line, g, code, note_text in shaft:
        s, short = std.get(case, ("iso_1101_2017", "iso"))
        assert verdict(g, short, sds) == code, (case, verdict(g, short, sds), code)
        invalid(case, title, SHAFT, shaft_head.replace("STD", s), line, code, note_text)


if __name__ == "__main__":
    pds, pdirs = pmi_gdt_plate()
    sds, sdirs = pmi_gdt_shaft()
    pmi_gdt_symmetry()
    invalid_cases(pds, pdirs, sds, sdirs)
