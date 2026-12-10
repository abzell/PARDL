"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

block = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))
bore = Pos(30, 20, 12) * Rot(0, 90, 0) * Cylinder(6, 60)
pocket = Pos(30, 20, 21) * Box(20, 10, 18)
pocket2 = Pos(50, 20, 22) * Box(10, 10, 16) - Pos(0, 0, 2) * bore
bodies = {"main": block - bore - pocket - pocket2}

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps


def measure(s):
    # integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
    v, a = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(s.wrapped, v, 1e-12, False)
    BRepGProp.SurfaceProperties_s(s.wrapped, a, 1e-12)
    bb = s.bounding_box()
    c = v.CentreOfMass()
    return {
        "volume_mm3": v.Mass(), "area_mm2": a.Mass(),
        "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
        "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
        "topology": {"solids": len(s.solids())},
    }


# the part is its bodies side by side
shape = Compound(children=list(bodies.values())) if len(bodies) > 1 else next(iter(bodies.values()))
out = measure(shape)
out["bodies"] = {n: {k: v for k, v in measure(b).items() if k != "area_mm2"} for n, b in bodies.items()}
print(json.dumps(out))
