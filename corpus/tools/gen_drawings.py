#!/usr/bin/env python3
"""Drawing files, sheets, templates, title blocks and revision tables (spec/drawing.md; #77).

Writes the standard templates `library/std/templates/iso_a3.pdldrw` and `ansi_b.pdldrw`, then the
`drw_*` cases. Each case is a bundle whose entry is a drawing in `drawings/`, of a part (or an
assembly) in `parts/` (`assemblies/`). The expected sheets (sizes, scales and their texts, frames,
zones and the text of every template field) and revisions follow from the sources by the rules of
spec/drawing.md; masses are closed forms (a plate with a bore), asserted here.

Usage: python3 corpus/tools/gen_drawings.py
"""
import json
import math
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT, write  # noqa: E402

LIB = os.path.join(ROOT, "..", "library", "std", "templates")

SIZES = {"a0": (841, 1189), "a1": (594, 841), "a2": (420, 594), "a3": (297, 420), "a4": (210, 297),
         "ansi_a": (215.9, 279.4), "ansi_b": (279.4, 431.8), "ansi_c": (431.8, 558.8),
         "ansi_d": (558.8, 863.6), "ansi_e": (863.6, 1117.6)}


def num(x):
    """A number as canonical source writes it: the shortest decimal, no trailing zeros."""
    x = round(float(x), 9)
    if x == int(x):
        return str(int(x))
    s = f"{x:.9f}".rstrip("0").rstrip(".")
    return s


def mm(x):
    return f"{num(x)} mm"


def pt(x, y):
    return f"({mm(x)}, {mm(y)})"


def sheet_dims(size, orientation=None):
    if isinstance(size, tuple):
        return size
    short, long_ = SIZES[size]
    if orientation is None:
        orientation = "portrait" if size == "a4" else "landscape"
    return (long_, short) if orientation == "landscape" else (short, long_)


def scale_text(s):
    def r(v):
        return num(round(v, 4))
    return f"{r(s)}:1" if s >= 1 else f"1:{r(1 / s)}"


def size_text(size):
    if isinstance(size, tuple):
        return f"{num(round(size[0], 4))} x {num(round(size[1], 4))}"
    return size.upper().replace("_", " ")


def mass_text(kg):
    q = math.floor(kg * 1000 + 0.5) / 1000
    assert abs(kg * 1000 - round(kg * 1000) - 0.5) > 1e-6, "mass too near a tie"
    return f"{q:.3f} kg"


# --- templates -------------------------------------------------------------------------------------

FIELDS = ["owner", "title", "number", "revision", "date", "sheet", "scale", "size", "mass",
          "material", "tolerances", "drawn_by", "checked_by", "approved_by", "document_type"]
DEFAULTS = {"title": "model.title", "number": "model.meta.number",
            "revision": "model.meta.revision", "sheet": "sheet.label", "scale": "sheet.scale",
            "size": "sheet.size", "mass": "model.mass", "material": "model.material"}
LABELS = {"owner": "OWNER", "title": "TITLE", "number": "NUMBER", "revision": "REV",
          "date": "DATE", "sheet": "SHEET", "scale": "SCALE", "size": "SIZE", "mass": "MASS",
          "material": "MATERIAL", "tolerances": "TOLERANCES", "drawn_by": "DRAWN",
          "checked_by": "CHECKED", "approved_by": "APPROVED", "document_type": "DOCUMENT TYPE"}


