#!/usr/bin/env python3
"""Regenerates the eight primitive corpus parts (sources, analytic expectations, build123d references).

Usage: python3 corpus/tools/gen_primitives.py   (then bring the files into canonical form, spec/canonical-form.md)

The expected values are closed-form, computed here, never read back from a kernel.
"""
import json
import math
import os

PI = math.pi
ROOT = os.path.join(os.path.dirname(__file__), "..")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def part_source(name, title, body):
    return f'pardl 0.1\n\npart {name} "{title}" {{\n{body}}}\n'


def reference(body):
    return (
        '"""Independent build123d model of the same part (CI only; never part of the product)."""\n'
        "import json\n"
        "from build123d import *\n\n"
        f"{body}\n"
        f"{TOPOLOGY_RULE}\n"
        "bb = shape.bounding_box()\n"
        "c = shape.center()\n"
        "print(json.dumps({\n"
        '    "volume_mm3": shape.volume, "area_mm2": shape.area,\n'
        '    "center_of_mass_mm": [c.X, c.Y, c.Z],\n'
        '    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],\n'
        '    "topology": topology(shape),\n'
        "}))\n"
    )


def emit(name, title, body, expected, ref):
    f, e, v = TOPOLOGY[name]
    expected["topology"] = {"solids": 1, "faces": f, "edges": e, "vertices": v}
    d = os.path.join(ROOT, name)
    write(os.path.join(d, "bundle.toml"), f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), part_source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), reference(ref))


# Faces, edges and vertices counted by the kernel-independent rule of corpus/README.md § Topology:
# faces are connected pieces of one surface, edges maximal curves between two such faces (no seam
# edges, no degenerate edges at poles), vertices the end points of edges that are not closed curves.
TOPOLOGY = {
    "prim_block": (6, 12, 8), "prim_cylinder": (3, 2, 0), "prim_cone": (2, 1, 0), "prim_sphere": (1, 0, 0),
    "prim_torus": (1, 0, 0), "prim_wedge": (5, 9, 6), "prim_tube": (4, 4, 0), "prim_hex_prism": (8, 18, 12),
}


def extruded(loops):
    """Counts of a profile extruded straight: `loops` lists each loop's segment count, 0 for a loop
    that is one closed curve (a circle). Every segment gives a side face, and the two caps add two.
    An open segment gives its bottom and top edge and the vertical edge at its start (3 edges), and
    its start point at the bottom and the top (2 vertices). A closed curve gives a bottom and a top
    circle and no vertex."""
    faces = 2 + sum(n if n else 1 for n in loops)
    edges = sum(3 * n if n else 2 for n in loops)
    vertices = sum(2 * n for n in loops)
    return faces, edges, vertices


def revolved(segments_off_axis, points_off_axis):
    """Counts of a profile turned a full turn about an axis in its plane: every segment not on the axis
    sweeps a face; every profile point off the axis where two segments meet sweeps a circle (a closed
    edge, so no vertex); points on the axis become poles, which are not edges."""
    return segments_off_axis, points_off_axis, 0


# The table above, derived a second way from each part's profile.
assert TOPOLOGY == {
    "prim_block": extruded([4]), "prim_cylinder": extruded([0]),
    "prim_cone": revolved(2, 1),       # base line and slant line; the point (15, 0)
    "prim_sphere": revolved(1, 0),     # the arc; both its ends are on the axis
    "prim_torus": revolved(1, 0),      # one closed circle, no points where segments meet
    "prim_wedge": extruded([3]), "prim_tube": extruded([0, 0]), "prim_hex_prism": extruded([6]),
}

