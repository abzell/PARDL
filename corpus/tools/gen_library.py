#!/usr/bin/env python3
"""The standard library `library/std/` and its corpus cases (spec/library.md; issue #46).

Writes every family file of `library/std/` (one configuration per purchasable item), the profile
library `profiles.toml` (corpus/tools/profiles.py, spec/weldments.md § Profiles) and its `README.md`
with the dimension tables, then the cases:

- `lib_<family>`: an assembly placing three sizes of the family from `lib:std/...` (the standard
  library is not declared, so the tool's own copy is used). Volume, area, centre of mass and box of
  the three solids are closed forms, checked against an independent build123d model.
- `lib_declared`: a bundle that declares a library of its own, whose assembly reaches a sibling by a
  relative path and a standard part by `lib:std/`; its `bundle.lock` lists the library files.
- `asm_err_lib_*`: an undeclared library and a path that leaves the library root (`E6002`).

Usage: python3 corpus/tools/gen_library.py   (needs build123d, like compare_reference.py)
"""
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402
from gen_assemblies import bundle, lock_text  # noqa: E402
import profiles  # noqa: E402

LIB = os.path.join(ROOT, "..", "library", "std")
PI = math.pi
SQ3 = math.sqrt(3.0)
DENSITY = 7.85  # g/cm^3, steel

PITCH = {3: 0.5, 4: 0.7, 5: 0.8, 6: 1, 8: 1.25, 10: 1.5, 12: 1.75, 16: 2, 20: 2.5, 24: 3, 30: 3.5}
LENGTHS = [5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 130,
           140, 150, 160, 180, 200]

# ISO 4762: d -> (dk, k, s, t, shortest length, longest length)
ISO4762 = {3: (5.5, 3, 2.5, 1.3, 5, 30), 4: (7, 4, 3, 2, 6, 40), 5: (8.5, 5, 4, 2.5, 8, 50),
           6: (10, 6, 5, 3, 10, 60), 8: (13, 8, 6, 4, 12, 80), 10: (16, 10, 8, 5, 16, 100),
           12: (18, 12, 10, 6, 20, 120), 16: (24, 16, 14, 8, 25, 160), 20: (30, 20, 17, 10, 30, 200),
           24: (36, 24, 19, 12, 40, 200)}
# ISO 4017: d -> (s, k, shortest, longest)
ISO4017 = {5: (8, 3.5, 10, 50), 6: (10, 4, 12, 60), 8: (13, 5.3, 16, 80), 10: (16, 6.4, 20, 100),
           12: (18, 7.5, 25, 120), 16: (24, 10, 30, 150), 20: (30, 12.5, 40, 150), 24: (36, 15, 50, 150),
           30: (46, 18.7, 60, 200)}
# ISO 4032 and ISO 7040: d -> (s, m)
ISO4032 = {3: (5.5, 2.4), 4: (7, 3.2), 5: (8, 4.7), 6: (10, 5.2), 8: (13, 6.8), 10: (16, 8.4),
           12: (18, 10.8), 16: (24, 14.8), 20: (30, 18), 24: (36, 21.5), 30: (46, 25.6)}
ISO7040 = {3: (5.5, 4.5), 4: (7, 6), 5: (8, 6.8), 6: (10, 8), 8: (13, 9.5), 10: (16, 11.5),
           12: (18, 14), 16: (24, 18), 20: (30, 22), 24: (36, 27), 30: (46, 32)}
# ISO 7089 and DIN 127 B: d -> (inner d1, outer d2, thickness h)
ISO7089 = {3: (3.2, 7, 0.5), 4: (4.3, 9, 0.8), 5: (5.3, 10, 1), 6: (6.4, 12, 1.6), 8: (8.4, 16, 1.6),
           10: (10.5, 20, 2), 12: (13, 24, 2.5), 16: (17, 30, 3), 20: (21, 37, 3), 24: (25, 44, 4),
           30: (31, 56, 4)}