def title_block(x0, w, y0):
    """The title block of the standard templates: lines, labels and fields, lower left (x0, y0)."""
    out = [f"  rect at={pt(x0, y0)} size=({mm(w)}, {mm(48)}) weight=thick"]
    for y in (12, 24, 32, 40):
        out.append(f"  line from={pt(x0, y0 + y)} to={pt(x0 + w, y0 + y)}")
    for f in (0.75, 0.875):
        out.append(f"  line from={pt(x0 + w * f, y0)} to={pt(x0 + w * f, y0 + 12)}")
    for f in (0.25, 0.5, 0.75):
        out.append(f"  line from={pt(x0 + w * f, y0 + 24)} to={pt(x0 + w * f, y0 + 48)}")
    # (field, x share, row bottom, row height)
    cells = [("number", 0, 0, 12), ("revision", 0.75, 0, 12), ("sheet", 0.875, 0, 12),
             ("title", 0, 12, 12),
             ("material", 0, 24, 8), ("mass", 0.25, 24, 8), ("scale", 0.5, 24, 8), ("size", 0.75, 24, 8),
             ("drawn_by", 0, 32, 8), ("checked_by", 0.25, 32, 8), ("approved_by", 0.5, 32, 8),
             ("date", 0.75, 32, 8),
             ("owner", 0, 40, 8), ("document_type", 0.25, 40, 8), ("tolerances", 0.5, 40, 8)]
    order = {f: i for i, f in enumerate(FIELDS)}
    cells.sort(key=lambda c: order[c[0]])
    for field, share, bottom, height in cells:
        x = x0 + w * share + 1
        out.append(f'  text "{LABELS[field]}" at={pt(x, y0 + bottom + height - 2.5)} height=1.8 mm')
        big = 5 if height == 12 else 3.5
        default = f" default={DEFAULTS[field]}" if field in DEFAULTS else ""
        out.append(f"  field {field} at={pt(x, y0 + bottom + 1.5)} height={mm(big)}{default}")
    out.append(f"  projection_symbol at={pt(x0 + w * 0.875, y0 + 44)} height=5 mm")
    out.append(f"  revision_table at={pt(x0, y0 + 48)} width={mm(w)} row_height=7 mm")
    return out


def template_text(name, title, size, orientation, margins, zones, tb_width):
    w, h = sheet_dims(size, orientation)
    left, right, top, bottom = margins
    lines = [f'template {name} "{title}" size={size} orientation={orientation} {{',
             f"  border left={mm(left)} right={mm(right)} top={mm(top)} bottom={mm(bottom)}",
             f"  zones columns={zones[0]} rows={zones[1]}"]
    lines += title_block(w - right - tb_width, tb_width, bottom)
    lines.append("}")
    return "pardl 0.2\n\n" + "\n".join(lines) + "\n"


STD = {
    "iso_a3": dict(title="ISO A3, landscape", size="a3", orientation="landscape",
                   margins=(20, 10, 10, 10), zones=(8, 6), tb_width=180),
    "ansi_b": dict(title="ANSI B, landscape", size="ansi_b", orientation="landscape",
                   margins=(12.7, 12.7, 12.7, 12.7), zones=(8, 4), tb_width=177.8),
}


def frame(t):
    w, h = sheet_dims(t["size"], t["orientation"])
    left, right, top, bottom = t["margins"]
    return [left, bottom, w - right, h - top]


def write_library():
    if os.path.isdir(LIB):
        shutil.rmtree(LIB)
    for name, t in STD.items():
        write(os.path.join(LIB, f"{name}.pdldrw"),
              template_text(name, t["title"], t["size"], t["orientation"], t["margins"], t["zones"],
                            t["tb_width"]))
        print("wrote library/std/templates/" + name + ".pdldrw")


# --- models ----------------------------------------------------------------------------------------

def plate(name="plate", title="Plate", number="PL-100", revision="3", material=True, configs="",
          w=100, d=60, t=20, bore=20):
    mat = '  material "S355" density=7.85 g/cm^3\n' if material else ""
    meta = f'  meta number="{number}" revision="{revision}"\n' if number else ""
    return (f'pardl 0.2\n\npart {name} "{title}" {{\n{mat}{meta}\n'
            f"  param w = {mm(w)}\n"
            f"  param d = {mm(d)}\n"
            f"  param t = {mm(t)}\n\n"
            "  sketch s on plane.XY {\n"
            "    rect r center=(0 mm, 0 mm) w=w h=d\n"
            "  }\n"
            "  extrude body from s.r distance=t\n"
            f"  hole bore on=body.cap_end at=(0 mm, 0 mm) d={mm(bore)} end=through_all\n"
            f"{configs}"
            "}\n")


def plate_kg(w=100, d=60, t=20, bore=20, density=7.85):
    volume = w * d * t - math.pi * (bore / 2) ** 2 * t  # mm^3
    return volume * density / 1e6  # g/cm^3 * cm^3 -> g -> kg


PLATE_KG = plate_kg()
assert abs(PLATE_KG - 0.89268) < 1e-5


