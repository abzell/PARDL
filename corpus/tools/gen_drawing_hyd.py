#!/usr/bin/env python3
"""The phase 4 gate of drawings (PARDL#84): a conformance drawing of each hydraulic part, and an
assembly drawing with a parts list and balloons, each over a sweep of its model's parameters.

Writes the `hdw_*` cases. Each part drawing has a title block, the views a machinist needs, a
section through the main bore, a detail where it helps, the functional dimensions (driven, with the
tolerances of the part's PMI where it has them), hole callouts and notes; the assembly drawing of
`asm_cylinder_basic` has an overall dimension, a parts list and a balloon on every part. The part
files are the hydraulic parts with their PMI (`corpus/hyd_*`, written by gen_hydraulic.py, which
must run first), and the assembly that of `asm_cylinder_basic`.

For the default build and for every parameter set of the sweep (at least ten per drawing, across
the model's configurations) the expected results are: no diagnostic (so no `E9xxx` and no
collision warning), and the value of every dimension, in closed form from the parameters. The
generator places every view, dimension, callout, note and balloon by the rules of spec/drawing.md
(the helpers of gen_drawing_views.py, gen_drawing_dims.py and gen_drawing_tables.py) and asserts
at each parameter set that the views keep to the frame and apart, and that no two texts or balloons
overlap (spec/drawing.md § Collisions): the placement rule keeps the drawing clean over the sweep.

Usage: python3 corpus/tools/gen_drawing_hyd.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT  # noqa: E402
import gen_drawings as gd  # noqa: E402
import gen_drawing_dims as dd  # noqa: E402
import gen_drawing_tables as dt  # noqa: E402
import gen_drawing_views as gv  # noqa: E402
from gen_drawing_dims import SQ, Dims, Fmt, V, line, lines_of, point  # noqa: E402
from gen_drawing_views import X, Y, Z, View, box_solid, cross, dot, neg, orientation, projected  # noqa: E402

EPS = 1e-6
DATE = "2026-12-16"


# --- geometry of derived views (spec/drawing.md § Derived views) ---------------------------------

def section_frame(parent, d):
    """(e, u, r) of a section whose cut runs along the model direction `d` in its parent: the eye
    e x d, and the parent's u and r turned a quarter turn about the cut line."""
    e, u, r = parent
    es = cross(e, d)

    def turn(v):
        return tuple(dot(v, d) * a + dot(v, e) * b - dot(v, es) * c for a, b, c in zip(d, es, e))
    return es, turn(u), turn(r)


class Detail:
    """A detail's map: the parent's plane around `c`, at `at` on the sheet, scale `s`."""

    def __init__(self, name, c, radius, at, s, sheet="s1"):
        self.name, self.sheet, self.scale = name, sheet, s
        self.mid, self.center = c, at
        self.box = (at[0] - radius * s, at[1] - radius * s, at[0] + radius * s, at[1] + radius * s)


def frame_of(v, captioned):
    """A view's frame: its box, raised 10 mm for a caption (spec/drawing.md § Labels and captions)."""
    l, b, r, t = v.box
    return (l, b, r, t + (10.0 if captioned else 0.0))


def check_views(views, tname, tables=()):
    """Every view's frame within the sheet's frame, apart from the others, from the template's
    rectangles and from the tables (spec/drawing.md § Placement: E9010, E9011)."""
    fl, fb, fr, ft = gd.frame(gd.STD[tname])
    keep = gv.keepouts(tname) + [tuple(t) for t in tables]
    frames = [(name, frame_of(v, cap)) for name, (v, cap) in views.items()]
    for name, (l, b, r, t) in frames:
        assert l >= fl - EPS and b >= fb - EPS and r <= fr + EPS and t <= ft + EPS, (name, (l, b, r, t))
        for k in keep + [f for n, f in frames if n != name]:
            assert min(r, k[2]) - max(l, k[0]) <= EPS or min(t, k[3]) - max(b, k[1]) <= EPS, (name, k)


def note(at, text):
    return dd.ann("note", None, sheet="s1", texts=lines_of(text, at, "left"))


def callout(D, view, c, r, label, w=(SQ, SQ)):
    """A hole callout on the circle of centre `c` (the view's plane) and radius `r` (the model):
    its leader from C + rho w, its lines from C + (rho + 10 mm) w."""
    tip = (c[0] + r * w[0], c[1] + r * w[1])
    return D.leader(view, "hole_callout", tip, w, label)


def stacked(D, view, specs):
    """The offsets of the auto-placed linear and side-on diameter dimensions of a view (by `m` and
    side, in order of value, then statement order: 10 + 7 k mm)."""
    return dd.stacked(D, view, specs)


def num(f, v):
    return f.length(v)


# --- the parts ----------------------------------------------------------------------------------

def tap(designation):
    """The tap drill of a metric or unified thread (spec/features.md § Tapped holes: nominal less the
    pitch), from the thread table (spec/tables/threads.toml)."""
    if designation.startswith("M"):
        size, _, pitch = designation.partition("x")
        return float(size[1:]) - float(pitch)
    size, tpi = designation.split()[0].split("-")
    whole, _, frac = size.partition("/")
    inches = float(whole) / float(frac) if frac else float(whole)
    return (inches - 1 / float(tpi)) * 25.4


# Each part: (case, part file, PMI standard) and a layout function of its parameters that returns
# (views: {name: (V, captioned)}, annotations: {name: ann}, dimensions: {name: value}).