DIN127B = {3: (3.1, 6.2, 0.8), 4: (4.1, 7.6, 0.9), 5: (5.1, 9.2, 1.2), 6: (6.1, 11.8, 1.6),
           8: (8.2, 14.8, 2), 10: (10.2, 18.1, 2.2), 12: (12.2, 21.1, 2.5), 16: (16.2, 27.4, 3.5),
           20: (20.2, 33.6, 4), 24: (24.5, 40, 5), 30: (30.5, 48.2, 6)}


def num(x):
    """A number as the canonical form writes it (spec/canonical-form.md rule 4)."""
    s = repr(float(x))
    if s.endswith(".0"):
        s = s[:-2]
    return s


def mm(x):
    return f"{num(x)} mm"


def hex_area(s):
    return SQ3 / 2 * s * s


def config_block(name, overrides, default=False):
    head = f"  config {'default ' if default else ''}{name} {{"
    one = head + " " + "; ".join(f"{k} = {v}" for k, v in overrides) + " }"
    if len(one) <= 100:
        return one + "\n"
    return head + "\n" + "".join(f"    {k} = {v}\n" for k, v in overrides) + "  }\n"


# --- the families ---------------------------------------------------------------------------------
# Each family: file stem, title, standard, kind (bolt / nut / washer), its parameters (besides size
# and d) with their values per item, the geometry text, the closed forms and the build123d model.


class Family:
    def __init__(self, stem, title, standard, kind, items, params, body, props, ref, default):
        self.stem, self.title, self.standard, self.kind = stem, title, standard, kind
        self.items = items        # [(config name, designation, {param: value})]
        self.params = params      # parameter names after size and d, in order
        self.body, self.props, self.ref, self.default = body, props, ref, default

    def item(self, name):
        return next(v for n, _, v in self.items if n == name)

    def source(self):
        name, desig, values = next(i for i in self.items if i[0] == self.default)
        out = [f'pardl 0.2\n\npart {self.stem} "{self.title}" {{\n',
               f'  material "Steel" density={num(DENSITY)} g/cm^3\n',
               f'  meta number="{self.standard} {desig}" kind=purchased\n\n',
               f'  param size = "{values["size"]}"\n']
        for p in ["d"] + self.params:
            out.append(f"  param {p} = {mm(values[p])}\n")
        out.append("\n" + self.body + "\n")
        for n, dz, v in self.items:
            ov = [("size", f'"{v["size"]}"')] + [(p, mm(v[p])) for p in ["d"] + self.params]
            ov.append(("meta.number", f'"{self.standard} {dz}"'))
            out.append(config_block(n, ov, default=(n == self.default)))
        out.append("}\n")
        return "".join(out)


def bolt_items(table, extra):
    items = []
    for d, row in table.items():
        lo, hi = row[-2], row[-1]
        for L in [x for x in LENGTHS if lo <= x <= hi]:
            v = {"size": f"M{d}", "d": d, "pitch": PITCH[d], "length": L, **extra(row)}
            items.append((f"m{d}x{L}", f"M{d}x{L}", v))
    return items


def size_items(table, extra):
    return [(f"m{d}", f"M{d}", {"size": f"M{d}", "d": d, **extra(row)}) for d, row in table.items()]


BOLT_CONNECTORS = """  connector head_seat origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector tip origin=(0 mm, 0 mm, -length) z=-Z
"""
SEAT_CONNECTORS = """  connector seat_a origin=(0 mm, 0 mm, 0 mm) z=-Z
  connector seat_b origin=(0 mm, 0 mm, {h}) z=+Z
"""


def shcs_props(v):
    d, L, dk, k, s, t = v["d"], v["length"], v["dk"], v["k"], v["s"], v["t"]
    parts = [(PI * d * d / 4 * L, -L / 2), (PI * dk * dk / 4 * k, k / 2), (-hex_area(s) * t, k - t / 2)]
    vol = sum(p[0] for p in parts)
    area = PI * d * L + PI * dk * dk / 2 + PI * dk * k + 2 * SQ3 * s * t
    return vol, area, sum(p[0] * p[1] for p in parts) / vol, ([-dk / 2, -dk / 2, -L], [dk / 2, dk / 2, k])


