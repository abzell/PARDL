#!/usr/bin/env python3
"""Tables and balloons of drawings (spec/drawing.md § Tables and balloons; #81).

Writes the `dtb_*` cases: parts lists (indented and flat, ISO and ASME headers, continuation over
two tables), a weldment's cut list, a weld table, balloons by instance, `items=auto` and a stack
balloon, and their errors and warnings. The BOM lines are worked out here from the assemblies' own
description by the rules of spec/assembly.md § BOM; each cell, the table's box, each balloon's tip
(the middle of the instance's longest visible piece, entered by hand for these boxes), centre and
leader are computed from the chapter's rules.

Usage: python3 corpus/tools/gen_drawing_tables.py
"""
import math
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT  # noqa: E402
import gen_drawings as gd  # noqa: E402
import gen_drawing_views as gv  # noqa: E402
from gen_drawing_dims import Fmt, add2, mul2, sub2, unit2, norm2, text_box, H, ADV  # noqa: E402
from gen_drawing_views import View, box_solid, orientation  # noqa: E402

ISO = gd.ISO
ANSI = gd.ANSI
EPS = 1e-6
ROW = 7.0
SQ = math.sqrt(0.5)
WIDTH = {"item": 20, "quantity": 12, "number": 35, "revision": 12, "description": 55, "kind": 25,
         "material": 30, "mass": 25, "length": 20, "vendor": 30, "vendor_number": 35, "file": 60,
         "config": 25, "name": 60, "type": 20, "size": 20, "between": 60}
HEAD_ISO = {"item": "Item", "quantity": "Qty", "number": "Number", "revision": "Rev",
            "description": "Description", "kind": "Kind", "material": "Material",
            "mass": "Mass (kg)", "length": "Length", "vendor": "Vendor",
            "vendor_number": "Vendor number", "file": "File", "config": "Config", "name": "Weld",
            "type": "Type", "size": "Size", "between": "Between"}
HEAD_ASME = {"item": "FIND NO.", "quantity": "QTY", "number": "PART NO.", "revision": "REV",
             "description": "DESCRIPTION", "kind": "KIND", "material": "MATERIAL",
             "mass": "MASS (kg)", "length": "LENGTH", "vendor": "VENDOR",
             "vendor_number": "VENDOR NO.", "file": "FILE", "config": "CONFIG", "name": "WELD",
             "type": "TYPE", "size": "SIZE", "between": "BETWEEN"}
# every header fits its column (spec/drawing.md § Tables)
for _heads in (HEAD_ISO, HEAD_ASME):
    for _k, _h in _heads.items():
        assert ADV * H * len(_h) <= WIDTH[_k] - 3 + 1e-12, (_k, _h)


# --- the stand: a base, a column (a made sub-assembly: a post and a purchased cap), two pads ---------

def block(name, title, w, d, t, number, extra=""):
    return (f'pardl 0.2\n\npart {name} "{title}" {{\n'
            '  material "S235" density=7.85 g/cm^3\n'
            f'  meta number="{number}"{extra}\n\n'
            "  sketch s on plane.XY {\n"
            f"    rect r center=(0 mm, 0 mm) w={w} mm h={d} mm\n"
            "  }\n"
            f"  extrude body from s.r distance={t} mm\n"
            "}\n")


def kg(w, d, t):
    return w * d * t * 7.85e-6


