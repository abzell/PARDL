#!/usr/bin/env python3
"""Corpus cases for grooves and keyways (spec/grooves.md): grv_* and key_* cases.

A groove removes a ring: the revolution of its profile in the half-plane (rho, zeta) about the axis. Its
volume, the first moment of that volume along the axis, and the areas of the faces it makes and opens
follow from the profile by Pappus and Green's theorem: each straight or circular piece of the profile's
boundary is integrated by Gauss-Legendre quadrature, which is exact for the lines and converges to
rounding for the arcs. A keyway removes a prism over a plan, cut by the shaft's or bore's cylinder:
its measures are integrals across the width, worked out here in closed form where one exists and
otherwise by quadrature after the substitution v = (width/2) sin(theta), which makes every integrand
smooth. Every case is asserted against a build123d model of the same part. Invalid cases give the
code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_grooves.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, ROOT, write  # noqa: E402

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
    "}))\n"
)

XS, WS = np.polynomial.legendre.leggauss(400)


def gl(f, a, b):
    """The integral of f over [a, b] by 400-point Gauss-Legendre quadrature."""
    h = (b - a) / 2
    return float(sum(w * f(a + h * (x + 1)) for x, w in zip(XS, WS)) * h)


def across(f, b):
    """The integral of f(v) dv over |v| <= b/2, with v = (b/2) sin(t): smooth where f has a square root
    of b^2/4 - v^2."""
    return gl(lambda t: f(b / 2 * math.sin(t)) * b / 2 * math.cos(t), -PI / 2, PI / 2)


# --- profiles in the half-plane (rho, zeta) -------------------------------------------------------
# A piece is ("line", (r0, z0), (r1, z1), role) or ("arc", (cr, cz), radius, b0, b1, role): the arc's
# points are the centre plus radius (cos b, sin b) for b from b0 to b1. role None is a piece on the
# face (the mouth), which the groove opens rather than makes.

def at(q, t):
    """Point and derivative of a piece at t in [0, 1]."""
    if q[0] == "line":
        (r0, z0), (r1, z1) = q[1], q[2]
        return (r0 + t * (r1 - r0), z0 + t * (z1 - z0)), (r1 - r0, z1 - z0)
    (cr, cz), rad, b0, b1 = q[1], q[2], q[3], q[4]
    b = b0 + t * (b1 - b0)
    return (cr + rad * math.cos(b), cz + rad * math.sin(b)), (-rad * math.sin(b) * (b1 - b0),
                                                             rad * math.cos(b) * (b1 - b0))


def along(q, f):
    """The integral of f(point, derivative) dt over a piece."""
    return gl(lambda t: f(*at(q, t)), 0.0, 1.0)


def ring(pieces, r_face=None, axial=False):
    """Volume V, first moment along the axis Mz (of zeta), the area of the faces the ring makes, the
    area it opens in the face, and the count of faces it makes, for the revolution of the closed
    profile. With `axial` the face is the plane zeta = 0 (a face groove); otherwise the cylinder
    rho = r_face."""
    # Green: int rho dA = loop of rho^2/2 dzeta; int rho zeta dA = loop of rho^2 zeta/2 dzeta
    a = sum(along(q, lambda p, d: p[0] * d[1]) for q in pieces)
    sign = 1.0 if a > 0 else -1.0
    vol = sign * 2 * PI * sum(along(q, lambda p, d: p[0] ** 2 / 2 * d[1]) for q in pieces)
    mz = sign * 2 * PI * sum(along(q, lambda p, d: p[0] ** 2 * p[1] / 2 * d[1]) for q in pieces)
    made = 0.0
    opened = 0.0
    faces = 0
    for q in pieces:
        s = 2 * PI * along(q, lambda p, d: p[0] * math.hypot(*d))
        if q[-1] is None:
            opened += s
        else:
            made += s
            faces += 1
    return vol, mz, made, opened, faces


def radial(at_, w, t, r, b, big_r, internal):
    """The profile of a radial groove (spec/grooves.md § Radial grooves), extended 1 mm past the face
    into the air so that the reference's cut is clean; the pieces on the face carry role None."""
    s = 1.0 if internal else -1.0  # the floor at big_r + s t
    fr = big_r + s * t  # floor
    pts = []
    # from the near mouth on the face, round the groove, to the far mouth
    pieces = []
    if b > 0:
        pieces.append(("line", (big_r, at_ - b), (big_r + s * b, at_), "break_near"))
    if t - r - b > 1e-12:
        pieces.append(("line", (big_r + s * b, at_), (fr - s * r, at_), "flank_near"))
    if abs(w - 2 * r) < 1e-12:
        # the arcs meet: one half circle, the floor
        pieces.append(("arc", (fr - s * r, at_ + r), r, -PI / 2, PI / 2 if internal else -3 * PI / 2, "floor"))
    elif r > 0:
        c = (fr - s * r, at_ + r)
        b0 = -PI / 2
        b1 = 0.0 if internal else -PI
        pieces.append(("arc", c, r, b0, b1, "corner_near"))
    if w - 2 * r > 1e-12:
        pieces.append(("line", (fr, at_ + r), (fr, at_ + w - r), "floor"))
    if r > 0 and w - 2 * r > 1e-12:
        c = (fr - s * r, at_ + w - r)
        b0 = 0.0 if internal else PI
        pieces.append(("arc", c, r, b0, PI / 2, "corner_far"))
    if t - r - b > 1e-12:
        pieces.append(("line", (fr - s * r, at_ + w), (big_r + s * b, at_ + w), "flank_far"))
    if b > 0:
        pieces.append(("line", (big_r + s * b, at_ + w), (big_r, at_ + w + b), "break_far"))
    pieces.append(("line", (big_r, at_ + w + b), (big_r, at_ - b), None))
    del pts
    return pieces


