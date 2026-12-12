"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell


def pipe(path, section, frenet=False):
    # the swept surface to 1e-6 mm (build123d's sweep approximates it to about 1e-4)
    mk = BRepOffsetAPI_MakePipeShell(Wire([path]).wrapped if isinstance(path, Edge) else path.wrapped)
    mk.SetMode(frenet)
    mk.SetTolerance(1e-6, 1e-6, 1e-6)
    mk.SetMaxDegree(14)
    mk.SetMaxSegments(200)
    mk.Add(section.wire().wrapped)
    mk.Build()
    mk.MakeSolid()
    return Solid(mk.Shape())


# the helix of spec/curves.md, r = 8 + 6 phi / (2 pi) tan 10 deg, sampled densely
k = tan(radians(10))
pts = [((8 + 6 * f / (2 * pi) * k) * cos(f), (8 + 6 * f / (2 * pi) * k) * sin(f), 6 * f / (2 * pi))
       for f in (8 * pi * i / 1920 for i in range(1921))]
h = Edge.make_spline(pts)
shape = pipe(h, Plane(origin=h @ 0, z_dir=h % 0) * Circle(1.2), frenet=True)

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
bb = shape.bounding_box()
c = _v.CentreOfMass()
print(json.dumps({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},
    "published": globals().get("published", {}),
}))
