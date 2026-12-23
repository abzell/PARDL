"""Independent build123d model of the same assembly (CI only; never part of the product)."""
import json
from math import degrees
import numpy as np
from build123d import *
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

LOW = (Align.MIN, Align.MIN, Align.MIN)
MID = (Align.CENTER, Align.CENTER, Align.MIN)


def frame(o, z, x=None):
    """The frame of a connector: x is Z cross z (X where z is along Z) unless given."""
    o, z = Vector(*o), Vector(*z).normalized()
    if x is None:
        x = Vector(0, 0, 1).cross(z)
        x = Vector(1, 0, 0) if x.length < 1e-9 else x
    return Plane(origin=o, x_dir=Vector(*x), z_dir=z).location


def face(shape, normal, near=(0, 0, 0)):
    """The frame of the plane face with this outward normal nearest to `near`: centroid and normal."""
    found = [f for f in shape.faces() if f.geom_type == GeomType.PLANE and f.normal_at(f.center()).dot(Vector(*normal)) > 1 - 1e-9]
    f = min(found, key=lambda f: (f.center(CenterOf.MASS) - Vector(*near)).length)
    return frame(f.center(CenterOf.MASS), f.normal_at(f.center()))


def bore(shape, radius):
    """The frame in the middle of the cylindrical faces of this radius, z along +X, +Y or +Z."""
    ends = []
    for f in shape.faces():
        if f.geom_type == GeomType.CYLINDER:
            c = BRepAdaptor_Surface(f.wrapped).Cylinder()
            if abs(c.Radius() - radius) < 1e-9:
                d, p = Vector(c.Axis().Direction()), Vector(c.Axis().Location())
                d = d if max((d.X, d.Y, d.Z), key=abs) > 0 else d * -1
                ends += [(v.center() - p).dot(d) for v in f.vertices()]
                o = p
    return frame(o + d * ((min(ends) + max(ends)) / 2), d)


def turned(deg):
    return Location((0, 0, 0), (0, 0, 1), deg)


def onto(own, target):
    """The placement of a part that brings its frame `own` onto `target`."""
    return target * own.inverse()


def axes(at):
    """Origin and unit axes of a placement."""
    o, *tips = ((at * Pos(*p)).position for p in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)))
    return o, [t - o for t in tips]


def pose(at):
    o, (x, y, z) = axes(at)
    return {"origin_mm": [*o], "x": [*x], "y": [*y], "z": [*z]}


def poses(placed):
    return {k: pose(at) for k, at in placed.items()}


def angle(a, b):
    """The angle of a's x axis from b's x axis, about b's z axis."""
    x, (bx, by, _) = axes(a)[1][0], axes(b)[1]
    return degrees(np.arctan2(x.dot(by), x.dot(bx)))


def volume(shape):
    # to a relative precision of 1e-12 (the default quadrature is only good to about 1e-6)
    v = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, v, 1e-12, False)
    return v


def total(solids):
    """All the solids together."""
    shape = Compound(children=list(solids))
    v, a = volume(shape), GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape.wrapped, a, 1e-12)
    box, c = shape.bounding_box(), v.CentreOfMass()
    return {"volume_mm3": v.Mass(), "area_mm2": a.Mass(), "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
            "bbox_min_mm": [*box.min], "bbox_max_mm": [*box.max], "topology": {"solids": len(shape.solids())}}


def body(shape, density=None, mass=None, com=None):
    """Mass, centre and inertia about the centre of a placed solid; density in g/cm^3."""
    v = volume(shape)
    m, c, t = v.Mass(), v.CentreOfMass(), v.MatrixOfInertia()
    j = np.array([[t.Value(i, k) for k in (1, 2, 3)] for i in (1, 2, 3)])
    real = mass if mass is not None else density * 1e-6 * m
    return real, np.array([*com] if com is not None else [c.X(), c.Y(), c.Z()]), j * real / m


def together(bodies):
    m = sum(b[0] for b in bodies)
    c = sum(b[0] * b[1] for b in bodies) / m
    d = [b[1] - c for b in bodies]
    return m, c, sum(b[2] + b[0] * (e @ e * np.eye(3) - np.outer(e, e)) for b, e in zip(bodies, d))


def mass_properties(bodies):
    m, c, i = together(bodies)
    return {"mass_kg": m, "center_of_mass_mm": c.tolist(), "inertia_kg_mm2": i.tolist(),
            "principal_moments_kg_mm2": np.linalg.eigvalsh(i).tolist()}


from OCP.IntAna2d import IntAna2d_AnaIntersection
from OCP.gp import gp_Ax2d, gp_Circ2d, gp_Dir2d, gp_Pnt2d

LENGTHS = {"frame": 100, "crank": 40, "coupler": 120, "rocker": 80}


def link(n):
    return Box(n, 10, 5, align=(Align.MIN, Align.CENTER, Align.MIN))


def end(n):
    """The pivot at the far end: the middle of the end face, in the plane of the bottom."""
    p = face(link(n), (1, 0, 0)).position
    return Pos(p.X, p.Y, 0)


def between(a, b):
    """A link from pivot a towards pivot b."""
    return Plane(origin=a, x_dir=b - a, z_dir=(0, 0, 1)).location


def circle(c, r):
    return gp_Circ2d(gp_Ax2d(gp_Pnt2d(c.X, c.Y), gp_Dir2d(1, 0)), r)


def solved(crank, near):
    """The linkage at a crank angle; of the two points where the circles about the crank's end and the
    rocker's pivot cross, the one nearest to `near`."""
    at = {"frame": Location(), "crank": turned(crank)}
    elbow, pivot = (at["crank"] * end(40)).position, end(100).position
    meet = IntAna2d_AnaIntersection(circle(elbow, LENGTHS["coupler"]), circle(pivot, LENGTHS["rocker"]))
    points = [meet.Point(i).Value() for i in range(1, meet.NbPoints() + 1)]
    top = min((Vector(p.X(), p.Y(), 0) for p in points), key=lambda p: (p - near).length)
    at["coupler"], at["rocker"] = between(elbow, top), between(pivot, top)
    return top, at, {"instances": poses(at), "joints": {
        "input": {"angle": angle(at["crank"], at["frame"])}, "elbow": {"angle": angle(at["coupler"], at["crank"])},
        "output": {"angle": angle(at["rocker"], at["frame"])}, "closure": {"angle": angle(at["coupler"], at["rocker"])}}}


start = Pos(42, 3, 0) * turned(60) * end(120)
top, at, base = solved(0, start.position)
steps, last = [], top
for k in range(13):
    last, _, r = solved(30 * k, last)
    steps.append({"value": 30 * k, **r})
print(json.dumps({**total([at[k] * link(n) for k, n in LENGTHS.items()]), **base,
                  "configs": {"start": base, "quarter": solved(90, start.position)[2]}, "sweep": {"results": steps}}))