def stand_files(base_title="Base", extra=""):
    column = ('pardl 0.2\n\nassembly column "Column" {\n'
              '  meta number="CO-1"\n\n'
              '  instance post = part("../parts/post.pdlprt") at=(0 mm, 0 mm, 10 mm)\n'
              '  instance cap = part("../parts/cap.pdlprt") at=(0 mm, 0 mm, 50 mm)\n\n'
              "  ground post\n"
              "  ground cap\n"
              "}\n")
    stand = ('pardl 0.2\n\nassembly stand "Stand" {\n'
             '  instance base = part("../parts/base.pdlprt")\n'
             '  instance column = assembly("column.pdlasm")\n'
             '  instance pad1 = part("../parts/pad.pdlprt") at=(-40 mm, 0 mm, -5 mm)\n'
             '  instance pad2 = part("../parts/pad.pdlprt") at=(40 mm, 0 mm, -5 mm)\n'
             f"{extra}\n"
             "  ground base\n"
             "  ground column\n"
             "  ground pad1\n"
             "  ground pad2\n"
             "}\n")
    return {"parts/base.pdlprt": block("base", base_title, 100, 60, 10, "BS-1"),
            "parts/post.pdlprt": block("post", "Post", 20, 20, 40, "PO-1"),
            "parts/cap.pdlprt": block("cap", "Cap", 30, 30, 5, "CP-1",
                                      ' kind=purchased vendor="Acme"'),
            "parts/pad.pdlprt": block("pad", "Pad", 10, 10, 5, "PD-1"),
            "assemblies/column.pdlasm": column,
            "assemblies/stand.pdlasm": stand}


# The stand's BOM (spec/assembly.md § BOM): the top level's members are base, column, pad1, pad2; the
# column is made, so its line has the post and the cap as children; the flat BOM walks the members
# depth first.
LINE = {
    "base": dict(number="BS-1", description="Base", kind="made", material="S235", vendor=None,
                 mass=kg(100, 60, 10)),
    "column": dict(number="CO-1", description="Column", kind="made", material=None, vendor=None,
                   mass=kg(20, 20, 40) + kg(30, 30, 5)),
    "post": dict(number="PO-1", description="Post", kind="made", material="S235", vendor=None,
                 mass=kg(20, 20, 40)),
    "cap": dict(number="CP-1", description="Cap", kind="purchased", material="S235", vendor="Acme",
                mass=kg(30, 30, 5)),
    "pad": dict(number="PD-1", description="Pad", kind="made", material="S235", vendor=None,
                mass=kg(10, 10, 5)),
}
INDENTED = [("1", "base", 1), ("2", "column", 1), ("2.1", "post", 1), ("2.2", "cap", 1),
            ("3", "pad", 2)]
FLAT = [("1", "base", 1), ("2", "post", 1), ("3", "cap", 1), ("4", "pad", 2)]
TOP_LINE = {"base": 1, "column.post": 2, "column.cap": 2, "pad1": 3, "pad2": 3}  # indented
FLAT_LINE = {"base": 1, "column.post": 2, "column.cap": 3, "pad1": 4, "pad2": 4}
assert abs(LINE["column"]["mass"] - 0.160925) < 1e-12


def cell(col, key, item, qty, f):
    if col == "item":
        return item
    if col == "quantity":
        return str(qty)
    if col == "mass":
        m = LINE[key]["mass"]
        return f.raw(m, 3, keep_zeros=True, leading_zero=True)
    v = LINE[key][col]
    return "" if v is None else v


def table(sheet, at, columns, rows, std="iso", grow="up"):
    """A table's result: its box, columns and rows (the header first)."""
    heads = HEAD_ISO if std == "iso" else HEAD_ASME
    width = sum(WIDTH[c] for c in columns)
    n = len(rows) + 1
    x0, y0 = at
    box = [x0, y0, x0 + width, y0 + n * ROW] if grow == "up" else [x0, y0 - n * ROW, x0 + width, y0]
    out_rows = [[heads[c] for c in columns]] + rows
    for r in out_rows:
        for c, t in zip(columns, r):
            assert ADV * H * len(t) <= WIDTH[c] - 3 + 1e-12, (c, t)  # no W9021 in valid cases
    return {"sheet": sheet, "box_mm": [float(v) for v in box], "columns": list(columns),
            "rows": out_rows}


def bom_rows(lines, columns, f):
    return [[cell(c, key, item, qty, f) for c in columns] for item, key, qty in lines]


# --- views and balloons --------------------------------------------------------------------------

STAND_SOLIDS = [box_solid(-50, 50, -30, 30, 0, 10), box_solid(-10, 10, -10, 10, 10, 50),
                box_solid(-15, 15, -15, 15, 50, 55), box_solid(-45, -35, -5, 5, -5, 0),
                box_solid(35, 45, -5, 5, -5, 0)]
