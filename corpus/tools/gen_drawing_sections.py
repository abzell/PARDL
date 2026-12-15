#!/usr/bin/env python3
"""Sections and derived views of drawings (spec/drawing.md § Derived views; #79).

Writes the `dsc_*` cases: drawings with sections (full, by a model plane, stepped into a half
section, aligned, of an assembly with an uncut pin, of the hydraulic clevis through its pin bore),
details, an auxiliary view, breakouts and broken views. The expected results are worked out here in
closed form from the rules of the chapter: each view's pieces with their lengths on the sheet, its
cut faces with their areas and hatch lines, its label and caption, the cutting line and arrows in
the parent, a detail's boundary and a broken view's break lines. Hatch lines are counted by
intersecting the lines `-x sin a + y cos a = k s` with each cut face as drawn; every case asserts
that no line comes within 1e-3 mm of a corner or a tangent of a face, so that tools agree on the
count. Where build123d can draw the same section (a plane cut of the solids), `reference.py` draws
it and measures the cut faces' areas; corpus/tools/compare_reference.py compares them.

Usage: python3 corpus/tools/gen_drawing_sections.py
"""
import math
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT  # noqa: E402
import gen_drawings as gd  # noqa: E402
import gen_drawing_views as gv  # noqa: E402
from gen_drawing_views import (X, Y, Z, add, block_part, box_solid, cross, dot, edge, mul, neg,  # noqa: E402
                               orientation, plate_pieces, rod_part, sub, unit, View, Solid,
                               CAP0, CAP1, B, R, T, L, BORE)

ISO = gd.ISO
ANSI = gd.ANSI
EPS = 1e-6
MARGIN = 1e-3  # hatch lines keep this far from corners and tangents (see the docstring)


def close(a, b, tol=1e-12):
    return all(abs(p - q) <= tol for p, q in zip(a, b))


def cut(view, k=None):
    return f"cut({view})" + (f"#{k}" if k else "")


# --- frames of derived views (spec/drawing.md § Sections, § Auxiliary views) -----------------------

def fold(e, e2, d):
    """The quarter turn about `d` that brings `e` to `e2`."""
    def f(v):
        return add(add(mul(d, dot(v, d)), mul(e2, dot(v, e))), mul(e, -dot(v, e2)))
    return f


def section_frame(parent, d_view):
    """(e, u, r) of a section whose first segment runs along `d_view` in its parent."""
    e, u, r = parent
    d = unit(add(mul(r, d_view[0]), mul(u, d_view[1])))
    es = cross(e, d)
    f = fold(e, es, d)
    frame = (es, f(u), f(r))
    assert close(cross(frame[2], frame[1]), es) and close(f(e), es)
    return frame


def aux_frame(parent, ea):
    e, u, r = parent
    assert abs(dot(e, ea)) < 1e-12
    d = unit(cross(e, ea))
    f = fold(e, ea, d)
    frame = (ea, f(u), f(r))
    assert close(cross(frame[2], frame[1]), ea)
    return frame


# A horizontal cut from left to right in a front view gives the view from above, one from right to
# left in a top view the front view (spec/drawing.md § Sections).
assert section_frame(orientation("front"), (1, 0)) == orientation("top")
assert all(close(a, b) for a, b in zip(section_frame(orientation("top"), (-1, 0)), orientation("front")))


# --- captions --------------------------------------------------------------------------------------

def caption_text(kind, label, scale, sheet_scale, std):
    st = gd.scale_text(scale)
    if kind == "section":
        text = f"{label}-{label}" if std == "iso" else f"SECTION {label}-{label}"
    elif kind == "detail":
        text = f"{label} ({st})" if std == "iso" else f"DETAIL {label} SCALE {st}"
    else:
        text = label if std == "iso" else f"VIEW {label}"
    if kind != "detail" and abs(scale - sheet_scale) > 1e-12:
        text += f" ({st})" if std == "iso" else f" SCALE {st}"
    return text


# --- hatching (spec/drawing.md § Hatching) ---------------------------------------------------------

def hatch(polys, circles, angle, spacing, clip=None):
    """The hatch lines of a region on the sheet: the even-odd interior of the polygons `polys` and
    the circles `circles` ((centre, radius)), within `clip` (None, ('circle', c, r) or
    ('rect', l, b, r, t)). Returns (pieces, total length)."""
    a = math.radians(angle)
    n = (-math.sin(a), math.cos(a))
    t = (math.cos(a), math.sin(a))

    def d2(p, q):
        return p[0] * q[0] + p[1] * q[1]

    vals = [d2(p, n) for poly in polys for p in poly]
    vals += [d2(c, n) + s * r for c, r in circles for s in (-1, 1)]
    corners = [p for poly in polys for p in poly]
    if clip and clip[0] == "rect":
        _, cl, cb, cr, ct = clip
        corners += [(cl, cb), (cr, cb), (cr, ct), (cl, ct)]
    pieces, total = 0, 0.0
    for k in range(math.floor(min(vals) / spacing) - 1, math.ceil(max(vals) / spacing) + 2):
        c = k * spacing
        for p in corners:
            assert abs(d2(p, n) - c) > MARGIN, ("a hatch line through a corner", p, k)
        lam = []
        for poly in polys:
            for i, p in enumerate(poly):
                q = poly[(i + 1) % len(poly)]
                np_, nq = d2(p, n) - c, d2(q, n) - c
                if np_ * nq < 0:
                    f = np_ / (np_ - nq)
                    lam.append(d2((p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])), t))
        for cc, r in circles:
            dq = d2(cc, n) - c
            assert abs(abs(dq) - r) > MARGIN, ("a hatch line tangent to a circle", cc, k)
            if abs(dq) < r:
                h = math.sqrt(r * r - dq * dq)
                lam += [d2(cc, t) - h, d2(cc, t) + h]
        lam.sort()
        assert len(lam) % 2 == 0
        segs = [(lam[i], lam[i + 1]) for i in range(0, len(lam), 2)]
        if clip:
            if clip[0] == "circle":
                _, cc, r = clip
                dq = d2(cc, n) - c
                assert abs(abs(dq) - r) > MARGIN
                if abs(dq) >= r:
                    segs = []
                else:
                    h = math.sqrt(r * r - dq * dq)
                    lo, hi = d2(cc, t) - h, d2(cc, t) + h
                    segs = [(max(s0, lo), min(s1, hi)) for s0, s1 in segs if min(s1, hi) > max(s0, lo)]
            else:
                _, cl, cb, cr, ct = clip
                base = (n[0] * c, n[1] * c)  # the point of the line nearest the origin
                lo, hi = -math.inf, math.inf
                for i, (b0, b1) in enumerate(((cl, cr), (cb, ct))):
                    if abs(t[i]) < 1e-15:
                        assert b0 < base[i] < b1
                        continue
                    u0, u1 = sorted([(b0 - base[i]) / t[i], (b1 - base[i]) / t[i]])
                    lo, hi = max(lo, u0), min(hi, u1)
                segs = [(max(s0, lo), min(s1, hi)) for s0, s1 in segs if min(s1, hi) > max(s0, lo)]
        for s0, s1 in segs:
            length = s1 - s0
            assert abs(length - 0.01) > MARGIN
            if length >= 0.01:
                pieces += 1
                total += length
    return pieces, total


# The hatch of a 10 mm square at 45 deg, 3 mm apart, from a line through no corner: every line
# through the square (5 of them) is one piece, and their lengths add up to the area over the spacing within a
# spacing's worth of the two corners.
_p, _t = hatch([[(0.5, 0.25), (10.5, 0.25), (10.5, 10.25), (0.5, 10.25)]], [], 45, 3)
assert _p == 5 and abs(_t - 100 / 3) < 3


# --- views ----------------------------------------------------------------------------------------

