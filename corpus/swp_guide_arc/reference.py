"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

from math import atan2
from OCP.BRepFill import BRepFill
from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SHELL


def swept(section, corners, holes, spans, closed, n=160):
    '''section(t) is (point, x, y); spans the pieces of t, one face each.'''
    def at(q, t):
        c, x, y = section(t)
        return c + x * q[0] + y * q[1]

    def edge(q, a, b):
        def slope(t, h):
            return ((at(q, t + h) - at(q, t)) * 4 - (at(q, t + 2 * h) - at(q, t))) * ((b - a) / (2 * h))

        h = (b - a) * 1e-4
        pts = [at(q, a + (b - a) * i / n) for i in range(n + 1)]
        tangents = [slope(a, h), slope(b, -h)]
        return Edge.make_spline(pts, tangents, parameters=[i / n for i in range(n + 1)], scale=False, tol=1e-9).wrapped

    sew = BRepBuilderAPI_Sewing(1e-5)
    for a, b in spans:
        for p, q in zip(corners, corners[1:] + corners[:1]):
            sew.Add(BRepFill.Face_s(edge(p, a, b), edge(q, a, b)))
    if not closed:
        for t in (spans[0][0], spans[-1][1]):
            sew.Add(make_face(Polyline(*[at(q, t) for q in corners], close=True)).wrapped)
    sew.Perform()
    shape = Solid(Shell(TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL).Current()))
    if shape.volume < 0:
        shape = Solid(shape.wrapped.Reversed())
    for x, y, r in holes:
        rings = []
        for i in range(41):
            c, u, v = section(spans[0][0] + (spans[-1][1] - spans[0][0]) * i / 40)
            rings.append(Plane(c + u * x + v * y, x_dir=u, z_dir=u.cross(v)) * Circle(r))
        shape = shape - loft(rings)
    return shape


def angle(q):
    return atan2(15, 40 - 40 * 0.5 ** 0.5 / cos(q - pi / 4))


def section(q):
    w = angle(q) - angle(0)
    n, b = Vector(-sin(q), cos(q), 0), Vector(0, 0, 1)
    return Vector(0, 40, 0) - n * 40, n * cos(w) + b * sin(w), b * cos(w) - n * sin(w)


shape = swept(section, [(-4, -3), (4, -3), (4, 2), (-4, 2)], [], [(0, pi / 2)], False)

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
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces()),
                 "edges": len(shape.edges()), "vertices": len(shape.vertices())},
}))