# The middle of each instance's longest visible piece in the front view (x, z), worked out by hand:
# - base: its front face's edges; the bottom and top edges (100 mm) tie, the bottom one's middle
#   comes first by y;
# - post: its bottom edge lies on the base's nearer top edge and its top edge under the cap's
#   nearer bottom edge, so its two vertical edges (40 mm) remain; the left one comes first by x;
# - cap: bottom and top edges (30 mm) tie: the bottom one;
# - pads: the top edge lies on the base's nearer bottom edge; the bottom edge (10 mm) remains.
FRONT_TIP = {"base": (0, 0), "column.post": (-10, 30), "column.cap": (0, 50),
             "pad1": (-40, -5), "pad2": (40, -5)}


def front_view(at):
    return View("front", "s1", orientation("front"), 1, STAND_SOLIDS, center=at)


def exit_point(box, c, d):
    """Where the ray c + t d leaves the box."""
    ts = []
    for i, (lo, hi) in enumerate(((box[0], box[2]), (box[1], box[3]))):
        if d[i] > 1e-12:
            ts.append((hi - c[i]) / d[i])
        elif d[i] < -1e-12:
            ts.append((lo - c[i]) / d[i])
    t = min(ts)
    return add2(c, mul2(d, t))


def balloon(view, item, instance, tip_plane, at=None):
    tip = (view.center[0] + view.scale * (tip_plane[0] - view.mid[0]),
           view.center[1] + view.scale * (tip_plane[1] - view.mid[1]))
    c = view.center
    if at is None:
        d = (SQ, SQ) if norm2(sub2(tip, c)) < 1e-9 else unit2(sub2(tip, c))
        centre = add2(exit_point(view.box, c, d), mul2(d, 10.0))
    else:
        centre = at
    end = add2(centre, mul2(unit2(sub2(tip, centre)), 5.0))
    return {"item": item, "instance": instance, "tip_mm": [float(v) for v in tip],
            "center_mm": [float(v) for v in centre],
            "leader_mm": [[float(v) for v in tip], [float(v) for v in end]]}


def balloons_of(view, kind, items):
    return {"view": view.name, "kind": kind, "balloons": items}


def check_clear(tables, balloons, views, tname):
    """Tables clear of the frame, the template's rectangles, the views and each other; balloons
    clear of each other and of the frame and template."""
    fl, fb, fr, ft = gd.frame(gd.STD[tname])
    rects = gv.keepouts(tname)

    def apart(a, b):
        return min(a[2], b[2]) - max(a[0], b[0]) <= EPS or min(a[3], b[3]) - max(a[1], b[1]) <= EPS

    boxes = [t["box_mm"] for t in tables.values()]
    for i, b in enumerate(boxes):
        assert b[0] >= fl - EPS and b[1] >= fb - EPS and b[2] <= fr + EPS and b[3] <= ft + EPS, b
        for k in rects + [v.box for v in views] + boxes[i + 1:]:
            assert apart(b, k), (b, k)
    circles = [[c - 5 for c in x["center_mm"]] + [c + 5 for c in x["center_mm"]]
               for bl in balloons.values() for x in bl["balloons"]]
    circles = [[c[0], c[1], c[2], c[3]] for c in circles]
    for i, b in enumerate(circles):
        assert b[0] >= fl and b[1] >= fb and b[2] <= fr and b[3] <= ft, b
        for k in rects + circles[i + 1:] + boxes:
            assert apart(b, k), (b, k)


def drawing(name, body, header="", of='assembly("../assemblies/stand.pdlasm")'):
    return gd.drawing(name, body, header=header, of=of)


def case(name, files, expected, note, tname="iso_a3", views=()):
    if "tables" in expected or "balloons" in expected:
        check_clear(expected.get("tables", {}), expected.get("balloons", {}), views, tname)
    gd.case(name, files, expected, note=note)


# --- cases -----------------------------------------------------------------------------------------