class DView(View):
    """A view of spec/drawing.md with what § Derived views adds: kind, parent, label and caption,
    cut faces, the cutting line or arrow in the parent, a detail's boundary, breaks and breakouts."""

    def __init__(self, name, sheet, frame, scale, solids, center=None, kind="view", of=None,
                 label=None, std="iso", sheet_scale=1, breaks=(), vertical=False, break_gap=10,
                 **kw):
        View.__init__(self, name, sheet, frame, scale, solids, center=center, **kw)
        self.kind, self.of, self.label, self.std = kind, of, label, std
        self.sheet_scale = sheet_scale
        self.cut_faces = []
        self.cutting = None
        self.arrow = None
        self.boundary = None
        self.breakouts = {}
        self.breaks = sorted(breaks)
        self.vertical = vertical
        self.break_gap = break_gap
        if self.breaks:
            ax = 1 if vertical else 0
            vec = self.u if vertical else self.r
            self.lo = min(s.support(vec)[0] for s in solids)
            hi = max(s.support(vec)[1] for s in solids)
            for (a, b), nxt in zip(self.breaks, self.breaks[1:] + [(math.inf, math.inf)]):
                assert self.lo < a < b < hi and b < nxt[0]
            length = scale * (hi - self.lo) - sum(scale * (b - a) - break_gap for a, b in self.breaks)
            box = list(self.box)
            box[ax], box[ax + 2] = self.center[ax] - length / 2, self.center[ax] + length / 2
            self.box = tuple(box)

    def at(self, q):
        x, y = View.at(self, q)
        if not self.breaks:
            return x, y
        ax = 1 if self.vertical else 0
        tq = dot(q, self.u if self.vertical else self.r)
        for a, b in self.breaks:
            assert not (a + EPS < tq < b - EPS), "a point in a break"
        prior = [(a, b) for a, b in self.breaks if b <= tq + EPS]
        v = (self.box[ax] + self.scale * (tq - self.lo - sum(b - a for a, b in prior))
             + len(prior) * self.break_gap)
        return (v, y) if ax == 0 else (x, v)

    def view_pt(self, p):
        """A point of the view, (q . r, q . u), on the sheet."""
        return self.at(add(mul(self.r, p[0]), mul(self.u, p[1])))

    def break_lines(self):
        out, acc = [], 0.0
        ax = 1 if self.vertical else 0
        for n, (a, b) in enumerate(self.breaks):
            x = self.box[ax] + self.scale * (a - self.lo - acc) + n * self.break_gap
            out += [x, x + self.break_gap]
            acc += b - a
        return out

    def frame_box(self):
        lft, bot, rgt, top = self.box
        return (lft, bot, rgt, top + 10) if self.kind != "view" else self.box

    def caption(self):
        lft, _, rgt, top = self.box
        return {"text": caption_text(self.kind, self.label, self.scale, self.sheet_scale, self.std),
                "anchor_mm": [float((lft + rgt) / 2), float(top + 3)]}

    def cut_face(self, source, area, polys, circles=(), angle=45, spacing=3, clip=None):
        pieces, length = hatch(polys, list(circles), angle, spacing, clip)
        self.cut_faces.append({"source": source, "area_mm2": float(area),
                               "hatch_angle_deg": float(angle % 180),
                               "hatch_spacing_mm": float(spacing),
                               "hatch_lines": {"pieces": pieces, "length_mm": float(length)}})

    def poly(self, pts):
        return [self.at(p) for p in pts]

    def result(self):
        out = View.result(self)
        if self.kind != "view":
            out["kind"] = self.kind
            out["parent"] = self.of
            out["label"] = self.label
            out["caption"] = self.caption()
        if self.cut_faces:
            out["cut_faces"] = sorted(self.cut_faces, key=lambda c: c["source"])
        if self.cutting is not None:
            out["cutting_line"] = self.cutting
        if self.arrow is not None:
            out["arrow"] = self.arrow
        if self.boundary is not None:
            out["boundary"] = self.boundary
        if self.breaks:
            out["break_lines_mm"] = [float(x) for x in self.break_lines()]
        if self.breakouts:
            out["breakouts"] = {k: {"boundary_length_mm": float(v)} for k, v in sorted(self.breakouts.items())}
        return out


def fl(p):
    return [float(p[0]), float(p[1])]


def cutting_line(parent, pts, whole, half=False):
    """The cutting line of a section in its parent (spec/drawing.md § Labels and captions): `pts`
    are the cut line's points in the view; `whole` for a line or a reference; `half` for a half
    section (no arrow at its last end)."""
    P = [parent.view_pt(p) for p in pts]
    lft, bot, rgt, top = parent.box

    def norm(v):
        n = math.hypot(*v)
        return (v[0] / n, v[1] / n)

    def slab(p, d):
        lo, hi = -math.inf, math.inf
        for i, (b0, b1) in enumerate(((lft, rgt), (bot, top))):
            if abs(d[i]) > 1e-15:
                u0, u1 = sorted([(b0 - p[i]) / d[i], (b1 - p[i]) / d[i]])
                lo, hi = max(lo, u0), min(hi, u1)
            else:
                assert b0 < p[i] < b1
        return lo, hi

    if whole:
        d = norm(sub(P[-1], P[0]))
        lo, hi = slab(P[0], d)
        ends = [add(P[0], mul(d, lo - 5)), add(P[0], mul(d, hi + 5))]
        points = ends
    else:
        d0 = norm(sub(P[0], P[1]))
        d1 = norm(sub(P[-1], P[-2]))
        assert lft < P[1][0] < rgt and bot < P[1][1] < top
        first = add(P[1], mul(d0, slab(P[1], d0)[1] + 5))
        last = add(P[-2], mul(d1, slab(P[-2], d1)[1] + 5))
        points = [first] + P[1:-1] + [last]
    arrows = []
    for i, (a, b) in enumerate(((points[0], points[1]), (points[-2], points[-1]))):
        if half and i == 1:
            continue
        d = norm(sub(b, a))
        w = (d[1], -d[0])
        tip = points[0] if i == 0 else points[-1]
        arrows.append({"tail_mm": fl(sub(tip, mul(w, 10))), "tip_mm": fl(tip)})
    return {"points_mm": [fl(p) for p in points], "arrows": arrows}


def check_layout(views, tname):
    """Every frame within the sheet's frame, apart from the others and from the template's
    rectangles (spec/drawing.md § Placement, § Labels and captions)."""
    fl_, fb, fr, ft = gd.frame(gd.STD[tname])
    rects = gv.keepouts(tname)
    for v in views:
        lft, bot, rgt, top = v.frame_box()
        assert lft >= fl_ - EPS and bot >= fb - EPS and rgt <= fr + EPS and top <= ft + EPS, (v.name, v.frame_box())
        for k in rects + [w.frame_box() for w in views if w is not v]:
            assert min(rgt, k[2]) - max(lft, k[0]) <= EPS or min(top, k[3]) - max(bot, k[1]) <= EPS, (v.name, k)


def views_json(views):
    return {v.name: v.result() for v in views}


# --- cases -----------------------------------------------------------------------------------------

VIEW_STATEMENTS = ("view ", "section ", "detail ", "auxiliary ")


def case(name, files, expected, note, partial=False):
    """`partial`: expected.json lists some of the drawing's views (corpus/README.md § Drawings)."""
    if "views" in expected:
        declared = [line.split()[1] for text in files.values() for line in text.splitlines()
                    if line.strip().startswith(VIEW_STATEMENTS)]
        listed = list(expected["views"])
        if partial:
            assert [d for d in declared if d in listed] == listed, (name, declared, listed)
        else:
            assert declared == listed, (name, declared, listed)
    gd.case(name, files, expected, note=note)


def drawing(name, body, of='part("../parts/plate.pdlprt")', header=""):
    return gd.drawing(name, body, header=header, of=of)


REF_HELPERS = gv.reference("none", []).split("views = {}")[0]


def reference(shape_code, views=(), areas=()):
    """The reference.py of a case. `views`: (name, shape expression, eye, up, scale[, "visible"]):
    build123d draws the shape with its hidden-line removal and the script prints the total visible
    and hidden length on the sheet (only the visible length where build123d's hidden lines include
    hidden tangent edges, which views do not count); `areas`: (name, shape expression, point, normal): the total area of the
    shape's planar faces on that plane, the cut faces of a section."""
    head, tail = REF_HELPERS.split("\n\ndef _carrier", 1)
    lines = [head.rstrip("\n"), shape_code.rstrip("\n"), "", "", "def _carrier" + tail.rstrip("\n"), "",
             "",
             "def cut_area(s, p, n):",
             "    total = 0.0",
             "    for f in s.faces():",
             "        if f.geom_type != GeomType.PLANE:",
             "            continue",
             "        c = f.center()",
             "        m = f.normal_at(c)",
             "        if abs(abs(m.X * n[0] + m.Y * n[1] + m.Z * n[2]) - 1) < 1e-9 and \\",
             "                abs((c.X - p[0]) * n[0] + (c.Y - p[1]) * n[1] + (c.Z - p[2]) * n[2]) < 1e-6:",
             "            total += f.area",
             "    return total",
             "",
             "",
             "views = {}",
             "areas = {}"]
    for name, expr, e, u, scale, *only in views:
        lines.append(f"vis, hid = totals(*({expr}).drawing_view({tuple(mul(e, 1000))}, {tuple(u)}, (0, 0, 0)))")
        if only == ["visible"]:
            lines.append(f"views[{name!r}] = {{'visible_mm': {scale!r} * vis}}")
        else:
            lines.append(f"views[{name!r}] = {{'visible_mm': {scale!r} * vis, 'hidden_mm': {scale!r} * hid}}")
    for name, expr, p, n in areas:
        lines.append(f"areas[{name!r}] = cut_area({expr}, {tuple(p)}, {tuple(n)})")
    lines.append('print(json.dumps({"views": views, "cut_areas": areas}))')
    return "\n".join(lines) + "\n"


