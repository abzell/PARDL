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

parts.append(place(plate([[('L', (0.0, 0.0, 0.0), (80.0, 0.0, 0.0)), ('L', (80.0, 0.0, 0.0), (80.0, 60.0, 0.0)), ('L', (80.0, 60.0, 0.0), (0.0, 60.0, 0.0)), ('L', (0.0, 60.0, 0.0), (0.0, 0.0, 0.0))]], 1.2), [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]))
parts.append(place(plate([[('L', (0.0, -2.324778563656, 0.0), (0.0, -20.124778563656, 0.0)), ('L', (0.0, -20.124778563656, 0.0), (82.2, -20.124778563656, 0.0)), ('L', (82.2, -20.124778563656, 0.0), (82.2, -2.324778563656, 0.0)), ('L', (82.2, -2.324778563656, 0.0), (0.0, -2.324778563656, 0.0))]], 1.2), [[1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, -2.2], [0.0, -1.0, 0.0, -0.124778563656]]))
parts.append(place(plate([[('L', (82.324778563656, -0.5, 0.0), (100.124778563656, -0.5, 0.0)), ('L', (100.124778563656, -0.5, 0.0), (100.124778563656, 60.5, 0.0)), ('L', (100.124778563656, 60.5, 0.0), (82.324778563656, 60.5, 0.0)), ('L', (82.324778563656, 60.5, 0.0), (82.324778563656, -0.5, 0.0))]], 1.2), [[0.0, 0.0, -1.0, 82.2], [0.0, 1.0, 0.0, 0.0], [1.0, 0.0, 0.0, -80.124778563656]]))
parts.append(place(plate([[('L', (82.2, 62.324778563656, 0.0), (82.2, 80.124778563656, 0.0)), ('L', (82.2, 80.124778563656, 0.0), (-0.7, 80.124778563656, 0.0)), ('L', (-0.7, 80.124778563656, 0.0), (-0.7, 62.324778563656, 0.0)), ('L', (-0.7, 62.324778563656, 0.0), (82.2, 62.324778563656, 0.0))]], 1.2), [[1.0, 0.0, 0.0, 0.0], [0.0, 0.0, -1.0, 62.2], [0.0, 1.0, 0.0, -60.124778563656]]))
parts.append(place(plate([[('L', (-2.324778563656, 60.7, 0.0), (-20.124778563656, 60.7, 0.0)), ('L', (-20.124778563656, 60.7, 0.0), (-20.124778563656, 0.0, 0.0)), ('L', (-20.124778563656, 0.0, 0.0), (-2.324778563656, 0.0, 0.0)), ('L', (-2.324778563656, 0.0, 0.0), (-2.324778563656, 60.7, 0.0))]], 1.2), [[0.0, 0.0, 1.0, -2.2], [0.0, 1.0, 0.0, 0.0], [-1.0, 0.0, 0.0, -0.124778563656]]))
parts.append(place(sector([(0.0, 0.0, 1.2), (0.0, 0.0, 0.0), (80.0, 0.0, 0.0), (80.0, 0.0, 1.2)], (0.0, 0.0, 2.2), (-1.0, 0.0, 0.0), 90.0), [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]))
parts.append(place(sector([(80.0, 0.0, 1.2), (80.0, 0.0, 0.0), (80.0, 60.0, 0.0), (80.0, 60.0, 1.2)], (80.0, 0.0, 2.2), (-0.0, -1.0, 0.0), 90.0), [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]))
parts.append(place(sector([(80.0, 60.0, 1.2), (80.0, 60.0, 0.0), (0.0, 60.0, 0.0), (0.0, 60.0, 1.2)], (80.0, 60.0, 2.2), (1.0, 0.0, 0.0), 90.0), [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]))
parts.append(place(sector([(0.0, 60.0, 1.2), (0.0, 60.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.2)], (0.0, 60.0, 2.2), (-0.0, 1.0, 0.0), 90.0), [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]))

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
