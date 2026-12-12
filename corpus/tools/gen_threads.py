#!/usr/bin/env python3
"""Corpus cases for threads (spec/threads.md): thr_* cases.

A cosmetic thread does not change the solid, so a cosmetic case's geometry is that of the body without
it: a cylinder, a cone, or a block with a bore, in closed form, asserted against a build123d model of
the same body. A modeled thread removes the screw motion of its profile's space (spec/threads.md
§ Modeled threads): its volume, area and centre of mass are integrals over the profile, worked out here
by Gauss-Legendre quadrature of each straight or circular piece, and asserted against a build123d model
that sweeps the same profile along a helix. The thread data comes from spec/tables/threads.toml and the
formulas of spec/threads.md § Designations, worked out here from the table; the start, the gauge plane
and the direction along the axis from the body's dimensions. Invalid cases give the code and its line;
the warning cases give W5009 and build.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_threads.py
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tomllib

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402

with open(os.path.join(ROOT, "..", "spec", "tables", "threads.toml"), "rb") as f:
    TABLE = tomllib.load(f)

REF_TAIL = (
    "from OCP.BRepGProp import BRepGProp\n"
    "from OCP.GProp import GProp_GProps\n"
    "_v, _a = GProp_GProps(), GProp_GProps()\n"
    "BRepGProp.VolumeProperties_s(shape.wrapped, _v, 1e-12, False)\n"
    "BRepGProp.SurfaceProperties_s(shape.wrapped, _a, 1e-12)\n"
    "from OCP.Bnd import Bnd_Box\n"
    "from OCP.BRepBndLib import BRepBndLib\n"
    "# the box of the geometry, without the tolerances of its edges and vertices\n"
    "_b = Bnd_Box()\n"
    "BRepBndLib.AddOptimal_s(shape.wrapped, _b, False, False)\n"
    "_p0, _p1 = _b.CornerMin(), _b.CornerMax()\n"
    "c = _v.CentreOfMass()\n"
    "print(json.dumps({\n"
    '    "volume_mm3": _v.Mass(), "area_mm2": _a.Mass(),\n'
    '    "center_of_mass_mm": [c.X(), c.Y(), c.Z()],\n'
    '    "bbox_min_mm": [_p0.X(), _p0.Y(), _p0.Z()], "bbox_max_mm": [_p1.X(), _p1.Y(), _p1.Z()],\n'
    '    "topology": {"solids": len(shape.solids()), "faces": len(shape.faces())},\n'
    '    "connectors": globals().get("connectors", {}),\n'
    "}))\n"
)

S3 = math.sqrt(3.0)
TAPER = 1 / 16


def designation(spec):
    """The thread of a designation by spec/threads.md § Designations, or None if the table lacks it:
    a dict of family, side ("external", "internal" or None for both), tapered, d, P, and for a tapered
    thread the gauge distance g of an external thread (mm)."""
    m = re.fullmatch(r"(M[0-9.]+)(?:x([0-9.]+))?", spec)
    if m:
        row = TABLE["metric"].get(m.group(1))
        if row is None:
            return None
        p = float(m.group(2)) if m.group(2) else row["coarse"]
        if p != row["coarse"] and p not in row["fine"]:
            return None
        return {"family": "metric", "side": None, "tapered": False, "d": float(m.group(1)[1:]), "P": p}
    m = re.fullmatch(r"(#\d+|\d+(?:-\d+/\d+)?|\d+/\d+)-(\d+) (UNC|UNF|UNEF)", spec)
    if m:
        row = TABLE["unified"].get(m.group(1))
        if row is None or row.get(m.group(3)) != int(m.group(2)):
            return None
        return {"family": "unified", "side": None, "tapered": False, "d": 25.4 * row["d_in"],
                "P": 25.4 / int(m.group(2))}
    m = re.fullmatch(r"(\d+(?:-\d+/\d+)?|\d+/\d+)-(\d+(?:\.\d+)?) NPT", spec)
    if m:
        row = TABLE["npt"].get(m.group(1))
        if row is None or float(m.group(2)) != row["tpi"] or m.group(2) != f"{row['tpi']:g}":
            return None
        n = row["tpi"]
        e0 = row["D_in"] - (0.05 * row["D_in"] + 1.1) / n
        e1 = e0 + row["L1_in"] / 16
        p = 25.4 / n
        return {"family": "npt", "side": None, "tapered": True, "d2": 25.4 * e1, "d": 25.4 * e1 + 0.8 * p,
                "d1": 25.4 * e1 - 0.8 * p, "P": p, "g": 25.4 * row["L1_in"]}
    m = re.fullmatch(r"(R|Rc|Rp)(\d+(?:-\d+/\d+)?|\d+/\d+)", spec)
    if m:
        row = TABLE["iso7"].get(m.group(2))
        if row is None:
            return None
        kind = m.group(1)
        return {"family": "iso7", "side": "external" if kind == "R" else "internal", "tapered": kind != "Rp",
                "d": row["d"], "P": 25.4 / row["tpi"], "g": row["gauge_length"] if kind == "R" else 0.0}
    row = TABLE["pipe"].get(spec)
    if row is not None:
        return {"family": "pipe", "side": None, "tapered": False, "d": row["d"], "P": 25.4 / row["tpi"]}
    return None


# the 55 deg Whitworth form, exactly (spec/threads.md § Designations): the sharp V's height H, the
# basic height h = 2H/3 and the radius of the arcs that touch the truncations H/6; ISO 228-1 and
# ISO 7-1 print them rounded
WH_ALPHA = math.radians(27.5)
WH_H = 1 / (2 * math.tan(WH_ALPHA))
WH_HB = 2 * WH_H / 3
WH_R = WH_H / 6 / (1 / math.sin(WH_ALPHA) - 1)
assert round(WH_H, 6) == 0.960491 and round(WH_HB, 6) == 0.640327 and round(WH_R, 6) == 0.137329


def diameters(t):
    """(d, d2, d1) of a thread: at the gauge plane for a tapered one."""
    if "d2" in t:
        return t["d"], t["d2"], t["d1"]
    d, p = t["d"], t["P"]
    if t["family"] in ("pipe", "iso7"):
        h = WH_HB * p
        return d, d - h, d - 2 * h
    return d, d - 3 * S3 / 8 * p, d - 5 * S3 / 8 * p


def thread(spec, kind, length, start, axis, cls=None, hand="right", face_d=None, modeled=False):
    """The `threads` entry of spec/threads.md § Result; face_d (the face's diameter at the gauge plane)
    is asserted to lie in the thread's range."""
    t = designation(spec)
    d, d2, d1 = diameters(t)
    if face_d is not None:
        lo, hi = (d2, d) if kind == "external" else (d1, d2)
        assert lo - 1e-9 <= face_d <= hi + 1e-9, (spec, face_d, lo, hi)
    gauge = None
    if t["tapered"]:
        g = t["g"] if kind == "external" else 0.0
        gauge = [float(s + g * a) for s, a in zip(start, axis)]
    return {"designation": spec, "family": t["family"], "kind": kind, "major_diameter_mm": d,
            "pitch_diameter_mm": d2, "minor_diameter_mm": d1, "pitch_mm": t["P"], "length_mm": float(length),
            "start_mm": [float(x) for x in start], "axis": [float(x) for x in axis],
            "taper": TAPER if t["tapered"] else 0, "gauge_mm": gauge, "class": cls, "hand": hand,
            "modeled": modeled}


# the designations the corpus's tapped holes use, and a few that the table must refuse
_m = designation("M18x1.5")
assert designation("M8")["P"] == 1.25 and _m["d"] == 18.0 and _m["P"] == 1.5
_u = designation("7/8-14 UNF")
assert _u["family"] == "unified" and abs(_u["d"] - 22.225) < 1e-12 and abs(_u["P"] - 25.4 / 14) < 1e-12
for _bad in ("M24x1.75", "1/2-20 UNC", "m8", "1/2-18 NPT", "R5/8", "Rc3"):
    assert designation(_bad) is None, _bad
assert abs(diameters(designation("M24x2"))[1] - 22.701) < 1e-3
assert abs(diameters(designation("M24x2"))[2] - 21.835) < 1e-3
# ISO 228-1 lists d2 = 19.793 and d1 = 18.631 for G1/2
assert abs(diameters(designation("G1/2"))[1] - 19.793) < 1e-3
assert abs(diameters(designation("G1/2"))[2] - 18.631) < 1e-3
# ASME B1.20.1 lists E1 = 0.77843 in for 1/2-14 NPT and 0.49163 in for 1/4-18 NPT
assert abs(designation("1/2-14 NPT")["d2"] / 25.4 - 0.77843) < 5e-6
assert abs(designation("1/4-18 NPT")["d2"] / 25.4 - 0.49163) < 5e-6
assert designation("1-11.5 NPT")["P"] == 25.4 / 11.5 and designation("1-11 NPT") is None


# --- the basic profile of a modeled thread (spec/threads.md § Modeled threads) ---------------------
# A side of the space is a list of pieces in the half-plane (rho, zeta), each increasing in rho:
# ("line", (r0, z0), (r1, z1)) or ("arc", (cr, cz), radius, b0, b1), the arc at the angles b from b0
# to b1 (rho = cr + radius cos b, zeta = cz + radius sin b). The side is the one at zeta > 0; the
# space is symmetric about zeta = 0, its root's middle.



def side_pieces(family, d, p, internal):
    """The pieces of the space's side over the whole band d1/2 <= rho <= d/2, with the half width of a
    flat root (and its rho) if the profile has one."""
    if family in ("metric", "unified"):
        r1, r2 = (d - 5 * S3 / 8 * p) / 2, d / 2
        if not internal:  # the space between two teeth: root P/4 wide at d1/2, 7P/8 wide at d/2
            return [("line", (r1, p / 8), (r2, p / 8 + (r2 - r1) / S3))], (r1, p / 8)
        # a tooth: P/8 wide at d/2 (the root of the internal thread), 3P/4 wide at d1/2
        return [("line", (r1, 3 * p / 8), (r2, p / 16))], (r2, p / 16)
    # 55 deg Whitworth: the sharp V from rho_bot to rho_top, rounded at both ends
    hh, r = WH_H * p, WH_R * p
    rho_top = d / 2 + hh / 6
    rho_bot = rho_top - hh
    s = r / math.sin(WH_ALPHA)
    ta = math.tan(WH_ALPHA)
    phi_t = math.pi / 2 - WH_ALPHA
    lo_t, hi_t = rho_bot + s * math.cos(WH_ALPHA) ** 2, rho_top - s * math.cos(WH_ALPHA) ** 2
    ext = [("arc", (rho_bot + s, 0.0), r, math.pi, math.pi - phi_t),
           ("line", (lo_t, (lo_t - rho_bot) * ta), (hi_t, (hi_t - rho_bot) * ta)),
           ("arc", (rho_top - s, p / 2), r, -phi_t, 0.0)]
    if not internal:
        return ext, None
    # a tooth: the mirror image zeta -> P/2 - zeta of the space between teeth
    out = []
    for q in ext:
        if q[0] == "line":
            out.append(("line", (q[1][0], p / 2 - q[1][1]), (q[2][0], p / 2 - q[2][1])))
        else:
            out.append(("arc", (q[1][0], p / 2 - q[1][1]), q[2], -q[3], -q[4]))
    return out, None


def at(q, t):
    """Point and derivative of a piece at t in [0, 1]."""
    if q[0] == "line":
        (r0, z0), (r1, z1) = q[1], q[2]
        return (r0 + t * (r1 - r0), z0 + t * (z1 - z0)), (r1 - r0, z1 - z0)
    (cr, cz), rad, b0, b1 = q[1], q[2], q[3], q[4]
    b = b0 + t * (b1 - b0)
    return (cr + rad * math.cos(b), cz + rad * math.sin(b)), (-rad * math.sin(b) * (b1 - b0),
                                                             rad * math.cos(b) * (b1 - b0))


def clip(pieces, lo, hi):
    """The pieces cut to lo <= rho <= hi (each increasing in rho; a line may be extended past its ends,
    which only the outermost straight flanks of the 60 deg profile need)."""
    out = []
    for i, q in enumerate(pieces):
        r_a, r_b = at(q, 0)[0][0], at(q, 1)[0][0]
        first, last = i == 0, i == len(pieces) - 1
        a_ = lo if (first and q[0] == "line") else max(lo, r_a)
        b_ = hi if (last and q[0] == "line") else min(hi, r_b)
        if b_ <= a_ + 1e-15:
            continue
        if q[0] == "line":
            (r0, z0), (r1, z1) = q[1], q[2]
            zf = lambda r: z0 + (r - r0) * (z1 - z0) / (r1 - r0)  # noqa: E731
            out.append(("line", (a_, zf(a_)), (b_, zf(b_))))
        else:
            (cr, cz), rad, b0, b1 = q[1], q[2], q[3], q[4]

            def ang(rv):
                # the angle between b0 and b1 where rho = rv (rho is monotonic on the arc)
                lo_t, hi_t = 0.0, 1.0
                inc = at(q, 1)[0][0] > at(q, 0)[0][0]
                for _ in range(200):
                    mid = (lo_t + hi_t) / 2
                    if (at(q, mid)[0][0] < rv) == inc:
                        lo_t = mid
                    else:
                        hi_t = mid
                return b0 + (lo_t + hi_t) / 2 * (b1 - b0)

            # a bound within 1e-12 of an arc's end is that end (near an extreme of rho the angle is
            # ill-conditioned)
            out.append(("arc", (cr, cz), rad, b0 if a_ <= r_a + 1e-12 else ang(a_),
                        b1 if b_ >= r_b - 1e-12 else ang(b_)))
    return out


def quad(f, pieces, n=64):
    """The sum over the pieces of the integral of f(point, derivative) dt over [0, 1]."""
    import numpy as np
    xs, ws = np.polynomial.legendre.leggauss(n)
    total = 0.0
    for q in pieces:
        for x, w in zip(xs, ws):
            t = (x + 1) / 2
            pt, dv = at(q, t)
            total += w / 2 * f(pt, dv)
    return total


def modeled_measures(family, d, p, internal, face_d, length):
    """Volume V, area change dA (sides, root flat, and the face's lost strip; without the ends), the
    cross-section area A_x and the off-axis first moment M0 of the space's cross-section at zeta = 0
    (along x), for a thread of the given length on a face of diameter face_d that fills the band."""
    pieces, flat = side_pieces(family, d, p, internal)
    d1 = 2 * min(at(q, 0)[0][0] for q in pieces) if family in ("pipe", "iso7") else d - 5 * S3 / 8 * p
    lo, hi = (face_d / 2, d / 2) if internal else (d1 / 2, face_d / 2)
    body = clip(pieces, lo, hi)
    k = p / (2 * PI)
    turns = length / p
    # the width of the space is twice the side's zeta
    vol = turns * quad(lambda pt, dv: 4 * PI * pt[0] * pt[1] * dv[0], body)
    sides = 2 * turns * 2 * PI * quad(
        lambda pt, dv: math.sqrt(pt[0] ** 2 * (dv[0] ** 2 + dv[1] ** 2) + k * k * dv[0] ** 2), body)
    flat_area = 0.0
    if flat is not None and lo - 1e-12 <= flat[0] <= hi + 1e-12:
        flat_area = 2 * PI * flat[0] * length * (2 * flat[1]) / p
    rface = face_d / 2
    # the width of the space where it meets the face
    w_face = 2 * (at(body[0], 0)[0][1] if internal else at(body[-1], 1)[0][1])
    strip = 2 * PI * rface * length * w_face / p
    m0 = quad(lambda pt, dv: 2 * pt[0] ** 2 * math.sin(2 * PI * pt[1] / p) * dv[0], body)
    return vol, sides + flat_area - strip, vol / length, m0


def frame_x(a):
    """The hole-frame rule: world Z x a normalized, or world X when a is parallel to world Z."""
    c = (-a[1], a[0], 0.0)
    n = math.hypot(c[0], c[1])
    return (1.0, 0.0, 0.0) if n < 1e-9 else (c[0] / n, c[1] / n, 0.0)


def cross(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def removed_moment(vol, m0, p, length, start, a, hand):
    """The first moment of the removed region about the world origin: its volume at the middle of the
    thread's length plus the off-axis moment of the rotating cross-section."""
    x = frame_x(a)
    y = cross(a, x)
    h = 1 if hand == "right" else -1
    ph = 2 * PI * length / p
    cx, cy = math.sin(ph), h * (1 - math.cos(ph))
    off = [m0 * p / (2 * PI) * (cx * x[i] + cy * y[i]) for i in range(3)]
    return [vol * (start[i] + a[i] * length / 2) + off[i] for i in range(3)]


def ref_profile(family, d, p, internal, lo, hi):
    """build123d code for the closed wire of the space between lo and hi, in the XZ plane (x = rho,
    z = zeta). Where the two sides meet on zeta = 0 (a Whitworth root), their two half arcs are one
    arc, so the sweep makes one face there."""
    pieces = clip(side_pieces(family, d, p, internal)[0], lo, hi)

    def v(pt, sign):
        return f"Vector({pt[0]!r}, 0, {sign * pt[1]!r})"

    def meets(q, t):
        return q[0] == "arc" and abs(at(q, t)[0][1]) < 1e-12

    inner_arc = meets(pieces[0], 0)
    outer_arc = meets(pieces[-1], 1)
    edges = []
    # the + side, from the inner end to the outer end
    for i, q in enumerate(pieces):
        a_, m_, b_ = at(q, 0)[0], at(q, 0.5)[0], at(q, 1)[0]
        if (i == 0 and inner_arc) or (i == len(pieces) - 1 and outer_arc):
            continue
        if q[0] == "line":
            edges.append(f"Edge.make_line({v(a_, 1)}, {v(b_, 1)})")
        else:
            edges.append(f"Edge.make_three_point_arc({v(a_, 1)}, {v(m_, 1)}, {v(b_, 1)})")
    # across zeta = 0 at the outer end: one arc through the meeting point, or a straight closing line
    q = pieces[-1]
    if outer_arc:
        edges.append(f"Edge.make_three_point_arc({v(at(q, 0)[0], 1)}, {v(at(q, 1)[0], 1)}, {v(at(q, 0)[0], -1)})")
    else:
        edges.append(f"Edge.make_line({v(at(q, 1)[0], 1)}, {v(at(q, 1)[0], -1)})")
    # the - side, from the outer end back to the inner end
    for i, q in reversed(list(enumerate(pieces))):
        a_, m_, b_ = at(q, 1)[0], at(q, 0.5)[0], at(q, 0)[0]
        if (i == 0 and inner_arc) or (i == len(pieces) - 1 and outer_arc):
            continue
        if q[0] == "line":
            edges.append(f"Edge.make_line({v(a_, -1)}, {v(b_, -1)})")
        else:
            edges.append(f"Edge.make_three_point_arc({v(a_, -1)}, {v(m_, -1)}, {v(b_, -1)})")
    q = pieces[0]
    if inner_arc:
        edges.append(f"Edge.make_three_point_arc({v(at(q, 1)[0], -1)}, {v(at(q, 0)[0], 1)}, {v(at(q, 1)[0], 1)})")
    elif at(q, 0)[0][1] > 1e-12:
        edges.append(f"Edge.make_line({v(at(q, 0)[0], -1)}, {v(at(q, 0)[0], 1)})")
    return "Wire([\n        " + ",\n        ".join(edges) + ",\n    ])"


THREAD_REF = (
    "from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell\n"
    "from OCP.gp import gp_Dir\n\n\n"
    "def thread_cut(profile, pitch, length, lefthand, origin, x_dir, z_dir):\n"
    "    # the profile's screw motion: swept along a helix with a fixed binormal (the axis), so it keeps\n"
    "    # its attitude to the axis; from one pitch before the start to one after the end, then cut to\n"
    "    # the thread's length\n"
    "    r = min(v.X for v in profile.vertices())\n"
    "    h = Helix(pitch=pitch, height=length + 2 * pitch, radius=r, center=(0, 0, -pitch), lefthand=lefthand)\n"
    "    mk = BRepOffsetAPI_MakePipeShell(Wire([h]).wrapped)\n"
    "    mk.SetMode(gp_Dir(0, 0, 1))\n"
    "    mk.SetTolerance(1e-7, 1e-7, 1e-7)\n"
    "    mk.SetMaxDegree(14)\n"
    "    mk.SetMaxSegments(1000)\n"
    "    mk.Add((Pos(0, 0, -pitch) * profile).wrapped)\n"
    "    mk.Build()\n"
    "    mk.MakeSolid()\n"
    "    swept = Solid(mk.Shape()) & Cylinder(1000, length, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "    return Plane(origin=origin, x_dir=x_dir, z_dir=z_dir).location * swept\n\n\n"
)

def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + REF_TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def source(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def fresh(name):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    return d


def valid(name, title, body, note, vol, area, com, lo, hi, faces, threads, ref, extra=None, tol=1e-9):
    """A valid case; faces None leaves the face count out (a modeled thread's faces are split at the
    seams of periodic surfaces as a kernel likes), tol the relative agreement asked of build123d."""
    got = run_reference(ref)
    if abs(got["volume_mm3"] - vol) > tol * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']}")
    if abs(got["area_mm2"] - area) > tol * area:
        sys.exit(f"{name}: area {area} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"],
                    list(com) + list(lo) + list(hi)):
        # a modeled thread's box has the error of the kernel's intersection curves (about 1e-5)
        if abs(a - b) > (1e-6 if tol <= 1e-9 else 1e-4):
            sys.exit(f"{name}: centre or box {com, lo, hi} vs build123d {got}")
    if got["topology"]["solids"] != 1 or (faces is not None and got["topology"]["faces"] != faces):
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area,
        "center_of_mass_mm": [float(x) for x in com], "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi],
        "topology": {"solids": 1} if faces is None else {"solids": 1, "faces": faces},
        "threads": threads,
    }
    if tol > 1e-9:
        # the box is the body's (the thread removes nothing at the body's extremes), which the
        # cosmetic cases test; a kernel computes it within its intersection curves' error only
        del expected["bbox_min_mm"], expected["bbox_max_mm"]
    expected.update(extra or {})
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at, note, fails=True, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at, lines)
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": fails, "note": note}, indent=2) + "\n")
    print("wrote", name)


