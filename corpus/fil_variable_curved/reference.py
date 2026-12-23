"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.OCP.collections import Array1_gp_Pnt2d
from OCP.gp import gp_Pnt2d
from OCP.BRep import BRep_Tool
from OCP.TopExp import TopExp
def var_fillet(shape, edge, start, law, n=3201):
    # the kernel's spine starts at the edge's first vertex, its orientation in the shape ignored
    p = BRep_Tool.Pnt_s(TopExp.FirstVertex_s(edge.wrapped, False))
    flip = (p.X() - start[0]) ** 2 + (p.Y() - start[1]) ** 2 + (p.Z() - start[2]) ** 2 > 1e-12
    arr = Array1_gp_Pnt2d(1, n)
    for i in range(n):
        t = i / (n - 1)
        arr.SetValue(i + 1, gp_Pnt2d(t, law(1 - t if flip else t)))
    mk = BRepFilletAPI_MakeFillet(shape.wrapped)
    mk.Add(arr, edge.wrapped)
    mk.Build()
    return Solid(mk.Shape())
sec = make_face([Bezier((0, 0), (40, 0), (60, 20)), Line((60, 20), (30, 50)), Line((30, 50), (0, 50)), Line((0, 50), (0, 0))])
shape = extrude(sec, amount=20)
shape = shape if isinstance(shape, Solid) else shape.solids()[0]
edge = [e for e in shape.edges() if e.geom_type in (GeomType.BEZIER, GeomType.BSPLINE) and abs(e.center().Z - 20) < 1e-6][0]
import numpy as np
ts = np.linspace(0, 1, 20001)
speed = np.hypot(80 - 40 * ts, 40 * ts)
run = np.concatenate([[0], np.cumsum((speed[1:] + speed[:-1]) / 2)])
shape = var_fillet(shape, edge, (0, 0, 20), lambda t: float(2 + 4 * np.interp(t, ts, run / run[-1])), n=201)

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
_b = Bnd_Box()
BRepBndLib.AddOptimal_s(shape.wrapped, _b, False, False)
_p0, _p1 = _b.CornerMin(), _b.CornerMax()
c = _v.CentreOfMass()
print(json.dumps({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [_p0.X(), _p0.Y(), _p0.Z()], "bbox_max_mm": [_p1.X(), _p1.Y(), _p1.Z()],
    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},
}))