def clevis(p):
    """The rod clevis: an ISO A3 sheet; front, top and left views, a section through the pin bore."""
    pin, jaw, thread = p["pin_dia"], p["jaw_thk"], p["thread"]
    W = 13 + jaw
    D = Dims(Fmt())
    body = [box_solid(0, 70, -W, W, -20, 20)]
    ff = orientation("front")
    front = View("front", "s1", ff, 1, body, center=(100, 210))
    top = View("top", "s1", projected(ff, "down", False), 1, body, parent=front, direction="down", gap=50)
    left = View("left", "s1", projected(ff, "right", False), 1, body, parent=front, direction="right", gap=50)
    sec = View("sec_a", "s1", section_frame(ff, Z), 1, [box_solid(50, 70, -W, W, -20, 20)], center=(300, 210))
    assert sec.r == neg(Y) and sec.u == Z and left.e == neg(X)
    F, T, L = V(front), V(top), V(left)
    # elements, in each view's plane: front (x, z), top (x, y), left (-y, z)
    left_t = line((0, -W), (0, W), [])
    right1_t = line((70, -W + 4), (70, -13), [])          # the lower jaw's end, less its nose round
    floor_t = line((30, -9), (30, 9), [])                  # the slot's floor, less its root rounds
    top_t, bottom_t = line((0, W), (66, W), []), line((0, -W), (66, -W), [])
    inner_a, inner_b = line((34, 13), (70, 13), []), line((34, -13), (70, -13), [])
    cap0_f, cap1_f = line((0, -20), (70, -20), []), line((0, 20), (70, 20), [])
    left_f = line((0, -20), (0, 20), [])
    bore_f = point((50, 0), [])
    off_t = stacked(D, T, [("length", left_t, right1_t, "aligned", 70), ("width", top_t, bottom_t, "aligned", 2 * W),
                           ("gap", inner_a, inner_b, "aligned", 26), ("slot", floor_t, right1_t, "aligned", 40)])
    off_f = stacked(D, F, [("height", cap0_f, cap1_f, "aligned", 40)])
    td = tap(thread)
    anns = {
        "length": D.linear(T, left_t, right1_t, value=70, offset=off_t["length"]),
        "height": D.linear(F, cap0_f, cap1_f, value=40, offset=off_f["height"]),
        "bore_at": D.linear(F, left_f, bore_f, "horizontal", value=50, offset=17),
        "bore_d": D.round_end_on(F, "diameter", (50, 0), pin / 2, (SQ, SQ), tol=("class", "H9")),
        "width": D.linear(T, top_t, bottom_t, value=2 * W, offset=off_t["width"]),
        "gap": D.linear(T, inner_a, inner_b, value=26, tol=("class", "H11"), offset=off_t["gap"]),
        "slot": D.linear(T, floor_t, right1_t, value=40, offset=off_t["slot"]),
        "rod": callout(D, L, (0, 0), td / 2, f"⌀{num(D.f, td)} ↧28\n{thread} ↧28"),
        "n1": note((30, 60), "Material: AISI 1045\nBreak all sharp edges"),
    }
    dims = {"length": 70, "height": 40, "bore_at": 50, "bore_d": pin, "width": 2 * W, "gap": 26, "slot": 40}
    return {"front": (F, False), "top": (T, False), "left": (L, False), "sec_a": (V(sec), True)}, anns, dims


def end_cap(p):
    """The end cap: an ISO A3 sheet; the top view, a section through the port and a detail of its
    counterbore."""
    od, t, pd = p["cap_od"], p["cap_t"], p["pilot_d"]
    R = od / 2
    D = Dims(Fmt())
    solids = [gv.Solid([], [((0, 0, 0), Z, R), ((0, 0, t), Z, R)]),
              gv.Solid([], [((0, 0, -6), Z, pd / 2), ((0, 0, 0), Z, pd / 2)])]
    tf = orientation("top")
    top = View("top", "s1", tf, 1, solids, center=(120, 170))
    sf = section_frame(tf, neg(X))
    assert sf == (neg(Y), Z, X)
    sec = View("sec_a", "s1", sf, 1, solids, center=(300, 170))
    det = Detail("det_b", (0, 30), 14, (300, 240), 2)
    assert t - 2 > 16 and t < 44 and t != 31, "the detail holds the counterbore at every thickness"
    T, S, B = V(top), V(sec), V(det)
    # the section's plane is (x, z): the cap's faces and the pilot's
    cap0, cap1 = line((-R, 0), (R, 0), []), line((-(R - 2), t), (R - 2, t), [])
    pilot1 = line((-pd / 2, -6), (pd / 2, -6), [])
    od_l, od_r = line((-R, 0), (-R, t - 2), [], d=(0, 1)), line((R, 0), (R, t - 2), [], d=(0, 1))
    pl_l, pl_r = line((-pd / 2, -6), (-pd / 2, 0), [], d=(0, 1)), line((pd / 2, -6), (pd / 2, 0), [], d=(0, 1))
    off_s = stacked(D, S, [("od", od_l, od_r, "aligned", od), ("thick", cap0, cap1, "aligned", t),
                           ("pilot", pl_l, pl_r, "aligned", pd), ("step", pilot1, cap0, "aligned", 6)])
    # the detail: the top face around the counterbore and its floor, 2 mm down
    top_d, floor_d = line((-15, t), (15, t), []), line((-15, t - 2), (15, t - 2), [])
    cb_l, cb_r = line((-15, t - 2), (-15, t), [], d=(0, 1)), line((15, t - 2), (15, t), [], d=(0, 1))
    td = tap("7/8-14 UNF")
    anns = {
        "od": D.linear(S, od_l, od_r, value=od, prefix="⌀", offset=off_s["od"]),
        "thick": D.linear(S, cap0, cap1, value=t, offset=off_s["thick"]),
        "pilot": D.linear(S, pl_l, pl_r, value=pd, prefix="⌀", tol=("class", "f7"), offset=off_s["pilot"]),
        "step": D.linear(S, pilot1, cap0, value=6, offset=off_s["step"]),
        "cb_depth": D.linear(B, top_d, floor_d, value=2, offset=10),
        "cb_d": D.linear(B, cb_l, cb_r, value=30, prefix="⌀", offset=10),
        "ties_c": callout(D, T, (50, 0), 7, "4× ⌀14"),
        "port_c": callout(D, T, (0, 0), td / 2, f"⌀{num(D.f, td)} ↧16\n7/8-14 UNF ↧16\n⌴ ⌀30 ↧2"),
        "n1": note((30, 60), "Material: EN-GJS-400\nBreak all sharp edges"),
    }
    # the rim's chamfer, cut through its axis: from radius R at z = t - 2 to R - 2 at z = t, on the
    # right of the section (the outlines' middles are level), its leader away from the axis
    # The section's cut is split by the through tie holes at x = +-50 into three faces (the blind
    # port and the pilot join the middle one), ordered by their centroids' x: the rim meets #3
    rim = "rim.face(cap.cap_end & cap.side(cap_sk.c))"
    assert 50 + 7 < R - 2 and pd / 2 < 50 - 7
    tip, w = dd.cone_outline(S, (0, 0, 0), Z, [(t - 2, R), (t, R - 2)], inward=False)
    assert dd.close2(tip, (R - 1, t - 1)) and dd.close2(w, (SQ, SQ)), (tip, w)
    anns["rim_c"] = D.leader(S, "chamfer", tip, w, "2 × 45°",
                             sources=[sorted([gv.edge("cap.cap_end", rim), gv.edge("cap.side(cap_sk.c)", rim),
                                              gv.edge(rim, "cut(sec_a)#3")])],
                             value=[2.0, 45.0], text="2 × 45°")
    dims = {"od": od, "thick": t, "pilot": pd, "step": 6, "cb_depth": 2, "cb_d": 30, "rim_c": [2.0, 45.0]}
    return {"top": (T, False), "sec_a": (S, True), "det_b": (B, True)}, anns, dims


