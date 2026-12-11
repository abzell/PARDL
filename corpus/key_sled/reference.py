"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Rot(0, 90, 0) * Cylinder(15, 80, align=(Align.CENTER, Align.CENTER, Align.MIN))
plane = Plane(origin=(32.5, 0.0, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.8660254037844387, 0.49999999999999994))
disc = Rot(90, 0, 0) * Cylinder(20.0, 8.0)
cut = plane.location * (Pos(-12.5, 0, 31.0) * disc + Pos(12.5, 0, 31.0) * disc + Pos(0, 0, 31.0) * Box(25.0, 8.0, 40.0))
shape = shape - cut

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
# the box of the geometry, without the tolerances of its edges and vertices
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