# --- cases -----------------------------------------------------------------------------------------

def case(name, files, expected, entry=None, note=""):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    entry = entry or f"drawings/{name}.pdldrw"
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "{entry}"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    for path, text in files.items():
        write(os.path.join(d, path), text)
    out = {"note": note}
    out.update(expected)
    write(os.path.join(d, "expected.json"), json.dumps(out, indent=2) + "\n")
    print("wrote", name)


def drawing(name, body, header="", of='part("../parts/plate.pdlprt")', version="0.2", title=None):
    title = f' "{title}"' if title else ""
    of = f" of={of}" if of else ""
    inner = "".join(f"  {line}\n" if line else "\n" for line in body)
    return f"pardl {version}\n\ndrawing {name}{title}{of}{header} {{\n{inner}}}\n"


def std_fields(template, sheet_size, scale, number, count, model, given):
    """The text of every field of a standard template."""
    texts = {}
    for f in FIELDS:
        binding = given.get(f, DEFAULTS.get(f))
        if binding is None:
            texts[f] = ""
        elif binding.startswith('"'):
            texts[f] = binding.strip('"')
        else:
            texts[f] = resolve(binding, sheet_size, scale, number, count, model)
    return texts


def resolve(binding, sheet_size, scale, number, count, model):
    if binding == "sheet.label":
        return f"{number}/{count}"
    if binding == "sheet.number":
        return str(number)
    if binding == "sheet.count":
        return str(count)
    if binding == "sheet.scale":
        return scale_text(scale)
    if binding == "sheet.size":
        return size_text(sheet_size)
    return model.get(binding, "")


def sheet(number, size, scale, template, fields, orientation=None, frame_mm=None, zones=None):
    w, h = sheet_dims(size, orientation)
    return {"number": number, "size_mm": [float(w), float(h)], "scale": scale,
            "scale_text": scale_text(scale), "template": template, "frame_mm": frame_mm,
            "zones": zones, "fields": fields}


def std_sheet(number, count, tname, scale, model, given):
    t = STD[tname]
    path = f"lib:std/templates/{tname}.pdldrw"
    return sheet(number, t["size"], scale, path,
                 std_fields(tname, t["size"], scale, number, count, model, given),
                 orientation=t["orientation"], frame_mm=[float(v) for v in frame(t)],
                 zones={"columns": t["zones"][0], "rows": t["zones"][1]})


PLATE_MODEL = {"model.name": "plate", "model.title": "Plate", "model.meta.number": "PL-100",
               "model.meta.revision": "3", "model.material": "S355",
               "model.mass": mass_text(PLATE_KG), "model.config": "", "model.meta.kind": "made"}
assert PLATE_MODEL["model.mass"] == "0.893 kg"

ISO = 'template="lib:std/templates/iso_a3.pdldrw"'
ANSI = 'template="lib:std/templates/ansi_b.pdldrw"'