def grease_pin(p):
    """The grease pin: an ISO A3 sheet; the back view, a section through its axis and an end view."""
    d, n = p["pin_d"], p["pin_len"]
    r = d / 2
    D = Dims(Fmt())
    solids = [gv.Solid([], [((0, 0, 0), Z, r), ((0, 0, n), Z, r)])]
    bf = orientation("back")
    front = View("front", "s1", bf, 1, solids, center=(90, 150))
    sf = section_frame(bf, Z)
    assert sf == (X, Z, Y)
    sec = View("sec_a", "s1", sf, 1, solids, center=(190, 150))
    end = View("end", "s1", orientation("bottom"), 1, solids, center=(300, 200))
    F, S, E = V(front), V(sec), V(end)
    # the back view's plane is (-x, z), the section's (y, z), the end view's (x, -y)
    cap0, cap1 = line((-(r - 2), 0), (r - 2, 0), []), line((-(r - 2), n), (r - 2, n), [])
    side_l, side_r = line((-r, 2), (-r, n - 2), [], d=(0, 1)), line((r, 2), (r, n - 2), [], d=(0, 1))
    cross_f = point((0, n / 2), [])
    gr = r - 1.5
    fl_lo, fl_hi = line((-r, n / 2 - 4), (r, n / 2 - 4), []), line((-r, n / 2 + 4), (r, n / 2 + 4), [])
    gd_l, gd_r = line((-gr, n / 2 - 4), (-gr, n / 2 + 4), [], d=(0, 1)), line((gr, n / 2 - 4), (gr, n / 2 + 4), [], d=(0, 1))
    off_f = stacked(D, F, [("length", cap0, cap1, "aligned", n), ("dia", side_l, side_r, "aligned", d),
                           ("cross_at", cap0, cross_f, "aligned", n / 2)])
    off_s = stacked(D, S, [("groove_w", fl_lo, fl_hi, "aligned", 8), ("groove_d", gd_l, gd_r, "aligned", 2 * gr)])
    anns = {
        "length": D.linear(F, cap0, cap1, value=n, offset=off_f["length"]),
        "dia": D.linear(F, side_l, side_r, value=d, prefix="⌀", tol=("class", "f7"), offset=off_f["dia"]),
        "cross_at": D.linear(F, cap0, cross_f, value=n / 2, offset=off_f["cross_at"]),
        "groove_w": D.linear(S, fl_lo, fl_hi, value=8, offset=off_s["groove_w"]),
        "groove_d": D.linear(S, gd_l, gd_r, value=2 * gr, prefix="⌀", offset=off_s["groove_d"]),
        "axial_c": callout(D, E, (0, 0), 4, f"⌀8 ↧{num(D.f, n / 2)}"),
        "cross_c": callout(D, F, (0, n / 2), 3, f"⌀6 ↧{num(D.f, r + 2)}"),
        "n1": note((240, 80), "Material: AISI 1045\nBreak all sharp edges"),
    }
    # the chamfer of the upper end, seen side on in the back view: from radius r at z = n - 2 to
    # r - 2 at z = n; the outlines' middles are level, so the one of greater q . r (x = -r), its
    # leader away from the axis
    ends = "ends.face(pin.cap_end & pin.side(pin_sk.c)#2)"
    tip, w = dd.cone_outline(F, (0, 0, 0), Z, [(n - 2, r), (n, r - 2)], inward=False)
    assert dd.close2(tip, (r - 1, n - 1)) and dd.close2(w, (SQ, SQ)), (tip, w)
    anns["ends_c"] = D.leader(F, "chamfer", tip, w, "2 × 45°",
                              sources=[sorted([gv.edge("pin.cap_end", ends), gv.edge("pin.side(pin_sk.c)#2", ends),
                                               f"silhouette({ends})#1", f"silhouette({ends})#2"])],
                              value=[2.0, 45.0], text="2 × 45°")
    dims = {"length": n, "dia": d, "cross_at": n / 2, "groove_w": 8, "groove_d": d - 3, "ends_c": [2.0, 45.0]}
    return {"front": (F, False), "end": (E, False), "sec_a": (S, True)}, anns, dims