def cylinder(r, h):
    """Volume and area of a solid cylinder."""
    return PI * r * r * h, 2 * PI * r * h + 2 * PI * r * r


ROD = "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=12 mm\n  }\n  extrude rod from s.c distance=60 mm\n"

# --- 1. an external metric thread from the rod's end cap ------------------------------------------
v1, a1 = cylinder(12, 60)
valid(
    "thr_external_metric", "An external metric thread on a rod",
    '  param thread = "M24x2"\n' + ROD
    + '  thread rod_end on=rod.side(s.c) spec=thread length=30 mm from=rod.cap_end class="6g"\n',
    "thread is a soft keyword (spec/versioning.md): the parameter thread holds the designation and "
    "spec=thread reads it. A rod of diameter 24 and length 60 along +Z. The thread M24x2 (ISO 261 fine) starts at the end cap, "
    "(0, 0, 60), and runs 30 mm down the axis, a = (0, 0, -1). d = 24, P = 2, d2 = d - 3 sqrt(3)/8 P = "
    "22.701, d1 = d - 5 sqrt(3)/8 P = 21.835; the rod's diameter, 24, lies between d2 and d. The thread "
    "is cosmetic: the solid is the plain cylinder.",
    v1, a1, (0, 0, 30), (-12, -12, 0), (12, 12, 60), 3,
    {"rod_end": thread("M24x2", "external", 30, (0, 0, 60), (0, 0, -1), "6g", face_d=24)},
    "shape = Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- 2. an internal Unified thread in a hole, from the edge at its entry ---------------------------
v2 = 40 * 40 * 20 - PI * 8.75 ** 2 * 20
a2 = 2 * (1600 + 800 + 800) - 2 * PI * 8.75 ** 2 + 2 * PI * 8.75 * 20
valid(
    "thr_internal_unified", "An internal UNF thread in a port",
    "  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
    "  extrude block from b.r distance=20 mm\n"
    "  hole port on=block.cap_end at=(0 mm, 0 mm) d=17.5 mm end=through_all\n"
    '  thread port_t on=port.wall spec="3/4-16 UNF" length=14 mm from=edge(port.wall & block.cap_end) '
    'class="2B"\n',
    "A block 40 x 40 x 20 with a through hole of diameter 17.5. The hole's wall faces its axis, so the "
    "thread is internal. 3/4-16 UNF: d = 0.75 in = 19.05, P = 1/16 in = 1.5875, d2 = 18.019, d1 = 17.331; "
    "17.5 lies between d1 and d2. The circle where the wall meets the top gives the start (0, 0, 20); "
    "the thread runs 14 mm down, a = (0, 0, -1).",
    v2, a2, (0, 0, 10), (-20, -20, 0), (20, 20, 20), 7,
    {"port_t": thread("3/4-16 UNF", "internal", 14, (0, 0, 20), (0, 0, -1), "2B", face_d=17.5)},
    "shape = Box(40, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Cylinder(8.75, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- 3. a full-length left-hand G thread along -X -------------------------------------------------
v3, a3 = cylinder(10.3, 25)
valid(
    "thr_full_pipe", "A full-length left-hand G thread",
    "  sketch s on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=10.3 mm\n  }\n"
    "  extrude stud from s.c distance=-25 mm\n"
    '  thread g on=stud.side(s.c) spec="G1/2" length=full class="A" hand=left\n',
    "A stud of diameter 20.6 from x = -25 to 0. length=full covers the face; without from= the thread "
    "starts at the end with the lower coordinate along the axis oriented with its first nonzero "
    "component positive, +X: S = (-25, 0, 0), a = (1, 0, 0), length 25. G1/2 (ISO 228-1): d = 20.955, "
    "14 threads per inch, h = 2H/3 = 0.640327 P, d2 = 19.793, d1 = 18.631; 20.6 lies between d2 and d.",
    v3, a3, (-12.5, 0, 0), (-25, -10.3, -10.3), (0, 10.3, 10.3), 3,
    {"g": thread("G1/2", "external", 25, (-25, 0, 0), (1, 0, 0), "A", "left", face_d=20.6)},
    "shape = Pos(-25, 0, 0) * Rot(0, 90, 0) * Cylinder(10.3, 25, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- tapered threads on cones ---------------------------------------------------------------------


def frustum(r0, r1, h):
    """Volume, lateral area and centroid height (from the r0 end) of a frustum."""
    vol = PI * h * (r0 * r0 + r0 * r1 + r1 * r1) / 3
    side = PI * (r0 + r1) * math.hypot(h, r1 - r0)
    zc = h * (r0 * r0 + 2 * r0 * r1 + 3 * r1 * r1) / (4 * (r0 * r0 + r0 * r1 + r1 * r1))
    return vol, side, zc


def cone_sketch(r0, r1, h, z0=0.0, name="s"):
    """A sketch on plane.XZ whose segment b, revolved about Z, is the cone from radius r0 at z0 to r1
    at z0 + h."""
    z1 = z0 + h
    return (f"  sketch {name} on plane.XZ {{\n"
            f"    line a start=(0 mm, {z0:g} mm) end=({r0:g} mm, {z0:g} mm)\n"
            f"    line b start=({r0:g} mm, {z0:g} mm) end=({r1:g} mm, {z1:g} mm)\n"
            f"    line c start=({r1:g} mm, {z1:g} mm) end=(0 mm, {z1:g} mm)\n"
            f"    line e start=(0 mm, {z1:g} mm) end=(0 mm, {z0:g} mm)\n  }}\n")


NPT12 = designation("1/2-14 NPT")
# a nipple whose cone has the taper 1:16 and the diameter 21 at the gauge plane, 8.128 from its small end
R0 = (21.0 - NPT12["g"] / 16) / 2
R1 = R0 + 20 / 32
assert abs(R0 - 10.246) < 1e-12 and abs(R1 - 10.871) < 1e-12
v4, s4, z4 = frustum(R0, R1, 20)
valid(
    "thr_npt_external", "A full-length NPT thread on a nipple",
    cone_sketch(10.246, 10.871, 20) + "  revolve nipple from s axis=axis.Z\n"
    '  thread inlet on=nipple.side(s.b) spec="1/2-14 NPT" length=full\n',
    "A cone from diameter 20.492 at z = 0 to 21.742 at z = 20: a taper of 1:16. 1/2-14 NPT (ASME "
    "B1.20.1): D = 0.840 in, E0 = D - (0.05 D + 1.1)/14 = 0.758429 in, L1 = 0.320 in, E1 = E0 + L1/16 = "
    "0.778429 in = 19.772 mm (d2 at the gauge plane), d = d2 + 0.8 P = 21.224, d1 = d2 - 0.8 P = 18.321. "
    "length=full without from= starts an external tapered thread at the small end: S = (0, 0, 0), "
    "a = +Z, the gauge plane at L1 = 8.128 mm, where the cone's diameter is 21.0, between d2 and d.",
    v4, s4 + PI * (R0 ** 2 + R1 ** 2), (0, 0, z4), (-R1, -R1, 0), (R1, R1, 20), 3,
    {"inlet": thread("1/2-14 NPT", "external", 20, (0, 0, 0), (0, 0, 1), face_d=21.0)},
    "shape = Cone(10.246, 10.871, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

NPT14 = designation("1/4-18 NPT")
# a tapered bore from diameter 12 at the top (the gauge plane) down 15 mm
B0, B1 = 6.0 - 15 / 32, 6.0
vb, sb, zb = frustum(B0, B1, 15)
v5 = 32000 - vb
a5 = 6400 - PI * B1 ** 2 + sb + PI * B0 ** 2
c5 = (32000 * 10 - vb * (5 + zb)) / v5
valid(
    "thr_npt_internal", "An NPT thread in a tapered port",
    "  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
    "  extrude block from b.r distance=20 mm\n"
    + cone_sketch(5.53125, 6.03125, 16, 5, "t") + "  revolve bore from t axis=axis.Z op=subtract\n"
    '  thread port on=bore.side(t.b) spec="1/4-18 NPT" length=12 mm from=block.cap_end\n',
    "A block 40 x 40 x 20 with a tapered bore, diameter 12 at the top and 11.0625 at its floor 15 mm "
    "down (the sketch runs 1 mm above the block, on the same cone). 1/4-18 NPT: E1 = 0.491626 in = "
    "12.487 mm, d1 = d2 - 0.8 P = 11.358; the bore is 12.0 at the top, between d1 and d2. An internal "
    "tapered thread starts at the large end: S = (0, 0, 20), a = -Z, and its gauge plane is the plane "
    "of the start.",
    v5, a5, (0, 0, c5), (-20, -20, 0), (20, 20, 20), 8,
    {"port": thread("1/4-18 NPT", "internal", 12, (0, 0, 20), (0, 0, -1), face_d=12.0)},
    "shape = Box(40, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Pos(0, 0, 5) * Cone(5.53125, 6.03125, 16, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

R14 = designation("R1/4")
Q0 = (13.0 - R14["g"] / 16) / 2
Q1 = Q0 + 15 / 32
assert abs(Q0 - 6.3125) < 1e-12 and abs(Q1 - 6.78125) < 1e-12
v6, s6, z6 = frustum(Q0, Q1, 15)
valid(
    "thr_iso7_external", "An R thread from the small end of a cone",
    cone_sketch(6.3125, 6.78125, 15) + "  revolve nipple from s axis=axis.Z\n"
    '  thread t on=nipple.side(s.b) spec="R1/4" length=10 mm from=nipple.side(s.a)\n',
    "A cone from diameter 12.625 at z = 0 to 13.5625 at z = 15 (1:16). R1/4 (ISO 7-1): d = 13.157 at "
    "the gauge plane, 19 threads per inch, gauge length 6.0; d2 = d - h = 12.301. The thread "
    "starts at the small end, the disc from segment a: S = (0, 0, 0), a = +Z; the gauge plane at "
    "z = 6, where the cone is 13.0, between d2 and d.",
    v6, s6 + PI * (Q0 ** 2 + Q1 ** 2), (0, 0, z6), (-Q1, -Q1, 0), (Q1, Q1, 15), 3,
    {"t": thread("R1/4", "external", 10, (0, 0, 0), (0, 0, 1), face_d=13.0)},
    "shape = Cone(6.3125, 6.78125, 15, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# an Rc bore and an Rp hole in one block
K0, K1 = 9.6 - 15 / 32, 9.6
vk, sk, zk = frustum(K0, K1, 15)
v7 = 48 * 28 * 20 - vk - PI * 7.6 ** 2 * 20
a7 = 2 * (48 * 28 + 48 * 20 + 28 * 20) - PI * K1 ** 2 + sk + PI * K0 ** 2 - 2 * PI * 7.6 ** 2 + 2 * PI * 7.6 * 20
c7 = ((48 * 28 * 20 * 10 - PI * 7.6 ** 2 * 20 * 22) / v7, 0.0,
      (48 * 28 * 20 * 10 - vk * (5 + zk) - PI * 7.6 ** 2 * 20 * 10) / v7)
valid(
    "thr_iso7_internal", "Rc and Rp threads in a block",
    "  sketch b on plane.XY {\n    rect r corner=(-14 mm, -14 mm) w=48 mm h=28 mm\n  }\n"
    "  extrude block from b.r distance=20 mm\n"
    + cone_sketch(9.13125, 9.63125, 16, 5, "t") + "  revolve bore from t axis=axis.Z op=subtract\n"
    "  hole rp_port on=block.cap_end at=(22 mm, 0 mm) d=15.2 mm end=through_all\n"
    '  thread rc on=bore.side(t.b) spec="Rc1/2" length=12 mm from=block.cap_end\n'
    '  thread rp on=rp_port.wall spec="Rp3/8" length=full\n',
    "A block 48 x 28 x 20 from (-14, -14). A tapered bore at the origin, diameter 19.2 at the top and "
    "1:16 down to 18.2625 at z = 5; Rc1/2 (ISO 7-1): d = 20.955, d1 = 18.631, d2 = 19.793; an internal "
    "tapered thread starts at the large end, S = (0, 0, 20), a = -Z, gauge plane at the start, where the "
    "bore is 19.2. A through hole of diameter 15.2 at (22, 0): Rp3/8 is parallel and internal, d = "
    "16.662, d1 = 14.950, d2 = 15.806; length=full without from= starts at the lower end, S = (22, 0, 0), "
    "a = +Z.",
    v7, a7, c7, (-14, -14, 0), (34, 14, 20), 9,
    {"rc": thread("Rc1/2", "internal", 12, (0, 0, 20), (0, 0, -1), face_d=19.2),
     "rp": thread("Rp3/8", "internal", 20, (22, 0, 0), (0, 0, 1), face_d=15.2)},
    "shape = Pos(10, 0, 0) * Box(48, 28, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Pos(0, 0, 5) * Cone(9.13125, 9.63125, 16, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Pos(22, 0, 0) * Cylinder(7.6, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
)

# --- a connector at a thread's start --------------------------------------------------------------
v8, a8 = cylinder(12, 60)
valid(
    "thr_connector", "A connector at the start of a thread",
    "  sketch s on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=12 mm\n  }\n"
    "  extrude rod from s.c distance=60 mm\n"
    '  thread rod_end on=rod.side(s.c) spec="M24x2" length=30 mm from=rod.cap_end\n'
    "  connector tip from=rod_end\n",
    "A rod of diameter 24 along +X from x = 0 to 60. The thread starts at the end cap: S = (60, 0, 0), "
    "a = -X. connector from=<thread>: origin at S, z = -a = +X (out of the thread), x by the hole-frame "
    "rule, world Z x z = +Y, and y = z x x = +Z.",
    v8, a8, (30, 0, 0), (0, -12, -12), (60, 12, 12), 3,
    {"rod_end": thread("M24x2", "external", 30, (60, 0, 0), (-1, 0, 0), face_d=24)},
    "shape = Rot(0, 90, 0) * Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "# the thread starts at the end cap: the frame at its centre, z along its outward normal\n"
    "cap = shape.faces().sort_by(Axis.X)[-1]\n"
    "o, z = cap.center(), cap.normal_at(cap.center())\n"
    "x = Vector(0, 0, 1).cross(z).normalized()\n"
    "y = z.cross(x)\n"
    "connectors = {'tip': {'origin_mm': list(o), 'x': list(x), 'y': list(y), 'z': list(z)}}\n",
    extra={"connectors": {
        "origin": {"origin_mm": [0.0, 0.0, 0.0], "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "z": [0.0, 0.0, 1.0]},
        "tip": {"origin_mm": [60.0, 0.0, 0.0], "x": [0.0, 1.0, 0.0], "y": [0.0, 0.0, 1.0], "z": [1.0, 0.0, 0.0]},
    }},
)

# --- modeled threads ------------------------------------------------------------------------------


def modeled(name, title, body, note, spec, kind, face_d, length, start, a, hand, v0, a0, c0, lo, hi,
            end_inside, base_ref, ref_band, cls=None):
    """A modeled thread's case: the body's measures v0, a0, c0 less the region the thread removes."""
    t = designation(spec)
    internal = kind == "internal"
    vol, d_area, a_x, m0 = modeled_measures(t["family"], t["d"], t["P"], internal, face_d, length)
    area = a0 + d_area - a_x + (a_x if end_inside else -a_x)
    mom = removed_moment(vol, m0, t["P"], length, start, a, hand)
    com = [(v0 * c0[i] - mom[i]) / (v0 - vol) for i in range(3)]
    x = frame_x(a)
    ref = (THREAD_REF + base_ref
           + "profile = " + ref_profile(t["family"], t["d"], t["P"], internal, *ref_band) + "\n"
           + f"shape -= thread_cut(profile, {t['P']!r}, {float(length)!r}, {hand == 'left'}, "
           + f"{tuple(float(q) for q in start)}, {x}, {tuple(float(q) for q in a)})\n")
    valid(name, title, body, note, v0 - vol, area, com, lo, hi, None,
          {"t": thread(spec, kind, length, start, a, cls, hand, face_d=face_d, modeled=True)},
          ref, tol=1e-7)


M24 = designation("M24x2")
v9, a9 = cylinder(12, 60)
modeled(
    "thr_modeled_metric", "A modeled M24x2 thread on a rod",
    ROD + '  thread t on=rod.side(s.c) spec="M24x2" length=25 mm from=rod.cap_end class="6g" modeled\n',
    "The rod of thr_external_metric with the thread modeled, 25 mm (12.5 turns) from the end cap: "
    "S = (0, 0, 60), a = -Z, x = +X by the hole-frame rule, y = a x x = -Y. The space of the ISO 68-1 "
    "basic profile (root P/4 wide on d1/2 = 10.917, flanks at 30 deg) moves by P = 2 per right-hand "
    "turn. Removed volume (L/P) int 2 pi rho w(rho) d rho; area: the rod less the strip the space opens "
    "in its side, plus the flanks (L/P) 2 pi int sqrt(rho^2 (1 + tan^2 30) + (P/2pi)^2) d rho, the root, "
    "less the space's cross-section in the end cap and plus it in the end face at z = 35. After 12.5 "
    "turns the cross-section's centroid has gone round to the other side, so the centre of mass moves "
    "off the axis along y.",
    "M24x2", "external", 24.0, 25, (0, 0, 60), (0, 0, -1), "right", v9, a9, (0, 0, 30),
    (-12, -12, 0), (12, 12, 60), True,
    "shape = Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
    ((M24["d"] - 5 * S3 / 8 * M24["P"]) / 2, M24["d"] / 2 + 0.05 * M24["P"]), cls="6g",
)

U34 = designation("3/4-16 UNF")
v10 = 40 * 40 * 20 - PI * 8.75 ** 2 * 20
a10 = 2 * (1600 + 800 + 800) - 2 * PI * 8.75 ** 2 + 2 * PI * 8.75 * 20
modeled(
    "thr_modeled_unified_internal", "A modeled left-hand UNF thread in a port",
    "  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
    "  extrude block from b.r distance=20 mm\n"
    "  hole port on=block.cap_end at=(0 mm, 0 mm) d=17.5 mm end=through_all\n"
    '  thread t on=port.wall spec="3/4-16 UNF" length=12 mm from=block.cap_end hand=left modeled\n',
    "The port of thr_internal_unified with a left-hand thread modeled 12 mm down from the top (7.56 "
    "turns of P = 1.5875). The space of an internal thread is a tooth of the basic profile, its crest "
    "P/8 wide on d/2 = 9.525; the bore's wall (diameter 17.5, between d1 and d2) cuts it where the tooth "
    "is wider. Left hand: the space turns clockwise seen from the tip of a = -Z as it goes down.",
    "3/4-16 UNF", "internal", 17.5, 12, (0, 0, 20), (0, 0, -1), "left", v10, a10, (0, 0, 10),
    (-20, -20, 0), (20, 20, 20), True,
    "shape = Box(40, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Cylinder(8.75, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
    (17.5 / 2 - 0.05 * U34["P"], U34["d"] / 2),
)

G12 = designation("G1/2")
v11, a11 = cylinder(10.4, 30)
modeled(
    "thr_modeled_pipe", "A modeled full-length G thread",
    "  sketch s on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=10.4 mm\n  }\n"
    "  extrude stud from s.c distance=30 mm\n"
    '  thread t on=stud.side(s.c) spec="G1/2" length=full modeled\n',
    "A stud of diameter 20.8 along +X, x = 0 to 30, with a G1/2 thread over its whole length: S = (0, 0, 0), "
    "a = +X, x = +Y, y = +Z. The 55 deg Whitworth profile has round roots and crests (r = 0.137329 P); "
    "the stud's diameter, 20.8, is below d = 20.955, so it cuts the crest arcs, and the rest of its side "
    "is the crest. The thread runs through both caps: each loses the space's cross-section.",
    "G1/2", "external", 20.8, 30, (0, 0, 0), (1, 0, 0), "right", v11, a11, (15, 0, 0),
    (0, -10.4, -10.4), (30, 10.4, 10.4), False,
    "shape = Rot(0, 90, 0) * Cylinder(10.4, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
    (diameters(G12)[2] / 2, (10.4 + G12["d"] / 2) / 2),
)

RP = designation("Rp3/8")
v12 = 40 * 40 * 20 - PI * 7.6 ** 2 * 20
a12 = 2 * (1600 + 800 + 800) - 2 * PI * 7.6 ** 2 + 2 * PI * 7.6 * 20
modeled(
    "thr_modeled_rp", "A modeled Rp thread",
    "  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
    "  extrude block from b.r distance=20 mm\n"
    "  hole port on=block.cap_end at=(0 mm, 0 mm) d=15.2 mm end=through_all\n"
    '  thread t on=port.wall spec="Rp3/8" length=10 mm from=block.cap_end modeled\n',
    "A through hole of diameter 15.2 with an Rp3/8 thread modeled 10 mm down from the top: an internal "
    "Whitworth thread, its space a rounded tooth with its crest arc on d/2 = 8.331; the wall, 15.2 "
    "between d1 = 14.950 and d2 = 15.806, cuts the tooth's root arcs.",
    "Rp3/8", "internal", 15.2, 10, (0, 0, 20), (0, 0, -1), "right", v12, a12, (0, 0, 10),
    (-20, -20, 0), (20, 20, 20), True,
    "shape = Box(40, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
    "shape -= Cylinder(7.6, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n",
    ((diameters(RP)[2] / 2 + 7.6) / 2, RP["d"] / 2),
)

# --- warnings and errors --------------------------------------------------------------------------
assert 20 < diameters(designation("M24"))[1]
diag("thr_warn_diameter", "A thread larger than its rod",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
     "  extrude rod from s.c distance=60 mm\n"
     '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end\n',
     "W5009", "thread t",
     "An M24 external thread needs a diameter from d2 = 22.051 to 24; the rod is 20. The part builds.",
     fails=False)
diag("thr_err_face", "A thread on a flat face",
     ROD + '  thread t on=rod.cap_end spec="M24" length=20 mm from=rod.cap_start\n',
     "E5002", "thread t", "on= must be a cylindrical face.")
diag("thr_err_designation", "A pitch the table does not list",
     ROD + '  thread t on=rod.side(s.c) spec="M24x1.75" length=20 mm from=rod.cap_end\n',
     "E2501", "thread t", "ISO 261 gives M24 the pitches 3 (coarse), 2, 1.5 and 1; 1.75 is none of them.")
diag("thr_err_class", "An internal class on an external thread",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end class="6H"\n',
     "E5001", "thread t", "6H, with an uppercase position, is a class for internal threads.")
diag("thr_err_length", "A thread longer than its face",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=70 mm from=rod.cap_end\n',
     "E5001", "thread t", "The face is 60 mm long along its axis.")
diag("thr_err_from", "A thread that starts away from its face",
     ROD + "  sketch q on rod.cap_end {\n    circle c center=(0 mm, 0 mm) r=8 mm\n  }\n"
     "  extrude pin from q.c distance=20 mm\n"
     '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=pin.cap_end\n',
     "E5001", "thread t",
     "pin.cap_end is the plane z = 80; the rod's side runs from z = 0 to 60, so the thread would not start "
     "at an end of it.")
diag("thr_err_no_from", "A length without a start",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm\n',
     "E5001", "thread t", "from= is required unless length=full.")
diag("thr_err_hand", "A hand other than right or left",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end hand=both\n',
     "E2501", "thread t", "hand= is right or left.")
diag("thr_err_version", "thread under format 0.1",
     ROD + '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end\n',
     "E0103", "thread t", "thread is a keyword from format 0.2.", version="0.1")

# tapered threads and modeled threads
NIPPLE = cone_sketch(10.246, 10.871, 20) + "  revolve nipple from s axis=axis.Z\n"
BORE14 = ("  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
          "  extrude block from b.r distance=20 mm\n"
          + cone_sketch(5.53125, 6.03125, 16, 5, "t") + "  revolve bore from t axis=axis.Z op=subtract\n")
# a cone of taper 0.08 (its radius grows by 0.4 over 10 mm) whose diameter at the gauge plane,
# 20.492 + 0.08 x 8.128 = 21.142, is in range
WT_R0, WT_R1, WT_H = 10.246, 10.646, 10
WT_TAPER = 2 * (WT_R1 - WT_R0) / WT_H
assert abs(WT_TAPER - 0.08) < 1e-12 and abs(WT_TAPER - 1 / 16) > 1e-4
assert diameters(NPT12)[1] < 2 * WT_R0 + WT_TAPER * NPT12["g"] < diameters(NPT12)[0]
diag("thr_warn_taper", "An NPT thread on a cone of another taper",
     cone_sketch(WT_R0, WT_R1, WT_H) + "  revolve nipple from s axis=axis.Z\n"
     '  thread t on=nipple.side(s.b) spec="1/2-14 NPT" length=full\n',
     "W5009", "thread t",
     "The cone grows 0.8 in diameter over 10 mm, a taper of 0.08; NPT has 1/16 = 0.0625. Its diameter at "
     "the gauge plane, 21.142, is in range, so this is the one warning. The part builds.",
     fails=False)
diag("thr_err_taper_face", "A tapered thread on a cylinder",
     ROD + '  thread t on=rod.side(s.c) spec="1/2-14 NPT" length=20 mm from=rod.cap_end\n',
     "E5002", "thread t", "An NPT thread goes on a conical face.")
diag("thr_err_taper_start", "An external tapered thread from the large end",
     NIPPLE + '  thread t on=nipple.side(s.b) spec="1/2-14 NPT" length=10 mm from=nipple.side(s.c)\n',
     "E5001", "thread t", "An external tapered thread starts at the small end of its cone (z = 0), not the "
     "large one (z = 20).")
diag("thr_err_side", "An external-only designation in a bore",
     BORE14 + '  thread port on=bore.side(t.b) spec="R1/4" length=12 mm from=block.cap_end\n',
     "E5001", "thread port", "R is the external taper of ISO 7; a tapered bore takes Rc.")
diag("thr_err_class_taper", "A class on an NPT thread",
     NIPPLE + '  thread t on=nipple.side(s.b) spec="1/2-14 NPT" length=full class="2A"\n',
     "E5001", "thread t", "NPT and ISO 7 threads take no class=.")
diag("thr_err_npt_tpi", "A thread count the NPT table does not list",
     NIPPLE + '  thread t on=nipple.side(s.b) spec="1/2-18 NPT" length=full\n',
     "E2501", "thread t", "1/2 NPT has 14 threads per inch.")
diag("thr_err_modeled_taper", "A modeled tapered thread",
     NIPPLE + '  thread t on=nipple.side(s.b) spec="1/2-14 NPT" length=full modeled\n',
     "E5001", "thread t", "A tapered thread is always cosmetic.")
diag("thr_err_modeled_diameter", "A modeled thread larger than its rod",
     "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
     "  extrude rod from s.c distance=60 mm\n"
     '  thread t on=rod.side(s.c) spec="M24" length=20 mm from=rod.cap_end modeled\n',
     "E5001", "thread t",
     "The rod's diameter, 20, is outside the range of an external M24 (22.051 to 24): a cosmetic thread "
     "would warn (thr_warn_diameter), a modeled one is an error.")