def undercut(w, t, r, runout, big_r):
    """The profile of an undercut at zeta = 0 on an external face (spec/grooves.md § Undercuts)."""
    fr = big_r - t
    zf = w - t / math.tan(runout)
    pieces = []
    if t - r > 1e-12:
        pieces.append(("line", (big_r, 0.0), (fr + r, 0.0), "flank_near"))
    pieces.append(("arc", (fr + r, r), r, -PI / 2, -PI, "corner_near"))
    if zf - r > 1e-12:
        pieces.append(("line", (fr, r), (fr, zf), "floor"))
    pieces.append(("line", (fr, zf), (big_r, w), "runout"))
    pieces.append(("line", (big_r, w), (big_r, 0.0), None))
    return pieces


def face_profile(d, w, t, r, b):
    """The profile of a face groove: rho from the ring's axis, zeta into the material from the face."""
    ri, ro = d / 2, d / 2 + w
    pieces = []
    if b > 0:
        pieces.append(("line", (ri - b, 0.0), (ri, b), "break_inner"))
    if t - r - b > 1e-12:
        pieces.append(("line", (ri, b), (ri, t - r), "flank_inner"))
    if abs(w - 2 * r) < 1e-12:
        pieces.append(("arc", (ri + r, t - r), r, PI, 0.0, "floor"))
    elif r > 0:
        pieces.append(("arc", (ri + r, t - r), r, PI, PI / 2, "corner_inner"))
    if w - 2 * r > 1e-12:
        pieces.append(("line", (ri + r, t), (ro - r, t), "floor"))
    if r > 0 and w - 2 * r > 1e-12:
        pieces.append(("arc", (ro - r, t - r), r, PI / 2, 0.0, "corner_outer"))
    if t - r - b > 1e-12:
        pieces.append(("line", (ro, t - r), (ro, b), "flank_outer"))
    if b > 0:
        pieces.append(("line", (ro, b), (ro + b, 0.0), "break_outer"))
    pieces.append(("line", (ro + b, 0.0), (ri - b, 0.0), None))
    return pieces


def ref_wire(pieces, extend, axial=False, internal=False):
    """build123d code for the closed wire of a profile in the XZ plane (x = rho, z = zeta), with the
    mouth moved `extend` past the face into the air."""
    def v(p):
        return f"Vector({p[0]!r}, 0, {p[1]!r})"
    edges = []
    for q in pieces:
        if q[-1] is not None:
            a, m, b = at(q, 0)[0], at(q, 0.5)[0], at(q, 1)[0]
            if q[0] == "line":
                edges.append(f"Edge.make_line({v(a)}, {v(b)})")
            else:
                edges.append(f"Edge.make_three_point_arc({v(a)}, {v(m)}, {v(b)})")
        else:
            (r0, z0), (r1, z1) = q[1], q[2]
            if axial:
                p0, p1 = (r0, z0 - extend), (r1, z1 - extend)
            else:
                e = -extend if internal else extend
                p0, p1 = (r0 + e, z0), (r1 + e, z1)
            edges.append(f"Edge.make_line({v(q[1])}, {v(p0)})")
            edges.append(f"Edge.make_line({v(p0)}, {v(p1)})")
            edges.append(f"Edge.make_line({v(p1)}, {v(q[2])})")
    return "Wire([\n        " + ",\n        ".join(edges) + ",\n    ])"


# --- keyways ---------------------------------------------------------------------------------------