def manifold(p):
    """The manifold: an ISO A3 sheet; the top view, a section along the gallery and the left view."""
    n, w, h = p["len"], p["wid"], p["ht"]
    D = Dims(Fmt())
    block = [box_solid(0, n, 0, w, 0, h)]
    tf = orientation("top")
    top = View("top", "s1", tf, 1, block, center=(140, 210))
    sf = section_frame(tf, neg(X))       # the plane of the gallery's connector, flipped
    sec = View("sec_a", "s1", sf, 1, [box_solid(0, n, w / 2, w, 0, h)], center=(140, 110))
    left = View("left", "s1", orientation("left"), 1, block, center=(300, 110))
    T, S, L = V(top), V(sec), V(left)
    s = (n - 40) / 3
    lf, rf = line((0, 0), (0, w), []), line((n, 0), (n, w), [])
    bf, tff = line((0, 0), (n, 0), []), line((0, w), (n, w), [])
    port1, port2 = point((20, w / 2), []), point((20 + s, w / 2), [])
    off_t = stacked(D, T, [("length", lf, rf, "aligned", n), ("width", bf, tff, "aligned", w),
                           ("port_x", lf, port1, "horizontal", 20), ("pitch", port1, port2, "horizontal", s)])
    cap0_s, cap1_s = line((0, 0), (n, 0), []), line((0, h), (n, h), [])
    cap0_l, gallery_l = line((-w, 0), (0, 0), []), point((-w / 2, h / 2), [])
    anns = {
        "length": D.linear(T, lf, rf, value=n, offset=off_t["length"]),
        "width": D.linear(T, bf, tff, value=w, offset=off_t["width"]),
        "port_x": D.linear(T, lf, port1, "horizontal", value=20, offset=off_t["port_x"]),
        "pitch": D.linear(T, port1, port2, "horizontal", value=s, offset=off_t["pitch"]),
        "height": D.linear(S, cap0_s, cap1_s, value=h, offset=10),
        "gallery_z": D.linear(L, cap0_l, gallery_l, "vertical", value=h / 2, offset=10),
        "ports_c": callout(D, T, (20, w / 2), tap("M18x1.5") / 2,
                           f"4× ⌀16,5 ↧{num(D.f, h - 14)}\nM18x1.5 ↧{num(D.f, h - 14)}"),
        "mounts_c": callout(D, T, (8, 8), 4.5, "4× ⌀9"),
        "gallery_c": callout(D, L, (-w / 2, h / 2), 6, f"⌀12 ↧{num(D.f, n - 10)}"),
        "cross_c": callout(D, S, (n / 2, h / 2), 4, f"⌀8 ↧{num(D.f, w - 10)}"),
        "n1": note((30, 40), "Material: 6061-T6\nBreak all sharp edges"),
    }
    dims = {"length": n, "width": w, "port_x": 20, "pitch": s, "height": h, "gallery_z": h / 2}
    return {"top": (T, False), "sec_a": (S, True), "left": (L, False)}, anns, dims


def rod_eye(p):
    """The rod eye: an ASME B sheet in third angle; front, bottom and right views, a section through
    the bearing bore."""
    eod, ew, bore, sd, sl = p["eye_od"], p["eye_w"], p["bore"], p["shank_d"], p["shank_len"]
    assert sd != ew and sl > eod / 2 + 5 and sl - 24 > bore / 2 + 1, "the thread stays clear of the bore"
    D = Dims(Fmt("asme"))
    solids = [box_solid(-eod / 2, eod / 2, -ew / 2, ew / 2, -eod / 2, eod / 2),
              box_solid(0, sl, -sd / 2, sd / 2, -sd / 2, sd / 2)]
    # the extents are those of the eye's disc and the shank: the boxes give them
    ff = orientation("front")
    front = View("front", "s1", ff, 1, solids, center=(150, 170))
    bottom = View("top", "s1", projected(ff, "down", True), 1, solids, parent=front, direction="down", gap=40)
    right = View("side", "s1", projected(ff, "right", True), 1, solids, parent=front, direction="right", gap=50)
    sf = section_frame(ff, X)
    assert sf == (Z, Y, X)
    sec = View("sec_a", "s1", sf, 1, solids, center=(330, 100))
    F, Bv, R, S = V(front), V(bottom), V(right), V(sec)
    # front (x, z); bottom (x, -y); section (x, y); right (y, z)
    seat_f = point((0, 0), [])
    end_f = line((sl, -sd / 2), (sl, sd / 2), [])
    x0 = math.sqrt((eod / 2) ** 2 - (sd / 2) ** 2)      # where the shank leaves the eye
    lo = -eod / 2
    w0, w1 = line((lo, -ew / 2), (eod / 2, -ew / 2), []), line((lo, ew / 2), (eod / 2, ew / 2), [])
    sh_a, sh_b = line((x0, -sd / 2), (sl, -sd / 2), [], d=(1, 0)), line((x0, sd / 2), (sl, sd / 2), [], d=(1, 0))
    # the bore wall's extent along its axis (y): inside the eye, between the chamfers; where the
    # shank is wider than the eye its stubs stand past the eye's faces. The eye is drawn on plane.XZ
    # (normal -Y) and extruded both ways, so `cap_start` is the face y = +ew/2; the bore drills
    # from it along -y, starting 0.5 mm above it (spec/features.md § Hole frames): it goes through
    # the stub at -y and cuts the one at +y only to ew/2 + 0.5
    lo, hi = -(ew / 2 - 1.5), ew / 2 - 1.5
    if sd > ew:
        lo, hi = -sd / 2, min(sd / 2, ew / 2 + 0.5)
    seat_l = line((-bore / 2, lo), (-bore / 2, hi), [], d=(0, 1))
    seat_r = line((bore / 2, lo), (bore / 2, hi), [], d=(0, 1))
    off_b = stacked(D, Bv, [("width", w0, w1, "aligned", ew), ("shank_d", sh_a, sh_b, "aligned", sd)])
    # the eye's circle is whole in the front view when the shank stays between its faces; else the
    # longest piece is the arc opposite the shank, its middle on -x
    w_eye = (SQ, SQ) if sd < ew else (-1.0, 0.0)
    td = tap("M12x1.25")
    anns = {
        "eye_d": D.round_end_on(F, "diameter", (0, 0), eod / 2, w_eye),
        "seat_d": D.linear(S, seat_l, seat_r, value=bore, prefix="⌀", tol=("class", "M7"), offset=10),
        "reach": D.linear(F, seat_f, end_f, "horizontal", value=sl, offset=10),
        "width": D.linear(Bv, w0, w1, value=ew, tol=("pm", 0.1), offset=off_b["width"]),
        "shank_d": D.linear(Bv, sh_a, sh_b, value=sd, prefix="⌀", tol=("dev", 0.0, -0.1), offset=off_b["shank_d"]),
        "thread_c": callout(D, R, (0, 0), td / 2, f"⌀{num(D.f, td)} ↧24\nM12x1.25 ↧24"),
        "n1": note((30, 40), "MATERIAL: AISI 1045\nBREAK ALL SHARP EDGES"),
    }
    dims = {"eye_d": eod, "seat_d": bore, "reach": sl, "width": ew, "shank_d": sd}
    return {"front": (F, False), "top": (Bv, False), "side": (R, False), "sec_a": (S, True)}, anns, dims


