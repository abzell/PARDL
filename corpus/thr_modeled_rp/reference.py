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


shape = Box(40, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape -= Cylinder(7.6, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
profile = Wire([
        Edge.make_three_point_arc(Vector(7.537491701534494, 0, 0.5304204287836978), Vector(7.554898759931478, 0, 0.5169072743089044), Vector(7.573799522203755, 0, 0.5055771281746936)),
        Edge.make_line(Vector(7.573799522203756, 0, 0.5055771281746935), Vector(8.232183880865234, 0, 0.16284392445688478)),
        Edge.make_three_point_arc(Vector(8.232183880865234, 0, 0.16284392445688534), Vector(8.331000000000001, 0, 0.0), Vector(8.232183880865234, 0, -0.16284392445688534)),
        Edge.make_line(Vector(8.232183880865234, 0, -0.16284392445688478), Vector(7.573799522203756, 0, -0.5055771281746935)),
        Edge.make_three_point_arc(Vector(7.573799522203755, 0, -0.5055771281746936), Vector(7.554898759931478, 0, -0.5169072743089044), Vector(7.537491701534494, 0, -0.5304204287836978)),
        Edge.make_line(Vector(7.537491701534494, 0, -0.5304204287836978), Vector(7.537491701534494, 0, 0.5304204287836978)),
    ])
shape -= thread_cut(profile, 1.3368421052631578, 10.0, False, (0.0, 0.0, 20.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0))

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
