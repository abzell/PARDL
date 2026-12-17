#!/usr/bin/env python3
"""Drawing views (spec/drawing.md § Views; #78).

Writes the `dvw_*` cases: bundles whose entry is a drawing with views of a part or an assembly. The
expected results of each view (its vectors, scale, centre and box, its visible, hidden and tangent
pieces with their lengths on the sheet, the length of every source, centre lines and marks, and
cosmetic thread lines) are worked out here in closed form from the rules of the chapter, for
models whose hidden-line drawing can be read off by hand: blocks, a plate with a bore, a rod, a
block with one round, and two plates of an assembly. Each case also has a `reference.py` that
draws the same views with build123d's hidden-line removal; corpus/tools/compare_reference.py
compares its totals with these.

Usage: python3 corpus/tools/gen_drawing_views.py
"""
import math
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT, write  # noqa: E402
import gen_drawings as gd  # noqa: E402

ISO = gd.ISO
ANSI = gd.ANSI
EPS = 1e-6

# --- vectors ---------------------------------------------------------------------------------------


def add(a, b):
    return tuple(p + q for p, q in zip(a, b))


def sub(a, b):
    return tuple(p - q for p, q in zip(a, b))


def mul(a, k):
    return tuple(p * k for p in a)


def dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(p / n for p in a)


X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def neg(a):
    return tuple(-p for p in a)


def clean(v):
    """A unit vector's components with -0.0 and rounding noise removed, for expected.json."""
    return [0.0 if abs(c) < 1e-15 else c for c in v]


# --- orientations (spec/drawing.md § Orientations) -------------------------------------------------

NAMED = {"front": (neg(Y), Z, X), "back": (Y, Z, neg(X)), "top": (Z, Y, X),
         "bottom": (neg(Z), neg(Y), X), "right": (X, Z, Y), "left": (neg(X), Z, neg(Y))}
AXO = {"iso": unit((1, -1, 1)), "dimetric": (1 / 3, -math.sqrt(7) / 3, 1 / 3),
       "trimetric": unit((1, -3, 2))}


def orientation(name, up=None, eye=None):
    """(e, u, r) of a base view."""
    if name in NAMED:
        e, u, r = NAMED[name]
    else:
        e = AXO[name] if name in AXO else eye
        d = up if up is not None else Z
        if abs(abs(dot(unit(d), e)) - 1) < 1e-9 and up is None:
            d = Y
        u = unit(sub(d, mul(e, dot(d, e))))
        r = cross(u, e)
    assert all(abs(a - b) < 1e-12 for a, b in zip(cross(r, u), e))
    return e, u, r


def projected(parent, direction, third_angle):
    """(e, u, r) of a projected view (spec/drawing.md § Projected views)."""
    e, u, r = parent
    d = {"up": u, "down": neg(u), "right": r, "left": neg(r)}[direction]
    e2 = d if third_angle else neg(d)
    if direction in ("up", "down"):
        r2 = r
        u2 = cross(e2, r2)
    else:
        u2 = u
        r2 = cross(u2, e2)
    assert all(abs(a - b) < 1e-12 for a, b in zip(cross(r2, u2), e2))
    return e2, u2, r2


# The six principal views follow from the front view by projection, in both methods.
for _dir, _first, _third in (("down", "top", "bottom"), ("up", "bottom", "top"),
                             ("left", "right", "left"), ("right", "left", "right")):
    for _third_angle, _want in ((False, _first), (True, _third)):
        _got = projected(NAMED["front"], _dir, _third_angle)
        assert all(abs(a - b) < 1e-12 for v, w in zip(_got, NAMED[_want]) for a, b in zip(v, w)), \
            (_dir, _third_angle)
# The dimetric eye foreshortens Y to half of X and Z (ISO 5456-3).
_e = AXO["dimetric"]
assert abs(math.sqrt(1 - _e[1] ** 2) * 2 - math.sqrt(1 - _e[0] ** 2)) < 1e-12
assert abs(math.sqrt(1 - _e[0] ** 2) - math.sqrt(1 - _e[2] ** 2)) < 1e-12


# --- models ----------------------------------------------------------------------------------------

def block_part(name="block", title="Block", w=60, d=40, t=20, extra=""):
    return (f'pardl 0.2\n\npart {name} "{title}" {{\n'
            f"  param w = {gd.mm(w)}\n"
            f"  param d = {gd.mm(d)}\n"
            f"  param t = {gd.mm(t)}\n\n"
            "  sketch s on plane.XY {\n"
            "    rect r center=(0 mm, 0 mm) w=w h=d\n"
            "  }\n"
            "  extrude body from s.r distance=t\n"
            f"{extra}"
            "}\n")


def rod_part(name="rod", title="Rod", r=15, length=50, extra=""):
    return (f'pardl 0.2\n\npart {name} "{title}" {{\n'
            "  sketch s on plane.XY {\n"
            f"    circle c center=(0 mm, 0 mm) r={gd.mm(r)}\n"
            "  }\n"
            f"  extrude rod from s.c distance={gd.mm(length)}\n"
            f"{extra}"
            "}\n")


class Solid:
    """A convex solid for extents: its vertices, and its round edges as (centre, axis, radius)."""

    def __init__(self, points=(), circles=()):
        self.points = list(points)
        self.circles = list(circles)

    def support(self, d):
        """(min, max) of q . d over the solid."""
        vals = [dot(p, d) for p in self.points]
        for c, a, rad in self.circles:
            s = rad * math.sqrt(max(0.0, 1 - dot(a, d) ** 2))
            vals += [dot(c, d) - s, dot(c, d) + s]
        return min(vals), max(vals)

    def moved(self, v):
        return Solid([add(p, v) for p in self.points], [(add(c, v), a, rad) for c, a, rad in self.circles])


