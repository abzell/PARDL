#!/usr/bin/env python3
"""The excavator reference model (issue #55): `asm_excavator`.

An original, parametric and simplified excavator front: a skeleton lays out the pivots and the boom's
and stick's lengths; a base, a boom and a stick read it; two boom cylinders and a stick cylinder are
flexible sub-assemblies of one hydraulic cylinder file, each with library fastener stacks on its
end-cap and gland bolt circles; two hoses run from the boom to the stick cylinder; a clearance check
sweeps the stick through its range and measures the stick cylinder's rod eye against the boom. The
driving parameters are the boom angle and the stick angle; the cylinders follow.

The expected values are computed here, in closed form, and checked by a second method:

- the cylinder lengths from the pivots by the triangle closures (`|A - R(b) B|`, and so on); every
  mate holds at the expected poses, and the degrees of freedom and redundant mates are rank figures
  of a numerical Jacobian;
- each part's volume, centroid and inertia from signed primitives (boxes, cylinders, hexagonal
  prisms), checked against build123d models built as the part files build them;
- the hoses' lengths by the spec's rounding rule, and their mass properties by quadrature over the
  swept section, checked against build123d sweeps;
- the clearance in closed form (a circle against a rectangle in the plane of the mechanism), checked
  with build123d's `distance_to` at every step;
- the assembly's bounding box and combined centre of mass, checked against the placed build123d
  solids;
- the fastener lengths by the spec's rule (`gen_fasteners.pick`), the BOM by the rules of
  spec/assembly.md § BOM, its flat quantities against a count of the placed instances.

Usage: python3 corpus/tools/gen_excavator.py   (needs numpy and build123d)
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from gen_assemblies import bundle  # noqa: E402
from gen_fasteners import candidates, pick, stack_poses, std  # noqa: E402
from gen_joints import JOINTS  # noqa: E402
from gen_library import FAMILIES  # noqa: E402
from gen_mass import principal  # noqa: E402
from gen_mates import as_json, frame, place, placement, pose_for, rot  # noqa: E402
from gen_patterns import PAsm, compose, target  # noqa: E402
from gen_routes import centreline, path  # noqa: E402

import build123d as bd  # noqa: E402

CASE = "asm_excavator"
ASM = f"assemblies/{CASE}.pdlasm"
CYL = "assemblies/cylinder.pdlasm"
G_CM3 = 1e-6  # kg/mm^3 per g/cm^3
REL = 1e-9


def close(a, b, what, rel=REL):
    assert abs(a - b) <= rel * max(1.0, abs(b)), (what, a, b)


def fmt(v):
    """A length or angle as the source writes it."""
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


# --- the layout ------------------------------------------------------------------------------------
# The mechanism lies in the XY plane of the base: +X forward, +Y up; every hinge turns about +Z.
# O is the boom's pivot (the origin), A the boom cylinders' foot on the base, B their head on the boom,
# C the stick cylinder's foot on the boom, T the stick's pivot at the boom's tip, D the stick
# cylinder's head on the stick's tail. B and C are in the boom's frame, D in the stick's.

BOOM_LEN = 3000.0
STICK_LEN = 1800.0
A = np.array([500.0, -900.0])
B = np.array([1300.0, -260.0])
C = np.array([1700.0, 300.0])
D = np.array([-400.0, 240.0])
CYL_GAP = 280.0   # the boom cylinders' offset from the mechanism's plane, each side

LAYOUT = f"""pardl 0.2