def seg_area(rc, h):
    """The area of a circle of radius rc below a chord at the height h above its bottom."""
    return rc * rc * math.acos((rc - h) / rc) - (rc - h) * math.sqrt(2 * rc * h - h * h)


def keyseat(big_r, b, t, length, end, cutter_d=None):
    """Volume V, the first moment Mu along u (from the axis), and the area change of a keyseat on a
    shaft of radius big_r, and the faces it makes. zeta-moments follow by symmetry about the middle
    of the plan."""
    uf = big_r - t
    us = lambda v: math.sqrt(big_r * big_r - v * v)  # noqa: E731
    h = lambda v: us(v) - uf  # noqa: E731
    cyl = lambda v: big_r / us(v)  # noqa: E731  # d(arc length)/dv on the face
    if end in ("round", "square"):
        if end == "round":
            ell = lambda v: length - b + 2 * math.sqrt(max(b * b / 4 - v * v, 0.0))  # noqa: E731
            side_len = length - b
            ends = gl(lambda th: h(b / 2 * math.sin(th)) * b / 2, 0.0, 2 * PI)
            floor = (length - b) * b + PI * b * b / 4
        else:
            ell = lambda v: length  # noqa: E731
            side_len = length
            ends = 2 * across(h, b)
            floor = length * b
        vol = across(lambda v: ell(v) * h(v), b)
        mu = across(lambda v: ell(v) * (us(v) ** 2 - uf ** 2) / 2, b)
        sides = 2 * side_len * h(b / 2)
        opened = across(lambda v: ell(v) * cyl(v), b)
        return vol, mu, floor + sides + ends - opened, 5
    rc = cutter_d / 2
    c = uf + rc
    area_v = lambda v: length * h(v) + seg_area(rc, h(v))  # noqa: E731
    vol = across(area_v, b)
    mu = across(lambda v: length * (us(v) ** 2 - uf ** 2) / 2 + c * seg_area(rc, h(v))
                - 2 / 3 * (rc * rc - (us(v) - c) ** 2) ** 1.5, b)
    floor = length * b
    sides = 2 * area_v(b / 2)
    ends = across(lambda v: 2 * rc * math.acos((rc - h(v)) / rc), b)
    opened = across(lambda v: (length + 2 * math.sqrt(rc * rc - (rc - h(v)) ** 2)) * cyl(v), b)
    return vol, mu, floor + sides + ends - opened, 5


def hub(big_r, b, t, length):
    """Volume, first moment along u and area change of a hub keyway through a bore of radius big_r
    over `length`, which ends at the body's caps, and the faces it makes."""
    top = big_r + t
    us = lambda v: math.sqrt(big_r * big_r - v * v)  # noqa: E731
    ax = across(lambda v: top - us(v), b)
    vol = length * ax
    mu = length * across(lambda v: (top * top - us(v) ** 2) / 2, b)
    made = b * length + 2 * length * (top - us(b / 2))
    opened = length * 2 * big_r * math.asin(b / (2 * big_r)) + 2 * ax
    return vol, mu, made - opened, 3


# --- cases -----------------------------------------------------------------------------------------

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


def valid(name, title, body, note, vol, area, com, lo, hi, faces, ref):
    if os.environ.get("GROOVES_DEBUG"):
        write(os.path.join(os.environ["GROOVES_DEBUG"], f"{name}.py"), REF_HEAD + ref)
    got = run_reference(ref)
    if abs(got["volume_mm3"] - vol) > 1e-9 * vol:
        sys.exit(f"{name}: volume {vol} vs build123d {got['volume_mm3']}")
    if abs(got["area_mm2"] - area) > 1e-9 * area:
        sys.exit(f"{name}: area {area} vs build123d {got['area_mm2']}")
    for a, b in zip(got["center_of_mass_mm"] + got["bbox_min_mm"] + got["bbox_max_mm"],
                    list(com) + list(lo) + list(hi)):
        if abs(a - b) > 1e-6:
            sys.exit(f"{name}: centre or box {com, lo, hi} vs build123d {got}")
    if got["topology"] != {"solids": 1, "faces": faces}:
        sys.exit(f"{name}: {faces} faces vs build123d {got['topology']}")
    expected = {
        "note": note, "codes": [], "volume_mm3": vol, "area_mm2": area,
        "center_of_mass_mm": [float(x) for x in com], "bbox_min_mm": [float(x) for x in lo],
        "bbox_max_mm": [float(x) for x in hi], "topology": {"solids": 1, "faces": faces},
    }
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source(name, title, body))
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + ref + "\n" + REF_TAIL)
    print("wrote", name)


