#!/usr/bin/env python3
"""PMI on the six hydraulic parts (spec/pmi.md, PARDL#61): functional sizes, datums and frames, feature
control frames, surface texture, treatments, flagged notes and the threads of each part, for the
default parameters, for every parameter set of the part's sweep and for its configurations.

Used by gen_hydraulic.py, which writes the parts: `block(name)` is the part's `pmi` block, `pmi(name,
params)` its expected PMI. Every value comes from the independent build123d model of the part at those
parameters: the faces behind every target are found there by position (planes and their outward
normals, cylinders, their axes and radii), the datums and frames are built from them by the rules of
spec/pmi.md (shared with gen_pmi_datums.py and gen_pmi_gdt.py), every frame passes the rules of
gen_pmi_gdt.verdict, every finish, treatment and note those of gen_pmi_finish.py, and every size's
nominal is the size measured on the model (`MEASURE`, which each part's reference.py repeats so that
compare_reference.py checks the nominals against the model again) and checked against the size the
part was drawn at. The tolerance classes and general tolerances follow from the ISO 286 and ISO 2768-1
tables of gen_pmi_sizes.py.

Names of targets follow spec/pmi.md § Names of targets: a face split into pieces by a later feature is
reported as its pieces in ordinal order (by centroid x, then y, then z), which the generator checks
against the centroids of the pieces in the model.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, REF_TAIL  # noqa: E402
import gen_pmi_datums as D  # noqa: E402
import gen_pmi_finish as F  # noqa: E402
import gen_pmi_gdt as G  # noqa: E402
import gen_pmi_sizes as S  # noqa: E402

ISO, ASME = "iso_1101_2017", "asme_y14_5_2018"
EPS = 1e-9

# --- the independent geometry ------------------------------------------------------------------------

GEOMETRY = (
    "faces = []\n"
    "for f in shape.faces():\n"
    "    c = f.center(CenterOf.MASS)\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        n = f.normal_at(c)\n"
    "        faces.append({'type': 'plane', 'center': [c.X, c.Y, c.Z], 'normal': [n.X, n.Y, n.Z], 'area': f.area})\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        ax = f.axis_of_rotation\n"
    "        p = f.position_at(0.5, 0.5)\n"
    "        n = f.normal_at(p)\n"
    "        a = [ax.direction.X, ax.direction.Y, ax.direction.Z]\n"
    "        q = [ax.position.X - p.X, ax.position.Y - p.Y, ax.position.Z - p.Z]\n"
    "        t = sum(x * y for x, y in zip(q, a))\n"
    "        to_axis = [x - t * y for x, y in zip(q, a)]\n"
    "        faces.append({'type': 'cylinder', 'radius': f.radius, 'center': [c.X, c.Y, c.Z], 'area': f.area,\n"
    "                      'inner': sum(x * y for x, y in zip(to_axis, [n.X, n.Y, n.Z])) > 0,\n"
    "                      'axis': [ax.position.X, ax.position.Y, ax.position.Z] + a})\n"
)

# The sizes as measured on the model: `dia` is the diameter of the cylinders whose axis is the line
# through a point along a direction and whose diameter lies in a window (they must agree), `width` the distance between the planes,
# perpendicular to a direction, through two points (the faces on each found by position).
MEASURE = (
    "def _cyl_dia(p, d, lo, hi):\n"
    "    rs = set()\n"
    "    for f in shape.faces():\n"
    "        if f.geom_type != GeomType.CYLINDER:\n"
    "            continue\n"
    "        ax = f.axis_of_rotation\n"
    "        a = [ax.direction.X, ax.direction.Y, ax.direction.Z]\n"
    "        if abs(abs(sum(x * y for x, y in zip(a, d))) - 1) > 1e-9:\n"
    "            continue\n"
    "        q = [ax.position.X - p[0], ax.position.Y - p[1], ax.position.Z - p[2]]\n"
    "        t = sum(x * y for x, y in zip(q, a))\n"
    "        if sum((x - t * y) ** 2 for x, y in zip(q, a)) ** 0.5 > 1e-6:\n"
    "            continue\n"
    "        if lo < 2 * f.radius < hi:\n"
    "            rs.add(round(f.radius, 9))\n"
    "    assert len(rs) == 1, (p, d, rs)\n"
    "    return 2 * rs.pop()\n"
    "def _plane_at(p, d):\n"
    "    out = set()\n"
    "    for f in shape.faces():\n"
    "        if f.geom_type != GeomType.PLANE:\n"
    "            continue\n"
    "        c = f.center(CenterOf.MASS)\n"
    "        n = f.normal_at(c)\n"
    "        if abs(abs(n.X * d[0] + n.Y * d[1] + n.Z * d[2]) - 1) > 1e-9:\n"
    "            continue\n"
    "        h = c.X * d[0] + c.Y * d[1] + c.Z * d[2]\n"
    "        if abs(h - (p[0] * d[0] + p[1] * d[1] + p[2] * d[2])) < 1e-6:\n"
    "            out.add(round(h, 9))\n"
    "    assert len(out) == 1, (p, d, out)\n"
    "    return out.pop()\n"
    "pmi_nominals = {}\n"
    "for _name, _m in NOMINALS.items():\n"
    "    if _m[0] == 'dia':\n"
    "        pmi_nominals[_name] = _cyl_dia(*_m[1:])\n"
    "    else:\n"
    "        pmi_nominals[_name] = abs(_plane_at(_m[2], _m[3]) - _plane_at(_m[1], _m[3]))\n"
)


def measure_code(nominals):
    return f"NOMINALS = {json.dumps(nominals)}\n" + MEASURE


def run(ref, nominals):
    code = (REF_HEAD + ref + "\n" + GEOMETRY + measure_code(nominals)
            + REF_TAIL.replace("print(json.dumps({", "print(json.dumps({'faces': faces, 'pmi_nominals': pmi_nominals, "))
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    got = json.loads(out.stdout.strip().splitlines()[-1])
    return got["faces"], got["pmi_nominals"]


def with_nominals(reference, nominals):
    """A part's reference.py that also prints the nominals measured on the model."""
    head, sep, tail = reference.rpartition("print(json.dumps({\n")
    assert sep
    tail = tail.replace("\n}))\n", '\n    "pmi_nominals": pmi_nominals,\n}))\n', 1)
    return head + measure_code(nominals) + sep + tail