def stand_case():
    f = Fmt()
    front = front_view((150, 200))
    assert front.box == (100, 170, 200, 230)
    cols = ["item", "number", "description", "quantity"]
    flat_cols = ["item", "number", "kind", "material", "mass", "vendor"]
    tables = {
        "parts": table("s1", (230, 65), cols, bom_rows(INDENTED, cols, f)),
        "flat": table("s1", (20, 287), flat_cols, bom_rows(FLAT, flat_cols, f), grow="down"),
    }
    assert tables["flat"]["rows"][3] == ["3", "CP-1", "purchased", "S235", "0,035", "Acme"]
    assert tables["flat"]["rows"][4][4] == "0,004"  # 0.003925 kg
    balloons = {
        "b_cap": balloons_of(front, "item_of", [balloon(front, 2, "column.cap", FRONT_TIP["column.cap"])]),
        "b_pad": balloons_of(front, "item_of", [balloon(front, 3, "pad2", FRONT_TIP["pad2"],
                                                        at=(220.0, 150.0))]),
        "auto": balloons_of(front, "auto", [balloon(front, 1, "base", FRONT_TIP["base"])]),
    }
    assert balloons["b_cap"]["balloons"][0]["center_mm"] == [150.0, 240.0]
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(150 mm, 200 mm)",
            "bom_table parts on=s1 at=(230 mm, 65 mm)",
            "bom_table flat on=s1 at=(20 mm, 287 mm) columns=[item, number, kind, material, mass, "
            "vendor] structure=flat grow=down",
            "balloon b_cap in=front item_of=column.cap",
            "balloon b_pad in=front item_of=pad2 at=(220 mm, 150 mm)",
            "balloon auto in=front items=auto"]
    files = stand_files()
    files["drawings/dtb_stand.pdldrw"] = drawing("dtb_stand", body)
    case("dtb_stand", files, {"codes": [], "fails": False, "tables": tables, "balloons": balloons},
         views=[front],
         note="A stand (a base, a column sub-assembly of a post and a purchased cap, two pads) with "
              "an indented parts list on the title block (the header at the bottom, items 2.1 and "
              "2.2 under the column) and a flat one growing down from the frame's top left corner "
              "(kind, material, mass with three places, vendor). The cap's balloon carries the "
              "column's item 2 (an indented list balloons a top-level line); a pad's balloon is "
              "placed by `at=`; `items=auto` balloons only the base, the one line left.")


def flat_case():
    f = Fmt("asme")
    front = front_view((120, 150))
    cols = ["item", "quantity", "number", "description"]
    rows = bom_rows(FLAT, cols, f)
    tables = {"p1": table("s1", (241.3, 67.7), cols, rows[:2], std="asme"),
              "p2": table("s1", (241.3, 88.7), cols, rows[2:], std="asme")}
    assert tables["p1"]["box_mm"][3] == 88.7
    items = [balloon(front, FLAT_LINE[i], i, FRONT_TIP[i])
             for i in ("base", "column.post", "column.cap", "pad1")]
    balloons = {"all": balloons_of(front, "auto", items)}
    assert items[3]["center_mm"] == [72.0, 114.0]
    body = [f"sheet s1 size=ansi_b {ANSI}",
            "view front on=s1 orient=front at=(120 mm, 150 mm)",
            "bom_table p1 on=s1 at=(241.3 mm, 67.7 mm) columns=[item, quantity, number, "
            "description] structure=flat rows=2",
            "bom_table p2 on=s1 at=(241.3 mm, 88.7 mm) columns=[item, quantity, number, "
            "description] structure=flat continues=p1",
            "balloon all in=front items=auto"]
    files = stand_files()
    files["drawings/dtb_flat_asme.pdldrw"] = drawing("dtb_flat_asme", body, header=" standard=asme")
    case("dtb_flat_asme", files, {"codes": [], "fails": False, "tables": tables,
                                  "balloons": balloons},
         tname="ansi_b", views=[front],
         note="The stand under ASME: a flat parts list in two tables, the first showing two "
              "entries (`rows=2`) and the second continuing it above, with ASME headers "
              "(`FIND NO.`, `QTY`, `PART NO.`, `DESCRIPTION`); `items=auto` balloons every flat "
              "line in item order, each on the ray from the view's centre through its tip, 10 mm "
              "beyond the view's box (the pad's tip lies on the box's edge).")


