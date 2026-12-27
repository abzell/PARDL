"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *


from OCP.BRepAdaptor import BRepAdaptor_Surface


def _unit(v):
    n = (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _orient(d):
    """An axis of revolution has no sign: make its first non-zero component positive."""
    for c in d:
        if abs(c) > 1e-9:
            return d if c > 0 else [-v for v in d]
    return d


def _frame(o, z, x=None, flip=False, rotate=0.0, offset=(0, 0, 0)):
    z = _unit(z)
    if x is None:
        x = _cross([0, 0, 1], z)
        x = [1.0, 0.0, 0.0] if _dot(x, x) < 1e-18 else _unit(x)
    else:
        x = _unit([a - _dot(x, z) * b for a, b in zip(x, z)])
    y = _cross(z, x)
    if flip:
        y, z = [-c for c in y], [-c for c in z]
    if rotate:
        c, s = cos(radians(rotate)), sin(radians(rotate))
        x, y = [c * a + s * b for a, b in zip(x, y)], [-s * a + c * b for a, b in zip(x, y)]
    o = [o[i] + offset[0] * x[i] + offset[1] * y[i] + offset[2] * z[i] for i in range(3)]
    return {"origin_mm": o, "x": x, "y": y, "z": z}


def planar_face(shape, normal, near):
    """The planar face with this outward normal whose centroid is nearest to `near`."""
    best = None
    for f in shape.faces():
        if f.geom_type != GeomType.PLANE:
            continue
        n = f.normal_at(f.center())
        if _dot([n.X, n.Y, n.Z], normal) < 1 - 1e-9:
            continue
        c = f.center(CenterOf.MASS)
        d = (c - Vector(*near)).length
        if best is None or d < best[0]:
            best = (d, f)
    return best[1]


def face_frame(face):
    """Centroid and outward normal of a planar face."""
    c = face.center(CenterOf.MASS)
    n = face.normal_at(c)
    return [c.X, c.Y, c.Z], [n.X, n.Y, n.Z]


def circle_centre(shape, radius, near):
    """Centre of the circular edge of this radius nearest to `near`."""
    best = None
    for e in shape.edges():
        if e.geom_type != GeomType.CIRCLE or abs(e.radius - radius) > 1e-9:
            continue
        c = e.arc_center
        d = (c - Vector(*near)).length
        if best is None or d < best[0]:
            best = (d, c)
    return [best[1].X, best[1].Y, best[1].Z]


def cylinder_axis(shape, radius, near, at="start"):
    """Oriented axis of the cylindrical face of this radius nearest to `near`, and the point on it at
    the face's start, middle or end along that axis."""
    best = None
    for f in shape.faces():
        if f.geom_type != GeomType.CYLINDER:
            continue
        cyl = BRepAdaptor_Surface(f.wrapped).Cylinder()
        if abs(cyl.Radius() - radius) > 1e-9:
            continue
        d = (f.center(CenterOf.MASS) - Vector(*near)).length
        if best is None or d < best[0]:
            best = (d, f, cyl)
    _, f, cyl = best
    ax = cyl.Axis()
    p = [ax.Location().X(), ax.Location().Y(), ax.Location().Z()]
    z = _orient([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
    ts = [_dot([v.X - p[0], v.Y - p[1], v.Z - p[2]], z) for v in f.vertices()]
    t = {"start": min(ts), "end": max(ts), "middle": (min(ts) + max(ts)) / 2}[at]
    return [p[i] + t * z[i] for i in range(3)], z


def cylinder_axis_all(shape, radius, axis_point, axis_dir, at="start"):
    """Like cylinder_axis, over every cylindrical face of this radius on the given axis (the pieces of a
    split face)."""
    z = _orient(_unit(axis_dir))
    ts = []
    for f in shape.faces():
        if f.geom_type != GeomType.CYLINDER:
            continue
        cyl = BRepAdaptor_Surface(f.wrapped).Cylinder()
        if abs(cyl.Radius() - radius) > 1e-9:
            continue
        ax = cyl.Axis()
        q = [ax.Location().X() - axis_point[0], ax.Location().Y() - axis_point[1], ax.Location().Z() - axis_point[2]]
        d = [ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()]
        if abs(abs(_dot(d, z)) - 1) > 1e-9 or _dot(_cross(q, z), _cross(q, z)) > 1e-12:
            continue
        ts += [_dot([v.X - axis_point[0], v.Y - axis_point[1], v.Z - axis_point[2]], z) for v in f.vertices()]
    t = {"start": min(ts), "end": max(ts), "middle": (min(ts) + max(ts)) / 2}[at]
    return [axis_point[i] + t * z[i] for i in range(3)], z


from math import degrees
from OCP.BRepAdaptor import BRepAdaptor_Curve


def _axis_near_origin(p, z):
    return [p[i] - _dot(p, z) * z[i] for i in range(3)]


def pub_plane(face):
    c = face.center(CenterOf.MASS)
    n = face.normal_at(c)
    return {"type": "plane", "normal": [n.X, n.Y, n.Z], "point_mm": [c.X, c.Y, c.Z], "area_mm2": face.area}


def pub_face(f):
    s = BRepAdaptor_Surface(f.wrapped)
    t = f.geom_type
    if t == GeomType.PLANE:
        return pub_plane(f)
    if t == GeomType.CYLINDER:
        ax = s.Cylinder().Axis()
        z = _orient([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        p = _axis_near_origin([ax.Location().X(), ax.Location().Y(), ax.Location().Z()], z)
        ts = [_dot([v.X - p[0], v.Y - p[1], v.Z - p[2]], z) for v in f.vertices()]
        return {"type": "cylinder", "axis": z, "axis_point_mm": p, "radius_mm": s.Cylinder().Radius(),
                "span_mm": [min(ts), max(ts)]}
    if t == GeomType.CONE:
        cone = s.Cone()
        ax = cone.Axis()
        z = _orient([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        a = cone.Apex()
        apex = [a.X(), a.Y(), a.Z()]
        ts = [_dot([v.X - apex[0], v.Y - apex[1], v.Z - apex[2]], z) for v in f.vertices()]
        return {"type": "cone", "axis": z, "apex_mm": apex, "half_angle_deg": degrees(abs(cone.SemiAngle())),
                "span_mm": [min(ts), max(ts)]}
    if t == GeomType.SPHERE:
        sp = s.Sphere()
        c = sp.Location()
        return {"type": "sphere", "centre_mm": [c.X(), c.Y(), c.Z()], "radius_mm": sp.Radius()}
    if t == GeomType.TORUS:
        to = s.Torus()
        ax = to.Axis()
        c = ax.Location()
        z = _orient([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        return {"type": "torus", "centre_mm": [c.X(), c.Y(), c.Z()], "axis": z,
                "major_radius_mm": to.MajorRadius(), "minor_radius_mm": to.MinorRadius()}
    return {"type": "bspline", "area_mm2": f.area}


def pub_edge(e):
    t = e.geom_type
    a, b = e.start_point(), e.end_point()
    if t == GeomType.LINE:
        return {"type": "line", "ends_mm": [[a.X, a.Y, a.Z], [b.X, b.Y, b.Z]]}
    if t == GeomType.CIRCLE:
        ci = BRepAdaptor_Curve(e.wrapped).Circle()
        ax = ci.Axis()
        c = ax.Location()
        out = {"type": "circle", "centre_mm": [c.X(), c.Y(), c.Z()],
               "axis": _orient([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()]),
               "radius_mm": ci.Radius()}
        if (a - b).length > 1e-9:
            out["ends_mm"] = [[a.X, a.Y, a.Z], [b.X, b.Y, b.Z]]
        return out
    return {"type": "bspline" if t != GeomType.ELLIPSE else "ellipse", "length_mm": e.length}


def nearest(items, near):
    return min(items, key=lambda x: (x.center(CenterOf.MASS) - Vector(*near)).length)

shape = Cylinder(20, 50, align=(Align.CENTER, Align.CENTER, Align.MIN))
shape = shape - Pos(0, 0, 20) * Rot(0, 90, 0) * Cylinder(8, 60)
shape = shape - Pos(0, 0, 48) * Rot(0, 90, 0) * Cylinder(8, 60)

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


def vertex_at(p):
    """The vertex at p: the end of an edge there."""
    v = min(shape.vertices(), key=lambda v: (Vector(v.X, v.Y, v.Z) - Vector(*p)).length)
    assert (Vector(v.X, v.Y, v.Z) - Vector(*p)).length < 1e-5, (p, v)
    return [v.X, v.Y, v.Z]


def length_at(test):
    """The length of the edges that are no lines or circles and whose points all pass a test."""
    return sum(e.length for e in shape.edges() if e.geom_type not in (GeomType.LINE, GeomType.CIRCLE)
               and all(test(e.position_at(t / 8)) for t in range(9)))


from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
# integrate to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
_v, _a = GProp_GProps(), GProp_GProps()
BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)
BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)
bb = shape.bounding_box()
c = _v.CentreOfMass()
connectors = {}
published = {}
for key, p, z in [('left_a', (-18.439088914585774, -7.745966692414834, 50.0), (-1.0, 0.0, 0.0)), ('left_b', (-18.439088914585774, 7.745966692414834, 50.0), (-1.0, 0.0, 0.0)), ('right_a', (18.439088914585774, -7.745966692414834, 50.0), (1.0, 0.0, 0.0)), ('right_b', (18.439088914585774, 7.745966692414834, 50.0), (1.0, 0.0, 0.0)), ('by_query', (18.439088914585774, 7.745966692414834, 50.0), (0.0, 0.0, 1.0))]:
    connectors[key] = _frame(vertex_at(p), z)
for key, test in (('mouth', lambda p: p.X > 0 and p.Z < 30), ('groove', lambda p: p.X < 0 and p.Z > 30)):
    published[key] = [{'type': 'bspline', 'length_mm': length_at(test)}]
print(json.dumps({
    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),
    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
    "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z], "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z],
    "topology": {**topology(shape)},
    "connectors": connectors,
    "published": published,
}))
