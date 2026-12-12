"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Box(100, 60, 10, align=(Align.MIN, Align.MIN, Align.MIN))
sec = Polyline((25, 10), (35, 10), (33, 30), (27, 30), close=True)
rib = extrude(Plane.YZ.offset(10) * make_face(sec), amount=80)
cut = Plane.YZ.offset(10) * make_face(Polyline((30.0, 26.685037313663734), (26.701488842937003, 27.014888429370036), (27, 30), (33, 30), (33.298511157063, 27.014888429370036), close=True))
disk = Plane.YZ.offset(10) * Pos(30.0, 26.685037313663734) * Circle(3.3149626863362673)
rib = rib - extrude(cut, amount=80) + (extrude(cut, amount=80) & extrude(disk, amount=80))
shape = shape + rib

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
