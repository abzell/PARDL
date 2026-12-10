"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

block = Box(60, 40, 10, align=(Align.MIN, Align.MIN, Align.MIN))
post = Pos(30, 20, 15) * Cylinder(5, 30)
cutter = Pos(60, 40, 5) * Box(20, 20, 10)
main = (block + post) - cutter
above = main & Pos(60, 20, 20) * Box(60, 80, 80)
below = main & Pos(0, 20, 20) * Box(60, 80, 80)
bodies = {"halves.above": above, "halves.below": below, "post": post}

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


# the part is its bodies side by side (no boolean between them: overlaps count once per body)
shape = Compound(children=list(bodies.values()))
out = measure(shape)
out["bodies"] = {n: {k: v for k, v in measure(b).items() if k != "area_mm2"} for n, b in bodies.items()}
print(json.dumps(out))
