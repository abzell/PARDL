"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

def face3(loops):
    ws = []
    for loop in loops:
        es = []
        for s in loop:
            if s[0] == 'L':
                es.append(Line(s[1], s[2]))
            elif s[0] == 'A':
                es.append(ThreePointArc(s[1], s[2], s[3]))
            else:
                es.append(Edge.make_circle(s[2], Plane(origin=s[1], z_dir=s[3])))
        ws.append(Wire(es))
    return Face(ws[0], ws[1:])


def halfspace(shape, P, n):
    return split(shape, bisect_by=Plane(origin=P, z_dir=n), keep=Keep.TOP)


parts = []
_f = face3([[('C', (-600.0, 0.0, -0.0), 30.15, (1.0, 0.0, 0.0))], [('C', (-600.0, 0.0, -0.0), 26.95, (1.0, 0.0, 0.0))]])
_b = extrude(_f, amount=1600.0, dir=(1.0, 0.0, 0.0))
_b = halfspace(_b, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
_b = halfspace(_b, (400.0, 0.0, 0.0), (-1.0, -0.0, -0.0))
parts.append(_b)
_f = face3([[('C', (200.0, -0.0, 800.0), 24.15, (0.0, 0.0, -1.0))], [('C', (200.0, -0.0, 800.0), 20.95, (0.0, 0.0, -1.0))]])
_b = extrude(_f, amount=1300.0, dir=(0.0, 0.0, -1.0))
_b = halfspace(_b, (200.0, 0.0, 300.0), (0.0, 0.0, -1.0))
_b = halfspace(_b, (0.0, 0.0, 0.0), (-0.0, -0.0, 1.0))
_b = _b - Solid.make_cylinder(30.15, 4000, Plane(origin=(-2000.0, 0.0, 0.0), z_dir=(1.0, 0.0, 0.0)))
parts.append(_b)
shape = Compound(children=parts)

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