def valid():
    # drw_basic: the ISO A3 template, scale 1:2, strings and bindings, a revision table
    given = {"date": '"2026-11-25"', "document_type": '"Detail drawing"', "drawn_by": '"R. Miller"',
             "owner": '"Acme"', "revision": "drawing.revision", "tolerances": '"ISO 2768-m"'}
    model = dict(PLATE_MODEL, **{"drawing.revision": "B"})
    case("drw_basic", {
        "parts/plate.pdlprt": plate(),
        "drawings/drw_basic.pdldrw": drawing("drw_basic", [
            f"sheet s1 size=a3 scale=1 / 2 {ISO}",
            'title_block date="2026-11-25" document_type="Detail drawing" drawn_by="R. Miller" '
            'owner="Acme" revision=drawing.revision tolerances="ISO 2768-m"',
            "revision_table {",
            '  rev "A" date="2026-11-25" text="Initial release"',
            '  rev "B" date="2027-02-03" text="Bore 20 mm was 18 mm" by="R. Miller"',
            "}"], title="Plate, detail drawing")},
        {"codes": [], "fails": False,
         "sheets": {"s1": std_sheet(1, 1, "iso_a3", 0.5, model, given)},
         "revisions": [{"rev": "A", "date": "2026-11-25", "text": "Initial release", "by": None},
                       {"rev": "B", "date": "2027-02-03", "text": "Bore 20 mm was 18 mm",
                        "by": "R. Miller"}]},
        note="A drawing of a plate on the standard ISO A3 template at 1:2. The title block gives "
             "strings and the binding `drawing.revision` (the last row of the revision table, B, "
             "not the part's revision 3); the template's defaults fill the title, number, sheet, "
             "scale, size, mass (100 x 60 x 20 mm less a 20 mm bore, 7.85 g/cm^3: 0.893 kg) and "
             "material; fields given by neither stay empty.")

    # drw_asme: ASME and the ANSI B template, two sheets, scale 2:1, sheet.count
    given = {"drawn_by": '"R. Miller"'}
    case("drw_asme", {
        "parts/plate.pdlprt": plate(),
        "drawings/drw_asme.pdldrw": drawing("drw_asme", [
            f"sheet front size=ansi_b scale=2 {ANSI}",
            f"sheet back size=ansi_b scale=1 {ANSI}",
            'title_block drawn_by="R. Miller"'], header=" standard=asme")},
        {"codes": [], "fails": False,
         "sheets": {"front": std_sheet(1, 2, "ansi_b", 2, PLATE_MODEL, given),
                    "back": std_sheet(2, 2, "ansi_b", 1, PLATE_MODEL, given)},
         "revisions": []},
        note="`standard=asme` (third-angle projection by default) on two ANSI B sheets: the sheet "
             "label counts the sheets (1/2, 2/2) and each sheet has its own scale text.")

    # drw_config: a configuration of the model; model.config and configured metadata
    configs = ('\n  config default standard { }\n'
               '  config long { w = 140 mm; meta.number = "PL-140" }\n')
    given = {"document_type": "model.config", "number": "model.meta.number"}
    model = dict(PLATE_MODEL, **{"model.meta.number": "PL-140", "model.config": "long",
                                 "model.mass": mass_text(plate_kg(w=140))})
    assert model["model.mass"] == "1.269 kg"
    case("drw_config", {
        "parts/plate.pdlprt": plate(configs=configs),
        "drawings/drw_config.pdldrw": drawing("drw_config", [
            f"sheet s1 size=a3 scale=1 / 2.5 {ISO}",
            "title_block document_type=model.config number=model.meta.number"],
            of='part("../parts/plate.pdlprt") config=long')},
        {"codes": [], "fails": False,
         "sheets": {"s1": std_sheet(1, 1, "iso_a3", 0.4, model, given)},
         "revisions": []},
        note="`config=long` builds the plate 140 mm long: its configured number and mass "
             "(1.269 kg) fill the title block, `model.config` gives the configuration's name, and "
             "the scale 1 / 2.5 is written 1:2.5.")

    # drw_assembly: an assembly drawing; the mass is the sum, an assembly has no material
    asm = ('pardl 0.2\n\nassembly pair "Two plates" {\n  meta number="AS-200"\n\n'
           '  instance lower = part("../parts/plate.pdlprt")\n'
           '  instance upper = part("../parts/plate.pdlprt") at=(0 mm, 0 mm, 20 mm)\n\n'
           '  ground lower\n}\n')
    model = dict(PLATE_MODEL, **{"model.name": "pair", "model.title": "Two plates",
                                 "model.meta.number": "AS-200", "model.meta.revision": "",
                                 "model.material": "", "model.mass": mass_text(2 * PLATE_KG)})
    assert model["model.mass"] == "1.785 kg"
    case("drw_assembly", {
        "parts/plate.pdlprt": plate(),
        "assemblies/pair.pdlasm": asm,
        "drawings/drw_assembly.pdldrw": drawing("drw_assembly", [f"sheet s1 size=a3 {ISO}"],
                                                of='assembly("../assemblies/pair.pdlasm")')},
        {"codes": [], "fails": False,
         "sheets": {"s1": std_sheet(1, 1, "iso_a3", 1, model, {})},
         "revisions": []},
        note="A drawing of an assembly: the mass is the sum of its parts' (2 x 0.89268 kg), the "
             "assembly has no material and no revision, so those defaults stay empty, without a "
             "warning.")

    # drw_template_local: a template of the bundle, a (w, h) sheet, zones, all bindings
    tmpl = ("pardl 0.2\n\n"
            'template wide "Wide sheet" size=(500 mm, 250 mm) {\n'
            "  border left=10 mm right=10 mm top=10 mm bottom=10 mm\n"
            "  zones columns=10 rows=5\n"
            "  line from=(300 mm, 10 mm) to=(300 mm, 40 mm) weight=thick\n"
            '  text "Plate drawing" at=(400 mm, 30 mm) height=3.5 mm align=center\n'
            "  field a at=(310 mm, 30 mm) height=2.5 mm default=sheet.size\n"
            "  field b at=(310 mm, 25 mm) height=2.5 mm default=sheet.scale\n"
            "  field c at=(310 mm, 20 mm) height=2.5 mm align=right default=sheet.number\n"
            "  field d at=(310 mm, 15 mm) height=2.5 mm default=sheet.count\n"
            "  field e at=(490 mm, 15 mm) height=2.5 mm align=right default=drawing.name\n"
            "  field f at=(490 mm, 20 mm) height=2.5 mm align=right default=drawing.title\n"
            "  field g at=(490 mm, 25 mm) height=2.5 mm align=right default=model.name\n"
            "  field h at=(490 mm, 35 mm) height=2.5 mm align=right default=model.meta.kind\n"
            "  field i at=(450 mm, 35 mm) height=2.5 mm\n"
            "  projection_symbol at=(450 mm, 20 mm) height=8 mm\n"
            "}\n")
    fields = {"a": "500 x 250", "b": "1:3", "c": "1", "d": "1", "e": "drw_template_local",
              "f": "", "g": "plate", "h": "made", "i": "Acme"}
    case("drw_template_local", {
        "parts/plate.pdlprt": plate(),
        "templates/wide.pdldrw": tmpl,
        "drawings/drw_template_local.pdldrw": drawing("drw_template_local", [
            'sheet s1 size=(500 mm, 250 mm) scale=1 / 3 template="../templates/wide.pdldrw"',
            'title_block i="Acme"'], header=" projection=third_angle")},
        {"codes": [], "fails": False,
         "sheets": {"s1": sheet(1, (500, 250), 1 / 3, "../templates/wide.pdldrw", fields,
                                frame_mm=[10.0, 10.0, 490.0, 240.0],
                                zones={"columns": 10, "rows": 5})},
         "revisions": []},
        note="A template of the bundle for a 500 x 250 mm sheet: its fields default to the sheet's "
             "size, scale (1 / 3 is 1:3), number and count, the drawing's name and title (none "
             "here: empty) and the model's name and kind.")


