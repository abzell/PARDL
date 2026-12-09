#!/usr/bin/env python3
"""Material properties and material libraries (spec/materials.md; issue #10; ADR 0036).

Writes the standard material library `library/std/materials.toml` from the table below, then the
cases:

- `mat_units`: every property on the statement, written in units of several systems (lb/in^3, ksi,
  N/mm^2, K^-1, W/mm/K) and one from a parameter.
- `mat_std`: a material taken whole from `lib:std/materials.toml`.
- `mat_override`: a standard material with two values replaced on the statement.
- `mat_bundle_library`: a library of the bundle, reached by a relative path, with values in psi,
  g/cm^3 and kN/mm^2; its `bundle.lock` lists the library (`lock_written`).
- `mat_err_*`: E2306 (a name not in the library), E2305 (a negative modulus; Poisson's ratio of 0.5;
  `uts` below `yield`; a length for a modulus; a number for `standard`), E5001 (an unknown argument),
  E6002 (a missing library), E2307 (an unknown key; another `format`; a value of the wrong unit; a
  value without a unit), E5001 (a property argument under a 0.1 header), E0103 (a pressure unit
  under a 0.1 header).

The expected values are computed here, independently of any tool: a small reader of PARDL unit
literals (spec/units.md, spec/lexical.md) converts every value to the canonical units (mm, kg, s, K,
rad) and then to the units a tool reports (spec/materials.md § What a tool reports). The library is
read back with Python's TOML reader and checked against the rules of the statement.

Usage: python3 corpus/tools/gen_materials.py   (no build123d)
"""
import json
import math
import os
import re
import shutil
import sys
import tomllib

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT, write  # noqa: E402
from gen_assemblies import source_hash  # noqa: E402

STD = os.path.join(ROOT, "..", "library", "std", "materials.toml")

# --- units (spec/units.md): name -> (factor to canonical, exponents of L, M, A, T, Θ) ----------------

LBF_N = 0.45359237 * 9.80665          # newtons in a pound-force
PSI = LBF_N * 1000 / 25.4 ** 2        # kg/(mm·s^2) in a psi
UNITS = {
    "mm": (1.0, (1, 0, 0, 0, 0)), "cm": (10.0, (1, 0, 0, 0, 0)), "m": (1000.0, (1, 0, 0, 0, 0)),
    "in": (25.4, (1, 0, 0, 0, 0)), "ft": (304.8, (1, 0, 0, 0, 0)),
    "deg": (math.pi / 180, (0, 0, 1, 0, 0)), "rad": (1.0, (0, 0, 1, 0, 0)),
    "kg": (1.0, (0, 1, 0, 0, 0)), "g": (1e-3, (0, 1, 0, 0, 0)), "lb": (0.45359237, (0, 1, 0, 0, 0)),
    "s": (1.0, (0, 0, 0, 1, 0)), "K": (1.0, (0, 0, 0, 0, 1)),
    "N": (1e3, (1, 1, 0, -2, 0)), "kN": (1e6, (1, 1, 0, -2, 0)),
    "Pa": (1e-3, (-1, 1, 0, -2, 0)), "kPa": (1.0, (-1, 1, 0, -2, 0)),
    "MPa": (1e3, (-1, 1, 0, -2, 0)), "GPa": (1e6, (-1, 1, 0, -2, 0)),
    "psi": (PSI, (-1, 1, 0, -2, 0)), "ksi": (PSI * 1000, (-1, 1, 0, -2, 0)),
    "J": (1e6, (2, 1, 0, -2, 0)), "W": (1e6, (2, 1, 0, -3, 0)),
}
assert abs(PSI * 1000 - 6894.757293168361) < 1e-9  # the Pa per psi of spec/units.md
NEW_UNITS = {"s", "K", "N", "kN", "Pa", "kPa", "MPa", "GPa", "psi", "ksi", "J", "W"}