# --- faces by position -------------------------------------------------------------------------------

def planes(faces, outward, point):
    """The planar faces with this outward normal whose plane passes through the point."""
    out = [f for f in faces if f["type"] == "plane" and D.dot(f["normal"], outward) > 1 - EPS
           and abs(D.dot(D.sub(f["center"], point), outward)) < 1e-6]
    assert out, (outward, point)
    return out


def plane(faces, outward, point):
    out = planes(faces, outward, point)
    assert len(out) == 1, (outward, point, out)
    return out[0]


def on_axis(f, point, direction):
    a = f["axis"]
    if abs(abs(D.dot(a[3:], direction)) - 1) > EPS:
        return False
    q = D.sub(a[:3], point)
    return D.norm(D.sub(q, D.mul(a[3:], D.dot(q, a[3:])))) < 1e-6


def cylinders(faces, point, direction, r):
    """The cylindrical faces of radius r on the axis through the point along the direction."""
    out = [f for f in faces if f["type"] == "cylinder" and abs(f["radius"] - r) < EPS
           and on_axis(f, point, direction)]
    assert out, (point, direction, r)
    return out


def ordinals(pieces):
    """The pieces of a split face in ordinal order (spec/naming.md: by centroid x, then y, then z)."""
    return sorted(pieces, key=lambda f: tuple(round(c, 6) for c in f["center"]))


def split(name, pieces, key):
    """The names of a face split in two: checks that the piece `key` picks comes first."""
    assert len(pieces) == 2, (name, pieces)
    first = ordinals(pieces)[0]
    assert key(first) and not key(ordinals(pieces)[1]), (name, pieces)
    return [f"{name}#1", f"{name}#2"]


def axis_of(cyls):
    a = cyls[0]["axis"]
    for f in cyls:
        assert on_axis(f, a[:3], a[3:])
    return a


# --- items -------------------------------------------------------------------------------------------

def datum_feature(name, on):
    return {"name": name, "kind": "datum_feature", "label": name.upper(), "on": on}


def datum_system(name, labels, ds):
    return {"name": name, "kind": "datum_system", "datums": [x.upper() for x in labels]} \
        | D.frame([ds[x] for x in labels])


def size(name, on, measure, internal, measured, drawn, standard, count=1, tol=None, cls=None):
    """A size whose nominal is the model's size (rounded to 0.000001 mm); `drawn` is the size the part
    was drawn at, worked out by hand."""
    nominal = round(measured, 6)
    assert abs(nominal - drawn) < 1e-9, (name, measured, drawn)
    return S.size(name, on, measure, internal, nominal, count, tol, cls, envelope=standard == ASME)


def width_internal(a, b):
    """Two planes face each other (a slot) when a's normal points towards b."""
    return D.dot(a["normal"], D.sub(b["center"], a["center"])) > 0


def gdt(rows, ds, standard):
    out = []
    for name, on, g in rows:
        assert G.verdict(g, "asme" if standard == ASME else "iso", ds) is None, (name, G.verdict(g, standard, ds))
        out.append(G.result(name, on, g, ds))
    return out


def angle(f_dir, f_line, d):
    return round(G.orientation_angle(f_dir, f_line, d["direction"], d["type"] in ("axis", "pattern")), 9)


def finishing(items, targets):
    """Finishes, treatments and notes, each checked by the rules of gen_pmi_finish.py."""
    return F.build(items, targets)


def thread(name, on, designation, length):
    return {"name": name, "on": on, "designation": designation, "kind": "internal", "class": None,
            "length_mm": length}


def tap(faces, point, direction, designation):
    """The tapped hole's tap drill is on the model (spec/features.md: nominal - pitch for metric)."""
    if designation.startswith("M"):
        r = F.tap_radius(designation)
    else:   # 7/8-14 UNF: the tap drill of the table, major - pitch
        r = (0.875 - 1 / 14) * 25.4 / 2
    return cylinders(faces, point, direction, r)


def result(standard, general, ds, threads, items):
    return {"standard": standard, "general": general, "datums": G.public(ds), "threads": threads,
            "items": items}


# --- 1. rod clevis (ISO, ISO 2768-1 m) ---------------------------------------------------------------

CLEVIS = """\
  pmi standard=iso_1101_2017 general=iso_2768_m {
    datum_feature a on=body.side(side.outline.left)
    datum_feature b on=pin_bore
    datum_system drf_ab datums=[a, b]
    size bore on=pin_bore class="H9"
    size gap on=[jaw_inner_a, jaw_inner_b] class="H11"
    size width on=[body.side(side.outline.top), body.side(side.outline.bottom)]
    gdt bore_par on=pin_bore parallelism=0.05 mm datums=[a]
    gdt bore_pos on=pin_bore position=0.1 mm dia mmc datums=[a]
    gdt rod_perp on=rod_thread perpendicularity=0.05 mm dia datums=[a]
    gdt rod_pos on=rod_thread position=0.2 mm dia datums=[a, b]
    gdt face_flat on=body.side(side.outline.left) flatness=0.02 mm
    finish base ra=6.3 um process=removal
    finish bore_f on=pin_bore ra=1.6 um process=removal method="reamed"
    finish jaws on=[jaw_inner_a, jaw_inner_b] ra=3.2 um process=removal lay=parallel
    treatment zinc process=zinc_plating thickness=8 um
    note burrs text="Break all sharp edges" flag=1
    note mark text="Mark the part number here" on=body.side(side.outline.bottom)
  }
"""


