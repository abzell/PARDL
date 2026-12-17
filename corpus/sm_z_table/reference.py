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

parts.append(place(plate([[('L', (0.0, 0.0, 0.0), (0.0, -40.0, 0.0)), ('L', (0.0, -40.0, 0.0), (38.550252531694, -40.0, 0.0)), ('L', (38.550252531694, -40.0, 0.0), (38.550252531694, 0.0, 0.0)), ('L', (38.550252531694, 0.0, 0.0), (0.0, 0.0, 0.0))]], 1.5), [[1.0, -0.0, -0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, -0.0, 1.0, 0.0]]))
parts.append(place(plate([[('L', (40.500252531694, 0.0, 0.0), (40.500252531694, -40.0, 0.0)), ('L', (40.500252531694, -40.0, 0.0), (68.222077938642, -40.0, 0.0)), ('L', (68.222077938642, -40.0, 0.0), (68.222077938642, 0.0, 0.0)), ('L', (68.222077938642, 0.0, 0.0), (40.500252531694, 0.0, 0.0))]], 1.5), [[0.707106781187, 0.0, -0.707106781187, 12.387123060918], [0.0, 1.0, 0.0, 0.0], [0.707106781187, 0.0, 0.707106781187, -27.612876939082]]))
parts.append(place(plate([[('L', (70.172077938642, 0.0, 0.0), (70.172077938642, -40.0, 0.0)), ('L', (70.172077938642, -40.0, 0.0), (129.343650813896, -40.0, 0.0)), ('L', (129.343650813896, -40.0, 0.0), (129.343650813896, 0.0, 0.0)), ('L', (129.343650813896, 0.0, 0.0), (70.172077938642, 0.0, 0.0))]], 1.5), [[1.0, 0.0, 0.0, -8.1304473783], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 21.213203435596]]))
parts.append(place(sector([(38.550252531694, 0.0, 1.5), (38.550252531694, 0.0, 0.0), (38.550252531694, -40.0, 0.0), (38.550252531694, -40.0, 1.5)], (38.550252531694, 0.0, 3.5), (0.0, -1.0, 0.0), 45.0), [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]))
parts.append(place(sector([(68.222077938642, 0.0, 0.0), (68.222077938642, 0.0, 1.5), (68.222077938642, -40.0, 1.5), (68.222077938642, -40.0, 0.0)], (68.222077938642, 0.0, -2.0), (0.0, 1.0, 0.0), 45.0), [[0.707106781187, 0.0, -0.707106781187, 12.387123060918], [0.0, 1.0, 0.0, 0.0], [0.707106781187, 0.0, 0.707106781187, -27.612876939082]]))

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