part excavator_layout "Excavator layout" {{
  param boom_len = {fmt(BOOM_LEN)} mm
  param stick_len = {fmt(STICK_LEN)} mm
  param foot_x = {fmt(A[0])} mm
  param foot_y = {fmt(A[1])} mm
  param lift_x = {fmt(B[0])} mm
  param lift_y = {fmt(B[1])} mm
  param crowd_x = {fmt(C[0])} mm
  param crowd_y = {fmt(C[1])} mm
  param tail_x = {fmt(D[0])} mm
  param tail_y = {fmt(D[1])} mm
  param cyl_gap = {fmt(CYL_GAP)} mm

  sketch side on plane.XY {{
    line boom start=(0 mm, 0 mm) end=(boom_len, 0 mm)
    line stick start=(boom_len, 0 mm) end=(boom_len + stick_len, 0 mm)
    line lift start=(foot_x, foot_y) end=(lift_x, lift_y)
    line crowd start=(crowd_x, crowd_y) end=(boom_len + tail_x, tail_y)
  }}

  connector boom_pivot origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector foot origin=(foot_x, foot_y, 0 mm) z=+Z
  connector foot_left origin=(foot_x, foot_y, cyl_gap) z=+Z
  connector foot_right origin=(foot_x, foot_y, -cyl_gap) z=+Z
}}
"""
LAYOUT_FRAMES = {"origin": frame([0, 0, 0], [0, 0, 1]), "boom_pivot": frame([0, 0, 0], [0, 0, 1]),
                 "foot": frame([A[0], A[1], 0], [0, 0, 1]),
                 "foot_left": frame([A[0], A[1], CYL_GAP], [0, 0, 1]),
                 "foot_right": frame([A[0], A[1], -CYL_GAP], [0, 0, 1])}


# --- solids: signed primitives in a part's frame --------------------------------------------------
# ("box", lo, hi); ("cyl", axis, centre, r, h) with axis "x" or "z", centred on `centre`;
# ("hex", centre, s, h): a hexagonal prism along z, across flats s, a corner on +x, from centre up h.

def prim_moments(p):
    """Volume, first moment and second moment (the integral of r r^T) of a primitive."""
    kind = p[0]
    if kind == "box":
        lo, hi = np.asarray(p[1], float), np.asarray(p[2], float)
        e = hi - lo
        v = float(np.prod(e))
        c = (lo + hi) / 2
        sig = np.diag(v * e * e / 12)
    elif kind == "cyl":
        _, axis, centre, r, h = p
        v = math.pi * r * r * h
        c = np.asarray(centre, float)
        k = {"x": 0, "y": 1, "z": 2}[axis]
        d = np.full(3, v * r * r / 4)
        d[k] = v * h * h / 12
        sig = np.diag(d)
    elif kind == "hex":
        _, centre, s, h = p
        e = s / math.sqrt(3)
        v = 1.5 * math.sqrt(3) * e * e * h
        c = np.asarray(centre, float) + np.array([0.0, 0.0, h / 2])
        sig = np.diag([v * 5 * e * e / 24, v * 5 * e * e / 24, v * h * h / 12])
    else:
        raise ValueError(kind)
    return v, v * c, sig + v * np.outer(c, c)


def solid_props(prims):
    """(V, centroid, J): J the unit-density inertia about the centroid. Each item is (sign, prim)."""
    v, first, second = 0.0, np.zeros(3), np.zeros((3, 3))
    for sign, p in prims:
        pv, pf, ps = prim_moments(p)
        v += sign * pv
        first += sign * pf
        second += sign * ps
    c = first / v
    sc = second - v * np.outer(c, c)
    return v, c, np.trace(sc) * np.eye(3) - sc


def ring_x(r_out, r_in, w):
    """An eye: a ring about the x axis, centred on the origin."""
    return [(1, ("cyl", "x", (0, 0, 0), r_out, w)), (-1, ("cyl", "x", (0, 0, 0), r_in, w))]


def annulus_z(r_out, r_in, z0, z1):
    zc, h = (z0 + z1) / 2, z1 - z0
    return [(1, ("cyl", "z", (0, 0, zc), r_out, h)), (-1, ("cyl", "z", (0, 0, zc), r_in, h))]


def bolt_circle(r, z0, z1, d, n=12):
    """The holes of a bolt circle, the first on +x, counted about +Z."""
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        out.append((-1, ("cyl", "z", (r * math.cos(a), r * math.sin(a), (z0 + z1) / 2), d / 2, z1 - z0)))
    return out


# --- build123d models, built the way the part files build them ------------------------------------

def bd_box(lo, hi):
    return bd.Pos(*lo) * bd.Box(*(h - l for l, h in zip(lo, hi)), align=(bd.Align.MIN,) * 3)


def bd_cyl_z(r, z0, z1, x=0.0, y=0.0):
    return bd.Pos(x, y, z0) * bd.Cylinder(r, z1 - z0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def bd_ring_x(r_out, r_in, w):
    ring = bd.Cylinder(r_out, w) - bd.Cylinder(r_in, w)
    return bd.Rot(0, 90, 0) * ring


def bd_holes(r, z0, z1, d, n=12):
    out = None
    for k in range(n):
        a = 2 * math.pi * k / n
        h = bd_cyl_z(d / 2, z0, z1, r * math.cos(a), r * math.sin(a))
        out = h if out is None else out + h
    return out


# --- the parts ------------------------------------------------------------------------------------

S355 = ("S355", 7.85)
PIN_STEEL = ("42CrMo4", 7.85)
BRONZE = ("CuSn8", 8.8)

FILES = {}       # path -> {"text", "description", "meta", "material", "params", "solid", "frames", "bd"}


def part_file(path, text, description, number, material, params, solid, frames, model):
    """`solid(params)` gives the signed primitives, `frames(params)` the connectors, `model(params)` the
    build123d solid; `params` are the defaults, overridden per instance."""
    FILES[path] = {"text": text, "description": description,
                   "meta": {"number": number, "kind": "made", "revision": None},
                   "material": material, "params": params, "solid": solid, "frames": frames, "bd": model}


def head(name, title, material, number, extra=""):
    return (f'pardl 0.2\n\npart {name} "{title}" {{\n  material "{material[0]}" density={fmt(material[1])} g/cm^3\n'
            f'  meta number="{number}"\n{extra}\n')


Z = [0, 0, 1]

# the base: the upper frame the boom and the boom cylinders stand on
BASE_LO, BASE_HI = (-300.0, -1100.0, -150.0), (700.0, -150.0, 150.0)
part_file("parts/base.pdlprt", head("base", "Upper frame", S355, "EX-100") + f"""  uses layout = skeleton("../skeletons/excavator_layout.pdlprt")

  sketch s on plane.XY {{
    rect r corner=({fmt(BASE_LO[0])} mm, {fmt(BASE_LO[1])} mm) w={fmt(BASE_HI[0] - BASE_LO[0])} mm h={fmt(BASE_HI[1] - BASE_LO[1])} mm
  }}
  extrude body from s.r distance={fmt(BASE_HI[2] - BASE_LO[2])} mm symmetric

  connector boom_pivot csys=layout.boom_pivot
  connector foot csys=layout.foot
  connector foot_left csys=layout.foot_left
  connector foot_right csys=layout.foot_right
}}
""", "Upper frame", "EX-100", S355, {},
          lambda p: [(1, ("box", BASE_LO, BASE_HI))],
          lambda p: {k: LAYOUT_FRAMES[k] for k in ("origin", "boom_pivot", "foot", "foot_left", "foot_right")},
          lambda p: bd_box(BASE_LO, BASE_HI))

# the boom: a box along +x from its pivot, as long as the layout's boom plus its ends
BOOM_H, BOOM_W, BOOM_END = 300.0, 200.0, 150.0
PORT_CAP = np.array([1500.0, BOOM_H / 2, 120.0])
PORT_ROD = np.array([1550.0, BOOM_H / 2, -120.0])
CLAMP_AT = np.array([2300.0, BOOM_H / 2, -120.0])
BOOM_LO = (-BOOM_END, -BOOM_H / 2, -BOOM_W / 2)
BOOM_HI = (BOOM_LEN + BOOM_END, BOOM_H / 2, BOOM_W / 2)


def boom_frames(p):
    up = [0, 1, 0]
    return {"origin": frame([0, 0, 0], Z), "pivot": frame([0, 0, 0], Z),
            "lift": frame([B[0], B[1], 0], Z), "lift_left": frame([B[0], B[1], CYL_GAP], Z),
            "lift_right": frame([B[0], B[1], -CYL_GAP], Z), "crowd": frame([C[0], C[1], 0], Z),
            "tip": frame([BOOM_LEN, 0, 0], Z), "port_cap": frame(PORT_CAP, up), "port_rod": frame(PORT_ROD, up),
            "clamp_seat": frame(CLAMP_AT, Z)}


part_file("parts/boom.pdlprt", head("boom", "Boom", S355, "EX-200") + f"""  uses layout = skeleton("../skeletons/excavator_layout.pdlprt")
  param len = layout.boom_len + {fmt(2 * BOOM_END)} mm

  sketch s on plane.XY {{
    rect r corner=({fmt(-BOOM_END)} mm, {fmt(-BOOM_H / 2)} mm) w=len h={fmt(BOOM_H)} mm
  }}
  extrude body from s.r distance={fmt(BOOM_W)} mm symmetric

  connector pivot origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector lift origin=(layout.lift_x, layout.lift_y, 0 mm) z=+Z
  connector lift_left origin=(layout.lift_x, layout.lift_y, layout.cyl_gap) z=+Z
  connector lift_right origin=(layout.lift_x, layout.lift_y, -layout.cyl_gap) z=+Z
  connector crowd origin=(layout.crowd_x, layout.crowd_y, 0 mm) z=+Z
  connector tip origin=(layout.boom_len, 0 mm, 0 mm) z=+Z
  connector port_cap origin=({fmt(PORT_CAP[0])} mm, {fmt(PORT_CAP[1])} mm, {fmt(PORT_CAP[2])} mm) z=+Y
  connector port_rod origin=({fmt(PORT_ROD[0])} mm, {fmt(PORT_ROD[1])} mm, {fmt(PORT_ROD[2])} mm) z=+Y
  connector clamp_seat origin=({fmt(CLAMP_AT[0])} mm, {fmt(CLAMP_AT[1])} mm, {fmt(CLAMP_AT[2])} mm) z=+Z
}}
""", "Boom", "EX-200", S355, {}, lambda p: [(1, ("box", BOOM_LO, BOOM_HI))], boom_frames,
          lambda p: bd_box(BOOM_LO, BOOM_HI))

# the stick: a box along +x from its pivot, with a tail behind it
STICK_H, STICK_W, STICK_TAIL = 240.0, 160.0, 500.0
STICK_LO = (-STICK_TAIL, -STICK_H / 2, -STICK_W / 2)
STICK_HI = (STICK_LEN, STICK_H / 2, STICK_W / 2)
part_file("parts/stick.pdlprt", head("stick", "Stick", S355, "EX-300") + f"""  uses layout = skeleton("../skeletons/excavator_layout.pdlprt")
  param len = layout.stick_len + {fmt(STICK_TAIL)} mm

  sketch s on plane.XY {{
    rect r corner=({fmt(-STICK_TAIL)} mm, {fmt(-STICK_H / 2)} mm) w=len h={fmt(STICK_H)} mm
  }}
  extrude body from s.r distance={fmt(STICK_W)} mm symmetric

  connector pivot origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector tail origin=(layout.tail_x, layout.tail_y, 0 mm) z=+Z
}}
""", "Stick", "EX-300", S355, {}, lambda p: [(1, ("box", STICK_LO, STICK_HI))],
          lambda p: {"origin": frame([0, 0, 0], Z), "pivot": frame([0, 0, 0], Z),
                     "tail": frame([D[0], D[1], 0], Z)},
          lambda p: bd_box(STICK_LO, STICK_HI))

# a lug: a plate below its pin, which is at the origin
LUG_W = 160.0


def lug_box(p):
    return (-LUG_W / 2, -p["h"], -p["t"] / 2), (LUG_W / 2, 0.0, p["t"] / 2)


part_file("parts/bracket.pdlprt", head("bracket", "Pin lug", S355, "EX-400") + f"""  param h = 150 mm
  param t = 120 mm

  sketch s on plane.XY {{
    rect r corner=({fmt(-LUG_W / 2)} mm, -h) w={fmt(LUG_W)} mm h=h
  }}
  extrude body from s.r distance=t symmetric
}}
""", "Pin lug", "EX-400", S355, {"h": 150.0, "t": 120.0}, lambda p: [(1, ("box", *lug_box(p)))],
          lambda p: {"origin": frame([0, 0, 0], Z)}, lambda p: bd_box(*lug_box(p)))

# a grease pin: a cylinder about z, centred on its origin
PIN_R = 25.0
part_file("parts/pin.pdlprt", head("pin", "Grease pin 50", PIN_STEEL, "EX-500") + f"""  param len = 200 mm

  sketch s on plane.XY {{
    circle c center=(0 mm, 0 mm) r={fmt(PIN_R)} mm
  }}
  extrude body from s.c distance=len symmetric

  connector center origin=(0 mm, 0 mm, 0 mm) z=+Z
}}
""", "Grease pin 50", "EX-500", PIN_STEEL, {"len": 200.0},
          lambda p: [(1, ("cyl", "z", (0, 0, 0), PIN_R, p["len"]))],
          lambda p: {"origin": frame([0, 0, 0], Z), "center": frame([0, 0, 0], Z)},
          lambda p: bd_cyl_z(PIN_R, -p["len"] / 2, p["len"] / 2))

# a hose clamp on the boom: a block with the hose's eye above it
CLAMP_LO, CLAMP_HI = (-30.0, 0.0, -20.0), (30.0, 40.0, 20.0)
CLAMP_EYE = (0.0, 50.0, 0.0)
part_file("parts/hose_clamp.pdlprt", head("hose_clamp", "Hose clamp", S355, "EX-600") + f"""  sketch s on plane.XY {{
    rect r corner=({fmt(CLAMP_LO[0])} mm, 0 mm) w={fmt(CLAMP_HI[0] - CLAMP_LO[0])} mm h={fmt(CLAMP_HI[1])} mm
  }}
  extrude body from s.r distance={fmt(CLAMP_HI[2] - CLAMP_LO[2])} mm symmetric

  connector eye origin=(0 mm, {fmt(CLAMP_EYE[1])} mm, 0 mm) z=+X
}}
""", "Hose clamp", "EX-600", S355, {}, lambda p: [(1, ("box", CLAMP_LO, CLAMP_HI))],
          lambda p: {"origin": frame([0, 0, 0], Z), "eye": frame(CLAMP_EYE, [1, 0, 0])},
          lambda p: bd_box(CLAMP_LO, CLAMP_HI))

# --- the cylinder's parts, in the cylinder's frame: the bore along +z, the pins along +x ------------
# The clevis's pin is the cylinder's origin. The end cap spans z 50..80, the barrel's bore starts at
# 80, its flanges span 80..110 and 1010..1040, the gland 1040..1070. The rod's foot is at 80 + the
# extension; the rod eye's pin 1150 mm past the clevis's at extension 0.

STROKE = 900.0
BORE, TUBE, FLANGE = 55.0, 70.0, 100.0
CAP_Z, BORE_Z, HEAD_Z = 50.0, 80.0, 1040.0
FL = 30.0                       # flange, end cap and gland thickness
PCD, HOLE_D = 85.0, 13.5
ROD_R, ROD_LEN = 35.0, 1020.0
PISTON_H = 50.0
EYE_R, EYE_BORE = 50.0, 32.0
CLEVIS_W, EYE_W = 80.0, 60.0
BUSH_IN = PIN_R
CLOSED = BORE_Z + ROD_LEN + EYE_R  # pin to pin at extension 0: 1150 mm
PORT_Z_CAP = FL / 2

def barrel_solid(p):
    out = annulus_z(TUBE, BORE, BORE_Z + FL, HEAD_Z - FL)
    out += annulus_z(FLANGE, BORE, BORE_Z, BORE_Z + FL) + annulus_z(FLANGE, BORE, HEAD_Z - FL, HEAD_Z)
    return out + bolt_circle(PCD, BORE_Z, BORE_Z + FL, HOLE_D) + bolt_circle(PCD, HEAD_Z - FL, HEAD_Z, HOLE_D)


def barrel_bd(p):
    tube = bd_cyl_z(TUBE, BORE_Z, HEAD_Z) - bd_cyl_z(BORE, BORE_Z, HEAD_Z)
    rear = bd_cyl_z(FLANGE, BORE_Z, BORE_Z + FL) - bd_cyl_z(BORE, BORE_Z, BORE_Z + FL)
    front = bd_cyl_z(FLANGE, HEAD_Z - FL, HEAD_Z) - bd_cyl_z(BORE, HEAD_Z - FL, HEAD_Z)
    return tube + rear + front - bd_holes(PCD, -1.0, 2000.0, HOLE_D)


part_file("parts/barrel.pdlprt", head("barrel", "Cylinder barrel 110", S355, "HC-110") + f"""  plane rear_p from=plane.XY offset={fmt(BORE_Z)} mm
  plane front_p from=plane.XY offset={fmt(HEAD_Z - FL)} mm

  sketch tube_s on rear_p {{
    circle o center=(0 mm, 0 mm) r={fmt(TUBE)} mm
    circle i center=(0 mm, 0 mm) r={fmt(BORE)} mm
  }}
  extrude tube from tube_s distance={fmt(HEAD_Z - BORE_Z)} mm
  sketch rear_s on rear_p {{
    circle o center=(0 mm, 0 mm) r={fmt(FLANGE)} mm
    circle i center=(0 mm, 0 mm) r={fmt(BORE)} mm
  }}
  extrude rear from rear_s distance={fmt(FL)} mm
  sketch front_s on front_p {{
    circle o center=(0 mm, 0 mm) r={fmt(FLANGE)} mm
    circle i center=(0 mm, 0 mm) r={fmt(BORE)} mm
  }}
  extrude front from front_s distance={fmt(FL)} mm
  hole bolt on=plane.XY at=({fmt(PCD)} mm, 0 mm) d={fmt(HOLE_D)} mm end=through_all flip
  circular_pattern bolts of=bolt axis=axis.Z count=12

  connector pin origin=(0 mm, 0 mm, 0 mm) z=+X
  connector bore origin=(0 mm, 0 mm, {fmt(BORE_Z)} mm) z=+Z
  connector head origin=(0 mm, 0 mm, {fmt(HEAD_Z)} mm) z=+Z
  connector rear_nut origin=(0 mm, 0 mm, {fmt(BORE_Z + FL)} mm) z=+Z
  connector front_nut origin=(0 mm, 0 mm, {fmt(HEAD_Z - FL)} mm) z=+Z
}}
""", "Cylinder barrel 110", "HC-110", S355, {}, barrel_solid,
          lambda p: {"origin": frame([0, 0, 0], Z), "pin": frame([0, 0, 0], [1, 0, 0]),
                     "bore": frame([0, 0, BORE_Z], Z), "head": frame([0, 0, HEAD_Z], Z),
                     "rear_nut": frame([0, 0, BORE_Z + FL], Z), "front_nut": frame([0, 0, HEAD_Z - FL], Z)},
          barrel_bd)


def seats(z, out_z):
    """The bolt circle's hole connectors `seat.i1` ... `seat.i12`: x is world X (the hole frame rule)."""
    return {f"seat.i{k + 1}": frame([PCD * math.cos(2 * math.pi * k / 12), PCD * math.sin(2 * math.pi * k / 12), z],
                                    [0, 0, out_z]) for k in range(12)}


