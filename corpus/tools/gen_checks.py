#!/usr/bin/env python3
"""Check cases (spec/assembly.md § Checks; issue #51).
Writes `asm_clash` and `asm_err_check_*`.

The overlap volumes and distances are computed in closed form from the parts' dimensions and
placements: the overlap of two axis-aligned blocks is the product of the overlaps of their extents;
the distance between two upright cylinders of the same height is the distance between their axes less
the radii. They are checked against build123d independently: the solids are drawn and placed with
build123d, and the volume of their intersection and their distance are measured.

    python3 corpus/tools/gen_checks.py    (needs build123d)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_assemblies import bundle  # noqa: E402
from gen_mates import as_json, placement  # noqa: E402

import build123d as bd  # noqa: E402

REL = 1e-9
TOL = 1e-6  # mm, the default modeling tolerance


def close(a, b, what, rel=REL):
    assert abs(a - b) <= rel * max(1.0, abs(b)), (what, a, b)


BLOCK = """pardl 0.2

part blk "Block 40 x 40 x 20" {
  material "S235" density=7.85 g/cm^3

  sketch s on plane.XY {
    rect r center=(0 mm, 0 mm) w=40 mm h=40 mm
  }
  extrude body from s.r distance=20 mm
}
"""

POST = """pardl 0.2

part post "Post 20 x 50" {
  material "S235" density=7.85 g/cm^3

  sketch s on plane.XY {
    circle c center=(0 mm, 0 mm) r=10 mm
  }
  extrude body from s.c distance=50 mm

  connector track origin=(0 mm, 40 mm, 0 mm) z=+X
}
"""

PIN = """pardl 0.2

part pin "Pin 10 x 50" {
  material "S235" density=7.85 g/cm^3

  sketch s on plane.XY {
    circle c center=(0 mm, 0 mm) r=5 mm
  }
  extrude body from s.c distance=50 mm

  connector track origin=(0 mm, 0 mm, 0 mm) z=+X
}
"""

CLASH = """pardl 0.2

