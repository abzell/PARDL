"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.gp import gp_Dir


def thread_cut(profile, pitch, length, lefthand, origin, x_dir, z_dir, starts=1):
    # the profile's screw motion: swept along a helix of the lead with a fixed binormal (the axis), so
    # it keeps its attitude to the axis; from one lead before the start to one after the end, then
    # cut to the thread's length. Each further start is the first moved by a pitch along the axis.
    lead = starts * pitch
    r = min(v.X for v in profile.vertices())
    h = Helix(pitch=lead, height=length + 2 * lead, radius=r, center=(0, 0, -lead), lefthand=lefthand)
    mk = BRepOffsetAPI_MakePipeShell(Wire([h]).wrapped)
    mk.SetMode(gp_Dir(0, 0, 1))
    mk.SetTolerance(1e-7, 1e-7, 1e-7)
    mk.SetMaxDegree(14)
    mk.SetMaxSegments(1000)
    mk.Add((Pos(0, 0, -lead) * profile).wrapped)
    mk.Build()
    mk.MakeSolid()
    one = Solid(mk.Shape())
    swept = one
    for j in range(1, starts):
        swept = swept + Pos(0, 0, j * pitch) * one
    swept = swept & Cylinder(1000, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Plane(origin=origin, x_dir=x_dir, z_dir=z_dir).location * swept


shape = Rot(0, 90, 0) * Cylinder(10.4, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))
profile = Wire([
        Edge.make_line(Vector(9.449870780133667, 0, 0.22100246890577263), Vector(10.343392409745674, 0, 0.6861403882370848)),
        Edge.make_three_point_arc(Vector(10.343392409745674, 0, 0.6861403882370841), Vector(10.396857172463488, 0, 0.7236170232525887), Vector(10.438749999999997, 0, 0.7736966600878707)),
        Edge.make_line(Vector(10.438749999999997, 0, 0.7736966600878707), Vector(10.438749999999997, 0, -0.7736966600878707)),
        Edge.make_three_point_arc(Vector(10.438749999999997, 0, -0.7736966600878707), Vector(10.396857172463488, 0, -0.7236170232525887), Vector(10.343392409745674, 0, -0.6861403882370841)),
        Edge.make_line(Vector(10.343392409745674, 0, -0.6861403882370848), Vector(9.449870780133667, 0, -0.22100246890577263)),
        Edge.make_three_point_arc(Vector(9.449870780133667, 0, -0.22100246890577302), Vector(9.315763189879341, 0, 3.051258857565016e-17), Vector(9.449870780133667, 0, 0.22100246890577302)),
    ])
shape -= thread_cut(profile, 1.8142857142857143, 30.0, False, (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))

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