DENSITY = (-3, 1, 0, 0, 0)
PRESSURE = (-1, 1, 0, -2, 0)
EXPANSION = (0, 0, 0, 0, -1)
CONDUCTIVITY = (1, 1, 0, -3, -1)
# property -> (dimension, factor from canonical to the reported unit, reported key)
PROPS = {
    "density": (DENSITY, 1e9, "density_kg_m3"),
    "youngs": (PRESSURE, 1e-3, "youngs_mpa"),
    "yield": (PRESSURE, 1e-3, "yield_mpa"),
    "uts": (PRESSURE, 1e-3, "uts_mpa"),
    "thermal_expansion": (EXPANSION, 1.0, "thermal_expansion_per_k"),
    "conductivity": (CONDUCTIVITY, 1e-3, "conductivity_w_mk"),
}
ORDER = ["density", "youngs", "poisson", "yield", "uts", "thermal_expansion", "conductivity",
         "standard", "finish"]
REPORTED = {"density": "density_kg_m3", "youngs": "youngs_mpa", "poisson": "poisson",
            "yield": "yield_mpa", "uts": "uts_mpa", "thermal_expansion": "thermal_expansion_per_k",
            "conductivity": "conductivity_w_mk", "standard": "standard", "finish": "finish"}

LITERAL = re.compile(r"^(\d+(?:\.\d+)?(?:e-?\d+)?) ([A-Za-z]+(?:\^-?\d+)?(?:[*/][A-Za-z]+(?:\^-?\d+)?)*)$")


def quantity(text):
    """(canonical value, dimension) of a literal `<number> <unit>`, or None if it is not one."""
    m = LITERAL.match(text)
    if not m:
        return None
    value, dim = float(m.group(1)), [0] * 5
    for i, term in enumerate(re.split(r"([*/])", m.group(2))):
        if i % 2:
            continue
        sign = -1 if i and re.split(r"([*/])", m.group(2))[i - 1] == "/" else 1
        name, _, exp = term.partition("^")
        if name not in UNITS:
            return None
        factor, d = UNITS[name]
        e = sign * (int(exp) if exp else 1)
        value *= factor ** e
        dim = [a + e * b for a, b in zip(dim, d)]
    return value, tuple(dim)


assert quantity("1 MPa") == (1000.0, PRESSURE)
assert quantity("1 N/mm^2")[1] == PRESSURE and abs(quantity("1 N/mm^2")[0] - 1000) < 1e-12
assert abs(quantity("1 W/m/K")[0] - 1000) < 1e-12 and quantity("1 W/m/K")[1] == CONDUCTIVITY
assert abs(quantity("7.85 g/cm^3")[0] - 7.85e-6) < 1e-18


def check(props):
    """The rules of spec/materials.md § The statement; returns the first property that breaks one."""
    for key, value in props.items():
        if key in PROPS:
            if not isinstance(value, tuple) or value[1] != PROPS[key][0]:
                return key
            v = value[0]
            if key == "thermal_expansion":
                if not math.isfinite(v):
                    return key
            elif not v > 0:
                return key
        elif key == "poisson":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not -1 < value < 0.5:
                return key
        elif key in ("standard", "finish", "source"):
            if not isinstance(value, str):
                return key
        else:
            return key
    if "yield" in props and "uts" in props and props["uts"][0] < props["yield"][0]:
        return "uts"
    return None


def reported(name, props):
    out = {"name": name}
    for key in ORDER:
        if key not in props:
            continue
        v = props[key]
        out[REPORTED[key]] = v[0] * PROPS[key][1] if key in PROPS else v
    return out


# --- the standard material library ----------------------------------------------------------------