assembly asm_clash "Blocks that overlap, and a pin passing a post" {
  param pos = 25 mm doc "The pin's position along the track, the driving value"

  instance a = part("../parts/blk.pdlprt")
  instance b = part("../parts/blk.pdlprt") at=(30 mm, 10 mm, 0 mm)
  instance c = part("../parts/blk.pdlprt") at=(0 mm, -40 mm, 0 mm)
  instance post = part("../parts/post.pdlprt") at=(300 mm, 0 mm, 0 mm)
  instance pin = part("../parts/pin.pdlprt") at=(320 mm, 40 mm, 0 mm)

  ground a
  ground b
  ground c
  ground post

  mate slide slider(pin.track, post.track) drive=pos

  check blocks interference
  check spare interference ignore=[[a, b]]
  check gap clearance(pin, post) min=10 mm
  check travel clearance(pin, post) min=30 mm over=pos from=-95 mm to=65 mm steps=8
}
"""


def overlap(lo1, hi1, lo2, hi2):
    return max(0.0, min(hi1, hi2) - max(lo1, lo2))


def block_extent(at):
    x, y, z = at
    return (x - 20, x + 20), (y - 20, y + 20), (z, z + 20)


def block_overlap(p, q):
    v = 1.0
    for (lo1, hi1), (lo2, hi2) in zip(block_extent(p), block_extent(q)):
        v *= overlap(lo1, hi1, lo2, hi2)
    return v


def bd_block(at):
    return bd.Pos(*at) * bd.Box(40, 40, 20, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def bd_cyl(r, at):
    return bd.Pos(*at) * bd.Cylinder(r, 50, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def bd_overlap(p, q):
    common = bd_block(p) & bd_block(q)
    return sum(s.volume for s in common.solids()) if common is not None else 0.0


def clash():
    case = "asm_clash"
    asm = f"assemblies/{case}.pdlasm"
    at = {"a": (0, 0, 0), "b": (30, 10, 0), "c": (0, -40, 0)}
    post_at = (300.0, 0.0, 0.0)
    # the pin's origin is the post's track: 40 mm off the post's axis in y, `pos` along x
    def pin_at(pos):
        return (post_at[0] + pos, post_at[1] + 40.0, 0.0)

    def gap(pos):
        return math.hypot(pos, 40.0) - 15.0

    # the blocks: a and b overlap by 10 x 30 x 20; c touches a on its -y face; b and c are apart
    v_ab = block_overlap(at["a"], at["b"])
    assert v_ab == 10 * 30 * 20.0
    assert block_overlap(at["a"], at["c"]) == 0.0 and block_overlap(at["b"], at["c"]) == 0.0
    close(bd_overlap(at["a"], at["b"]), v_ab, "a b overlap", 1e-9)
    assert bd_overlap(at["a"], at["c"]) < 1e-6 and bd_overlap(at["b"], at["c"]) < 1e-6
    # the post and pin are far from the blocks and from each other at every step below
    # the gap at the configured pose, pos = 25 mm
    g0 = gap(25.0)
    close(bd_cyl(5, pin_at(25.0)).distance_to(bd_cyl(10, post_at)), g0, "gap", 1e-9)
    # the sweep: pos = -95 + 20 k, k = 0..8; the smallest |pos| is 5 mm, at k = 5
    values = [-95.0 + (65.0 - -95.0) * k / 8 for k in range(9)]
    gaps = [gap(v) for v in values]
    k_min = min(range(9), key=lambda k: gaps[k])
    assert k_min == 5 and values[5] == 5.0
    for v, g in zip(values, gaps):
        close(bd_cyl(5, pin_at(v)).distance_to(bd_cyl(10, post_at)), g, f"sweep gap at {v}", 1e-9)
    g_min = gaps[k_min]
    assert g_min < 30.0 < g0 and g0 > 10.0
    checks = [
        {"name": "blocks", "kind": "interference", "ok": False,
         "pairs": [{"between": ["a", "b"], "volume_mm3": v_ab, "step": None}]},
        {"name": "spare", "kind": "interference", "ok": True, "pairs": []},
        {"name": "gap", "kind": "clearance", "ok": True, "min_mm": 10.0, "distance_mm": g0,
         "step": None, "between": ["pin", "post"]},
        {"name": "travel", "kind": "clearance", "ok": False, "min_mm": 30.0, "distance_mm": g_min,
         "step": k_min, "between": ["pin", "post"]},
    ]
    v_blk, v_post, v_pin = 40 * 40 * 20.0, math.pi * 100 * 50, math.pi * 25 * 50
    expected = {
        "note": "Blocks `a` and `b` overlap by 10 x 30 x 20 mm, `c` touches `a` face to face: "
                "`blocks` fails on [a, b] alone, and `spare` ignores that pair. A pin slides past a "
                "post 40 mm off its axis: 32.17 mm apart at pos = 25 mm (`gap` passes); over the "
                "sweep from -95 mm to 65 mm in 8 steps the gap is smallest at step 5 (pos = 5 mm), "
                "sqrt(5^2 + 40^2) - 15 mm, below 30 mm (`travel` fails). Each failing check is "
                "E6403, and the assembly still builds.",
        "codes": ["E6403", "E6403"], "fails": False, "dof": 0,
        "instances": {
            "a": {"file": "parts/blk.pdlprt", "config": None, **as_json(placement(at=at["a"]))},
            "b": {"file": "parts/blk.pdlprt", "config": None, **as_json(placement(at=at["b"]))},
            "c": {"file": "parts/blk.pdlprt", "config": None, **as_json(placement(at=at["c"]))},
            "post": {"file": "parts/post.pdlprt", "config": None,
                     **as_json(placement(at=post_at))},
            "pin": {"file": "parts/pin.pdlprt", "config": None,
                    **as_json(placement(at=pin_at(25.0)))},
        },
        "volumes_mm3": {"a": v_blk, "b": v_blk, "c": v_blk, "post": v_post, "pin": v_pin},
        "checks": {"default": checks},
    }
    bundle(case, {asm: CLASH, "parts/blk.pdlprt": BLOCK, "parts/post.pdlprt": POST,
                  "parts/pin.pdlprt": PIN}, asm, expected)


# --- diagnostics ----------------------------------------------------------------------------------

def err(case, stmt, code, note, slider=False):
    """Two blocks 100 mm apart; with `slider`, a pin driven along a post by `w`, and `u`, a
    parameter that drives nothing."""
    files = {"parts/blk.pdlprt": BLOCK}
    head, tail = "", ""
    if slider:
        files.update({"parts/post.pdlprt": POST, "parts/pin.pdlprt": PIN})
        head = ('  param w = 0 mm doc "The pin\'s position"\n'
                '  param u = 5 mm doc "Not a driving value"\n\n')
        tail = ('  instance post = part("../parts/post.pdlprt") at=(300 mm, 0 mm, 0 mm)\n'
                '  instance pin = part("../parts/pin.pdlprt") at=(300 mm, 40 mm, 0 mm)\n')
    asm = (f'pardl 0.2\n\nassembly {case} "Invalid" {{\n' + head +
           '  instance a = part("../parts/blk.pdlprt")\n'
           '  instance b = part("../parts/blk.pdlprt") at=(100 mm, 0 mm, 0 mm)\n' + tail +
           '\n  ground a\n  ground b\n' +
           ('  ground post\n\n  mate slide slider(pin.track, post.track) drive=w\n'
            if slider else '') +
           f'\n  {stmt}\n}}\n')
    files[f"assemblies/{case}.pdlasm"] = asm
    bundle(case, files, f"assemblies/{case}.pdlasm",
           {"note": note, "codes": [code], "fails": True})


def diagnostics():
    err("asm_err_check_kind", "check x overlap", "E5001",
        "`overlap` is not a kind of check.")
    err("asm_err_check_refs", "check x interference(a, b)", "E5001",
        "An interference check takes no references; it takes `among=`.")
    err("asm_err_check_min", "check x clearance(a, b)", "E5001",
        "A clearance check needs `min=`.")
    err("asm_err_check_three", "check x clearance(a, b, a) min=5 mm", "E5001",
        "A clearance check takes two references.")
    err("asm_err_check_same", "check x clearance(a, a) min=5 mm", "E5001",
        "The two sides of a clearance check share a body.")
    err("asm_err_check_unknown", "check x clearance(a, z) min=5 mm", "E6001",
        "There is no instance `z`.")
    err("asm_err_check_ignore", "check x interference ignore=[z]", "E6001",
        "There is no instance `z` to ignore.")
    err("asm_err_check_dimension", "check x clearance(a, b) min=5 deg", "E2202",
        "`min=` is a length.")
    err("asm_err_check_volume", "check x interference min_volume=-1 mm^3", "E5001",
        "`min_volume=` is not negative.")
    err("asm_err_check_sweep", "check x clearance(a, b) min=5 mm over=w", "E5001",
        "`over=` needs `from=` and `to=`.", True)
    err("asm_err_check_steps", "check x clearance(a, b) min=5 mm from=0 mm to=10 mm", "E5001",
        "`from=` and `to=` belong to a sweep, which needs `over=`.")
    err("asm_err_check_zero",
        "check x clearance(a, b) min=5 mm over=w from=0 mm to=10 mm steps=0", "E5001",
        "A sweep has at least one step.", True)
    err("asm_err_check_param",
        "check x clearance(a, b) min=5 mm over=u from=0 mm to=10 mm", "E5001",
        "`u` drives no joint, so no pose can change it: a sweep cannot run over it.", True)
    err("asm_err_check_unknown_param",
        "check x clearance(a, b) min=5 mm over=v from=0 mm to=10 mm", "E2102",
        "There is no parameter `v`.", True)
    err("asm_err_check_duplicate",
        "check x clearance(a, b) min=5 mm\n  check x interference", "E2101",
        "Two checks are named `x`.")


def main():
    clash()
    diagnostics()


if __name__ == "__main__":
    main()