def box_solid(x0, x1, y0, y1, z0, z1):
    return Solid([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])


def cyl_solid(r, z0, z1):
    return Solid([], [((0, 0, z0), Z, r), ((0, 0, z1), Z, r)])


# --- views -----------------------------------------------------------------------------------------

class View:
    def __init__(self, name, sheet, frame, scale, solids, center=None, parent=None, direction=None,
                 gap=20, settings=None):
        self.name, self.sheet, self.scale = name, sheet, scale
        self.e, self.u, self.r = frame
        self.solids = solids
        lo_r = min(s.support(self.r)[0] for s in solids)
        hi_r = max(s.support(self.r)[1] for s in solids)
        lo_u = min(s.support(self.u)[0] for s in solids)
        hi_u = max(s.support(self.u)[1] for s in solids)
        self.mid = ((lo_r + hi_r) / 2, (lo_u + hi_u) / 2)
        hw, hh = scale * (hi_r - lo_r) / 2, scale * (hi_u - lo_u) / 2
        if parent is not None:
            pl, pb, pr, pt = parent.box
            cx, cy = parent.center
            if direction == "down":
                cy = pb - gap - hh
            elif direction == "up":
                cy = pt + gap + hh
            elif direction == "left":
                cx = pl - gap - hw
            else:
                cx = pr + gap + hw
            center = (cx, cy)
        self.center = center
        self.box = (center[0] - hw, center[1] - hh, center[0] + hw, center[1] + hh)
        self.settings = settings or {}
        self.pieces = []
        self.lines = []
        self.marks = []
        self.thread = []

    def at(self, q):
        """A model point on the sheet."""
        return (self.center[0] + self.scale * (dot(q, self.r) - self.mid[0]),
                self.center[1] + self.scale * (dot(q, self.u) - self.mid[1]))

    def piece(self, source, kind, length):
        """A piece: its source, `visible`, `hidden` or `tangent`, and its length in the model."""
        assert kind in ("visible", "hidden", "tangent")
        self.pieces.append((source, kind, float(self.scale * length)))

    def center_line(self, p0, p1):
        a, b = self.at(p0), self.at(p1)
        d = unit((b[0] - a[0], b[1] - a[1], 0))
        a = (a[0] - 3 * d[0], a[1] - 3 * d[1])
        b = (b[0] + 3 * d[0], b[1] + 3 * d[1])
        self.lines.append(sorted([(float(a[0]), float(a[1])), (float(b[0]), float(b[1]))]))

    def center_mark(self, c, diameter):
        x, y = self.at(c)
        self.marks.append(((float(x), float(y)), self.scale * diameter + 6.0))

    def thread_line(self, length):
        self.thread.append(self.scale * length)

    def result(self):
        totals = {}
        for kind in ("visible", "hidden", "tangent"):
            ps = [p for p in self.pieces if p[1] == kind]
            totals[kind] = {"pieces": len(ps), "length_mm": float(sum(p[2] for p in ps))}
        sources = {}
        for src, kind, length in self.pieces:
            s = sources.setdefault(src, {"visible_mm": 0.0, "hidden_mm": 0.0})
            s["hidden_mm" if kind == "hidden" else "visible_mm"] += length
        st = dict({"hidden_lines": "dashed", "tangent_edges": "none", "centers": "auto"},
                  **self.settings)
        lines = sorted(self.lines) if st["centers"] == "auto" else []
        marks = sorted(self.marks) if st["centers"] == "auto" else []
        return {
            "sheet": self.sheet,
            "scale": self.scale,
            "scale_text": gd.scale_text(self.scale),
            "eye": clean(self.e), "up": clean(self.u), "right": clean(self.r),
            "center_mm": [float(c) for c in self.center],
            "box_mm": [float(c) for c in self.box],
            "hidden_lines": st["hidden_lines"],
            "tangent_edges": st["tangent_edges"],
            "centers": st["centers"],
            "visible": totals["visible"],
            "hidden": totals["hidden"],
            "tangent": totals["tangent"],
            "sources": dict(sorted(sources.items())),
            "center_lines": [{"ends_mm": [list(a), list(b)]} for a, b in lines],
            "center_marks": [{"center_mm": list(c), "size_mm": s} for c, s in marks],
            "thread_lines": {"pieces": len(self.thread), "length_mm": float(sum(self.thread))},
        }


def keepouts(tname):
    """The rectangles of a standard template that views must not overlap: the title block's `rect`
    and its revision table without revisions (one heading row)."""
    t = gd.STD[tname]
    w, h = gd.sheet_dims(t["size"], t["orientation"])
    left, right, top, bottom = t["margins"]
    x0 = w - right - t["tb_width"]
    return [(x0, bottom, x0 + t["tb_width"], bottom + 48),
            (x0, bottom + 48, x0 + t["tb_width"], bottom + 48 + 7)]


def check_layout(views, tname):
    """Every box within the frame, apart from the others and from the template's rectangles."""
    fl, fb, fr, ft = gd.frame(gd.STD[tname])
    rects = keepouts(tname)
    for v in views:
        l, b, r, t = v.box
        assert l >= fl - EPS and b >= fb - EPS and r <= fr + EPS and t <= ft + EPS, (v.name, v.box)
        for k in rects + [w.box for w in views if w is not v]:
            overlap_w = min(r, k[2]) - max(l, k[0])
            overlap_h = min(t, k[3]) - max(b, k[1])
            assert overlap_w <= EPS or overlap_h <= EPS, (v.name, k)


def views_json(views):
    return {v.name: v.result() for v in views}


# --- the plate and the block -----------------------------------------------------------------------

def side(role):
    return f"body.side(s.r.{role})"


def edge(a, b):
    a, b = sorted([a, b])
    return f"edge({a} & {b})"