def tie_rod_head(p):
    """The tie-rod head: an ASME B sheet in third angle; the top view, a section through the rod bore
    and the right view of the port."""
    hd, th, bo = p["head"], p["thick"], p["bore"]
    a = hd / 2
    D = Dims(Fmt("asme"))
    block = [box_solid(-a, a, -a, a, 0, th)]
    tf = orientation("top")
    top = View("top", "s1", tf, 1, block, center=(130, 175))
    sf = section_frame(tf, neg(X))
    sec = View("sec_a", "s1", sf, 1, block, center=(130, 55))
    right = View("right", "s1", projected(tf, "right", True), 1, block, parent=top, direction="right", gap=60)
    assert right.e == X and right.r == neg(Z)
    T, S, R = V(top), V(sec), V(right)
    lf, rf = line((-a, -(a - 8)), (-a, a - 8), []), line((a, -(a - 8)), (a, a - 8), [])
    tie1, tie2 = point((36, 36), []), point((-36, 36), [])
    off_t = stacked(D, T, [("size", lf, rf, "aligned", hd), ("tie_pitch", tie1, tie2, "horizontal", 72)])
    cap0, cap1 = line((-a, 0), (a, 0), []), line((-a, th), (a, th), [])
    bl, br = line((-bo / 2, 0), (-bo / 2, th), [], d=(0, 1)), line((bo / 2, 0), (bo / 2, th), [], d=(0, 1))
    anns = {
        "size": D.linear(T, lf, rf, value=hd, offset=off_t["size"]),
        "tie_pitch": D.linear(T, tie1, tie2, "horizontal", value=72, offset=off_t["tie_pitch"]),
        "corner": D.round_end_on(T, "radius", (-(a - 8), a - 8), 8, (-SQ, SQ)),
        "thick": D.linear(S, cap0, cap1, value=th, tol=("pm", 0.1), offset=10),
        "bore_d": D.linear(S, bl, br, value=bo, prefix="⌀", tol=("class", "H8"), offset=10),
        "ties_c": callout(D, T, (36, 36), 7, "4X ⌀14 THRU"),
        "port_c": callout(D, R, (-th / 2, 0), tap("M18x1.5") / 2,
                          f"⌀16.5 ↧{num(D.f, a)}\nM18x1.5 ↧{num(D.f, a)}"),
        "n1": note((250, 80), "MATERIAL: EN-GJS-400\nBREAK ALL SHARP EDGES"),
    }
    dims = {"size": hd, "tie_pitch": 72, "corner": 8, "thick": th, "bore_d": bo}
    return {"top": (T, False), "sec_a": (S, True), "right": (R, False)}, anns, dims


def cylinder(p):
    """`asm_cylinder_basic` at 1:3 on an ISO A3 sheet: front and left views, the reach of the rod's
    tip from the barrel's bore, a parts list on the title block and a balloon on each part."""
    e = p["extension"]
    D = Dims(Fmt())
    turn = math.radians(p["eye_turn"])
    hx = 15 * abs(math.cos(turn)) + 10 * abs(math.sin(turn))   # the eye's half extent on x
    hy = 15 * abs(math.sin(turn)) + 10 * abs(math.cos(turn))
    solids = [box_solid(-20, 20, -20, 20, 0, 200), box_solid(-8, 8, -8, 8, e, 250 + e),
              box_solid(-hx, hx, -hy, hy, 250 + e, 290 + e)]
    ff = orientation("front")
    front = View("front", "s1", ff, 1 / 3, solids, center=(110, 160))
    left = View("top", "s1", projected(ff, "right", False), 1 / 3, solids, parent=front, direction="right", gap=40)
    F, L = V(front), V(left)
    reach = D.linear(F, point((0, 0), []), point((0, 250 + e), []), "vertical", value=250 + e, offset=10)
    anns = {"reach": reach, "n1": note((30, 40), f"Configuration: {p['config']}")}
    for name, c in (("b_barrel", (150, 100)), ("b_rod", (150, 160)), ("b_eye", (150, 270))):
        anns[name] = dd.ann("balloon", F, texts=[{"box_mm": [c[0] - 5, c[1] - 5, c[0] + 5, c[1] + 5]}])
    table = dt.table("s1", (230, 65), ["item", "number", "description", "quantity"],
                     [["1", "", "Barrel", "1"], ["2", "", "Rod", "1"], ["3", "", "Rod eye", "1"]])
    return {"front": (F, False), "top": (L, False)}, anns, {"reach": 250 + e}, [table["box_mm"]]


# --- the cases -----------------------------------------------------------------------------------

def mm(v):
    return f"{gd.num(v)} mm"


def part_file(case):
    """The hydraulic part with its PMI, as gen_hydraulic.py wrote it."""
    d = os.path.join(ROOT, case, "parts")
    (name,) = os.listdir(d)
    with open(os.path.join(d, name), encoding="utf-8") as f:
        return name, f.read()