def weld_files():
    asm = ('pardl 0.2\n\nassembly frame_asm "A welded frame and a clip" {\n'
           '  instance base = part("../parts/base.pdlprt") weldment=frame\n'
           '  instance post = part("../parts/post.pdlprt") at=(0 mm, 0 mm, 10 mm) weldment=frame\n'
           '  instance clip = part("../parts/clip.pdlprt") at=(100 mm, 0 mm, 0 mm)\n\n'
           "  ground base\n"
           "  ground post\n"
           "  ground clip\n\n"
           "  weld w1 between=[post, base] type=fillet size=6 mm\n"
           "}\n")
    return {"parts/base.pdlprt": block("base", "Base", 100, 60, 10, "BS-1"),
            "parts/post.pdlprt": block("post", "Post", 20, 20, 40, "PO-1"),
            "parts/clip.pdlprt": block("clip", "Clip", 20, 20, 10, "CL-1"),
            "assemblies/frame_asm.pdlasm": asm}


def weld_case():
    f = Fmt()

    def m(v):
        return f.raw(v, 3, keep_zeros=True, leading_zero=True)
    frame_kg = kg(100, 60, 10) + kg(20, 20, 40)  # no bead
    cols = ["item", "description", "quantity", "mass"]
    parts = [["1", "frame", "1", m(frame_kg)], ["1.1", "Base", "1", m(kg(100, 60, 10))],
             ["1.2", "Post", "1", m(kg(20, 20, 40))], ["2", "Clip", "1", m(kg(20, 20, 10))]]
    assert [r[3] for r in parts] == ["0,597", "0,471", "0,126", "0,031"]
    cut_cols = ["item", "number", "description", "quantity"]
    cut = [["1", "BS-1", "Base", "1"], ["2", "PO-1", "Post", "1"]]
    # the weld: a 6 mm fillet along the post's foot, four edges of 20 mm
    weld_cols = ["name", "type", "size", "length", "between"]
    welds = [["w1", "fillet", "z6", "80", "post, base"]]
    tables = {"parts": table("s1", (230, 65), cols, parts),
              "cut": table("s1", (20, 287), cut_cols, cut, grow="down"),
              "welds": table("s1", (20, 240), weld_cols, welds, grow="down")}
    body = [f"sheet s1 size=a3 {ISO}",
            "bom_table parts on=s1 at=(230 mm, 65 mm) columns=[item, description, quantity, mass]",
            "bom_table cut on=s1 at=(20 mm, 287 mm) weldment=frame grow=down",
            "weld_table welds on=s1 at=(20 mm, 240 mm) grow=down"]
    files = weld_files()
    files["drawings/dtb_weld.pdldrw"] = drawing("dtb_weld", body,
                                                of='assembly("../assemblies/frame_asm.pdlasm")')
    case("dtb_weld", files, {"codes": [], "fails": False, "tables": tables},
         note="A weldment's tables: the parts list (the weldment `frame` as item 1 with its cut list "
              "as 1.1 and 1.2, its mass the sum of its members'), the cut list alone "
              "(`weldment=frame`, numbered as its own list), and the weld table: a fillet weld "
              "`z6` along the post's foot, its length the welded length (4 x 20 mm).")


