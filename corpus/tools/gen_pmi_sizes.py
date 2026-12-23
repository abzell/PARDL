#!/usr/bin/env python3
"""Corpus cases for sizes, angles, tolerance classes and fits (spec/pmi.md): pmi_sizes, pmi_classes,
asm_fit and their invalid cases.

The limits come from spec/tables/tolerances.toml through the rules of spec/pmi.md § Tolerance classes,
coded here once. Before any case is written the generator checks them two ways: every class of the
preferred fits that the table covers, in every size range up to 120 mm, against the values published
for them (the limits-and-fits table of Wikipedia's "Engineering fit", which has one known misprint),
and the whole table against the formulas of ISO 286-1 for the grades and the fundamental deviations
(within the rounding the standard applies). The standard grades are also compared value by value with
the table of Wikipedia's "IT Grade".

The measures (diameters, widths, angles, whether a feature is internal) are computed from the
independent build123d model of each part: the radii and axes of its cylinders, and the planes and
outward normals of its planar faces, found by position, never by the names the cases expect.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_pmi_sizes.py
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
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402

with open(os.path.join(ROOT, "..", "spec", "tables", "tolerances.toml"), "rb") as f:
    TABLE = tomllib.load(f)
GRADES = TABLE["iso_286"]["grades"]
SHAFTS = TABLE["iso_286"]["shafts"]
GENERAL = TABLE["iso_2768_1"]["linear"]
assert TABLE["version"] == 1


# --- ISO 286: the rules of spec/pmi.md § Tolerance classes ------------------------------------------

def row(ranges, d):
    """The index of the range that holds nominal size d: over the previous end, up to its own."""
    for i, top in enumerate(ranges):
        if d <= top:
            return i
    return None


def it(grade, d):
    return GRADES[f"IT{grade}"][row(GRADES["ranges"], d)]


def shaft_value(letter, d):
    return SHAFTS[letter][row(SHAFTS["ranges"], d)]


SHAFT_ES = "cdefgh"
SHAFT_EI = ("k", "m", "n", "p", "r", "s")


def deviations(cls, d, internal):
    """(upper, lower) deviation in micrometres, or None where spec/pmi.md says E7008."""
    m = re.fullmatch(r"([A-Za-z]{1,2})([0-9]{1,2})", cls)
    if not m or not 0 < d <= 500:
        return None
    letters, grade = m.group(1), int(m.group(2))
    if not 1 <= grade <= 18 or str(grade) != m.group(2):
        return None
    hole = letters.isupper()
    if not hole and not letters.islower():
        return None
    if hole != internal:
        return None
    t = it(grade, d)
    low = letters.lower()
    if not hole:
        if low in SHAFT_ES:
            es = shaft_value(low, d)
            return es, es - t
        if low == "js":
            return t / 2, -t / 2
        if low == "k":
            ei = shaft_value("k", d) if 4 <= grade <= 7 else 0
            return ei + t, ei
        if low in SHAFT_EI:
            ei = shaft_value(low, d)
            return ei + t, ei
        return None
    if low in SHAFT_ES:
        ei = -shaft_value(low, d)
        return ei + t, ei
    if low == "js":
        return t / 2, -t / 2
    delta = 0 if d <= 3 or grade < 2 else it(grade, d) - it(grade - 1, d)
    if low in ("k", "m", "n") and 3 <= grade <= 8:
        es = -shaft_value(low, d) + delta
    elif low == "n" and 9 <= grade <= 18:
        es = -shaft_value("n", d) if d <= 3 else 0
    elif low in ("p", "r", "s") and 3 <= grade <= 7:
        es = -shaft_value(low, d) + delta
    elif low in ("p", "r", "s") and 8 <= grade <= 18:
        es = -shaft_value(low, d)
    else:
        return None
    return es, es - t


def general(cls, d):
    for lo, hi, v in GENERAL[cls]:
        if (lo <= d if lo == 0.5 else lo < d) and d <= hi:
            return v
    return None


# --- check 1: the preferred fits as published (Engineering fit, Wikipedia), deviations in um --------

PUBLISHED = {
    "c11": [(0, 3, -60, -120), (3, 6, -70, -145), (6, 10, -80, -205), (10, 18, -95, -205), (18, 30, -110, -240),
            (30, 40, -120, -280), (40, 50, -130, -290), (50, 65, -140, -330), (65, 80, -150, -340),
            (80, 100, -170, -390), (100, 120, -180, -400)],
    "d9": [(0, 3, -20, -45), (3, 6, -30, -60), (6, 10, -40, -76), (10, 18, -50, -93), (18, 30, -65, -117),
           (30, 50, -80, -142), (50, 80, -100, -174), (80, 120, -120, -207)],
    "f7": [(0, 3, -6, -16), (3, 6, -10, -22), (6, 10, -13, -28), (10, 18, -16, -34), (18, 30, -20, -41),
           (30, 50, -25, -50), (50, 80, -30, -60), (80, 120, -36, -71)],
    "g6": [(0, 3, -2, -8), (3, 6, -4, -12), (6, 10, -5, -14), (10, 18, -6, -17), (18, 30, -7, -20),
           (30, 50, -9, -25), (50, 80, -10, -29), (80, 120, -12, -34)],
    "h6": [(0, 3, 0, -6), (3, 6, 0, -8), (6, 10, 0, -9), (10, 18, 0, -11), (18, 30, 0, -13), (30, 50, 0, -16),
           (50, 80, 0, -19), (80, 120, 0, -22)],
    "h7": [(0, 3, 0, -10), (3, 6, 0, -12), (6, 10, 0, -15), (10, 18, 0, -18), (18, 30, 0, -21),
           (30, 50, 0, -25), (50, 80, 0, -30), (80, 120, 0, -35)],
    "h9": [(0, 3, 0, -25), (3, 6, 0, -30), (6, 10, 0, -36), (10, 18, 0, -43), (18, 30, 0, -52),
           (30, 50, 0, -62), (50, 80, 0, -74), (80, 120, 0, -87)],
    "h11": [(0, 3, 0, -60), (3, 6, 0, -75), (6, 10, 0, -90), (10, 18, 0, -110), (18, 30, 0, -130),
            (30, 50, 0, -160), (50, 80, 0, -190), (80, 120, 0, -220)],
    "k6": [(0, 3, 6, 0), (3, 6, 9, 1), (6, 10, 10, 1), (10, 18, 12, 1), (18, 30, 15, 2), (30, 50, 18, 2),
           (50, 80, 21, 2), (80, 120, 25, 3)],
    "n6": [(0, 3, 10, 4), (3, 6, 16, 8), (6, 10, 19, 10), (10, 18, 23, 12), (18, 30, 28, 15), (30, 50, 33, 17),
           (50, 80, 39, 20), (80, 120, 45, 23)],
    "p6": [(0, 3, 12, 6), (3, 6, 20, 12), (6, 10, 24, 15), (10, 18, 29, 18), (18, 30, 35, 22), (30, 50, 42, 26),
           (50, 80, 51, 32), (80, 120, 59, 37)],
    "s6": [(0, 3, 20, 14), (3, 6, 27, 19), (6, 10, 32, 23), (10, 18, 39, 28), (18, 30, 48, 35), (30, 50, 59, 43),
           (50, 65, 72, 53), (65, 80, 78, 59), (80, 100, 93, 71), (100, 120, 101, 79)],
    "C11": [(0, 3, 120, 60), (3, 6, 145, 70), (6, 10, 170, 80), (10, 18, 205, 95), (18, 30, 240, 110),
            (30, 40, 280, 120), (40, 50, 290, 130), (50, 65, 330, 140), (65, 80, 340, 150), (80, 100, 390, 170),
            (100, 120, 400, 180)],
    "D9": [(0, 3, 45, 20), (3, 6, 60, 30), (6, 10, 76, 40), (10, 18, 93, 50), (18, 30, 117, 65), (30, 50, 142, 80),
           (50, 80, 174, 100), (80, 120, 207, 120)],
    "F8": [(0, 3, 20, 6), (3, 6, 28, 10), (6, 10, 35, 13), (10, 18, 43, 16), (18, 30, 53, 20), (30, 50, 64, 25),
           (50, 80, 76, 30), (80, 120, 90, 36)],
    "G7": [(0, 3, 12, 2), (3, 6, 16, 4), (6, 10, 20, 5), (10, 18, 24, 6), (18, 30, 28, 7), (30, 50, 34, 9),
           (50, 80, 40, 10), (80, 120, 47, 12)],
    "H7": [(0, 3, 10, 0), (3, 6, 12, 0), (6, 10, 15, 0), (10, 18, 18, 0), (18, 30, 21, 0), (30, 50, 25, 0),
           (50, 80, 30, 0), (80, 120, 35, 0)],
    "H8": [(0, 3, 14, 0), (3, 6, 18, 0), (6, 10, 22, 0), (10, 18, 27, 0), (18, 30, 33, 0), (30, 50, 39, 0),
           (50, 80, 46, 0), (80, 120, 54, 0)],
    "H9": [(0, 3, 25, 0), (3, 6, 30, 0), (6, 10, 36, 0), (10, 18, 43, 0), (18, 30, 52, 0), (30, 50, 62, 0),
           (50, 80, 74, 0), (80, 120, 87, 0)],
    "H11": [(0, 3, 60, 0), (3, 6, 75, 0), (6, 10, 90, 0), (10, 18, 110, 0), (18, 30, 130, 0), (30, 50, 160, 0),
            (50, 80, 190, 0), (80, 120, 220, 0)],
    "K7": [(0, 3, 0, -10), (3, 6, 3, -9), (6, 10, 5, -10), (10, 18, 6, -12), (18, 30, 6, -15), (30, 50, 7, -18),
           (50, 80, 9, -21), (80, 120, 10, -25)],
    "N7": [(0, 3, -4, -14), (3, 6, -4, -16), (6, 10, -4, -19), (10, 18, -5, -23), (18, 30, -7, -28),
           (30, 50, -8, -33), (50, 80, -9, -39), (80, 120, -10, -45)],
    "P7": [(0, 3, -6, -16), (3, 6, -8, -20), (6, 10, -9, -24), (10, 18, -11, -29), (18, 30, -14, -35),
           (30, 50, -17, -42), (50, 80, -21, -51), (80, 120, -24, -59)],
    "S7": [(0, 3, -14, -24), (3, 6, -15, -27), (6, 10, -17, -32), (10, 18, -21, -39), (18, 30, -27, -48),
           (30, 50, -34, -59), (50, 65, -42, -72), (65, 80, -48, -78), (80, 100, -58, -93), (100, 120, -66, -101)],
}
# The published c11 row gives -205 um for the range 6 to 10 mm, the value of 10 to 18 mm; -80 - IT11 is
# -170, which C11 in the same table confirms (+170). The table here is checked against the corrected value.
MISPRINTS = {("c11", 6): (-80, -170)}


def check_published():
    n = 0
    for cls, rows in PUBLISHED.items():
        for lo, hi, up, low in rows:
            want = MISPRINTS.get((cls, lo), (up, low))
            for d in (hi, (lo + hi) / 2):   # the range's end and a size inside it
                got = deviations(cls, d, cls[0].isupper())
                assert got is not None and abs(got[0] - want[0]) < 1e-9 and abs(got[1] - want[1]) < 1e-9, \
                    (cls, d, got, want)
                n += 1
    c11, C11 = deviations("c11", 8, False), deviations("C11", 8, True)
    assert (c11[0], c11[1]) == (-C11[1], -C11[0]), (c11, C11)
    return n


# --- check 2: the IT table of Wikipedia's "IT Grade", IT1 to IT18, ranges up to 500 mm ---------------

PUBLISHED_IT = """
0.8 1.2 2 3 4 6 10 14 25 40 60 100 140 250 400 600 1000 1400
1 1.5 2.5 4 5 8 12 18 30 48 75 120 180 300 480 750 1200 1800
1 1.5 2.5 4 6 9 15 22 36 58 90 150 220 360 580 900 1500 2200
1.2 2 3 5 8 11 18 27 43 70 110 180 270 430 700 1100 1800 2700
1.5 2.5 4 6 9 13 21 33 52 84 130 210 330 520 840 1300 2100 3300
1.5 2.5 4 7 11 16 25 39 62 100 160 250 390 620 1000 1600 2500 3900
2 3 5 8 13 19 30 46 74 120 190 300 460 740 1200 1900 3000 4600
2.5 4 6 10 15 22 35 54 87 140 220 350 540 870 1400 2200 3500 5400
3.5 5 8 12 18 25 40 63 100 160 250 400 630 1000 1600 2500 4000 6300
4.5 7 10 14 20 29 46 72 115 185 290 460 720 1150 1850 2900 4600 7200
6 8 12 16 23 32 52 81 130 210 320 520 810 1300 2100 3200 5200 8100
7 9 13 18 25 36 57 89 140 230 360 570 890 1400 2300 3600 5700 8900
8 10 15 20 27 40 63 97 155 250 400 630 970 1550 2500 4000 6300 9700
"""


def check_it():
    rows = [[float(x) for x in line.split()] for line in PUBLISHED_IT.strip().splitlines()]
    assert GRADES["ranges"] == [3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500]
    for i, r in enumerate(rows):
        for g in range(1, 19):
            assert GRADES[f"IT{g}"][i] == r[g - 1], (g, GRADES["ranges"][i], GRADES[f"IT{g}"][i], r[g - 1])


# --- check 3: the formulas of ISO 286-1 (the standard rounds their values) ---------------------------

def mean(lo, hi):
    return math.sqrt(max(lo, 1) * hi)


def check_formulas():
    ends = GRADES["ranges"]
    factors = [7, 10, 16, 25, 40, 64, 100, 160, 250, 400, 640, 1000, 1600, 2500]
    for i, hi in enumerate(ends):
        d = mean(ends[i - 1] if i else 0, hi)
        unit = 0.45 * d ** (1 / 3) + 0.001 * d
        for g, k in zip(range(5, 19), factors):
            v = GRADES[f"IT{g}"][i]
            # up to 3 mm the standard sets the grades by convention, not by the formula (+15 %)
            assert abs(v - k * unit) <= (0.16 if hi <= 3 else 0.1) * k * unit, (g, hi, v, k * unit)
        it1 = 0.8 + 0.02 * d
        for g in range(1, 5):
            f = it1 * (GRADES["IT5"][i] / it1) ** ((g - 1) / 4)
            assert abs(GRADES[f"IT{g}"][i] - f) <= 0.2 * f + 0.3, (g, hi, GRADES[f"IT{g}"][i], f)
    s_ends = SHAFTS["ranges"]

    def main(d):   # the main range of a size, for the letters whose value does not change in sub-ranges
        i = row(ends, d)
        return mean(ends[i - 1] if i else 0, ends[i])

    for i, hi in enumerate(s_ends):
        lo = s_ends[i - 1] if i else 0
        sub, d = mean(lo, hi), main(hi)
        t6, t7, t8 = it(6, hi), it(7, hi), it(8, hi)
        p = SHAFTS["p"][i]
        want = {
            "c": 52 * sub ** 0.2 if hi <= 40 else 95 + 0.8 * sub,
            "d": 16 * d ** 0.44, "e": 11 * d ** 0.41, "f": 5.5 * d ** 0.41, "g": 2.5 * d ** 0.34,
            "k": 0.6 * d ** (1 / 3), "n": 5 * d ** 0.34,
        }
        for letter, w in want.items():
            v = abs(SHAFTS[letter][i])
            # up to 3 mm the values are set by convention; elsewhere the standard rounds the formulas
            # (c by up to 14 %), so this check finds a wrong or shifted value, not a rounding
            assert hi <= 3 or abs(v - w) <= 0.15 * w + 1.0, (letter, hi, v, w)
        assert SHAFTS["h"][i] == 0
        assert SHAFTS["m"][i] == (2 if hi <= 3 else t7 - t6), ("m", hi)
        assert t7 <= p <= t7 + 5 or hi <= 3, ("p", hi, p, t7)
        s = SHAFTS["s"][i]
        if hi <= 50:
            assert t8 + 1 <= s <= t8 + 4 or hi <= 3, ("s", hi, s, t8)
        else:
            w = t7 + 0.4 * sub
            assert abs(s - w) <= 0.05 * w + 1, ("s", hi, s, w)
        r = SHAFTS["r"][i]
        w = math.sqrt(p * s)
        assert abs(r - w) <= 0.1 * w + 1, ("r", hi, r, w)
    # every letter in the finer ranges keeps one value across each main range, except c, r and s
    for letter in "defghkmnp":
        for i, hi in enumerate(s_ends):
            j = s_ends.index(ends[row(ends, hi)])
            assert SHAFTS[letter][i] == SHAFTS[letter][j], (letter, hi)


def check_rules():
    """Spot values of the hole rules (spec/pmi.md, by hand from the table)."""
    assert deviations("K7", 5, True) == (3, -9)            # -1 + (12 - 8)
    assert deviations("R7", 25, True) == (-20, -41)        # -28 + (21 - 13)
    assert deviations("R7", 10, True) == (-13, -28)        # -19 + (15 - 9), the range up to 10 mm
    assert deviations("N9", 12, True) == (0, -43)
    assert deviations("N9", 2, True) == (-4, -29)
    assert deviations("P9", 10, True) == (-15, -51)
    assert deviations("js6", 4, False) == (4, -4)
    assert deviations("JS8", 100, True) == (27, -27)
    assert deviations("k8", 20, False) == (33, 0)
    for bad in ("Q7", "h7", "K9", "M9", "K2", "H19", "H0", "H07", "Hx", "U7", "Js7"):
        assert deviations(bad, 20, True) is None, bad
    assert deviations("H7", 501, True) is None and deviations("g6", 20, True) is None
    assert general("iso_2768_m".split("_")[-1], 20) == 0.2 and general("v", 3) is None
    assert general("f", 0.5) == 0.05 and general("f", 2001) is None and general("m", 0.4) is None


# --- results -----------------------------------------------------------------------------------------

def size(name, on, measure, internal, nominal, count=1, tol=None, cls=None, envelope=False):
    """A size's result. `tol` is ("pm", v), ("dev", up, low), ("limits", lo, hi) or ("general", g);
    `cls` a class. Deviations in mm."""
    if cls is not None:
        up, low = (x / 1000 for x in deviations(cls, nominal, internal))
        kind = "class"
    elif tol[0] == "pm":
        up, low, kind = tol[1], -tol[1], "pm"
    elif tol[0] == "dev":
        up, low, kind = tol[1], tol[2], "dev"
    elif tol[0] == "limits":
        up, low, kind = tol[2] - nominal, tol[1] - nominal, "limits"
    else:
        v = general(tol[1].split("_")[-1], nominal)
        up, low, kind = v, -v, "general"
    return {"name": name, "kind": "size", "on": on, "measure": measure, "internal": internal, "count": count,
            "nominal_mm": nominal, "upper_mm": up, "lower_mm": low, "min_mm": nominal + low,
            "max_mm": nominal + up, "tolerance": kind, "class": cls, "envelope": envelope}


def angle(name, faces, nominal, up, low, kind):
    return {"name": name, "kind": "angle", "on": {"faces": faces}, "nominal_deg": nominal, "upper_deg": up,
            "lower_deg": low, "min_deg": nominal + low, "max_deg": nominal + up, "tolerance": kind}


# --- the independent geometry ------------------------------------------------------------------------

FACES_CODE = (
    "faces = []\n"
    "for f in shape.faces():\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        c = f.center(CenterOf.MASS)\n"
    "        n = f.normal_at(c)\n"
    "        faces.append({'type': 'plane', 'point': [c.X, c.Y, c.Z], 'normal': [n.X, n.Y, n.Z]})\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        p = f.position_at(0.5, 0.5)\n"
    "        n = f.normal_at(p)\n"
    "        ax = f.axis_of_rotation\n"
    "        faces.append({'type': 'cylinder', 'radius': f.radius, 'point': [p.X, p.Y, p.Z],\n"
    "                      'normal': [n.X, n.Y, n.Z], 'axis': [ax.position.X, ax.position.Y, ax.position.Z,\n"
    "                      ax.direction.X, ax.direction.Y, ax.direction.Z]})\n"
)


def run(ref):
    code = REF_HEAD + ref + "\n" + FACES_CODE + REF_TAIL.replace("print(json.dumps({", "print(json.dumps({'faces': faces, ")
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1]), REF_HEAD + ref + "\n" + REF_TAIL


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def cylinder(faces, x, y):
    """(diameter, internal) of the vertical cylinder whose axis passes through (x, y)."""
    found = [f for f in faces if f["type"] == "cylinder" and abs(f["axis"][0] - x) < 1e-6
             and abs(f["axis"][1] - y) < 1e-6 and abs(abs(f["axis"][5]) - 1) < 1e-9]
    assert found, (x, y)
    radii = {round(f["radius"], 9) for f in found}
    assert len(radii) == 1, radii
    f = found[0]
    to_axis = sub([f["axis"][0], f["axis"][1], f["point"][2]], f["point"])
    return 2 * f["radius"], dot(f["normal"], to_axis) > 0


def planes(faces, pick):
    found = [f for f in faces if f["type"] == "plane" and pick(f)]
    assert found
    return found


def width(a, b):
    """(width, internal) between two sets of faces on parallel planes with opposite normals."""
    na, nb = a[0]["normal"], b[0]["normal"]
    for f in a + b:
        g = na if f in a else nb
        assert abs(dot(f["normal"], g) - 1) < 1e-9
        assert abs(dot(sub(f["point"], (a if f in a else b)[0]["point"]), g)) < 1e-9
    assert abs(dot(na, nb) + 1) < 1e-9
    gap = sub(b[0]["point"], a[0]["point"])
    return abs(dot(gap, na)), dot(na, gap) > 0


def face_angle(a, b):
    c = max(-1.0, min(1.0, dot(a[0]["normal"], b[0]["normal"])))
    return 180 - math.degrees(math.acos(c))


# --- pmi_sizes ---------------------------------------------------------------------------------------

def source(name, title, body, kind="part"):
    return f'pardl 0.2\n\n{kind} {name} "{title}" {{\n{body}}}\n'


def bundle(name, files, entry, expected, reference=None):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "{entry}"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    for path, text in files.items():
        write(os.path.join(d, path), text)
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, reference), indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), reference)
    print("wrote", name)


W, T, BOSS_H, CH = 60.0, 20.0, 10.0, 3.0
R_BOSS = 7.99425               # 16 g6 drawn at the middle of its limits: 16 - 0.0115
BORE, PRESS, BOLT = (15.0, 40.0, 20.0), (15.0, 12.0, 10.0), 6.6
BOLTS = [(28.0, 48.0), (28.0, 12.0)]

BODY = (
    "  param l = 100 mm range(80 mm, 120 mm)\n"
    "  param w = 10 mm range(8 mm, 12 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=l h=60 mm\n  }\n"
    "  extrude base from s.r distance=20 mm\n"
    "  sketch b on base.cap_end {\n    circle c center=(l - 12 mm, 30 mm) r=7.99425 mm\n  }\n"
    "  extrude boss from b.c distance=10 mm\n"
    "  hole bore on=base.cap_end at=(15 mm, 40 mm) d=20 mm end=through_all\n"
    "  hole press on=base.cap_end at=(15 mm, 12 mm) d=10 mm end=through_all\n"
    "  hole bolts on=base.cap_end at=[(28 mm, 48 mm), (28 mm, 12 mm)] d=6.6 mm end=through_all\n"
    "  sketch g on base.cap_end {\n    rect c corner=(l / 2 - w / 2, -1 mm) w=w h=62 mm\n  }\n"
    "  extrude slot from g.c distance=-5 mm op=subtract\n"
    "  chamfer ch edges=[edge(base.cap_start & base.side(s.r.right))] d=3 mm\n"
    "  connector seat origin=base.cap_start z=-Z\n"
)
CH_FACE = "ch.face(base.cap_start & base.side(s.r.right))"
SIZES = (
    "  pmi standard=iso_1101_2017 general=iso_2768_m {\n"
    "    size bore_d on=bore class=\"H7\"\n"
    "    size press_d on=press class=\"R7\" envelope\n"
    "    size pin_d on=boss.side(b.c) nominal=16 mm class=\"g6\"\n"
    "    size slot_w on=[slot.side(g.c.left), slot.side(g.c.right)] class=\"P9\"\n"
    "    size thick on=[base.cap_start, base.cap_end]\n"
    "    size length on=[base.side(s.r.left), base.side(s.r.right)] limits=(l - 0.1 mm, l + 0.1 mm)\n"
    "    size width on=[base.side(s.r.bottom), base.side(s.r.top)] dev=(0 mm, -0.1 mm) envelope\n"
    "    size bolts_d on=bolts pm=0.1 mm\n"
    "    angle square on=[base.cap_start, base.side(s.r.left)] pm=0.5 deg\n"
    f"    angle bevel on=[base.cap_start, {CH_FACE}] dev=(1 deg, 0 deg)\n"
    "  }\n"
)


def plate_ref(l, w):
    x0 = l / 2 - w / 2
    holes = "".join(f"shape = shape - Pos({x}, {y}, {T / 2}) * Cylinder({d / 2}, 40)\n"
                    for x, y, d in (BORE, PRESS) + tuple((x, y, BOLT) for x, y in BOLTS))
    return (
        f"shape = Box({l}, {W}, {T}, align=(Align.MIN, Align.MIN, Align.MIN))\n"
        f"shape = shape + Pos({l - 12}, 30, {T}) * Cylinder({R_BOSS}, {BOSS_H}, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
        + holes
        + f"shape = shape - Pos({x0 + w / 2}, {W / 2}, {T - 2.5}) * Box({w}, {W + 2}, 5)\n"
        + f"shape = shape - Pos({l}, {W / 2}, 0) * Rot(0, 45, 0) * Box({CH * math.sqrt(2)}, {W + 2}, {CH * math.sqrt(2)})\n"
    )


def plate_volume(l, w):
    holes = PI * (BORE[2] ** 2 + PRESS[2] ** 2 + 2 * BOLT ** 2) / 4 * T
    return l * W * T + PI * R_BOSS ** 2 * BOSS_H - holes - w * W * 5 - CH * CH / 2 * W


def measure_plate(l, w, faces):
    """The measures of every item from the build123d faces, found by position."""
    m = {}
    m["bore_d"] = cylinder(faces, BORE[0], BORE[1])
    m["press_d"] = cylinder(faces, PRESS[0], PRESS[1])
    m["pin_d"] = cylinder(faces, l - 12, 30)
    m["bolts_d"] = [cylinder(faces, x, y) for x, y in BOLTS]
    x0 = l / 2 - w / 2
    left = planes(faces, lambda f: abs(f["point"][0] - x0) < 1e-9 and abs(f["normal"][0]) > 0.5)
    right = planes(faces, lambda f: abs(f["point"][0] - x0 - w) < 1e-9 and abs(f["normal"][0]) > 0.5)
    m["slot_w"] = width(left, right)
    bottom = planes(faces, lambda f: abs(f["point"][2]) < 1e-9 and f["normal"][2] < -0.5)
    top = planes(faces, lambda f: abs(f["point"][2] - T) < 1e-9 and f["normal"][2] > 0.5)
    assert len(top) == 2, top
    m["thick"] = width(bottom, top)
    xl = planes(faces, lambda f: abs(f["point"][0]) < 1e-9 and f["normal"][0] < -0.5)
    xr = planes(faces, lambda f: abs(f["point"][0] - l) < 1e-9 and f["normal"][0] > 0.5)
    m["length"] = width(xl, xr)
    y0 = planes(faces, lambda f: abs(f["point"][1]) < 1e-9 and f["normal"][1] < -0.5)
    y1 = planes(faces, lambda f: abs(f["point"][1] - W) < 1e-9 and f["normal"][1] > 0.5)
    m["width"] = width(y0, y1)
    m["square"] = face_angle(bottom, xl)
    bevel = planes(faces, lambda f: abs(f["normal"][0] - f["normal"][2] * -1) < 1e-9 and f["normal"][0] > 0.5)
    m["bevel"] = face_angle(bottom, bevel)
    return m


def plate_pmi(l, w, m):
    def check(key, value, internal):
        got = m[key]
        assert abs(got[0] - value) < 1e-9 and got[1] == internal, (key, got, value, internal)

    check("bore_d", 20.0, True)
    check("press_d", 10.0, True)
    check("pin_d", 2 * R_BOSS, False)
    for g in m["bolts_d"]:
        assert abs(g[0] - BOLT) < 1e-9 and g[1], g
    check("slot_w", w, True)
    check("thick", T, False)
    check("length", l, False)
    check("width", W, False)
    assert abs(m["square"] - 90) < 1e-9 and abs(m["bevel"] - 135) < 1e-9, m
    pin = size("pin_d", {"faces": ["boss.side(b.c)"]}, "diameter", False, 16.0, cls="g6")
    assert pin["min_mm"] <= 2 * R_BOSS <= pin["max_mm"]
    assert abs((pin["min_mm"] + pin["max_mm"]) / 2 - 2 * R_BOSS) < 1e-12
    items = [
        size("bore_d", {"features": [["bore.wall"]]}, "diameter", True, 20.0, cls="H7"),
        size("press_d", {"features": [["press.wall"]]}, "diameter", True, 10.0, cls="R7", envelope=True),
        pin,
        size("slot_w", {"faces": ["slot.side(g.c.left)", "slot.side(g.c.right)"]}, "width", True, w, cls="P9"),
        size("thick", {"faces": ["base.cap_start", "base.cap_end#1", "base.cap_end#2"]}, "width", False, T,
             tol=("general", "iso_2768_m")),
        size("length", {"faces": ["base.side(s.r.left)", "base.side(s.r.right)"]}, "width", False, l,
             tol=("limits", l - 0.1, l + 0.1)),
        size("width", {"faces": ["base.side(s.r.bottom)", "base.side(s.r.top)"]}, "width", False, W,
             tol=("dev", 0.0, -0.1), envelope=True),
        size("bolts_d", {"features": [["bolts.p1.wall"], ["bolts.p2.wall"]]}, "diameter", True, BOLT, count=2,
             tol=("pm", 0.1)),
        angle("square", ["base.cap_start", "base.side(s.r.left)"], 90.0, 0.5, -0.5, "pm"),
        angle("bevel", ["base.cap_start", CH_FACE], 135.0, 1.0, 0.0, "dev"),
    ]
    return {"standard": "iso_1101_2017", "general": "iso_2768_m", "datums": {}, "threads": [], "items": items}


def pmi_sizes():
    name = "pmi_sizes"
    sweeps = []
    for l, w in ((100.0, 8.0), (120.0, 12.0)):
        got, _ = run(plate_ref(l, w))
        v = plate_volume(l, w)
        assert abs(got["volume_mm3"] - v) < 1e-6 * v, (l, w, got["volume_mm3"], v)
        sweeps.append({"set": {"l": f"{l:g} mm", "w": f"{w:g} mm"}, "volume_mm3": v,
                       "pmi": plate_pmi(l, w, measure_plate(l, w, got["faces"]))})
    # the slot class follows its width: P9 is -15/-51 um up to 10 mm and -18/-61 um above
    assert [s["pmi"]["items"][3]["upper_mm"] for s in sweeps] == [-0.015, -0.018]
    got, code = run(plate_ref(100.0, 10.0))
    v = plate_volume(100.0, 10.0)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], [0, 0, 0, 100.0, W, T + BOSS_H]):
        assert abs(a - b) < 1e-5, (a, b)
    pmi = plate_pmi(100.0, 10.0, measure_plate(100.0, 10.0, got["faces"]))
    expected = {
        "note": "A plate l by 60 by 20 with a boss, a bore, a press-fit hole, two bolt holes, a slot w wide "
                "across the top (which splits the top face) and a chamfer on one bottom edge. Sizes of every "
                "form: classes on holes (H7; R7 with the envelope, by the special rule of ISO 286), on a boss "
                "drawn at the middle of 16 g6 with nominal=, and on the slot's width (P9); the thickness by "
                "the general tolerance (ISO 2768-1 m, both pieces of the top face); the length by limits "
                "that follow l; the width by deviations; the two bolt holes as one size of count 2. Angles "
                "of 90 deg and 135 deg (the chamfer). The sweep changes the slot to 8 mm and to 12 mm, where "
                "P9 takes the next size range.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [100.0, W, T + BOSS_H],
        "topology": {"solids": 1},
        "pmi": pmi,
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    bundle(name, {f"parts/{name}.pdlprt": source(name, "Sizes and angles of a plate", BODY + "\n" + SIZES)},
           f"parts/{name}.pdlprt", expected, code)


# --- pmi_classes -------------------------------------------------------------------------------------

HOLES = [("h1", 2, "H7"), ("h2", 3, "N7"), ("h3", 5, "K7"), ("h4", 8, "M6"), ("h5", 12, "N9"),
         ("h6", 18, "E8"), ("h7", 25, "P7"), ("h8", 40, "R7"), ("h9", 60, "S7"), ("h10", 100, "JS8"),
         ("h11", 150, "F8"), ("h12", 200, "G7"), ("h13", 300, "C11"), ("h14", 450, "D9")]
BOSSES = [("c1", 3, "c11"), ("c2", 4, "js6"), ("c3", 14, "f7"), ("c4", 18, "g6"), ("c5", 20, "k6"),
          ("c6", 30, "h11"), ("c7", 35, "m6"), ("c8", 70, "n6"), ("c9", 110, "p6"), ("c10", 120, "d9"),
          ("c11", 160, "r6"), ("c12", 250, "s6"), ("c13", 500, "e8")]
L_CL, W_CL, T_CL, H_CL, GAP = 1700.0, 1200.0, 30.0, 10.0, 15.0
Y_HOLES, Y_BOSSES = 280.0, 900.0


def row_positions(items):
    x, out = 20.0, []
    for _, d, _ in items:
        out.append(x + d / 2)
        x += d + GAP
    assert x < L_CL, x
    return out


def fmt(x):
    return f"{x:g} mm"


def pmi_classes():
    name = "pmi_classes"
    hx, bx = row_positions(HOLES), row_positions(BOSSES)
    body = (
        "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=1700 mm h=1200 mm\n  }\n"
        "  extrude base from s.r distance=30 mm\n"
        "  sketch b on base.cap_end {\n"
        + "".join(f"    circle {n} center=({fmt(x)}, {fmt(Y_BOSSES)}) r={fmt(d / 2)}\n"
                  for (n, d, _), x in zip(BOSSES, bx))
        + "  }\n"
        "  extrude bosses from b distance=10 mm\n"
        + "".join(f"  hole {n} on=base.cap_end at=({fmt(x)}, {fmt(Y_HOLES)}) d={fmt(d)} end=through_all\n"
                  for (n, d, _), x in zip(HOLES, hx))
        + "\n  pmi standard=asme_y14_5_2018 {\n"
        + "".join(f"    size {n}_d on={n} class=\"{c}\"\n" for n, _, c in HOLES)
        + "".join(f"    size {n}_d on=bosses.side(b.{n}) class=\"{c}\"\n" for n, _, c in BOSSES)
        + "  }\n"
    )
    ref = (f"shape = Box({L_CL}, {W_CL}, {T_CL}, align=(Align.MIN, Align.MIN, Align.MIN))\n"
           + "".join(f"shape = shape + Pos({x}, {Y_BOSSES}, {T_CL}) * Cylinder({d / 2}, {H_CL}, "
                     f"align=(Align.CENTER, Align.CENTER, Align.MIN))\n" for (_, d, _), x in zip(BOSSES, bx))
           + "".join(f"shape = shape - Pos({x}, {Y_HOLES}, {T_CL / 2}) * Cylinder({d / 2}, {T_CL + 10})\n"
                     for (_, d, _), x in zip(HOLES, hx)))
    got, code = run(ref)
    v = (L_CL * W_CL * T_CL + sum(PI * d * d / 4 * H_CL for _, d, _ in BOSSES)
         - sum(PI * d * d / 4 * T_CL for _, d, _ in HOLES))
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    items = []
    for (n, d, c), x in zip(HOLES, hx):
        dia, internal = cylinder(got["faces"], x, Y_HOLES)
        assert abs(dia - d) < 1e-9 and internal, (n, dia, internal)
        items.append(size(f"{n}_d", {"features": [[f"{n}.wall"]]}, "diameter", True, float(d), cls=c,
                          envelope=True))
    for (n, d, c), x in zip(BOSSES, bx):
        dia, internal = cylinder(got["faces"], x, Y_BOSSES)
        assert abs(dia - d) < 1e-9 and not internal, (n, dia, internal)
        items.append(size(f"{n}_d", {"faces": [f"bosses.side(b.{n})"]}, "diameter", False, float(d), cls=c,
                          envelope=True))
    # by hand from the table, one per rule: N7 at 3 mm (no delta), K7 (k of grades 4 to 7 plus delta), M6,
    # N9 (0 above 3 mm), P7 / R7 / S7 (delta), JS8 (IT/2), k6, e8 at 500 mm (the last range)
    by = {i["name"]: (round(i["upper_mm"] * 1000, 6), round(i["lower_mm"] * 1000, 6)) for i in items}
    assert by["h2_d"] == (-4, -14) and by["h3_d"] == (3, -9) and by["h4_d"] == (-3, -12)
    assert by["h5_d"] == (0, -43) and by["h7_d"] == (-14, -35) and by["h8_d"] == (-25, -50)
    assert by["h9_d"] == (-42, -72) and by["h10_d"] == (27, -27) and by["c5_d"] == (15, 2)
    assert by["c13_d"] == (-135, -232) and by["c1_d"] == (-60, -120) and by["c10_d"] == (-120, -207)
    expected = {
        "note": "Tolerance classes of ISO 286 across the table, on 14 holes and 13 bosses of a plate: every "
                "letter that the table covers, the rules for holes (delta for K, M, N to grade 8 and for P, R, S "
                "to grade 7; N9 is 0 above 3 mm), and sizes at the ends of ranges (3, 18, 30, 120, 250 and "
                "500 mm belong to the range they end). ASME, so every size has the envelope.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [L_CL, W_CL, T_CL + H_CL],
        "topology": {"solids": 1},
        "pmi": {"standard": "asme_y14_5_2018", "general": None, "datums": {}, "threads": [], "items": items},
        "baseline": ["area_mm2", "center_of_mass_mm"],
    }
    bundle(name, {f"parts/{name}.pdlprt": source(name, "Tolerance classes across the ISO 286 table", body)},
           f"parts/{name}.pdlprt", expected, code)


# --- asm_fit -----------------------------------------------------------------------------------------

HOUSING = source("housing", "A housing with three bores", (
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=150 mm h=60 mm\n  }\n"
    "  extrude base from s.r distance=25 mm\n"
    "  hole a on=base.cap_end at=(30 mm, 30 mm) d=20 mm end=through_all\n"
    "  hole b on=base.cap_end at=(75 mm, 30 mm) d=30 mm end=through_all\n"
    "  hole c on=base.cap_end at=(120 mm, 30 mm) d=20 mm end=through_all\n\n"
    "  pmi standard=iso_1101_2017 {\n"
    "    size a_d on=a class=\"H7\"\n"
    "    size b_d on=b class=\"H7\"\n"
    "    size c_d on=c class=\"H7\"\n"
    "    angle corner on=[base.cap_start, base.side(s.r.left)] pm=1 deg\n"
    "  }\n"
))
PIN = source("pin", "A pin of a given diameter and class", (
    "  param d = 20 mm\n"
    "  param cls = \"g6\"\n\n"
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=d / 2\n  }\n"
    "  extrude body from s.c distance=40 mm\n\n"
    "  pmi standard=iso_1101_2017 {\n"
    "    size dia on=body.side(s.c) class=cls\n"
    "  }\n"
))
INSTANCES = (
    "  instance housing = part(\"../parts/housing.pdlprt\")\n"
    "  instance pin_a = part(\"../parts/pin.pdlprt\") at=(30 mm, 30 mm, 0 mm)\n"
    "  instance pin_b = part(\"../parts/pin.pdlprt\") at=(75 mm, 30 mm, 0 mm) { d = 30 mm; cls = \"p6\" }\n"
    "  instance pin_c = part(\"../parts/pin.pdlprt\") at=(120 mm, 30 mm, 0 mm) { cls = \"k6\" }\n\n"
    "  ground housing\n  ground pin_a\n  ground pin_b\n  ground pin_c\n\n"
)


def fit(name, hole, shaft, h, s):
    hi = size("h", {}, "diameter", True, h[0], cls=h[1])
    sh = size("s", {}, "diameter", False, s[0], cls=s[1])
    lo, hi_ = hi["min_mm"] - sh["max_mm"], hi["max_mm"] - sh["min_mm"]
    kind = "clearance" if lo >= 0 else "interference" if hi_ <= 0 else "transition"
    return {"name": name, "hole": hole, "shaft": shaft, "min_clearance_mm": lo, "max_clearance_mm": hi_,
            "type": kind}


def asm_fit():
    name = "asm_fit"
    asm = source(name, "Three pins in a housing: a clearance, an interference and a transition fit", (
        INSTANCES
        + "  fit sliding hole=housing.pmi.a_d shaft=pin_a.pmi.dia\n"
        "  fit pressed hole=housing.pmi.b_d shaft=pin_b.pmi.dia\n"
        "  fit located hole=housing.pmi.c_d shaft=pin_c.pmi.dia\n\n"
        "  config default all { }\n"
        "  config no_c { suppress pin_c }\n"
    ), kind="assembly")
    fits = [fit("sliding", "housing.pmi.a_d", "pin_a.pmi.dia", (20.0, "H7"), (20.0, "g6")),
            fit("pressed", "housing.pmi.b_d", "pin_b.pmi.dia", (30.0, "H7"), (30.0, "p6")),
            fit("located", "housing.pmi.c_d", "pin_c.pmi.dia", (20.0, "H7"), (20.0, "k6"))]
    # by hand from the published preferred fits: H7/g6 at 20 mm +0.007 to +0.041; H7/p6 at 30 mm -0.035
    # to -0.001; H7/k6 at 20 mm -0.015 to +0.019
    want = [(0.007, 0.041, "clearance"), (-0.035, -0.001, "interference"), (-0.015, 0.019, "transition")]
    for f, (lo, hi, kind) in zip(fits, want):
        assert abs(f["min_clearance_mm"] - lo) < 1e-12 and abs(f["max_clearance_mm"] - hi) < 1e-12, f
        assert f["type"] == kind, f
    expected = {
        "note": "A housing with three H7 bores and three instances of one pin part, overridden to 30 mm p6 and "
                "to k6: the fits report the least and the greatest clearance (negative: an interference) and "
                "the type. The configuration no_c suppresses a pin and its fit (I7001).",
        "codes": [],
        "fails": False,
        "fits": fits,
        "configs": {"all": {"fits": fits}, "no_c": {"fits": fits[:2], "info": ["I7001"]}},
    }
    bundle(name, {"parts/housing.pdlprt": HOUSING, "parts/pin.pdlprt": PIN,
                  f"assemblies/{name}.pdlasm": asm}, f"assemblies/{name}.pdlasm", expected)


def asm_err(name, line, code, note_text):
    asm = source(name, "Invalid", INSTANCES + f"  {line}\n", kind="assembly")
    bundle(name, {"parts/housing.pdlprt": HOUSING, "parts/pin.pdlprt": PIN,
                  f"assemblies/{name}.pdlasm": asm}, f"assemblies/{name}.pdlasm",
           {"note": note_text, "codes": [code], "fails": True})


# --- invalid part cases ------------------------------------------------------------------------------

HEAD = "  pmi standard=iso_1101_2017 general=iso_2768_m {"


def invalid(name, title, lines, at, code, note_text, head=HEAD, body=BODY):
    text = source(name, title, body + "\n" + head + "\n" + "".join(f"    {x}\n" for x in lines) + "  }\n")
    found = [i + 1 for i, t in enumerate(text.split("\n")) if t.strip() == at.strip()]
    assert len(found) == 1, (name, found)
    bundle(name, {f"parts/{name}.pdlprt": text}, f"parts/{name}.pdlprt",
           {"codes": [code], "lines": found, "fails": True, "note": note_text})


def one(name, title, line, code, note_text, **kw):
    invalid(name, title, [line], line, code, note_text, **kw)


LONG = "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=600 mm h=60 mm\n  }\n" \
       "  extrude base from s.r distance=20 mm\n"
SMALL = "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=20 mm\n  }\n" \
        "  extrude base from s.r distance=5 mm\n" \
        "  hole pin on=base.cap_end at=(10 mm, 10 mm) d=2 mm end=through_all\n"


def invalid_cases():
    one("pmi_err_size_faces", "A size between two faces that meet",
        "size x on=[base.cap_start, base.side(s.r.left)] pm=0.1 mm", "E7006",
        "A width needs two parallel planes; these meet at a right angle.")
    one("pmi_err_size_same_way", "A size between two planes facing the same way",
        "size x on=[base.side(s.r.left), slot.side(g.c.right)] pm=0.1 mm", "E7006",
        "The left side and the slot's right wall are parallel but their normals point the same way, so they "
        "bound no feature of size.")
    one("pmi_err_size_holes", "One size on holes of two diameters",
        "size x on=[bore, press] pm=0.1 mm", "E7006", "The bore is 20 mm and the press hole 10 mm.")
    one("pmi_err_angle_parallel", "An angle between parallel faces",
        "angle x on=[base.cap_start, base.cap_end] pm=1 deg", "E7006", "The two faces of an angle meet.")
    one("pmi_err_nominal", "A nominal size the model is outside of",
        "size x on=bore nominal=19.9 mm class=\"H7\"", "E7007",
        "19.9 H7 allows 19.9 to 19.921 mm; the model's bore is 20 mm.")
    one("pmi_err_class", "An unknown letter",
        "size x on=bore class=\"Q7\"", "E7008", "Q is not a fundamental deviation of the table.")
    one("pmi_err_class_case", "A shaft class on a hole",
        "size x on=bore class=\"h7\"", "E7008", "A hole takes a capital letter.")
    one("pmi_err_class_grade", "A grade the letter does not cover",
        "size x on=bore class=\"K9\"", "E7008", "K covers the grades 3 to 8.")
    one("pmi_err_class_size", "A class on a size beyond the table",
        "size x on=[base.side(s.r.left), base.side(s.r.right)] class=\"h9\"", "E7008",
        "The table ends at 500 mm; the length is 600 mm.", body=LONG)
    one("pmi_err_class_type", "A class that is a length",
        "size x on=bore class=7 mm", "E2202", "class= is a string.")
    one("pmi_err_general_missing", "A size without a tolerance and no general tolerance",
        "size x on=bore", "E7009", "The block has no general=, so the size needs a tolerance.",
        head="  pmi standard=iso_1101_2017 {")
    one("pmi_err_general_range", "A size below the rows of the general class",
        "size x on=pin", "E7009", "ISO 2768-1 v has no value up to 3 mm; the hole is 2 mm.",
        head="  pmi standard=iso_1101_2017 general=iso_2768_v {", body=SMALL)
    # an argument of the block is reported at the block's line
    invalid("pmi_err_general", "An unknown general tolerance", ["size x on=bore"],
            "pmi standard=iso_1101_2017 general=iso_2768_x {", "E2501",
            "general= is one of iso_2768_f, m, c and v.",
            head="  pmi standard=iso_1101_2017 general=iso_2768_x {")
    one("pmi_err_two_tolerances", "A size with two tolerances",
        "size x on=bore pm=0.1 mm class=\"H7\"", "E7001", "A size takes at most one tolerance.")
    one("pmi_err_undefined", "A tolerance that names nothing",
        "size x on=bore pm=tol", "E2102",
        "tol is not a parameter of the part; a value of an item may use any of them.")
    one("pmi_err_dev_order", "Deviations in the wrong order",
        "size x on=bore dev=(-0.1 mm, 0.1 mm)", "E7001", "dev= is (upper, lower), upper above lower.")
    one("pmi_err_pm", "A zero tolerance",
        "size x on=bore pm=0 mm", "E7001", "pm= is positive.")
    one("pmi_err_limits_nominal", "Limits with a nominal size",
        "size x on=bore nominal=20 mm limits=(19.9 mm, 20.1 mm)", "E7001", "Limits do not take nominal=.")
    one("pmi_err_flag", "The ASME flag in an ISO block",
        "size x on=bore class=\"H7\" independency", "E7001",
        "Under ISO a size is already independent; the flag is envelope.")
    one("pmi_err_size_on", "A size without targets",
        "size x pm=0.1 mm", "E7001", "A size needs on=.")
    one("pmi_err_size_connector", "A size on a connector",
        "size x on=seat pm=0.1 mm", "E7003", "A size measures faces or holes, not a frame.")
    one("pmi_err_angle_class", "An angle with a class",
        "angle x on=[base.cap_start, base.side(s.r.left)] class=\"H7\"", "E7001",
        "An angle takes pm=, dev= or limits=.")
    one("pmi_err_angle_tolerance", "An angle without a tolerance",
        "angle x on=[base.cap_start, base.side(s.r.left)]", "E7001", "An angle states its tolerance.")
    asm_err("asm_err_fit_role", "fit x hole=pin_a.pmi.dia shaft=housing.pmi.a_d", "E7010",
            "The hole of a fit is an internal size; the pin is external.")
    asm_err("asm_err_fit_nominal", "fit x hole=housing.pmi.a_d shaft=pin_b.pmi.dia", "E7010",
            "A 20 mm bore and a 30 mm pin have different nominal sizes.")
    asm_err("asm_err_fit_kind", "fit x hole=housing.pmi.corner shaft=pin_a.pmi.dia", "E7010",
            "corner is an angle, not a size.")
    asm_err("asm_err_fit_unknown", "fit x hole=housing.pmi.a_d shaft=pin_a.pmi.diameter", "E6001",
            "The pin's size is called dia.")
    asm_err("asm_err_fit_argument", "fit x hole=housing.pmi.a_d", "E7001", "A fit needs shaft=.")


if __name__ == "__main__":   # gen_pmi_hydraulic.py imports the tables and sizes
    check_it()
    check_formulas()
    check_rules()
    print(f"ISO 286: {check_published()} published values agree; the grades and deviations follow ISO 286-1")
    pmi_sizes()
    pmi_classes()
    asm_fit()
    invalid_cases()
