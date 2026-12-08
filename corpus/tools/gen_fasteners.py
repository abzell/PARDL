#!/usr/bin/env python3
"""Fastener stack cases (spec/assembly.md § Fastener stacks; issue #47). Writes `asm_fastener_*`
and `asm_err_fastener_*`. Needs numpy; the standard parts are those of `gen_library.py`.

The near and far sides are closed forms for the boxes, counterbores and holes of these parts, checked
by a second method: each probe line (and the axis, for a tapped hole's depth) is sampled densely and
every sample classified against the parts' solids directly, which must give the same segments. The
lengths follow the spec's rule; each pick is checked to fit and the next shorter standard length not
to, and the placed parts are checked to touch without overlapping along the axis.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from gen_assemblies import bundle  # noqa: E402
from gen_library import FAMILIES  # noqa: E402
from gen_mates import as_json, frame, place, placement, rot  # noqa: E402
from gen_patterns import compose, frame_pose  # noqa: E402

TOL = 1e-9
FAM = {f.stem: f for f in FAMILIES}


def std(stem):
    return f"lib:std/{stem}.pdlprt"


def candidates(stem, size):
    return [(n, v) for n, _, v in FAM[stem].items if v["size"] == size]


# --- parts: solids as predicates in their own frame ----------------------------------------------

PLATE = """pardl 0.2

part plate "Plate with two clearance holes" {
  param t = 10 mm

  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=80 mm h=40 mm
  }
  extrude body from profile.r distance=t
  hole bolt on=body.cap_end at=[(-25 mm, 0 mm), (25 mm, 0 mm)] d=9 mm

  connector seat from=bolt
  connector under origin=(0 mm, 0 mm, 0 mm) z=+Z
  connector top origin=(0 mm, 0 mm, t) z=+Z
}
"""


def plate_solid(t):
    def inside(p):
        x, y, z = p
        if not (abs(x) <= 40 and abs(y) <= 20 and 0 <= z <= t):
            return False
        return all(math.hypot(x - hx, y) > 4.5 for hx in (-25, 25))
    return inside


def plate_frames(t):
    return {"seat.p1": frame((-25, 0, t), (0, 0, 1)), "seat.p2": frame((25, 0, t), (0, 0, 1)),
            "under": frame((0, 0, 0), (0, 0, 1)), "top": frame((0, 0, t), (0, 0, 1))}


LID = """pardl 0.2

part lid "Lid with a counterbored hole" {
  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=60 mm h=40 mm
  }
  extrude body from profile.r distance=20 mm
  hole bolt on=body.cap_end at=(0 mm, 0 mm) d=9 mm cbore_d=15 mm cbore_depth=8 mm

  connector seat from=bolt
}
"""


def lid_solid(p):
    x, y, z = p
    if not (abs(x) <= 30 and abs(y) <= 20 and 0 <= z <= 20):
        return False
    r = math.hypot(x, y)
    return r > 4.5 and not (z >= 12 and r <= 7.5)


BRACKET = """pardl 0.2

part bracket "Bracket with one hole" {
  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=30 mm h=30 mm
  }
  extrude body from profile.r distance=5 mm
  hole bolt on=body.cap_end at=(0 mm, 0 mm) d=6.6 mm

  connector seat from=bolt
}
"""


def bracket_solid(p):
    x, y, z = p
    return abs(x) <= 15 and abs(y) <= 15 and 0 <= z <= 5 and math.hypot(x, y) > 3.3


HOUSING = """pardl 0.2

part housing "Housing with a blind and a through tapped hole" {
  sketch profile on plane.XY {
    rect r center=(0 mm, 0 mm) w=100 mm h=40 mm
  }
  extrude body from profile.r distance=40 mm
  hole blind on=body.cap_end at=(0 mm, 0 mm) d=6.8 mm depth=20 mm
  hole through on=body.cap_end at=(40 mm, 0 mm) d=5 mm
}
"""


def housing_solid(p):
    x, y, z = p
    if not (abs(x) <= 50 and abs(y) <= 20 and 0 <= z <= 40):
        return False
    if math.hypot(x, y) <= 3.4 and z >= 20:
        return False
    return math.hypot(x - 40, y) > 2.5


JAW = """pardl 0.2

