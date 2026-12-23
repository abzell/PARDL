#!/usr/bin/env python3
"""Corpus cases for the PMI block and its targets (spec/pmi.md): pmi_* cases.

The valid part is a plate with two holes, a pin hole and its pattern, and a channel milled across the
top after them, which splits the top face in two. Notes attach to the whole part, to faces (a split
face whole and one piece by a tag, two sides, a query), to features of size (a hole of two positions,
a pattern) and to connectors. The expected targets follow the naming rules of spec/naming.md; the
generator checks the geometry behind every name against the independent build123d model: the two
pieces of the top face in centroid order, the drilled cylinders at the positions their names give,
and the sides. The volume and box are closed-form, the holes in micrometres and the channel depth in
microinches. A configuration suppresses the pattern (I7001) and a sweep of the length keeps every
name. A second, featureless part has notes in ASME. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_pmi.py
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def bundle(d, name):
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')


W, T = 50.0, 12.0          # plate width and thickness
R_BOLT = 3.3               # d=6600 um
R_PIN = 4.0
DEPTH = 100000 * 25.4e-6   # 100000 uin = 2.54 mm
BOLTS = [(10.0, 40.0), (10.0, 10.0)]   # p1, p2 as written


def pins(l):
    return [(l - 15.0, 25.0), (l - 25.0, 25.0)]   # pin, row.i2


PLATE = (
    "  param l = 100 mm range(80 mm, 120 mm)\n"
    "  param msg = \"Drilled with the frame\"\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=l h=50 mm\n  }\n"
    "  extrude base from s.r distance=12 mm\n"
    "  hole bolts on=base.cap_end at=[(10 mm, 40 mm), (10 mm, 10 mm)] d=6600 um end=through_all\n"
    "  hole pin on=base.cap_end at=(l - 15 mm, 25 mm) d=8 mm end=through_all\n"
    "  linear_pattern row of=pin dir=-X count=2 spacing=10 mm\n"
    "  sketch g on base.cap_end {\n    rect c corner=(l / 2 - 5 mm, 0 mm) w=10 mm h=50 mm\n  }\n"
    "  extrude channel from g.c distance=-100000 uin op=subtract\n\n"
    "  tag top = base.cap_end#2\n"
    "  connector seat origin=base.cap_start z=-Z\n"
    "  connector holes from=bolts\n"
)
NOTES = (
    "  pmi standard=iso_1101_2017 {\n"
    "    note burrs text=\"Remove all burrs and sharp edges\"\n"
    "    note ground text=\"Ground flat\" on=base.cap_end\n"
    "    note scraped text=\"Scraped\" on=top\n"
    "    note sawn text=\"As sawn\" on=[base.side(s.r.left), base.side(s.r.right)]\n"
    "    note bores text=msg on=query(faces, type=cylinder, radius=3.3 mm)\n"
    "    note drilled text=\"Drilled in one setting\" on=bolts\n"
    "    note reamed text=\"Reamed\" on=row\n"
    "    note marks text=\"Inspection marks\" on=[seat, holes.p2]\n"
    "  }\n"
)
CONFIG = "\n  config bare { suppress row }\n"


def note(name, text, on):
    return {"name": name, "kind": "note", "text": text, "flag": None, "on": on}


def items(with_row=True):
    out = [
        note("burrs", "Remove all burrs and sharp edges", {"part": True}),
        note("ground", "Ground flat", {"faces": ["base.cap_end#1", "base.cap_end#2"]}),
        note("scraped", "Scraped", {"faces": ["base.cap_end#2"]}),
        note("sawn", "As sawn", {"faces": ["base.side(s.r.left)", "base.side(s.r.right)"]}),
        # a query lists in position order: p2 at y = 10 before p1 at y = 40
        note("bores", "Drilled with the frame", {"faces": ["bolts.p2.wall", "bolts.p1.wall"]}),
        # features of size in the order written: p1 then p2
        note("drilled", "Drilled in one setting", {"features": [["bolts.p1.wall"], ["bolts.p2.wall"]]}),
        note("reamed", "Reamed", {"features": [["pin.wall"], ["row.i2.wall"]]}),
        note("marks", "Inspection marks", {"connectors": ["seat", "holes.p2"]}),
    ]
    return [i for i in out if with_row or i["name"] != "reamed"]


def pmi(with_row=True):
    return {"standard": "iso_1101_2017", "general": None, "datums": {}, "threads": [], "items": items(with_row)}


def volume(l):
    return l * W * T - 2 * PI * R_BOLT ** 2 * T - 2 * PI * R_PIN ** 2 * T - 10 * W * DEPTH


def piece_centroids(l):
    """Closed-form centroids (x, y) of the two pieces of the top face, left first."""
    def centroid(x0, x1, holes, r):
        a = (x1 - x0) * W
        mx, my = a * (x0 + x1) / 2, a * W / 2
        for (hx, hy) in holes:
            a -= PI * r * r
            mx -= PI * r * r * hx
            my -= PI * r * r * hy
        return mx / a, my / a
    return [centroid(0.0, l / 2 - 5, BOLTS, R_BOLT), centroid(l / 2 + 5, l, pins(l), R_PIN)]


def ref(l):
    holes = "".join(f"shape = shape - Pos({x}, {y}, {T / 2}) * Cylinder({R_BOLT}, 40)\n" for x, y in BOLTS)
    holes += "".join(f"shape = shape - Pos({x}, {y}, {T / 2}) * Cylinder({R_PIN}, 40)\n" for x, y in pins(l))
    return (
        f"shape = Box({l}, {W}, {T}, align=(Align.MIN, Align.MIN, Align.MIN))\n" + holes
        + f"shape = shape - Pos({l / 2}, {W / 2}, {T - DEPTH / 2}) * Box(10, {W + 2}, {DEPTH})\n"
    )


# the geometry behind the names, from the build123d model
FACES_CODE = (
    "faces = {'top': [], 'cyl': [], 'sides': []}\n"
    "for f in shape.faces():\n"
    "    c = f.center(CenterOf.MASS)\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        n = f.normal_at(c)\n"
    f"        if abs(c.Z - {T}) < 1e-9 and n.Z > 0.5:\n"
    "            faces['top'].append([c.X, c.Y])\n"
    "        if abs(n.X) > 0.5:\n"
    "            faces['sides'].append(c.X)\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        faces['cyl'].append([round(f.radius, 9), c.X, c.Y])\n"
)


def check_geometry(name, l, got):
    want_top = piece_centroids(l)
    top = sorted(got["top"])   # the ordinal rule: centroid x first
    assert len(top) == 2, (name, top)
    for g, w in zip(top, want_top):
        assert abs(g[0] - w[0]) < 1e-6 and abs(g[1] - w[1]) < 1e-6, (name, g, w)
    cyl = sorted(got["cyl"])
    want = sorted([[R_BOLT, x, y] for x, y in BOLTS] + [[R_PIN, x, y] for x, y in pins(l)])
    assert len(cyl) == len(want), (name, cyl)
    for g, w in zip(cyl, want):
        assert all(abs(a - b) < 1e-6 for a, b in zip(g, w)), (name, g, w)
    # the query of radius 3.3 mm in position order is (10, 10) before (10, 40): p2 before p1
    bolts = [c[1:] for c in cyl if abs(c[0] - R_BOLT) < 1e-9]
    assert sorted(bolts) == [list(BOLTS[1]), list(BOLTS[0])], bolts
    sides = sorted(x for x in got["sides"])
    assert any(abs(x) < 1e-9 for x in sides) and any(abs(x - l) < 1e-9 for x in sides), sides


def run(l):
    code = REF_HEAD + ref(l) + "\n" + FACES_CODE + REF_TAIL.replace(
        "print(json.dumps({", "print(json.dumps({'faces': faces, ")
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1]), REF_HEAD + ref(l) + "\n" + REF_TAIL


def valid():
    name, title = "pmi_targets", "Notes on a plate's faces, holes and connectors"
    sweeps = []
    for l in (80.0, 120.0):
        got, _ = run(l)
        check_geometry(name, l, got["faces"])
        v = volume(l)
        assert abs(got["volume_mm3"] - v) < 1e-6 * v, (l, got["volume_mm3"], v)
        sweeps.append({"set": {"l": f"{l:g} mm"}, "volume_mm3": v, "bbox_min_mm": [0, 0, 0],
                       "bbox_max_mm": [l, W, T], "pmi": pmi()})
    got, code = run(100.0)
    check_geometry(name, 100.0, got["faces"])
    v = volume(100.0)
    if abs(got["volume_mm3"] - v) > 1e-6 * v:
        sys.exit(f"{name}: closed-form volume {v} disagrees with build123d {got['volume_mm3']}")
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], [0, 0, 0, 100.0, W, T]):
        assert abs(a - b) < 1e-5, (a, b)
    expected = {
        "note": "A plate l by 50 by 12 with two holes (d 6600 um, positions written top first), a pin "
                "hole and a pattern of it, then a channel 100000 uin deep across the top, which splits "
                "the top face into base.cap_end#1 (left) and #2. Notes on the whole part; on the split "
                "face without an ordinal (both pieces); on a tag of one piece (reported by its name); on "
                "two sides; on a query of the two holes (position order: p2 first); on the hole as two "
                "features of size (positions in the order written); on the pattern (the original keeps "
                "its name); on two connectors. The configuration bare suppresses the pattern and the "
                "note on it (I7001); the sweep of l keeps every name.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [100.0, W, T],
        "topology": {"solids": 1},
        "pmi": pmi(),
        "configs": {"bare": {"pmi": pmi(with_row=False), "info": ["I7001"]}},
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, PLATE + "\n" + NOTES + CONFIG))
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, code), indent=2) + "\n")
    write(os.path.join(d, "reference.py"), code)
    print("wrote", name)


def notes_only():
    name, title = "pmi_notes", "General notes on a part without features, in ASME"
    body = (
        "  param label = \"Hardened 50 to 55 HRC\"\n\n"
        "  pmi standard=asme_y14_5_2018 {\n"
        "    note edges text=\"Break all edges \\\"0.2 mm\\\" max\"\n"
        "    note heat text=label\n"
        "  }\n"
    )
    expected = {
        "note": "A part with no feature: its notes attach to the whole part. The text is reported after the "
                "string's escapes are read, and a string parameter gives its value. ASME as the standard.",
        "pmi": {"standard": "asme_y14_5_2018", "general": None, "datums": {}, "threads": [], "items": [
            note("edges", "Break all edges \"0.2 mm\" max", {"part": True}),
            note("heat", "Hardened 50 to 55 HRC", {"part": True}),
        ]},
    }
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def invalid(name, title, block, at, code, note_text, version="0.2", body=PLATE):
    text = source(name, title, body + ("\n" + block if block else ""), version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if t.strip() == at.strip()]
    assert len(lines) == 1, (name, lines)
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    expected = {"codes": [code], "lines": lines, "fails": True, "note": note_text}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def block(*lines, head="  pmi standard=iso_1101_2017 {"):
    return head + "\n" + "".join(f"    {x}\n" for x in lines) + "  }\n"


def one(name, title, line, code, note_text):
    invalid(name, title, block(line), line, code, note_text)


valid()
notes_only()
invalid("pmi_err_two_blocks", "Two PMI blocks",
        block("note a text=\"A\"") + "\n" + block("note b text=\"B\"", head="  pmi standard=asme_y14_5_2018 {"),
        "pmi standard=asme_y14_5_2018 {", "E7002", "A part has at most one pmi block.")
invalid("pmi_err_no_standard", "A PMI block without a standard",
        block("note a text=\"A\"", head="  pmi {"), "pmi {", "E7001", "standard= is required.")
invalid("pmi_err_standard", "An unknown standard",
        block("note a text=\"A\"", head="  pmi standard=din_7168 {"), "pmi standard=din_7168 {", "E2501",
        "The standard is asme_y14_5_2018 or iso_1101_2017.")
one("pmi_err_argument", "A note with an argument it does not take",
    "note a text=\"A\" size=3 mm", "E7001", "A note takes text= and on= only.")
one("pmi_err_text_missing", "A note without text",
    "note a on=base.cap_start", "E7001", "text= is required.")
one("pmi_err_text_empty", "A note with empty text",
    "note a text=\"\"", "E7001", "A note's text is not empty.")
one("pmi_err_text_type", "A note whose text is a length",
    "note a text=12 mm", "E2202", "text= is a string.")
one("pmi_err_mixed", "A target list of a face and a connector",
    "note a text=\"A\" on=[base.cap_start, seat]", "E7003", "One list holds references of one form.")
one("pmi_err_feature", "An extrusion as a feature of size",
    "note a text=\"A\" on=base", "E7003", "Only a hole, or a pattern or mirror of one, is a feature of size; "
    "name the extrusion's faces.")
invalid("pmi_err_name", "Two notes of one name",
        block("note a text=\"A\"", "note a text=\"B\" on=top"), "note a text=\"B\" on=top", "E7004",
        "Item names are unique within the block.")
one("pmi_err_twice", "One face named twice",
    "note a text=\"A\" on=[top, base.cap_end#2]", "E7005", "The tag top is base.cap_end#2, so the list names it "
    "twice.")
one("pmi_err_edge", "An edge as a target",
    "note a text=\"A\" on=edge(base.cap_start & base.side(s.r.left))", "E3005", "Targets are faces, holes or "
    "connectors; an edge is the wrong kind.")
one("pmi_err_unresolved", "A face that does not exist",
    "note a text=\"A\" on=base.side(s.r.middle)", "E3001", "The rectangle has no segment middle.")
one("pmi_err_kind", "An item kind that does not exist",
    "remark a text=\"A\"", "E1201", "remark is not a PMI item kind.")
invalid("pmi_err_version", "A PMI block under format 0.1",
        block("note a text=\"A\""), "pmi standard=iso_1101_2017 {", "E0001",
        "Under a 0.1 header pmi is a reserved word.", version="0.1",
        body="  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=20 mm\n  }\n"
             "  extrude base from s.r distance=5 mm\n")
invalid("pmi_err_unit_version", "A micrometre under format 0.1", "", "param ra = 0.8 um", "E0103",
        "Under a 0.1 header um is not a unit; it requires format 0.2.", version="0.1",
        body="  param ra = 0.8 um\n")
