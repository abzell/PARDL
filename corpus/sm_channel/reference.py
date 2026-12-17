"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

from OCP.gp import gp_Trsf


def place(s, M):
    tr = gp_Trsf()
    tr.SetValues(*M[0], *M[1], *M[2])
    return s.moved(Location(tr))


def wire(segs):
    if segs[0][0] == 'C':
        return Wire([Edge.make_circle(segs[0][2], Plane((segs[0][1][0], segs[0][1][1], segs[0][1][2])))])
    es = []
    for s in segs:
        if s[0] == 'L':
            es.append(Line(s[1], s[2]))
        else:
            es.append(ThreePointArc(s[1], s[2], s[3]))
    return Wire(es)


def plate(loops, t):
    return extrude(Face(wire(loops[0]), [wire(lp) for lp in loops[1:]]), amount=t)


def bevel(la, lb):
    return Solid(loft([Face(wire(la)), Face(wire(lb))], ruled=True).wrapped)


def sector(pts, c, ax, deg):
    f = Face(Wire.make_polygon([Vector(*p) for p in pts], close=True))
    return revolve(f, axis=Axis(c, ax), revolution_arc=deg)


parts = []

parts.append(place(plate([[('L', (0.0, 0.0, 0.0), (0.0, -30.0, 0.0)), ('L', (0.0, -30.0, 0.0), (26.0, -30.0, 0.0)), ('L', (26.0, -30.0, 0.0), (26.0, 0.0, 0.0)), ('L', (26.0, 0.0, 0.0), (0.0, 0.0, 0.0))]], 1.5), [[0.0, 0.0, -1.0, 0.0], [-1.0, 0.0, 0.0, 30.0], [0.0, 1.0, 0.0, 0.0]]))
parts.append(place(plate([[('L', (33.060729488943, 0.0, 0.0), (33.060729488943, -30.0, 0.0)), ('L', (33.060729488943, -30.0, 0.0), (65.060729488943, -30.0, 0.0)), ('L', (65.060729488943, -30.0, 0.0), (65.060729488943, 0.0, 0.0)), ('L', (65.060729488943, 0.0, 0.0), (33.060729488943, 0.0, 0.0))]], 1.5), [[1.0, 0.0, -0.0, -29.060729488943], [-0.0, 0.0, -1.0, 0.0], [0.0, 1.0, 0.0, 0.0]]))
parts.append(place(plate([[('L', (72.121458977886, 0.0, 0.0), (72.121458977886, -30.0, 0.0)), ('L', (72.121458977886, -30.0, 0.0), (87.621458977886, -30.0, 0.0)), ('L', (87.621458977886, -30.0, 0.0), (87.621458977886, 0.0, 0.0)), ('L', (87.621458977886, 0.0, 0.0), (72.121458977886, 0.0, 0.0))]], 1.5), [[0.0, 0.0, 1.0, 40.0], [1.0, 0.0, -0.0, -68.121458977886], [0.0, 1.0, 0.0, 0.0]]))
parts.append(place(plate([[('L', (94.682188466829, 0.0, 0.0), (94.682188466829, -30.0, 0.0)), ('L', (94.682188466829, -30.0, 0.0), (109.182188466829, -30.0, 0.0)), ('L', (109.182188466829, -30.0, 0.0), (109.182188466829, 0.0, 0.0)), ('L', (109.182188466829, 0.0, 0.0), (94.682188466829, 0.0, 0.0))]], 1.5), [[1.0, 0.0, -0.0, -49.182188466829], [-0.0, 0.0, -1.0, 25.0], [0.0, 1.0, 0.0, 0.0]]))
parts.append(place(sector([(26.0, 0.0, 0.0), (26.0, 0.0, 1.5), (26.0, -30.0, 1.5), (26.0, -30.0, 0.0)], (26.0, 0.0, -4.0), (0.0, 1.0, 0.0), 90.0), [[0.0, 0.0, -1.0, 0.0], [-1.0, 0.0, 0.0, 30.0], [0.0, 1.0, 0.0, 0.0]]))
parts.append(place(sector([(65.060729488943, 0.0, 0.0), (65.060729488943, 0.0, 1.5), (65.060729488943, -30.0, 1.5), (65.060729488943, -30.0, 0.0)], (65.060729488943, 0.0, -4.0), (0.0, 1.0, 0.0), 90.0), [[1.0, 0.0, -0.0, -29.060729488943], [-0.0, 0.0, -1.0, 0.0], [0.0, 1.0, 0.0, 0.0]]))
parts.append(place(sector([(87.621458977886, 0.0, 1.5), (87.621458977886, 0.0, 0.0), (87.621458977886, -30.0, 0.0), (87.621458977886, -30.0, 1.5)], (87.621458977886, 0.0, 5.5), (0.0, -1.0, 0.0), 90.0), [[0.0, 0.0, 1.0, 40.0], [1.0, 0.0, -0.0, -68.121458977886], [0.0, 1.0, 0.0, 0.0]]))

shape = parts[0]
for _p in parts[1:]:
    shape = shape.fuse(_p)
shape = shape.clean()

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
bb = shape.bounding_box()
c = _v.CentreOfMass()
print(json.dumps({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces()),
                 "edges": len(shape.edges()), "vertices": len(shape.vertices())},
}))
