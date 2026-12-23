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


def bevel(shape, radius, c, faces):
    """Chamfers c at the circular edges of this radius in the given plane faces' planes."""
    edges = [e for e in shape.edges() if e.geom_type == GeomType.CIRCLE and abs(e.radius - radius) < 1e-9
             and any(abs((e.arc_center - Vector(*p)).dot(Vector(*n))) < 1e-9 for p, n in faces)]
    return chamfer(edges, c)


r = 15
clevis = Box(70, 58, 40, align=(Align.MIN, Align.CENTER, Align.CENTER))
clevis -= Pos(30, 0, 0) * Box(45, 26, 200, align=(Align.MIN, Align.CENTER, Align.CENTER))
for corner, radius in (((30, 13), 4), ((70, 29), 3)):
    clevis = fillet([e for e in clevis.edges().filter_by(Axis.Z)
                     if (round(e.center().X), round(abs(e.center().Y))) == corner], radius)
clevis -= Pos(50, 0, 0) * Rot(90, 0, 0) * Cylinder(r, 200)
clevis -= Pos(14, 0, 0) * Rot(0, 90, 0) * Cylinder(11, 28)
clevis = bevel(clevis, r, 1.5, [((0, 29, 0), (0, 1, 0)), ((0, -29, 0), (0, 1, 0))])

pin = Cylinder(r, 100, align=MID)
pin -= Cylinder(4, 50, align=MID)
pin -= Pos(0, 0, 50) * (Cylinder(r + 1.5, 8) - Cylinder(r - 1.5, 8))
pin -= Pos(0, (r + 2) / 2, 50) * Rot(90, 0, 0) * Cylinder(3, r + 2)
pin = bevel(pin, r, 2, [((0, 0, 0), (0, 0, 1)), ((0, 0, 100), (0, 0, 1))])

eye = Rot(90, 0, 0) * Cylinder(25, 20) + Rot(0, 90, 0) * Cylinder(9, 50, align=MID)
eye -= Rot(90, 0, 0) * Cylinder(r, 100)
eye -= Pos(50 - 24, 0, 0) * Rot(0, 90, 0) * Cylinder(10.75 / 2, 24, align=MID)
eye = bevel(eye, r, 1.5, [((0, 10, 0), (0, 1, 0)), ((0, -10, 0), (0, 1, 0))])

seat = bore(clevis, r)
placed = {"clevis": Location()}
# fastened, turned 90 deg
placed["pin"] = onto(bore(pin, r), seat * turned(90))
# the eye's bore on the pin's, middle on middle; then turned about the bore until the shank is right
own, on_pin = bore(eye, r), placed["pin"] * bore(pin, r)
rod_clevis = axes(face(clevis, (-1, 0, 0)))[1][2]
rod_eye = axes(face(eye, (1, 0, 0), (50, 0, 0)))[1][2]


def direction(at, d):
    return (at * Pos(*d)).position - at.position


def about(d):
    x, y, _ = axes(seat)[1]
    return degrees(np.arctan2(d.dot(y), d.dot(x)))


now = about(direction(onto(own, on_pin), rod_eye)) - about(rod_clevis)
placed["eye"] = onto(own, on_pin * turned(150 - now))
solids = {"clevis": clevis, "pin": pin, "eye": eye}
print(json.dumps({**total([placed[k] * s for k, s in solids.items()]), "instances": poses(placed)}))
