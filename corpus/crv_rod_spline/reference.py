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


path = Wire([
    Edge.make_bezier((0.0, 0.0, 0.0), (18.257418583505537, 0.0, 0.0), (35.78827442136424, 21.420943759003666, 1.461296376927292), (50.0, 20.0, 10.0)),
    Edge.make_bezier((50.0, 20.0, 10.0), (63.97285603560351, 18.60293934966668, 18.395185777808564), (74.73721948729153, -4.8746125680737284, 33.63186522689104), (90.0, 0.0, 40.0)),
    Edge.make_bezier((90.0, 0.0, 40.0), (103.29370387340603, 4.2457307122774015, 45.54657113945665), (120.0, 30.0, 44.36528080058857), (120.0, 30.0, 60.0)),
])
shape = pipe(path, Plane.YZ * Circle(3))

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
