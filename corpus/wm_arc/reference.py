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
_f = face3([[('C', (-500.0, 0.0, -0.0), 24.15, (1.0, 0.0, 0.0))], [('C', (-500.0, 0.0, -0.0), 20.95, (1.0, 0.0, 0.0))]])
_b = extrude(_f, amount=1300.0, dir=(1.0, 0.0, 0.0))
_b = halfspace(_b, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
_b = halfspace(_b, (300.0, 0.0, 0.0), (-1.0, -0.0, -0.0))
parts.append(_b)
_f = face3([[('C', (300.0, 0.0, -0.0), 24.15, (1.0, 0.0, 0.0))], [('C', (300.0, 0.0, -0.0), 20.95, (1.0, 0.0, 0.0))]])
parts.append(revolve(_f, axis=Axis((300.0, 0.0, 100.0), (0.0, -1.0, 0.0)), revolution_arc=90.0))
_f = face3([[('C', (400.0, 0.0, -300.0), 24.15, (0.0, -0.0, 1.0))], [('C', (400.0, 0.0, -300.0), 20.95, (0.0, -0.0, 1.0))]])
_b = extrude(_f, amount=1000.0, dir=(0.0, 0.0, 1.0))
_b = halfspace(_b, (400.0, 0.0, 100.0), (-0.0, 0.0, 1.0))
_b = halfspace(_b, (400.0, 0.0, 300.0), (-0.0, -0.0, -1.0))
parts.append(_b)
_f = face3([[('A', (300.0, -600.0, -17.0), (297.656854249492, -600.0, -22.656854249492), (292.0, -600.0, -25.0)), ('L', (292.0, -600.0, -25.0), (258.0, -600.0, -25.0)), ('A', (258.0, -600.0, -25.0), (252.343145750508, -600.0, -22.656854249492), (250.0, -600.0, -17.0)), ('L', (250.0, -600.0, -17.0), (250.0, -600.0, 17.0)), ('A', (250.0, -600.0, 17.0), (252.343145750508, -600.0, 22.656854249492), (258.0, -600.0, 25.0)), ('L', (258.0, -600.0, 25.0), (292.0, -600.0, 25.0)), ('A', (292.0, -600.0, 25.0), (297.656854249492, -600.0, 22.656854249492), (300.0, -600.0, 17.0)), ('L', (300.0, -600.0, 17.0), (300.0, -600.0, -17.0))], [('L', (296.0, -600.0, -17.0), (296.0, -600.0, 17.0)), ('A', (296.0, -600.0, 17.0), (294.828427124746, -600.0, 19.828427124746), (292.0, -600.0, 21.0)), ('L', (292.0, -600.0, 21.0), (258.0, -600.0, 21.0)), ('A', (258.0, -600.0, 21.0), (255.171572875254, -600.0, 19.828427124746), (254.0, -600.0, 17.0)), ('L', (254.0, -600.0, 17.0), (254.0, -600.0, -17.0)), ('A', (254.0, -600.0, -17.0), (255.171572875254, -600.0, -19.828427124746), (258.0, -600.0, -21.0)), ('L', (258.0, -600.0, -21.0), (292.0, -600.0, -21.0)), ('A', (292.0, -600.0, -21.0), (294.828427124746, -600.0, -19.828427124746), (296.0, -600.0, -17.0))]])
parts.append(revolve(_f, axis=Axis((0.0, -600.0, 0.0), (0.0, 0.0, 1.0)), revolution_arc=90.0))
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
