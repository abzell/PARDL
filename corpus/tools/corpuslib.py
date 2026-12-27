"""Shared helpers of the corpus generators: write parts, run the independent build123d model."""
import json
import math
import os
import shutil
import subprocess
import sys

PI = math.pi
ROOT = os.path.join(os.path.dirname(__file__), "..")
PY = os.environ.get("B123_PYTHON", "/tmp/b123/bin/python")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def part_source(name, title, body):
    return f'pardl 0.1\n\npart {name} "{title}" {{\n{body}}}\n'


REF_HEAD = (
    '"""Independent build123d model of the same part (CI only; never part of the product)."""\n'
    "import json\n"
    "from math import cos, sin, pi, tan, radians\n"
    "from build123d import *\n\n"
)
REF_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)\n"
    "BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)\n"
    "bb = shape.bounding_box()\n"
    "c = _v.CentreOfMass()\n"
    "print(json.dumps({\n"
    '    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),\n'
    '    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],\n'
    '    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces()),\n'
    '                 "edges": len(shape.edges()), "vertices": len(shape.vertices())},\n'
    "}))\n"
)


def topology_rule():
    """The counting rule of corpus/README.md § Topology, as gen_primitives.py gives it to its reference
    models (read from its source, so that importing it does not run that generator)."""
    import ast
    with open(os.path.join(os.path.dirname(__file__), "gen_primitives.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "TOPOLOGY_RULE":
            return ast.literal_eval(node.value)
    sys.exit("gen_primitives.py has no TOPOLOGY_RULE")


def run_reference(code, tail=REF_TAIL):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + tail], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def emit(name, title, body, note, volume, lo, hi, ref, sweeps=None, solids=1, closed_volume=None, source=None,
         builds=None):
    """Writes a corpus part. With `volume` None the values come from the independent build123d model
    (listed under "baseline"), otherwise volume and box are closed-form and checked against it. What
    "baseline" lists is then computed from the definition (defined.py)."""
    got = run_reference(ref)
    if volume is not None:
        if abs(got["volume_mm3"] - volume) > 1e-6 * max(1.0, volume):
            sys.exit(f"{name}: closed-form volume {volume} disagrees with build123d {got['volume_mm3']}")
        for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], list(lo) + list(hi)):
            if abs(a - b) > 1e-5:
                sys.exit(f"{name}: closed-form bounding box disagrees with build123d")
        expected = {
            "note": note,
            "volume_mm3": volume,
            "area_mm2": got["area_mm2"],
            "center_of_mass_mm": got["center_of_mass_mm"],
            "bbox_min_mm": list(lo),
            "bbox_max_mm": list(hi),
            "topology": {"solids": solids},
            "baseline": ["area_mm2", "center_of_mass_mm"],
        }
    else:
        if closed_volume is not None and abs(got["volume_mm3"] - closed_volume) > 1e-6 * closed_volume:
            sys.exit(f"{name}: closed-form volume {closed_volume} disagrees with build123d {got['volume_mm3']}")
        expected = {
            "note": note,
            "volume_mm3": got["volume_mm3"],
            "area_mm2": got["area_mm2"],
            "center_of_mass_mm": got["center_of_mass_mm"],
            "bbox_min_mm": got["bbox_min_mm"],
            "bbox_max_mm": got["bbox_max_mm"],
            "topology": {"solids": solids},
            "baseline": ["volume_mm3", "area_mm2", "center_of_mass_mm", "bbox_min_mm", "bbox_max_mm"],
        }
    if sweeps:
        expected["sweeps"] = sweeps
    if builds:
        expected["builds"] = builds
    d = os.path.join(ROOT, name)
    write(os.path.join(d, "bundle.toml"), f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source if source is not None else part_source(name, title, body))
    from defined import settled  # it uses this module
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, ref), indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def clean(v):
    """A vector for expected.json, without the noise around zero."""
    return [0.0 if abs(x) < 1e-12 else float(x) for x in v]


def write_case(name, title, body, expected, reference=None, tail=REF_TAIL):
    """Writes a one-part case of format 0.2 (over the one that is there)."""
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"), f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n')
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), REF_HEAD + reference + "\n" + tail)
    print("wrote", name)


def write_error(name, title, body, code, line, note):
    """An invalid case: `code` on the one line of the file that contains `line`."""
    text = f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'
    lines = [i + 1 for i, x in enumerate(text.split("\n")) if line in x]
    assert len(lines) == 1, (name, lines)
    write_case(name, title, body, {"codes": [code], "lines": lines, "fails": True, "note": note})


def sketch(name, plane, *items):
    return f"  sketch {name} on {plane} {{\n" + "".join(f"    {i}\n" for i in items) + "  }\n"


def line(n, a, b):
    return f"line {n} start=({a[0]} mm, {a[1]} mm) end=({b[0]} mm, {b[1]} mm)"


def chain(name, points):
    """The lines of a closed polygon, `name`0 from the first point."""
    return [line(f"{name}{i}", p, points[(i + 1) % len(points)]) for i, p in enumerate(points)]