def hex_bolt_props(v):
    d, L, s, k = v["d"], v["length"], v["s"], v["k"]
    parts = [(PI * d * d / 4 * L, -L / 2), (hex_area(s) * k, k / 2)]
    vol = sum(p[0] for p in parts)
    area = PI * d * L + PI * d * d / 4 + 2 * hex_area(s) - PI * d * d / 4 + 6 * (s / SQ3) * k
    e = s / SQ3
    return vol, area, sum(p[0] * p[1] for p in parts) / vol, ([-e, -s / 2, -L], [e, s / 2, k])


def nut_props(v):
    d, s, m = v["d"], v["s"], v["m"]
    vol = (hex_area(s) - PI * d * d / 4) * m
    area = 2 * (hex_area(s) - PI * d * d / 4) + 6 * (s / SQ3) * m + PI * d * m
    e = s / SQ3
    return vol, area, m / 2, ([-e, -s / 2, 0], [e, s / 2, m])


def washer_props(v):
    d1, d2, h = v["d1"], v["d2"], v["h"]
    vol = PI * (d2 * d2 - d1 * d1) / 4 * h
    area = 2 * PI * (d2 * d2 - d1 * d1) / 4 + PI * (d1 + d2) * h
    return vol, area, h / 2, ([-d2 / 2, -d2 / 2, 0], [d2 / 2, d2 / 2, h])


SHCS_BODY = """  sketch shank_s on plane.XY {
    circle c center=(0 mm, 0 mm) r=d / 2
  }
  extrude shank from shank_s.c distance=-length
  sketch head_s on plane.XY {
    circle c center=(0 mm, 0 mm) r=dk / 2
  }
  extrude head from head_s.c distance=k
  sketch socket_s on head.cap_end {
    polygon g center=(0 mm, 0 mm) sides=6 r=s / sqrt(3)
  }
  extrude socket from socket_s.g distance=-t op=subtract

""" + BOLT_CONNECTORS

HEX_BOLT_BODY = """  sketch shank_s on plane.XY {
    circle c center=(0 mm, 0 mm) r=d / 2
  }
  extrude shank from shank_s.c distance=-length
  sketch head_s on plane.XY {
    polygon g center=(0 mm, 0 mm) sides=6 r=s / sqrt(3)
  }
  extrude head from head_s.g distance=k

""" + BOLT_CONNECTORS

NUT_BODY = """  sketch profile on plane.XY {
    polygon g center=(0 mm, 0 mm) sides=6 r=s / sqrt(3)
  }
  extrude body from profile.g distance=m
  hole bore on=body.cap_end at=(0 mm, 0 mm) d=d end=through_all

""" + SEAT_CONNECTORS.format(h="m")

WASHER_BODY = """  sketch profile on plane.XY {
    circle c center=(0 mm, 0 mm) r=d2 / 2
  }
  extrude body from profile.c distance=h
  hole bore on=body.cap_end at=(0 mm, 0 mm) d=d1 end=through_all

""" + SEAT_CONNECTORS.format(h="h")

# build123d: each item as a function of its values, its file frame at the origin
SHCS_REF = """def item(v):
    shank = Pos(0, 0, -v["length"]) * Cylinder(v["d"] / 2, v["length"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = Cylinder(v["dk"] / 2, v["k"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    socket = Pos(0, 0, v["k"] - v["t"]) * extrude(RegularPolygon(v["s"] / 3 ** 0.5, 6, major_radius=True, rotation=0), v["t"])
    return shank + head - socket
"""
HEX_BOLT_REF = """def item(v):
    shank = Pos(0, 0, -v["length"]) * Cylinder(v["d"] / 2, v["length"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = extrude(RegularPolygon(v["s"] / 3 ** 0.5, 6, major_radius=True, rotation=0), v["k"])
    return shank + head
"""
NUT_REF = """def item(v):
    body = extrude(RegularPolygon(v["s"] / 3 ** 0.5, 6, major_radius=True, rotation=0), v["m"])
    return body - Cylinder(v["d"] / 2, v["m"], align=(Align.CENTER, Align.CENTER, Align.MIN))
"""
WASHER_REF = """def item(v):
    ring = Cylinder(v["d2"] / 2, v["h"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    return ring - Cylinder(v["d1"] / 2, v["h"], align=(Align.CENTER, Align.CENTER, Align.MIN))
"""