CAP0, CAP1 = "body.cap_start", "body.cap_end"
B, R, T, L = side("bottom"), side("right"), side("top"), side("left")
BORE = "bore.wall"


def plate_pieces(v, w=100, d=60, t=20, bore=20, prefix="", visible_top=True):
    """The pieces of a plate (w x d x t, bore of diameter `bore` along Z) in a front, top or right
    view at its own place; a front, top or right view of a convex box shows the face nearest the
    viewer, whose four edges are visible and hide every edge behind them (coincidence)."""
    p = prefix
    e = v.e
    if e == neg(Y):  # front: the face at y = -d/2
        if visible_top:
            v.piece(p + edge(CAP1, B), "visible", w)
        v.piece(p + edge(CAP0, B), "visible", w)
        v.piece(p + edge(B, L), "visible", t)
        v.piece(p + edge(B, R), "visible", t)
        if bore:
            v.piece(p + f"silhouette({BORE})#1", "hidden", t)
            v.piece(p + f"silhouette({BORE})#2", "hidden", t)
    elif e == Z:  # top: the face at z = t
        for role, length in ((B, w), (R, d), (T, w), (L, d)):
            v.piece(p + edge(CAP1, role), "visible", length)
        if bore:
            v.piece(p + edge(CAP1, BORE), "visible", math.pi * bore)
    elif e == X:  # right: the face at x = w/2
        v.piece(p + edge(CAP1, R), "visible", d)
        v.piece(p + edge(CAP0, R), "visible", d)
        v.piece(p + edge(B, R), "visible", t)
        v.piece(p + edge(R, T), "visible", t)
        if bore:
            v.piece(p + f"silhouette({BORE})#1", "hidden", t)
            v.piece(p + f"silhouette({BORE})#2", "hidden", t)
    else:
        raise ValueError(e)


def bore_centers(v, offset=(0, 0, 0), t=20, bore=20):
    """Centre line or mark of a bore along Z at `offset`, z from offset.z to offset.z + t."""
    a = add(offset, (0, 0, 0))
    b = add(offset, (0, 0, t))
    if abs(dot(v.e, Z)) < 1e-9:
        v.center_line(a, b)
    elif abs(abs(dot(v.e, Z)) - 1) < 1e-9:
        v.center_mark(a, bore)


def axo_pieces(v, w, d, t):
    """An axis-aligned block seen along an eye with no zero component: the three edges at the
    vertex farthest from the viewer are hidden, the other nine visible."""
    e = v.e
    assert all(abs(c) > 1e-9 for c in e)
    far = (-w / 2 if e[0] > 0 else w / 2, -d / 2 if e[1] > 0 else d / 2, 0 if e[2] > 0 else t)
    roles_x = {-w / 2: L, w / 2: R}
    roles_y = {-d / 2: B, d / 2: T}
    roles_z = {0: CAP0, t: CAP1}
    count = {"visible": 0, "hidden": 0}
    for x in (-w / 2, w / 2):
        for y in (-d / 2, d / 2):  # edges along Z
            kind = "hidden" if (x, y) == far[:2] else "visible"
            v.piece(edge(roles_x[x], roles_y[y]), kind, t * math.sqrt(1 - e[2] ** 2))
            count[kind] += 1
        for z in (0, t):  # edges along Y
            kind = "hidden" if (x, z) == (far[0], far[2]) else "visible"
            v.piece(edge(roles_x[x], roles_z[z]), kind, d * math.sqrt(1 - e[1] ** 2))
            count[kind] += 1
    for y in (-d / 2, d / 2):
        for z in (0, t):  # edges along X
            kind = "hidden" if (y, z) == (far[1], far[2]) else "visible"
            v.piece(edge(roles_y[y], roles_z[z]), kind, w * math.sqrt(1 - e[0] ** 2))
            count[kind] += 1
    assert count == {"visible": 9, "hidden": 3}


# --- cases -----------------------------------------------------------------------------------------

def case(name, files, expected, note):
    # the expected views are the drawing's views, by name and in order
    if "views" in expected:
        declared = [line.split()[1] for text in files.values() for line in text.splitlines()
                    if line.strip().startswith("view ")]
        assert declared == list(expected["views"]), (name, declared, list(expected["views"]))
    gd.case(name, files, expected, note=note)


def drawing(name, body, of='part("../parts/plate.pdlprt")', header=""):
    return gd.drawing(name, body, header=header, of=of)