def diag(name, title, body, code, at_, note, version="0.2"):
    text = source(name, title, body, version)
    lines = [i + 1 for i, t in enumerate(text.split("\n")) if at_ in t and not t.startswith("part ")]
    assert len(lines) == 1, (name, at_, lines)
    d = fresh(name)
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"),
          json.dumps({"codes": [code], "lines": lines, "fails": True, "note": note}, indent=2) + "\n")
    print("wrote", name)


def cylinder(r, h):
    return PI * r * r * h, 2 * PI * r * h + 2 * PI * r * r


def less(v0, a0, m0, vol, d_area, mom):
    """The body's measures less a removed region: volume, area, centre of mass."""
    v = v0 - vol
    return v, a0 + d_area, [(m0[i] - mom[i]) / v for i in range(3)]


def groove_case(name, title, body, note, pieces, big_r, start, a, body0, faces, ref_body, *, extra_faces=0,
                internal=False):
    """A groove on a cylindrical face, its profile from S along a."""
    v0, a0, c0, lo, hi, f0 = body0
    vol, mz, made, opened, made_faces = ring(pieces, big_r)
    # the ring's centroid is on the axis at S + (mz / vol) a
    mom = [vol * start[i] + mz * a[i] for i in range(3)]
    v, ar, com = less(v0, a0, [v0 * x for x in c0], vol, made - opened, mom)
    assert faces == f0 + made_faces + extra_faces, (name, faces, f0, made_faces)
    ref = (ref_body + "profile = " + ref_wire(pieces, 1.0, internal=internal) + "\n"
           + "cut = Solid.revolve(Face(profile), 360, Axis.Z)\n"
           + f"shape = shape - Plane(origin={tuple(map(float, start))}, x_dir={frame_x(a)}, "
           + f"z_dir={tuple(map(float, a))}).location * cut\n")
    valid(name, title, body, note, v, ar, com, lo, hi, faces, ref)


def frame_x(a):
    """The hole-frame rule: world Z x a normalized, or world X when a is parallel to world Z."""
    c = (-a[1], a[0], 0.0)
    n = math.hypot(c[0], c[1])
    return (1.0, 0.0, 0.0) if n < 1e-9 else (c[0] / n, c[1] / n, 0.0)


