"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

import numpy as np
low = [(-10, -15), (10, -15), (10, 15), (-10, 15)]
faces, ups = [Face(Wire.make_polygon([(x, y, 0) for x, y in low]))], []
from OCP.GeomAPI import GeomAPI_PointsToBSpline
for i in range(4):
    a, b = low[i], low[(i + 1) % 4]
    f = np.linspace(0, 1, 61)
    t = -0.75 * pi + (i + f) * pi / 2
    up = Edge.make_spline([(6 * cos(x), 6 * sin(x), 20) for x in t], parameters=[float(x) for x in f],
                          tangents=[(-3 * pi * sin(x), 3 * pi * cos(x), 0) for x in (t[0], t[-1])], scale=False)
    ups.append(up)
    faces.append(Face.make_surface_from_curves(Edge.make_line((*a, 0), (*b, 0)), up))
faces.append(Face(Wire(ups)))
shape = Solid(Shell(faces))
shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())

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