EN1993 = "EN 1993-1-1:2005 3.2.6 (E, poisson, thermal_expansion); EN 1993-1-2:2005 3.4.1.3 (conductivity at 20 °C)"
STD_MATERIALS = [
    ("S235", {"standard": "EN 10025-2", "density": "7850 kg/m^3", "youngs": "210 GPa", "poisson": 0.3,
              "yield": "235 MPa", "uts": "360 MPa", "thermal_expansion": "12e-6 K^-1",
              "conductivity": "53.3 W/m/K",
              "source": "EN 10025-2:2019 Table 7, minimum ReH and Rm for t <= 16 mm; " + EN1993}),
    ("S355", {"standard": "EN 10025-2", "density": "7850 kg/m^3", "youngs": "210 GPa", "poisson": 0.3,
              "yield": "355 MPa", "uts": "470 MPa", "thermal_expansion": "12e-6 K^-1",
              "conductivity": "53.3 W/m/K",
              "source": "EN 10025-2:2019 Table 7, minimum ReH and Rm for t <= 16 mm; " + EN1993}),
    ("C45", {"standard": "EN 10083-2", "density": "7850 kg/m^3", "youngs": "210 GPa", "poisson": 0.3,
             "yield": "340 MPa", "uts": "620 MPa", "thermal_expansion": "11.5e-6 K^-1",
             "conductivity": "50 W/m/K", "finish": "normalized (+N)",
             "source": "EN 10083-2:2006 Table 9, +N, d <= 16 mm (AISI 1045 is the nearest grade); "
                       "elastic and thermal values typical of unalloyed steel"}),
    ("42CrMo4", {"standard": "EN ISO 683-2", "density": "7850 kg/m^3", "youngs": "210 GPa",
                 "poisson": 0.3, "yield": "900 MPa", "uts": "1100 MPa",
                 "thermal_expansion": "11.5e-6 K^-1", "conductivity": "42.6 W/m/K",
                 "finish": "quenched and tempered (+QT)",
                 "source": "EN ISO 683-2:2018, +QT, d <= 16 mm, minimum Re and Rm (AISI 4140 is the "
                           "nearest grade); elastic and thermal values typical of alloy steel"}),
    ("1.4301", {"standard": "EN 10088-2", "density": "7900 kg/m^3", "youngs": "200 GPa", "poisson": 0.3,
                "yield": "230 MPa", "uts": "540 MPa", "thermal_expansion": "16e-6 K^-1",
                "conductivity": "15 W/m/K",
                "source": "EN 10088-2:2014, X5CrNi18-10 cold-rolled strip, minimum Rp0.2 and Rm "
                          "(AISI 304); EN 10088-1:2014 Annex for density, E, thermal_expansion "
                          "(20-100 °C) and conductivity"}),
    ("1.4401", {"standard": "EN 10088-2", "density": "8000 kg/m^3", "youngs": "200 GPa", "poisson": 0.3,
                "yield": "240 MPa", "uts": "530 MPa", "thermal_expansion": "16e-6 K^-1",
                "conductivity": "15 W/m/K",
                "source": "EN 10088-2:2014, X5CrNiMo17-12-2 cold-rolled strip, minimum Rp0.2 and Rm "
                          "(AISI 316); EN 10088-1:2014 Annex for density, E, thermal_expansion "
                          "(20-100 °C) and conductivity"}),
    ("EN AW-6061-T6", {"standard": "EN 485-2", "density": "2700 kg/m^3", "youngs": "70 GPa",
                       "poisson": 0.3, "yield": "240 MPa", "uts": "290 MPa",
                       "thermal_expansion": "23e-6 K^-1", "conductivity": "167 W/m/K",
                       "source": "EN 485-2:2016, sheet 0.4 to 1.5 mm, minimum Rp0.2 and Rm; "
                                 "EN 1999-1-1:2007 3.2.5 for density, E, poisson and "
                                 "thermal_expansion; conductivity typical"}),
    ("EN AW-7075-T6", {"standard": "EN 485-2", "density": "2810 kg/m^3", "youngs": "72 GPa",
                       "poisson": 0.33, "yield": "460 MPa", "uts": "540 MPa",
                       "thermal_expansion": "23.4e-6 K^-1", "conductivity": "130 W/m/K",
                       "source": "EN 485-2:2016, sheet 0.4 to 1.5 mm, minimum Rp0.2 and Rm; "
                                 "elastic and thermal values typical"}),
    ("CW614N", {"standard": "EN 12164", "density": "8470 kg/m^3", "youngs": "97 GPa", "poisson": 0.31,
                "yield": "250 MPa", "uts": "430 MPa", "thermal_expansion": "20.9e-6 K^-1",
                "conductivity": "123 W/m/K",
                "source": "EN 12164:2016, CuZn39Pb3 R430 rod, minimum Rm and typical Rp0.2 (UNS C36000 "
                          "is the nearest grade); elastic and thermal values typical"}),
    ("PA66", {"standard": "ISO 16396-1", "density": "1140 kg/m^3", "youngs": "3 GPa", "poisson": 0.39,
              "yield": "80 MPa", "uts": "85 MPa", "thermal_expansion": "80e-6 K^-1",
              "conductivity": "0.25 W/m/K",
              "source": "typical values, dry as moulded, ISO 527-2 at 23 °C; no minimum values"}),
    ("POM", {"standard": "ISO 29988-1", "density": "1410 kg/m^3", "youngs": "2.8 GPa", "poisson": 0.35,
             "yield": "65 MPa", "uts": "65 MPa", "thermal_expansion": "110e-6 K^-1",
             "conductivity": "0.31 W/m/K",
             "source": "typical values of the copolymer, ISO 527-2 at 23 °C; no minimum values"}),
    ("EN-GJL-250", {"standard": "EN 1561", "density": "7200 kg/m^3", "youngs": "110 GPa",
                    "poisson": 0.26, "uts": "250 MPa", "thermal_expansion": "11.7e-6 K^-1",
                    "conductivity": "48.5 W/m/K",
                    "source": "EN 1561:2011 Table 1, minimum Rm (grey iron has no yield point); "
                              "Annex for E, poisson, density, thermal_expansion and conductivity"}),
    ("EN-GJS-400-15", {"standard": "EN 1563", "density": "7100 kg/m^3", "youngs": "169 GPa",
                       "poisson": 0.275, "yield": "250 MPa", "uts": "400 MPa",
                       "thermal_expansion": "12.5e-6 K^-1", "conductivity": "36.2 W/m/K",
                       "source": "EN 1563:2018 Table 1, minimum Rp0.2 and Rm, t <= 30 mm; Annex for E, "
                                 "poisson, density, thermal_expansion and conductivity"}),
]
KEY_ORDER = ["standard", "finish", "density", "youngs", "poisson", "yield", "uts", "thermal_expansion",
             "conductivity", "source"]


