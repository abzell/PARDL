"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

u = [0.0, 30.614674589207183, 61.22934917841437]
sides = [([[[-10.0, -8.0, 0.0], [10.0, -8.0, 0.0]], [[6.765981284232265, -6.0, 33.23401871576773], [16.66547622084393, -6.0, 23.33452377915607]], [[40.0, -8.0, 50.0], [40.0, -8.0, 30.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1), ([[[10.0, -8.0, 0.0], [10.0, 8.0, 0.0]], [[16.66547622084393, -6.0, 23.33452377915607], [16.66547622084393, 6.0, 23.33452377915607]], [[40.0, -8.0, 30.0], [40.0, 8.0, 30.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1), ([[[10.0, 8.0, 0.0], [-10.0, 8.0, 0.0]], [[16.66547622084393, 6.0, 23.33452377915607], [6.765981284232265, 6.0, 33.23401871576773]], [[40.0, 8.0, 30.0], [40.0, 8.0, 50.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1), ([[[-10.0, 8.0, 0.0], [-10.0, -8.0, 0.0]], [[6.765981284232265, 6.0, 33.23401871576773], [6.765981284232265, -6.0, 33.23401871576773]], [[40.0, 8.0, 50.0], [40.0, -8.0, 50.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1)]
caps = [Face(Wire.make_polygon([(-10.0, -8.0, 0.0), (10.0, -8.0, 0.0), (10.0, 8.0, 0.0), (-10.0, 8.0, 0.0)])), Face(Wire.make_polygon([(40.0, -8.0, 50.0), (40.0, -8.0, 30.0), (40.0, 8.0, 30.0), (40.0, 8.0, 50.0)]))]
import numpy as np
from scipy.interpolate import CubicSpline
from OCP.Geom import Geom_BSplineSurface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.collections import Array1_double, Array1_int, Array2_double, Array2_gp_Pnt
from OCP.gp import gp_Pnt


def row(kind, values):
    a = kind(1, len(values))
    for i, v in enumerate(values):
        a.SetValue(i + 1, v)
    return a


def smooth_side(rows, weights, knots, mults, degree):
    # a cubic Bezier piece per span, from the values and slopes of the spline through each row of poles
    s = CubicSpline(u, np.array(rows), axis=0, bc_type='natural')
    q = [s(u[0])]
    for lo, hi in zip(u, u[1:]):
        q += [s(lo) + s(lo, 1) * (hi - lo) / 3, s(hi) - s(hi, 1) * (hi - lo) / 3, s(hi)]
    poles, w = Array2_gp_Pnt(1, len(weights), 1, len(q)), Array2_double(1, len(weights), 1, len(q))
    for j, r in enumerate(q):
        for i, p in enumerate(r):
            poles.SetValue(i + 1, j + 1, gp_Pnt(*map(float, p)))
            w.SetValue(i + 1, j + 1, weights[i])
    surface = Geom_BSplineSurface(poles, w, row(Array1_double, knots), row(Array1_double, u), row(Array1_int, mults),
                                  row(Array1_int, [4] + [3] * (len(u) - 2) + [4]), degree, 3)
    for k in range(2, len(u)):
        assert surface.RemoveVKnot(k, 1, 1e-9)
    side = Face(BRepBuilderAPI_MakeFace(surface, 1e-7).Face())
    flat = np.linalg.matrix_rank(np.concatenate(q) - q[0][0], tol=1e-9) == 2
    return Face(side.outer_wire()) if flat else side


faces = [smooth_side(*x) for x in sides] + caps
shape = Solid(Shell(faces))
shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())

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
