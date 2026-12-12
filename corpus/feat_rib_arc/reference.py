"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

import math
shape = Box(100, 60, 5, align=(Align.MIN, Align.MIN, Align.MIN))
rib = make_face(Plane.XZ.offset(-10) * Wire([CenterArc((50, 5), 25, math.degrees(math.atan2(20, 15)), math.degrees(math.atan2(20, -15) - math.atan2(20, 15))), Line((35, 25), (35, 5)), Line((35, 5), (65, 5)), Line((65, 5), (65, 25))]))
shape = shape + extrude(rib, amount=2, both=True)
ring = Pos(50, 30, 5) * (Cylinder(22, 15, align=(Align.CENTER, Align.CENTER, Align.MIN)) - Cylinder(18, 15, align=(Align.CENTER, Align.CENTER, Align.MIN)))
keep = Pos(50, 30, 5) * extrude(Polygon((0, 0), (40 * math.cos(math.pi / 6), 40 * math.sin(math.pi / 6)), (0, 40), (-40 * math.cos(math.pi / 6), 40 * math.sin(math.pi / 6)), align=None), amount=15)
shape = shape + (ring & keep)

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
_b = Bnd_Box()
BRepBndLib.AddOptimal_s(shape.wrapped, _b, False, False)
_p0, _p1 = _b.CornerMin(), _b.CornerMax()
c = _v.CentreOfMass()
print(json.dumps({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [_p0.X(), _p0.Y(), _p0.Z()], "bbox_max_mm": [_p1.X(), _p1.Y(), _p1.Z()],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},
}))