PORT_FRAME = frame([0, -FLANGE, PORT_Z_CAP], [0, -1, 0])
part_file("parts/end_cap.pdlprt", head("end_cap", "Cylinder end cap 110", S355, "HC-120") + f"""  sketch s on plane.XY {{
    circle c center=(0 mm, 0 mm) r={fmt(FLANGE)} mm
  }}
  extrude body from s.c distance={fmt(FL)} mm
  hole bolt on=body.cap_start at=({fmt(PCD)} mm, 0 mm) d={fmt(HOLE_D)} mm
  circular_pattern bolts of=bolt axis=axis.Z count=12

  connector seat from=bolts
  connector mount origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector inner origin=(0 mm, 0 mm, {fmt(FL)} mm) z=+Z
  connector port origin=(0 mm, {fmt(-FLANGE)} mm, {fmt(PORT_Z_CAP)} mm) z=-Y
}}
""", "Cylinder end cap 110", "HC-120", S355, {},
          lambda p: [(1, ("cyl", "z", (0, 0, FL / 2), FLANGE, FL))] + bolt_circle(PCD, 0, FL, HOLE_D),
          lambda p: {"origin": frame([0, 0, 0], Z), **seats(0.0, -1), "mount": frame([0, 0, 0], Z),
                     "inner": frame([0, 0, FL], Z), "port": PORT_FRAME},
          lambda p: bd_cyl_z(FLANGE, 0, FL) - bd_holes(PCD, 0, FL, HOLE_D))

part_file("parts/gland.pdlprt", head("gland", "Cylinder gland 110/70", S355, "HC-130") + f"""  sketch s on plane.XY {{
    circle c center=(0 mm, 0 mm) r={fmt(FLANGE)} mm
  }}
  extrude body from s.c distance={fmt(FL)} mm
  hole bore on=body.cap_end at=(0 mm, 0 mm) d={fmt(2 * (ROD_R + 5))} mm
  hole bolt on=body.cap_end at=({fmt(PCD)} mm, 0 mm) d={fmt(HOLE_D)} mm
  circular_pattern bolts of=bolt axis=axis.Z count=12

  connector seat from=bolts
  connector inner origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector port origin=(0 mm, {fmt(-FLANGE)} mm, {fmt(PORT_Z_CAP)} mm) z=-Y
}}
""", "Cylinder gland 110/70", "HC-130", S355, {},
          lambda p: annulus_z(FLANGE, ROD_R + 5, 0, FL) + bolt_circle(PCD, 0, FL, HOLE_D),
          lambda p: {"origin": frame([0, 0, 0], Z), **seats(FL, 1), "inner": frame([0, 0, 0], Z),
                     "port": PORT_FRAME},
          lambda p: bd_cyl_z(FLANGE, 0, FL) - bd_cyl_z(ROD_R + 5, 0, FL) - bd_holes(PCD, 0, FL, HOLE_D))


def eye_text(name, title, number, w, conn, conn_z):
    return head(name, title, S355, number) + f"""  sketch s on plane.YZ {{
    circle o center=(0 mm, 0 mm) r={fmt(EYE_R)} mm
    circle i center=(0 mm, 0 mm) r={fmt(EYE_BORE)} mm
  }}
  extrude body from s distance={fmt(w)} mm symmetric

  connector pin origin=(0 mm, 0 mm, 0 mm) z=+X
  connector {conn} origin=(0 mm, 0 mm, {fmt(conn_z)} mm) z=+Z
}}
"""


part_file("parts/clevis.pdlprt", eye_text("clevis", "Cylinder clevis", "HC-140", CLEVIS_W, "cap", EYE_R),
          "Cylinder clevis", "HC-140", S355, {}, lambda p: ring_x(EYE_R, EYE_BORE, CLEVIS_W),
          lambda p: {"origin": frame([0, 0, 0], Z), "pin": frame([0, 0, 0], [1, 0, 0]),
                     "cap": frame([0, 0, EYE_R], Z)},
          lambda p: bd_ring_x(EYE_R, EYE_BORE, CLEVIS_W))
part_file("parts/rod_eye.pdlprt", eye_text("rod_eye", "Cylinder rod eye", "HC-150", EYE_W, "rod", -EYE_R),
          "Cylinder rod eye", "HC-150", S355, {}, lambda p: ring_x(EYE_R, EYE_BORE, EYE_W),
          lambda p: {"origin": frame([0, 0, 0], Z), "pin": frame([0, 0, 0], [1, 0, 0]),
                     "rod": frame([0, 0, -EYE_R], Z)},
          lambda p: bd_ring_x(EYE_R, EYE_BORE, EYE_W))

part_file("parts/bushing.pdlprt", head("bushing", "Bushing 64/50", BRONZE, "HC-160") + f"""  param len = {fmt(EYE_W)} mm

  sketch s on plane.XY {{
    circle o center=(0 mm, 0 mm) r={fmt(EYE_BORE)} mm
    circle i center=(0 mm, 0 mm) r={fmt(BUSH_IN)} mm
  }}
  extrude body from s distance=len symmetric

  connector center origin=(0 mm, 0 mm, 0 mm) z=+Z
}}
""", "Bushing 64/50", "HC-160", BRONZE, {"len": EYE_W},
          lambda p: annulus_z(EYE_BORE, BUSH_IN, -p["len"] / 2, p["len"] / 2),
          lambda p: {"origin": frame([0, 0, 0], Z), "center": frame([0, 0, 0], Z)},
          lambda p: bd_cyl_z(EYE_BORE, -p["len"] / 2, p["len"] / 2) - bd_cyl_z(BUSH_IN, -p["len"] / 2, p["len"] / 2))