FAMILIES = [
    Family("iso4762", "Socket head cap screw ISO 4762", "ISO 4762", "bolt",
           bolt_items(ISO4762, lambda r: {"dk": r[0], "k": r[1], "s": r[2], "t": r[3]}),
           ["pitch", "length", "dk", "k", "s", "t"], SHCS_BODY, shcs_props, SHCS_REF, "m8x30"),
    Family("iso4017", "Hex head screw ISO 4017", "ISO 4017", "bolt",
           bolt_items(ISO4017, lambda r: {"s": r[0], "k": r[1]}),
           ["pitch", "length", "s", "k"], HEX_BOLT_BODY, hex_bolt_props, HEX_BOLT_REF, "m8x30"),
    Family("iso4032", "Hex nut ISO 4032", "ISO 4032", "nut",
           size_items(ISO4032, lambda r: {"s": r[0], "m": r[1]}),
           ["s", "m"], NUT_BODY, nut_props, NUT_REF, "m8"),
    Family("iso7040", "Prevailing torque hex nut with nylon insert ISO 7040", "ISO 7040", "nut",
           size_items(ISO7040, lambda r: {"s": r[0], "m": r[1]}),
           ["s", "m"], NUT_BODY, nut_props, NUT_REF, "m8"),
    Family("iso7089", "Plain washer ISO 7089", "ISO 7089", "washer",
           size_items(ISO7089, lambda r: {"d1": r[0], "d2": r[1], "h": r[2]}),
           ["d1", "d2", "h"], WASHER_BODY, washer_props, WASHER_REF, "m8"),
    Family("din127b", "Spring lock washer DIN 127 B", "DIN 127 B", "washer",
           size_items(DIN127B, lambda r: {"d1": r[0], "d2": r[1], "h": r[2]}),
           ["d1", "d2", "h"], WASHER_BODY, washer_props, WASHER_REF, "m8"),
]

# the three items of each family the corpus places
SAMPLES = {"iso4762": ["m3x10", "m8x30", "m24x100"], "iso4017": ["m5x20", "m12x50", "m30x120"],
           "iso4032": ["m3", "m10", "m30"], "iso7040": ["m4", "m12", "m24"],
           "iso7089": ["m3", "m8", "m30"], "din127b": ["m5", "m16", "m30"]}


def readme():
    out = ["# The PARDL standard library\n\n",
           "Generated by `corpus/tools/gen_library.py`; never edit by hand. The conventions are\n",
           "spec/library.md § Standard parts; the families, simplifications and sources are in\n",
           "`docs/library.md`. Lengths in mm; the material is steel (7.85 g/cm^3).\n"]
    for f in FAMILIES:
        out.append(f"\n## `{f.stem}.pdlprt`: {f.title}\n\n")
        cols = ["size", "d"] + [p for p in f.params if p != "length"]
        out.append("| " + " | ".join(cols) + (" | lengths |" if f.kind == "bolt" else " |") + "\n")
        out.append("|" + " --- |" * (len(cols) + (1 if f.kind == "bolt" else 0)) + "\n")
        seen = {}
        for _, _, v in f.items:
            seen.setdefault(v["size"], (v, []))[1].append(v.get("length"))
        for size, (v, lengths) in seen.items():
            row = [size] + [num(v[c]) for c in cols[1:]]
            if f.kind == "bolt":
                row.append(", ".join(num(x) for x in lengths))
            out.append("| " + " | ".join(row) + " |\n")
    return "".join(out)