part jaw "Clamp jaw, {t} mm" {{
  sketch profile on plane.XY {{
    rect r center=(0 mm, 0 mm) w=40 mm h=40 mm
  }}
  extrude body from profile.r distance={t} mm

  connector bolt_seat origin=(0 mm, 0 mm, {t} mm) z=+Z
  connector nut_face origin=(0 mm, 0 mm, 0 mm) z=-Z
}}
"""


# --- the rules -------------------------------------------------------------------------------------

def segments_closed(intervals):
    """Union of [t0, t1] intervals."""
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1] + TOL:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def sampled_segments(seat, offset, solids, t_max=200.0, step=0.01):
    """Second method: sample the line {seat origin + offset - t z} and classify every sample."""
    o, x, y, z = seat
    p0 = o + offset[0] * x + offset[1] * y
    ts = np.arange(-50.0, t_max, step)
    segs = []
    for pose, inside in solids:
        r, tr = pose
        flags = [inside(r.T @ (p0 - t * z - tr)) for t in ts]
        start = None
        for t, f in zip(ts, flags):
            if f and start is None:
                start = t
            if not f and start is not None:
                segs.append((start, t - step))
                start = None
        if start is not None:
            segs.append((start, ts[-1]))
    return segs


def probes(d):
    r = 0.75 * d
    return [(r, 0.0), (0.0, r), (-r, 0.0), (0.0, -r)]


def check_sides(case, seat, d, solids, near, far):
    segs = [s for off in probes(d) for s in sampled_segments(seat, off, solids)]
    assert segs, case
    n, f = min(s[0] for s in segs), max(s[1] for s in segs)
    assert abs(n - near) < 0.02 and abs(f - far) < 0.02, (case, n, f, near, far)


def check_depth(case, seat, solid, far, depth):
    segs = [s for s in sampled_segments(seat, (0.0, 0.0), [solid]) if s[0] > far + 1e-6]
    got = min(s[0] for s in segs) - far if segs else None
    assert (got is None) == (depth is None) and (got is None or abs(got - depth) < 0.02), (case, got, depth)


def pick(case, stack, n, f, length=None):
    """The spec's length rule. Returns (bolt config, its values, L, protrusion or engagement)."""
    bolts = candidates(stack["bolt"], stack["size"])
    assert bolts, case
    d, pitch = bolts[0][1]["d"], bolts[0][1]["pitch"]
    h = candidates(stack["washer"], stack["size"])[0][1]["h"] if stack.get("washer") else 0.0
    m = candidates(stack["nut"], stack["size"])[0][1]["m"] if stack.get("nut") else 0.0
    g = f - n
    if stack.get("nut"):
        value = lambda L: L - g - 2 * h - m  # noqa: E731
        fits = lambda L: value(L) >= stack.get("engage", 1.5) * pitch - TOL  # noqa: E731
    else:
        value = lambda L: L - g - h  # noqa: E731
        depth = stack.get("depth")
        fits = lambda L: (value(L) >= stack.get("engage_depth", 1.0) * d - TOL  # noqa: E731
                          and (depth is None or value(L) <= depth + TOL))
    options = sorted(bolts, key=lambda b: b[1]["length"])
    if length is not None:
        options = [b for b in options if b[1]["length"] == length]
    chosen = next((b for b in options if fits(b[1]["length"])), None)
    if chosen is None:
        return None
    L = chosen[1]["length"]
    shorter = [b for b in bolts if b[1]["length"] < L]
    assert length is not None or not any(fits(b[1]["length"]) for b in shorter), case
    return chosen[0], chosen[1], h, m, L, value(L)


def stack_poses(seat, n, f, h):
    s = frame_pose(seat)
    flip = (rot((1, 0, 0), 180), np.zeros(3))
    return {
        "washer1": compose(s, placement(at=(0, 0, -n))),
        "bolt": compose(s, placement(at=(0, 0, -n + h))),
        "washer2": compose(compose(s, placement(at=(0, 0, -f))), flip),
        "nut": compose(compose(s, placement(at=(0, 0, -f - h))), flip),
    }