def clevis_nominals(p):
    half = 13 + p["jaw_thk"]
    return {"bore": ["dia", [50, 0, 0], [0, 1, 0], 0, 1000],
            "gap": ["width", [50, 13, 0], [50, -13, 0], [0, 1, 0]],
            "width": ["width", [50, half, 0], [50, -half, 0], [0, 1, 0]]}


def clevis_pmi(p, faces, nom):
    pin, half, thr = p["pin_dia"], 13 + p["jaw_thk"], p["thread"]
    left = plane(faces, [-1, 0, 0], [0, 0, 0])
    walls = cylinders(faces, [50, 0, 0], [0, 1, 0], pin / 2)
    wall_names = split("pin_bore.wall", walls, lambda f: f["center"][1] < 0)
    assert all(f["inner"] for f in walls)
    bore_on = {"features": [wall_names]}
    ja, jb = plane(faces, [0, -1, 0], [50, 13, 0]), plane(faces, [0, 1, 0], [50, -13, 0])
    top, bottom = plane(faces, [0, 1, 0], [50, half, 0]), plane(faces, [0, -1, 0], [50, -half, 0])
    rod = tap(faces, [0, 0, 0], [1, 0, 0], thr)
    assert len(rod) == 1 and rod[0]["inner"] and abs(rod[0]["area"] / (2 * PI * rod[0]["radius"]) - 28) < 1e-6
    rod_on = {"features": [["rod_thread.wall"]]}
    ax = axis_of(walls)
    ds = {"a": D.plane_datum(left["center"], outward=left["normal"]) | {"feature": "body.side(side.outline.left)"},
          "b": D.axis_datum(ax[:3], ax[3:]) | {"feature": "pin_bore"}}
    assert ds["a"]["point_mm"] == [0, 0, 0] and ds["a"]["direction"] == [1, 0, 0]
    assert ds["b"]["point_mm"] == [50, 0, 0] and ds["b"]["direction"] == [0, 1, 0]
    A, B = (("a",), None), (("b",), None)
    rod_axis = axis_of(rod)[3:]
    items = [datum_feature("a", {"faces": ["body.side(side.outline.left)"]}), datum_feature("b", bore_on),
             datum_system("drf_ab", ["a", "b"], ds)]
    # A fixes x; B's axis fixes z (its x again) and clocks the frame: the origin stays on A
    assert items[2]["origin_mm"] == [0, 0, 0] and items[2]["x"] == [0, 1, 0] and items[2]["rotations"] == 3
    gap_on = {"faces": ["slot.side(fork.gap.top)", "slot.side(fork.gap.bottom)"]}
    items += [
        size("bore", bore_on, "diameter", True, nom["bore"], pin, ISO, cls="H9"),
        size("gap", gap_on, "width", width_internal(ja, jb), nom["gap"], 26, ISO, cls="H11"),
        size("width", {"faces": ["body.side(side.outline.top)", "body.side(side.outline.bottom)"]}, "width",
             width_internal(top, bottom), nom["width"], 2 * half, ISO, tol=("general", "iso_2768_m")),
    ]
    assert items[-2]["internal"] and not items[-1]["internal"]
    items += gdt([
        ("bore_par", bore_on, G.gdt("parallelism", 0.05, "cylinder", "pin_bore", datums=[A],
                                    angle=angle(ax[3:], True, ds["a"]))),
        ("bore_pos", bore_on, G.gdt("position", 0.1, "cylinder", "pin_bore", ["dia", "mmc"], [A])),
        ("rod_perp", rod_on, G.gdt("perpendicularity", 0.05, "cylinder", "rod_thread", ["dia"], [A],
                                   angle=angle(rod_axis, True, ds["a"]))),
        ("rod_pos", rod_on, G.gdt("position", 0.2, "cylinder", "rod_thread", ["dia"], [A, B])),
        ("face_flat", {"faces": ["body.side(side.outline.left)"]},
         G.gdt("flatness", 0.02, "plane", "body.side(side.outline.left)")),
    ], ds, ISO)
    jaws = {"faces": gap_on["faces"]}
    items += finishing([
        {"kind": "finish", "name": "base", "ra": "6.3 um", "process": "removal"},
        {"kind": "finish", "name": "bore_f", "ra": "1.6 um", "process": "removal", "method": "reamed"},
        {"kind": "finish", "name": "jaws", "ra": "3.2 um", "process": "removal", "lay": "parallel"},
        {"kind": "treatment", "name": "zinc", "process": "zinc_plating", "thickness": "8 um"},
        {"kind": "note", "name": "burrs", "text": "Break all sharp edges", "flag": 1},
        {"kind": "note", "name": "mark", "text": "Mark the part number here"},
    ], {"base": ({"part": True}, None), "bore_f": (bore_on, set(wall_names)), "jaws": (jaws, set(jaws["faces"])),
        "zinc": ({"part": True}, None), "burrs": ({"part": True}, None),
        "mark": ({"faces": ["body.side(side.outline.bottom)"]}, None)})
    threads = [thread("rod_thread", rod_on, thr, 28.0)]
    return result(ISO, "iso_2768_m", ds, threads, items)


# --- 2. rod eye (ASME) -------------------------------------------------------------------------------

