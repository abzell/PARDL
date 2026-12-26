"""The build123d reference models of the assembly cases (issue #54), by case.

`gen_assemblies.bundle` writes them as `reference.py`; `compare_reference.py` checks each against its
`expected.json`. A model builds the parts, measures the connectors' frames on their faces, places each
instance by bringing a measured frame onto the one it is mated to, and reports what it then measures on
the placed solids. It shares no code and no placement formula with the generators.
"""

HEAD = '''"""Independent build123d model of the same assembly (CI only; never part of the product)."""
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


'''

BLOCK = '''def block():
    return Box(40, 40, 20, align=MID)


'''

MODELS = {}

MODELS["asm_pin_clevis"] = '''def bevel(shape, radius, c, faces):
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
'''

MODELS["asm_plate_stack"] = '''slab = Box(40, 30, 10, align=MID)
knob = Cylinder(4, 30, align=MID)
top, bottom = face(slab, (0, 0, 1)), face(slab, (0, 0, -1))
east, north = face(slab, (1, 0, 0)), face(slab, (0, 1, 0))
flip = Location((0, 0, 0), (1, 0, 0), 180)

# each slab's bottom on the top of the one below, at first turned as that one is
placed = {"base": Location()}
mid = onto(bottom * flip, top)
o, (_, _, e) = axes(east)
out = (mid * east).position - o
back = (mid * north).position - axes(north)[0]
# the east faces 4 mm apart, the north ones -5 mm
mid = Pos(*(e * (4 - out.dot(e)))) * mid
n = axes(north)[1][2]
mid = Pos(*(n * (-5 - back.dot(n)))) * mid
placed["mid"] = mid


def stacked(below, deg):
    """On `below`, the parts' Z axes on each other, turned about it."""
    lifted = onto(bottom * flip, below * top)
    axis = below.position
    shift = Vector(axis.X - lifted.position.X, axis.Y - lifted.position.Y, 0)
    return Pos(*shift) * lifted * turned(deg - angle(lifted, below))


placed["top"] = stacked(placed["mid"], 30)
placed["cap"] = stacked(placed["top"], -90)
placed["cap.plate"] = placed["cap"]
placed["cap.knob"] = onto(Location(), placed["cap"] * top)
solids = {"base": slab, "mid": slab, "top": slab, "cap.plate": slab, "cap.knob": knob}
print(json.dumps({**total([placed[k] * s for k, s in solids.items()]), "instances": poses(placed)}))
'''

MODELS["asm_cylinder_basic"] = '''barrel = Cylinder(20, 200, align=MID)
rod = Cylinder(8, 250, align=MID)
eye = Box(30, 20, 40, align=MID)
foot, tip = frame(face(rod, (0, 0, -1)).position, (0, 0, 1)), face(rod, (0, 0, 1))
thread = frame(face(eye, (0, 0, -1)).position, (0, 0, 1))
bottom = frame(face(barrel, (0, 0, -1)).position, (0, 0, 1))


def solved(extension, turn):
    at = {"barrel": Location()}
    at["rod"] = onto(foot, bottom * Pos(0, 0, extension))
    at["eye"] = onto(thread, at["rod"] * tip * turned(turn))
    slide = (at["rod"] * foot).position - bottom.position
    return at, {"instances": poses(at), "joints": {
        "rod_in": {"distance": slide.dot(axes(bottom)[1][2])},
        "eye_rot": {"angle": angle(at["eye"] * thread, at["rod"] * tip)}}}


configs = {"retracted": (0, 90), "extended": (300, 90), "side": (120, 0), "long": (120, 90)}
at, base = solved(*configs["retracted"])
print(json.dumps({
    **total([at["barrel"] * barrel, at["rod"] * rod, at["eye"] * eye]), **base,
    "configs": {k: solved(*v)[1] for k, v in configs.items()},
    "sweep": {"results": [{"value": v, **solved(v, 90)[1]} for v in (0, 75, 150, 225, 300)]}}))
'''

MODELS["asm_four_bar"] = '''from OCP.IntAna2d import IntAna2d_AnaIntersection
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
'''

