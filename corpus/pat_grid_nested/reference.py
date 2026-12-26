"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

shape = Pos(-80, 0, 0) * Box(160, 70, 8, align=(Align.MIN, Align.MIN, Align.MIN))
at = [(8.0, 10.0), (16.0, 10.0), (28.0, 10.0), (36.0, 10.0), (48.0, 10.0), (56.0, 10.0), (8.0, 22.0), (16.0, 22.0), (48.0, 22.0), (56.0, 22.0), (8.0, 40.0), (16.0, 40.0), (28.0, 40.0), (36.0, 40.0), (48.0, 40.0), (56.0, 40.0), (8.0, 52.0), (16.0, 52.0), (48.0, 52.0), (56.0, 52.0), (-8.0, 10.0), (-16.0, 10.0), (-28.0, 10.0), (-36.0, 10.0), (-48.0, 10.0), (-56.0, 10.0), (-8.0, 22.0), (-16.0, 22.0), (-48.0, 22.0), (-56.0, 22.0), (-8.0, 40.0), (-16.0, 40.0), (-28.0, 40.0), (-36.0, 40.0), (-48.0, 40.0), (-56.0, 40.0), (-8.0, 52.0), (-16.0, 52.0), (-48.0, 52.0), (-56.0, 52.0)]
for x, y in at:
    shape = shape - Pos(x, y, 8 / 2) * Cylinder(4 / 2, 8)
seats = ['seat.m1.i1.i1.i1.i1', 'seat.m1.i1.i1.i1.i2', 'seat.m1.i1.i1.i2.i1', 'seat.m1.i1.i1.i2.i2', 'seat.m1.i1.i1.i3.i1', 'seat.m1.i1.i1.i3.i2', 'seat.m1.i1.i2.i1.i1', 'seat.m1.i1.i2.i1.i2', 'seat.m1.i1.i2.i3.i1', 'seat.m1.i1.i2.i3.i2', 'seat.m1.i2.i1.i1.i1', 'seat.m1.i2.i1.i1.i2', 'seat.m1.i2.i1.i2.i1', 'seat.m1.i2.i1.i2.i2', 'seat.m1.i2.i1.i3.i1', 'seat.m1.i2.i1.i3.i2', 'seat.m1.i2.i2.i1.i1', 'seat.m1.i2.i2.i1.i2', 'seat.m1.i2.i2.i3.i1', 'seat.m1.i2.i2.i3.i2', 'seat.m2.i1.i1.i1.i1', 'seat.m2.i1.i1.i1.i2', 'seat.m2.i1.i1.i2.i1', 'seat.m2.i1.i1.i2.i2', 'seat.m2.i1.i1.i3.i1', 'seat.m2.i1.i1.i3.i2', 'seat.m2.i1.i2.i1.i1', 'seat.m2.i1.i2.i1.i2', 'seat.m2.i1.i2.i3.i1', 'seat.m2.i1.i2.i3.i2', 'seat.m2.i2.i1.i1.i1', 'seat.m2.i2.i1.i1.i2', 'seat.m2.i2.i1.i2.i1', 'seat.m2.i2.i1.i2.i2', 'seat.m2.i2.i1.i3.i1', 'seat.m2.i2.i1.i3.i2', 'seat.m2.i2.i2.i1.i1', 'seat.m2.i2.i2.i1.i2', 'seat.m2.i2.i2.i3.i1', 'seat.m2.i2.i2.i3.i2']

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
bb = shape.bounding_box()
c = _v.CentreOfMass()
out = ({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces()),
                 "edges": len(shape.edges()), "vertices": len(shape.vertices())},
})
bores = []
for f in shape.faces().filter_by(GeomType.CYLINDER):
    ax, b = f.axis_of_rotation, f.bounding_box()
    bores.append((ax.position.X, ax.position.Y, f.radius, b.min.Z, b.max.Z, abs(ax.direction.Z)))
out['published'] = {}
for i, (x, y) in enumerate(at):
    x0, y0, r, lo, hi, dz = min(bores, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
    out['published'][f'w{i + 1}'] = [{'type': 'cylinder', 'axis': [0.0, 0.0, dz],
                                      'axis_point_mm': [x0, y0, 0.0], 'radius_mm': r, 'span_mm': [lo, hi]}]
top = max(shape.faces().filter_by(GeomType.PLANE), key=lambda f: f.center().Z)
rims = [e.arc_center for w in top.inner_wires() for e in w.edges()]
z = top.normal_at()
x = (Vector(1, 0, 0) - z * z.X).normalized()
y = z.cross(x)
out['connectors'] = {}
for name, (x0, y0) in zip(seats, at):
    o = min(rims, key=lambda q: (q.X - x0) ** 2 + (q.Y - y0) ** 2)
    out['connectors'][name] = {'origin_mm': [*o], 'x': [*x], 'y': [*y], 'z': [*z]}
print(json.dumps(out))