def reference(kind, views, **kw):
    """The reference.py of a case: build123d draws each view; the script prints the total visible
    (with tangent) and hidden length of each on the sheet."""
    lines = ['"""Independent build123d drawing of the same views (CI only; never part of the product)."""',
             "import json", "from build123d import *", ""]
    if kind == "plate":
        w, d, t, bore = kw.get("w", 100), kw.get("d", 60), kw.get("t", 20), kw.get("bore", 20)
        lines.append(f"shape = Box({w}, {d}, {t}, align=(Align.CENTER, Align.CENTER, Align.MIN))")
        if bore:
            lines.append(f"shape = shape - Cylinder({bore / 2}, {t}, align=(Align.CENTER, Align.CENTER, Align.MIN))")
    elif kind == "rod":
        lines.append(f"shape = Cylinder({kw['r']}, {kw['length']}, align=(Align.CENTER, Align.CENTER, Align.MIN))")
    elif kind == "round":
        lines.append("shape = Box(60, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))")
        lines.append("shape = fillet(shape.edges().filter_by(Axis.Y).group_by(Axis.Z)[-1]"
                     ".sort_by(Axis.X)[-1], 5)")
    elif kind == "touch":
        lines.append("shape = Compound(children=[Box(60, 40, 20, align=(Align.CENTER, Align.CENTER, "
                     "Align.MIN)), Pos(0.25, 0, 30) * Cylinder(20, 10, align=(Align.CENTER, "
                     "Align.CENTER, Align.MIN))])")
    elif kind == "pair":
        parts = []
        for off in kw["offsets"]:
            parts.append(f"Pos{tuple(off)} * (Box(100, 60, 20, align=(Align.CENTER, Align.CENTER, "
                         "Align.MIN)) - Cylinder(10, 20, align=(Align.CENTER, Align.CENTER, Align.MIN)))")
        lines.append("shape = Compound(children=[" + ", ".join(parts) + "])")
    lines += [
        "",
        "",
        "def _carrier(e):",
        "    a, b = e.start_point(), e.end_point()",
        "    d = (b - a).normalized()",
        "    if d.X < -1e-9 or (abs(d.X) <= 1e-9 and d.Y < 0):",
        "        d = -d",
        "    off = d.X * a.Y - d.Y * a.X",
        "    key = (round(d.X, 6), round(d.Y, 6), round(off, 6))",
        "    t = sorted([d.X * a.X + d.Y * a.Y, d.X * b.X + d.Y * b.Y])",
        "    return key, t",
        "",
        "",
        "def _union(ivs):",
        "    out = []",
        "    for a, b in sorted(ivs):",
        "        if out and a <= out[-1][1] + 1e-9:",
        "            out[-1][1] = max(out[-1][1], b)",
        "        else:",
        "            out.append([a, b])",
        "    return out",
        "",
        "",
        "def _minus(ivs, cut):",
        "    \"\"\"Length of the union of `ivs` outside the union of `cut`.\"\"\"",
        "    total = 0.0",
        "    for a, b in _union(ivs):",
        "        covered = sum(max(0.0, min(b, d) - max(a, c)) for c, d in _union(cut))",
        "        total += b - a - covered",
        "    return total",
        "",
        "",
        "def totals(vis, hid):",
        "    \"\"\"Visible and hidden length, a hidden line counted only where no visible line lies on",
        "    it (build123d drops a hidden line only when a visible one covers all of it).\"\"\"",
        "    seen = {}",
        "    v = 0.0",
        "    h = 0.0",
        "    for e in vis:",
        "        if e.geom_type == GeomType.LINE:",
        "            k, t = _carrier(e)",
        "            seen.setdefault(k, []).append(t)",
        "        v += e.length",
        "    for e in hid:",
        "        if e.geom_type == GeomType.LINE:",
        "            k, t = _carrier(e)",
        "            h += _minus([t], seen.get(k, []))",
        "        else:",
        "            h += e.length",
        "    return v, h",
        "",
        "",
        "views = {}",
    ]
    for v in views:
        e, u = v.e, v.u
        lines.append(f"vis, hid = totals(*shape.drawing_view({tuple(mul(e, 1000))}, {tuple(u)}, (0, 0, 0)))")
        lines.append(f"views[{v.name!r}] = {{'visible_mm': {v.scale!r} * vis, 'hidden_mm': {v.scale!r} * hid}}")
    lines.append('print(json.dumps({"views": views}))')
    return "\n".join(lines) + "\n"


