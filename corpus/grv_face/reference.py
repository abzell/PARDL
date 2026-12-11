"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Box(60, 60, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
profile = Wire([
        Edge.make_line(Vector(19.8, 0, 0.0), Vector(20.0, 0, 0.2)),
        Edge.make_line(Vector(20.0, 0, 0.2), Vector(20.0, 0, 1.8)),
        Edge.make_three_point_arc(Vector(20.0, 0, 1.8), Vector(20.087867965644037, 0, 2.012132034355964), Vector(20.3, 0, 2.1)),
        Edge.make_line(Vector(20.3, 0, 2.1), Vector(23.5, 0, 2.1)),
        Edge.make_three_point_arc(Vector(23.5, 0, 2.1), Vector(23.712132034355964, 0, 2.012132034355964), Vector(23.8, 0, 1.8)),
        Edge.make_line(Vector(23.8, 0, 1.8), Vector(23.8, 0, 0.19999999999999996)),
        Edge.make_line(Vector(23.8, 0, 0.2), Vector(24.0, 0, 0.0)),
        Edge.make_line(Vector(24.0, 0, 0.0), Vector(24.0, 0, -1.0)),
        Edge.make_line(Vector(24.0, 0, -1.0), Vector(19.8, 0, -1.0)),
        Edge.make_line(Vector(19.8, 0, -1.0), Vector(19.8, 0, 0.0)),
    ])
cut = Solid.revolve(Face(profile), 360, Axis.Z)
shape = shape - Plane(origin=(0, 0, 20), x_dir=(1, 0, 0), z_dir=(0, 0, -1)).location * cut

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