EYE = """\
  pmi standard=asme_y14_5_2018 {
    datum_feature a on=eye.cap_start
    datum_feature b on=seat
    datum_system drf_ab datums=[a, b]
    size seat_d on=seat class="M7"
    size eye_w on=[eye.cap_start, eye.cap_end] pm=0.1 mm
    size shank on=shank.side(shank_sk.c) dev=(0 mm, -0.1 mm)
    gdt seat_perp on=seat perpendicularity=0.02 mm dia datums=[a]
    gdt seat_cyl on=seat cylindricity=0.01 mm
    gdt face_par on=eye.cap_end parallelism=0.05 mm datums=[a]
    gdt rod_pos on=rod_thread position=0.1 mm dia mmc datums=[a, b]
    gdt eye_prof on=eye.side(eye_sk.c) profile_surface=0.2 mm datums=[a, b]
    finish base ra=125 uin process=removal
    finish seat_f on=seat ra=32 uin process=removal lay=circular method="honed"
    treatment oxide process=black_oxide
    note n1 text="Bearing bore free of burrs" on=seat flag=1
  }
"""

EYE_NOMINALS = {"seat_d": ["dia", [0, 0, 0], [0, 1, 0], 20, 40],
                "eye_w": ["width", [0, 10, 20], [0, -10, 20], [0, 1, 0]],
                "shank": ["dia", [40, 0, 0], [1, 0, 0], 14, 30]}


def eye_pmi(p, faces, nom):
    start, end = plane(faces, [0, 1, 0], [0, 10, 0]), plane(faces, [0, -1, 0], [0, -10, 0])
    seat = cylinders(faces, [0, 0, 0], [0, 1, 0], 16)
    assert len(seat) == 1 and seat[0]["inner"]
    shank = cylinders(faces, [0, 0, 0], [1, 0, 0], 9)
    assert len(shank) == 1 and not shank[0]["inner"]
    eye = cylinders(faces, [0, 0, 0], [0, 1, 0], 25)
    assert len(eye) == 1 and not eye[0]["inner"]
    rod = tap(faces, [50, 0, 0], [1, 0, 0], "M12x1.25")
    assert len(rod) == 1 and abs(rod[0]["area"] / (2 * PI * rod[0]["radius"]) - 24) < 1e-6
    seat_on, rod_on = {"features": [["seat.wall"]]}, {"features": [["rod_thread.wall"]]}
    ax = axis_of(seat)
    ds = {"a": D.plane_datum(start["center"], outward=start["normal"]) | {"feature": "eye.cap_start"},
          "b": D.axis_datum(ax[:3], ax[3:]) | {"feature": "seat"}}
    # cap_start of the symmetric extrusion is at y = +10 (plane.XZ's normal is -Y): A points into the eye
    assert ds["a"]["point_mm"] == [0, 10, 0] and ds["a"]["direction"] == [0, -1, 0]
    A, B = (("a",), None), (("b",), None)
    items = [datum_feature("a", {"faces": ["eye.cap_start"]}), datum_feature("b", seat_on),
             datum_system("drf_ab", ["a", "b"], ds)]
    assert items[2]["origin_mm"] == [0, 10, 0] and items[2]["x"] is None and items[2]["translations"] == 3
    items += [
        size("seat_d", seat_on, "diameter", True, nom["seat_d"], 32, ASME, cls="M7"),
        size("eye_w", {"faces": ["eye.cap_start", "eye.cap_end"]}, "width", width_internal(start, end),
             nom["eye_w"], 20, ASME, tol=("pm", 0.1)),
        size("shank", {"faces": ["shank.side(shank_sk.c)"]}, "diameter", False, nom["shank"], 18, ASME,
             tol=("dev", 0.0, -0.1)),
    ]
    items += gdt([
        ("seat_perp", seat_on, G.gdt("perpendicularity", 0.02, "cylinder", "seat", ["dia"], [A],
                                     angle=angle(ax[3:], True, ds["a"]))),
        ("seat_cyl", seat_on, G.gdt("cylindricity", 0.01, "cylinder", "seat")),
        ("face_par", {"faces": ["eye.cap_end"]}, G.gdt("parallelism", 0.05, "plane", "eye.cap_end", datums=[A],
                                                       angle=angle(end["normal"], False, ds["a"]))),
        ("rod_pos", rod_on, G.gdt("position", 0.1, "cylinder", "rod_thread", ["dia", "mmc"], [A, B])),
        ("eye_prof", {"faces": ["eye.side(eye_sk.c)"]},
         G.gdt("profile_surface", 0.2, "cylinder", "eye.side(eye_sk.c)", datums=[A, B])),
    ], ds, ASME)
    items += finishing([
        {"kind": "finish", "name": "base", "ra": "125 uin", "process": "removal"},
        {"kind": "finish", "name": "seat_f", "ra": "32 uin", "process": "removal", "lay": "circular",
         "method": "honed"},
        {"kind": "treatment", "name": "oxide", "process": "black_oxide"},
        {"kind": "note", "name": "n1", "text": "Bearing bore free of burrs", "flag": 1},
    ], {"base": ({"part": True}, None), "seat_f": (seat_on, {"seat.wall"}), "oxide": ({"part": True}, None),
        "n1": (seat_on, None)})
    return result(ASME, None, ds, [thread("rod_thread", rod_on, "M12x1.25", 24.0)], items)


# --- 3. end cap (ISO, ISO 2768-1 f) ------------------------------------------------------------------

CAP = """\
  pmi standard=iso_1101_2017 general=iso_2768_f {
    datum_feature a on=pilot.cap_end
    datum_feature b on=pilot.side(pilot_sk.c)
    datum_feature c on=ties
    datum_system drf_abc datums=[a, b, c]
    size spigot on=pilot.side(pilot_sk.c) class="f7"
    size od on=cap.side(cap_sk.c)
    size thick on=[cap.cap_start, cap.cap_end]
    size tie_d on=ties pm=0.2 mm
    gdt od_run on=cap.side(cap_sk.c) circular_runout=0.05 mm datums=[b]
    gdt face_run on=cap.cap_end total_runout=0.05 mm datums=[b]
    gdt pilot_flat on=pilot.cap_end flatness=0.01 mm
    gdt top_par on=cap.cap_end parallelism=0.03 mm datums=[a]
    gdt tie_pos on=ties position=0.2 mm dia mmc datums=[a, b]
    gdt port_pos on=port position=0.1 mm dia datums=[a, b]
    finish base ra=6.3 um process=removal
    finish seal on=pilot.side(pilot_sk.c) ra=0.8 um process=removal lay=circular method="turned"
    finish port_f on=port ra=3.2 um
    treatment paint process=painting text="RAL 5015, outside only"
    note test text="Pressure test to 350 bar" flag=1
  }
"""