def check_contact(case, seat, poses, bolt, h, m, n, f, nut):
    """Along the axis (depth t), the parts occupy touching intervals in order and the bolt spans them."""
    z = seat[3]
    depth = lambda p: float(np.dot(seat[0] - p, z))  # noqa: E731
    head = depth(poses["bolt"][1])
    assert abs(head - (n - h)) < TOL, case
    if h:
        w1 = depth(poses["washer1"][1])
        assert abs(w1 - n) < TOL and abs((w1 - h) - head) < TOL, case
    if nut:
        assert abs(depth(poses["washer2"][1]) - f) < TOL if h else True
        nut_t = depth(poses["nut"][1])
        assert abs(nut_t - (f + h)) < TOL, case
        assert head + bolt["length"] > nut_t + m, case  # the tip passes the nut


def stack_entry(name, k, seat_name, stack, n, f, picked, depth=None):
    cfg, v, h, m, L, value = picked
    one = lambda key: ({"file": std(stack[key]), "config": candidates(stack[key], stack["size"])[0][0]}  # noqa: E731
                       if stack.get(key) else None)
    out = {"name": name, "instance": f"{name}.i{k}", "seat": seat_name,
           "bolt": {"file": std(stack["bolt"]), "config": cfg}, "washer": one("washer"), "nut": one("nut"),
           "near_mm": n, "far_mm": f, "grip_mm": f - n, "length_mm": float(L)}
    if stack.get("nut"):
        out["protrusion_mm"] = value
    else:
        out["engagement_mm"] = value
        out["depth_mm"] = depth
    return out


def add_instances(inst, prefix, stack, picked, poses):
    cfg, *_ = picked
    names = ["bolt"] + (["washer1"] if stack.get("washer") else [])
    if stack.get("nut"):
        names += (["washer2"] if stack.get("washer") else []) + ["nut"]
    for nm in names:
        key = "bolt" if nm == "bolt" else "washer" if nm.startswith("washer") else "nut"
        c = cfg if key == "bolt" else candidates(stack[key], stack["size"])[0][0]
        inst[f"{prefix}.{nm}"] = {"file": std(stack[key]), "config": c, **as_json(poses[nm])}


# --- 1. through-bolted, patterned seat, two configurations -----------------------------------------

THROUGH = """pardl 0.2

assembly asm_fastener_through "Two plates bolted at both holes" {
  param frame_t = 12 mm

  instance frame = part("../parts/plate.pdlprt") at=(100 mm, 0 mm, 0 mm) rotate=[(+Z, 30 deg)] {
    t = frame_t
  }
  instance cover = part("../parts/plate.pdlprt")

  ground frame

  mate cover_on fastened(cover.under, frame.top)

  fastener m8 at=cover.seat through=[cover, frame] bolt="lib:std/iso4762.pdlprt" size="M8" washer="lib:std/iso7089.pdlprt" nut="lib:std/iso4032.pdlprt"

  config default standard { }
  config thick { frame_t = 20 mm }
}
"""


def through():
    case = "asm_fastener_through"
    stack = {"bolt": "iso4762", "size": "M8", "washer": "iso7089", "nut": "iso4032"}
    out, inst = {}, {}
    for config, ft in (("standard", 12.0), ("thick", 20.0)):
        pf = placement(rotate=[((0, 0, 1), 30)], at=(100, 0, 0))
        pc = compose(pf, placement(at=(0, 0, ft)))
        solids = [(pc, plate_solid(10.0)), (pf, plate_solid(ft))]
        lst = []
        for k, p in ((1, "p1"), (2, "p2")):
            seat = place(pc, plate_frames(10.0)[f"seat.{p}"])
            n, f = 0.0, 10.0 + ft
            check_sides(case, seat, 8.0, solids, n, f)
            picked = pick(case, stack, n, f)
            poses = stack_poses(seat, n, f, picked[2])
            check_contact(case, seat, poses, picked[1], picked[2], picked[3], n, f, True)
            lst.append(stack_entry("m8", k, f"cover.seat.{p}", stack, n, f, picked))
            if config == "standard":
                add_instances(inst, f"m8.i{k}", stack, picked, poses)
        out[config] = lst
        if config == "standard":
            inst["frame"] = {"file": "parts/plate.pdlprt", "config": None, **as_json(pf)}
            inst["cover"] = {"file": "parts/plate.pdlprt", "config": None, **as_json(pc)}
    assert [e["length_mm"] for e in out["standard"]] == [35, 35] and out["thick"][0]["length_mm"] == 45
    expected = {
        "note": "A socket head cap screw, two plain washers and a nut at both holes of the cover (seat.p1, "
                "seat.p2), through the cover and a turned frame. Grip 22 mm gives M8x35 (protrusion 3 mm, "
                "at least 1.5 pitches); the configuration `thick` makes the frame 20 mm, grip 30 mm, M8x45.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "fasteners": out,
    }
    bundle(case, {"assemblies/asm_fastener_through.pdlasm": THROUGH, "parts/plate.pdlprt": PLATE},
           "assemblies/asm_fastener_through.pdlasm", expected)