def toml_value(v):
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    return repr(v)


def library_text(materials, head, fmt="0.2"):
    lines = head + [f'format = "{fmt}"']
    for name, entry in materials:
        lines += ["", f"[materials.{json.dumps(name)}]"]
        lines += [f"{k} = {toml_value(entry[k])}" for k in KEY_ORDER if k in entry]
        lines += [f"{k} = {toml_value(v)}" for k, v in entry.items() if k not in KEY_ORDER]
    return "\n".join(lines) + "\n"


def read_library(text):
    """The library's materials as {name: props}, or the first fault: (material, key)."""
    doc = tomllib.loads(text)
    if doc.get("format") != "0.2" or set(doc) != {"format", "materials"}:
        return None, ("", "format")
    out = {}
    for name, entry in doc["materials"].items():
        props = {}
        for k, v in entry.items():
            if k in PROPS:
                q = quantity(v) if isinstance(v, str) else None
                if q is None:
                    return None, (name, k)
                props[k] = q
            elif k in ("poisson", "standard", "finish", "source"):
                props[k] = v
            else:
                return None, (name, k)
        bad = check(props)
        if bad:
            return None, (name, bad)
        props.pop("source", None)
        out[name] = props
    return out, None


STD_TEXT = library_text(STD_MATERIALS, [
    "# The PARDL standard material library (spec/materials.md § The standard material library).",
    "# Generated by corpus/tools/gen_materials.py; never edit by hand. Strengths are minimum values of",
    "# the cited standard where it gives them; the values are for design and exchange, not a substitute",
    "# for a material certificate.",
])
std, fault = read_library(STD_TEXT)
assert fault is None, fault
assert list(std) == [n for n, _ in STD_MATERIALS]
write(STD, STD_TEXT)
print("wrote library/std/materials.toml,", len(std), "materials")

# --- cases ----------------------------------------------------------------------------------------

SKETCH = (
    "  sketch s on plane.XY {\n"
    "    rect plate corner=(0 mm, 0 mm) w=40 mm h=20 mm\n"
    "    constrain fix(plate.bottom_left)\n"
    "  }\n"
)
CASES = []


def part(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}{SKETCH}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    return d


def emit(name, text, expected, files=None, entry_toml=False):
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    for path, data in (files or {}).items():
        write(os.path.join(d, path), data)
    if entry_toml:
        write(os.path.join(d, "bundle.toml"),
              f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\n'
              'license = "Apache-2.0"\n')
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2, ensure_ascii=False) + "\n")
    CASES.append(name)
    print("wrote", name)


def material_line(text):
    hits = [i + 1 for i, line in enumerate(text.split("\n")) if line.startswith("  material ")]
    assert len(hits) == 1, hits
    return hits[0]