def check_reference(case, ref_code, expected):
    """Run the build123d model and compare volume, area, centre of mass and box."""
    py = os.environ.get("B123_PYTHON", sys.executable)
    out = subprocess.run([py, "-c", ref_code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"{case}: build123d failed\n{out.stderr}")
    got = json.loads(out.stdout.strip().splitlines()[-1])
    for key in ("volume_mm3", "area_mm2"):
        if abs(got[key] - expected[key]) > 1e-6 * max(1.0, expected[key]):
            sys.exit(f"{case}: {key} build123d {got[key]} vs closed form {expected[key]}")
    for key in ("center_of_mass_mm", "bbox_min_mm", "bbox_max_mm"):
        if any(abs(a - b) > 1e-5 for a, b in zip(got[key], expected[key])):
            sys.exit(f"{case}: {key} build123d {got[key]} vs closed form {expected[key]}")


def family_case(f):
    case = f"lib_{f.stem}"
    xs, x = [], 0.0
    insts, total_v, total_a, mom = [], 0.0, 0.0, [0.0, 0.0, 0.0]
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    parts = {}
    for i, cfg in enumerate(SAMPLES[f.stem]):
        v = f.item(cfg)
        vol, area, cz, (blo, bhi) = f.props(v)
        if i:
            x += -blo[0]
        name = "abc"[i]
        xs.append(x)
        insts.append((name, cfg, x))
        total_v += vol
        total_a += area
        for k, c in enumerate((x, 0.0, cz)):
            mom[k] += vol * c
        for k in range(3):
            lo[k] = min(lo[k], blo[k] + (x if k == 0 else 0))
            hi[k] = max(hi[k], bhi[k] + (x if k == 0 else 0))
        desig = next(dz for n, dz, _ in f.items if n == cfg)
        parts[name] = {"config": cfg, "number": f"{f.standard} {desig}", "kind": "purchased",
                       "volume_mm3": vol, "mass_kg": vol * DENSITY * 1e-6}
        x += bhi[0] + 10.0
    lines = []
    for name, cfg, x in insts:
        at = "" if x == 0 else f" at=({mm(x)}, 0 mm, 0 mm)"
        lines.append(f'  instance {name} = part("lib:std/{f.stem}.pdlprt") config={cfg}{at}\n')
    asm = (f'pardl 0.2\n\nassembly {case} "Three sizes of {f.title} from the standard library" {{\n'
           + "".join(lines) + "\n  ground a\n}\n")
    com = [m / total_v for m in mom]
    expected = {
        "note": f"Three items of {f.stem}.pdlprt, reached through the standard library `std`, which the "
                "bundle does not declare. Closed-form volume, area, centre of mass and box of the three "
                "simplified solids, checked against build123d.",
        "codes": [], "fails": False,
        "volume_mm3": total_v, "area_mm2": total_a, "center_of_mass_mm": com,
        "bbox_min_mm": lo, "bbox_max_mm": hi,
        "topology": {"solids": 3},
        "instances": {name: {"file": f"lib:std/{f.stem}.pdlprt", "config": cfg,
                             "origin_mm": [x, 0.0, 0.0], "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0],
                             "z": [0.0, 0.0, 1.0]} for name, cfg, x in insts},
        "parts": parts,
    }
    values = {name: f.item(cfg) for name, cfg, _ in insts}
    ref = (REF_HEAD + f.ref + "\n\nshape = Compound([\n"
           + "".join(f"    Pos({x!r}, 0, 0) * item({values[n]!r}),\n" for n, _, x in insts)
           + "])\n\n" + REF_TAIL)
    check_reference(case, ref, expected)
    bundle(case, {f"assemblies/{case}.pdlasm": asm}, f"assemblies/{case}.pdlasm", expected, reference=ref)


# --- a declared library ----------------------------------------------------------------------------

BRACKET = """pardl 0.2

part bracket "Shop bracket" {
  meta number="SHOP-12" kind=purchased

  sketch s on plane.XY {
    rect r corner=(-20 mm, -10 mm) w=40 mm h=20 mm
  }
  extrude body from s.r distance=6 mm

  connector top origin=(0 mm, 0 mm, 6 mm) z=+Z
}
"""

KIT = """pardl 0.2

assembly kit "Bracket with its screw" {
  instance bracket = part("parts/bracket.pdlprt")
  instance screw = part("lib:std/iso4762.pdlprt") config=m6x20

  ground bracket

  mate screw_on fastened(screw.head_seat, bracket.top)
}
"""

DECLARED = """pardl 0.2

assembly lib_declared "A bundle that declares a library of its own" {
  instance kit = assembly("lib:shop/kit.pdlasm")
  instance kit2 = assembly("lib:shop/kit.pdlasm") at=(60 mm, 0 mm, 0 mm)

  ground kit
  ground kit2
}
"""


def declared_case():
    case = "lib_declared"
    files = {"assemblies/lib_declared.pdlasm": DECLARED, "vendor/shop/kit.pdlasm": KIT,
             "vendor/shop/parts/bracket.pdlprt": BRACKET}
    std = open(os.path.join(LIB, "iso4762.pdlprt")).read()
    lock = lock_text({"assemblies/lib_declared.pdlasm": DECLARED, "lib:shop/kit.pdlasm": KIT,
                      "lib:shop/parts/bracket.pdlprt": BRACKET, "lib:std/iso4762.pdlprt": std})
    ident = {"x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "z": [0.0, 0.0, 1.0]}
    inst = {}
    for top, x in (("kit", 0.0), ("kit2", 60.0)):
        inst[top] = {"file": "lib:shop/kit.pdlasm", "config": None, "origin_mm": [x, 0.0, 0.0], **ident}
        inst[f"{top}.bracket"] = {"file": "lib:shop/parts/bracket.pdlprt", "config": None,
                                  "origin_mm": [x, 0.0, 0.0], **ident}
        inst[f"{top}.screw"] = {"file": "lib:std/iso4762.pdlprt", "config": "m6x20",
                                "origin_mm": [x, 0.0, 6.0], **ident}
    expected = {
        "note": "`[libraries]` declares `shop` (a directory inside the bundle here; it may lie anywhere). "
                "The library's assembly reaches its bracket by a relative path and a screw by `lib:std/`, "
                "which resolves to the shipped standard library. bundle.lock lists the library files "
                "under `lib:` keys and must be written byte for byte.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "lock_written": True,
    }
    bundle(case, files, "assemblies/lib_declared.pdlasm", expected)
    d = os.path.join(ROOT, case)
    with open(os.path.join(d, "bundle.toml"), "a") as fh:
        fh.write('\n[libraries]\nshop = "vendor/shop"\n')
    write(os.path.join(d, "bundle.lock"), lock)


def error_cases():
    for case, path, note in (
        ("asm_err_lib_undeclared", "lib:acme/bracket.pdlprt",
         "A `lib:` path names a library the bundle does not declare (only `std` needs no declaration)."),
        ("asm_err_lib_escape", "lib:std/../iso4762.pdlprt",
         "A `lib:` path leaves the library's root."),
    ):
        asm = (f'pardl 0.2\n\nassembly {case} "Invalid" {{\n  instance a = part("{path}")\n\n  ground a\n}}\n')
        bundle(case, {f"assemblies/{case}.pdlasm": asm}, f"assemblies/{case}.pdlasm",
               {"note": note, "codes": ["E6002"], "fails": True})


def main():
    # the family files are this generator's; materials.toml belongs to gen_materials.py
    if os.path.isdir(LIB):
        for f in os.listdir(LIB):
            if f.endswith(".pdlprt"):
                os.remove(os.path.join(LIB, f))
    profiles.check_all()
    write(os.path.join(LIB, "profiles.toml"), profiles.toml_text())
    for f in FAMILIES:
        write(os.path.join(LIB, f"{f.stem}.pdlprt"), f.source())
        # every configuration is a distinct item with a distinct name and designation
        assert len({n for n, _, _ in f.items}) == len(f.items)
        assert f.default in {n for n, _, _ in f.items}
    write(os.path.join(LIB, "README.md"), readme() + profiles.readme_text())
    print("wrote library/std")
    for f in FAMILIES:
        family_case(f)
    declared_case()
    error_cases()


if __name__ == "__main__":
    main()