# --- 2. tapped: a counterbore, a blind hole and a through tapped hole --------------------------------

TAPPED = """pardl 0.2

assembly asm_fastener_tapped "A lid and a bracket screwed into a housing" {
  instance housing = part("../parts/housing.pdlprt")
  instance lid = part("../parts/lid.pdlprt") at=(0 mm, 0 mm, 40 mm)
  instance bracket = part("../parts/bracket.pdlprt") at=(40 mm, 0 mm, 40 mm)

  ground housing
  ground lid
  ground bracket

  fastener lid_screw at=lid.seat through=[lid] into=housing bolt="lib:std/iso4762.pdlprt" size="M8" engage_depth=1.2
  fastener bracket_screw at=bracket.seat through=[bracket] into=housing bolt="lib:std/iso4017.pdlprt" size="M6" washer="lib:std/iso7089.pdlprt"
}
"""


def tapped():
    case = "asm_fastener_tapped"
    ph = placement()
    pl = placement(at=(0, 0, 40))
    pb = placement(at=(40, 0, 40))
    inst = {"housing": {"file": "parts/housing.pdlprt", "config": None, **as_json(ph)},
            "lid": {"file": "parts/lid.pdlprt", "config": None, **as_json(pl)},
            "bracket": {"file": "parts/bracket.pdlprt", "config": None, **as_json(pb)}}
    out = []
    # the lid's seat is the top of the counterbore; the probes (6 mm) fall into the 7.5 mm counterbore
    seat = place(pl, frame((0, 0, 20), (0, 0, 1)))
    n, f, depth = 8.0, 20.0, 20.0
    check_sides(case, seat, 8.0, [(pl, lid_solid)], n, f)
    check_depth(case, seat, (ph, housing_solid), f, depth)
    stack = {"bolt": "iso4762", "size": "M8", "engage_depth": 1.2, "depth": depth}
    picked = pick(case, stack, n, f)
    assert picked[4] == 25, picked
    poses = stack_poses(seat, n, f, 0.0)
    check_contact(case, seat, poses, picked[1], 0.0, 0.0, n, f, False)
    out.append(stack_entry("lid_screw", 1, "lid.seat", stack, n, f, picked, depth))
    add_instances(inst, "lid_screw.i1", stack, picked, poses)
    # the bracket's screw goes into the through tapped hole: the depth does not limit it
    seat = place(pb, frame((0, 0, 5), (0, 0, 1)))
    n, f = 0.0, 5.0
    check_sides(case, seat, 6.0, [(pb, bracket_solid)], n, f)
    check_depth(case, seat, (ph, housing_solid), f, None)
    stack = {"bolt": "iso4017", "size": "M6", "washer": "iso7089"}
    picked = pick(case, stack, n, f)
    assert picked[4] == 16, picked
    poses = stack_poses(seat, n, f, picked[2])
    check_contact(case, seat, poses, picked[1], picked[2], 0.0, n, f, False)
    out.append(stack_entry("bracket_screw", 1, "bracket.seat", stack, n, f, picked, None))
    add_instances(inst, "bracket_screw.i1", stack, picked, poses)
    expected = {
        "note": "Tapped stacks. The lid's M8 cap screw seats on the floor of the counterbore (near side 8 mm, "
                "found by the probes), grip 12 mm; the blind hole leaves 20 mm, and 1.2 diameters of "
                "engagement need M8x25 (13 mm). The bracket's M6 hex screw with one washer goes into a "
                "through tapped hole: M6x16, 9.4 mm of engagement, no depth limit.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "fasteners": {"default": out},
    }
    bundle(case, {"assemblies/asm_fastener_tapped.pdlasm": TAPPED, "parts/lid.pdlprt": LID,
                  "parts/bracket.pdlprt": BRACKET, "parts/housing.pdlprt": HOUSING},
           "assemblies/asm_fastener_tapped.pdlasm", expected)


