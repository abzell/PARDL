"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

def item(v):
    shank = Pos(0, 0, -v["length"]) * Cylinder(v["d"] / 2, v["length"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = Cylinder(v["dk"] / 2, v["k"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    socket = Pos(0, 0, v["k"] - v["t"]) * extrude(RegularPolygon(v["s"] / 3 ** 0.5, 6, major_radius=True, rotation=0), v["t"])
    return shank + head - socket


shape = Compound([
    Pos(0.0, 0, 0) * item({'size': 'M3', 'd': 3, 'pitch': 0.5, 'length': 10, 'dk': 5.5, 'k': 3, 's': 2.5, 't': 1.3}),
    Pos(19.25, 0, 0) * item({'size': 'M8', 'd': 8, 'pitch': 1.25, 'length': 30, 'dk': 13, 'k': 8, 's': 6, 't': 4}),
    Pos(53.75, 0, 0) * item({'size': 'M24', 'd': 24, 'pitch': 3, 'length': 100, 'dk': 36, 'k': 24, 's': 19, 't': 12}),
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