# In the reference models: the same rule applied to the build123d shape, so the cross-check compares
# counts, not how one modeller stores seams and poles.
TOPOLOGY_RULE = '''
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.gp import gp_Pnt, gp_Vec


def _r(*v):
    return tuple(round(x, 6) for x in v)


def _surface_key(face, index):
    """Faces on one surface get the same key: type and rounded parameters."""
    s = BRepAdaptor_Surface(face.wrapped)
    t = s.GetType()
    if t == 0:  # plane: unit normal and distance, sign normalised
        p = s.Plane(); n = p.Axis().Direction(); o = p.Location()
        k = 1 if _r(n.X(), n.Y(), n.Z()) > (0, 0, 0) else -1
        return ("plane",) + _r(k * n.X(), k * n.Y(), k * n.Z(), k * (n.X() * o.X() + n.Y() * o.Y() + n.Z() * o.Z()))
    if t == 3:  # sphere: centre and radius
        g = s.Sphere(); c = g.Location()
        return ("sphere",) + _r(c.X(), c.Y(), c.Z(), g.Radius())
    if t in (1, 2, 4):  # cylinder, cone, torus: axis direction, a point of the axis, radii
        g = {1: s.Cylinder, 2: s.Cone, 4: s.Torus}[t]()
        d = g.Position().Axis().Direction(); c = g.Location()
        radii = {1: lambda: (g.Radius(),), 2: lambda: (g.RefRadius(), abs(g.SemiAngle())),
                 4: lambda: (g.MajorRadius(), g.MinorRadius())}[t]()
        return (t,) + _r(abs(d.X()), abs(d.Y()), abs(d.Z()), *radii, c.X(), c.Y(), c.Z())
    return ("other", index)


def _curve_key(edge, pair):
    c = BRepAdaptor_Curve(edge.wrapped)
    t = c.GetType()
    if t == 1:  # circle: centre, axis, radius
        g = c.Circle(); o = g.Location(); d = g.Axis().Direction()
        return (1, pair) + _r(o.X(), o.Y(), o.Z(), abs(d.X()), abs(d.Y()), abs(d.Z()), g.Radius())
    if t == 0:  # line: direction
        d = c.Line().Direction()
        return (0, pair) + _r(abs(d.X()), abs(d.Y()), abs(d.Z()))
    return None


def _goes_on(a, b, v):
    """Whether two edges that share the point v go on into one another there without a corner."""
    ways = []
    for e in (a, b):
        c = BRepAdaptor_Curve(e.wrapped)
        found = []
        for t, sign in ((c.FirstParameter(), 1.0), (c.LastParameter(), -1.0)):
            p, d = gp_Pnt(), gp_Vec()
            c.D1(t, p, d)
            found.append((p.Distance(gp_Pnt(*v)), sign, d))
        _, sign, d = min(found, key=lambda x: x[0])
        if d.Magnitude() < 1e-12:
            return False
        ways.append(d.Multiplied(sign))
    return ways[0].Angle(ways[1].Reversed()) <= 0.01


def topology(shape):
    """Counts by corpus/README.md § Topology: faces are connected pieces of one surface; edges are
    maximal curves between two different pieces (seam and degenerate edges are not counted), of pieces that lie
    on one line or circle or go on without a corner where no other edge ends (spec/naming.md § Edges);
    vertices are the end points of counted edges that are not closed curves."""
    faces = shape.faces()
    keys = [_surface_key(f, i) for i, f in enumerate(faces)]
    parent = list(range(len(faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    boundary = []
    for e in shape.edges():
        if BRep_Tool.Degenerated_s(e.wrapped):
            continue
        adj = sorted({i for i, f in enumerate(faces) if any(e.is_same(fe) for fe in f.edges())})
        if len(adj) < 2:
            continue  # a seam: the same face on both sides
        a, b = adj[0], adj[1]
        if keys[a] == keys[b]:
            parent[find(a)] = find(b)  # two pieces of one surface are one face
        else:
            boundary.append((e, a, b))
    n_faces = len({find(i) for i in range(len(faces))})
    boundary = [(e, tuple(sorted((find(a), find(b))))) for e, a, b in boundary]
    boundary = [(e, p) for e, p in boundary if p[0] != p[1]]

    ends = [sorted({_r(v.X, v.Y, v.Z) for v in e.vertices()}) for e, _ in boundary]
    at = {}
    for k, pts in enumerate(ends):
        for v in pts:
            at.setdefault(v, []).append(k)
    group = list(range(len(boundary)))

    def gfind(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    gone = set()  # vertices inside a maximal curve (two pieces of one curve meet there)
    for v, ks in at.items():
        if len(ks) == 2:
            ka, kb = (_curve_key(*boundary[k]) for k in ks)
            (ea, pa), (eb, pb) = (boundary[k] for k in ks)
            if (ka is not None and ka == kb) or (pa == pb and all(len(ends[k]) == 2 for k in ks) and _goes_on(ea, eb, v)):
                group[gfind(ks[0])] = gfind(ks[1])
                gone.add(v)
    chains = {}
    for k in range(len(boundary)):
        chains.setdefault(gfind(k), []).append(k)
    verts = set()
    for ks in chains.values():
        pts = {v for k in ks for v in ends[k]} - gone
        closed = not pts or (len(ks) == 1 and len(ends[ks[0]]) == 1)
        if not closed:  # a closed curve has no end points
            verts |= pts
    return {"solids": len(shape.solids()), "faces": n_faces, "edges": len(chains), "vertices": len(verts)}
'''


def exp(volume, area, com, lo, hi, note):
    return {
        "note": note,
        "volume_mm3": volume,
        "area_mm2": area,
        "center_of_mass_mm": com,
        "bbox_min_mm": lo,
        "bbox_max_mm": hi,
    }


# 1. block 40 x 25 x 10 with its corner at the origin
emit(
    "prim_block", "Block",
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=40 mm h=25 mm\n  }\n  extrude e from s.r distance=10 mm\n",
    exp(40 * 25 * 10, 2 * (40 * 25 + 40 * 10 + 25 * 10), [20, 12.5, 5], [0, 0, 0], [40, 25, 10],
        "A rectangle extruded: the simplest solid."),
    "shape = Box(40, 25, 10, align=(Align.MIN, Align.MIN, Align.MIN))",
)