PLATE_SHAPE = ("shape = Box(100, 60, 20, align=(Align.CENTER, Align.CENTER, Align.MIN)) - "
               "Cylinder(10, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))")


def half_space(axis, value, keep_above):
    """A build123d box for the half-space `axis >= value` (keep_above) or `axis <= value`."""
    size = 1000
    c = [0, 0, 0]
    c[axis] = value + (size / 2 if keep_above else -size / 2)
    return f"Pos{tuple(c)} * Box({size}, {size}, {size})"


# --- the plate (gd.plate: 100 x 60 x 20 mm, a 20 mm bore along Z) ----------------------------------

PLATE = box_solid(-50, 50, -30, 30, 0, 20)


def plate_front(center):
    v = DView("front", "s1", orientation("front"), 1, [PLATE], center=center)
    plate_pieces(v)
    gv.bore_centers(v)
    return v


def plate_top(center, name="top"):
    v = DView(name, "s1", orientation("top"), 1, [PLATE], center=center)
    plate_pieces(v)
    gv.bore_centers(v)
    return v


def full_section(front, name, label, center):
    """The plate's front view cut at z = 10 mm from left to right: the view from above of its lower
    half, the cut face 100 x 60 mm less the bore."""
    sec = DView(name, "s1", section_frame(front.frame(), (1, 0)), 1, [box_solid(-50, 50, -30, 30, 0, 10)],
                center=center, kind="section", of=front.name, label=label,
                settings={"hidden_lines": "none"})
    assert (sec.e, sec.u, sec.r) == (Z, Y, X)
    for role, length in ((B, 100), (R, 60), (T, 100), (L, 60)):
        sec.piece(edge(role, cut(name)), "visible", length)
    sec.piece(edge(BORE, cut(name)), "visible", 20 * math.pi)
    # the plate's lower edges and the bore's lower circle lie on these: drawn once
    sec.center_mark((0, 0, 0), 20)
    sec.cut_face(cut(name), 6000 - 100 * math.pi,
                 [sec.poly([(-50, -30, 10), (50, -30, 10), (50, 30, 10), (-50, 30, 10)])],
                 [(sec.at((0, 0, 10)), 10)])
    sec.cutting = cutting_line(front, [(-60, 10), (60, 10)], whole=True)
    return sec


def frame_of(v):
    return (v.e, v.u, v.r)


DView.frame = frame_of