MODELS["asm_clash"] = BLOCK + '''post, pin = Cylinder(10, 50, align=MID), Cylinder(5, 50, align=MID)
track_pin, track_post = frame((0, 0, 0), (1, 0, 0)), frame((0, 40, 0), (1, 0, 0))
at = {"a": Location(), "b": Pos(30, 10, 0), "c": Pos(0, -40, 0), "post": Pos(300, 0, 0)}


def pin_at(pos):
    return onto(track_pin, at["post"] * track_post * Pos(0, 0, pos))


def apart(pos):
    return (pin_at(pos) * pin).distance_to(at["post"] * post)


at["pin"] = pin_at(25)
blocks = {k: at[k] * block() for k in "abc"}
pairs = []
for i, j in ("ab", "ac", "bc"):
    common = blocks[i] & blocks[j]
    v = sum(s.volume for s in common.solids()) if common else 0
    if v > 1e-6:
        pairs.append({"between": [i, j], "volume_mm3": v, "step": None})
travel = [apart(-95 + 20 * k) for k in range(9)]
near = min(range(9), key=lambda k: travel[k])
shapes = {**blocks, "post": at["post"] * post, "pin": at["pin"] * pin}
print(json.dumps({
    "instances": poses(at), "volumes_mm3": {k: volume(s).Mass() for k, s in shapes.items()},
    "checks": {"default": [
        {"name": "blocks", "ok": not pairs, "pairs": pairs},
        {"name": "spare", "ok": not [p for p in pairs if p["between"] != ["a", "b"]], "pairs": [p for p in pairs if p["between"] != ["a", "b"]]},
        {"name": "gap", "ok": apart(25) >= 10, "distance_mm": apart(25)},
        {"name": "travel", "ok": travel[near] >= 30, "distance_mm": travel[near], "step": near}]}}))
'''

MODELS["asm_cut_relief"] = BLOCK + '''at = {"a": Location(), "b": Pos(50, 0, 0)}


def cut(depth):
    """The relief, sketched on a's top, in both blocks; four vents through b, about the axis of its top."""
    top_a, top_b = at["a"] * face(block(), (0, 0, 1)), at["b"] * face(block(), (0, 0, 1))
    relief = top_a * Pos(-10, -18, -depth) * Box(70, 6, depth, align=LOW)
    b = at["b"] * block() - relief
    for k in range(4):
        b -= top_b * turned(90 * k) * Pos(0, 8, 0) * Cylinder(2, 100)
    return {"a": volume(at["a"] * block() - relief).Mass(), "b": volume(b).Mass()}


print(json.dumps({"instances": poses(at), "volumes_mm3": cut(5), "volumes_configs": {"deep": cut(8)}}))
'''

MODELS["asm_feature_nested"] = BLOCK + '''a = block()
for x in (-12, 0, 12):
    for y in (-10, 10):
        a -= face(block(), (0, 0, 1)) * Pos(x, y, 0) * Cylinder(2, 100)
print(json.dumps({"instances": poses({"a": Location()}), "volumes_mm3": {"a": volume(a).Mass()}}))
'''

MODELS["asm_feature_grid"] = BLOCK + '''a = block()
for x in (-12, -4, 4):
    for y in (-12, 0, 12):
        if (x, y) != (-4, 0):
            a -= face(block(), (0, 0, 1)) * Pos(x, y, 0) * Cylinder(2, 100)
print(json.dumps({"instances": poses({"a": Location()}), "volumes_mm3": {"a": volume(a).Mass()}}))
'''

MODELS["asm_warn_feature_miss"] = BLOCK + '''at = {"a": Location(), "b": Pos(100, 0, 0)}
hole = at["a"] * face(block(), (0, 0, 1)) * Cylinder(5, 100)
print(json.dumps({"instances": poses(at), "volumes_mm3": {k: volume(p * block() - hole).Mass() for k, p in at.items()}}))
'''

