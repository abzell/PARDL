"""The solids of the cases whose values solids.py computes, and `settled`, which puts these values into
expected.json after checking them against the reference model.

A case built of boxes, cylinders, cones, spheres, tori and their combinations alone is described once: its
reference model's own statements run here with the classes of solids.py. The others, with fillets, chamfers, drafts,
lofts, sweeps or placements, are written out below from the part's definition.
"""
import ast
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import solids as S
from corpuslib import clean, settle
from solids import Align, Box, Cone, Convex, Cylinder, Pos, Prism, Rot, Torus, turn

LOW = (Align.MIN,) * 3
MID = (Align.CENTER, Align.CENTER, Align.MIN)
TAN5 = math.tan(math.radians(5))
ROUND_60 = [(math.cos(i * math.pi / 3), math.sin(i * math.pi / 3)) for i in range(6)]


def frustum(w0, d0, w1, d1, h):
    """Between a rectangle at z = 0 and one at z = h, both about the Z axis."""
    ends = [[(x * w / 2, y * d / 2, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, z in ((w0, d0, 0), (w1, d1, h))]
    return Convex(ends[0] + ends[1], [[0, 1, 2, 3], [4, 5, 6, 7]] + [[i, (i + 1) % 4, i + 4] for i in range(4)])


def tapered(w, d, h, deg):
    k = 2 * h * math.tan(math.radians(deg))
    return frustum(w, d, w - k, d - k, h)


def along_y(points, y0, y1):
    """A convex polygon of points (x, z) between y0 and y1."""
    return Rot(90, 0, 0) * Prism(points, -y1, -y0)


def sink(r, c):
    """What a chamfer c takes at the mouth of a hole of radius r whose face is z = 0 and faces up."""
    return Pos(0, 0, -c) * Cone(r, r + c, c, MID)


def bevel(r, c):
    """What a chamfer c takes off the rim of a shaft of radius r that ends at z = 0, going up to it."""
    return Pos(0, 0, -c) * (Cylinder(r, c, MID) - Cone(r, r - c, c, MID))


def rounded_plate(w, d, h, r):
    """A block about the Z axis with rounded vertical edges."""
    s = Box(w, d - 2 * r, h, MID) + Box(w - 2 * r, d, h, MID)
    for x in (1, -1):
        for y in (1, -1):
            s = s + Pos(x * (w / 2 - r), y * (d / 2 - r), 0) * Cylinder(r, h, MID)
    return s


def flange():
    s = Cylinder(50, 10, MID) - Cylinder(10, 10, MID)
    for x, y in ROUND_60:
        s = s - Pos(30 * x, 30 * y, 0) * Cylinder(3, 10, MID)
    return s - Pos(0, 0, 10) * sink(10, 1.5) - Pos(30 * ROUND_60[2][0], 30 * ROUND_60[2][1], 10) * sink(3, 1.5)


def mirrored_plate():
    s = Box(90, 30, 12, (Align.CENTER, Align.MIN, Align.MIN))
    for x in (22.5, -22.5):
        s = s - Pos(x, 15, 0) * Cylinder(3, 12, MID) - Pos(x, 15, 12) * sink(3, 2)
    corner = [(-2, 12), (0, 12), (0, 10)]  # (y, z) at the back; turned about Z for the front
    back = Pos(0, 30, 0) * Rot(0, 0, 90) * along_y(corner, -45, 45)
    front = Rot(0, 0, -90) * along_y(corner, -45, 45)
    return s - back - front


def pocket():
    s = Box(80, 50, 20, LOW) - Pos(15, 10, 12) * Box(50, 30, 8, LOW) - Pos(40, 25, 0) * Cylinder(3, 12, MID)
    return s - along_y([(14, 20), (15, 20), (15, 19)], 10, 40)


def bracket():
    s = Box(60, 40, 6, (Align.MIN, Align.CENTER, Align.MIN)) + Box(6, 40, 50, (Align.MIN, Align.CENTER, Align.MIN))
    s = s + (Pos(6, 0, 6) * Box(3, 40, 3, (Align.MIN, Align.CENTER, Align.MIN)) - Pos(9, 0, 9) * Rot(90, 0, 0) * Cylinder(3, 40))
    return s - Pos(45, 0, 3) * Cylinder(3, 6) - Pos(3, 0, 38) * Rot(0, 90, 0) * Cylinder(3, 6)


def grooved_plate():
    s = Box(60, 30, 12, LOW) - Pos(20, 0, 8) * Box(8, 30, 4, LOW)
    for x, c in ((20, 21.5), (26.5, 26.5)):
        s = s + (Pos(x, 0, 8) * Box(1.5, 30, 1.5, LOW) - Pos(c, 15, 9.5) * Rot(90, 0, 0) * Cylinder(1.5, 30))
    return s - Pos(44, 15, 0) * Cylinder(3, 12, MID)


def ends():
    s = Box(60, 40, 10, LOW) + Pos(10, 10, 0) * Cylinder(5, 30) + Pos(30, 10, 7.5) * Cylinder(4, 25) + Pos(50, 10, 12.5) * Cylinder(3, 25)
    return s - Pos(10, 30, 5) * Cylinder(3, 10) + Pos(30, 27, 10) * tapered(10, 10, 10, 5)


def end_cap():
    s = Cylinder(60, 25, MID) + Pos(0, 0, -3) * Cylinder(40, 6) - Pos(0, 0, 25) * bevel(60, 2)
    s = s - Pos(0, 0, 17) * Cylinder(10.205357142857142, 16) - Pos(0, 0, 24) * Cylinder(15, 2)
    for x, y in ((50, 0), (0, 50), (-50, 0), (0, -50)):
        s = s - Pos(x, y, 12.5) * Cylinder(7, 60)
    return s


def grease_pin(r=20, h=120):
    s = Cylinder(r, h, MID) - Pos(0, 0, h) * bevel(r, 2) - Rot(180, 0, 0) * bevel(r, 2) - Cylinder(4, h / 2, MID)
    s = s - Pos(0, 0, h / 2) * (Cylinder(r + 1.5, 8) - Cylinder(r - 1.5, 8))
    return s - Pos(0, (r + 2) / 2, h / 2) * Rot(90, 0, 0) * Cylinder(3, r + 2)


def rod_clevis(bore=10, nose=4):
    s = Box(70, 58, 40, (Align.MIN, Align.CENTER, Align.CENTER)) - Pos(30, 0, 0) * Box(45, 26, 100, (Align.MIN, Align.CENTER, Align.CENTER))
    for side in (1, -1):
        r = 4  # the slot's floor
        s = s + (Pos(30 + r / 2, side * (13 - r / 2), 0) * Box(r, r, 40) - Pos(30 + r, side * (13 - r), 0) * Cylinder(r, 40))
        # and the outer edges of the ears
        s = s - (Pos(70 - nose / 2, side * (29 - nose / 2), 0) * Box(nose, nose, 40) - Pos(70 - nose, side * (29 - nose), 0) * Cylinder(nose, 40))
        s = s - Pos(50, side * 29, 0) * Rot(-90 * side, 0, 0) * sink(bore, 1.5)
    return s - Pos(50, 0, 0) * Rot(90, 0, 0) * Cylinder(bore, 100) - Pos(14, 0, 0) * Rot(0, 90, 0) * Cylinder(11, 28)


def rod_eye(bore=16):
    s = Rot(90, 0, 0) * Cylinder(25, 20) + Pos(25, 0, 0) * Rot(0, 90, 0) * Cylinder(9, 50)
    s = s - Rot(90, 0, 0) * Cylinder(bore, 100) - Pos(38, 0, 0) * Rot(0, 90, 0) * Cylinder(10.75 / 2, 24)
    for side in (1, -1):
        s = s - Pos(0, side * 10, 0) * Rot(-90 * side, 0, 0) * sink(bore, 1.5)
    return s


def tie_rod_head():
    s = rounded_plate(100, 100, 40, 8) - Cylinder(25, 40, MID)
    for x in (36, -36):
        for y in (36, -36):
            s = s - Pos(x, y, 0) * Cylinder(7, 40, MID)
    s = s - Pos(0, 0, 20) * (Cylinder(27.5, 6) - Cylinder(24.5, 6))
    return s - Pos(25, 0, 20) * Rot(0, 90, 0) * Cylinder(8.25, 50)


def rounded_and_cut():
    """body_detail_delete: the part of the block beyond x = 20, its top edge at x = 40 rounded, and the chamfered ear."""
    s = Pos(20, 0, 0) * Box(20, 20, 10, LOW)
    s = s - (Pos(38, 0, 8) * Box(2, 20, 2, LOW) - Pos(38, 10, 8) * Rot(90, 0, 0) * Cylinder(2, 20))
    return [s, Pos(60, 10, 0) * (Cylinder(6, 10, MID) - Pos(0, 0, 10) * bevel(6, 1))]


def placed():
    """asm_placement: the instances where at= and rotate= put them."""
    plate = Box(120, 80, 10, LOW) - Pos(30, 40, 0) * Cylinder(5, 10, MID) - Pos(90, 40, 0) * Cylinder(5, 10, MID)

    def block(h):
        return Box(20, 20, h, MID)
    pin = Cylinder(4, 30, MID)
    a, b = Pos(30, 40, 10), Pos(90, 40, 10) * turn((0, 0, 1), 90)
    return [plate, a * block(40), a * (Pos(0, 0, 40) * pin), b * block(50), b * (Pos(0, 0, 50) * pin),
            Pos(60, -20, 10) * turn((0, 0, 1), 30) * turn((0, 1, 0), 90) * block(60), Pos(0, 100, 0) * turn((1, 1, 0), 45) * pin]


BUILT = {
    "asm_placement": placed,
    "body_detail_delete": rounded_and_cut,
    "con_leaning_sides": lambda: frustum(60, 40, 30, 24, 30) + Pos(0, 0, 30) * tapered(16, 12, 10, 5),
    "con_sweep_flange": flange,
    "con_sweep_mirror": mirrored_plate,
    "con_sweep_pocket": pocket,
    "feat_chamfer": lambda: Rot(0, 0, 90) * along_y([(0, 0), (30, 0), (30, 9), (27, 12), (3, 12), (0, 9)], -50, 0),
    "feat_draft_faces": lambda: Pos(20, 20, 0) * tapered(40, 40, 20, 3),
    "feat_extrude_ends": ends,
    "feat_fillet_vertical": lambda: Pos(25, 15, 0) * rounded_plate(50, 30, 12, 5),
    "feat_loft_ruled": lambda: frustum(40, 40, 20, 20, 30),
    "feat_rib": lambda: Box(60, 40, 5, LOW) + along_y([(10, 5), (50, 5), (50, 25)], 18, 22),
    # a quarter of a ring about the path's centre
    "feat_sweep_arc": lambda: Pos(0, 40, 0) * (Torus(40, 6) & Pos(0, -50, 0) * Box(50, 50, 20, (Align.MIN, Align.MIN, Align.CENTER))),
    "hyd_end_cap": end_cap,
    "hyd_grease_pin": grease_pin,
    "hyd_rod_clevis": rod_clevis,
    "hyd_rod_eye": rod_eye,
    "hyd_tie_rod_head": tie_rod_head,
    "nam_bracket": bracket,
    "nam_flange_pattern": flange,
    "nam_mirror_chamfer": mirrored_plate,
    "nam_pocket_tags": pocket,
    "nam_split_merge": grooved_plate,
}


def described(code):
    """The solids of a reference model that uses nothing but the classes of solids.py."""
    names = {k: getattr(S, k) for k in ("Align", "Box", "Cylinder", "Cone", "Sphere", "Torus", "Pos", "Rot")}
    names.update({k: getattr(math, k) for k in ("cos", "sin", "tan", "pi", "radians")})
    for node in ast.parse(code).body:
        text = ast.unparse(node)
        if "GProp" in text or "Compound" in text or text.startswith(("bb =", "out =", "print")):
            break
        if isinstance(node, (ast.Assign, ast.For)):
            exec(compile(ast.Module([node], []), "<reference>", "exec"), names)
    return list(names["bodies"].values()) if "bodies" in names else [names["shape"]]


def part_measures(solid, m, o):
    """Volume, area, centre and box of a solid placed by the matrix m and the origin o."""
    volume, area, centre = S.measure(solid)  # in its own frame
    return volume, area, m @ centre + o, *S.extent([S.Place(m, o) * solid])


def together(instances, solids):
    """The volume, area, centre of mass and box of an assembly's part instances together: `solids`, by
    instance, where `instances` (as in expected.json) puts them."""
    places = [(np.array([instances[k][a] for a in "xyz"]).T, np.array(instances[k]["origin_mm"])) for k in solids]
    with ProcessPoolExecutor() as pool:
        measures = list(pool.map(part_measures, solids.values(), *zip(*places)))
    volume = sum(m[0] for m in measures)
    return {"volume_mm3": float(volume), "area_mm2": float(sum(m[1] for m in measures)),
            "center_of_mass_mm": clean(sum(m[0] * m[2] for m in measures) / volume),
            "bbox_min_mm": clean(np.min([m[3] for m in measures], axis=0)),
            "bbox_max_mm": clean(np.max([m[4] for m in measures], axis=0)), "topology": {"solids": len(measures)}}


# the assemblies whose part instances are also measured together (`together`): their solids, by instance
ASSEMBLED = {
    "asm_pin_clevis": lambda: {"clevis": rod_clevis(15, 3), "pin": grease_pin(15, 100), "eye": rod_eye(15)},
    "asm_plate_stack": lambda: {**{k: Box(40, 30, 10, MID) for k in ("base", "mid", "top", "cap.plate")}, "cap.knob": Cylinder(4, 30, MID)},
    "asm_cylinder_basic": lambda: {"barrel": Cylinder(20, 200, MID), "rod": Cylinder(8, 250, MID), "eye": Box(30, 20, 40, MID)},
    "asm_four_bar": lambda: {k: Box(n, 10, 5, (Align.MIN, Align.CENTER, Align.MIN))
                             for k, n in (("frame", 100), ("crank", 40), ("coupler", 120), ("rocker", 80))},
}


def settled(name, expected, code):
    """`expected` with the values listed under its `baseline` computed from the definition, and for the
    assemblies of ASSEMBLED the measures of all part instances together."""
    if name in ASSEMBLED:
        return {**expected, **together(expected["instances"], ASSEMBLED[name]())}
    if "baseline" not in expected or "implementation_defined" in expected:
        return expected
    keys = expected.pop("baseline")
    parts = BUILT[name]() if name in BUILT else described(code)
    parts = parts if isinstance(parts, list) else [parts]
    measures = [S.measure(p) for p in parts]
    volume, area = sum(m[0] for m in measures), sum(m[1] for m in measures)
    centre = sum(m[0] * m[2] for m in measures) / volume
    assert abs(volume - expected["volume_mm3"]) < 1e-6 * volume, (name, volume, expected["volume_mm3"])
    lo, hi = S.extent(parts) if "bbox_min_mm" in keys else (None, None)
    return settle(name, expected, volume if "volume_mm3" in keys else None, area,
                  centre if "center_of_mass_mm" in keys else None, lo, hi)