def valid():
    # dsc_full: a full section of the plate
    front = plate_front((120, 220))
    sec = full_section(front, "sec_a", "A", (300, 200))
    assert sec.cutting == {"points_mm": [[65.0, 220.0], [175.0, 220.0]],
                           "arrows": [{"tail_mm": [65.0, 230.0], "tip_mm": [65.0, 220.0]},
                                      {"tail_mm": [175.0, 230.0], "tip_mm": [175.0, 220.0]}]}
    check_layout([front, sec], "iso_a3")
    case("dsc_full", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dsc_full.pdldrw": drawing("dsc_full", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 220 mm)",
            "section sec_a on=s1 of=front cut=line((-60 mm, 10 mm), (60 mm, 10 mm)) at=(300 mm, 200 mm)"]),
        "reference.py": reference(PLATE_SHAPE + "\nkept = shape & " + half_space(2, 10, False),
                                  [("front", "shape", front.e, front.u, 1), ("sec_a", "kept", sec.e, sec.u, 1)],
                                  [("sec_a", "kept", (0, 0, 10), Z)])},
        {"codes": [], "fails": False, "views": views_json([front, sec])},
        note="The plate cut half way up by a horizontal line drawn from left to right in its front "
             "view: the viewer stands above the line and looks down, so the section is the view "
             "from above of the lower half, its eye +Z. The cut face is the plate's outline less the "
             "bore (6000 - 100 pi mm^2), hatched at 45 deg every 3 mm; the edges below it lie on its "
             "own. The section is labelled A (the first free letter) and captioned `A-A`, 3 mm above "
             "its box; the cutting line crosses the front view's box and runs 5 mm beyond it, its "
             "arrows 10 mm long pointing down. Sections draw no hidden lines by default.")

    # dsc_plane: a section by a model plane, reversed with `flip`, explicit label and hatching
    top = plate_top((120, 200))
    secb = DView("sec_b", "s1", section_frame(top.frame(), (-1, 0)), 1, [box_solid(-50, 50, 0, 30, 0, 20)],
                 center=(300, 200), kind="section", of="top", label="B", settings={"hidden_lines": "none"})
    assert all(close(a, b) for a, b in zip((secb.e, secb.u, secb.r), orientation("front")))
    for k, (x0, x1, outer) in enumerate(((-50, -10, L), (10, 50, R)), start=1):
        secb.piece(edge(CAP1, cut("sec_b", k)), "visible", 40)
        secb.piece(edge(CAP0, cut("sec_b", k)), "visible", 40)
        secb.piece(edge(outer, cut("sec_b", k)), "visible", 20)
        secb.piece(edge(BORE, cut("sec_b", k)), "visible", 20)
        secb.cut_face(cut("sec_b", k), 800, [secb.poly([(x0, 0, 0), (x1, 0, 0), (x1, 0, 20), (x0, 0, 20)])],
                      angle=30, spacing=4)
    # through the bore the back half of its wall: its two half circles, edge on
    secb.piece(edge(CAP1, BORE), "visible", 20)
    secb.piece(edge(CAP0, BORE), "visible", 20)
    secb.center_line((0, 0, 0), (0, 0, 20))
    secb.cutting = cutting_line(top, [(1, 0), (-1, 0)], whole=True)
    assert secb.cutting["points_mm"] == [[175.0, 200.0], [65.0, 200.0]]
    assert secb.cutting["arrows"][0] == {"tail_mm": [175.0, 190.0], "tip_mm": [175.0, 200.0]}
    check_layout([top, secb], "iso_a3")
    case("dsc_plane", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dsc_plane.pdldrw": drawing("dsc_plane", [
            f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(120 mm, 200 mm)",
            'section sec_b on=s1 of=top cut=plane.XZ at=(300 mm, 200 mm) label="B" hatch_angle=30 deg '
            "hatch_spacing=4 mm flip"]),
        "reference.py": reference(PLATE_SHAPE + "\nkept = shape & " + half_space(1, 0, True),
                                  [("top", "shape", top.e, top.u, 1), ("sec_b", "kept", secb.e, secb.u, 1)],
                                  [("sec_b", "kept", (0, 0, 0), Y)])},
        {"codes": [], "fails": False, "views": views_json([top, secb])},
        note="The plate's top view cut by the plane XZ. Its cut line runs from left to right on the "
             "sheet; `flip` reverses it, so the viewer stands in front (-Y) and keeps the back half: "
             "the section is the front view. The bore splits the cut into two faces, 800 mm^2 each, "
             "numbered by their centroids (x first); between them the back half of the bore shows "
             "its two half circles edge on. `label=` and the hatching are given; the cutting line's "
             "first end is on the right.")

    # dsc_half: a stepped cut into a half section
    top = plate_top((120, 200))
    secc = DView("sec_c", "s1", section_frame(top.frame(), (-1, 0)), 1, [PLATE], center=(300, 200),
                 kind="section", of="top", label="A", settings={"hidden_lines": "none"})
    c = cut("sec_c")
    secc.piece(edge(CAP1, B), "visible", 50)
    secc.piece(edge(CAP0, B), "visible", 50)
    secc.piece(edge(B, L), "visible", 20)
    secc.piece(edge(CAP1, c), "visible", 40)
    secc.piece(edge(CAP0, c), "visible", 40)
    secc.piece(edge(R, c), "visible", 20)
    secc.piece(edge(BORE, c), "visible", 20)
    secc.piece(edge(CAP1, BORE), "visible", 10)
    secc.piece(edge(CAP0, BORE), "visible", 10)
    secc.piece(f"silhouette({BORE})#1", "hidden", 20)
    secc.center_line((0, 0, 0), (0, 0, 20))
    secc.cut_face(c, 800, [secc.poly([(10, 0, 0), (50, 0, 0), (50, 0, 20), (10, 0, 20)])])
    secc.cutting = cutting_line(top, [(60, 0), (0, 0), (0, -40)], whole=False, half=True)
    assert secc.cutting == {"points_mm": [[175.0, 200.0], [120.0, 200.0], [120.0, 165.0]],
                            "arrows": [{"tail_mm": [175.0, 190.0], "tip_mm": [175.0, 200.0]}]}
    check_layout([top, secc], "iso_a3")
    case("dsc_half", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dsc_half.pdldrw": drawing("dsc_half", [
            f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(120 mm, 200 mm)",
            "section sec_c on=s1 of=top cut=steps([(60 mm, 0 mm), (0 mm, 0 mm), (0 mm, -40 mm)]) "
            "at=(300 mm, 200 mm)"]),
        "reference.py": reference(PLATE_SHAPE + "\nkept = shape - Pos(500, -500, 0) * Box(1000, 1000, 1000)",
                                  [], [("sec_c", "kept", (0, 0, 0), Y)])},
        {"codes": [], "fails": False, "views": views_json([top, secc])},
        note="A half section: the steps run in from the right along y = 0 to the bore's axis and "
             "then out of the plate toward -Y, so the front right quarter is removed. The section "
             "is the front view: on the left the plate's front face with the bore's hidden "
             "silhouette (drawn only with `hidden=dashed`, counted all the same), on the right the "
             "cut face (800 mm^2) and, through the bore, the back of its wall. The step face on "
             "x = 0 is not drawn, hatched or listed; the bore's centre line divides the halves. "
             "The last segment runs along the viewing direction: no arrow at that end.")

    # dsc_aligned: an aligned section of a disc with two holes
    disc = ('pardl 0.2\n\npart disc "Disc with two holes" {\n'
            "  sketch s on plane.XY {\n"
            "    circle c center=(0 mm, 0 mm) r=30 mm\n"
            "  }\n"
            "  extrude body from s.c distance=20 mm\n"
            "  sketch h on plane.XY {\n"
            "    circle a center=(0 mm, 20 mm) r=4 mm\n"
            "    circle b center=(-12 mm, -16 mm) r=4 mm\n"
            "  }\n"
            "  extrude holes from h op=subtract through_all\n"
            "}\n")
    rim, ha, hb = "body.side(s.c)", "holes.side(h.a)", "holes.side(h.b)"
    disc_solid = Solid([], [((0, 0, 0), Z, 30), ((0, 0, 20), Z, 30)])
    top = DView("top", "s1", orientation("top"), 1, [disc_solid], center=(120, 200))
    top.piece(edge(CAP1, rim), "visible", 60 * math.pi)
    top.piece(edge(CAP1, ha), "visible", 8 * math.pi)
    top.piece(edge(CAP1, hb), "visible", 8 * math.pi)
    top.center_mark((0, 0, 0), 60)
    top.center_mark((0, 20, 0), 8)
    top.center_mark((-12, -16, 0), 8)
    # the cut: (0, 40) -> (0, 0) -> (-24, -32); the second hole lies on the second segment
    p0, cc, p1 = (0, 40), (0, 0), (-24, -32)
    assert abs(math.hypot(-12, -16) - 20) < 1e-12 and abs((-12) * p1[1] - (-16) * p1[0]) < 1e-12
    turn = math.degrees(math.atan2(-1, 0) - math.atan2(p1[1], p1[0]))  # brings segment 2 onto -Y
    assert abs(turn - math.degrees(math.atan2(3, 4))) < 1e-9  # 36.87 deg counterclockwise
    secd = DView("sec_d", "s1", section_frame(top.frame(), (0, -1)), 1,
                 [box_solid(-30, 0, -30, 30, 0, 20)], center=(225, 200), kind="section", of="top",
                 label="A", settings={"hidden_lines": "none"})
    assert close(secd.e, X) and close(secd.r, neg(Z)) and close(secd.u, Y)
    # the cut faces on x = 0 as shown: the turned part's below the axis
    faces = {1: (-30, -24), 2: (-16, 0), 3: (0, 16), 4: (24, 30)}
    for k, (y0, y1) in faces.items():
        c = cut("sec_d", k)
        secd.piece(edge(CAP0, c), "visible", y1 - y0)
        secd.piece(edge(CAP1, c), "visible", y1 - y0)
        if k in (1, 4):
            secd.piece(edge(rim, c), "visible", 20)
        secd.piece(edge(c, ha if k > 2 else hb), "visible", 20)
        secd.cut_face(c, 20 * (y1 - y0), [secd.poly([(0, y0, 0), (0, y1, 0), (0, y1, 20), (0, y0, 20)])])
    for hole in (ha, hb):  # the far halves of the holes, through them
        secd.piece(edge(CAP0, hole), "visible", 8)
        secd.piece(edge(CAP1, hole), "visible", 8)
    secd.center_line((0, 0, 0), (0, 0, 20))
    secd.center_line((0, 20, 0), (0, 20, 20))
    secd.center_line((0, -20, 0), (0, -20, 20))  # the second hole's, turned with it
    secd.cutting = cutting_line(top, [p0, cc, p1], whole=False)
    assert all(close(a, b, 1e-9) for a, b in zip(
        secd.cutting["points_mm"], [[120, 235], [120, 200], [94.5, 166]]))
    assert close(secd.cutting["arrows"][0]["tail_mm"], [130, 235], 1e-9)
    assert close(secd.cutting["arrows"][1]["tail_mm"], [102.5, 160], 1e-9)
    check_layout([top, secd], "iso_a3")
    assert sum(20 * (y1 - y0) for y0, y1 in faces.values()) == 880
    case("dsc_aligned", {
        "parts/disc.pdlprt": disc,
        "drawings/dsc_aligned.pdldrw": drawing("dsc_aligned", [
            f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(120 mm, 200 mm)",
            "section sec_d on=s1 of=top cut=aligned([(0 mm, 40 mm), (0 mm, 0 mm), (-24 mm, -32 mm)]) "
            "at=(225 mm, 200 mm)"],
            of='part("../parts/disc.pdlprt")'),
        "reference.py": reference(
            "disc = Cylinder(30, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "for x, y in ((0, 20), (-12, -16)):\n"
            "    disc = disc - Pos(x, y, 0) * Cylinder(4, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "first = disc & Pos(-500, 500, 0) * Box(1000, 1000, 1000)\n"
            f"second = (Rot(0, 0, {turn!r}) * disc) & Pos(-500, -500, 0) * Box(1000, 1000, 1000)\n"
            "kept = Compound(children=[first, second])",
            [], [("sec_d", "kept", (0, 0, 0), X)])},
        {"codes": [], "fails": False, "views": views_json([top, secd])},
        note="An aligned section of a disc with two holes 20 mm from its axis, 143.13 deg apart: the "
             "cut runs down from the top through the first hole to the axis and on through the "
             "second. The first segment points along -Y, so the section looks from +X (right -Z, up "
             "Y). The part beyond the bisector of the two segments is turned 36.87 deg about the "
             "axis, bringing the second hole onto the first segment's line: the two cut planes show "
             "as one, four faces (120 and 320 mm^2 each side) numbered by their centroids where "
             "they are shown. No line is drawn at the bend, and the second hole's centre line is "
             "turned with it. The arrow at the second end is perpendicular to its own segment.")

    # dsc_detail: a circular detail of a view and a rectangular detail of a section
    front = plate_front((120, 220))
    sec = full_section(front, "sec_a", "A", (120, 120))
    detb = DView("det_b", "s1", front.frame(), 4, [PLATE], center=(300, 200), kind="detail",
                 of="front", label="B")
    detb.mid = (45, 15)
    detb.box = (300 - 32, 200 - 32, 300 + 32, 200 + 32)
    inside = 5 + math.sqrt(39)  # the right edge and the top edge within the circle of 8 mm about (45, 15)
    assert abs((50 - 45) ** 2 + (20 - inside - 15) ** 2 - 64) < 1e-9
    detb.piece(edge(B, R), "visible", inside)
    detb.piece(edge(CAP1, B), "visible", inside)
    detb.boundary = {"center_mm": [165.0, 225.0], "radius_mm": 8.0}
    assert front.view_pt((45, 15)) == (165, 225)
    detc = DView("det_c", "s1", sec.frame(), 2, [PLATE], center=(300, 110), kind="detail",
                 of="sec_a", label="C", settings={"hidden_lines": "none"})
    detc.mid = (-45, 25)
    detc.box = (300 - 20, 110 - 16, 300 + 20, 110 + 16)
    detc.piece(edge(L, cut("sec_a")), "visible", 13)
    detc.piece(edge(T, cut("sec_a")), "visible", 15)
    detc.cut_face(cut("sec_a"), 15 * 13,
                  [detc.poly([(-50, -30, 10), (50, -30, 10), (50, 30, 10), (-50, 30, 10)])],
                  [(detc.at((0, 0, 10)), 20)], clip=("rect",) + detc.box)
    detc.boundary = {"rect_mm": [65.0, 137.0, 85.0, 153.0]}
    assert sec.view_pt((-45, 25)) == (75, 145)
    views = [front, sec, detb, detc]
    check_layout(views, "iso_a3")
    case("dsc_detail", {
        "parts/plate.pdlprt": gd.plate(),
        "drawings/dsc_detail.pdldrw": drawing("dsc_detail", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 220 mm)",
            "section sec_a on=s1 of=front cut=line((-60 mm, 10 mm), (60 mm, 10 mm)) at=(120 mm, 120 mm)",
            "detail det_b on=s1 of=front center=(45 mm, 15 mm) radius=8 mm at=(300 mm, 200 mm) scale=4",
            "detail det_c on=s1 of=sec_a center=(-45 mm, 25 mm) size=(20 mm, 16 mm) at=(300 mm, 110 mm)"])},
        {"codes": [], "fails": False, "views": views_json(views)},
        note="Two details. B: the front view's top right corner within a circle of 8 mm about "
             "(45, 15) at 4:1, its box the circle at that scale; the right and top edges run "
             "5 + sqrt(39) mm inside the circle. C: a 20 x 16 mm rectangle of the section A at "
             "twice its scale (the default), with the part of the cut face within it (195 mm^2), "
             "hatched at the section's angle and spacing on paper. Captions `B (4:1)` and "
             "`C (2:1)`; a detail takes its parent's settings, so C draws no hidden lines.")

    # dsc_aux: an auxiliary view of a wedge's slope and a section, under ASME
    wedge = ('pardl 0.2\n\npart wedge "Wedge" {\n'
             "  sketch s on plane.XY {\n"
             "    line l1 start=(-30 mm, -20 mm) end=(30 mm, -20 mm)\n"
             "    line l2 start=(30 mm, -20 mm) end=(30 mm, 0 mm)\n"
             "    line l3 start=(30 mm, 0 mm) end=(-30 mm, 20 mm)\n"
             "    line l4 start=(-30 mm, 20 mm) end=(-30 mm, -20 mm)\n"
             "  }\n"
             "  extrude body from s distance=10 mm\n"
             "}\n")
    corners2 = [(-30, -20), (30, -20), (30, 0), (-30, 20)]
    w_solid = Solid([(x, y, z) for x, y in corners2 for z in (0, 10)])
    s1, s2, s3, s4 = ("body.side(s.l1)", "body.side(s.l2)", "body.side(s.l3)", "body.side(s.l4)")
    top = DView("top", "s1", orientation("top"), 1, [w_solid], center=(120, 180), std="asme")
    slope = math.hypot(60, 20)
    for face, length in ((s1, 60), (s2, 20), (s3, slope), (s4, 40)):
        top.piece(edge(CAP1, face), "visible", length)
    ea = unit((20, 60, 0))
    aux = DView("aux_a", "s1", aux_frame(top.frame(), ea), 1, [w_solid], center=(300, 180),
                kind="auxiliary", of="top", label="A", std="asme")
    assert close(aux.r, (0.9, -0.3, -1 / math.sqrt(10)), 1e-12)
    assert close(aux.u, (-0.3, 0.1, -3 / math.sqrt(10)), 1e-12)
    across = 20 * math.sqrt(1 - dot(Y, ea) ** 2)  # l2's cap edges, foreshortened
    assert abs(across - 20 / math.sqrt(10)) < 1e-12
    aux.piece(edge(s1, s2), "visible", 10)
    aux.piece(edge(s2, s3), "visible", 10)
    aux.piece(edge(s3, s4), "visible", 10)
    aux.piece(edge(s1, s4), "hidden", 10)
    aux.piece(edge(CAP1, s3), "visible", slope)
    aux.piece(edge(CAP0, s3), "visible", slope)
    aux.piece(edge(CAP1, s2), "visible", across)
    aux.piece(edge(CAP0, s2), "visible", across)
    m = top.view_pt((0, 10))
    w = (dot(ea, top.r), dot(ea, top.u))
    aux.arrow = {"tail_mm": fl(add(m, mul(w, 15))), "tip_mm": fl(add(m, mul(w, 5)))}
    secb = DView("sec_b", "s1", section_frame(top.frame(), (-1, 0)), 1, [box_solid(-30, 30, -5, 20, 0, 10)],
                 center=(120, 100), kind="section", of="top", label="B", std="asme",
                 settings={"hidden_lines": "none"})
    c = cut("sec_b")
    secb.piece(edge(CAP1, c), "visible", 60)
    secb.piece(edge(CAP0, c), "visible", 60)
    secb.piece(edge(s2, c), "visible", 10)
    secb.piece(edge(s4, c), "visible", 10)
    secb.cut_face(c, 600, [secb.poly([(-30, -5, 0), (30, -5, 0), (30, -5, 10), (-30, -5, 10)])])
    secb.cutting = cutting_line(top, [(40, -5), (-40, -5)], whole=True)
    assert secb.cutting["points_mm"] == [[155.0, 175.0], [85.0, 175.0]]
    views = [top, aux, secb]
    check_layout(views, "ansi_b")
    case("dsc_aux", {
        "parts/wedge.pdlprt": wedge,
        "drawings/dsc_aux.pdldrw": drawing("dsc_aux", [
            f"sheet s1 size=ansi_b {ANSI}",
            "view top on=s1 orient=top at=(120 mm, 180 mm)",
            "auxiliary aux_a on=s1 of=top normal_to=body.side(s.l3) at=(300 mm, 180 mm)",
            "section sec_b on=s1 of=top cut=line((40 mm, -5 mm), (-40 mm, -5 mm)) at=(120 mm, 100 mm)"],
            of='part("../parts/wedge.pdlprt")', header=" standard=asme"),
        "reference.py": reference(
            "shape = extrude(Polygon((-30, -20), (30, -20), (30, 0), (-30, 20), align=None), 10)\n"
            "kept = shape & " + half_space(1, -5, True),
            [("top", "shape", top.e, top.u, 1), ("aux_a", "shape", aux.e, aux.u, 1),
             ("sec_b", "kept", secb.e, secb.u, 1)],
            [("sec_b", "kept", (0, -5, 0), Y)])},
        {"codes": [], "fails": False, "views": views_json(views)},
        note="A wedge whose slope l3 rises from (30, 0) to (-30, 20). The auxiliary view looks at "
             "the slope straight on: its eye is the slope's normal (1, 3, 0)/sqrt(10), and its right "
             "and up are the top view's turned a quarter turn about the slope's edge, so the view "
             "lies turned on the sheet. The slope shows true size (63.25 x 10 mm), the end l2 "
             "foreshortened; the edge at (-30, -20) is hidden. In the top view an arrow 10 mm long "
             "points at the slope's middle. Under `standard=asme` the captions are `VIEW A` and "
             "`SECTION B-B`.")

    # dsc_assembly: a section of an assembly; the pin is not cut
    asm = ('pardl 0.2\n\nassembly stack "Two plates and a pin" {\n'
           '  instance p1 = part("../parts/plate.pdlprt")\n'
           '  instance p2 = part("../parts/plate.pdlprt") at=(0 mm, 0 mm, 25 mm)\n'
           '  instance pin = part("../parts/pin.pdlprt")\n\n'
           "  ground p1\n"
           "}\n")
    lower, upper = PLATE, PLATE.moved((0, 0, 25))
    pin = Solid([], [((0, 0, 0), Z, 8), ((0, 0, 45), Z, 8)])
    top = DView("top", "s1", orientation("top"), 1, [lower, upper, pin], center=(120, 200))
    plate_pieces(top, prefix="p2/")
    top.piece("pin/edge(rod.cap_end & rod.side(s.c))", "visible", 16 * math.pi)
    top.center_mark((0, 0, 0), 20)
    seca = DView("sec_a", "s1", section_frame(top.frame(), (-1, 0)), 1,
                 [box_solid(-50, 50, 0, 30, 0, 45), pin], center=(300, 200), kind="section", of="top",
                 label="A", settings={"hidden_lines": "none"})
    for n, (p, z0) in enumerate((("p1/", 0), ("p2/", 25))):  # instances in code point order: p1, p2, pin
        for k, (x0, x1, outer) in enumerate(((-50, -10, L), (10, 50, R)), start=1):
            c = cut("sec_a", k)
            seca.piece(p + edge(CAP0, c), "visible", 40)
            seca.piece(p + edge(CAP1, c), "visible", 40)
            seca.piece(p + edge(outer, c), "visible", 20)
            seca.piece(p + edge(BORE, c), "visible", 20)
            seca.cut_face(p + c, 800, [seca.poly([(x0, 0, z0), (x1, 0, z0), (x1, 0, z0 + 20), (x0, 0, z0 + 20)])],
                          angle=45 + 90 * (n % 2), spacing=3 * (1 + (n // 2) / 2))
        # the far half of each bore circle: between the pin and the cut faces, 2 mm each side;
        # behind the pin hidden, except where the pin's end circle lies on it
        for role in (CAP0, CAP1):
            seca.piece(p + edge(role, BORE), "visible", 2)
            seca.piece(p + edge(role, BORE), "visible", 2)
        seca.piece(p + edge(CAP1 if p == "p1/" else CAP0, BORE), "hidden", 16)
    seca.piece("pin/edge(rod.cap_start & rod.side(s.c))", "visible", 16)
    seca.piece("pin/edge(rod.cap_end & rod.side(s.c))", "visible", 16)
    seca.piece("pin/silhouette(rod.side(s.c))#1", "visible", 45)
    seca.piece("pin/silhouette(rod.side(s.c))#2", "visible", 45)
    seca.center_line((0, 0, 0), (0, 0, 45))
    seca.cutting = cutting_line(top, [(1, 0), (-1, 0)], whole=True)
    r_ = seca.result()
    assert (r_["visible"], r_["hidden"]) == ({"pieces": 28, "length_mm": 618.0}, {"pieces": 2, "length_mm": 32.0})
    check_layout([top, seca], "iso_a3")
    plate_shape = ("Box(100, 60, 20, align=(Align.CENTER, Align.CENTER, Align.MIN)) - "
                   "Cylinder(10, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))")
    case("dsc_assembly", {
        "parts/plate.pdlprt": gd.plate(),
        "parts/pin.pdlprt": rod_part(r=8, length=45),
        "assemblies/stack.pdlasm": asm,
        "drawings/dsc_assembly.pdldrw": drawing("dsc_assembly", [
            f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(120 mm, 200 mm)",
            "section sec_a on=s1 of=top cut=line((60 mm, 0 mm), (-60 mm, 0 mm)) at=(300 mm, 200 mm) "
            "no_section=[pin]"],
            of='assembly("../assemblies/stack.pdlasm")'),
        "reference.py": reference(
            f"p1 = {plate_shape}\n"
            f"p2 = Pos(0, 0, 25) * ({plate_shape})\n"
            "# the pin's seam turned away from the section's viewer: build123d's hidden-line removal\n"
            "# loses the bores' visible arcs beside a seam that faces it\n"
            "pin = Rot(0, 0, 90) * Cylinder(8, 45, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "shape = Compound(children=[p1, p2, pin])\n"
            "# a compound takes its children from any compound they were in: the section gets its own pin\n"
            f"kept = Compound(children=[p1 & {half_space(1, 0, True)}, p2 & {half_space(1, 0, True)}, Pos(0, 0, 0) * pin])",
            [("top", "shape", top.e, top.u, 1), ("sec_a", "kept", seca.e, seca.u, 1)],
            [("sec_a", "kept", (0, 0, 0), Y)])},
        {"codes": [], "fails": False, "views": views_json([top, seca])},
        note="Two plates 5 mm apart and a pin of 16 mm through their bores, cut through the axis "
             "from the top view (right to left: the front view). `no_section=[pin]` keeps the pin "
             "whole: its silhouettes and end circles are drawn in front of the cut, and hide the "
             "far halves of the bore circles at the gap. The plates' cut faces are hatched by "
             "instance: p1 at 45 deg, p2 at 135 deg, both 3 mm apart. In the top view the upper "
             "plate's edges lie on the lower one's.")

    breakout_cases()
    broken_case()
    clevis_case()


def breakout_cases():
    # dsc_breakout: a breakout by a polygon and depth, and one by a circle to a connector
    part = gd.plate(configs="  connector mid origin=(0 mm, 0 mm, 10 mm) z=+Z\n")
    front = plate_front((120, 220))
    front.pieces = [p for p in front.pieces if not p[0].startswith("silhouette")]
    for k in (1, 2):
        front.piece(edge(BORE, cut("window", k)), "visible", 16)
        front.piece(f"silhouette({BORE})#{k}", "hidden", 2)
        front.piece(f"silhouette({BORE})#{k}", "hidden", 2)
        x0, x1 = (-20, -10) if k == 1 else (10, 20)
        front.cut_face(cut("window", k), 160, [front.poly([(x0, 0, 2), (x1, 0, 2), (x1, 0, 18), (x0, 0, 18)])])
    front.breakouts["window"] = 2 * (40 + 16)
    r_ = front.result()
    assert (r_["visible"], r_["hidden"]) == ({"pieces": 6, "length_mm": 272.0}, {"pieces": 4, "length_mm": 8.0})
    top = DView("top", "s1", orientation("top"), 1, [PLATE], parent=front, direction="down")
    plate_pieces(top)
    gv.bore_centers(top)
    top.cut_face(cut("pocket"), 64 * math.pi, [], [(top.at((30, 0, 10)), 8)])
    top.breakouts["pocket"] = 16 * math.pi
    check_layout([front, top], "iso_a3")
    case("dsc_breakout", {
        "parts/plate.pdlprt": part,
        "drawings/dsc_breakout.pdldrw": drawing("dsc_breakout", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 220 mm)",
            "breakout window in=front boundary=polygon([(-20 mm, 2 mm), (20 mm, 2 mm), (20 mm, 18 mm), "
            "(-20 mm, 18 mm)]) depth=30 mm",
            "view top on=s1 projected_from=front direction=down",
            "breakout pocket in=top boundary=circle((30 mm, 0 mm), 8 mm) depth=to(mid)"]),
        "reference.py": reference(
            PLATE_SHAPE + "\n"
            "window = shape - Pos(0, -500, 10) * Box(40, 1000, 16)\n"
            "pocket = shape - Pos(30, 0, 10) * Cylinder(8, 100, align=(Align.CENTER, Align.CENTER, Align.MIN))",
            [], [("front", "window", (0, 0, 0), Y), ("top", "pocket", (0, 0, 10), Z)])},
        {"codes": [], "fails": False, "views": views_json([front, top])},
        note="Two breakouts. In the front view a 40 x 16 mm window 30 mm deep removes the front half "
             "of the plate there: the cut faces on y = 0 either side of the bore (160 mm^2 each) are "
             "hatched, the bore's silhouettes stay hidden only above and below the window, and the "
             "window's walls draw nothing (the boundary is drawn as a freehand line, 112 mm). In the "
             "top view a circle of 8 mm goes down to the connector `mid` at z = 10 mm: a hatched "
             "disc. The views keep their boxes: an extent is taken before breakouts.")


def broken_case():
    # dsc_broken: broken views, horizontal and vertical, a broken section, an unbroken projection
    blk = box_solid(-200, 200, -10, 10, 0, 20)
    front = DView("front", "s1", orientation("front"), 0.5, [blk], center=(140, 230), breaks=[(-100, 100)])
    assert front.box == (85, 225, 195, 235) and front.break_lines() == [135, 145]
    for role in (CAP0, CAP1):
        front.piece(edge(role, B), "visible", 100)
        front.piece(edge(role, B), "visible", 100)
    front.piece(edge(B, L), "visible", 20)
    front.piece(edge(B, R), "visible", 20)
    side = DView("side", "s1", gv.projected(orientation("front"), "left", False), 0.5, [blk],
                 parent=front, direction="left")
    assert side.e == X and side.box == (55, 225, 65, 235)
    plate_pieces(side, w=400, d=20, t=20, bore=0)
    seca = DView("sec_a", "s1", section_frame(front.frame(), (1, 0)), 0.5, [box_solid(-200, 200, -10, 10, 0, 10)],
                 center=(140, 170), kind="section", of="front", label="A", breaks=[(-100, 100)],
                 settings={"hidden_lines": "none"})
    for role in (B, T):
        seca.piece(edge(role, cut("sec_a")), "visible", 100)
        seca.piece(edge(role, cut("sec_a")), "visible", 100)
    seca.piece(edge(L, cut("sec_a")), "visible", 20)
    seca.piece(edge(R, cut("sec_a")), "visible", 20)
    seca.cut_face(cut("sec_a"), 8000,
                  [seca.poly([(-200, -10, 10), (-100, -10, 10), (-100, 10, 10), (-200, 10, 10)]),
                   seca.poly([(100, -10, 10), (200, -10, 10), (200, 10, 10), (100, 10, 10)])])
    seca.cutting = cutting_line(front, [(-250, 10), (250, 10)], whole=True)
    assert seca.cutting["points_mm"] == [[80.0, 230.0], [200.0, 230.0]]
    assert seca.caption()["text"] == "A-A (1:2)"
    assert front.result()["visible"] == {"pieces": 6, "length_mm": 220.0}
    tall = DView("tall", "s1", orientation("normal_to", up=neg(X), eye=neg(Y)), 0.5, [blk],
                 center=(330, 150), breaks=[(-100, 100)], vertical=True)
    assert close(tall.r, Z) and tall.box == (325, 95, 335, 205) and tall.break_lines() == [145, 155]
    for role in (CAP0, CAP1):
        tall.piece(edge(role, B), "visible", 100)
        tall.piece(edge(role, B), "visible", 100)
    tall.piece(edge(B, L), "visible", 20)
    tall.piece(edge(B, R), "visible", 20)
    views = [front, side, seca, tall]
    check_layout(views, "iso_a3")
    case("dsc_broken", {
        "parts/block.pdlprt": block_part(w=400, d=20, t=20),
        "drawings/dsc_broken.pdldrw": drawing("dsc_broken", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(140 mm, 230 mm) scale=1 / 2 breaks=[(-100 mm, 100 mm)]",
            "view side on=s1 projected_from=front direction=left",
            "section sec_a on=s1 of=front cut=line((-250 mm, 10 mm), (250 mm, 10 mm)) at=(140 mm, 170 mm) "
            "breaks=[(-100 mm, 100 mm)]",
            "view tall on=s1 orient=normal_to(body.side(s.r.bottom)) at=(330 mm, 150 mm) up=-X scale=1 / 2 "
            "breaks=[(-100 mm, 100 mm)] break_direction=vertical"],
            of='part("../parts/block.pdlprt")'),
        "reference.py": reference(
            "shape = Box(400, 20, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
            "kept = shape & " + half_space(2, 10, False),
            [], [("sec_a", "kept", (0, 0, 10), Z)])},
        {"codes": [], "fails": False, "views": views_json(views)},
        note="A bar 400 mm long at 1:2 with its middle 200 mm left out: the box is 110 mm wide "
             "(200 - 100 + 10), the two parts 10 mm apart, the break lines at 50 and 60 mm from the "
             "left. The long edges are two pieces each. The view projected from it is placed beside "
             "its box and is not broken; the section of it (1:2, captioned `A-A (1:2)` on the 1:1 "
             "sheet) has its own breaks, and its hatching lies in both parts. The last view is "
             "turned so that the bar runs up the sheet and broken vertically.")