def valid():
    plate_solid = box_solid(-50, 50, -30, 30, 0, 20)

    # dvw_plate: front, top and side of the plate, first-angle projection, scale 1
    front = View("front", "s1", orientation("front"), 1, [plate_solid], center=(200, 200))
    top = View("top", "s1", projected(orientation("front"), "down", False), 1, [plate_solid],
               parent=front, direction="down")
    side_v = View("side", "s1", projected(orientation("front"), "left", False), 1, [plate_solid],
                  parent=front, direction="left")
    assert (top.e, side_v.e) == (Z, X)
    for v in (front, top, side_v):
        plate_pieces(v)
        bore_centers(v)
    check_layout([front, top, side_v], "iso_a3")
    assert front.box == (150, 190, 250, 210) and top.box == (150, 110, 250, 170)
    assert side_v.box == (70, 190, 130, 210)
    case("dvw_plate", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dvw_plate.pdldrw": drawing("dvw_plate", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(200 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down",
            "view side on=s1 projected_from=front direction=left"]),
        "reference.py": reference("plate", [front, top, side_v])},
        {"codes": [], "fails": False, "views": views_json([front, top, side_v])},
        note="Three views of the plate (100 x 60 x 20 mm, a 20 mm bore along Z) in first-angle "
             "projection: below the front view the view from above, left of it the view from the "
             "right, each 20 mm from it. The front face's four edges hide those behind them; the "
             "bore shows as two hidden silhouette lines from the front and the side and as a "
             "circle from above, with a centre line or a centre mark.")

    # dvw_scale: a view's own scale and a projected view's inherited one; a view at the sheet's scale
    front = View("front", "s1", orientation("front"), 2, [plate_solid], center=(120, 220))
    top = View("top", "s1", projected(orientation("front"), "down", False), 2, [plate_solid],
               parent=front, direction="down", gap=10)
    right = View("right", "s1", orientation("right"), 0.5, [plate_solid], center=(320, 200))
    for v in (front, top, right):
        plate_pieces(v)
        bore_centers(v)
    check_layout([front, top, right], "iso_a3")
    case("dvw_scale", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dvw_scale.pdldrw": drawing("dvw_scale", [
            f"sheet s1 size=a3 scale=1 / 2 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 220 mm) scale=2",
            "view top on=s1 projected_from=front direction=down gap=10 mm",
            "view right on=s1 orient=right at=(320 mm, 200 mm)"]),
        "reference.py": reference("plate", [front, top, right])},
        {"codes": [], "fails": False, "views": views_json([front, top, right])},
        note="A sheet at 1:2 with a front view at 2:1: the view below it takes its parent's scale, "
             "and the view from the right, a base view without `scale=`, the sheet's. Lengths on "
             "the sheet are the model's times the scale; centre lines still reach 3 mm beyond the "
             "bore and centre marks 3 mm beyond its circle, on paper.")

    # dvw_axo: the three axonometric views of a block
    blk = box_solid(-30, 30, -20, 20, 0, 20)
    views = []
    for name, at in (("iso", (100, 200)), ("dimetric", (220, 200)), ("trimetric", (340, 200))):
        v = View(name, "s1", orientation(name), 1, [blk], center=at,
                 settings={"hidden_lines": "none"})
        axo_pieces(v, 60, 40, 20)
        views.append(v)
    check_layout(views, "iso_a3")
    case("dvw_axo", {
        "parts/block.pdlprt": block_part(),
        "drawings/dvw_axo.pdldrw": drawing("dvw_axo", [
            f"sheet s1 size=a3 {ISO}",
            "view iso on=s1 orient=iso at=(100 mm, 200 mm)",
            "view dimetric on=s1 orient=dimetric at=(220 mm, 200 mm)",
            "view trimetric on=s1 orient=trimetric at=(340 mm, 200 mm)"],
            of='part("../parts/block.pdlprt")'),
        "reference.py": reference("plate", views, w=60, d=40, t=20, bore=0)},
        {"codes": [], "fails": False, "views": views_json(views)},
        note="A 60 x 40 x 20 mm block in isometric, dimetric and trimetric axonometry. An edge of "
             "length l along a model axis i is l sqrt(1 - e_i^2) long on the sheet; the three "
             "edges at the corner farthest from the viewer (x min, y max, z min) are hidden, the "
             "other nine visible. Up on the sheet is the model's Z axis.")

    # dvw_third_angle: ASME, third-angle projection, on ANSI B
    blk = box_solid(-30, 30, -20, 20, 0, 20)
    front = View("front", "s1", orientation("front"), 1, [blk], center=(120, 150))
    top = View("top", "s1", projected(orientation("front"), "up", True), 1, [blk],
               parent=front, direction="up")
    right = View("right", "s1", projected(orientation("front"), "right", True), 1, [blk],
                 parent=front, direction="right", gap=30)
    assert (top.e, right.e) == (Z, X)
    for v in (front, top, right):
        plate_pieces(v, w=60, d=40, t=20, bore=0)
    check_layout([front, top, right], "ansi_b")
    case("dvw_third_angle", {
        "parts/block.pdlprt": block_part(),
        "drawings/dvw_third_angle.pdldrw": drawing("dvw_third_angle", [
            f"sheet s1 size=ansi_b {ANSI}",
            "view front on=s1 orient=front at=(120 mm, 150 mm)",
            "view top on=s1 projected_from=front direction=up",
            "view right on=s1 projected_from=front direction=right gap=30 mm"],
            of='part("../parts/block.pdlprt")', header=" standard=asme"),
        "reference.py": reference("plate", [front, top, right], w=60, d=40, t=20, bore=0)},
        {"codes": [], "fails": False, "views": views_json([front, top, right])},
        note="Under `standard=asme` the projection is third-angle: the view above the front view "
             "shows the block from above and the view on its right from the right.")

    # dvw_cylinder: a rod, side on and end on
    rod = cyl_solid(15, 0, 50)
    front = View("front", "s1", orientation("front"), 1, [rod], center=(120, 200))
    top = View("top", "s1", projected(orientation("front"), "down", False), 1, [rod],
               parent=front, direction="down")
    side_c = "rod.side(s.c)"
    front.piece(f"silhouette({side_c})#1", "visible", 50)
    front.piece(f"silhouette({side_c})#2", "visible", 50)
    front.piece(f"edge(rod.cap_end & {side_c})", "visible", 30)
    front.piece(f"edge(rod.cap_start & {side_c})", "visible", 30)
    front.center_line((0, 0, 0), (0, 0, 50))
    top.piece(f"edge(rod.cap_end & {side_c})", "visible", 2 * math.pi * 15)
    top.center_mark((0, 0, 0), 30)
    check_layout([front, top], "iso_a3")
    case("dvw_cylinder", {
        "parts/rod.pdlprt": rod_part(),
        "drawings/dvw_cylinder.pdldrw": drawing("dvw_cylinder", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down"],
            of='part("../parts/rod.pdlprt")'),
        "reference.py": reference("rod", [front, top], r=15, length=50)},
        {"codes": [], "fails": False, "views": views_json([front, top])},
        note="A rod of radius 15 mm and length 50 mm along Z. From the front its outline is the "
             "cylinder's two silhouette lines (#1 the left one, by their first point on the sheet) "
             "and its end circles, seen edge on as lines; the far half of each circle lies under "
             "the near half and is not drawn. From above the near end circle hides the far one. "
             "A centre line and a centre mark.")

    # dvw_tangent: a block with one round, tangent edges and a silhouette
    round_face = "blend.face(body.cap_end & body.side(s.r.right))"
    blk = box_solid(-30, 30, -20, 20, 0, 20)
    front = View("front", "s1", orientation("front"), 1, [blk], center=(120, 200))
    top = View("top", "s1", projected(orientation("front"), "down", False), 1, [blk],
               parent=front, direction="down", settings={"tangent_edges": "thin"})
    rr = 5
    front.piece(edge(CAP1, B), "visible", 60 - rr)
    front.piece(edge(CAP0, B), "visible", 60)
    front.piece(edge(B, L), "visible", 20)
    front.piece(edge(B, R), "visible", 20 - rr)
    front.piece(edge(B, round_face), "visible", math.pi * rr / 2)
    top.piece(edge(CAP1, B), "visible", 60 - rr)
    top.piece(edge(CAP1, T), "visible", 60 - rr)
    top.piece(edge(CAP1, L), "visible", 40)
    top.piece(edge(B, round_face), "visible", rr)
    top.piece(edge(T, round_face), "visible", rr)
    top.piece(f"silhouette({round_face})", "visible", 40)
    top.piece(edge(CAP1, round_face), "tangent", 40)
    check_layout([front, top], "iso_a3")
    case("dvw_tangent", {
        "parts/block.pdlprt": block_part(extra="  fillet blend edges=[edge(body.cap_end & body.side(s.r.right))] r=5 mm\n"),
        "drawings/dvw_tangent.pdldrw": drawing("dvw_tangent", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down tangent_edges=thin"],
            of='part("../parts/block.pdlprt")'),
        "reference.py": reference("round", [front, top])},
        {"codes": [], "fails": False, "views": views_json([front, top])},
        note="A 60 x 40 x 20 mm block with a 5 mm round on its top right edge. From the front the "
             "round is a quarter arc (a sharp edge with the front face); its tangent edges run "
             "toward the viewer and are points. From above, the round's tangent edge with the top "
             "face is a tangent piece; its tangent edge with the right face lies under the round's "
             "silhouette, which wins (a silhouette before a tangent edge), and the round's end arcs "
             "are 5 mm lines.")

    # dvw_thread: a cosmetic external thread, ISO and ASME
    d, length = 24, 30
    d1 = 24 - 2 * (5 / 8) * (math.sqrt(3) / 2) * 2  # ISO 724: d1 = d - 1.0825 P
    assert abs(d1 - 21.834936490538905) < 1e-12
    for std, name in (("iso", "dvw_thread"), ("asme", "dvw_thread_asme")):
        rod = cyl_solid(12, 0, 60)
        third = std == "asme"
        tname = "iso_a3" if std == "iso" else "ansi_b"
        front = View("front", "s1", orientation("front"), 1, [rod], center=(120, 180))
        top = View("top", "s1", projected(orientation("front"), "up" if third else "down", third), 1,
                   [rod], parent=front, direction="up" if third else "down")
        assert top.e == Z
        side_c = "rod.side(s.c)"
        front.piece(f"silhouette({side_c})#1", "visible", 60)
        front.piece(f"silhouette({side_c})#2", "visible", 60)
        front.piece(f"edge(rod.cap_end & {side_c})", "visible", 24)
        front.piece(f"edge(rod.cap_start & {side_c})", "visible", 24)
        front.center_line((0, 0, 0), (0, 0, 60))
        front.thread_line(length)
        front.thread_line(length)
        front.thread_line(d)
        top.piece(f"edge(rod.cap_end & {side_c})", "visible", math.pi * 24)
        top.center_mark((0, 0, 0), 24)
        top.thread_line(math.pi * d1 * (0.75 if std == "iso" else 1))
        check_layout([front, top], tname)
        header = " standard=asme" if third else ""
        case(name, {
            "parts/rod.pdlprt": rod_part(
                r=12, length=60,
                extra='  thread rod_end on=rod.side(s.c) spec="M24x2" length=30 mm from=rod.cap_end\n'),
            f"drawings/{name}.pdldrw": drawing(name, [
                f"sheet s1 size={'a3' if std == 'iso' else 'ansi_b'} {ISO if std == 'iso' else ANSI}",
                "view front on=s1 orient=front at=(120 mm, 180 mm)",
                f"view top on=s1 projected_from=front direction={'up' if third else 'down'}"],
                of='part("../parts/rod.pdlprt")', header=header),
            "reference.py": reference("rod", [front, top], r=12, length=60)},
            {"codes": [], "fails": False, "views": views_json([front, top])},
            note=(f"A cosmetic M24x2 thread, 30 mm from the rod's end, under `standard={std}`. "
                  "Side on: the root's two lines at the minor diameter d1 = 21.8349 mm over the "
                  "thread's length and the thread limit across the 24 mm crest, three thread "
                  "lines. End on: the root circle at the end nearer the viewer, "
                  + ("three quarters of a turn (ISO 6410-1)." if std == "iso"
                     else "a full circle (ASME Y14.6).")
                  + " The thread changes neither the outline nor the centre line and mark."))

    # dvw_normal_to: a view normal to a face, with up= and centers=none
    v = View("face", "s1", orientation("normal_to", up=X, eye=Z), 1, [plate_solid],
             center=(150, 180), settings={"centers": "none"})
    assert (v.e, v.u, v.r) == (Z, X, neg(Y))
    plate_pieces(v)
    bore_centers(v)
    check_layout([v], "iso_a3")
    case("dvw_normal_to", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dvw_normal_to.pdldrw": drawing("dvw_normal_to", [
            f"sheet s1 size=a3 {ISO}",
            "view face on=s1 orient=normal_to(body.cap_end) at=(150 mm, 180 mm) up=+X centers=none"]),
        "reference.py": reference("plate", [v])},
        {"codes": [], "fails": False, "views": views_json([v])},
        note="A view straight onto the plate's top face, its outward normal +Z the eye, turned so "
             "that +X points up: right on the sheet is -Y. `centers=none` leaves out the bore's "
             "centre mark.")

    # dvw_assembly: two plates of an assembly, one partly in front of the other; exclude=
    lower = plate_solid
    upper = plate_solid.moved((30, -40, 10))
    asm = ('pardl 0.2\n\nassembly pair "Two plates" {\n'
           '  instance lower = part("../parts/plate.pdlprt")\n'
           '  instance upper = part("../parts/plate.pdlprt") at=(30 mm, -40 mm, 10 mm)\n\n'
           "  ground lower\n"
           "  explode apart {\n"
           "    step move=[upper] along=+Z distance=40 mm\n"
           "  }\n"
           "}\n")
    front = View("front", "s1", orientation("front"), 1, [lower, upper], center=(150, 210))
    alone = View("alone", "s1", orientation("front"), 1, [lower], center=(150, 120))
    lo, up = "lower/", "upper/"
    front.piece(lo + edge(CAP1, B), "visible", 30)
    front.piece(lo + edge(CAP1, B), "hidden", 70)
    front.piece(lo + edge(CAP0, B), "visible", 100)
    front.piece(lo + edge(B, L), "visible", 20)
    front.piece(lo + edge(B, R), "visible", 10)
    front.piece(lo + edge(B, R), "hidden", 10)
    front.piece(lo + f"silhouette({BORE})#1", "hidden", 20)
    front.piece(lo + f"silhouette({BORE})#2", "hidden", 20)
    plate_pieces(front, prefix=up)
    front.center_line((0, 0, 0), (0, 0, 20))
    front.center_line((30, -40, 10), (30, -40, 30))
    plate_pieces(alone, prefix=lo)
    bore_centers(alone)
    check_layout([front, alone], "iso_a3")
    case("dvw_assembly", {
        "parts/plate.pdlprt": gd.plate(),
        "assemblies/pair.pdlasm": asm,
        "drawings/dvw_assembly.pdldrw": drawing("dvw_assembly", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(150 mm, 210 mm)",
            "view alone on=s1 orient=front at=(150 mm, 120 mm) exclude=[upper]"],
            of='assembly("../assemblies/pair.pdlasm")'),
        "reference.py": reference("pair", [front], offsets=[(0, 0, 0), (30, -40, 10)])},
        {"codes": [], "fails": False, "views": views_json([front, alone])},
        note="Two plates of an assembly, the upper one 30 mm right, 40 mm nearer the viewer and "
             "10 mm up, so that the two overlap (a drawing checks no clashes). From the front the "
             "upper plate hides 70 mm of the lower plate's top edge and 10 mm of its right edge; "
             "sources carry the instance's path. Each bore has its own centre line. The second "
             "view leaves the upper plate out.")

    # dvw_touch: a rod above a block whose end circles touch the block's edges on the sheet
    blk = box_solid(-30, 30, -20, 20, 0, 20)
    rod_s = cyl_solid(20, 0, 10).moved((0.25, 0, 30))
    stack = ('pardl 0.2\n\nassembly stack "A rod above a block" {\n'
           '  instance block = part("../parts/block.pdlprt")\n'
           '  instance rod = part("../parts/rod.pdlprt") at=(0.25 mm, 0 mm, 30 mm)\n\n'
           "  ground block\n"
           "}\n")
    top = View("top", "s1", orientation("top"), 1, [blk, rod_s], center=(200, 150))
    assert top.mid == (0, 0)
    for role, length in ((B, 60), (R, 40), (T, 60), (L, 40)):
        top.piece("block/" + edge(CAP1, role), "visible", length)
    top.piece("rod/edge(rod.cap_end & rod.side(s.c))", "visible", 2 * math.pi * 20)
    top.center_mark((0.25, 0, 30), 40)
    # the rod's circle touches the block's front and back top edges at x = 0.25: they meet at one
    # point each and do not lie on one another, so each edge stays one piece
    for y in (-20, 20):
        assert abs(math.hypot(0, y) - 20) < 1e-12
    check_layout([top], "iso_a3")
    case("dvw_touch", {
        "parts/block.pdlprt": block_part(),
        "parts/rod.pdlprt": rod_part(r=20, length=10),
        "assemblies/stack.pdlasm": stack,
        "drawings/dvw_touch.pdldrw": drawing("dvw_touch", [
            f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(200 mm, 150 mm)"],
            of='assembly("../assemblies/stack.pdlasm")'),
        "reference.py": reference("touch", [top])},
        {"codes": [], "fails": False, "views": views_json([top])},
        note="A 60 x 40 x 20 mm block and, 10 mm above it, a rod of radius 20 mm standing on its end, "
             "its axis 0.25 mm right of the block's centre. From above, the rod's top circle touches "
             "the block's front and back top edges: curves that only touch do not lie on one "
             "another, so each edge is one 60 mm piece and the circle is whole. The rod's lower "
             "circle lies under its upper one and is not drawn; the rod has a centre mark.")

    # dvw_explode: the exploded view of the same assembly, and a view projected from it
    upper_x = plate_solid.moved((30, -40, 50))
    front = View("front", "s1", orientation("front"), 1, [lower, upper_x], center=(130, 200))
    left = View("left", "s1", projected(orientation("front"), "right", False), 1, [lower, upper_x],
               parent=front, direction="right")
    assert left.e == neg(X)
    plate_pieces(front, prefix=lo)
    plate_pieces(front, prefix=up)
    front.center_line((0, 0, 0), (0, 0, 20))
    front.center_line((30, -40, 50), (30, -40, 70))
    # from the left (-X): the lower plate's left face and the upper's, which do not overlap on the
    # sheet (y from -30 to 30 and from -70 to -10, z from 0 to 20 and from 50 to 70)
    for p, _ in ((lo, 0), (up, 50)):
        left.piece(p + edge(CAP1, L), "visible", 60)
        left.piece(p + edge(CAP0, L), "visible", 60)
        left.piece(p + edge(B, L), "visible", 20)
        left.piece(p + edge(L, T), "visible", 20)
        left.piece(p + f"silhouette({BORE})#1", "hidden", 20)
        left.piece(p + f"silhouette({BORE})#2", "hidden", 20)
    left.center_line((0, 0, 0), (0, 0, 20))
    left.center_line((30, -40, 50), (30, -40, 70))
    check_layout([front, left], "iso_a3")
    case("dvw_explode", {
        "parts/plate.pdlprt": gd.plate(),
        "assemblies/pair.pdlasm": asm,
        "drawings/dvw_explode.pdldrw": drawing("dvw_explode", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(130 mm, 200 mm) explode=apart",
            "view left on=s1 projected_from=front direction=right"],
            of='assembly("../assemblies/pair.pdlasm")'),
        "reference.py": reference("pair", [front, left], offsets=[(0, 0, 0), (30, -40, 50)])},
        {"codes": [], "fails": False, "views": views_json([front, left])},
        note="The exploded view `apart` lifts the upper plate by 40 mm, clear of the lower one. A "
             "view projected from it shows the same placement: in first-angle projection the view "
             "on the right of the front view looks from the left (-X).")


