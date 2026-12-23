"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

sections = [[(-10.0, -15.0, 0.0), (10.0, -15.0, 0.0), (10.0, 15.0, 0.0), (-10.0, 15.0, 0.0)], [(-6.0, -15.0, 20.0), (6.0, -15.0, 20.0), (6.0, 15.0, 20.0), (-6.0, 15.0, 20.0)], [(-8.0, -15.0, 40.0), (8.0, -15.0, 40.0), (8.0, 15.0, 40.0), (-8.0, 15.0, 40.0)]]
faces = [Face(Wire.make_polygon(s)) for s in (sections[0], sections[-1])]
for a, b in zip(sections, sections[1:]):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        faces.append(Face.make_surface_from_curves(Edge.make_line(a[i], a[j]), Edge.make_line(b[i], b[j])))
shape = Solid(Shell(faces))
shape = shape if shape.volume > 0 else Solid(shape.wrapped.Reversed())
shape = shape.clean()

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
