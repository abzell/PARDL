"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Rot(0, 90, 0) * Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))
# the thread starts at the end cap: the frame at its centre, z along its outward normal
cap = shape.faces().sort_by(Axis.X)[-1]
o, z = cap.center(), cap.normal_at(cap.center())
x = Vector(0, 0, 1).cross(z).normalized()
y = z.cross(x)
connectors = {'tip': {'origin_mm': list(o), 'x': list(x), 'y': list(y), 'z': list(z)}}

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
    "connectors": globals().get("connectors", {}),
}))