def clevis_case():
    # dsc_hyd: the hydraulic rod clevis cut through its pin bore (#79's closed-form cross-section)
    clevis = open(os.path.join(os.path.dirname(__file__), "..", "..", "spec", "examples",
                               "rod_clevis.pdlprt")).read()
    body = Solid([(x, y, z) for x in (0, 70) for y in (-29, 29) for z in (-20, 20)])
    front = DView("front", "s1", orientation("front"), 1, [body], center=(120, 200))
    sec = DView("sec_a", "s1", section_frame(front.frame(), (0, 1)), 1,
                [Solid([(x, y, z) for x in (50, 70) for y in (-29, 29) for z in (-20, 20)])],
                center=(250, 200), kind="section", of="front", label="A", settings={"hidden_lines": "none"})
    assert close(sec.e, neg(X)) and close(sec.r, neg(Y)) and close(sec.u, Z)
    jaw_a = 1.5  # the chamfer on the bore's outer rims
    area = 16 * 10 - jaw_a ** 2 / 2
    assert area == 158.875
    total = 0.0
    for k, (sy, sz) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)), start=1):
        side_ = "top" if sy > 0 else "bottom"
        outer = f"body.side(side.outline.{side_})"
        wall = f"pin_bore.wall#{2 if sy > 0 else 1}"
        cham = f"bore_edges.face({outer} & {wall})"
        inner = f"slot.side(fork.gap.{side_})"
        cap = CAP1 if sz > 0 else CAP0
        c = cut("sec_a", k)
        sec.piece(edge(cap, c), "visible", 16)
        sec.piece(edge(outer, c), "visible", 8.5)
        sec.piece(edge(cham, c), "visible", jaw_a * math.sqrt(2))
        sec.piece(edge(c, wall), "visible", 14.5)
        sec.piece(edge(c, inner), "visible", 10)
        pts = [(50, 13 * sy, 10 * sz), (50, 13 * sy, 20 * sz), (50, 29 * sy, 20 * sz), (50, 29 * sy, 11.5 * sz),
               (50, 27.5 * sy, 10 * sz)]
        sec.cut_face(c, area, [sec.poly(pts)])
        total += area
        if sz > 0:  # through the bore, the far half of each jaw's bore: three half circles, edge on
            sec.piece(edge(wall, inner), "visible", 20)
            sec.piece(edge(cham, wall), "visible", 20)
            sec.piece(edge(outer, cham), "visible", 23)
    assert total == 635.5
    r_ = sec.result()
    assert r_["visible"]["pieces"] == 26 and abs(r_["visible"]["length_mm"] - (322 + 6 * math.sqrt(2))) < 1e-9
    assert r_["hidden"]["pieces"] == 0
    sec.center_line((50, -29, 0), (50, 29, 0))
    sec.cutting = cutting_line(front, [(50, -30), (50, 30)], whole=True)
    assert sec.cutting == {"points_mm": [[135.0, 175.0], [135.0, 225.0]],
                           "arrows": [{"tail_mm": [125.0, 175.0], "tip_mm": [135.0, 175.0]},
                                      {"tail_mm": [125.0, 225.0], "tip_mm": [135.0, 225.0]}]}
    check_layout([front, sec], "iso_a3")
    case("dsc_hyd", {
        "parts/rod_clevis.pdlprt": clevis,
        "drawings/dsc_hyd.pdldrw": drawing("dsc_hyd", [
            f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "section sec_a on=s1 of=front cut=line((50 mm, -30 mm), (50 mm, 30 mm)) at=(250 mm, 200 mm)"],
            of='part("../parts/rod_clevis.pdlprt")'),
        "reference.py": reference(
            gd_clevis_shape() + "kept = shape & " + half_space(0, 50, True),
            [("sec_a", "kept", sec.e, sec.u, 1, "visible")], [("sec_a", "kept", (50, 0, 0), X)])},
        {"codes": [], "fails": False, "views": views_json([sec])},
        partial=True,
        note="The hydraulic rod clevis (spec/examples/rod_clevis.pdlprt) cut through its pin bore "
             "by a vertical line drawn upward in its front view: the viewer stands at -X and keeps "
             "the jaws beyond x = 50 mm. Each jaw's cut is 16 x 40 mm less the bore (20 mm) and the "
             "1.5 mm chamfer at its outer rim: four faces of 158.875 mm^2, 635.5 mm^2 in all. Through "
             "the bore the far half of its wall shows three half circles edge on per jaw (the rim, "
             "the chamfer's inner edge, the jaw's inner face). Only the section's results are "
             "listed: the front view is its parent.")