def valid(name, title, body, props, mat_name, note, files=None, lock=False):
    text = part(name, title, body)
    assert check(props) is None, (name, check(props))
    expected = {"codes": [], "dof": 0, "material": reported(mat_name, props), "note": note}
    if lock:
        lock_files = {f"parts/{name}.pdlprt": source_hash(text)}
        for path, data in files.items():
            if path != "bundle.lock":
                lock_files[path] = "sha256:" + __import__("hashlib").sha256(data.encode()).hexdigest()
        files = dict(files, **{"bundle.lock": 'format = "0.1"\n\n[files]\n' + "".join(
            f'"{k}" = "{lock_files[k]}"\n' for k in sorted(lock_files, key=lambda k: k.encode()))})
        expected["lock_written"] = True
    emit(name, text, expected, files, entry_toml=files is not None)


def invalid(name, title, body, code, note, files=None, version="0.2", at=None):
    text = part(name, title, body, version)
    line = material_line(text) if at is None else [
        i + 1 for i, t in enumerate(text.split("\n")) if at in t][0]
    expected = {"codes": [code], "lines": [line], "fails": True, "note": note}
    emit(name, text, expected, files, entry_toml=files is not None)


def q(text):
    v = quantity(text)
    assert v is not None, text
    return v


# mat_units: every property, units of several systems, one from a parameter
props = {"density": q("0.284 lb/in^3"), "youngs": q("29000 ksi"), "poisson": 0.29, "yield": q("45 ksi"),
         "uts": q("565 N/mm^2"), "thermal_expansion": q("6.4e-6 K^-1"),
         "conductivity": q("0.0498 W/mm/K"), "standard": "ASTM A29", "finish": "black oxide"}
valid("mat_units", "Material properties in several units",
      "  param e = 29000 ksi\n"
      '  material "AISI 1045" density=0.284 lb/in^3 youngs=e poisson=0.29 yield=45 ksi uts=565 N/mm^2 '
      'thermal_expansion=6.4e-6 K^-1 conductivity=0.0498 W/mm/K standard="ASTM A29" '
      'finish="black oxide"\n',
      props, "AISI 1045",
      "Every property on the statement, in US customary and SI units (ksi, lb/in^3, N/mm^2, K^-1, "
      "W/mm/K), the modulus from a parameter; reported in kg/m^3, MPa, 1/K and W/(m·K) "
      "(spec/materials.md).")
assert abs(reported("x", props)["youngs_mpa"] - 29000 * 6.894757293168361) < 1e-6

# mat_std: a standard material taken whole
valid("mat_std", "A standard material", '  material "S355" library="lib:std/materials.toml"\n',
      std["S355"], "S355",
      "Every property from the standard material library, reached as lib:std/ without declaring std "
      "(spec/materials.md § The standard material library).")

# mat_override: the statement replaces two values of the library entry
props = dict(std["EN AW-6061-T6"], **{"yield": q("276 MPa"), "finish": "anodized"})
valid("mat_override", "A standard material with two values replaced",
      '  material "EN AW-6061-T6" library="lib:std/materials.toml" yield=276 MPa finish="anodized"\n',
      props, "EN AW-6061-T6",
      "The statement's yield and finish replace the library's; the other properties are the "
      "library's (spec/materials.md § Material libraries, Precedence).")

# mat_bundle_library: a library of the bundle, by a relative path, with the lock
SHOP = [
    ("Shop 4140", {"standard": "ASTM A29", "finish": "black oxide", "density": "7.85 g/cm^3",
                   "youngs": "29700 ksi", "poisson": 0.29, "yield": "95000 psi", "uts": "1.02 kN/mm^2",
                   "thermal_expansion": "12.3e-6 K^-1", "conductivity": "42.6 W/m/K",
                   "source": "the shop's supplier certificates"}),
    ("Shop nylon", {"density": "1140 kg/m^3", "youngs": "3 GPa", "poisson": 0, "uts": "80 MPa"}),
]
SHOP_TEXT = library_text(SHOP, ["# The shop's own materials."])
shop, fault = read_library(SHOP_TEXT)
assert fault is None, fault
valid("mat_bundle_library", "A material from a library of the bundle",
      '  material "Shop 4140" library="../materials/shop.toml"\n', shop["Shop 4140"], "Shop 4140",
      "A library of the bundle, reached relative to the part's file, with values in g/cm^3, ksi, psi "
      "and kN/mm^2. bundle.lock lists the library by the SHA-256 of its bytes beside the part "
      "(spec/materials.md § Material libraries; spec/assembly.md § Version lock).",
      files={"materials/shop.toml": SHOP_TEXT, "bundle.lock": ""}, lock=True)