def warnings():
    model = dict(PLATE_MODEL)
    # W9006: bindings that resolve to nothing
    given = {"owner": "model.meta.vendor", "material": "model.material", "revision": "drawing.revision"}
    model_nomat = dict(model, **{"model.material": "", "model.mass": ""})
    case("drw_warn_binding", {
        "parts/plate.pdlprt": plate(material=False),
        "drawings/drw_warn_binding.pdldrw": drawing("drw_warn_binding", [
            f"sheet s1 size=a3 {ISO}",
            "title_block material=model.material owner=model.meta.vendor revision=drawing.revision"])},
        {"codes": ["W9006", "W9006", "W9006"], "fails": False,
         "sheets": {"s1": std_sheet(1, 1, "iso_a3", 1, model_nomat, given)},
         "revisions": []},
        note="Three bindings of the title block resolve to nothing, each `W9006`: a part without "
             "a material, an unset `meta vendor`, and `drawing.revision` without a revision table. "
             "The default `mass` cannot be filled either (no material), without a warning.")

    # W9009: revisions but no revision table on any sheet
    case("drw_warn_revisions", {
        "parts/plate.pdlprt": plate(),
        "drawings/drw_warn_revisions.pdldrw": drawing("drw_warn_revisions", [
            "sheet s1 size=a4",
            "revision_table {",
            '  rev "A" date="2026-11-25" text="Initial release"',
            "}"])},
        {"codes": ["W9009"], "fails": False,
         "sheets": {"s1": sheet(1, "a4", 1, None, {})},
         "revisions": [{"rev": "A", "date": "2026-11-25", "text": "Initial release", "by": None}]},
        note="A blank A4 sheet (portrait by default) has no template, so no revision table shows "
             "the drawing's revision: `W9009`.")