# 2. cylinder r = 12.5, h = 30 standing on the XY plane
r, h = 12.5, 30
emit(
    "prim_cylinder", "Cylinder",
    "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=12.5 mm\n  }\n  extrude e from s distance=30 mm\n",
    exp(PI * r * r * h, 2 * PI * r * (r + h), [0, 0, h / 2], [-r, -r, 0], [r, r, h],
        "A circle extruded."),
    "shape = Cylinder(12.5, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))",
)

# 3. cone r = 15, h = 40 by revolving a right triangle about the Z axis
r, h = 15, 40
slant = math.hypot(r, h)
emit(
    "prim_cone", "Cone",
    "  sketch s on plane.XZ {\n    line a start=(0 mm, 0 mm) end=(15 mm, 0 mm)\n    line b start=(15 mm, 0 mm) end=(0 mm, 40 mm)\n    line c start=(0 mm, 40 mm) end=(0 mm, 0 mm)\n  }\n  revolve v from s axis=axis.Z\n",
    exp(PI * r * r * h / 3, PI * r * (r + slant), [0, 0, h / 4], [-r, -r, 0], [r, r, h],
        "A triangle revolved about the axis along one of its sides."),
    "shape = Cone(15, 0, 40, align=(Align.CENTER, Align.CENTER, Align.MIN))",
)

# 4. sphere R = 20 by revolving a half disk
R = 20
emit(
    "prim_sphere", "Sphere",
    "  sketch s on plane.XZ {\n    arc a start=(0 mm, -20 mm) end=(0 mm, 20 mm) through=(20 mm, 0 mm)\n    line l start=(0 mm, 20 mm) end=(0 mm, -20 mm)\n  }\n  revolve v from s axis=axis.Z\n",
    exp(4 / 3 * PI * R**3, 4 * PI * R * R, [0, 0, 0], [-R, -R, -R], [R, R, R],
        "A half disk revolved: a sphere from an arc and a line."),
    "shape = Sphere(20)",
)

# 5. torus: major radius 30, minor radius 8
Rt, rt = 30, 8
emit(
    "prim_torus", "Torus",
    "  sketch s on plane.XZ {\n    circle c center=(30 mm, 0 mm) r=8 mm\n  }\n  revolve v from s axis=axis.Z\n",
    exp(2 * PI**2 * Rt * rt**2, 4 * PI**2 * Rt * rt, [0, 0, 0], [-(Rt + rt), -(Rt + rt), -rt], [Rt + rt, Rt + rt, rt],
        "A circle revolved about an axis that does not touch it."),
    "shape = Torus(30, 8)",
)

# 6. wedge: right triangle 30 x 20, extruded 15
emit(
    "prim_wedge", "Wedge",
    "  sketch s on plane.XY {\n    line a start=(0 mm, 0 mm) end=(30 mm, 0 mm)\n    line b start=(30 mm, 0 mm) end=(0 mm, 20 mm)\n    line c start=(0 mm, 20 mm) end=(0 mm, 0 mm)\n  }\n  extrude e from s distance=15 mm\n",
    exp(0.5 * 30 * 20 * 15, 2 * 300 + (30 + 20 + math.hypot(30, 20)) * 15, [10, 20 / 3, 7.5], [0, 0, 0], [30, 20, 15],
        "A closed chain of three lines extruded."),
    "shape = extrude(Polygon((0, 0), (30, 0), (0, 20), align=None), amount=15)",
)

# 7. tube: outer r 20, inner r 14, length 50
Ro, ri, L = 20, 14, 50
emit(
    "prim_tube", "Tube",
    "  sketch s on plane.XY {\n    circle outer center=(0 mm, 0 mm) r=20 mm\n    circle inner center=(0 mm, 0 mm) r=14 mm\n  }\n  extrude e from s distance=50 mm\n",
    exp(PI * (Ro**2 - ri**2) * L, 2 * PI * (Ro + ri) * L + 2 * PI * (Ro**2 - ri**2), [0, 0, L / 2], [-Ro, -Ro, 0], [Ro, Ro, L],
        "Two nested circles: the inner one is a hole."),
    "shape = Cylinder(20, 50, align=(Align.CENTER, Align.CENTER, Align.MIN)) - Cylinder(14, 50, align=(Align.CENTER, Align.CENTER, Align.MIN))",
)

# 8. hexagonal prism, circumradius 12, height 20 (a vertex on +X)
rc, hh = 12, 20
side_area = 3 * math.sqrt(3) / 2 * rc * rc
emit(
    "prim_hex_prism", "Hex prism",
    "  sketch s on plane.XY {\n    polygon g center=(0 mm, 0 mm) sides=6 r=12 mm\n  }\n  extrude e from s distance=20 mm\n",
    exp(side_area * hh, 2 * side_area + 6 * rc * hh, [0, 0, hh / 2], [-rc, -rc * math.sin(PI / 3), 0], [rc, rc * math.sin(PI / 3), hh],
        "A regular polygon extruded."),
    "shape = extrude(RegularPolygon(radius=12, side_count=6), amount=20)",
)
