"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

p = Wire([Edge.make_line((40, 0), (40, 20)), Edge.make_bezier((40, 20), (20, 28), (0, 20)),
          Edge.make_line((0, 20), (0, 0)), Edge.make_line((0, 0), (40, 0))])
b = extrude(Face(p), amount=15)
shape = offset(b, amount=2, openings=[b.faces().sort_by(Axis.Z)[-1]], kind=Kind.INTERSECTION)

from OCP.GeomAbs import GeomAbs_C3
from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideContinuity


def split(s):
    d = ShapeUpgrade_ShapeDivideContinuity(s.wrapped)
    d.SetBoundaryCriterion(GeomAbs_C3)
    d.SetPCurveCriterion(GeomAbs_C3)
    d.SetSurfaceCriterion(GeomAbs_C3)
    d.Perform()
    return d


def measured(f):
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(split(f).Result(), g, 1e-12)
    return g


def area(f):
    return measured(f).Mass()


def centre(f):
    return Vector(measured(f).CentreOfMass())


_d = split(shape)
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(_d.Result(), _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(_d.Result(), _a, 1e-12)
bb = shape.bounding_box()
c = _v.CentreOfMass()
print(json.dumps({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces()),
                 "edges": len(shape.edges()), "vertices": len(shape.vertices())},
}))