part_file("parts/rod.pdlprt", head("rod", "Piston rod 70", S355, "HC-170") + f"""  sketch s on plane.XY {{
    circle c center=(0 mm, 0 mm) r={fmt(ROD_R)} mm
  }}
  extrude body from s.c distance={fmt(ROD_LEN)} mm

  connector foot origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector tip origin=(0 mm, 0 mm, {fmt(ROD_LEN)} mm) z=+Z
}}
""", "Piston rod 70", "HC-170", S355, {}, lambda p: [(1, ("cyl", "z", (0, 0, ROD_LEN / 2), ROD_R, ROD_LEN))],
          lambda p: {"origin": frame([0, 0, 0], Z), "foot": frame([0, 0, 0], Z),
                     "tip": frame([0, 0, ROD_LEN], Z)},
          lambda p: bd_cyl_z(ROD_R, 0, ROD_LEN))

part_file("parts/piston.pdlprt", head("piston", "Piston 110/70", S355, "HC-180") + f"""  sketch s on plane.XY {{
    circle o center=(0 mm, 0 mm) r={fmt(BORE)} mm
    circle i center=(0 mm, 0 mm) r={fmt(ROD_R)} mm
  }}
  extrude body from s distance={fmt(PISTON_H)} mm

  connector seat origin=(0 mm, 0 mm, 0 mm) z=+Z
}}
""", "Piston 110/70", "HC-180", S355, {}, lambda p: annulus_z(BORE, ROD_R, 0, PISTON_H),
          lambda p: {"origin": frame([0, 0, 0], Z), "seat": frame([0, 0, 0], Z)},
          lambda p: bd_cyl_z(BORE, 0, PISTON_H) - bd_cyl_z(ROD_R, 0, PISTON_H))

# --- the library parts of the stacks ---------------------------------------------------------------

FAM = {f.stem: f for f in FAMILIES}
STACK = {"bolt": "iso4017", "size": "M12", "washer": "iso7089", "nut": "iso4032"}
NEAR, FAR = 0.0, 2 * FL   # n = 0 at the seat, f = 60 mm: the cap (or gland) and a flange


def lib_file(stem, config, values, solid, model):
    f = FAM[stem]
    path = std(stem)
    FILES[(path, config)] = {"text": None, "description": f.title, "material": ("Steel", 7.85), "params": {},
                             "meta": {"number": f"{f.standard} {next(dz for n, dz, _ in f.items if n == config)}",
                                      "kind": "purchased", "revision": None},
                             "solid": lambda p: solid(values), "frames": None, "bd": lambda p: model(values)}
    return path


def bolt_solid(v):
    return [(1, ("cyl", "z", (0, 0, -v["length"] / 2), v["d"] / 2, v["length"])), (1, ("hex", (0, 0, 0), v["s"], v["k"]))]


def bolt_bd(v):
    hexa = bd.extrude(bd.RegularPolygon(v["s"] / math.sqrt(3), 6), v["k"])
    return bd_cyl_z(v["d"] / 2, -v["length"], 0) + hexa


def washer_solid(v):
    return annulus_z(v["d2"] / 2, v["d1"] / 2, 0, v["h"])


def washer_bd(v):
    return bd_cyl_z(v["d2"] / 2, 0, v["h"]) - bd_cyl_z(v["d1"] / 2, 0, v["h"])


def nut_solid(v):
    return [(1, ("hex", (0, 0, 0), v["s"], v["m"])), (-1, ("cyl", "z", (0, 0, v["m"] / 2), v["d"] / 2, v["m"]))]


def nut_bd(v):
    return bd.extrude(bd.RegularPolygon(v["s"] / math.sqrt(3), 6), v["m"]) - bd_cyl_z(v["d"] / 2, 0, v["m"])


# --- the cylinder sub-assembly ---------------------------------------------------------------------

STACK_TEXT = (f'bolt="{std(STACK["bolt"])}" size="{STACK["size"]}" washer="{std(STACK["washer"])}" '
              f'nut="{std(STACK["nut"])}"')
CYLINDER = f"""pardl 0.2

assembly cylinder "Hydraulic cylinder 110/70 x {fmt(STROKE)}" {{
  meta number="HC-100"
  param stroke = {fmt(STROKE)} mm

  instance barrel = part("../parts/barrel.pdlprt")
  instance end_cap = part("../parts/end_cap.pdlprt") at=(0 mm, 0 mm, {fmt(CAP_Z)} mm)
  instance gland = part("../parts/gland.pdlprt") at=(0 mm, 0 mm, {fmt(HEAD_Z)} mm)
  instance clevis = part("../parts/clevis.pdlprt")
  instance clevis_bushing = part("../parts/bushing.pdlprt") rotate=[(+Y, 90 deg)] {{ len = {fmt(CLEVIS_W)} mm }}
  instance rod = part("../parts/rod.pdlprt") at=(0 mm, 0 mm, 480 mm)
  instance piston = part("../parts/piston.pdlprt") at=(0 mm, 0 mm, 480 mm)
  instance rod_eye = part("../parts/rod_eye.pdlprt") at=(0 mm, 0 mm, 1550 mm)
  instance eye_bushing = part("../parts/bushing.pdlprt") at=(0 mm, 0 mm, 1550 mm) rotate=[(+Y, 90 deg)]

  ground barrel

  mate cap_on fastened(end_cap.inner, barrel.bore)
  mate gland_on fastened(gland.inner, barrel.head)
  mate clevis_on fastened(clevis.cap, end_cap.mount)
  mate clevis_bushing_in fastened(clevis_bushing.center, clevis.pin)
  mate stroke_j slider(rod.foot, barrel.bore) min=0 mm max=stroke
  mate piston_on fastened(piston.seat, rod.foot)
  mate eye_on fastened(rod_eye.rod, rod.tip)
  mate eye_bushing_in fastened(eye_bushing.center, rod_eye.pin)

  fastener cap_bolts at=end_cap.seat far=barrel.rear_nut {STACK_TEXT}
  fastener gland_bolts at=gland.seat far=barrel.front_nut {STACK_TEXT}
}}
"""
# the cylinder's part instances in statement order: (name, file, overrides)
CYL_PARTS = [("barrel", "parts/barrel.pdlprt", ()), ("end_cap", "parts/end_cap.pdlprt", ()),
             ("gland", "parts/gland.pdlprt", ()), ("clevis", "parts/clevis.pdlprt", ()),
             ("clevis_bushing", "parts/bushing.pdlprt", (("len", CLEVIS_W),)),
             ("rod", "parts/rod.pdlprt", ()), ("piston", "parts/piston.pdlprt", ()),
             ("rod_eye", "parts/rod_eye.pdlprt", ()), ("eye_bushing", "parts/bushing.pdlprt", ())]
CYL_STACKS = [("cap_bolts", "end_cap", "barrel.rear_nut"), ("gland_bolts", "gland", "barrel.front_nut")]
CYL_META = {"number": "HC-100", "kind": "made", "revision": None}
CYL_DESCRIPTION = f"Hydraulic cylinder 110/70 x {fmt(STROKE)}"


def frames_of(file, overrides=()):
    f = FILES[file]
    return f["frames"]({**f["params"], **dict(overrides)})


def cylinder_poses(ext):
    """The cylinder's parts in its own frame at an extension."""
    poses = {"barrel": placement(), "end_cap": placement(at=(0, 0, CAP_Z)), "gland": placement(at=(0, 0, HEAD_Z)),
             "clevis": placement(), "rod": placement(at=(0, 0, BORE_Z + ext)),
             "piston": placement(at=(0, 0, BORE_Z + ext)),
             "rod_eye": placement(at=(0, 0, BORE_Z + ext + ROD_LEN + EYE_R))}
    bush = frames_of("parts/bushing.pdlprt")["center"]
    poses["clevis_bushing"] = pose_for(bush, place(poses["clevis"], frames_of("parts/clevis.pdlprt")["pin"]))
    poses["eye_bushing"] = pose_for(bush, place(poses["rod_eye"], frames_of("parts/rod_eye.pdlprt")["pin"]))
    # the closures the mates state, checked here once more
    assert np.allclose(place(poses["end_cap"], frames_of("parts/end_cap.pdlprt")["inner"])[0], [0, 0, BORE_Z])
    assert np.allclose(place(poses["clevis"], frames_of("parts/clevis.pdlprt")["cap"])[0], [0, 0, CAP_Z])
    eye = place(poses["rod_eye"], frames_of("parts/rod_eye.pdlprt")["pin"])[0]
    assert abs(eye[2] - (CLOSED + ext)) < 1e-12
    return poses


# --- the top assembly ------------------------------------------------------------------------------

CONFIGS = [("dig", 20.0, -100.0), ("reach", 10.0, -45.0), ("raised", 60.0, -130.0)]
BOOM_MIN, BOOM_MAX = 0.0, 70.0
STICK_MIN, STICK_MAX = -150.0, -35.0
SWEEP = (-130.0, -45.0, 17)
CLEAR_MIN = 150.0
HOSE = {"d": 20.0, "wall": 3.0, "bend": 50.0, "lead": 150.0, "density": 1.2}