# The reference model measures the published faces itself: `look` gives for each name its kind and a
# point (and the normal or the radius) that tells it apart, and the model reports the nearest face it has.
assert REF_TAIL.count("print(json.dumps({") == 1 and REF_TAIL.endswith("}))\n")
LOOK = (
    "})\n"
    "from OCP.BRepAdaptor import BRepAdaptor_Surface\n"
    "flat, bores = [], []\n"
    "for f in shape.faces():\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        flat.append((f.center(CenterOf.MASS), f.normal_at(), f.area))\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        ax, b = f.axis_of_rotation, f.bounding_box()\n"
    "        bores.append((ax.position.X, ax.position.Y, f.radius, b.min.Z, b.max.Z, abs(ax.direction.Z)))\n"
    "for name, (kind, p, q) in look.items():\n"
    "    if kind == 'plane':\n"
    "        c, n, a = min(flat, key=lambda x: (x[0] - Vector(*p)).length + (x[1] - Vector(*q)).length)\n"
    "        got = {'type': kind, 'normal': list(n), 'point_mm': list(c), 'area_mm2': a}\n"
    "    elif kind == 'sphere':\n"
    "        balls = [f for f in shape.faces() if f.geom_type == GeomType.SPHERE]\n"
    "        balls = [BRepAdaptor_Surface(f.wrapped).Sphere() for f in balls]\n"
    "        balls = [([b.Location().X(), b.Location().Y(), b.Location().Z()], b.Radius()) for b in balls]\n"
    "        c, r = min(balls, key=lambda b: (Vector(*b[0]) - Vector(*p)).length)\n"
    "        got = {'type': kind, 'centre_mm': c, 'radius_mm': r}\n"
    "    elif kind == 'bspline':\n"
    "        areas = [area(f) for f in shape.faces() if f.geom_type == GeomType.BSPLINE]\n"
    "        got = {'type': kind, 'area_mm2': min(areas, key=lambda a: abs(a - p))}\n"
    "    else:\n"
    "        x, y, r, lo, hi, dz = min(bores, key=lambda b: abs(b[0] - p[0]) + abs(b[1] - p[1]) + abs(b[2] - q))\n"
    "        got = {'type': kind, 'axis': [0.0, 0.0, dz], 'axis_point_mm': [x, y, 0.0], 'radius_mm': r,\n"
    "               'span_mm': [lo, hi]}\n"
    "    out.setdefault('published', {})[name] = [got]\n"
    "print(json.dumps(out))\n"
)


def look_tail(tail):
    """The end of a reference model, `tail`, that measures the published faces as well."""
    seen = LOOK if tail == REF_TAIL else LOOK.replace("(f.center(CenterOf.MASS), f.normal_at(), f.area)", "(centre(f), f.normal_at(), area(f))")
    return tail.replace("print(json.dumps({", "out = ({")[:-len("}))\n")] + seen


LOOK_TAIL = look_tail(REF_TAIL)


# the integration is wrong on a surface of several spans (1e-3 of the volume); on its pieces it is right
SPLIT_TAIL = (
    "from OCP.GeomAbs import GeomAbs_C3\n"
    "from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideContinuity\n"
    "\n\ndef split(s):\n"
    "    d = ShapeUpgrade_ShapeDivideContinuity(s.wrapped)\n"
    "    d.SetBoundaryCriterion(GeomAbs_C3)\n"
    "    d.SetPCurveCriterion(GeomAbs_C3)\n"
    "    d.SetSurfaceCriterion(GeomAbs_C3)\n"
    "    d.Perform()\n"
    "    return d\n"
    "\n\ndef measured(f):\n"
    "    g = GProp_GProps()\n"
    "    BRepGProp.SurfaceProperties_s(split(f).Result(), g, 1e-12)\n"
    "    return g\n"
    "\n\ndef area(f):\n"
    "    return measured(f).Mass()\n"
    "\n\ndef centre(f):\n"
    "    return Vector(measured(f).CentreOfMass())\n"
    "\n\n_d = split(shape)\n"
) + REF_TAIL.replace("Properties_s(shape.wrapped", "Properties_s(_d.Result()")


def look(published):
    """What the reference model needs to find the published faces."""
    return "look = " + repr({k: ("plane", f["point_mm"], f["normal"]) if f["type"] == "plane"
                             else ("bspline", f["area_mm2"], None) if f["type"] == "bspline"
                             else ("sphere", f["centre_mm"], f["radius_mm"]) if f["type"] == "sphere"
                             else ("cylinder", f["axis_point_mm"], f["radius_mm"])
                             for k, f in published.items()}) + "\n"


def settle(name, expected, volume=None, area=None, centre=None, lo=None, hi=None):
    """Puts values computed from the definition in place of the reference model's, which they must agree with."""
    for key, value, tol in (("volume_mm3", volume, None), ("area_mm2", area, None), ("center_of_mass_mm", centre, 1e-5),
                            ("bbox_min_mm", lo, 1e-5), ("bbox_max_mm", hi, 1e-5)):
        if value is None:
            continue
        have, value = expected[key], (float(value) if tol is None else clean(value))
        off = abs(have - value) / max(1.0, value) if tol is None else max(abs(a - b) for a, b in zip(have, value))
        assert off < (tol or 1e-6), (name, key, value, have)
        expected[key] = value
    return expected
