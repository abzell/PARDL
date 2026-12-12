"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Box(1700.0, 1200.0, 30.0, align=(Align.MIN, Align.MIN, Align.MIN))
shape = shape + Pos(21.5, 900.0, 30.0) * Cylinder(1.5, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(40.0, 900.0, 30.0) * Cylinder(2.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(64.0, 900.0, 30.0) * Cylinder(7.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(95.0, 900.0, 30.0) * Cylinder(9.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(129.0, 900.0, 30.0) * Cylinder(10.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(169.0, 900.0, 30.0) * Cylinder(15.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(216.5, 900.0, 30.0) * Cylinder(17.5, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(284.0, 900.0, 30.0) * Cylinder(35.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(389.0, 900.0, 30.0) * Cylinder(55.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(519.0, 900.0, 30.0) * Cylinder(60.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(674.0, 900.0, 30.0) * Cylinder(80.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(894.0, 900.0, 30.0) * Cylinder(125.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Pos(1284.0, 900.0, 30.0) * Cylinder(250.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape - Pos(21.0, 280.0, 15.0) * Cylinder(1.0, 40.0)
shape = shape - Pos(38.5, 280.0, 15.0) * Cylinder(1.5, 40.0)
shape = shape - Pos(57.5, 280.0, 15.0) * Cylinder(2.5, 40.0)
shape = shape - Pos(79.0, 280.0, 15.0) * Cylinder(4.0, 40.0)
shape = shape - Pos(104.0, 280.0, 15.0) * Cylinder(6.0, 40.0)
shape = shape - Pos(134.0, 280.0, 15.0) * Cylinder(9.0, 40.0)
shape = shape - Pos(170.5, 280.0, 15.0) * Cylinder(12.5, 40.0)
shape = shape - Pos(218.0, 280.0, 15.0) * Cylinder(20.0, 40.0)
shape = shape - Pos(283.0, 280.0, 15.0) * Cylinder(30.0, 40.0)
shape = shape - Pos(378.0, 280.0, 15.0) * Cylinder(50.0, 40.0)
shape = shape - Pos(518.0, 280.0, 15.0) * Cylinder(75.0, 40.0)
shape = shape - Pos(708.0, 280.0, 15.0) * Cylinder(100.0, 40.0)
shape = shape - Pos(973.0, 280.0, 15.0) * Cylinder(150.0, 40.0)
shape = shape - Pos(1363.0, 280.0, 15.0) * Cylinder(225.0, 40.0)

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
