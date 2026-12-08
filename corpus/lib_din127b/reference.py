"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

def item(v):
    ring = Cylinder(v["d2"] / 2, v["h"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    return ring - Cylinder(v["d1"] / 2, v["h"], align=(Align.CENTER, Align.CENTER, Align.MIN))


shape = Compound([
    Pos(0.0, 0, 0) * item({'size': 'M5', 'd': 5, 'd1': 5.1, 'd2': 9.2, 'h': 1.2}),
    Pos(28.299999999999997, 0, 0) * item({'size': 'M16', 'd': 16, 'd1': 16.2, 'd2': 27.4, 'h': 3.5}),
    Pos(76.1, 0, 0) * item({'size': 'M30', 'd': 30, 'd1': 30.5, 'd2': 48.2, 'h': 6}),
])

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