LUGS = [("foot_lug", "base", "boom_pivot", (("t", 200.0),), 0.0),
        ("lift_lug", "boom", "lift", (("h", 110.0), ("t", 200.0)), 180.0),
        ("crowd_lug", "boom", "crowd", (), 0.0),
        ("tail_lug", "stick", "tail", (("h", 120.0),), 0.0)]
PINS = [("foot_pin", "base", "boom_pivot", (("len", 300.0),)),
        ("lift_foot_pin", "base", "foot", (("len", 680.0),)),
        ("lift_pin", "boom", "lift", (("len", 680.0),)),
        ("crowd_pin", "boom", "crowd", ()),
        ("tail_pin", "stick", "tail", ()),
        ("stick_pin", "boom", "tip", (("len", 300.0),))]
CYLS = [("boom_cyl_l", "base.foot_left", "boom.lift_left"), ("boom_cyl_r", "base.foot_right", "boom.lift_right"),
        ("stick_cyl", "boom.crowd", "stick.tail")]


def r2(deg):
    t = math.radians(deg)
    return np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])


def mechanism(b, s):
    """The pin positions (in the plane) at boom angle b and stick angle s (degrees)."""
    rb = r2(b)
    tip = rb @ np.array([BOOM_LEN, 0.0])
    return {"O": np.zeros(2), "A": A, "B": rb @ B, "C": rb @ C, "T": tip, "D": tip + r2(b + s) @ D}


def cylinder_length(foot, head):
    """The closed-form length of a cylinder from its pins (the triangle's side)."""
    return float(np.linalg.norm(head - foot))


def start_rotation(foot, head):
    """`rotate=[(+Y, -90 deg), (+Z, phi)]` turns the cylinder's +z to the direction foot -> head
    (phi rounded to the degree; the solve finds the exact angle)."""
    u = head - foot
    alpha = math.degrees(math.atan2(u[1], u[0]))
    phi = round((alpha + 180.0 + 180.0) % 360.0 - 180.0)
    return [((0, 1, 0), -90.0), ((0, 0, 1), float(phi))], phi


def cylinder_frame(foot3, head3):
    """The cylinder's frame: origin at its clevis pin, z along the bore, x along the pins (+Z)."""
    u = (head3 - foot3) / np.linalg.norm(head3 - foot3)
    z = np.array([0.0, 0.0, 1.0])
    return np.column_stack([z, np.cross(u, z), u]), foot3


def instance_text(name, file, at=None, rotate=None, overrides=(), flexible=False):
    t = f'  instance {name} = {"assembly" if file.startswith("assemblies") else "part"}("{file[len("assemblies/"):] if file.startswith("assemblies") else "../" + file}")'
    if at is not None:
        t += f" at=({fmt(at[0])} mm, {fmt(at[1])} mm, {fmt(at[2])} mm)"
    if rotate:
        t += " rotate=[" + ", ".join(f"({ax}, {fmt(d)} deg)" for ax, d in rotate) + "]"
    if flexible:
        t += " flexible"
    if overrides:
        one = t + " { " + "; ".join(f"{k} = {fmt(v)} mm" for k, v in overrides) + " }"
        t = one if len(one) <= 100 else (t + " {\n" + "".join(f"    {k} = {fmt(v)} mm\n" for k, v in overrides)
                                         + "  }")
    return t + "\n"


DIG = mechanism(20.0, -100.0)
CYL_START = {}
for name, foot, head in CYLS:
    side = {"boom_cyl_l": CYL_GAP, "boom_cyl_r": -CYL_GAP, "stick_cyl": 0.0}[name]
    f, h = (DIG["A"], DIG["B"]) if name != "stick_cyl" else (DIG["C"], DIG["D"])
    _, phi = start_rotation(f, h)
    CYL_START[name] = (np.array([round(f[0]), round(f[1]), side]), phi)


def top_text():
    t = f"""pardl 0.2

assembly {CASE} "Excavator front: boom, stick and three cylinders" {{
  meta number="EX-1" revision="A"
  param boom_angle = 20 deg doc "The boom's angle above the base's +X, the driving value"
  param stick_angle = -100 deg doc "The stick's angle from the boom, the driving value"

  bom columns=[item, number, description, quantity, mass]

  instance layout = skeleton("../skeletons/excavator_layout.pdlprt")
"""
    t += instance_text("base", "parts/base.pdlprt")
    t += instance_text("boom", "parts/boom.pdlprt", rotate=[("+Z", 20)])
    tip = DIG["T"]
    t += instance_text("stick", "parts/stick.pdlprt", at=(round(tip[0]), round(tip[1]), 0), rotate=[("+Z", -80)])
    for name, *_rest, overrides, _ in LUGS:
        t += instance_text(name, "parts/bracket.pdlprt", overrides=overrides)
    for name, *_rest, overrides in PINS:
        t += instance_text(name, "parts/pin.pdlprt", overrides=overrides)
    t += instance_text("clamp", "parts/hose_clamp.pdlprt")
    for name, *_ in CYLS:
        at, phi = CYL_START[name]
        t += instance_text(name, CYL, at=at, rotate=[("+Y", -90), ("+Z", phi)], flexible=True)
    t += "\n  ground layout\n\n  mate base_on fastened(base.origin, layout.origin)\n"
    t += (f"  mate boom_hinge revolute(boom.pivot, base.boom_pivot) drive=boom_angle min={fmt(BOOM_MIN)} deg "
          f"max={fmt(BOOM_MAX)} deg\n")
    t += (f"  mate stick_hinge revolute(stick.pivot, boom.tip) drive=stick_angle min={fmt(STICK_MIN)} deg "
          f"max={fmt(STICK_MAX)} deg\n")
    for name, parent, conn, _, turn in LUGS:
        t += f"  mate {name}_on fastened({name}.origin, {parent}.{conn})" + (f" rotate={fmt(turn)} deg" if turn else "") + "\n"
    for name, parent, conn, _ in PINS:
        t += f"  mate {name}_on fastened({name}.center, {parent}.{conn})\n"
    t += "  mate clamp_on fastened(clamp.origin, boom.clamp_seat)\n"
    for name, foot, head in CYLS:
        t += f"  mate {name}_foot revolute({name}.clevis.pin, {foot})\n"
        t += f"  mate {name}_head revolute({name}.rod_eye.pin, {head})\n"
    hose = (f'd={fmt(HOSE["d"])} mm wall={fmt(HOSE["wall"])} mm bend={fmt(HOSE["bend"])} mm lead={fmt(HOSE["lead"])} mm '
            f'material="EN 853 2SN" density={fmt(HOSE["density"])} g/cm^3')
    t += f'\n  route cap_hose from=boom.port_cap to=stick_cyl.end_cap.port {hose} number="H-12-1" description="Hose DN12, cap side" kind=purchased\n'
    t += f'  route rod_hose from=boom.port_rod to=stick_cyl.gland.port via=[clamp.eye] {hose} number="H-12-2" description="Hose DN12, rod side" kind=purchased\n'
    lo, hi, n = SWEEP
    t += (f"\n  check eye_clear clearance(boom, stick_cyl.rod_eye) min={fmt(CLEAR_MIN)} mm over=stick_angle "
          f"from={fmt(lo)} deg to={fmt(hi)} deg steps={n}\n\n")
    t += "  config default dig { }\n"
    for name, b, s in CONFIGS[1:]:
        t += f"  config {name} {{ boom_angle = {fmt(b)} deg; stick_angle = {fmt(s)} deg }}\n"
    return t + "}\n"


TOP = top_text()


# --- the solution --------------------------------------------------------------------------------

def solve(b, s):
    """Every part instance's pose (by path), the cylinders' extensions and the assembly's mates."""
    m = mechanism(b, s)
    poses = {"layout": placement(), "base": placement(), "boom": (rot((0, 0, 1), b), np.zeros(3)),
             "stick": (rot((0, 0, 1), b + s), np.array([m["T"][0], m["T"][1], 0.0]))}
    files = {"base": ("parts/base.pdlprt", ()), "boom": ("parts/boom.pdlprt", ()),
             "stick": ("parts/stick.pdlprt", ())}
    fr = {n: frames_of(f) for n, (f, _) in files.items()}
    fr["layout"] = LAYOUT_FRAMES
    for name, parent, conn, overrides, turn in LUGS:
        files[name] = ("parts/bracket.pdlprt", overrides)
        fr[name] = frames_of("parts/bracket.pdlprt", overrides)
        poses[name] = pose_for(fr[name]["origin"], target(place(poses[parent], fr[parent][conn]), rotate=turn))
    for name, parent, conn, overrides in PINS:
        files[name] = ("parts/pin.pdlprt", overrides)
        fr[name] = frames_of("parts/pin.pdlprt", overrides)
        poses[name] = pose_for(fr[name]["center"], place(poses[parent], fr[parent][conn]))
    files["clamp"] = ("parts/hose_clamp.pdlprt", ())
    fr["clamp"] = frames_of("parts/hose_clamp.pdlprt")
    poses["clamp"] = pose_for(fr["clamp"]["origin"], place(poses["boom"], fr["boom"]["clamp_seat"]))
    ext = {}
    for name, foot, head in CYLS:
        f3 = place(poses[foot.split(".")[0]], fr[foot.split(".")[0]][foot.split(".")[1]])[0]
        h3 = place(poses[head.split(".")[0]], fr[head.split(".")[0]][head.split(".")[1]])[0]
        length = cylinder_length(f3[:2], h3[:2])
        # the triangle closure, by the pins in the plane
        pins = {"boom_cyl_l": ("A", "B"), "boom_cyl_r": ("A", "B"), "stick_cyl": ("C", "D")}[name]
        close(length, cylinder_length(m[pins[0]], m[pins[1]]), f"{name} length")
        assert abs(f3[2] - h3[2]) < 1e-9
        e = length - CLOSED
        assert 1.0 < e < STROKE - 1.0, (name, b, s, e)
        ext[name] = e
        cp = cylinder_frame(f3, h3)
        for part, p in cylinder_poses(e).items():
            poses[f"{name}.{part}"] = compose(cp, p)
        for part, file, overrides in CYL_PARTS:
            files[f"{name}.{part}"] = (file, overrides)
            fr[f"{name}.{part}"] = frames_of(file, overrides)
    return poses, files, fr, ext