CLEVIS = """\
sheet s1 size=a3 template="lib:std/templates/iso_a3.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view front on=s1 orient=front at=(100 mm, 210 mm)
view top on=s1 projected_from=front direction=down gap=50 mm
view left on=s1 projected_from=front direction=right gap=50 mm
section sec_a on=s1 of=front cut=line((50 mm, -40 mm), (50 mm, 40 mm)) at=(300 mm, 210 mm)
dim length in=top linear between=[body.side(side.outline.left), body.side(side.outline.right)#1]
dim height in=front linear between=[body.cap_start, body.cap_end]
dim bore_at in=front linear between=[body.side(side.outline.left), pin_bore] direction=horizontal offset=17 mm
dim bore_d in=front diameter of=pin_bore
dim width in=top linear between=[body.side(side.outline.top), body.side(side.outline.bottom)]
dim gap in=top linear between=[jaw_inner_a, jaw_inner_b]
dim slot in=top linear between=[gap_floor, body.side(side.outline.right)#1]
hole_callout rod in=left of=rod_thread
note n1 on=s1 at=(30 mm, 60 mm) text="Material: {{model.material}}\\nBreak all sharp edges"
"""

END_CAP = """\
sheet s1 size=a3 template="lib:std/templates/iso_a3.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view top on=s1 orient=top at=(120 mm, 170 mm)
section sec_a on=s1 of=top cut=line((90 mm, 0 mm), (-90 mm, 0 mm)) at=(300 mm, 170 mm)
detail det_b on=s1 of=sec_a center=(0 mm, 30 mm) radius=14 mm at=(300 mm, 240 mm) scale=2
dim od in=sec_a diameter of=cap.side(cap_sk.c)
dim thick in=sec_a linear between=[cap.cap_start, cap.cap_end]
dim pilot in=sec_a diameter of=pilot.side(pilot_sk.c)
dim step in=sec_a linear between=[pilot.cap_end, cap.cap_start]
dim cb_depth in=det_b linear between=[cap.cap_end, port.cbore_floor]
dim cb_d in=det_b diameter of=port.cbore_wall
dim rim_c in=sec_a chamfer of=rim.face(cap.cap_end & cap.side(cap_sk.c))
hole_callout ties_c in=top of=ties
hole_callout port_c in=top of=port
note n1 on=s1 at=(30 mm, 60 mm) text="Material: {{model.material}}\\nBreak all sharp edges"
"""

GREASE_PIN = """\
sheet s1 size=a3 template="lib:std/templates/iso_a3.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view front on=s1 orient=back at=(90 mm, 150 mm)
view end on=s1 orient=bottom at=(300 mm, 200 mm)
section sec_a on=s1 of=front cut=line((0 mm, -20 mm), (0 mm, 220 mm)) at=(190 mm, 150 mm)
dim length in=front linear between=[pin.cap_start, pin.cap_end]
dim dia in=front diameter of=pin.side(pin_sk.c)
dim cross_at in=front linear between=[pin.cap_start, cross]
dim ends_c in=front chamfer of=ends.face(pin.cap_end & pin.side(pin_sk.c)#2)
dim groove_w in=sec_a linear between=[groove.side(groove_sk.r.bottom), groove.side(groove_sk.r.top)]
dim groove_d in=sec_a diameter of=groove.side(groove_sk.r.left)
hole_callout axial_c in=end of=axial
hole_callout cross_c in=front of=cross
note n1 on=s1 at=(240 mm, 80 mm) text="Material: {{model.material}}\\nBreak all sharp edges"
"""

MANIFOLD = """\
sheet s1 size=a3 template="lib:std/templates/iso_a3.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view top on=s1 orient=top at=(140 mm, 210 mm)
section sec_a on=s1 of=top cut=gallery_plug.yz at=(140 mm, 110 mm) flip
view left on=s1 orient=left at=(300 mm, 110 mm)
dim length in=top linear between=[block.side(plan.r.left), block.side(plan.r.right)]
dim width in=top linear between=[block.side(plan.r.bottom), block.side(plan.r.top)]
dim port_x in=top linear between=[block.side(plan.r.left), port] direction=horizontal
dim pitch in=top linear between=[port, ports.i2.wall] direction=horizontal
dim height in=sec_a linear between=[block.cap_start, block.cap_end]
dim gallery_z in=left linear between=[block.cap_start, gallery] direction=vertical
hole_callout ports_c in=top of=ports
hole_callout mounts_c in=top of=mount_grid
hole_callout gallery_c in=left of=gallery
hole_callout cross_c in=sec_a of=cross
note n1 on=s1 at=(30 mm, 40 mm) text="Material: {{model.material}}\\nBreak all sharp edges"
"""

ROD_EYE = """\
sheet s1 size=ansi_b template="lib:std/templates/ansi_b.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view front on=s1 orient=front at=(150 mm, 170 mm)
view top on=s1 projected_from=front direction=down gap=40 mm
view side on=s1 projected_from=front direction=right gap=50 mm
section sec_a on=s1 of=front cut=line((-60 mm, 0 mm), (160 mm, 0 mm)) at=(330 mm, 100 mm)
dim eye_d in=front diameter of=eye.side(eye_sk.c)
dim seat_d in=sec_a diameter of=seat
dim reach in=front linear between=[seat, shank.cap_end] direction=horizontal
dim width in=top linear between=[eye.cap_start, eye.cap_end]
dim shank_d in=top diameter of=shank.side(shank_sk.c)
hole_callout thread_c in=side of=rod_thread
note n1 on=s1 at=(30 mm, 40 mm) text="MATERIAL: {{model.material}}\\nBREAK ALL SHARP EDGES"
"""