def vertical_edges_at(x, y):
    return (f"[e for e in shape.edges() if e.geom_type == GeomType.LINE "
            f"and abs(e.start_point().X - ({x})) < 1e-6 and abs(e.end_point().X - ({x})) < 1e-6 "
            f"and abs(e.start_point().Y - ({y})) < 1e-6 and abs(e.end_point().Y - ({y})) < 1e-6]")


def gd_clevis_shape():
    """The clevis in build123d, as corpus/tools/gen_hydraulic.py models it for hyd_rod_clevis."""
    return ("body = Box(70, 58, 40, align=(Align.MIN, Align.CENTER, Align.CENTER))\n"
            "shape = body - Pos(30, 0, 0) * Box(45, 26, 100, align=(Align.MIN, Align.CENTER, Align.CENTER))\n"
            f"shape = fillet({vertical_edges_at(30, 13)} + {vertical_edges_at(30, -13)}, 4)\n"
            f"shape = fillet({vertical_edges_at(70, 29)} + {vertical_edges_at(70, -29)}, 4)\n"
            "shape = shape - Pos(50, 0, 0) * (Rot(90, 0, 0) * Cylinder(10, 100))\n"
            "shape = shape - Pos(14, 0, 0) * (Rot(0, 90, 0) * Cylinder(11, 28))\n"
            "rim = [e for e in shape.edges() if e.geom_type == GeomType.CIRCLE and abs(e.radius - 10) < 1e-6 "
            "and abs(abs(e.arc_center.Y) - 29) < 1e-6]\n"
            "shape = chamfer(rim, 1.5)\n")