TIES = [[50, 0], [0, 50], [-50, 0], [0, -50]]
TIES_ON = {"features": [["tie.wall"], ["ties.i2.wall"], ["ties.i3.wall"], ["ties.i4.wall"]]}


def cap_nominals(p):
    return {"spigot": ["dia", [0, 0, 0], [0, 0, 1], 60, 100], "od": ["dia", [0, 0, 10], [0, 0, 1], 100, 200],
            "thick": ["width", [55, 0, 0], [55, 0, 25], [0, 0, 1]], "tie_d": ["dia", [50, 0, 0], [0, 0, 1], 0, 1000]}


def cap_pmi(p, faces, nom):
    pilot_d = p["pilot_d"]
    a_face = plane(faces, [0, 0, -1], [0, 0, -6])
    pilot = cylinders(faces, [0, 0, 0], [0, 0, 1], pilot_d / 2)
    od = cylinders(faces, [0, 0, 0], [0, 0, 1], 60)
    assert len(pilot) == 1 == len(od) and not pilot[0]["inner"] and not od[0]["inner"]
    bottom, top = plane(faces, [0, 0, -1], [55, 0, 0]), plane(faces, [0, 0, 1], [55, 0, 25])
    ties = [cylinders(faces, [x, y, 0], [0, 0, 1], 7) for x, y in TIES]
    assert all(len(t) == 1 and t[0]["inner"] for t in ties)
    port = tap(faces, [0, 0, 0], [0, 0, 1], "7/8-14 UNF")
    assert len(port) == 1 and abs(planes(faces, [0, 0, 1], [0, 0, 25 - 16])[0]["center"][2] - 9) < 1e-9
    port_on = {"features": [["port.wall"]]}
    pax = axis_of(pilot)
    ds = {"a": D.plane_datum(a_face["center"], outward=a_face["normal"]) | {"feature": "pilot.cap_end"},
          "b": D.axis_datum(pax[:3], pax[3:]) | {"feature": "pilot.side(pilot_sk.c)"},
          "c": D.pattern_datum([t[0]["axis"][:3] for t in ties], ties[0][0]["axis"][3:]) | {"feature": "ties"}}
    assert ds["a"]["point_mm"] == [0, 0, -6] and ds["a"]["direction"] == [0, 0, 1]
    assert ds["c"]["clock"] == [1, 0, 0] and ds["c"]["point_mm"] == [0, 0, 0]
    A, B = (("a",), None), (("b",), None)
    items = [datum_feature("a", {"faces": ["pilot.cap_end"]}),
             datum_feature("b", {"faces": ["pilot.side(pilot_sk.c)"]}), datum_feature("c", TIES_ON),
             datum_system("drf_abc", ["a", "b", "c"], ds)]
    assert items[3]["origin_mm"] == [0, 0, -6] and items[3]["x"] == [1, 0, 0] and items[3]["y"] == [0, 1, 0]
    items += [
        size("spigot", {"faces": ["pilot.side(pilot_sk.c)"]}, "diameter", False, nom["spigot"], pilot_d, ISO,
             cls="f7"),
        size("od", {"faces": ["cap.side(cap_sk.c)"]}, "diameter", False, nom["od"], 120, ISO,
             tol=("general", "iso_2768_f")),
        size("thick", {"faces": ["cap.cap_start", "cap.cap_end"]}, "width", width_internal(bottom, top),
             nom["thick"], 25, ISO, tol=("general", "iso_2768_f")),
        size("tie_d", TIES_ON, "diameter", True, nom["tie_d"], 14, ISO, count=4, tol=("pm", 0.2)),
    ]
    items += gdt([
        ("od_run", {"faces": ["cap.side(cap_sk.c)"]},
         G.gdt("circular_runout", 0.05, "cylinder", "cap.side(cap_sk.c)", datums=[B])),
        ("face_run", {"faces": ["cap.cap_end"]}, G.gdt("total_runout", 0.05, "plane", "cap.cap_end", datums=[B])),
        ("pilot_flat", {"faces": ["pilot.cap_end"]}, G.gdt("flatness", 0.01, "plane", "pilot.cap_end")),
        ("top_par", {"faces": ["cap.cap_end"]}, G.gdt("parallelism", 0.03, "plane", "cap.cap_end", datums=[A],
                                                      angle=angle(top["normal"], False, ds["a"]))),
        ("tie_pos", TIES_ON, G.gdt("position", 0.2, "pattern", "ties", ["dia", "mmc"], [A, B], count=4)),
        ("port_pos", port_on, G.gdt("position", 0.1, "cylinder", "port", ["dia"], [A, B])),
    ], ds, ISO)
    items += finishing([
        {"kind": "finish", "name": "base", "ra": "6.3 um", "process": "removal"},
        {"kind": "finish", "name": "seal", "ra": "0.8 um", "process": "removal", "lay": "circular",
         "method": "turned"},
        {"kind": "finish", "name": "port_f", "ra": "3.2 um"},
        {"kind": "treatment", "name": "paint", "process": "painting", "text": "RAL 5015, outside only"},
        {"kind": "note", "name": "test", "text": "Pressure test to 350 bar", "flag": 1},
    ], {"base": ({"part": True}, None), "seal": ({"faces": ["pilot.side(pilot_sk.c)"]}, {"pilot.side(pilot_sk.c)"}),
        "port_f": (port_on, {"port.wall"}), "paint": ({"part": True}, None), "test": ({"part": True}, None)})
    return result(ISO, "iso_2768_f", ds, [thread("port", port_on, "7/8-14 UNF", 16.0)], items)