TIE_ROD_HEAD = """\
sheet s1 size=ansi_b template="lib:std/templates/ansi_b.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view top on=s1 orient=top at=(130 mm, 175 mm)
section sec_a on=s1 of=top cut=line((90 mm, 0 mm), (-90 mm, 0 mm)) at=(130 mm, 55 mm)
view right on=s1 projected_from=top direction=right gap=60 mm
dim size in=top linear between=[block.side(plan.r.left), block.side(plan.r.right)]
dim tie_pitch in=top linear between=[tie, tie_x.wall] direction=horizontal
dim corner in=top radius of=corners.face(block.side(plan.r.left) & block.side(plan.r.top))
dim thick in=sec_a linear between=[block.cap_start, block.cap_end]
dim bore_d in=sec_a diameter of=rod_bore
hole_callout ties_c in=top of=tie_y
hole_callout port_c in=right of=port
note n1 on=s1 at=(250 mm, 80 mm) text="MATERIAL: {{model.material}}\\nBREAK ALL SHARP EDGES"
"""

CYLINDER = """\
sheet s1 size=a3 scale=1 / 3 template="lib:std/templates/iso_a3.pdldrw"
title_block date="{date}" drawn_by="PARDL corpus"
view front on=s1 orient=front at=(110 mm, 160 mm)
view top on=s1 projected_from=front direction=right gap=40 mm
dim reach in=front linear between=[barrel.bore, rod.tip] direction=vertical
bom_table parts on=s1 at=(230 mm, 65 mm)
balloon b_barrel in=front item_of=barrel at=(150 mm, 100 mm)
balloon b_rod in=front item_of=rod at=(150 mm, 160 mm)
balloon b_eye in=front item_of=eye at=(150 mm, 270 mm)
note n1 on=s1 at=(30 mm, 40 mm) text="Configuration: {{model.config}}"
"""


def sweep_entry(params, defaults, units):
    """The `set` of a sweep entry: the parameters that differ from the defaults, as in source."""
    out = {}
    for k, v in params.items():
        if k in units and v != defaults[k]:
            out[k] = f"{gd.num(v)} {units[k]}"
    return out


def run(fn, params, tname):
    views, anns, dims, *tables = fn(params)
    check_views(views, tname, tables[0] if tables else ())
    dd.check_clear(anns, tname)
    for name, v in dims.items():
        if name in anns:
            got = anns[name]["value"]
            pairs = zip(got, v) if isinstance(v, list) else [(got, v)]
            assert all(abs(g - x) < 1e-9 for g, x in pairs), (name, got, v)
    return {k: [float(x) for x in v] if isinstance(v, list) else float(v) for k, v in dims.items()}


def part_case(case, title, fn, header, tname, body, defaults, units, sweeps, configs=None, note=""):
    """A part drawing over its sweep: `sweeps` are parameter sets (with a configuration's values
    where `config` names one)."""
    file, text = part_file(case.replace("hdw_", "hyd_"))
    exp_dims = run(fn, defaults, tname)
    entries = []
    for s in sweeps:
        params = dict(defaults)
        config = s.get("config")
        if config:
            params.update(configs[config])
        params.update({k: v for k, v in s.items() if k != "config"})
        e = {"set": sweep_entry({k: v for k, v in s.items() if k != "config"}, defaults, units)}
        if config:
            e["config"] = config
        e["codes"] = []
        e["dimensions"] = run(fn, params, tname)
        entries.append(e)
    assert len(entries) >= 10
    drawing = gd.drawing(case, body.format(date=DATE).splitlines(), header=header,
                         of=f'part("../parts/{file}")', title=title)
    gd.case(case, {f"parts/{file}": text, f"drawings/{case}.pdldrw": drawing},
            {"codes": [], "fails": False, "dimensions": exp_dims, "sweeps": entries}, note=note)