def errors():
    def err(name, codes, note, body, files=None, of='part("../parts/plate.pdlprt")', header=""):
        files = dict(files or {})
        files.setdefault("parts/plate.pdlprt", gd.plate())
        files[f"drawings/{name}.pdldrw"] = drawing(name, [f"sheet s1 size=a3 {ISO}"] + body, of=of,
                                                   header=header)
        case(name, files, {"codes": codes, "fails": True}, note=note)

    asm = ('pardl 0.2\n\nassembly pair "Two plates" {\n'
           '  instance lower = part("../parts/plate.pdlprt")\n'
           '  instance upper = part("../parts/plate.pdlprt") at=(0 mm, 0 mm, 20 mm)\n\n'
           "  ground lower\n}\n")
    err("dvw_err_outside", ["E9010"], "The view's box (100 x 20 mm about x = 50 mm) leaves the "
        "frame, which starts at x = 20 mm.", ["view front on=s1 orient=front at=(50 mm, 200 mm)"])
    err("dvw_err_overlap", ["E9011"], "Two views whose boxes overlap.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm)",
         "view back on=s1 orient=back at=(200 mm, 205 mm)"])
    # the plate is 100 x 20 mm from the front and 100 x 60 mm from above: the first box overlaps the
    # title block's rectangle only, the second that and the revision table
    def hits(box):
        return [k for k in keepouts("iso_a3")
                if min(box[2], k[2]) - max(box[0], k[0]) > EPS and min(box[3], k[3]) - max(box[1], k[1]) > EPS]
    assert len(hits((250, 30, 350, 50))) == 1 and len(hits((250, 30, 350, 90))) == 2
    err("dvw_err_title_block", ["E9011"], "A view over the title block's rectangle.",
        ["view front on=s1 orient=front at=(300 mm, 40 mm)"])
    err("dvw_err_two_overlaps", ["E9011", "E9011"],
        "A view over the title block's rectangle and the revision table above it: `E9011` once "
        "for each.", ["view top on=s1 orient=top at=(300 mm, 60 mm)"])
    err("dvw_err_other_sheet", ["E9012"], "A projected view on another sheet than its parent.",
        ["sheet s2 size=a3",
         "view front on=s1 orient=front at=(150 mm, 200 mm)",
         "view top on=s2 projected_from=front direction=down"])
    err("dvw_err_up", ["E9013"], "`up=` along the view's eye: no direction is up.",
        ["view face on=s1 orient=normal_to(body.cap_end) at=(150 mm, 200 mm) up=-Z"])
    err("dvw_err_projected_at", ["E9001"], "A projected view takes no `at=`: its place follows "
        "from its parent.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm)",
         "view top on=s1 projected_from=front direction=down at=(150 mm, 100 mm)"])
    err("dvw_err_no_at", ["E9001"], "A base view without `at=`.",
        ["view front on=s1 orient=front"])
    err("dvw_err_orient", ["E2501"], "An unknown orientation.",
        ["view front on=s1 orient=diagonal at=(150 mm, 200 mm)"])
    err("dvw_err_direction", ["E2501"], "An unknown `direction=`.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm)",
         "view top on=s1 projected_from=front direction=behind"])
    err("dvw_err_hidden", ["E2501"], "An unknown value of `hidden=`.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm) hidden=dotted"])
    err("dvw_err_sheet", ["E2102"], "`on=` names no sheet of the drawing.",
        ["view front on=s9 orient=front at=(150 mm, 200 mm)"])
    err("dvw_err_later", ["E2103"], "A projected view's parent must be declared before it.",
        ["view top on=s1 projected_from=front direction=down",
         "view front on=s1 orient=front at=(150 mm, 200 mm)"])
    err("dvw_err_name", ["E2101"], "A view named like a sheet.",
        ["view s1 on=s1 orient=front at=(150 mm, 200 mm)"])
    err("dvw_err_face", ["E3005"], "`normal_to(...)` needs a planar face; the bore's wall is a "
        "cylinder.", ["view face on=s1 orient=normal_to(bore.wall) at=(150 mm, 200 mm)"])
    err("dvw_err_face_unknown", ["E3001"], "`normal_to(...)` names no face of the plate.",
        ["view face on=s1 orient=normal_to(body.cap_top) at=(150 mm, 200 mm)"])
    err("dvw_err_exclude_part", ["E9001"], "`exclude=` belongs to drawings of assemblies.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm) exclude=[body]"])
    err("dvw_err_exclude_unknown", ["E6001"], "`exclude=` names no instance of the assembly.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm) exclude=[middle]"],
        files={"assemblies/pair.pdlasm": asm}, of='assembly("../assemblies/pair.pdlasm")')
    err("dvw_err_explode_unknown", ["E6001"], "`explode=` names no exploded view of the assembly.",
        ["view front on=s1 orient=front at=(150 mm, 200 mm) explode=service"],
        files={"assemblies/pair.pdlasm": asm}, of='assembly("../assemblies/pair.pdlasm")')


def main():
    for d in os.listdir(ROOT):
        if d.startswith("dvw_"):
            shutil.rmtree(os.path.join(ROOT, d))
    valid()
    errors()


if __name__ == "__main__":
    main()