MODELS["asm_match_drill"] = '''plate = Box(100, 60, 10, align=MID)
upper = face(plate, (0, 0, 1))
under = frame(face(plate, (0, 0, -1)).position, (0, 0, 1))
at = {"base": Location(), "top": onto(under, upper), "spare": Pos(0, 100, 0)}
on = at["top"] * upper
tools = [on * Pos(x, 0, 0) * Cylinder(4, 15, align=(Align.CENTER, Align.CENTER, Align.MAX)) for x in (-30, 30)]
tools += [on * Pos(0, y, 0) * Cylinder(3, 100) for y in (-15, 15)]
solids = {k: p * plate for k, p in at.items()}
for k in ("base", "top"):
    for t in tools:
        solids[k] -= t
print(json.dumps({"instances": poses(at), "volumes_mm3": {k: volume(s).Mass() for k, s in solids.items()}}))
'''

MODELS["asm_hose_route"] = '''port_block, clip = Box(40, 40, 40, align=MID), Box(10, 10, 10, align=MID)
port = face(port_block, (0, 0, 1))
at = {"pump": Location(), "cyl": Pos(200, 0, 0), "clip": Pos(100, 60, 90)}


def hose(r):
    """Out of both ports by twice the bend radius, over the clip's eye and the point between."""
    points = [at["pump"] * port, at["pump"] * port * Pos(0, 0, 2 * r), at["clip"] * Pos(0, 0, 30), Pos(150, 30, 110),
              at["cyl"] * port * Pos(0, 0, 2 * r), at["cyl"] * port]
    points = [p.position for p in points]
    line = FilletPolyline(*points, radius=r)
    ring = Plane(at["pump"] * port) * (Circle(6) - Circle(4.5))
    tube = volume(sweep(ring, path=line)).Mass()
    return ([{"name": "p_hose", "length_mm": line.length, "points_mm": [[*p] for p in points]}],
            {**{k: volume(clip if k == "clip" else port_block).Mass() for k in at}, "p_hose": tube})


(route, volumes), (tight, tight_volumes) = hose(20), hose(15)
print(json.dumps({"instances": poses({**at, "p_hose": Location()}), "volumes_mm3": volumes, "volumes_configs": {"tight": tight_volumes},
                  "routes": {"standard": route, "tight": tight}}))
'''

MODELS["asm_weld_tube"] = '''mount = Box(120, 120, 12, align=MID)
tube = Cylinder(30, 80, align=MID) - Cylinder(25, 80, align=MID)
at = {"mount": Location(), "tube": Pos(0, 0, 12)}
leg = 4 * 2 ** 0.5  # of a fillet weld with a throat of 4
# where the tube stands on the plate: the circles outside and inside
foot = [f for f in (at["tube"] * tube).faces() if abs(f.center().Z - 12) < 1e-9][0]
path = sum(e.length for e in foot.edges())
bead = 0
for e in foot.edges():
    side = 1 if e.radius > 27 else -1
    corner = Polyline((e.radius, 0, 12), (e.radius + side * leg, 0, 12), (e.radius, 0, 12 + leg), close=True)
    bead += volume(revolve(make_face(corner), Axis.Z, 360)).Mass()
print(json.dumps({"instances": poses({**at, "w": Location()}), "volumes_mm3": {"mount": volume(mount).Mass(), "tube": volume(tube).Mass(), "w": bead},
                  "welds": [{"name": "w", "size_mm": leg, "path_mm": path, "length_mm": path, "bead_volume_mm3": bead}]}))
'''

