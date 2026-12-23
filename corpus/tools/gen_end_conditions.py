#!/usr/bin/env python3
"""Corpus cases for extrude end conditions (spec/end-conditions.md): ext_* cases.

Valid cases give the part's volume, area, centre of mass, box and solid count (and `bodies` for a
part of several bodies). Volumes, centres of mass and boxes are closed form: a rectangle extruded up
to a cylinder whose axis is parallel to one side of the rectangle ends at z = c -/+ sqrt(R^2 - u^2),
which integrates exactly. They are asserted against an independent build123d model, in which each
extrusion is a block with the cylinder taken away (the area is integrated from the definition,
defined.py). Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_end_conditions.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402

BODY_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n\n\n"
    "def measure(s):\n"
    "    # integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)\n"
    "    v, a = GProp_GProps(), GProp_GProps()\n"
    "    BRepGProp.VolumeProperties_s(s.wrapped, v, 1e-12, False)\n"
    "    BRepGProp.SurfaceProperties_s(s.wrapped, a, 1e-12)\n"
    "    bb = s.bounding_box()\n"
    "    c = v.CentreOfMass()\n"
    "    return {\n"
    '        "volume_mm3": v.Mass(), "area_mm2": a.Mass(),\n'
    '        "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '        "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],\n'
    '        "topology": {"solids": len(s.solids())},\n'
    "    }\n\n\n"
    "# the part is its bodies side by side\n"
    "shape = Compound(children=list(bodies.values())) if len(bodies) > 1 else next(iter(bodies.values()))\n"
    "out = measure(shape)\n"
    'out["bodies"] = {n: {k: v for k, v in measure(b).items() if k != "area_mm2"} for n, b in bodies.items()}\n'
    "print(json.dumps(out))\n"
)


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + BODY_TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    return d


def bundle(d, name):
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')


def combine(*parts):
    """Volume and centre of mass of solids given as (volume, centre); a negative volume removes."""
    v = sum(p[0] for p in parts)
    return v, [sum(p[0] * p[1][i] for p in parts) / v for i in range(3)]


def close(a, b, tol):
    return abs(a - b) <= tol


def sk(name, entity):
    return f"  sketch {name} on plane.XY {{\n    {entity}\n  }}\n"


def chord(r, a):
    """int_{-a}^{a} sqrt(r^2 - u^2) du and int_{-a}^{a} (r^2 - u^2) du."""
    return a * math.sqrt(r * r - a * a) + r * r * math.asin(a / r), 2 * a * r * r - 2 * a ** 3 / 3


def under(x0, x1, yc, a, z0, c, r):
    """A block x0..x1 by yc-a..yc+a from z0 up to the lower side of the cylinder of radius r whose axis
    is parallel to x at height c over y = yc: (volume, centre of mass)."""
    s1, s2 = chord(r, a)
    top = c - z0
    # height h(u) = top - s(u); int h = 2a top - s1; int (z0 + h)^2 - z0^2 over 2 for the moment
    v = (x1 - x0) * (2 * a * top - s1)
    # int over the height of z dz = ((c - s)^2 - z0^2) / 2
    mz = (x1 - x0) * 0.5 * (2 * a * c * c - 2 * c * s1 + s2 - 2 * a * z0 * z0)
    return v, [(x0 + x1) / 2, yc, mz / v]


def over(x0, x1, yc, a, z1, c, r):
    """A block x0..x1 by yc-a..yc+a from the upper side of the cylinder (as in `under`) up to z1."""
    s1, s2 = chord(r, a)
    v = (x1 - x0) * (2 * a * (z1 - c) - s1)
    mz = (x1 - x0) * 0.5 * (2 * a * z1 * z1 - (2 * a * c * c + 2 * c * s1 + s2))
    return v, [(x0 + x1) / 2, yc, mz / v]


def valid(name, title, body, note, bodies, ref):
    """`bodies`: name -> (volume, centre of mass, box min, box max), closed form, in body order."""
    got = run_reference(ref)
    if list(got["bodies"]) != list(bodies):
        sys.exit(f"{name}: bodies {list(got['bodies'])} vs {list(bodies)}")
    out = {}
    for n, (v, c, lo, hi) in bodies.items():
        g = got["bodies"][n]
        if not close(g["volume_mm3"], v, 1e-7 * v):
            sys.exit(f"{name}.{n}: closed-form volume {v} disagrees with build123d {g['volume_mm3']}")
        for a, b in zip(g["center_of_mass_mm"] + g["bbox_min_mm"] + g["bbox_max_mm"], c + lo + hi):
            if not close(a, b, 1e-6):
                sys.exit(f"{name}.{n}: closed-form centre or box disagrees with build123d: {g} vs {c, lo, hi}")
        if g["topology"]["solids"] != 1:
            sys.exit(f"{name}.{n}: {g['topology']['solids']} solids")
        out[n] = {"volume_mm3": v, "center_of_mass_mm": c, "bbox_min_mm": lo, "bbox_max_mm": hi,
                  "topology": {"solids": 1}}
    total, com = combine(*[(v, c) for v, c, _, _ in bodies.values()])
    lo = [min(b[2][i] for b in bodies.values()) for i in range(3)]
    hi = [max(b[3][i] for b in bodies.values()) for i in range(3)]
    expected = {
        "note": note,
        "codes": [],
        "volume_mm3": total,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": com,
        "bbox_min_mm": lo,
        "bbox_max_mm": hi,
        "topology": {"solids": len(bodies)},
    }
    if list(bodies) != ["main"]:
        expected["bodies"] = out
    expected["baseline"] = ["area_mm2"]
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, ref), indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + BODY_TAIL)
    print("wrote", name)


def invalid(name, title, body, code, at, note, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    bundle(d, name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    expected = {"codes": [code], "lines": lines, "fails": True, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


def sk_on(name, plane, entity):
    return f"  sketch {name} on {plane} {{\n    {entity}\n  }}\n"


# a horizontal cylinder along x, radius 20, axis at y = 0, z = 40, x 0..60
HOUSING = (sk_on("h", "plane.YZ", "circle c center=(0 mm, 40 mm) r=20 mm")
           + "  extrude housing from h.c distance=60 mm\n")
CYL = "cyl = Pos(30, 0, 40) * Rot(0, 90, 0) * Cylinder(20, 60)\n"

# --- 1. up to a curved face, with an offset, and up to the next face -------------------------------
b1 = under(5, 15, 0, 8, 0, 40, 20)
b3 = under(45, 53, 0, 5, 0, 40, 20)
main = combine((PI * 400 * 60, [30, 0, 40]), b1, b3)
valid(
    "ext_to_face", "Bosses up to a cylinder and up to the next face",
    HOUSING
    + sk("s1", "rect r corner=(5 mm, -8 mm) w=10 mm h=16 mm")
    + "  extrude boss1 from s1.r to=housing.side(h.c)\n"
    + sk("s3", "rect r corner=(45 mm, -5 mm) w=8 mm h=10 mm")
    + "  extrude boss3 from s3.r to_next\n",
    "A cylinder (radius 20, axis along x at z = 40) with two bosses from z = 0: boss1 up to its side, "
    "boss3 up to the next face the rays enter (the same side). Each boss ends at "
    "z = 40 - sqrt(400 - y^2); its volume is w (80 a - a sqrt(400 - a^2) - 400 asin(a / 20)) for a "
    "profile w by 2a.",
    {"main": (main[0], main[1], [0, -20, 0], [60, 20, 60])},
    CYL
    + "boss1 = Pos(10, 0, 20) * Box(10, 16, 40) - cyl\n"
    + "boss3 = Pos(49, 0, 20) * Box(8, 10, 40) - cyl\n"
    + 'bodies = {"main": cyl + boss1 + boss3}\n',
)
# --- 2. a pocket cut down to the bore it breaks into -----------------------------------------------
bore = (PI * 36 * 60, [30, 20, 12])
pocket = over(20, 40, 20, 5, 30, 12, 6)
pocket2 = over(45, 55, 20, 5, 30, 14, 6)   # 2 mm short: the bore moved up by 2
cut = combine((72000, [30, 20, 15]), (-bore[0], bore[1]), (-pocket[0], pocket[1]), (-pocket2[0], pocket2[1]))
valid(
    "ext_to_next_cut", "Pockets cut down to the bore under them, and 2 mm short of it",
    sk("s", "rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm") + "  extrude block from s.r distance=30 mm\n"
    + sk_on("b", "plane.YZ", "circle c center=(20 mm, 12 mm) r=6 mm")
    + "  extrude bore from b.c op=subtract through_all\n"
    + "  plane top from=plane.XY offset=30 mm\n"
    + sk_on("p", "top", "rect r corner=(20 mm, 15 mm) w=20 mm h=10 mm")
    + "  extrude pocket from p.r op=subtract reverse to_next\n"
    + sk_on("q", "top", "rect r corner=(45 mm, 15 mm) w=10 mm h=10 mm")
    + "  extrude pocket2 from q.r to=bore.side(b.c) offset=2 mm op=subtract\n",
    "A 60 x 40 x 30 block with a bore of radius 6 along x at y = 20, z = 12. The pocket starts on the "
    "top face and goes down (reverse); cutting, its rays stop where they leave the material, at the "
    "upper side of the bore, z = 12 + sqrt(36 - (y - 20)^2), not at the bottom face. pocket2 goes to "
    "the bore's side (downward: no ray meets it upward) less 2 mm, translated along the direction: it "
    "ends at z = 14 + sqrt(36 - (y - 20)^2).",
    {"main": (cut[0], cut[1], [0, 0, 0], [60, 40, 30])},
    "block = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "bore = Pos(30, 20, 12) * Rot(0, 90, 0) * Cylinder(6, 60)\n"
    "pocket = Pos(30, 20, 21) * Box(20, 10, 18)\n"
    "pocket2 = Pos(50, 20, 22) * Box(10, 10, 16) - Pos(0, 0, 2) * bore\n"
    'bodies = {"main": block - bore - pocket - pocket2}\n',
)
# --- 3. a rib up to another body --------------------------------------------------------------------
rib = under(20, 30, 20, 5, 5, 30, 10)
plate_rib = combine((12000, [30, 20, 2.5]), rib)
valid(
    "ext_to_body", "A rib from a plate up to a roof that is a body of its own",
    sk("s", "rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm") + "  extrude plate from s.r distance=5 mm\n"
    + sk_on("r", "plane.YZ", "circle c center=(20 mm, 30 mm) r=10 mm")
    + "  extrude roof from r.c distance=60 mm new_body=roof\n"
    + "  plane deck from=plane.XY offset=5 mm\n"
    + sk_on("t", "deck", "rect r corner=(20 mm, 15 mm) w=10 mm h=10 mm")
    + "  extrude web from t.r to_body=roof\n",
    "A plate (main) and a roof cylinder (radius 10, axis along x at y = 20, z = 30) started as the body "
    "roof. The web (a rib) starts on the plate's top and ends where its rays enter the roof, "
    "z = 30 - sqrt(100 - (y - 20)^2); it adds to main, which the roof does not join.",
    {
        "main": (plate_rib[0], plate_rib[1], [0, 0, 0], [60, 40, 30 - math.sqrt(75)]),
        "roof": (PI * 100 * 60, [30, 20, 30], [0, 10, 20], [60, 30, 40]),
    },
    "plate = Box(60, 40, 5, align=(Align.MIN, Align.MIN, Align.MIN))\n"
    "roof = Pos(30, 20, 30) * Rot(0, 90, 0) * Cylinder(10, 60)\n"
    "rib = Pos(25, 20, 17.5) * Box(10, 10, 25) - roof\n"
    'bodies = {"main": plate + rib, "roof": roof}\n',
)
# --- invalid cases ---------------------------------------------------------------------------------
invalid("ext_err_unreached", "A boss wider than the cylinder it goes up to",
        HOUSING + sk("s", "rect r corner=(5 mm, -30 mm) w=10 mm h=60 mm")
        + "  extrude wide from s.r to=housing.side(h.c)\n",
        "E5007", "extrude wide",
        "The cylinder spans y -20..20 and the profile y -30..30: a third of it is not reached; the "
        "message gives roughly the share reached (two thirds).")
invalid("ext_err_no_next", "Nothing next in the reversed direction",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude down from s.r reverse to_next\n",
        "E5007", "extrude down", "Downward from z = 0 no ray meets the body.")
invalid("ext_err_past", "An offset larger than the way to the face",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude short from s.r to=housing.side(h.c) offset=30 mm\n",
        "E5007", "extrude short", "The rays reach the cylinder after at most 20.6 mm; 30 mm short of it is before the start.")
invalid("ext_err_two_ends", "Two end conditions",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r distance=10 mm to=housing.side(h.c)\n",
        "E5001", "extrude e", "An extrusion takes exactly one end condition.")
invalid("ext_err_offset", "An offset with a distance",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r distance=10 mm offset=2 mm\n",
        "E5001", "extrude e", "offset= goes with to=, to_next or to_body=.")
invalid("ext_err_reverse", "reverse with to=",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r to=housing.side(h.c) reverse\n",
        "E5001", "extrude e", "reverse goes with to_next or to_body=; to= goes toward its target.")
invalid("ext_err_symmetric", "symmetric with to=",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r to=housing.side(h.c) symmetric\n",
        "E5001", "extrude e", "symmetric goes with distance= or through_all only.")
invalid("ext_err_draft", "A draft up to a curved face",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r to=housing.side(h.c) draft=2 deg\n",
        "E5003", "extrude e", "draft= takes distance= or to= a plane parallel to the profile, not a face.")
invalid("ext_err_first", "to_next on the first solid feature",
        sk("s", "rect r corner=(0 mm, 0 mm) w=10 mm h=10 mm") + "  extrude e from s.r to_next\n",
        "E5006", "extrude e", "There is no body yet to find the next face of.")
invalid("ext_err_to_self", "to_body= naming its own body",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r to_body=main\n",
        "E5001", "extrude e", "The extrusion acts on main; to_body= names another body.")
invalid("ext_err_version", "to_next under format 0.1",
        HOUSING + sk("s", "rect r corner=(5 mm, -5 mm) w=10 mm h=10 mm")
        + "  extrude e from s.r to_next\n",
        "E5001", "extrude e", "to_next is an argument from format 0.2.", version="0.1")
