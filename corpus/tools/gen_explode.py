"""Exploded-view cases (spec/assembly.md § Exploded views, draft; issue #45). Writes `asm_explode_*`
and `asm_err_explode_*`. Needs numpy.

    python3 corpus/tools/gen_explode.py

Each step's displacements are computed from the solved poses with the spec's formula and checked by
a second method: an `along=` displacement is parallel to its direction with the step's length; a
`radial=` displacement, recomputed in a frame whose z is the line, keeps the instance's position
along the line and moves its origin exactly `distance` further from it.
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT  # noqa: E402
from gen_assemblies import bundle  # noqa: E402
from gen_joints import BARREL, BARREL_FRAMES, EYE, EYE_FRAMES, ROD, cylinder_assembly  # noqa: E402
from gen_mates import place, pose_for  # noqa: E402
from gen_patterns import (BLOCK, BLOCK_FRAMES, BOLT, BOLT_FRAMES, FLANGE, FLANGE_FRAMES, PIN,  # noqa: E402
                          PIN_FRAMES, WASHER, WASHER_FRAMES, follow, placement, target)

TOL = 1e-9


def clean(v):
    """Round away float noise below the comparison tolerance (keeps JSON stable across numpy)."""
    return [0.0 if abs(x) < 1e-12 else float(x) for x in v]


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    assert n > 0
    return v / n


def along(origins, moved, direction, distance):
    d = unit(direction)
    out = {}
    for name in moved:
        disp = distance * d
        # second method: parallel to the direction, with the step's length
        assert np.linalg.norm(np.cross(disp, d)) < TOL and abs(np.dot(disp, d) - distance) < TOL
        out[name] = disp
    return out


def radial(origins, moved, point, direction, distance, case):
    p, d = np.asarray(point, float), unit(direction)
    # an orthonormal frame with z along the line, for the second method
    helper = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = unit(np.cross(d, helper))
    e2 = np.cross(d, e1)
    out = {}
    for name in moved:
        o = np.asarray(origins[name], float)
        w = o - p - np.dot(o - p, d) * d
        if np.linalg.norm(w) <= TOL:
            sys.exit(f"{case}: {name}'s origin lies on the line")
        disp = distance * w / np.linalg.norm(w)
        # second method: in the line's own frame the move is purely in its xy plane, away from it
        local = np.array([np.dot(o - p, e1), np.dot(o - p, e2), np.dot(o - p, d)])
        r = math.hypot(local[0], local[1])
        moved_local = np.array([local[0] * (r + distance) / r, local[1] * (r + distance) / r, local[2]])
        back = moved_local[0] * e1 + moved_local[1] * e2 + moved_local[2] * d + p
        assert np.max(np.abs((o + disp) - back)) < TOL, (case, name)
        out[name] = disp
    return out


def view(steps, case):
    """steps: list of {name: displacement}. Returns the expected JSON of the view."""
    total = {}
    for step in steps:
        for name, disp in step.items():
            total[name] = total.get(name, np.zeros(3)) + disp
    return {"steps": [{n: clean(v) for n, v in step.items()} for step in steps],
            "total": {n: clean(v) for n, v in total.items()}}


# --- 1. asm_explode_cylinder: along a direction and along lines of the solved pose ---------------

CYLINDER = """pardl 0.2