# --- 4. tie-rod head (ASME) --------------------------------------------------------------------------

HEAD = """\
  pmi standard=asme_y14_5_2018 {
    datum_feature a on=block.cap_start
    datum_feature b on=rod_bore
    datum_feature c on=block.side(plan.r.right)
    datum_system drf_abc datums=[a, b, c]
    size bore_d on=rod_bore class="H8"
    size thick on=[block.cap_start, block.cap_end] pm=0.1 mm
    size tie_d on=tie_x pm=0.2 mm
    gdt bore_perp on=rod_bore perpendicularity=0.02 mm dia datums=[a]
    gdt tie_pos on=tie_x position=0.25 mm dia mmc datums=[a, b max]
    gdt top_par on=block.cap_end parallelism=0.05 mm datums=[a]
    gdt seat_flat on=block.cap_start flatness=0.02 mm
    gdt side_perp on=block.side(plan.r.right) perpendicularity=0.05 mm datums=[a]
    finish base ra=250 uin
    finish bore_f on=rod_bore ra=16 uin process=removal lay=crossed method="honed"
    note n1 text="Groove edges free of burrs" on=rod_bore flag=1
  }
"""

HEAD_NOMINALS = {"bore_d": ["dia", [0, 0, 0], [0, 0, 1], 45, 52], "thick": ["width", [45, 0, 0], [45, 0, 40], [0, 0, 1]],
                 "tie_d": ["dia", [36, 36, 0], [0, 0, 1], 0, 1000]}


def head_pmi(p, faces, nom):
    a_face, top = plane(faces, [0, 0, -1], [0, 0, 0]), plane(faces, [0, 0, 1], [0, 0, 40])
    right = plane(faces, [1, 0, 0], [50, 0, 0])
    bore = cylinders(faces, [0, 0, 0], [0, 0, 1], 25)
    bore_names = split("rod_bore.wall", bore, lambda f: f["center"][2] < 20)   # the seal groove splits it
    assert all(f["inner"] for f in bore)
    bore_on = {"features": [bore_names]}
    ties = [cylinders(faces, [x, 36, 0], [0, 0, 1], 7) for x in (36, -36)]
    assert all(len(t) == 1 and t[0]["inner"] for t in ties)
    tie_on = {"features": [["tie.wall"], ["tie_x.wall"]]}
    port = tap(faces, [0, 0, 20], [1, 0, 0], "M18x1.5")
    assert len(port) == 1
    ax = axis_of(bore)
    ds = {"a": D.plane_datum(a_face["center"], outward=a_face["normal"]) | {"feature": "block.cap_start"},
          "b": D.axis_datum(ax[:3], ax[3:]) | {"feature": "rod_bore"},
          "c": D.plane_datum(right["center"], outward=right["normal"]) | {"feature": "block.side(plan.r.right)"}}
    A, B, BMAX = (("a",), None), (("b",), None), (("b",), "max")
    items = [datum_feature("a", {"faces": ["block.cap_start"]}), datum_feature("b", bore_on),
             datum_feature("c", {"faces": ["block.side(plan.r.right)"]}), datum_system("drf_abc", ["a", "b", "c"], ds)]
    assert items[3]["origin_mm"] == [0, 0, 0] and items[3]["x"] == [-1, 0, 0] and items[3]["y"] == [0, -1, 0]
    items += [
        size("bore_d", bore_on, "diameter", True, nom["bore_d"], 50, ASME, cls="H8"),
        size("thick", {"faces": ["block.cap_start", "block.cap_end"]}, "width", width_internal(a_face, top),
             nom["thick"], 40, ASME, tol=("pm", 0.1)),
        size("tie_d", tie_on, "diameter", True, nom["tie_d"], 14, ASME, count=2, tol=("pm", 0.2)),
    ]
    items += gdt([
        ("bore_perp", bore_on, G.gdt("perpendicularity", 0.02, "cylinder", "rod_bore", ["dia"], [A],
                                     angle=angle(ax[3:], True, ds["a"]))),
        ("tie_pos", tie_on, G.gdt("position", 0.25, "pattern", "tie_x", ["dia", "mmc"], [A, BMAX], count=2)),
        ("top_par", {"faces": ["block.cap_end"]}, G.gdt("parallelism", 0.05, "plane", "block.cap_end", datums=[A],
                                                        angle=angle(top["normal"], False, ds["a"]))),
        ("seat_flat", {"faces": ["block.cap_start"]}, G.gdt("flatness", 0.02, "plane", "block.cap_start")),
        ("side_perp", {"faces": ["block.side(plan.r.right)"]},
         G.gdt("perpendicularity", 0.05, "plane", "block.side(plan.r.right)", datums=[A],
               angle=angle(right["normal"], False, ds["a"]))),
    ], ds, ASME)
    items += finishing([
        {"kind": "finish", "name": "base", "ra": "250 uin"},
        {"kind": "finish", "name": "bore_f", "ra": "16 uin", "process": "removal", "lay": "crossed",
         "method": "honed"},
        {"kind": "note", "name": "n1", "text": "Groove edges free of burrs", "flag": 1},
    ], {"base": ({"part": True}, None), "bore_f": (bore_on, set(bore_names)), "n1": (bore_on, None)})
    port_on = {"features": [["port.wall"]]}
    return result(ASME, None, ds, [thread("port", port_on, "M18x1.5", 50.0)], items)


# --- 5. manifold (ISO, ISO 2768-1 m) -----------------------------------------------------------------