def assembly(case, b, s):
    poses, files, fr, ext = solve(b, s)
    a = PAsm()
    for n in poses:
        a.add(n, fr[n], poses[n], grounded=(n == "layout"))
    a.mate("base_on", "fastened", "base.origin", "layout.origin")
    a.mate("boom_hinge", "revolute", "boom.pivot", "base.boom_pivot", drive={"angle": b},
           limits={"angle": (BOOM_MIN, BOOM_MAX)})
    a.mate("stick_hinge", "revolute", "stick.pivot", "boom.tip", drive={"angle": s},
           limits={"angle": (STICK_MIN, STICK_MAX)})
    for name, parent, conn, _, turn in LUGS:
        kw = {"rotate": turn} if turn else {}
        a.mate(f"{name}_on", "fastened", f"{name}.origin", f"{parent}.{conn}", **kw)
    for name, parent, conn, _ in PINS:
        a.mate(f"{name}_on", "fastened", f"{name}.center", f"{parent}.{conn}")
    a.mate("clamp_on", "fastened", "clamp.origin", "boom.clamp_seat")
    for name, foot, head in CYLS:
        p = name + "."
        a.mate(p + "cap_on", "fastened", p + "end_cap.inner", p + "barrel.bore")
        a.mate(p + "gland_on", "fastened", p + "gland.inner", p + "barrel.head")
        a.mate(p + "clevis_on", "fastened", p + "clevis.cap", p + "end_cap.mount")
        a.mate(p + "clevis_bushing_in", "fastened", p + "clevis_bushing.center", p + "clevis.pin")
        a.mate(p + "stroke_j", "slider", p + "rod.foot", p + "barrel.bore", limits={"distance": (0.0, STROKE)})
        a.mate(p + "piston_on", "fastened", p + "piston.seat", p + "rod.foot")
        a.mate(p + "eye_on", "fastened", p + "rod_eye.rod", p + "rod.tip")
        a.mate(p + "eye_bushing_in", "fastened", p + "eye_bushing.center", p + "rod_eye.pin")
        a.mate(f"{name}_foot", "revolute", f"{name}.clevis.pin", foot)
        a.mate(f"{name}_head", "revolute", f"{name}.rod_eye.pin", head)
    a.check(case, poses)
    return a, poses, files, fr, ext


def joints_of(a, poses, ext):
    out = {}
    for n, kind, *_ in a.mates:
        if kind in JOINTS:
            out[n] = {c: float(v) for c, v in a.coords(poses, n).items()}
    for name, e in ext.items():
        close(out[f"{name}.stroke_j"]["distance"], e, f"{name} extension")
    return out


# --- stacks ----------------------------------------------------------------------------------------

def stacks(poses, fr):
    """Every stack (`fasteners`) and its instances' poses, cylinder by cylinder, in statement order."""
    entries, inst = [], {}
    for cyl, *_ in CYLS:
        for sname, owner, far in CYL_STACKS:
            for k in range(1, 13):
                seat = place(poses[f"{cyl}.{owner}"], fr[f"{cyl}.{owner}"][f"seat.i{k}"])
                farf = place(poses[f"{cyl}.barrel"], fr[f"{cyl}.barrel"][far.split(".")[1]])
                f = float(np.dot(seat[0] - farf[0], seat[3]))   # depth along -z of the far connector's origin
                assert abs(f - FAR) < 1e-9, (cyl, sname, k, f)
                picked = pick(CASE, STACK, NEAR, f)
                cfg, v, h, mm, L, value = picked
                sp = stack_poses(seat, NEAR, f, h)
                prefix = f"{cyl}.{sname}.i{k}"
                for part, stem in (("bolt", STACK["bolt"]), ("washer1", STACK["washer"]),
                                   ("washer2", STACK["washer"]), ("nut", STACK["nut"])):
                    c = cfg if part == "bolt" else candidates(stem, STACK["size"])[0][0]
                    inst[f"{prefix}.{part}"] = ((std(stem), c), sp[part])
                entries.append({"name": f"{cyl}.{sname}", "instance": prefix, "seat": f"{cyl}.{owner}.seat.i{k}",
                                "bolt": {"file": std(STACK["bolt"]), "config": cfg},
                                "washer": {"file": std(STACK["washer"]), "config": "m12"},
                                "nut": {"file": std(STACK["nut"]), "config": "m12"},
                                "near_mm": NEAR, "far_mm": f, "grip_mm": f - NEAR, "length_mm": float(L),
                                "protrusion_mm": value})
    return entries, inst, picked


def register_library(picked):
    cfg, v, *_ = picked
    lib_file(STACK["bolt"], cfg, v, bolt_solid, bolt_bd)
    lib_file(STACK["washer"], "m12", candidates(STACK["washer"], "M12")[0][1], washer_solid, washer_bd)
    lib_file(STACK["nut"], "m12", candidates(STACK["nut"], "M12")[0][1], nut_solid, nut_bd)


# --- routes ----------------------------------------------------------------------------------------

def route_points(poses, fr):
    out = {}
    lead = HOSE["lead"]
    for name, start, via, end in (("cap_hose", "boom.port_cap", [], "stick_cyl.end_cap.port"),
                                  ("rod_hose", "boom.port_rod", ["clamp.eye"], "stick_cyl.gland.port")):
        def at(ref):
            inst, conn = ref.rsplit(".", 1)
            return place(poses[inst], fr[inst][conn])
        s, e = at(start), at(end)
        out[name] = path(s[0], s[3], [at(v)[0] for v in via], e[0], e[3], lead)
    return out


GL_R = np.polynomial.legendre.leggauss(8)
GL_PHI = np.polynomial.legendre.leggauss(24)
N_PSI = 32


def tube_moments(points, r_bend, d, wall):
    """Volume, first and second moments of a tube swept along the rounded path: straight pieces in
    closed form, arcs by quadrature (Gauss in the radius and along the arc, the trapezoid rule around
    the section, which is exact for its trigonometric polynomials)."""
    ro, ri = d / 2, d / 2 - wall
    area = math.pi * (ro * ro - ri * ri)
    iy = math.pi * (ro ** 4 - ri ** 4) / 4          # the section's second moment about a diameter
    p = [np.asarray(q, float) for q in points]
    legs = [p[i + 1] - p[i] for i in range(len(p) - 1)]
    units = [v / np.linalg.norm(v) for v in legs]
    t = [0.0]
    arcs = []
    for i in range(1, len(p) - 1):
        u, w = units[i - 1], units[i]
        th = math.acos(max(-1.0, min(1.0, float(u @ w))))
        if th < 1e-12:
            t.append(0.0)
            continue
        ti = r_bend * math.tan(th / 2)
        t.append(ti)
        s0 = p[i] - ti * u
        inward = w - (w @ u) * u
        inward /= np.linalg.norm(inward)
        centre = s0 + r_bend * inward
        e1 = (s0 - centre) / r_bend
        e2 = u
        n = np.cross(e1, e2)
        assert np.allclose(centre + r_bend * (math.cos(th) * e1 + math.sin(th) * e2), p[i] + ti * w, atol=1e-9)
        arcs.append((centre, e1, e2, n, th))
    t.append(0.0)
    v, first, second, length = 0.0, np.zeros(3), np.zeros((3, 3)), 0.0
    for i, leg in enumerate(legs):
        a0 = p[i] + t[i] * units[i]
        a1 = p[i + 1] - t[i + 1] * units[i]
        ln = float(np.linalg.norm(a1 - a0))
        length += ln
        if ln < 1e-12:
            continue
        w = units[i]
        c = (a0 + a1) / 2
        vol = area * ln
        sig = iy * ln * (np.eye(3) - np.outer(w, w)) + vol * ln * ln / 12 * np.outer(w, w)
        v += vol
        first += vol * c
        second += sig + vol * np.outer(c, c)
    rr = (ro - ri) / 2 * GL_R[0] + (ro + ri) / 2
    wr = (ro - ri) / 2 * GL_R[1]
    psis = 2 * math.pi * np.arange(N_PSI) / N_PSI
    for centre, e1, e2, n, th in arcs:
        length += r_bend * th
        phis = th / 2 * GL_PHI[0] + th / 2
        wp = th / 2 * GL_PHI[1]
        for phi, wphi in zip(phis, wp):
            radial = math.cos(phi) * e1 + math.sin(phi) * e2
            for rho, wrho in zip(rr, wr):
                for psi in psis:
                    q = centre + (r_bend + rho * math.cos(psi)) * radial + rho * math.sin(psi) * n
                    jac = (r_bend + rho * math.cos(psi)) * rho
                    wt = wphi * wrho * (2 * math.pi / N_PSI) * jac
                    v += wt
                    first += wt * q
                    second += wt * np.outer(q, q)
    return v, first, second, length