assembly asm_explode_cylinder "Barrel, rod and eye, taken apart" {
  param stroke = 300 mm
  param extension = 120 mm doc "Rod extension, the driving value"
  param eye_turn = 90 deg

  instance barrel = part("../parts/barrel.pdlprt")
  instance rod = part("../parts/rod.pdlprt") at=(2 mm, -1 mm, 100 mm) rotate=[(+Z, 10 deg)]
  instance eye = part("../parts/eye.pdlprt") at=(0 mm, 3 mm, 380 mm) rotate=[(+Z, 80 deg)]

  ground barrel

  mate rod_in slider(rod.foot, barrel.bore) drive=extension min=0 mm max=stroke
  mate eye_rot revolute(eye.thread, rod.tip) drive=eye_turn

  config default retracted { extension = 0 mm }
  config extended { extension = stroke }
  config side { eye_turn = 0 deg }

  explode service {
    step move=[eye] along=eye.thread.x distance=50 mm
    step move=[rod, eye, rod] along=barrel.bore.z distance=2 * extension + 100 mm
    step move=[eye] along=(1, 1, 0) distance=20 mm
  }
  explode lift {
    step move=[eye, rod] along=-Z distance=10 mm
  }
  explode none { }
}
"""


def cylinder_views(extension, eye_turn):
    a, poses = cylinder_assembly(extension, eye_turn)
    origins = {n: poses[n][1] for n in poses}
    eye_thread = place(poses["eye"], EYE_FRAMES["thread"])
    bore = place(poses["barrel"], BARREL_FRAMES["bore"])
    case = "asm_explode_cylinder"
    service = view([
        along(origins, ["eye"], eye_thread[1], 50.0),
        along(origins, ["rod", "eye"], bore[3], 2 * extension + 100.0),
        along(origins, ["eye"], (1, 1, 0), 20.0),
    ], case)
    lift = view([along(origins, ["eye", "rod"], (0, 0, -1), 10.0)], case)
    return {"service": service, "lift": lift, "none": view([], case)}


def explode_cylinder():
    case = "asm_explode_cylinder"
    base = cylinder_views(0.0, 90.0)    # `retracted`, the default configuration
    configs = {"extended": cylinder_views(300.0, 90.0), "side": cylinder_views(120.0, 0.0)}
    # the eye's x axis turns with eye_turn: `side` moves it along another direction than `retracted`
    assert base["service"]["steps"][0]["eye"] != configs["side"]["service"]["steps"][0]["eye"]
    expected = {
        "note": "The cylinder of asm_cylinder_basic with three exploded views. `service` moves the eye "
                "along its own x axis, then the rod and the eye (named twice, moved once) along the "
                "barrel's bore by a distance that depends on `extension`, then the eye along (1, 1, 0); "
                "`lift` moves two instances along -Z; `none` has no steps. Directions are taken in the "
                "solved pose of each configuration, so `side` (eye_turn = 0) moves the eye along "
                "another direction than the default `retracted`.",
        "codes": [],
        "info": ["I6203"],
        "fails": False,
        "explode": base,
        "explode_configs": configs,
    }
    bundle(case, {"parts/barrel.pdlprt": BARREL, "parts/rod.pdlprt": ROD, "parts/eye.pdlprt": EYE,
                  f"assemblies/{case}.pdlasm": CYLINDER}, f"assemblies/{case}.pdlasm", expected)


# --- 2. asm_explode_flange: patterns, copies and radial steps -------------------------------------

FLANGE_ASM = """pardl 0.2

