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


block, rod = Box(40, 20, 30, align=LOW), Cylinder(10, 80, align=MID)
plate, weight, label, shim = Box(100, 60, 10, align=LOW), Box(20, 20, 10, align=LOW), Box(30, 10, 1, align=LOW), Box(50, 50, 1, align=LOW)
upright = Location((0, 0, 0), (1, 0, 0), 90)
at = {"base": Location(), "blk": Pos(10, 5, 10) * turned(30), "cyl": Pos(80, 45, 25) * upright, "wt": Pos(60, 5, 10),
      "lbl": Pos(5, 50, 10), "shim": Pos(0, 0, -1), "pk": Pos(0, 70, 0) * turned(90), "pr": Pos(120, 0, 0)}
at.update({"pk.a": at["pk"], "pk.b": at["pk"] * Pos(60, 10, 0), "pk.c": at["pk"] * Pos(0, 30, 0),
           "pr.a": at["pr"], "pr.b": at["pr"] * Pos(0, 30, 0) * upright, "rods.i2.cyl": Pos(0, 30, 0) * at["cyl"]})
middle = Plane(origin=(50, 30, 10), z_dir=(1, 0, 0))
other = (at["blk"] * block).mirror(middle)


def mirrored():
    """The pose of the mirror copy: the corner of the reflected block and its edges."""
    o, *tips = (Vertex(*(at["blk"] * Pos(*q)).position).mirror(middle).center() for q in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)))
    return {"origin_mm": [*o], **{k: [*(t - o)] for k, t in zip("xyz", tips)}}


# the pack is one body of 0.5 kg about a stated centre, with the inertia of what is in it
m, _, inertia = together([body(at["pk.a"] * block, 2.7), body(at["pk.b"] * rod, 7.85)])
pack = (0.5, np.array([*(at["pk"] * Pos(10, 0, 5)).position]), inertia * 0.5 / m)
always = [body(at["base"] * plate, 7.85), body(at["blk"] * block, 2.7), body(other, 2.7),
          body(at["wt"] * weight, mass=2, com=(at["wt"] * Pos(10, 10, 2)).position), body(at["shim"] * shim, 1.14),
          body(at["pr.a"] * block, 2.7), body(at["pr.b"] * block, 2.7)]
rods = [body(at[k] * rod, 7.85) for k in ("cyl", "rods.i2.cyl")]
every = {**poses(at), "blk_r": mirrored()}
few = {k: v for k, v in every.items() if k not in ("cyl", "rods.i2.cyl") and k.split(".")[0] != "pk"}
print(json.dumps({"instances": every, "configs": {"std": {"instances": every}, "lite": {"instances": few}},
                  "mass_properties": {"std": mass_properties(always + rods + [pack]), "lite": mass_properties(always)}}))