MANIFOLD = """\
  pmi standard=iso_1101_2017 general=iso_2768_m {
    datum_feature a on=block.cap_start
    datum_feature b on=block.side(plan.r.left)
    datum_feature c on=block.side(plan.r.bottom)
    datum_system drf_abc datums=[a, b, c]
    size length on=[block.side(plan.r.left), block.side(plan.r.right)]
    size height on=[block.cap_start, block.cap_end]
    size mount_d on=mount_row pm=0.2 mm
    gdt ports_pos on=ports position=0.2 mm dia datums=[a, b, c] composite=[(0.05 mm, [a])]
    gdt mount_pos on=mount_row position=0.3 mm dia mmc datums=[a, b, c]
    gdt seat_flat on=block.cap_start flatness=0.02 mm
    gdt top_par on=block.cap_end parallelism=0.05 mm datums=[a]
    finish base ra=3.2 um process=removal
    finish spots on=ports ra=1.6 um process=removal
    treatment anodize process=hard_anodizing thickness=25 um
    note plugs text="Plug the gallery and the cross drill after cleaning" on=[gallery_plug, cross_plug] flag=1
  }
"""


def ports_x(L):
    return [20 + i * (L - 40) / 3 for i in range(4)]


def manifold_nominals(p):
    L = p["len"]
    return {"length": ["width", [0, 40, 30], [L, 40, 30], [1, 0, 0]],
            "height": ["width", [30, 4, 0], [30, 4, 40], [0, 0, 1]],
            "mount_d": ["dia", [8, 8, 0], [0, 0, 1], 0, 1000]}


def manifold_pmi(p, faces, nom):
    L = p["len"]
    a_face, top = plane(faces, [0, 0, -1], [0, 0, 0]), plane(faces, [0, 0, 1], [0, 0, 40])
    left, right = plane(faces, [-1, 0, 0], [0, 0, 0]), plane(faces, [1, 0, 0], [L, 0, 0])
    front = plane(faces, [0, -1, 0], [0, 0, 0])
    ports = [tap(faces, [x, 30, 0], [0, 0, 1], "M18x1.5") for x in ports_x(L)]
    assert all(len(f) == 1 for f in ports)
    assert all(planes(faces, [0, 0, 1], [x, 30, 14]) for x in ports_x(L))   # the ports' floors, 26 mm deep
    mounts = [cylinders(faces, [x, 8, 0], [0, 0, 1], 4.5) for x in (8, L - 8)]
    assert all(len(f) == 1 and f[0]["inner"] for f in mounts)
    ports_on = {"features": [["port.wall"], ["ports.i2.wall"], ["ports.i3.wall"], ["ports.i4.wall"]]}
    mount_on = {"features": [["mount.wall"], ["mount_row.i2.wall"]]}
    ds = {"a": D.plane_datum(a_face["center"], outward=a_face["normal"]) | {"feature": "block.cap_start"},
          "b": D.plane_datum(left["center"], outward=left["normal"]) | {"feature": "block.side(plan.r.left)"},
          "c": D.plane_datum(front["center"], outward=front["normal"]) | {"feature": "block.side(plan.r.bottom)"}}
    A, B, C = (("a",), None), (("b",), None), (("c",), None)
    items = [datum_feature("a", {"faces": ["block.cap_start"]}),
             datum_feature("b", {"faces": ["block.side(plan.r.left)"]}),
             datum_feature("c", {"faces": ["block.side(plan.r.bottom)"]}), datum_system("drf_abc", ["a", "b", "c"], ds)]
    assert items[3]["origin_mm"] == [0, 0, 0] and items[3]["x"] == [1, 0, 0] and items[3]["y"] == [0, 1, 0]
    items += [
        size("length", {"faces": ["block.side(plan.r.left)", "block.side(plan.r.right)"]}, "width",
             width_internal(left, right), nom["length"], L, ISO, tol=("general", "iso_2768_m")),
        size("height", {"faces": ["block.cap_start", "block.cap_end"]}, "width", width_internal(a_face, top),
             nom["height"], 40, ISO, tol=("general", "iso_2768_m")),
        size("mount_d", mount_on, "diameter", True, nom["mount_d"], 9, ISO, count=2, tol=("pm", 0.2)),
    ]
    items += gdt([
        ("ports_pos", ports_on, G.gdt("position", 0.2, "pattern", "ports", ["dia"], [A, B, C], [(0.05, [A])],
                                      count=4)),
        ("mount_pos", mount_on, G.gdt("position", 0.3, "pattern", "mount_row", ["dia", "mmc"], [A, B, C], count=2)),
        ("seat_flat", {"faces": ["block.cap_start"]}, G.gdt("flatness", 0.02, "plane", "block.cap_start")),
        ("top_par", {"faces": ["block.cap_end"]}, G.gdt("parallelism", 0.05, "plane", "block.cap_end", datums=[A],
                                                        angle=angle(top["normal"], False, ds["a"]))),
    ], ds, ISO)
    walls = {w[0] for w in ports_on["features"]}
    items += finishing([
        {"kind": "finish", "name": "base", "ra": "3.2 um", "process": "removal"},
        {"kind": "finish", "name": "spots", "ra": "1.6 um", "process": "removal"},
        {"kind": "treatment", "name": "anodize", "process": "hard_anodizing", "thickness": "25 um"},
        {"kind": "note", "name": "plugs", "text": "Plug the gallery and the cross drill after cleaning", "flag": 1},
    ], {"base": ({"part": True}, None), "spots": (ports_on, walls), "anodize": ({"part": True}, None),
        "plugs": ({"connectors": ["gallery_plug", "cross_plug"]}, None)})
    # a tapped hole and its pattern: the hole with its one feature, the pattern with all four
    threads = [thread("port", {"features": [["port.wall"]]}, "M18x1.5", 26.0),
               thread("ports", ports_on, "M18x1.5", 26.0)]
    return result(ISO, "iso_2768_m", ds, threads, items)