assembly asm_explode_flange "Bolted flange and block, taken apart" {
  instance plate = part("../parts/flange.pdlprt") at=(0 mm, 0 mm, 100 mm) rotate=[(+X, 20 deg)]
  instance washer = part("../parts/washer.pdlprt")
  instance bolt = part("../parts/bolt.pdlprt")
  instance block = part("../parts/block.pdlprt") at=(200 mm, 0 mm, 0 mm) rotate=[(+Z, 30 deg)]
  instance stud = part("../parts/pin.pdlprt")
  instance side_pin = part("../parts/pin.pdlprt")

  ground plate
  ground block

  mate washer_on fastened(washer.bottom, plate.seat.i1)
  mate bolt_in fastened(bolt.under_head, washer.top) rotate=30 deg
  mate stud_in fastened(stud.end, block.v4.m1.m1)
  mate side_in fastened(side_pin.end, block.side.m1) rotate=90 deg

  pattern bolts of=[washer, bolt] follow=plate.seat skip=[4]
  pattern studs of=[stud] follow=block.v4
  pattern side_pins of=[side_pin] follow=block.side

  explode service {
    step move=[bolts] along=plate.origin distance=60 mm
    step move=[bolts.i3] radial=plate.origin distance=15 mm
    step move=[studs, stud, studs.i2.stud] radial=block.origin.z distance=10 mm
    step move=[side_pins.i2.side_pin] radial=block.side.m1.x distance=5 mm
    step move=[block] along=block.side.m1.z distance=30 mm
  }
}
"""


def flange_poses():
    """The solved poses of asm_bolted_flange's instances, copies included."""
    flange = placement([((1, 0, 0), 20)], (0, 0, 100))
    block = placement([((0, 0, 1), 30)], (200, 0, 0))
    poses = {"plate": flange, "block": block}
    poses["washer"] = pose_for(WASHER_FRAMES["bottom"], place(flange, FLANGE_FRAMES["seat.i1"]))
    poses["bolt"] = pose_for(BOLT_FRAMES["under_head"],
                             target(place(poses["washer"], WASHER_FRAMES["top"]), rotate=30))
    poses["stud"] = pose_for(PIN_FRAMES["end"], place(block, BLOCK_FRAMES["v4.m1.m1"]))
    poses["side_pin"] = pose_for(PIN_FRAMES["end"], target(place(block, BLOCK_FRAMES["side.m1"]), rotate=90))
    members = {}

    def copies(pattern, seeds, part, frames, conn, order, skip=()):
        f1 = place(poses[part], frames[f"{conn}.{order[0]}"])
        members[pattern] = list(seeds)
        for k, suffix in enumerate(order, start=1):
            if k == 1 or k in skip:
                continue
            fk = place(poses[part], frames[f"{conn}.{suffix}"])
            for s in seeds:
                poses[f"{pattern}.i{k}.{s}"] = follow(poses[s], f1, fk)
                members[pattern].append(f"{pattern}.i{k}.{s}")

    copies("bolts", ["washer", "bolt"], "plate", FLANGE_FRAMES, "seat", [f"i{k}" for k in range(1, 7)], skip=(4,))
    copies("studs", ["stud"], "block", BLOCK_FRAMES, "v4", ["m1.m1", "m1.m2", "m2.m1", "m2.m2"])
    copies("side_pins", ["side_pin"], "block", BLOCK_FRAMES, "side", ["m1", "m2"])
    # cross-check against the independently generated asm_bolted_flange
    with open(os.path.join(ROOT, "asm_bolted_flange", "expected.json")) as fh:
        ref = json.load(fh)["instances"]
    assert set(ref) == set(poses), sorted(set(ref) ^ set(poses))
    for name, pose in poses.items():
        assert np.max(np.abs(np.asarray(ref[name]["origin_mm"]) - pose[1])) < TOL, name
        assert np.max(np.abs(np.asarray(ref[name]["z"]) - pose[0][:, 2])) < TOL, name
    return poses, members


def explode_flange():
    case = "asm_explode_flange"
    poses, members = flange_poses()
    origins = {n: p[1] for n, p in poses.items()}
    plate = place(poses["plate"], FLANGE_FRAMES["origin"])
    block = place(poses["block"], BLOCK_FRAMES["origin"])
    side1 = place(poses["block"], BLOCK_FRAMES["side.m1"])
    assert members["bolts"] == ["washer", "bolt", "bolts.i2.washer", "bolts.i2.bolt", "bolts.i3.washer",
                                "bolts.i3.bolt", "bolts.i5.washer", "bolts.i5.bolt", "bolts.i6.washer",
                                "bolts.i6.bolt"]
    steps = [
        along(origins, members["bolts"], plate[3], 60.0),
        radial(origins, ["bolts.i3.washer", "bolts.i3.bolt"], plate[0], plate[3], 15.0, case),
        radial(origins, members["studs"], block[0], block[3], 10.0, case),
        radial(origins, ["side_pins.i2.side_pin"], side1[0], side1[1], 5.0, case),
        along(origins, ["block"], side1[3], 30.0),
    ]
    # a washer and its bolt sit on one hole axis, parallel to the plate's: they move together
    assert np.max(np.abs(steps[1]["bolts.i3.washer"] - steps[1]["bolts.i3.bolt"])) < TOL
    # the four studs move in four different directions
    assert len({tuple(np.round(v, 6)) for v in steps[2].values()}) == 4
    expected = {
        "note": "The bolted flange and block of asm_bolted_flange with one exploded view. Naming the "
                "pattern `bolts` moves its seeds and every copy along the plate's axis; `bolts.i3` "
                "moves the washer and bolt of the third hole away from that axis; the studs, named as "
                "a pattern, as the seed and as a copy, each move once, away from the block's axis in "
                "four directions; the second side pin moves away from the line of the first side "
                "hole's x axis; the block moves along that hole's axis (patterns of a moved instance "
                "do not follow it). Radial steps measure from each instance's origin.",
        "codes": [],
        "fails": False,
        "explode": {"service": view(steps, case)},
        "explode_configs": {},
    }
    bundle(case, {"parts/flange.pdlprt": FLANGE, "parts/washer.pdlprt": WASHER, "parts/bolt.pdlprt": BOLT,
                  "parts/block.pdlprt": BLOCK, "parts/pin.pdlprt": PIN, f"assemblies/{case}.pdlasm": FLANGE_ASM},
           f"assemblies/{case}.pdlasm", expected)