# --- 3. kernel-free: far= and a fixed length ----------------------------------------------------------

FAR = """pardl 0.2

assembly asm_fastener_far "A clamp bolted without geometry" {
  instance jaw = part("../parts/jaw.pdlprt") rotate=[(+X, 90 deg)]

  ground jaw

  fastener clamp at=jaw.bolt_seat far=jaw.nut_face bolt="lib:std/iso4762.pdlprt" size="M10" nut="lib:std/iso7040.pdlprt" length=60 mm
}
"""


def far():
    case = "asm_fastener_far"
    pj = placement(rotate=[((1, 0, 0), 90)])
    seat = place(pj, frame((0, 0, 40), (0, 0, 1)))
    face = place(pj, frame((0, 0, 0), (0, 0, -1)))
    n, f = 0.0, float(np.dot(seat[0] - face[0], seat[3]))
    assert abs(f - 40) < TOL
    stack = {"bolt": "iso4762", "size": "M10", "nut": "iso7040"}
    picked = pick(case, stack, n, f, length=60)
    assert picked and abs(picked[5] - 8.5) < TOL
    poses = stack_poses(seat, n, f, 0.0)
    check_contact(case, seat, poses, picked[1], 0.0, picked[3], n, f, True)
    inst = {"jaw": {"file": "parts/jaw.pdlprt", "config": None, **as_json(pj)}}
    add_instances(inst, "clamp.i1", stack, picked, poses)
    expected = {
        "note": "`far=` gives the far side by hand (40 mm), so no geometry is needed; `length=60 mm` fixes "
                "the length, which fits with 8.5 mm past the nylon insert nut.",
        "codes": [], "fails": False, "dof": 0,
        "instances": inst,
        "fasteners": {"default": [stack_entry("clamp", 1, "jaw.bolt_seat", stack, n, f, picked)]},
    }
    bundle(case, {"assemblies/asm_fastener_far.pdlasm": FAR, "parts/jaw.pdlprt": JAW.format(t=40)},
           "assemblies/asm_fastener_far.pdlasm", expected)


# --- diagnostics -------------------------------------------------------------------------------------

def err(case, stmt, code, note, extra="", parts=None):
    asm = (f'pardl 0.2\n\nassembly {case} "Invalid" {{\n  instance jaw = part("../parts/jaw.pdlprt")\n'
           f'{extra}\n  ground jaw\n\n  {stmt}\n}}\n')
    files = {f"assemblies/{case}.pdlasm": asm, "parts/jaw.pdlprt": JAW.format(t=40)}
    files.update(parts or {})
    bundle(case, files, f"assemblies/{case}.pdlasm", {"note": note, "codes": [code], "fails": True})


def diagnostics():
    base = 'fastener clamp at=jaw.bolt_seat far=jaw.nut_face bolt="lib:std/iso4762.pdlprt"'
    nut = 'nut="lib:std/iso4032.pdlprt"'
    assert pick("E6401", {"bolt": "iso4762", "size": "M3", "nut": "iso4032"}, 0.0, 40.0) is None
    err("asm_err_fastener_length", f'{base} size="M3" {nut}', "E6401",
        "A 40 mm grip is longer than any M3 cap screw (the longest is 30 mm).")
    err("asm_err_fastener_size", f'{base} size="M7" {nut}', "E6404",
        "No configuration of the screw has the size M7.")
    err("asm_err_fastener_fixed_length", f'{base} size="M10" {nut} length=33 mm', "E6404",
        "A fixed length that is not one of the screw's standard lengths.")
    err("asm_err_fastener_kind",
        'fastener clamp at=jaw.bolt_seat into=jaw far=jaw.nut_face bolt="lib:std/iso4762.pdlprt" size="M10" '
        + nut, "E5001", "`nut=` and `into=` together: a stack is either through-bolted or tapped.")
    err("asm_err_fastener_off_axis",
        'fastener clamp at=jaw.bolt_seat through=[jaw, spare] bolt="lib:std/iso4762.pdlprt" size="M10" ' + nut,
        "E6405", "A `through` instance that lies 200 mm off the stack's axis: no probe meets it.",
        extra='  instance spare = part("../parts/jaw.pdlprt") at=(200 mm, 0 mm, 0 mm)\n  ground spare\n')


def main():
    through()
    tapped()
    far()
    diagnostics()


if __name__ == "__main__":
    main()