def cross(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


ROD = "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=12 mm\n  }\n  extrude rod from s.c distance=60 mm\n"
ROD_REF = "shape = Cylinder(12, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
v_rod, a_rod = cylinder(12, 60)
ROD0 = (v_rod, a_rod, (0, 0, 30), (-12, -12, 0), (12, 12, 60), 3)

# --- 1. a seal groove on a rod, with corner radii and edge breaks -----------------------------------
p1 = radial(10, 4.8, 2.9, 0.4, 0.3, 12, False)
groove_case(
    "grv_external", "A seal groove with corner radii and edge breaks on a rod",
    ROD + "  groove seal on=rod.side(s.c) from=rod.cap_end at=10 mm width=4.8 mm depth=2.9 mm r=0.4 mm break=0.3 mm\n"
    "  tag seal_floor = seal.floor\n  tag seal_near = seal.flank_near\n  tag seal_far = seal.corner_far\n",
    "A rod of diameter 24 along +Z, 0 to 60. The groove starts 10 mm from the end cap: S = (0, 0, 60), "
    "a = -Z, its flanks at zeta = 10 and 14.8 (z = 50 and 45.2), its floor at rho = 9.1, corner radii 0.4 "
    "and 45 deg breaks of 0.3 at the mouth. Volume: 2 pi int rho dA over the profile; area: the rod "
    "less the band the mouth opens (5.4 wide) plus the surfaces of revolution of the flanks, corners, "
    "floor and breaks (Pappus). The rod's side is cut in two. The tags use the roles floor, flank_near "
    "and corner_far.",
    p1, 12, (0, 0, 60), (0, 0, -1), ROD0, 11, ROD_REF, extra_faces=1,
)

# --- 2. a groove in a bore ----------------------------------------------------------------------------
BLOCK_BORE = ("  sketch b on plane.XY {\n    rect r corner=(-20 mm, -20 mm) w=40 mm h=40 mm\n  }\n"
              "  extrude block from b.r distance=30 mm\n"
              "  hole bore on=block.cap_end at=(0 mm, 0 mm) d=20 mm end=through_all\n")
BLOCK_BORE_REF = ("shape = Box(40, 40, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))"
                  " - Cylinder(10, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n")
v_bb = 40 * 40 * 30 - PI * 100 * 30
a_bb = 2 * (1600 - PI * 100) + 4 * 40 * 30 + 2 * PI * 10 * 30
BB0 = (v_bb, a_bb, (0, 0, 15), (-20, -20, 0), (20, 20, 30), 7)
p2 = radial(8, 3.6, 2.4, 0.2, 0.2, 10, True)
groove_case(
    "grv_internal", "A seal groove in a bore",
    BLOCK_BORE + "  groove port on=bore.wall from=block.cap_end at=8 mm width=3.6 mm depth=2.4 mm r=0.2 mm break=0.2 mm\n",
    "A block 40 x 40 x 30 with a through bore of diameter 20. The bore's wall is internal: the groove's "
    "floor is at rho = 10 + 2.4 = 12.4, from zeta = 8 to 11.6 below the top (S = (0, 0, 30), a = -Z), "
    "corner radii 0.2 and breaks of 0.2. The bore's wall is cut in two.",
    p2, 10, (0, 0, 30), (0, 0, -1), BB0, 15, BLOCK_BORE_REF, extra_faces=1, internal=True,
)

# --- 3. a full-radius groove: the corners meet, there is no floor ------------------------------------
p3 = radial(4, 1.6, 1.2, 0.8, 0.0, 12, False)
groove_case(
    "grv_full_radius", "A groove whose corner radii meet",
    ROD + "  groove ring on=rod.side(s.c) from=rod.cap_start at=4 mm width=1.6 mm depth=1.2 mm r=0.8 mm\n",
    "r = width / 2: the two corner arcs meet at the bottom, at rho = 10.8, and the half circle is the "
    "groove's floor; there are no corner faces. Its flanks run from the face down 0.4 to the arc. "
    "S = (0, 0, 0), a = +Z.",
    p3, 12, (0, 0, 0), (0, 0, 1), ROD0, 7, ROD_REF, extra_faces=1,
)

# --- 4. an undercut at a shoulder ------------------------------------------------------------------
STEP = ("  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
        "  extrude shaft from s.c distance=30 mm\n"
        "  sketch k on plane.XY {\n    circle c center=(0 mm, 0 mm) r=15 mm\n  }\n"
        "  extrude collar from k.c distance=10 mm\n")
# the collar's sketch is on plane.XY too, so it starts at z = 0 and overlaps the shaft; it is moved up
# by drawing it on a plane at z = 30 instead
STEP = ("  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=10 mm\n  }\n"
        "  extrude shaft from s.c distance=30 mm\n"
        "  sketch k on shaft.cap_end {\n    circle c center=(0 mm, 0 mm) r=15 mm\n  }\n"
        "  extrude collar from k.c distance=10 mm\n")
STEP_REF = ("shape = Cylinder(10, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))"
            " + Pos(0, 0, 30) * Cylinder(15, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))\n")
v_st = PI * 100 * 30 + PI * 225 * 10
a_st = PI * 100 + 2 * PI * 10 * 30 + PI * (225 - 100) + 2 * PI * 15 * 10 + PI * 225
c_st = (0, 0, (PI * 100 * 30 * 15 + PI * 225 * 10 * 35) / v_st)
ST0 = (v_st, a_st, c_st, (-15, -15, 0), (15, 15, 40), 5)
p4 = undercut(2.5, 0.4, 0.3, math.radians(15), 10)
groove_case(
    "grv_undercut", "An undercut at a shoulder",
    STEP + "  groove relief on=shaft.side(s.c) from=collar.cap_start width=2.5 mm depth=0.4 mm r=0.3 mm undercut\n"
    "  tag relief_runout = relief.runout\n",
    "A shaft of diameter 20 up to z = 30, then a collar of diameter 30 to z = 40. The undercut starts at "
    "the shoulder (the collar's start cap, z = 30): S = (0, 0, 30), a = -Z. It goes 0.4 deep, its corner "
    "radius 0.3 tangent to the shoulder's plane and the floor, the floor at rho = 9.6 to zeta = 2.5 - "
    "0.4 / tan 15 deg, then the run-out cone at 15 deg back to the face at zeta = 2.5. Its flank_near is "
    "a strip of the shoulder's plane from rho = 9.9 to 10, which joins the shoulder's face: the shoulder "
    "keeps its ID and is now the annulus 9.9 to 15.",
    p4, 10, (0, 0, 30), (0, 0, -1), ST0, 8, STEP_REF, extra_faces=-1,
)

# --- 5. a face groove --------------------------------------------------------------------------------
BLOCK = ("  sketch b on plane.XY {\n    rect r corner=(-30 mm, -30 mm) w=60 mm h=60 mm\n  }\n"
         "  extrude block from b.r distance=20 mm\n")
BLOCK_REF = "shape = Box(60, 60, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
p5 = face_profile(40, 3.8, 2.1, 0.3, 0.2)
vol5, mz5, made5, opened5, nf5 = ring(p5, axial=True)
v5, a5, c5 = less(60 * 60 * 20, 2 * 3600 + 4 * 60 * 20, [0, 0, 60 * 60 * 20 * 10], vol5, made5 - opened5,
                  [0, 0, vol5 * 20 - mz5])
ref5 = (BLOCK_REF + "profile = " + ref_wire(p5, 1.0, axial=True) + "\n"
        + "cut = Solid.revolve(Face(profile), 360, Axis.Z)\n"
        + "shape = shape - Plane(origin=(0, 0, 20), x_dir=(1, 0, 0), z_dir=(0, 0, -1)).location * cut\n")
valid(
    "grv_face", "A face seal groove",
    BLOCK + "  groove face on=block.cap_end center=(0 mm, 0 mm) d=40 mm width=3.8 mm depth=2.1 mm r=0.3 mm break=0.2 mm\n"
    "  tag face_floor = face.floor\n",
    "A block 60 x 60 x 20; on its top face (frame origin (0, 0, 20), x = +X) a ring groove about the "
    "centre: inner flank diameter 40, outer 47.6, 2.1 deep, corner radii 0.3, breaks of 0.2. The top face "
    "is cut in two (a disc and the rest).",
    v5, a5, c5, (-30, -30, 0), (30, 30, 20), 6 + 1 + nf5, ref5,
)

# --- keyways -----------------------------------------------------------------------------------------
SHAFT = "  sketch s on plane.XY {\n    circle c center=(0 mm, 0 mm) r=15 mm\n  }\n  extrude shaft from s.c distance=80 mm\n"
SHAFT_REF = "shape = Cylinder(15, 80, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
v_sh, a_sh = cylinder(15, 80)


def keyseat_case(name, title, body, note, big_r, b, t, at_, length, end, angle, start, a, dirn, body0, ref_body,
                 cutter_d=None):
    v0, a0, c0, lo, hi, f0 = body0
    vol, mu, d_area, nf = keyseat(big_r, b, t, length, end, cutter_d)
    x = frame_x(dirn)
    y = cross(dirn, x)
    ang = math.radians(angle)
    u = tuple(math.cos(ang) * x[i] + math.sin(ang) * y[i] for i in range(3))
    vv = cross(dirn, u)
    mid = at_ + length / 2
    # the axis point at S; the region's centroid is mid along a and mu / vol along u
    mom = [vol * (start[i] + mid * a[i]) + mu * u[i] for i in range(3)]
    v, ar, com = less(v0, a0, [v0 * q for q in c0], vol, d_area, mom)
    centre = tuple(float(start[i] + mid * a[i]) for i in range(3))
    if end == "round":
        cut = (f"plane = Plane(origin={centre}, x_dir={tuple(map(float, a))}, z_dir={u})\n"
               f"cut = plane.location * Pos(0, 0, {big_r - t!r}) * extrude(SlotOverall({float(length)!r}, {float(b)!r}), {t + 2.0!r})\n")
    elif end == "square":
        cut = (f"plane = Plane(origin={centre}, x_dir={tuple(map(float, a))}, z_dir={u})\n"
               f"cut = plane.location * Pos(0, 0, {big_r - t!r}) * Box({float(length)!r}, {float(b)!r}, {t + 2.0!r}, align=(Align.CENTER, Align.CENTER, Align.MIN))\n")
    else:
        rc = cutter_d / 2
        cz = big_r - t + rc
        cut = (f"plane = Plane(origin={centre}, x_dir={tuple(map(float, a))}, z_dir={u})\n"
               f"disc = Rot(90, 0, 0) * Cylinder({rc!r}, {float(b)!r})\n"
               f"cut = plane.location * (Pos({-length / 2!r}, 0, {cz!r}) * disc + Pos({length / 2!r}, 0, {cz!r}) * disc"
               f" + Pos(0, 0, {cz!r}) * Box({float(length)!r}, {float(b)!r}, {2 * rc!r}))\n")
    ref = ref_body + cut + "shape = shape - cut\n"
    del vv
    valid(name, title, body, note, v, ar, com, lo, hi, f0 + nf, ref)


SH0 = (v_sh, a_sh, (0, 0, 40), (-15, -15, 0), (15, 15, 80), 3)
keyseat_case(
    "key_round", "A keyseat with round ends",
    SHAFT + "  keyway k on=shaft.side(s.c) from=shaft.cap_end at=10 mm length=40 mm width=10 mm depth=5 mm\n"
    "  tag key_floor = k.floor\n  tag key_a = k.side_a\n  tag key_near = k.end_near\n",
    "A shaft of diameter 30 along +Z, 0 to 80. The keyseat starts 10 mm from the end cap (S = (0, 0, 80), "
    "a = -Z) and is 40 long overall, 10 wide, its floor 5 below the crest line at u = 10; dir = +Z, so x = "
    "+X and u = +X at angle 0. Its plan is a slot with half-circle ends of radius 5. Volume int l(v) h(v) "
    "dv with h(v) = sqrt(R^2 - v^2) - (R - depth) and l(v) the slot's length at v.",
    15, 10, 5, 10, 40, "round", 0, (0, 0, 80), (0, 0, -1), (0, 0, 1), SH0, SHAFT_REF,
)
keyseat_case(
    "key_square", "A keyseat with square ends at 90 deg",
    SHAFT + "  keyway k on=shaft.side(s.c) from=shaft.cap_start at=5 mm length=30 mm width=8 mm depth=4 mm end=square angle=90 deg\n",
    "The shaft of key_round, a keyseat from the start cap (S = (0, 0, 0), a = +Z), 5 to 35 along the "
    "axis, 8 wide and 4 deep, with plane ends; angle 90 deg turns u from x = +X to y = dir x x = +Y.",
    15, 8, 4, 5, 30, "square", 90, (0, 0, 0), (0, 0, 1), (0, 0, 1), SH0, SHAFT_REF,
)
SHAFT_X = "  sketch s on plane.YZ {\n    circle c center=(0 mm, 0 mm) r=15 mm\n  }\n  extrude shaft from s.c distance=80 mm\n"
SHAFT_X_REF = "shape = Rot(0, 90, 0) * Cylinder(15, 80, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
SHX0 = (v_sh, a_sh, (40, 0, 0), (0, -15, -15), (80, 15, 15), 3)
keyseat_case(
    "key_sled", "A sled-runner keyseat at 30 deg",
    SHAFT_X + "  keyway k on=shaft.side(s.c) from=shaft.cap_start at=20 mm length=25 mm width=8 mm depth=4 mm end=sled cutter_d=40 mm angle=30 deg\n",
    "A shaft of diameter 30 along +X, 0 to 80. dir = +X: x = Z x dir = +Y, y = dir x x = +Z, and u at 30 "
    "deg is (0, cos 30, sin 30). The floor runs from x = 20 to 45, 4 below the crest line; a cutter of "
    "diameter 40, its centre 16 above the floor's level, runs out 12 beyond each end at the crest line. "
    "For each v across the width, the cut in the plane (zeta, u) is the rectangle over the floor plus "
    "the circle's segment below the face.",
    15, 8, 4, 20, 25, "sled", 30, (0, 0, 0), (1, 0, 0), (1, 0, 0), SHX0, SHAFT_X_REF, cutter_d=40,
)

# --- a hub keyway --------------------------------------------------------------------------------
HUB = ("  sketch b on plane.XY {\n    rect r corner=(-25 mm, -25 mm) w=50 mm h=50 mm\n  }\n"
       "  extrude hub from b.r distance=30 mm\n"
       "  hole bore on=hub.cap_end at=(0 mm, 0 mm) d=30 mm end=through_all\n")
HUB_REF = ("shape = Box(50, 50, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))"
           " - Cylinder(15, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n")
v_hb = 50 * 50 * 30 - PI * 225 * 30
a_hb = 2 * (2500 - PI * 225) + 4 * 50 * 30 + 2 * PI * 15 * 30
vol9, mu9, da9, nf9 = hub(15, 8, 3.3, 30)
# dir = +Z, x = +X, angle 90: u = +Y; the keyway spans z = 0 to 30, its centroid at z = 15
v9, a9, c9 = less(v_hb, a_hb, [0, 0, v_hb * 15], vol9, da9, [0, mu9, vol9 * 15])
valid(
    "key_hub", "A keyway through a hub",
    HUB + "  keyway k on=bore.wall width=8 mm depth=3.3 mm angle=90 deg\n  tag key_floor = k.floor\n",
    "A hub 50 x 50 x 30 with a bore of diameter 30. The keyway runs through the bore's length: 8 wide, "
    "its floor 3.3 beyond the bore's crest line, at u = 18.3; dir = +Z, x = +X, angle 90 deg: u = +Y. "
    "Both caps lose the keyway's cross-section; the bore's wall stays one face.",
    v9, a9, c9, (-25, -25, 0), (25, 25, 30), 7 + nf9,
    HUB_REF + "cut = Pos(0, 18.3 / 2, 15) * Box(8, 18.3, 30)\nshape = shape - cut\n",
)

# --- errors --------------------------------------------------------------------------------------------
G = "  groove g on=rod.side(s.c) from=rod.cap_end "
diag("grv_err_face", "A groove on an edge",
     ROD + "  groove g on=edge(rod.side(s.c) & rod.cap_end) from=rod.cap_end at=5 mm width=2 mm depth=1 mm\n",
     "E5002", "groove g", "on= is a cylindrical or planar face.")
diag("grv_err_extent", "A groove past the face's end",
     ROD + G + "at=58 mm width=4 mm depth=1 mm\n",
     "E5001", "groove g", "at + width = 62 passes the face's extent, 60.")
diag("grv_err_radius", "A corner radius wider than half the groove",
     ROD + G + "at=5 mm width=2 mm depth=2 mm r=1.2 mm\n",
     "E5001", "groove g", "r may be at most width / 2 = 1.")
diag("grv_err_break", "Corner radius and break deeper than the groove",
     ROD + G + "at=5 mm width=4 mm depth=1 mm r=0.6 mm break=0.6 mm\n",
     "E5001", "groove g", "r + break = 1.2 exceeds depth = 1.")
diag("grv_err_depth", "An external groove reaching the axis",
     ROD + G + "at=5 mm width=4 mm depth=12 mm\n",
     "E5001", "groove g", "On an external face depth < R = 12.")
diag("grv_err_undercut_at", "An undercut with at=",
     STEP + "  groove g on=shaft.side(s.c) from=collar.cap_start at=1 mm width=2.5 mm depth=0.4 mm r=0.3 mm undercut\n",
     "E5001", "groove g", "An undercut starts at S: at= is not allowed.")
diag("grv_err_runout", "An undercut too short for its run-out",
     STEP + "  groove g on=shaft.side(s.c) from=collar.cap_start width=1.5 mm depth=0.4 mm r=0.3 mm undercut\n",
     "E5001", "groove g", "width must be at least r + depth / tan(runout) = 0.3 + 0.4 / tan 15 deg = 1.793.")
diag("grv_err_face_from", "A face groove with from=",
     BLOCK + "  groove g on=block.cap_end center=(0 mm, 0 mm) d=40 mm from=block.cap_start width=3 mm depth=2 mm\n",
     "E5001", "groove g", "from= belongs to a groove on a cylindrical face.")
diag("grv_err_version", "groove under format 0.1",
     ROD + G + "at=5 mm width=2 mm depth=1 mm\n",
     "E0103", "groove g", "groove is a keyword from format 0.2.", version="0.1")
K = "  keyway k on=shaft.side(s.c) from=shaft.cap_end "
diag("key_err_hub_length", "A hub keyway with a length",
     HUB + "  keyway k on=bore.wall length=20 mm width=8 mm depth=3.3 mm\n",
     "E5001", "keyway k", "A hub keyway runs through the bore; length= is not allowed.")
diag("key_err_short", "A round-ended keyseat shorter than its width",
     SHAFT + K + "at=10 mm length=8 mm width=10 mm depth=5 mm\n",
     "E5001", "keyway k", "end=round needs length >= width.")
diag("key_err_cutter", "cutter_d= without end=sled",
     SHAFT + K + "at=10 mm length=30 mm width=10 mm depth=5 mm cutter_d=40 mm\n",
     "E5001", "keyway k", "cutter_d= goes with end=sled.")
diag("key_err_sled", "end=sled without cutter_d=",
     SHAFT + K + "at=10 mm length=30 mm width=10 mm depth=5 mm end=sled\n",
     "E5001", "keyway k", "end=sled needs cutter_d=.")
diag("key_err_depth", "A keyseat too shallow to span its width",
     SHAFT + K + "at=10 mm length=30 mm width=10 mm depth=0.5 mm\n",
     "E5001", "keyway k",
     "The face's arc over the width is 15 - sqrt(15^2 - 5^2) = 0.858 high; depth must exceed it.")
diag("key_err_end", "An end other than round, square or sled",
     SHAFT + K + "at=10 mm length=30 mm width=10 mm depth=5 mm end=flat\n",
     "E2501", "keyway k", "end= is round, square or sled.")
diag("key_err_version", "keyway under format 0.1",
     SHAFT + K + "at=10 mm length=30 mm width=10 mm depth=5 mm\n",
     "E0103", "keyway k", "keyway is a keyword from format 0.2.", version="0.1")
diag("key_err_name", "keyway declared as a name",
     "  param keyway = 3 mm\n" + SHAFT,
     "E1104", "param keyway", "keyway is a keyword of format 0.2 and not soft.")
