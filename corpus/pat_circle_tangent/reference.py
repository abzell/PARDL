"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Cylinder(50, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Rot(0, 0, 0) * Pos(44, 0, 10) * Box(4, 10, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Rot(0, 0, 180) * Pos(44, 0, 10) * Box(4, 10, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape + Rot(0, 0, 270) * Pos(44, 0, 10) * Box(4, 10, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))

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