# --- 3. invalid views ----------------------------------------------------------------------------

def invalid_cylinder(case, views, codes, note):
    text = f"""pardl 0.2

assembly {case} "Invalid" {{
  instance barrel = part("../parts/barrel.pdlprt")
  instance rod = part("../parts/rod.pdlprt") at=(0 mm, 0 mm, 20 mm)

  ground barrel

  mate rod_in fastened(rod.foot, barrel.bore) offset=(0 mm, 0 mm, 20 mm)

{views}}}
"""
    bundle(case, {"parts/barrel.pdlprt": BARREL, "parts/rod.pdlprt": ROD, f"assemblies/{case}.pdlasm": text},
           f"assemblies/{case}.pdlasm", {"codes": codes, "fails": True, "note": note})


def invalid():
    cases = [
        ("asm_err_explode_unknown", "  explode service {\n    step move=[piston] along=+Z distance=10 mm\n  }\n",
         ["E6001"], "`move=` names an instance the assembly does not have."),
        ("asm_err_explode_both",
         "  explode service {\n    step move=[rod] along=+Z radial=barrel.bore distance=10 mm\n  }\n",
         ["E5001"], "A step has both `along=` and `radial=`."),
        ("asm_err_explode_neither", "  explode service {\n    step move=[rod] distance=10 mm\n  }\n",
         ["E5001"], "A step has neither `along=` nor `radial=`."),
        ("asm_err_explode_distance", "  explode service {\n    step move=[rod] along=+Z distance=0 mm\n  }\n",
         ["E5001"], "`distance=` is not positive."),
        ("asm_err_explode_no_move", "  explode service {\n    step along=+Z distance=10 mm\n  }\n",
         ["E5001"], "A step has no `move=`."),
        ("asm_err_explode_argument",
         "  explode service {\n    step move=[rod] along=+Z distance=10 mm speed=2 mm\n  }\n",
         ["E5001"], "`step` has no argument `speed`."),
        ("asm_err_explode_point",
         "  explode service {\n    step move=[rod] along=barrel.bore.origin distance=10 mm\n  }\n",
         ["E5002"], "`along=` names a point, not a direction or a line."),
        ("asm_err_explode_zero", "  explode service {\n    step move=[rod] along=(0, 0, 0) distance=10 mm\n  }\n",
         ["E6011"], "`along=` is a zero vector."),
        ("asm_err_explode_on_axis",
         "  explode service {\n    step move=[rod] radial=barrel.bore distance=10 mm\n  }\n",
         ["E6701"], "The rod's origin lies on the bore's axis, so a radial step has no direction."),
        ("asm_err_explode_duplicate",
         "  explode service {\n    step move=[rod] along=+Z distance=10 mm\n  }\n"
         "  explode service {\n    step move=[rod] along=-Z distance=10 mm\n  }\n",
         ["E2101"], "Two exploded views are named `service`."),
    ]
    for case, views, codes, note in cases:
        invalid_cylinder(case, views, codes, note)


def main():
    explode_cylinder()
    explode_flange()
    invalid()


if __name__ == "__main__":
    main()
