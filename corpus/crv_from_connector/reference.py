"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

block = Box(60, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
block -= Pos(10, 0, 0) * Cylinder(4, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
sec = Plane((10, 0, 20)) * Circle(6)
path = Wire([
    Line((10.0, 0.0, 20.0), (10.0, 0.0, 45.0)),
    ThreePointArc((10.0, 0.0, 45.0), (14.393398282201787, 0.0, 55.60660171779821), (25.0, 0.0, 60.0)),
    Line((25.0, 0.0, 60.0), (50.0, 0.0, 60.0)),
])
shape = block + sweep(sec, path=path, transition=Transition.RIGHT)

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
