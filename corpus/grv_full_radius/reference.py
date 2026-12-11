"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))
profile = Wire([
        Edge.make_line(Vector(12.0, 0, 4), Vector(11.600000000000001, 0, 4)),
        Edge.make_three_point_arc(Vector(11.600000000000001, 0, 4.0), Vector(10.8, 0, 4.8), Vector(11.600000000000001, 0, 5.6)),
        Edge.make_line(Vector(11.600000000000001, 0, 5.6), Vector(12.0, 0, 5.6)),
        Edge.make_line(Vector(12, 0, 5.6), Vector(13.0, 0, 5.6)),
        Edge.make_line(Vector(13.0, 0, 5.6), Vector(13.0, 0, 4.0)),
        Edge.make_line(Vector(13.0, 0, 4.0), Vector(12, 0, 4.0)),
    ])
cut = Solid.revolve(Face(profile), 360, Axis.Z)
shape = shape - Plane(origin=(0.0, 0.0, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 0.0, 1.0)).location * cut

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
