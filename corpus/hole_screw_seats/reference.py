"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Box(60, 40, 20, align=(Align.MIN, Align.MIN, Align.MIN))
shape = shape - Pos(15, 20, 10) * Cylinder(4.5, 20)
shape = shape - Pos(15, 20, 16) * Cylinder(7.5, 8)
shape = shape - Pos(45, 20, 10) * Cylinder(3.3, 20)
shape = shape - Pos(45, 20, 20 - 3.42 / 2) * Cone(3.3, 6.72, 3.42)
shape = shape - Pos(30, 32, 10) * Cylinder(2.65, 20)
shape = shape - Pos(30, 32, 16) * Cylinder(5, 8)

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