def stack_case():
    plate = ('pardl 0.2\n\npart plate "Plate with two clearance holes" {\n'
             '  material "S235" density=7.85 g/cm^3\n'
             '  meta number="PL-2"\n\n'
             "  sketch s on plane.XY {\n"
             "    rect r center=(0 mm, 0 mm) w=80 mm h=40 mm\n"
             "  }\n"
             "  extrude body from s.r distance=10 mm\n"
             "  hole bolt on=body.cap_end at=[(-25 mm, 0 mm), (25 mm, 0 mm)] d=9 mm\n\n"
             "  connector seat from=bolt\n"
             "}\n")
    asm = ('pardl 0.2\n\nassembly joint "Two plates bolted at both holes" {\n'
           '  instance frame = part("../parts/plate.pdlprt")\n'
           '  instance cover = part("../parts/plate.pdlprt") at=(0 mm, 0 mm, 10 mm)\n\n'
           "  ground frame\n"
           "  ground cover\n\n"
           '  fastener m8 at=cover.seat through=[cover, frame] bolt="lib:std/iso4762.pdlprt" '
           'size="M8" washer="lib:std/iso7089.pdlprt" nut="lib:std/iso4032.pdlprt"\n'
           "}\n")
    top = View("top", "s1", orientation("top"), 1, [box_solid(-40, 40, -20, 20, 0, 20)],
               center=(150, 150))
    # BOM by first appearance: the plates (one line of two), then the stacks' bolt, washer, nut
    item = {"m8.i1.bolt": 2, "m8.i1.washer1": 3, "m8.i1.washer2": 3, "m8.i1.nut": 4}
    # the bolt's head seen from above is a whole circle (dk 13 mm about the first seat): its middle
    # lies at (sqrt 1/2, sqrt 1/2) from the centre
    first = balloon(top, 2, "m8.i1.bolt", (-25 + 6.5 * SQ, 6.5 * SQ))
    items = [first]
    for k, inst in enumerate(("m8.i1.washer1", "m8.i1.washer2", "m8.i1.nut"), start=1):
        c = [first["center_mm"][0], first["center_mm"][1] + 10.0 * k]
        items.append({"item": item[inst], "instance": inst, "tip_mm": None, "center_mm": c,
                      "leader_mm": None})
    balloons = {"bolts": balloons_of(top, "stack", items)}
    body = [f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(150 mm, 150 mm)",
            "stack_balloon bolts in=top of=m8"]
    files = {"parts/plate.pdlprt": plate, "assemblies/joint.pdlasm": asm,
             "drawings/dtb_stack.pdldrw": drawing("dtb_stack", body,
                                                  of='assembly("../assemblies/joint.pdlasm")')}
    case("dtb_stack", files, {"codes": [], "fails": False, "balloons": balloons}, views=[top],
         note="A stack balloon for the first stack of a through-bolted fastener seen from above: "
              "the bolt's balloon on a leader to its head's circle, then the washers' and the "
              "nut's balloons stacked 10 mm above it without leaders. Items by first appearance: "
              "the plates 1, the bolt 2, the washers 3, the nut 4.")


def warnings():
    def warn(name, codes, note, body, files=None):
        files = dict(files or stand_files())
        files[f"drawings/{name}.pdldrw"] = drawing(
            name, [f"sheet s1 size=a3 {ISO}", "view front on=s1 orient=front at=(150 mm, 200 mm)",
                   "view top on=s1 projected_from=front direction=down gap=40 mm"] + body)
        gd.case(name, files, {"codes": codes, "fails": False}, note=note)

    warn("dtb_warn_cell", ["W9021"], "A description (45 characters) wider than its 55 mm column "
         "less 3 mm: the text is kept whole.", ["bom_table parts on=s1 at=(230 mm, 65 mm)"],
         files=stand_files(base_title="Base plate, flame cut, welded and painted RAL"))
    warn("dtb_warn_rows", ["W9022"], "A flat list of four lines in a table of `rows=2` that no "
         "table continues.",
         ["bom_table parts on=s1 at=(230 mm, 65 mm) structure=flat rows=2"])
    warn("dtb_warn_auto", ["W9023", "W9023"], "`items=auto` in the top view only: the post lies "
         "under the cap and the pads under the base, so no view of the statement shows their "
         "lines: `W9023` once for each.",
         ["bom_table parts on=s1 at=(230 mm, 65 mm) structure=flat",
          "balloon all in=top items=auto"])