def route_props(points):
    v, first, second, length = tube_moments(points, HOSE["bend"], HOSE["d"], HOSE["wall"])
    ro, ri = HOSE["d"] / 2, HOSE["d"] / 2 - HOSE["wall"]
    area = math.pi * (ro * ro - ri * ri)
    close(length, centreline(points, HOSE["bend"]), "route length")
    close(v, area * length, "route volume", 1e-12)
    c = first / v
    sc = second - v * np.outer(c, c)
    return v, c, np.trace(sc) * np.eye(3) - sc, length


def route_bd(points):
    w = bd.FilletPolyline(*[tuple(map(float, q)) for q in points], radius=HOSE["bend"])
    z = points[1] - points[0]
    plane = bd.Plane(origin=tuple(map(float, points[0])), z_dir=tuple(map(float, z)))
    section = plane * bd.Circle(HOSE["d"] / 2) - plane * bd.Circle(HOSE["d"] / 2 - HOSE["wall"])
    return bd.sweep(section, path=w)


# --- part properties -------------------------------------------------------------------------------

PROPS = {}


def props(key, overrides=()):
    """(V, centroid, J) of a file under overrides, checked once against its build123d model."""
    k = (key, tuple(overrides))
    if k not in PROPS:
        f = FILES[key]
        p = {**f["params"], **dict(overrides)}
        v, c, j = solid_props(f["solid"](p))
        m = f["bd"](p)
        close(m.volume, v, f"{key} {overrides} volume", 1e-9)
        assert np.allclose(np.array(tuple(m.center())), c, atol=1e-6), (key, tuple(m.center()), c)
        PROPS[k] = (v, c, j, m)
    return PROPS[k]


def density(key):
    return FILES[key]["material"][1] * G_CM3


# --- mass properties -------------------------------------------------------------------------------

def bodies(poses, files, lib):
    """(path, key, overrides, pose) of every body."""
    out = []
    for path, (file, overrides) in files.items():
        out.append((path, file, overrides, poses[path]))
    for path, (key, pose) in lib.items():
        out.append((path, key, (), pose))
    return out


def mass_props(body_list, routes):
    parts = []
    for path, key, overrides, (r, t) in body_list:
        v, c, j, _ = props(key, overrides)
        rho = density(key)
        parts.append((rho * v, r @ c + t, r @ (rho * j) @ r.T))
    for name, pts in routes.items():
        v, c, j, _ = route_props(pts)
        rho = HOSE["density"] * G_CM3
        parts.append((rho * v, c, rho * j))
    total = sum(p[0] for p in parts)
    centre = sum(p[0] * p[1] for p in parts) / total
    inertia = np.zeros((3, 3))
    for m, cw, iw in parts:
        dd = cw - centre
        inertia += iw + m * (np.dot(dd, dd) * np.eye(3) - np.outer(dd, dd))
    moments, axes = principal(inertia)
    clean = lambda x: [0.0 if abs(float(q)) < 1e-12 else float(q) for q in x]  # noqa: E731
    return {"mass_kg": float(total), "center_of_mass_mm": clean(centre),
            "inertia_kg_mm2": [clean(row) for row in inertia],
            "principal_moments_kg_mm2": clean(moments), "principal_axes": [clean(x) for x in axes],
            "warnings": []}


def bd_location(pose):
    r, t = pose
    return bd.Location(bd.Plane(origin=tuple(map(float, t)), x_dir=tuple(map(float, r[:, 0])),
                                z_dir=tuple(map(float, r[:, 2]))))


def corners_box(key, overrides, pose):
    """The placed body's box in closed form: the extreme points of its primitives that add."""
    f = FILES[key]
    p = {**f["params"], **dict(overrides)}
    r, t = pose
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for sign, q in f["solid"](p):
        if sign < 0:
            continue
        if q[0] == "box":
            pts = [np.array([x, y, z]) for x in (q[1][0], q[2][0]) for y in (q[1][1], q[2][1]) for z in (q[1][2], q[2][2])]
            pts = [r @ x + t for x in pts]
            lo, hi = np.minimum(lo, np.min(pts, axis=0)), np.maximum(hi, np.max(pts, axis=0))
        elif q[0] == "cyl":
            _, axis, centre, rad, h = q
            a = r[:, {"x": 0, "y": 1, "z": 2}[axis]]
            c = r @ np.asarray(centre, float) + t
            ends = [c - h / 2 * a, c + h / 2 * a]
            ext = rad * np.sqrt(np.maximum(0.0, 1 - a * a))
            lo = np.minimum(lo, np.minimum(*ends) - ext)
            hi = np.maximum(hi, np.maximum(*ends) + ext)
        else:  # hex prism: its twelve corners
            _, centre, s, h = q
            e = s / math.sqrt(3)
            pts = [np.asarray(centre, float) + np.array([e * math.cos(k * math.pi / 3), e * math.sin(k * math.pi / 3), z])
                   for k in range(6) for z in (0.0, h)]
            pts = [r @ x + t for x in pts]
            lo, hi = np.minimum(lo, np.min(pts, axis=0)), np.maximum(hi, np.max(pts, axis=0))
    return lo, hi


def bd_check(case, body_list, routes, got):
    """The placed build123d solids: their bounding box against the closed form (the hoses apart, whose
    boxes are measured on their sweeps), their combined centre of mass against the expected one."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    mass, first = 0.0, np.zeros(3)
    for path, key, overrides, pose in body_list:
        _, _, _, model = props(key, overrides)
        placed = model.moved(bd_location(pose))
        bb = placed.bounding_box(optimal=True)
        blo, bhi = corners_box(key, overrides, pose)
        assert np.allclose([bb.min.X, bb.min.Y, bb.min.Z], blo, atol=1e-5), (path, bb, blo)
        assert np.allclose([bb.max.X, bb.max.Y, bb.max.Z], bhi, atol=1e-5), (path, bb, bhi)
        lo, hi = np.minimum(lo, blo), np.maximum(hi, bhi)
        m = density(key) * placed.volume
        mass += m
        first += m * np.array(tuple(placed.center()))
    for name, pts in routes.items():
        sw = route_bd(pts)
        v, c, _, _ = route_props(pts)
        close(sw.volume, v, f"{name} volume", 1e-6)
        assert np.allclose(np.array(tuple(sw.center())), c, atol=1e-4), (name, tuple(sw.center()), c)
        bb = sw.bounding_box(optimal=True)
        lo = np.minimum(lo, [bb.min.X, bb.min.Y, bb.min.Z])
        hi = np.maximum(hi, [bb.max.X, bb.max.Y, bb.max.Z])
        m = HOSE["density"] * G_CM3 * sw.volume
        mass += m
        first += m * np.array(tuple(sw.center()))
    close(mass, got["mass_kg"], f"{case} mass", 1e-6)
    assert np.allclose(first / mass, got["center_of_mass_mm"], atol=1e-5), (first / mass, got["center_of_mass_mm"])
    return lo, hi


# --- the BOM ---------------------------------------------------------------------------------------

def mass_kg(key, overrides=()):
    v, *_ = props(key, overrides)
    return density(key) * v


def part_line(key, overrides, quantity):
    f = FILES[key]
    file, config = key if isinstance(key, tuple) else (key, None)
    return {"item": None, "quantity": quantity, "kind": f["meta"]["kind"], "file": file, "config": config,
            "overrides": {k: v for k, v in sorted(overrides)}, "mirrored": False, "machined": [],
            "number": f["meta"]["number"], "revision": f["meta"]["revision"], "description": f["description"],
            "material": f["material"][0], "mass_kg": mass_kg(key, overrides), "length_mm": None, "vendor": None,
            "vendor_number": None}


def cylinder_members(lib_cfg):
    """The cylinder level's members in source order: its part instances, then the stacks' parts."""
    out = [(file, overrides) for _, file, overrides in CYL_PARTS]
    for _ in CYL_STACKS:
        for _k in range(12):
            out += [((std(STACK["bolt"]), lib_cfg), ()), ((std(STACK["washer"]), "m12"), ()),
                    ((std(STACK["washer"]), "m12"), ()), ((std(STACK["nut"]), "m12"), ())]
    return out


def group(members):
    order, qty = [], {}
    for k in members:
        if k not in qty:
            order.append(k)
            qty[k] = 0
        qty[k] += 1
    return order, qty


def number(lines):
    for i, ln in enumerate(lines, 1):
        ln["item"] = i
    return lines


def boms(config, lib_cfg, routes):
    cyl_order, cyl_qty = group(cylinder_members(lib_cfg))
    cyl_lines = number([part_line(k, o, cyl_qty[(k, o)]) for k, o in cyl_order])
    cyl_mass = sum(ln["mass_kg"] * ln["quantity"] for ln in cyl_lines)
    top = [("parts/base.pdlprt", ()), ("parts/boom.pdlprt", ()), ("parts/stick.pdlprt", ())]
    top += [("parts/bracket.pdlprt", o) for _, _, _, o, _ in LUGS]
    top += [("parts/pin.pdlprt", o) for _, _, _, o in PINS]
    top += [("parts/hose_clamp.pdlprt", ())]
    order, qty = group(top)
    lines = [part_line(k, o, qty[(k, o)]) for k, o in order]
    cyl = {"item": None, "quantity": len(CYLS), "kind": "made", "file": CYL, "config": None, "overrides": {},
           "mirrored": False, "machined": [], "number": CYL_META["number"], "revision": None,
           "description": CYL_DESCRIPTION, "material": None, "mass_kg": cyl_mass, "length_mm": None,
           "vendor": None, "vendor_number": None}
    hoses = []
    for name, num, desc in (("cap_hose", "H-12-1", "Hose DN12, cap side"), ("rod_hose", "H-12-2", "Hose DN12, rod side")):
        v, _, _, length = route_props(routes[name])
        hoses.append({"item": None, "quantity": 1, "kind": "purchased", "file": ASM, "config": None, "overrides": {},
                      "mirrored": False, "machined": [], "number": num, "revision": None, "description": desc,
                      "material": "EN 853 2SN", "mass_kg": HOSE["density"] * G_CM3 * v, "length_mm": length,
                      "vendor": None, "vendor_number": None})
    indented = number(lines + [dict(cyl, lines=cyl_lines)] + hoses)
    flat_lines = [dict(ln) for ln in lines]
    for ln in cyl_lines:
        flat_lines.append(dict(ln, quantity=ln["quantity"] * len(CYLS)))
    flat = number(flat_lines + [dict(h) for h in hoses])
    doc = {"format": "0.2", "assembly": ASM, "config": config, "structure": "indented",
           "numbering": "first_appearance", "columns": ["item", "number", "description", "quantity", "mass"]}
    return {"indented": dict(doc, lines=indented), "flat": dict(doc, structure="flat", lines=flat)}


def check_flat(flat, files, lib):
    """Flat quantities against a count of the placed part instances by file."""
    placed = {}
    for path, (file, overrides) in files.items():
        placed[(file, None, tuple(sorted(overrides)))] = placed.get((file, None, tuple(sorted(overrides))), 0) + 1
    for path, (key, _) in lib.items():
        placed[(key[0], key[1], ())] = placed.get((key[0], key[1], ()), 0) + 1
    got = {}
    for ln in flat["lines"]:
        if ln["file"] == ASM:
            continue
        k = (ln["file"], ln["config"], tuple(sorted(ln["overrides"].items())))
        got[k] = got.get(k, 0) + ln["quantity"]
    assert got == placed, (got, placed)


# --- the clearance sweep -------------------------------------------------------------------------

def eye_gap(b, s):
    """The rod eye's distance to the boom: its outer circle against the boom's rectangle, both in the
    boom's frame (the eye and the boom overlap across the plane, so the distance is planar)."""
    m = mechanism(b, s)
    d = r2(-b) @ m["D"]
    dx = max(BOOM_LO[0] - d[0], 0.0, d[0] - BOOM_HI[0])
    dy = max(BOOM_LO[1] - d[1], 0.0, d[1] - BOOM_HI[1])
    gap = math.hypot(dx, dy) - EYE_R
    assert dx > 0 or dy > 0
    return gap


