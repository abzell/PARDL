"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

h = 20 * sin(pi / 4)
path = Wire([Line((0, 0, 0), (0, 0, 60)), ThreePointArc((0, 0, 60), (20 - h, 0, 60 + h), (20, 0, 80)),
             Line((20, 0, 80), (80, 0, 80))])
shape = sweep(Plane.XY * Circle(5), path=path)
ring = Cylinder(8, 2) - Cylinder(5, 2)
shape = shape + Pos(0, 0, 15) * ring + Pos(0, 0, 55) * ring + Pos(23.58407346410207, 0, 80) * Rot(0, 90, 0) * ring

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
