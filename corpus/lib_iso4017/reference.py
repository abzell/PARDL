"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

def item(v):
    shank = Pos(0, 0, -v["length"]) * Cylinder(v["d"] / 2, v["length"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = extrude(RegularPolygon(v["s"] / 3 ** 0.5, 6, major_radius=True, rotation=0), v["k"])
    return shank + head


shape = Compound([
    Pos(0.0, 0, 0) * item({'size': 'M5', 'd': 5, 'pitch': 0.8, 'length': 20, 's': 8, 'k': 3.5}),
    Pos(25.01110699893027, 0, 0) * item({'size': 'M12', 'd': 12, 'pitch': 1.75, 'length': 50, 's': 18, 'k': 7.5}),
    Pos(71.96152422706632, 0, 0) * item({'size': 'M30', 'd': 30, 'pitch': 3.5, 'length': 120, 's': 46, 'k': 18.7}),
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
