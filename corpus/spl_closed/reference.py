"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

def bezier_spans(poles):
    """One B-spline edge of degree 3 from the poles of its cubic Bezier spans, end to end."""
    n = (len(poles) - 1) // 3
    knots = [0.0] * 4 + [float(i) for i in range(1, n) for _ in range(3)] + [float(n)] * 4
    return Edge.make_bspline([Vector(x, y, 0) for x, y in poles], knots, 3)


outer = bezier_spans([(0.0, 0.0), (8.543686992735823, -16.739414201560155), (42.70927052267763, -19.514176857586826), (60.0, -5.0), (70.45363301654635, 3.774984225243852), (74.73921593110077, 18.86937392787747), (70.0, 30.0), (63.20355493459537, 45.96227936066429), (37.84667450737156, 53.77266748122088), (20.0, 45.0), (3.1643487374602337, 36.72430862147158), (-6.987908266128442, 13.69121913860907), (0.0, 0.0)])
inner = bezier_spans([(24.166666666666664, 12.499999999999998), (28.333333333333332, 9.999999999999998), (36.66666666666667, 9.999999999999998), (40.833333333333336, 12.499999999999998), (45.0, 14.999999999999998), (45.0, 20.0), (40.833333333333336, 22.5), (36.66666666666667, 25.0), (28.333333333333332, 24.999999999999996), (24.166666666666664, 22.499999999999996), (19.999999999999996, 19.999999999999996), (19.999999999999996, 14.999999999999998), (24.166666666666664, 12.499999999999998)])
base = Face(Wire([outer]), [Wire([inner])])
shape = extrude(base, 8)


from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.gp import gp_Pnt, gp_Vec


def _r(*v):
    return tuple(round(x, 6) for x in v)


def _surface_key(face, index):
    """Faces on one surface get the same key: type and rounded parameters."""
    s = BRepAdaptor_Surface(face.wrapped)
    t = s.GetType()
    if t == 0:  # plane: unit normal and distance, sign normalised
        p = s.Plane(); n = p.Axis().Direction(); o = p.Location()
        k = 1 if _r(n.X(), n.Y(), n.Z()) > (0, 0, 0) else -1
        return ("plane",) + _r(k * n.X(), k * n.Y(), k * n.Z(), k * (n.X() * o.X() + n.Y() * o.Y() + n.Z() * o.Z()))
    if t == 3:  # sphere: centre and radius
        g = s.Sphere(); c = g.Location()
        return ("sphere",) + _r(c.X(), c.Y(), c.Z(), g.Radius())
    if t in (1, 2, 4):  # cylinder, cone, torus: axis direction, a point of the axis, radii
        g = {1: s.Cylinder, 2: s.Cone, 4: s.Torus}[t]()
        d = g.Position().Axis().Direction(); c = g.Location()
        radii = {1: lambda: (g.Radius(),), 2: lambda: (g.RefRadius(), abs(g.SemiAngle())),
                 4: lambda: (g.MajorRadius(), g.MinorRadius())}[t]()
        return (t,) + _r(abs(d.X()), abs(d.Y()), abs(d.Z()), *radii, c.X(), c.Y(), c.Z())
    return ("other", index)


def _curve_key(edge, pair):
    c = BRepAdaptor_Curve(edge.wrapped)
    t = c.GetType()
    if t == 1:  # circle: centre, axis, radius
        g = c.Circle(); o = g.Location(); d = g.Axis().Direction()
        return (1, pair) + _r(o.X(), o.Y(), o.Z(), abs(d.X()), abs(d.Y()), abs(d.Z()), g.Radius())
    if t == 0:  # line: direction
        d = c.Line().Direction()
        return (0, pair) + _r(abs(d.X()), abs(d.Y()), abs(d.Z()))
    return None


def _goes_on(a, b, v):
    """Whether two edges that share the point v go on into one another there without a corner."""
    ways = []
    for e in (a, b):
        c = BRepAdaptor_Curve(e.wrapped)
        found = []
        for t, sign in ((c.FirstParameter(), 1.0), (c.LastParameter(), -1.0)):
            p, d = gp_Pnt(), gp_Vec()
            c.D1(t, p, d)
            found.append((p.Distance(gp_Pnt(*v)), sign, d))
        _, sign, d = min(found, key=lambda x: x[0])
        if d.Magnitude() < 1e-12:
            return False
        ways.append(d.Multiplied(sign))
    return ways[0].Angle(ways[1].Reversed()) <= 0.01


def topology(shape):
    """Counts by corpus/README.md § Topology: faces are connected pieces of one surface; edges are
    maximal curves between two different pieces (seam and degenerate edges are not counted), of pieces that lie
    on one line or circle or go on without a corner where no other edge ends (spec/naming.md § Edges);
    vertices are the end points of counted edges that are not closed curves."""
    faces = shape.faces()
    keys = [_surface_key(f, i) for i, f in enumerate(faces)]
    parent = list(range(len(faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    boundary = []
    for e in shape.edges():
        if BRep_Tool.Degenerated_s(e.wrapped):
            continue
        adj = sorted({i for i, f in enumerate(faces) if any(e.is_same(fe) for fe in f.edges())})
        if len(adj) < 2:
            continue  # a seam: the same face on both sides
        a, b = adj[0], adj[1]
        if keys[a] == keys[b]:
            parent[find(a)] = find(b)  # two pieces of one surface are one face
        else:
            boundary.append((e, a, b))
    n_faces = len({find(i) for i in range(len(faces))})
    boundary = [(e, tuple(sorted((find(a), find(b))))) for e, a, b in boundary]
    boundary = [(e, p) for e, p in boundary if p[0] != p[1]]

    ends = [sorted({_r(v.X, v.Y, v.Z) for v in e.vertices()}) for e, _ in boundary]
    at = {}
    for k, pts in enumerate(ends):
        for v in pts:
            at.setdefault(v, []).append(k)
    group = list(range(len(boundary)))

    def gfind(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    gone = set()  # vertices inside a maximal curve (two pieces of one curve meet there)
    for v, ks in at.items():
        if len(ks) == 2:
            ka, kb = (_curve_key(*boundary[k]) for k in ks)
            (ea, pa), (eb, pb) = (boundary[k] for k in ks)
            if (ka is not None and ka == kb) or (pa == pb and all(len(ends[k]) == 2 for k in ks) and _goes_on(ea, eb, v)):
                group[gfind(ks[0])] = gfind(ks[1])
                gone.add(v)
    chains = {}
    for k in range(len(boundary)):
        chains.setdefault(gfind(k), []).append(k)
    verts = set()
    for ks in chains.values():
        pts = {v for k in ks for v in ends[k]} - gone
        closed = not pts or (len(ks) == 1 and len(ends[ks[0]]) == 1)
        if not closed:  # a closed curve has no end points
            verts |= pts
    return {"solids": len(shape.solids()), "faces": n_faces, "edges": len(chains), "vertices": len(verts)}
shape = shape.clean()
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_C3
from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideContinuity
# OCCT integrates a face swept from a B-spline of several spans wrongly (by about 4e-5); split at the
# knots into polynomial patches, it is right
_d = ShapeUpgrade_ShapeDivideContinuity(shape.wrapped)
_d.SetBoundaryCriterion(GeomAbs_C3)
_d.SetPCurveCriterion(GeomAbs_C3)
_d.SetSurfaceCriterion(GeomAbs_C3)
_d.Perform()
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(_d.Result(), _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(_d.Result(), _a, 1e-12)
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
    "topology": {k: v for k, v in topology(shape).items() if k in ("solids", "faces")},
}))