# errors on the statement
invalid("mat_err_unknown", "A material that is not in the library",
        '  material "S275" library="lib:std/materials.toml"\n', "E2306",
        "S275 is not in the standard material library; the message lists the nearest names (S235, "
        "S355).")
invalid("mat_err_youngs", "A negative modulus", '  material "S235" youngs=-210 GPa\n', "E2305",
        "Young's modulus is positive (spec/materials.md § The statement).")
invalid("mat_err_poisson", "Poisson's ratio of 0.5", '  material "S235" poisson=0.5\n', "E2305",
        "Poisson's ratio is less than 0.5 (spec/materials.md § The statement).")
invalid("mat_err_uts", "An ultimate strength below the yield strength",
        '  material "S235" yield=235 MPa uts=200 MPa\n', "E2305",
        "uts is not less than yield (spec/materials.md § The statement).")
invalid("mat_err_dimension", "A length for a modulus", '  material "S235" youngs=210 mm\n', "E2305",
        "youngs is a pressure (spec/materials.md § The statement).")
invalid("mat_err_standard", "A number for a standard", '  material "S235" standard=10025\n', "E2305",
        "standard is a string (spec/materials.md § The statement).")
invalid("mat_err_override", "A replaced value that breaks a rule with the library's",
        '  material "S235" library="lib:std/materials.toml" yield=400 MPa\n', "E2305",
        "The library's uts (360 MPa) is below the statement's yield: the rules apply to the resulting "
        "properties (spec/materials.md § Material libraries, Precedence).")
invalid("mat_err_argument", "An unknown argument", '  material "S235" hardness=120\n', "E5001",
        "hardness is not an argument of material (spec/materials.md § The statement).")
invalid("mat_err_missing_library", "A library that does not exist",
        '  material "S235" library="../materials/none.toml"\n', "E6002",
        "The library file does not exist (spec/materials.md § Material libraries).",
        files={})
assert check(dict(std["S235"], **{"yield": q("400 MPa")})) == "uts"

# errors in a library of the bundle
for name, title, lib, note in [
    ("mat_err_library_key", "A library with an unknown key",
     library_text([("Shop steel", {"density": "7850 kg/m^3", "hardness": "120 HB"})], []),
     "hardness is not a key of a material in a library (spec/materials.md § Material libraries)."),
    ("mat_err_library_format", "A library of another format",
     library_text([("Shop steel", {"density": "7850 kg/m^3"})], [], fmt="0.1"),
     "A material library's format is \"0.2\"."),
    ("mat_err_library_unit", "A library value of the wrong dimension",
     library_text([("Shop steel", {"density": "7850 MPa"})], []),
     "A density in MPa: a value of the wrong unit is E2307, naming the library, material and key."),
    ("mat_err_library_number", "A library value without a unit",
     library_text([("Shop steel", {"density": 7850})], []),
     "A quantity in a library is a string with its unit; a bare number is E2307."),
]:
    try:
        _, fault = read_library(lib)
    except tomllib.TOMLDecodeError:
        fault = ("", "toml")
    assert fault is not None, name
    invalid(name, title, '  material "Shop steel" library="../materials/shop.toml"\n', "E2307",
            note, files={"materials/shop.toml": lib})

# version gating: the new arguments and units need format 0.2
invalid("mat_err_version", "A property argument under a 0.1 header",
        '  material "S235" density=7.85 g/cm^3 standard="EN 10025-2"\n', "E5001",
        "Under a 0.1 header density= is the only argument of material, so standard= is unknown "
        "(spec/materials.md § The statement).", version="0.1")
invalid("mat_err_unit_version", "A pressure unit under a 0.1 header",
        '  param p = 3 MPa\n  material "S235" density=7.85 g/cm^3\n', "E0103",
        "Under a 0.1 header MPa is not a unit; the units of spec/units.md § Units for material "
        "properties require format 0.2.", version="0.1", at="param p")

print(f"{len(CASES)} cases")