def errors():
    def err(name, codes, note, body, files=None, of='part("../parts/plate.pdlprt")', header="", fails=True):
        files = dict(files or {})
        files.setdefault("parts/plate.pdlprt", gd.plate())
        files[f"drawings/{name}.pdldrw"] = drawing(name, [f"sheet s1 size=a3 {ISO}"] + body, of=of,
                                                   header=header)
        case(name, files, {"codes": codes, "fails": fails}, note=note)

    front = "view front on=s1 orient=front at=(120 mm, 200 mm)"
    top = "view top on=s1 orient=top at=(120 mm, 180 mm)"
    sec = "section sec_a on=s1 of=front cut=line((-60 mm, 10 mm), (60 mm, 10 mm)) at=(300 mm, 200 mm)"
    asm = ('pardl 0.2\n\nassembly pair "Two plates" {\n'
           '  instance lower = part("../parts/plate.pdlprt")\n'
           '  instance upper = part("../parts/plate.pdlprt") at=(0 mm, 0 mm, 20 mm)\n\n'
           "  ground lower\n}\n")
    on_asm = dict(files={"assemblies/pair.pdlasm": asm}, of='assembly("../assemblies/pair.pdlasm")')

    err("dsc_err_plane_eye", ["E9014"], "A cut by the plane XY in a view from above: the plane is "
        "not seen edge on.", [top, "section sec_a on=s1 of=top cut=plane.XY at=(300 mm, 180 mm)"])
    err("dsc_err_steps_angle", ["E9014"], "Steps whose second segment is not perpendicular to the "
        "first.", [front, "section sec_a on=s1 of=front cut=steps([(-60 mm, 5 mm), (0 mm, 5 mm), "
                   "(10 mm, 15 mm)]) at=(300 mm, 200 mm)"])
    err("dsc_err_steps_back", ["E9014"], "Steps whose third segment runs back against the first.",
        [front, "section sec_a on=s1 of=front cut=steps([(-60 mm, 5 mm), (0 mm, 5 mm), (0 mm, 15 mm), "
         "(-60 mm, 15 mm)]) at=(300 mm, 200 mm)"])
    err("dsc_err_aligned_straight", ["E9014"], "An aligned cut whose two segments lie on one line.",
        [front, "section sec_a on=s1 of=front cut=aligned([(-60 mm, 10 mm), (0 mm, 10 mm), (60 mm, 10 mm)]) "
         "at=(300 mm, 200 mm)"])
    err("dsc_err_points", ["E9014"], "A cut line from a point to itself.",
        [front, "section sec_a on=s1 of=front cut=line((0 mm, 10 mm), (0 mm, 10 mm)) at=(300 mm, 200 mm)"])
    err("dsc_err_aux_eye", ["E9014"], "An auxiliary view of the top face from above: its eye is the "
        "parent's.", [top, "auxiliary aux_a on=s1 of=top normal_to=body.cap_end at=(300 mm, 180 mm)"])
    err("dsc_err_depth_plane", ["E9014"], "A breakout down to the plate's left face, which is not "
        "parallel to the front view.",
        [front, "breakout window in=front boundary=circle((0 mm, 10 mm), 5 mm) depth=to(body.side(s.r.left))"])
    err("dsc_err_label_twice", ["E9015"], "Two sections labelled A.",
        [front, sec.replace("at=(300 mm, 200 mm)", 'at=(300 mm, 200 mm) label="A"'),
         'section sec_b on=s1 of=front cut=line((-60 mm, 15 mm), (60 mm, 15 mm)) at=(300 mm, 100 mm) '
         'label="A"'])
    err("dsc_err_label_letter", ["E9001"], "`O` is not a label: I, O and Q are left out.",
        [front, sec.replace("at=(300 mm, 200 mm)", 'at=(300 mm, 200 mm) label="O"')])
    err("dsc_warn_miss", ["W9016"], "A cut 10 mm above the plate cuts no material; the section shows "
        "the whole plate from above.",
        [front, "section sec_a on=s1 of=front cut=line((-60 mm, 30 mm), (60 mm, 30 mm)) at=(300 mm, 200 mm)"],
        fails=False)
    err("dsc_warn_breakout_miss", ["W9016"], "A breakout beside the plate removes nothing.",
        [front, "breakout window in=front boundary=circle((80 mm, 10 mm), 5 mm) depth=30 mm"], fails=False)
    err("dsc_err_no_section_part", ["E9001"], "`no_section=` belongs to drawings of assemblies.",
        [front, sec + " no_section=[body]"])
    err("dsc_err_no_section_unknown", ["E6001"], "`no_section=` names no instance of the assembly.",
        [front, sec + " no_section=[middle]"], **on_asm)
    err("dsc_err_exclude", ["E9001"], "A section takes its parent's instances; it has no `exclude=`.",
        [front, sec.replace("at=(300 mm, 200 mm)", "at=(300 mm, 200 mm) exclude=[upper]")], **on_asm)
    err("dsc_err_detail_parent", ["E9001"], "A detail cannot be the parent of a section.",
        [front, "detail det_a on=s1 of=front center=(0 mm, 10 mm) radius=10 mm at=(300 mm, 200 mm)",
         "section sec_b on=s1 of=det_a cut=line((-60 mm, 10 mm), (60 mm, 10 mm)) at=(300 mm, 80 mm)"])
    err("dsc_err_detail_breaks", ["E9001"], "A broken view cannot have a detail.",
        [front.replace("at=(120 mm, 200 mm)", "at=(120 mm, 200 mm) breaks=[(-20 mm, 20 mm)]"),
         "detail det_a on=s1 of=front center=(30 mm, 10 mm) radius=10 mm at=(300 mm, 200 mm)"])
    err("dsc_err_detail_boundary", ["E9001"], "A detail needs `radius=` or `size=`.",
        [front, "detail det_a on=s1 of=front center=(30 mm, 10 mm) at=(300 mm, 200 mm)"])
    err("dsc_err_flag", ["E9001"], "`flip` is a section's only flag.", [front, sec + " flop"])
    err("dsc_err_of_unknown", ["E2102"], "`of=` names no view.", [front, sec.replace("of=front", "of=back")])
    err("dsc_err_of_later", ["E2103"], "A section's parent must be declared before it.", [sec, front])
    err("dsc_err_other_sheet", ["E9012"], "A section on another sheet than its parent.",
        ["sheet s2 size=a3", front, sec.replace("on=s1", "on=s2")])
    err("dsc_err_breaks_overlap", ["E9001"], "Two breaks that overlap.",
        [front.replace("at=(120 mm, 200 mm)", "at=(120 mm, 200 mm) breaks=[(-40 mm, 0 mm), (-10 mm, 20 mm)]")])
    err("dsc_err_breaks_outside", ["E9001"], "A break beyond the plate's extent (x up to 50 mm).",
        [front.replace("at=(120 mm, 200 mm)", "at=(120 mm, 200 mm) breaks=[(40 mm, 80 mm)]")])
    err("dsc_err_hidden", ["E2501"], "An unknown value of `hidden=` on a section.",
        [front, sec + " hidden=dotted"])
    err("dsc_err_polygon", ["E9001"], "A breakout polygon that crosses itself.",
        [front, "breakout window in=front boundary=polygon([(-20 mm, 2 mm), (20 mm, 18 mm), (20 mm, 2 mm), "
         "(-20 mm, 18 mm)]) depth=30 mm"])
    err("dsc_err_shape_call", ["E9001"], "A shape call for the wrong argument: a section's cut is "
        "not a circle.",
        [front, sec.replace("cut=line((-60 mm, 10 mm), (60 mm, 10 mm))", "cut=circle((0 mm, 10 mm), 5 mm)")])
    err("dsc_err_breakout_in_section", ["E9001"], "A breakout belongs to a base, projected or "
        "auxiliary view, not a section.",
        [front, sec, "breakout window in=sec_a boundary=circle((0 mm, 0 mm), 5 mm) depth=5 mm"])
    err("dsc_err_frame", ["E9011"], "The section's box (top at 185 mm) clears the front view's "
        "(bottom at 190 mm), but its caption's frame, 10 mm higher, does not.",
        [front, "section sec_a on=s1 of=front cut=line((-60 mm, 10 mm), (60 mm, 10 mm)) at=(120 mm, 155 mm)"])
    err("dsc_err_name", ["E2101"], "A section named like a view.",
        [front, sec.replace("section sec_a", "section front")])


def main():
    for d in os.listdir(ROOT):
        if d.startswith("dsc_"):
            shutil.rmtree(os.path.join(ROOT, d))
    valid()
    errors()


if __name__ == "__main__":
    main()