def main():
    # hdw_rod_clevis: pin_dia over the range that keeps its names, and the heavy configuration
    part_case(
        "hdw_rod_clevis", "Rod clevis", clevis, "", "iso_a3", CLEVIS,
        {"pin_dia": 20, "jaw_thk": 16, "thread": "M24x2"}, {"pin_dia": "mm"},
        [{"pin_dia": v} for v in (10, 12, 14, 16, 18, 22, 24, 26, 28)] + [{"config": "heavy"}],
        configs={"heavy": {"pin_dia": 25, "jaw_thk": 20, "thread": "M30x2"}},
        note="The rod clevis on an ISO A3 sheet: front, top and left views in first-angle "
             "projection, a section through the pin bore, its functional dimensions (the gap H11 and "
             "the bore H9 from the part's PMI, the width without a tolerance as the PMI's general "
             "one), the rod thread's callout and a note. The sweep runs the pin over the diameters "
             "that keep the part's names, and the heavy configuration widens the jaws; at each set "
             "there is no diagnostic and every dimension takes its value from the parameters.")
    # hdw_end_cap: diameter, thickness and spigot together
    cap_sets = [(120, 20, 60), (130, 25, 70), (140, 30, 80), (150, 35, 84), (160, 40, 84),
                (160, 20, 60), (120, 40, 84), (140, 25, 70), (125, 30, 75), (155, 22, 66)]
    part_case(
        "hdw_end_cap", "End cap", end_cap, "", "iso_a3", END_CAP,
        {"cap_od": 120, "cap_t": 25, "pilot_d": 80}, {"cap_od": "mm", "cap_t": "mm", "pilot_d": "mm"},
        [{"cap_od": a, "cap_t": b, "pilot_d": c} for a, b, c in cap_sets],
        note="The end cap on an ISO A3 sheet: its top view with the callouts of the tie-rod holes "
             "(a circular pattern, four holes) and of the SAE port (tap drill, thread and "
             "counterbore), a section through the port with the diameters seen side on (the spigot "
             "f7 from the PMI), and a 2:1 detail of the port's counterbore with its depth and "
             "diameter. The sweep moves the cap's diameter and thickness and the spigot's diameter "
             "together over their ranges, the detail holding the counterbore at every thickness.")
    pin_sets = [(30, 100), (30, 200), (40, 120), (40, 160), (45, 140), (50, 110), (50, 180),
                (55, 150), (60, 100), (60, 200)]
    part_case(
        "hdw_grease_pin", "Grease pin", grease_pin, "", "iso_a3", GREASE_PIN,
        {"pin_d": 40, "pin_len": 120}, {"pin_d": "mm", "pin_len": "mm"},
        [{"pin_d": a, "pin_len": b} for a, b in pin_sets],
        note="The grease pin on an ISO A3 sheet: its back view (where the cross hole is seen end "
             "on), a section along its axis through the grease groove, and an end view of the axial "
             "hole; the diameter f7 from the PMI, the groove's width and floor diameter, the cross "
             "hole's place and both callouts. The sweep covers the corners of the diameter and "
             "length ranges and points between.")
    man_sets = [(110, 50, 36), (110, 80, 60), (160, 50, 36), (160, 80, 60), (120, 60, 40),
                (130, 55, 45), (140, 70, 50), (150, 65, 55), (115, 75, 38), (155, 52, 58)]
    part_case(
        "hdw_manifold_4port", "Four-port manifold", manifold, "", "iso_a3", MANIFOLD,
        {"len": 120, "wid": 60, "ht": 40}, {"len": "mm", "wid": "mm", "ht": "mm"},
        [{"len": a, "wid": b, "ht": c} for a, b, c in man_sets],
        note="The manifold on an ISO A3 sheet: its top view with the port pattern (place, pitch and "
             "callout) and the mounting holes, a section along the gallery cut by the plane of the "
             "gallery's connector (so that it follows the gallery when the width changes), and the "
             "left view with the gallery's callout. The sweep covers the corners of the three "
             "ranges and points between.")
    eye_sets = [(40, 20, 20, 14, 36), (50, 20, 32, 18, 50), (60, 30, 40, 16, 70), (80, 40, 50, 19, 100),
                (45, 24, 28, 15, 40), (70, 36, 44, 17, 90), (80, 16, 50, 19, 60), (40, 12, 20, 14, 38),
                (55, 28, 34, 18, 80), (65, 22, 45, 16, 75)]
    part_case(
        "hdw_rod_eye", "Rod eye", rod_eye, " standard=asme", "ansi_b", ROD_EYE,
        {"eye_od": 50, "eye_w": 20, "bore": 32, "shank_d": 18, "shank_len": 50},
        {k: "mm" for k in ("eye_od", "eye_w", "bore", "shank_d", "shank_len")},
        [dict(zip(("eye_od", "eye_w", "bore", "shank_d", "shank_len"), s)) for s in eye_sets],
        note="The rod eye on an ASME B sheet in third-angle projection: front, bottom and right "
             "views and a section through the bearing bore; the bore M7, the eye's width ±0.1 and "
             "the shank's diameter 0/-0.1 from the PMI, the reach and the thread's callout. Where "
             "the shank is wider than the eye it breaks the eye's circle in the front view, and the "
             "diameter's leader goes to the middle of the longest arc, opposite the shank.")
    head_sets = [(90, 30, 32), (90, 60, 70), (140, 30, 32), (140, 60, 70), (100, 40, 50),
                 (110, 35, 40), (120, 50, 60), (130, 45, 55), (95, 55, 36), (135, 32, 66)]
    part_case(
        "hdw_tie_rod_head", "Tie-rod head", tie_rod_head, " standard=asme", "ansi_b", TIE_ROD_HEAD,
        {"head": 100, "thick": 40, "bore": 50}, {"head": "mm", "thick": "mm", "bore": "mm"},
        [{"head": a, "thick": b, "bore": c} for a, b, c in head_sets],
        note="The tie-rod head on an ASME B sheet in third-angle projection: its top view with the "
             "size, the pitch of the tie-rod holes (a mirror of a mirror: four holes), a corner "
             "radius and the ties' callout, a section through the rod bore (H8 from the PMI) with "
             "the thickness ±0.1, and the right view with the port's callout.")
    cylinder_case()


def cylinder_case():
    configs = {"retracted": {"extension": 0, "eye_turn": 90}, "extended": {"extension": 300, "eye_turn": 90},
               "side": {"extension": 120, "eye_turn": 0}, "long": {"extension": 120, "eye_turn": 90}}
    default = dict(configs["retracted"], config="retracted")
    exp_dims = run(cylinder, default, "iso_a3")
    entries = []
    for c in ("retracted", "extended", "side", "long"):
        entries.append({"set": {}, "config": c, "codes": [],
                        "dimensions": run(cylinder, dict(configs[c], config=c), "iso_a3")})
    for e in (30, 60, 90, 150, 210, 270):
        p = dict(configs["side"], extension=e, config="side")
        entries.append({"set": {"extension": f"{e} mm"}, "config": "side", "codes": [],
                        "dimensions": run(cylinder, p, "iso_a3")})
    assert len(entries) >= 10
    files = {}
    src = os.path.join(ROOT, "asm_cylinder_basic")
    for sub in ("assemblies", "parts"):
        for name in sorted(os.listdir(os.path.join(src, sub))):
            with open(os.path.join(src, sub, name), encoding="utf-8") as f:
                files[f"{sub}/{name}"] = f.read()
    files["drawings/hdw_cylinder.pdldrw"] = gd.drawing(
        "hdw_cylinder", CYLINDER.format(date=DATE).splitlines(), title="Cylinder",
        of='assembly("../assemblies/asm_cylinder_basic.pdlasm")')
    gd.case("hdw_cylinder", files, {"codes": [], "fails": False, "dimensions": exp_dims, "sweeps": entries},
            note="The basic cylinder (barrel, rod and eye) at 1:3 on an ISO A3 sheet: the front and "
                 "left views, the reach of the rod's tip from the barrel's bore (250 mm and the "
                 "extension), a parts list on the title block and a balloon on each part. The sweep "
                 "runs every configuration, and the rod's extension over its stroke in the `side` "
                 "configuration: at each set there is no diagnostic, the balloons and texts keep "
                 "clear, and the reach follows the extension.")


if __name__ == "__main__":
    main()