def errors():
    def err(name, codes, note, body=None, files=None, **kw):
        files = dict(files or {})
        files.setdefault("parts/plate.pdlprt", plate())
        files[f"drawings/{name}.pdldrw"] = drawing(name, body if body is not None
                                                   else [f"sheet s1 size=a3 {ISO}"], **kw)
        case(name, files, {"codes": codes, "fails": True}, note=note)

    err("drw_err_no_sheet", ["E9002"], "A drawing without a sheet.",
        body=['title_block owner="Acme"'])
    err("drw_err_no_of", ["E9001"], "A drawing without `of=`.", of=None)
    err("drw_err_skeleton", ["E9001"], "A drawing's model is `part(...)` or `assembly(...)`, "
        "not `skeleton(...)`.", of='skeleton("../parts/plate.pdlprt")')
    err("drw_err_argument", ["E9001"], "`size=` is an argument of `sheet`, not of `drawing`.",
        header=" size=a3")
    err("drw_err_file", ["E6002"], "The model file does not exist.",
        of='part("../parts/missing.pdlprt")')
    err("drw_err_kind", ["E6002"], "`part(...)` names an assembly.",
        files={"assemblies/pair.pdlasm": 'pardl 0.2\n\nassembly pair {\n  instance a = part("../parts/plate.pdlprt")\n\n  ground a\n}\n'},
        of='part("../assemblies/pair.pdlasm")')
    err("drw_err_config", ["E6006"], "`config=` names a configuration the plate does not declare.",
        of='part("../parts/plate.pdlprt") config=long')
    err("drw_err_model", ["E2102"], "The model has an error (an undefined parameter), reported "
        "against its file; the drawing does not build.",
        files={"parts/plate.pdlprt": plate().replace("distance=t", "distance=thickness")})
    err("drw_err_standard", ["E2501"], "An unknown `standard=`.", header=" standard=din")
    err("drw_err_projection", ["E2501"], "An unknown `projection=`.",
        header=" projection=second_angle")
    err("drw_err_size", ["E2501"], "An unknown sheet size.", body=["sheet s1 size=a5"])
    err("drw_err_no_size", ["E9001"], "`size=` is required.", body=["sheet s1 scale=1"])
    err("drw_err_size_value", ["E9001"], "A size of two lengths must have positive ones.",
        body=["sheet s1 size=(420 mm, 0 mm)"])
    err("drw_err_orientation", ["E9001"], "`orientation=` only goes with a named size.",
        body=["sheet s1 size=(420 mm, 297 mm) orientation=landscape"])
    err("drw_err_orientation_value", ["E2501"], "An unknown orientation.",
        body=["sheet s1 size=a3 orientation=upright"])
    err("drw_err_scale", ["E9001"], "A scale must be positive.", body=["sheet s1 size=a3 scale=0"])
    err("drw_err_scale_unit", ["E9001"], "A scale is dimensionless.",
        body=["sheet s1 size=a3 scale=2 mm"])
    err("drw_err_sheet_twice", ["E2101"], "Two sheets named `s1`.",
        body=["sheet s1 size=a3", "sheet s1 size=a4"])
    err("drw_err_title_block_twice", ["E2303"], "`title_block` may appear once.",
        body=[f"sheet s1 size=a3 {ISO}", 'title_block owner="Acme"', 'title_block date="2026-11-25"'])
    err("drw_err_template_size", ["E9003"], "The A3 template on an A4 sheet.",
        body=[f"sheet s1 size=a4 {ISO}"])
    err("drw_err_template_orientation", ["E9003"], "The landscape A3 template on a portrait A3 "
        "sheet.", body=[f"sheet s1 size=a3 orientation=portrait {ISO}"])
    err("drw_err_template_missing", ["E6002"], "The template file does not exist.",
        body=['sheet s1 size=a3 template="lib:std/templates/iso_a5.pdldrw"'])
    err("drw_err_template_kind", ["E6002"], "`template=` names a part.",
        body=['sheet s1 size=a3 template="../parts/plate.pdlprt"'])
    err("drw_err_binding", ["E9004"], "`model.weight` is not a binding (`model.mass` is).",
        body=[f"sheet s1 size=a3 {ISO}", "title_block mass=model.weight"])
    err("drw_err_binding_meta", ["E9004"], "The metadata key `mass` is not a binding.",
        body=[f"sheet s1 size=a3 {ISO}", "title_block mass=model.meta.mass"])
    err("drw_err_binding_value", ["E9001"], "A title-block value is a string or a binding, not a "
        "number.", body=[f"sheet s1 size=a3 {ISO}", "title_block owner=12"])
    err("drw_err_field", ["E9005"], "The standard templates have no field `drawn`; the nearest "
        "is `drawn_by`.", body=[f"sheet s1 size=a3 {ISO}", 'title_block drawn="R. Miller"'])
    err("drw_err_field_blank", ["E9005"], "A blank sheet has no fields at all.",
        body=["sheet s1 size=a3", 'title_block owner="Acme"'])
    err("drw_err_rev_twice", ["E9007"], "Revision `A` twice.",
        body=[f"sheet s1 size=a3 {ISO}", "revision_table {",
              '  rev "A" date="2026-11-25" text="Initial release"',
              '  rev "A" date="2026-12-01" text="Corrected"', "}"])
    err("drw_err_rev_date", ["E9001"], "A revision needs `date=`.",
        body=[f"sheet s1 size=a3 {ISO}", "revision_table {",
              '  rev "A" text="Initial release"', "}"])

    def tmpl_err(name, codes, note, content, size="a3"):
        tmpl = (f'pardl 0.2\n\ntemplate local size={size} {{\n'
                + "".join(f"  {c}\n" for c in content) + "}\n")
        err(name, codes, note, body=['sheet s1 size=a3 template="../templates/local.pdldrw"'],
            files={"templates/local.pdldrw": tmpl})

    tmpl_err("drw_err_template_outside", ["E9008"], "A template line that leaves the A3 sheet.",
             ["line from=(10 mm, 10 mm) to=(430 mm, 10 mm)"])
    tmpl_err("drw_err_template_arg", ["E9001"], "A template line needs `to=`.",
             ["line from=(10 mm, 10 mm)"])
    tmpl_err("drw_err_template_zones", ["E9001"], "`zones` needs a `border`.",
             ["zones columns=8 rows=6"])
    tmpl_err("drw_err_template_field_twice", ["E2101"], "Two template fields named `title`.",
             ["field title at=(30 mm, 20 mm) height=5 mm",
              "field title at=(30 mm, 30 mm) height=5 mm"])
    tmpl_err("drw_err_template_weight", ["E2501"], "An unknown line weight.",
             ["line from=(10 mm, 10 mm) to=(30 mm, 10 mm) weight=bold"])
    tmpl_err("drw_err_template_binding", ["E9004"], "A field's default is an unknown binding.",
             ["field title at=(30 mm, 20 mm) height=5 mm default=model.caption"])
    tmpl_err("drw_err_template_border_twice", ["E2303"], "`border` may appear once.",
             ["border left=20 mm right=10 mm top=10 mm bottom=10 mm",
              "border left=10 mm right=10 mm top=10 mm bottom=10 mm"])

    # syntax: E0001 under a 0.1 header, E1201 for an unknown statement, E2701 for two declarations
    err("drw_err_version", ["E0001"], "Under a `pardl 0.1` header `drawing` is a reserved word.",
        version="0.1")
    err("drw_err_statement", ["E1201"], "`frame` is not a drawing statement.",
        body=[f"sheet s1 size=a3 {ISO}", "frame left=20 mm"])
    two = drawing("drw_err_two", [f"sheet s1 size=a3 {ISO}"]) + \
        "\ntemplate extra size=a4 {\n  border left=20 mm right=10 mm top=10 mm bottom=10 mm\n}\n"
    case("drw_err_two", {"parts/plate.pdlprt": plate(), "drawings/drw_err_two.pdldrw": two},
         {"codes": ["E2701"], "fails": True},
         note="A `.pdldrw` file holds one drawing or one template, not both.")


def main():
    write_library()
    for d in os.listdir(ROOT):
        if d.startswith("drw_"):
            shutil.rmtree(os.path.join(ROOT, d))
    valid()
    warnings()
    errors()


if __name__ == "__main__":
    main()