def errors():
    def err(name, codes, note, body, files=None, of='assembly("../assemblies/stand.pdlasm")',
            views=True):
        files = dict(files or stand_files())
        head = [f"sheet s1 size=a3 {ISO}"]
        if views:
            head += ["view front on=s1 orient=front at=(150 mm, 200 mm)",
                     "view top on=s1 projected_from=front direction=down gap=40 mm"]
        files[f"drawings/{name}.pdldrw"] = drawing(name, head + body, of=of)
        gd.case(name, files, {"codes": codes, "fails": True}, note=note)

    err("dtb_err_part", ["E9001"], "A parts list in a drawing of a part.",
        ["bom_table parts on=s1 at=(230 mm, 65 mm)"],
        files={"parts/base.pdlprt": block("base", "Base", 100, 60, 10, "BS-1")},
        of='part("../parts/base.pdlprt")')
    err("dtb_err_column", ["E2501"], "An unknown column.",
        ["bom_table parts on=s1 at=(230 mm, 65 mm) columns=[item, colour]"])
    err("dtb_err_structure", ["E2501"], "An unknown structure.",
        ["bom_table parts on=s1 at=(230 mm, 65 mm) structure=tree"])
    err("dtb_err_rows", ["E9001"], "`rows=0`.",
        ["bom_table parts on=s1 at=(230 mm, 65 mm) rows=0"])
    err("dtb_err_weldment", ["E6001"], "`weldment=` names no weldment of the assembly.",
        ["bom_table cut on=s1 at=(230 mm, 65 mm) weldment=base"])
    err("dtb_err_continues_rows", ["E9001"], "A table continues one without `rows=`.",
        ["bom_table p1 on=s1 at=(230 mm, 65 mm)",
         "bom_table p2 on=s1 at=(230 mm, 120 mm) continues=p1"])
    err("dtb_err_continues_content", ["E9001"], "A table continues one with other columns.",
        ["bom_table p1 on=s1 at=(230 mm, 65 mm) rows=2",
         "bom_table p2 on=s1 at=(230 mm, 100 mm) columns=[item, quantity] continues=p1"])
    err("dtb_err_continues_cycle", ["E9001"], "Two tables that continue each other.",
        ["bom_table p1 on=s1 at=(230 mm, 65 mm) rows=2 continues=p2",
         "bom_table p2 on=s1 at=(230 mm, 100 mm) rows=2 continues=p1"])
    err("dtb_err_continues_twice", ["E9001"], "Two tables that continue one table.",
        ["bom_table p1 on=s1 at=(230 mm, 65 mm) rows=2",
         "bom_table p2 on=s1 at=(230 mm, 100 mm) continues=p1",
         "bom_table p3 on=s1 at=(230 mm, 140 mm) continues=p1"])
    err("dtb_err_outside", ["E9010"], "A table that leaves the frame on the right (390 + 122 mm).",
        ["bom_table parts on=s1 at=(390 mm, 200 mm)"])
    err("dtb_err_overlap", ["E9011"], "A table over the front view.",
        ["bom_table parts on=s1 at=(120 mm, 190 mm)"])
    err("dtb_err_item_unknown", ["E6001"], "`item_of=` names no instance.",
        ["balloon b1 in=front item_of=foot"])
    shim = ('  instance shim = part("../parts/pad.pdlprt") at=(60 mm, -20 mm, 0 mm) bom=exclude\n'
            "  ground shim\n")
    err("dtb_err_no_line", ["E9024"], "A balloon for an excluded instance, which has no line.",
        ["balloon b1 in=front item_of=shim"], files=stand_files(extra=shim))
    err("dtb_err_hidden", ["E9017"], "A pad lies under the base, hidden from above: an orphan.",
        ["balloon b1 in=top item_of=pad1"])
    err("dtb_err_stack", ["E6001"], "`stack_balloon` names no fastener stack.",
        ["stack_balloon b1 in=front of=bolts"])
    err("dtb_err_balloon_part", ["E9001"], "A balloon in a drawing of a part.",
        ["balloon b1 in=front item_of=base"],
        files={"parts/base.pdlprt": block("base", "Base", 100, 60, 10, "BS-1")},
        of='part("../parts/base.pdlprt")')


def main():
    for d in os.listdir(ROOT):
        if d.startswith("dtb_"):
            shutil.rmtree(os.path.join(ROOT, d))
    stand_case()
    flat_case()
    weld_case()
    stack_case()
    warnings()
    errors()


if __name__ == "__main__":
    main()
