"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

u = [0.0, 10.0, 40.0, 55.0]
sides = [([[[-10.0, -10.0, 0.0], [10.0, -10.0, 0.0]], [[-14.0, -10.0, 10.0], [14.0, -10.0, 10.0]], [[-6.0, -10.0, 40.0], [6.0, -10.0, 40.0]], [[-9.0, -10.0, 55.0], [9.0, -10.0, 55.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1), ([[[10.0, -10.0, 0.0], [10.0, 10.0, 0.0]], [[14.0, -10.0, 10.0], [14.0, 10.0, 10.0]], [[6.0, -10.0, 40.0], [6.0, 10.0, 40.0]], [[9.0, -10.0, 55.0], [9.0, 10.0, 55.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1), ([[[10.0, 10.0, 0.0], [-10.0, 10.0, 0.0]], [[14.0, 10.0, 10.0], [-14.0, 10.0, 10.0]], [[6.0, 10.0, 40.0], [-6.0, 10.0, 40.0]], [[9.0, 10.0, 55.0], [-9.0, 10.0, 55.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1), ([[[-10.0, 10.0, 0.0], [-10.0, -10.0, 0.0]], [[-14.0, 10.0, 10.0], [-14.0, -10.0, 10.0]], [[-6.0, 10.0, 40.0], [-6.0, -10.0, 40.0]], [[-9.0, 10.0, 55.0], [-9.0, -10.0, 55.0]]], [1.0, 1.0], [0.0, 1.0], [2, 2], 1)]
caps = [Face(Wire.make_polygon([(-10.0, -10.0, 0.0), (10.0, -10.0, 0.0), (10.0, 10.0, 0.0), (-10.0, 10.0, 0.0)])), Face(Wire.make_polygon([(-9.0, -10.0, 55.0), (9.0, -10.0, 55.0), (9.0, 10.0, 55.0), (-9.0, 10.0, 55.0)]))]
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

look = {'front': ('plane', [0.0, -10.0, 23.631707819678308], [0.0, -1.0, 0.0]), 'right': ('bspline', 1152.0594334719738, None)}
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
out = ({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces()),
                 "edges": len(shape.edges()), "vertices": len(shape.vertices())},
})
from OCP.BRepAdaptor import BRepAdaptor_Surface
flat, bores = [], []
for f in shape.faces():
    if f.geom_type == GeomType.PLANE:
        flat.append((centre(f), f.normal_at(), area(f)))
    elif f.geom_type == GeomType.CYLINDER:
        ax, b = f.axis_of_rotation, f.bounding_box()
        bores.append((ax.position.X, ax.position.Y, f.radius, b.min.Z, b.max.Z, abs(ax.direction.Z)))
for name, (kind, p, q) in look.items():
    if kind == 'plane':
        c, n, a = min(flat, key=lambda x: (x[0] - Vector(*p)).length + (x[1] - Vector(*q)).length)
        got = {'type': kind, 'normal': list(n), 'point_mm': list(c), 'area_mm2': a}
    elif kind == 'sphere':
        balls = [f for f in shape.faces() if f.geom_type == GeomType.SPHERE]
        balls = [BRepAdaptor_Surface(f.wrapped).Sphere() for f in balls]
        balls = [([b.Location().X(), b.Location().Y(), b.Location().Z()], b.Radius()) for b in balls]
        c, r = min(balls, key=lambda b: (Vector(*b[0]) - Vector(*p)).length)
        got = {'type': kind, 'centre_mm': c, 'radius_mm': r}
    elif kind == 'bspline':
        areas = [area(f) for f in shape.faces() if f.geom_type == GeomType.BSPLINE]
        got = {'type': kind, 'area_mm2': min(areas, key=lambda a: abs(a - p))}
    else:
        x, y, r, lo, hi, dz = min(bores, key=lambda b: abs(b[0] - p[0]) + abs(b[1] - p[1]) + abs(b[2] - q))
        got = {'type': kind, 'axis': [0.0, 0.0, dz], 'axis_point_mm': [x, y, 0.0], 'radius_mm': r,
               'span_mm': [lo, hi]}
    out.setdefault('published', {})[name] = [got]
print(json.dumps(out))