MODELS["asm_welded_bracket"] = '''base, gusset, clip = Box(200, 100, 10, align=MID), Box(80, 8, 60, align=MID), Box(20, 20, 10, align=MID)
at = {"base": Location(), "g1": Pos(0, 30, 10), "g2": Pos(0, -30, 10), "clip": Pos(300, 0, 0)}


def foot(k):
    """The edges of the face on which a gusset stands on the base."""
    f = [f for f in (at[k] * gusset).faces() if abs(f.center().Z - 10) < 1e-9][0]
    return f, f.edges()


f, edges = foot("g1")
bead = 0
for e in edges:
    # a right triangle with legs of 6 mm along each edge, on the base and up the gusset
    a, along = e @ 0, (e % 0.5)
    out = along.cross(Vector(0, 0, 1))
    out = out if out.dot(e.center() - f.center()) > 0 else out * -1
    section = make_face(Polyline(a, a + out * 6, a + Vector(0, 0, 6), close=True))
    bead += volume(Solid.extrude(section.face(), along * e.length)).Mass()
path1, path2 = (sum(e.length for e in foot(k)[1]) for k in ("g1", "g2"))
solids = {"base": base, "g1": gusset, "g2": gusset, "clip": clip}
print(json.dumps({"instances": poses({**at, "w1": Location()}), "volumes_mm3": {**{k: volume(s).Mass() for k, s in solids.items()}, "w1": bead},
                  "welds": [{"name": "w1", "path_mm": path1, "length_mm": path1, "bead_volume_mm3": bead},
                            {"name": "w2", "path_mm": path2, "size_mm": 4 * 2 ** 0.5}]}))
'''

MODELS["asm_mass_slider"] = '''rail, carriage = Box(300, 40, 20, align=LOW), Box(60, 40, 30, align=LOW)
track, shoe = frame((0, 20, 20), (1, 0, 0)), frame((0, 20, 0), (1, 0, 0))


def solved(pos):
    at = {"rail": Location(), "carriage": onto(shoe, track * Pos(0, 0, pos))}
    return {"instances": poses(at), "joints": {"slide": {"distance": (at["carriage"] * shoe).position.X - track.position.X}},
            "mass_properties": mass_properties([body(rail, 7.85), body(at["carriage"] * carriage, 2.7)])}


configs = {"home": solved(0), "out": solved(240)}
print(json.dumps({**{k: v for k, v in configs["home"].items() if k != "mass_properties"},
                  "configs": {c: {k: v for k, v in r.items() if k != "mass_properties"} for c, r in configs.items()},
                  "mass_properties": {c: r["mass_properties"] for c, r in configs.items()},
                  "sweep": {"results": [{"value": v, **solved(v)} for v in (0, 60, 120, 180, 240)]}}))
'''

MODELS["asm_mass_blocks"] = '''block, rod = Box(40, 20, 30, align=LOW), Cylinder(10, 80, align=MID)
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
'''

SKELETON = '''layout = Pos(100, 50, 0) * turned(30)
SPAN = {"narrow": 800, "wide": 1200}


def built(config, rail_b):
    span = SPAN[config]
    rails = {"rail_a": span, "rail_b": SPAN[rail_b]}
    solids = {k: Rot(0, 90, 0) * Box(30, 40, n, align=MID) for k, n in rails.items()}
    # the crossbar is swept along the spine, from one side of the layout to the other
    spine = Line((span / 2, -150, 0), (span / 2, 150, 0))
    solids["crossbar"] = sweep(Plane(origin=spine @ 0, z_dir=spine % 0) * Circle(10), path=spine)
    seat = frame((0, 0, 0), (0, 0, 1))
    at = {"layout": layout, "rail_a": onto(seat, layout * Pos(0, 150, 0)), "rail_b": onto(seat, layout * Pos(0, -150, 0)),
          "crossbar": layout}
    end = face(solids["rail_a"], (1, 0, 0), (span, 0, 0))
    centre = Plane(origin=volume(solids["crossbar"]).CentreOfMass(), x_dir=(0, 1, 0), z_dir=(0, 0, 1)).location
    return {"instances": poses(at), "volumes_mm3": {k: volume(s).Mass() for k, s in solids.items()},
            "references": poses({"rail_a_end": at["rail_a"] * end, "bar_center": at["crossbar"] * centre, "layout_center": layout * centre})}


narrow, wide = built("narrow", "OTHER"), built("wide", "wide")
print(json.dumps({**narrow, "configs": {"narrow": narrow, "wide": wide}}))
'''
MODELS["asm_skeleton_frame"] = SKELETON.replace("OTHER", "narrow")
MODELS["asm_skeleton_mismatch"] = SKELETON.replace("OTHER", "wide")


def reference(case):
    """The text of the case's reference.py, or None."""
    return HEAD + MODELS[case] if case in MODELS else None