# --- 6. grease pin (ISO, ISO 2768-1 f) ---------------------------------------------------------------

PIN = """\
  pmi standard=iso_1101_2017 general=iso_2768_f {
    datum_feature a on=pin.side(pin_sk.c)
    datum_feature b on=pin.cap_start
    datum_system drf_ab datums=[a, b]
    size pin_dia on=pin.side(pin_sk.c) class="f7"
    size length on=[pin.cap_start, pin.cap_end]
    size axial_d on=axial pm=0.1 mm
    gdt cyl on=pin.side(pin_sk.c) cylindricity=0.01 mm
    gdt end_run on=pin.cap_end total_runout=0.03 mm datums=[a]
    gdt end_perp on=pin.cap_start perpendicularity=0.02 mm datums=[a]
    gdt axial_pos on=axial position=0.1 mm dia datums=[a]
    finish base ra=3.2 um process=removal
    finish bearing on=pin.side(pin_sk.c) ra=0.4 um rz=2.5 um process=removal lay=circular method="ground"
    treatment hard on=pin.side(pin_sk.c) process=induction_hardening hardness=[50, 55] scale=hrc depth=1 mm
    note grease text="Fill with grease before assembly" on=axial flag=1
  }
"""


def pin_nominals(p):
    r = p["pin_d"] / 2
    return {"pin_dia": ["dia", [0, 0, 0], [0, 0, 1], p["pin_d"] - 1, p["pin_d"] + 1],
            "length": ["width", [r - 1, 0, 0], [r - 2.5, 0, p["pin_len"]], [0, 0, 1]],
            "axial_d": ["dia", [0, 0, 0], [0, 0, 1], 0, 10]}


def pin_pmi(p, faces, nom):
    d, L = p["pin_d"], p["pin_len"]
    side = cylinders(faces, [0, 0, 0], [0, 0, 1], d / 2)
    names = split("pin.side(pin_sk.c)", side, lambda f: f["center"][2] < L / 2)   # the groove splits it
    assert not any(f["inner"] for f in side)
    side_on = {"faces": names}
    start, end = plane(faces, [0, 0, -1], [0, 0, 0]), plane(faces, [0, 0, 1], [0, 0, L])
    axial = cylinders(faces, [0, 0, 0], [0, 0, 1], 4)
    assert len(axial) == 1 and axial[0]["inner"]
    axial_on = {"features": [["axial.wall"]]}
    ax = axis_of(side)
    ds = {"a": D.axis_datum(ax[:3], ax[3:]) | {"feature": "pin.side(pin_sk.c)"},
          "b": D.plane_datum(start["center"], outward=start["normal"]) | {"feature": "pin.cap_start"}}
    A = (("a",), None)
    items = [datum_feature("a", side_on), datum_feature("b", {"faces": ["pin.cap_start"]}),
             datum_system("drf_ab", ["a", "b"], ds)]
    assert items[2]["origin_mm"] == [0, 0, 0] and items[2]["x"] is None and items[2]["translations"] == 3
    items += [
        size("pin_dia", side_on, "diameter", False, nom["pin_dia"], d, ISO, cls="f7"),
        size("length", {"faces": ["pin.cap_start", "pin.cap_end"]}, "width", width_internal(start, end),
             nom["length"], L, ISO, tol=("general", "iso_2768_f")),
        size("axial_d", axial_on, "diameter", True, nom["axial_d"], 8, ISO, tol=("pm", 0.1)),
    ]
    items += gdt([
        ("cyl", side_on, G.gdt("cylindricity", 0.01, "cylinder", "pin.side(pin_sk.c)")),
        ("end_run", {"faces": ["pin.cap_end"]}, G.gdt("total_runout", 0.03, "plane", "pin.cap_end", datums=[A])),
        ("end_perp", {"faces": ["pin.cap_start"]},
         G.gdt("perpendicularity", 0.02, "plane", "pin.cap_start", datums=[A],
               angle=angle(start["normal"], False, ds["a"]))),
        ("axial_pos", axial_on, G.gdt("position", 0.1, "cylinder", "axial", ["dia"], [A])),
    ], ds, ISO)
    items += finishing([
        {"kind": "finish", "name": "base", "ra": "3.2 um", "process": "removal"},
        {"kind": "finish", "name": "bearing", "ra": "0.4 um", "rz": "2.5 um", "process": "removal",
         "lay": "circular", "method": "ground"},
        {"kind": "treatment", "name": "hard", "process": "induction_hardening", "hardness": [50, 55],
         "scale": "hrc", "depth": "1 mm"},
        {"kind": "note", "name": "grease", "text": "Fill with grease before assembly", "flag": 1},
    ], {"base": ({"part": True}, None), "bearing": (side_on, set(names)), "hard": (side_on, None),
        "grease": (axial_on, None)})
    return result(ISO, "iso_2768_f", ds, [], items)


# --- the parts ---------------------------------------------------------------------------------------

PARTS = {
    "hyd_rod_clevis": (CLEVIS, clevis_nominals, clevis_pmi),
    "hyd_rod_eye": (EYE, lambda p: EYE_NOMINALS, eye_pmi),
    "hyd_end_cap": (CAP, cap_nominals, cap_pmi),
    "hyd_tie_rod_head": (HEAD, lambda p: HEAD_NOMINALS, head_pmi),
    "hyd_manifold_4port": (MANIFOLD, manifold_nominals, manifold_pmi),
    "hyd_grease_pin": (PIN, pin_nominals, pin_pmi),
}


def block(name):
    return PARTS[name][0]


def nominals(name, params):
    return PARTS[name][1](params)


def pmi(name, ref, params):
    """The part's expected PMI at these parameters, from its build123d model `ref`."""
    _, nom_fn, fn = PARTS[name]
    faces, nom = run(ref, nom_fn(params))
    return fn(params, faces, nom)
