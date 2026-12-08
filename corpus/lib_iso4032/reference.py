"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

def item(v):
    body = extrude(RegularPolygon(v["s"] / 3 ** 0.5, 6, major_radius=True, rotation=0), v["m"])
    return body - Cylinder(v["d"] / 2, v["m"], align=(Align.CENTER, Align.CENTER, Align.MIN))


shape = Compound([
    Pos(0.0, 0, 0) * item({'size': 'M3', 'd': 3, 's': 5.5, 'm': 2.4}),
    Pos(22.413030787576957, 0, 0) * item({'size': 'M10', 'd': 10, 's': 16, 'm': 8.4}),
    Pos(68.20874747733376, 0, 0) * item({'size': 'M30', 'd': 30, 's': 46, 'm': 25.6}),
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