def clearance(case, b):
    lo, hi, n = SWEEP
    values = [lo + (hi - lo) * k / n for k in range(n + 1)]
    gaps = [eye_gap(b, s) for s in values]
    k_min = min(range(n + 1), key=lambda k: gaps[k])
    assert sorted(gaps)[1] - gaps[k_min] > 1e-3, "the smallest gap is not at one step alone"
    boom_model = props("parts/boom.pdlprt")[3]
    eye_model = props("parts/rod_eye.pdlprt")[3]
    for s, g in zip(values, gaps):
        poses, *_ = solve(b, s)
        dist = boom_model.moved(bd_location(poses["boom"])).distance_to(
            eye_model.moved(bd_location(poses["stick_cyl.rod_eye"])))
        close(dist, g, f"gap at stick angle {s}", 1e-7)
    return {"name": "eye_clear", "kind": "clearance", "ok": gaps[k_min] >= CLEAR_MIN, "min_mm": CLEAR_MIN,
            "distance_mm": gaps[k_min], "step": k_min, "between": ["boom", "stick_cyl.rod_eye"]}, values[k_min]


# --- the case --------------------------------------------------------------------------------------

def result(b, s, first=False):
    a, poses, files, fr, ext = assembly(CASE, b, s)
    entries, lib, picked = stacks(poses, fr)
    register_library(picked)
    routes = route_points(poses, fr)
    for name, pts in routes.items():
        centreline(pts, HOSE["bend"])   # raises where the spec gives E6402
    if first:
        dof, per = a.freedom(poses)
        red = a.redundant(poses)
        assert dof == 0 and not per and not red, (dof, per, red)
    inst = {}
    for path, (file, _) in files.items():
        inst[path] = {"file": file, "config": None, **as_json(poses[path])}
    inst["layout"] = {"file": "skeletons/excavator_layout.pdlprt", "config": None, **as_json(placement())}
    for name, *_ in CYLS:
        at, phi = CYL_START[name]
        inst[name] = {"file": CYL, "config": None,
                      **as_json(placement([((0, 1, 0), -90.0), ((0, 0, 1), float(phi))], at))}
    for path, ((file, config), pose) in lib.items():
        inst[path] = {"file": file, "config": config, **as_json(pose)}
    for name in routes:
        inst[name] = {"file": ASM, "config": None, **as_json(placement())}
    body_list = bodies(poses, files, lib)
    mp = mass_props(body_list, routes)
    out = {"instances": inst, "joints": joints_of(a, poses, ext), "active": a.active(poses)}
    extra = {"mass": mp, "routes": routes, "fasteners": entries, "files": files, "lib": lib,
             "bodies": body_list, "picked": picked, "ext": ext}
    return out, extra


def main():
    configs, extras = {}, {}
    for name, b, s in CONFIGS:
        configs[name], extras[name] = result(b, s, first=(name == "dig"))
    dig = configs["dig"]
    ex = extras["dig"]
    leaves = [p for p, v in dig["instances"].items()
              if not v["file"].startswith("assemblies/cylinder") and not v["file"].startswith("skeletons")]
    assert len(leaves) >= 300, len(leaves)
    lib_cfg = ex["picked"][0]
    assert lib_cfg == "m12x80" and ex["picked"][4] == 80
    # the bounding box and combined centre of mass, against build123d, in every pose
    boxes = {}
    for name, *_ in CONFIGS:
        boxes[name] = bd_check(f"{CASE} {name}", extras[name]["bodies"], extras[name]["routes"], extras[name]["mass"])
    bom = {}
    for name, *_ in CONFIGS:
        bom[name] = boms(name, lib_cfg, extras[name]["routes"])
        check_flat(bom[name]["flat"], extras[name]["files"], extras[name]["lib"])
    check, at = clearance(CASE, 20.0)
    assert check["ok"]
    volumes = {}
    for path, key, overrides, _ in ex["bodies"]:
        volumes[path] = props(key, overrides)[0]
    for name, pts in ex["routes"].items():
        volumes[name] = route_props(pts)[0]
    routes = {n: [{"name": r, "length_mm": route_props(pts)[3], "points_mm": [list(map(float, q)) for q in pts]}
                  for r, pts in extras[n]["routes"].items()] for n, *_ in CONFIGS}
    lo, hi = boxes["dig"]
    e = ex["ext"]
    expected = {
        "note": "The excavator reference model: an original, parametric, simplified excavator front. A "
                "skeleton lays out the pivots, the boom's and stick's lengths and the cylinders' offset; "
                "the base, boom and stick read it. Two boom cylinders and a stick cylinder are flexible "
                "instances of one hydraulic cylinder (barrel, end cap, gland, clevis, rod, piston, rod "
                "eye, two bushings, and 24 ISO 4017 M12x80 bolts with ISO 7089 washers and ISO 4032 nuts "
                "on the end-cap and gland bolt circles, grip 60 mm, protrusion 4.2 mm); their sliders are "
                "free, and the boom angle and the stick angle drive the mechanism: each cylinder's length "
                "is the side of a triangle of pivots, so its extension is that length less 1150 mm "
                f"(dig: {e['boom_cyl_l']:.1f} mm for the boom cylinders, {e['stick_cyl']:.1f} mm for the "
                "stick cylinder). Six grease pins, four lugs and a hose clamp are fastened to the base, "
                "boom and stick; two hoses run from the boom to the stick cylinder's ports. `eye_clear` "
                "sweeps the stick from -130 to -45 deg in 17 steps and measures the stick cylinder's rod "
                f"eye against the boom: {check['distance_mm']:.1f} mm at step {check['step']} "
                f"({at:g} deg), above its 150 mm. The dig pose's bounding box is "
                f"[{lo[0]:.1f}, {lo[1]:.1f}, {lo[2]:.1f}] to [{hi[0]:.1f}, {hi[1]:.1f}, {hi[2]:.1f}] mm. "
                f"{len(leaves)} leaf instances. `dig` (the default), `reach` and `raised` are poses.",
        "codes": [],
        "fails": False,
        "dof": 0,
        "info": [],
        **dig,
        "volumes_mm3": volumes,
        "poses": [n for n, *_ in CONFIGS],
        "configs": configs,
        "fasteners": {"dig": ex["fasteners"]},
        "routes": routes,
        "bom": bom,
        "mass_properties": {n: extras[n]["mass"] for n, *_ in CONFIGS},
        "checks": {"dig": [check]},
    }
    files = {p: f["text"] for p, f in FILES.items() if isinstance(p, str)}
    files["skeletons/excavator_layout.pdlprt"] = LAYOUT
    files[CYL] = CYLINDER
    files[ASM] = TOP
    bundle(CASE, files, ASM, expected)


if __name__ == "__main__":
    main()
