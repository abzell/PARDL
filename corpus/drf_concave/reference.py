"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

lo = [(-0.87488663525924, -0.87488663525924, 0), (40.87488663525924, -0.87488663525924, 0), (40.87488663525924, 12.87488663525924, 0), (12.87488663525924, 12.87488663525924, 0), (12.87488663525924, 30.87488663525924, 0), (-0.87488663525924, 30.87488663525924, 0)]
hi = [(0.87488663525924, 0.87488663525924, 20), (39.12511336474076, 0.87488663525924, 20), (39.12511336474076, 11.12511336474076, 20), (11.12511336474076, 11.12511336474076, 20), (11.12511336474076, 29.12511336474076, 20), (0.87488663525924, 29.12511336474076, 20)]
faces = [Face(Wire.make_polygon(p)) for p in (lo, hi, *[[lo[i], lo[(i + 1) % 6], hi[(i + 1) % 6], hi[i]]
         for i in range(6)])]
shape = Solid(Shell(faces))
look = {'w1': ('plane', [20.0, -0.012757110409, 9.85418556079], [0.0, -0.996194698092, 0.087155742748]), 'w2': ('plane', [40.042523701364, 6.0, 9.5139518693], [0.996194698092, 0.0, 0.087155742748]), 'w3': ('plane', [26.0, 12.0, 10.0], [0.0, 0.996194698092, 0.087155742748]), 'w4': ('plane', [12.0, 21.0, 10.0], [0.996194698092, 0.0, 0.087155742748]), 'w5': ('plane', [6.0, 30.042523701364, 9.5139518693], [0.0, 0.996194698092, 0.087155742748]), 'w6': ('plane', [-0.017009480546, 15.0, 9.80558074772], [-0.996194698092, 0.0, 0.087155742748])}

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
from OCP.BRepAdaptor import BRepAdaptor_Surface
flat, bores = [], []
for f in shape.faces():
    if f.geom_type == GeomType.PLANE:
        flat.append((f.center(CenterOf.MASS), f.normal_at(), f.area))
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
