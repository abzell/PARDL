#!/usr/bin/env python3
"""Dimensions and annotations of drawings (spec/drawing.md § Dimensions and annotations; #80).

Writes the `ddm_*` cases: linear, diameter, radius, angle, ordinate and chamfer dimensions, the
formatting rules of ISO 129-1 and ASME Y14.5 (units, decimals, decimal signs, tolerances, dual
units, basic and reference dimensions), PMI shown in views, notes, leaders, hole callouts and a weld
symbol, and the orphan and measuring errors. The expected results are worked out here from the
rules of the chapter: each reference's element (a point or a line of the view plane, with the
extent its visible pieces give, entered by hand for these simple solids), the value in closed form,
the text, and every line, arrow, text anchor and text box on the sheet. Values are asserted against
independent closed forms, and every rounded number is asserted to lie away from a rounding half.

Usage: python3 corpus/tools/gen_drawing_dims.py
"""
import math
import os
import shutil
import sys
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import ROOT  # noqa: E402
import gen_drawings as gd  # noqa: E402
import gen_drawing_views as gv  # noqa: E402
import gen_drawing_sections as gs  # noqa: E402
from gen_drawing_views import X, Y, Z, View, box_solid, cross, dot, orientation, projected, unit  # noqa: E402

ISO = gd.ISO
ANSI = gd.ANSI
EPS = 1e-6
H = 3.5  # lettering height
ADV = 0.6  # nominal advance per character, in heights
SQ = math.sqrt(0.5)
COUNT = {"iso": "×", "asme": "X"}


def fl(v):
    return [float(c) for c in v]


def add2(a, b):
    return (a[0] + b[0], a[1] + b[1])


def sub2(a, b):
    return (a[0] - b[0], a[1] - b[1])


def mul2(a, k):
    return (a[0] * k, a[1] * k)


def dot2(a, b):
    return a[0] * b[0] + a[1] * b[1]


def norm2(a):
    return math.hypot(a[0], a[1])


def close2(a, b, tol=1e-12):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def unit2(a):
    n = norm2(a)
    assert n > 1e-12
    return (a[0] / n, a[1] / n)


def perp(m):
    """`m` turned a quarter counterclockwise."""
    return (-m[1], m[0])


def ang(v):
    return math.degrees(math.atan2(v[1], v[0]))


# --- numbers (spec/drawing.md § Lettering and numbers) --------------------------------------------

class Fmt:
    def __init__(self, std="iso", units="mm", dual="none", decimals=None, decimal=None):
        self.std, self.units, self.dual = std, units, dual
        self.decimals = decimals if decimals is not None else (2 if units == "mm" else 3)
        self.sign = decimal or ("comma" if std == "iso" else "point")

    def with_decimals(self, d):
        return Fmt(self.std, self.units, self.dual, d, self.sign)

    def raw(self, x, places, keep_zeros, leading_zero):
        q = Decimal(repr(round(x, 9)))
        scaled = abs(q) * (Decimal(10) ** places)
        frac = scaled - int(scaled)
        assert abs(frac - Decimal("0.5")) > Decimal("1e-6"), ("a rounding half", x, places)
        r = q.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        if r == 0:
            r = abs(r)
        s = f"{r:f}"
        if "." in s and not keep_zeros:
            s = s.rstrip("0").rstrip(".")
        if not leading_zero:
            if s.startswith("0."):
                s = s[1:]
            elif s.startswith("-0."):
                s = "-" + s[2:]
        return s.replace(".", "," if self.sign == "comma" else ".")

    def length(self, mm, unit=None, places=None):
        unit = unit or self.units
        x = mm if unit == "mm" else mm / 25.4
        places = self.decimals if places is None else places
        inch_asme = unit == "inch" and self.std == "asme"
        return self.raw(x, places, keep_zeros=inch_asme, leading_zero=not inch_asme)

    def angle(self, deg, places=None):
        places = self.decimals if places is None else places
        return self.raw(deg, places, keep_zeros=False, leading_zero=True) + "°"

    def secondary(self, mm):
        places = 2 if self.dual == "mm" else 3
        return self.length(mm, unit=self.dual, places=places)


_iso = Fmt()
assert [_iso.length(v) for v in (12, 12.5, 0.5, 12.004, -0.001)] == ["12", "12,5", "0,5", "12", "0"]
_asme_in = Fmt("asme", "inch")
assert [_asme_in.length(v) for v in (12.7, 31.75, -6.35)] == [".500", "1.250", "-.250"]
assert Fmt("asme").length(0.5) == "0.5"


def decimals_of(s):
    for sep in (",", "."):
        if sep in s:
            return len(s.split(sep)[1])
    return 0


def pair(f, upper, lower, unit_len):
    """Two stacked numbers (deviations or limits), upper first (spec/drawing.md § Tolerances)."""
    inch_asme = f.units == "inch" and f.std == "asme"

    def one(v, sign):
        if abs(v) < 1e-12 and not inch_asme:
            return "0"
        s = unit_len(abs(v)) if sign else unit_len(v)
        return s

    if inch_asme:
        u = unit_len(abs(upper))
        lo = unit_len(abs(lower))
        if abs(upper) < 1e-12:
            u_sign = "+" if lower < 0 else "-"
        else:
            u_sign = "+" if upper > 0 else "-"
        if abs(lower) < 1e-12:
            l_sign = "-" if upper > 0 else "+"
        else:
            l_sign = "+" if lower > 0 else "-"
        return u_sign + u, l_sign + lo
    # metric: the same number of places, the more of the two, except a zero
    a, b = unit_len(abs(upper)), unit_len(abs(lower))
    places = max(decimals_of(a) if abs(upper) > 1e-12 else 0, decimals_of(b) if abs(lower) > 1e-12 else 0)

    def padded(v):
        if abs(v) < 1e-12:
            return "0"
        s = unit_len(abs(v))
        d = decimals_of(s)
        sep = "," if f.sign == "comma" else "."
        if d < places:
            s = s + (sep if d == 0 else "") + "0" * (places - d)
        return ("+" if v > 0 else "-") + s
    return padded(upper), padded(lower)


def limits_pair(f, hi, lo):
    """Limits: the numbers themselves, padded alike."""
    a, b = f.length(hi), f.length(lo)
    if f.units == "inch" and f.std == "asme":
        return a, b
    places = max(decimals_of(a), decimals_of(b))
    sep = "," if f.sign == "comma" else "."

    def pad(s):
        d = decimals_of(s)
        return s + (sep if d == 0 and places else "") + "0" * (places - d)
    return pad(a), pad(b)


# --- text boxes ------------------------------------------------------------------------------------

def text_box(text, anchor, rot, align, h=H):
    w = ADV * h * len(text)
    x0 = {"left": 0.0, "center": -w / 2, "right": -w}[align]
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    pts = [(x0, 0.0), (x0 + w, 0.0), (x0 + w, h), (x0, h)]
    xs = [anchor[0] + c * x - s * y for x, y in pts]
    ys = [anchor[1] + s * x + c * y for x, y in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def text(t, anchor, rot=0.0, align="left", h=H):
    rot = 0.0 if abs(rot) < 1e-12 else rot
    return {"text": t, "anchor_mm": fl(anchor), "rotation_deg": float(rot), "align": align,
            "box_mm": fl(text_box(t, anchor, rot, align, h))}


def lines_of(t, anchor, align, h=H):
    """A text of several lines, each next 1.6 h below."""
    return [text(line, (anchor[0], anchor[1] - 1.6 * h * i), 0.0, align, h)
            for i, line in enumerate(t.split("\n"))]


# --- elements (spec/drawing.md § Elements) ---------------------------------------------------------

class El:
    """A point, or a line through `p` along `d` whose extent runs from `a` to `b` (plane coords)."""

    def __init__(self, kind, sources, p=None, a=None, b=None, d=None):
        self.kind, self.sources = kind, sorted(sources)
        if kind == "point":
            self.p = p
            self.a = self.b = p
        else:
            self.a, self.b = a, b
            self.d = unit2(d if d is not None else sub2(b, a))
            self.p = a

    def middle(self):
        return mul2(add2(self.a, self.b), 0.5)


def point(p, sources):
    return El("point", sources, p=p)


def line(a, b, sources, d=None):
    return El("line", sources, a=a, b=b, d=d)


class V:
    """A view's map from its plane to the sheet: centre, extent middle and scale."""

    def __init__(self, view):
        self.v = view
        self.c, self.mid, self.s = view.center, view.mid, view.scale
        self.box = view.box
        self.name = view.name
        self.sheet = view.sheet

    def at(self, p):
        return (self.c[0] + self.s * (p[0] - self.mid[0]), self.c[1] + self.s * (p[1] - self.mid[1]))

    def plane(self, q):
        return (dot(q, self.v.r), dot(q, self.v.u))

    def box_center(self):
        return ((self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2)

    def corners(self):
        l, b, r, t = self.box
        return [(l, b), (r, b), (r, t), (l, t)]


def oriented(m):
    if m[0] > 1e-12 or (abs(m[0]) <= 1e-12 and m[1] > 0):
        return m
    return (-m[0], -m[1])


def ann(kind, view, **kw):
    out = {"kind": kind, "view": view.name if view else None,
           "sheet": kw.pop("sheet", view.sheet if view else None),
           "sources": kw.pop("sources", []), "value": None, "text": None, "upper": None,
           "lower": None, "text_line": None, "basic": False, "reference": False, "lines_mm": [], "arcs": [],
           "arrows_mm": [], "texts": []}
    out.update(kw)
    return out


def tolerance_text(f, main, tol):
    """The text, upper, lower and text line of a dimension with its tolerance."""
    if tol is None or tol[0] == "general":
        return main, None, None, main
    kind = tol[0]
    if kind == "pm":
        t = main + " ±" + f.length(tol[1])
        return t, None, None, t
    if kind == "class":
        t = main + " " + tol[1]
        return t, None, None, t
    if kind == "dev":
        up, lo = pair(f, tol[1], tol[2], f.length)
        return main, up, lo, f"{main} {up}/{lo}"
    if kind == "limits":  # (min, max): the prefix, then max above min
        prefix = tol[3]
        hi, lo = limits_pair(f, tol[2], tol[1])
        return prefix, hi, lo, f"{prefix}{hi}/{lo}"
    raise ValueError(kind)


class Dims:
    def __init__(self, f, w_std=None):
        self.f = f
        self.std = f.std
        self.g, self.x = (0.0, 2.0) if self.std == "iso" else (1.5, 3.0)

    # -- linear ---------------------------------------------------------------------------------

    def measuring(self, a, b, direction):
        if direction == "horizontal":
            m = (1.0, 0.0)
        elif direction == "vertical":
            m = (0.0, 1.0)
        elif a.kind == "line" and b.kind == "line":
            assert abs(a.d[0] * b.d[1] - a.d[1] * b.d[0]) < 1e-12, "lines not parallel"
            m = oriented(perp(a.d))
        elif a.kind == "line":
            m = oriented(perp(a.d))
        elif b.kind == "line":
            m = oriented(perp(b.d))
        else:
            m = oriented(unit2(sub2(b.p, a.p)))
        for e in (a, b):
            if e.kind == "line":
                assert abs(dot2(e.d, m)) < 1e-12, "a line not perpendicular to m"
        return m

    def side(self, view, els, n):
        mean = (0.0, 0.0)
        for e in els:
            mean = add2(mean, view.at(e.middle()))
        mean = mul2(mean, 1 / len(els))
        return 1 if dot2(sub2(mean, view.box_center()), n) >= -EPS else -1

    def placement(self, view, els, m, offset, at):
        n = perp(m)
        if at is not None:
            h = dot2(at, n)
            side = 0
        else:
            side = self.side(view, els, n)
            vals = [dot2(c, n) for c in view.corners()]
            h = max(vals) + offset if side > 0 else min(vals) - offset
        return n, h, side

    def attach(self, view, e, n, h):
        """The point of the element's extent nearest the line p . n = h, on the sheet."""
        pa, pb = view.at(e.a), view.at(e.b)
        da, db = abs(dot2(pa, n) - h), abs(dot2(pb, n) - h)
        return pa if da <= db + 1e-12 else pb

    def extension(self, p, n, h):
        t = h - dot2(p, n)
        if abs(t) < 1e-9:
            return None, mul2(n, 0.0)
        dirn = mul2(n, 1.0 if t > 0 else -1.0)
        foot = add2(p, mul2(n, t))
        return [fl(add2(p, mul2(dirn, self.g))), fl(add2(foot, mul2(dirn, self.x)))], foot

    def dim_text(self, main, tol, txt=None, basic=False, reference=False, value_main=None):
        t, up, lo, line_ = tolerance_text(self.f, main, tol)
        if self.f.dual != "none" and value_main is not None:
            sec = " [" + self.f.secondary(value_main) + "]"
            t += sec
            line_ += sec
        if reference:
            t, line_ = f"({t})", f"({line_})"
        if txt is not None:
            t = txt.replace("{value}", t)
            line_ = txt.replace("{value}", line_)
        return t, up, lo, line_

    def text_along(self, mid, m, at_foot=None):
        anchor_mid = at_foot or mid
        if self.std == "iso":
            mp = m if -90 < ang(m) <= 90 + 1e-9 else mul2(m, -1)
            npr = perp(mp)
            return add2(anchor_mid, mul2(npr, 1.5)), ang(mp)
        return add2(anchor_mid, (0.0, -H / 2)), 0.0

    def linear(self, view, a, b, direction="aligned", offset=10.0, at=None, tol=None, txt=None,
               basic=False, reference=False, prefix="", value=None, sources=None, kind="linear"):
        m = self.measuring(a, b, direction)
        v = abs(dot2(sub2(b.p, a.p), m))
        if value is not None:
            assert abs(v - value) < 1e-9, (v, value)
        n, h, _ = self.placement(view, [a, b], m, offset, at)
        lines, feet = [], []
        for e in (a, b):
            p = self.attach(view, e, n, h)
            ext, foot = self.extension(p, n, h)
            if ext is None:
                foot = p
            feet.append(foot)
            if ext:
                lines.append(ext)
        mid = mul2(add2(feet[0], feet[1]), 0.5)
        at_foot = None
        if at is not None:
            at_foot = add2(feet[0], mul2(m, dot2(sub2(at, feet[0]), m)))
        main = prefix + self.f.length(v)
        t, up, lo, tl = self.dim_text(main, tol, txt, basic, reference, v)
        anchor, rot = self.text_along(mid, m, at_foot)
        align = "center"
        return ann(kind, view, sources=sources or [a.sources, b.sources], value=float(v), text=t,
                   upper=up, lower=lo, text_line=tl, basic=basic, reference=reference,
                   lines_mm=[[fl(feet[0]), fl(feet[1])]] + lines,
                   arrows_mm=[fl(feet[0]), fl(feet[1])],
                   texts=[text(tl, anchor, rot, align)])

    def side_key(self, view, a, b, direction):
        m = self.measuring(a, b, direction)
        n = perp(m)
        return m, self.side(view, [a, b], n)

    # -- round features --------------------------------------------------------------------------

    def round_end_on(self, view, kind, c, r, w, count=1, tol=None, txt=None, sources=(), at=None,
                     basic=False, reference=False):
        C = view.at(c)
        rho = view.s * r
        if at is not None:
            w = unit2(sub2(at, C))
        outer = add2(C, mul2(w, rho + 10.0)) if at is None else at
        cnt = f"{count}{COUNT[self.std]} " if count > 1 else ""
        if tol is not None and tol[0] == "limits":
            tol = tol[:3] + (cnt + ("⌀" if kind == "diameter" else "R"),)
        if kind == "diameter":
            main = cnt + "⌀" + self.f.length(2 * r)
            lines = [[fl(sub2(C, mul2(w, rho))), fl(outer)]]
            arrows = [fl(sub2(C, mul2(w, rho))), fl(add2(C, mul2(w, rho)))]
            value = 2 * r
        else:
            main = "R" + self.f.length(r)
            lines = [[fl(C), fl(outer)]]
            arrows = [fl(add2(C, mul2(w, rho)))]
            value = r
        t, up, lo, tl = self.dim_text(main, tol, txt, basic, reference, value)
        align = "left" if w[0] >= -1e-12 else "right"
        return ann(kind, view, sources=list(sources), value=float(value), text=t, upper=up,
                   lower=lo, text_line=tl, basic=basic, reference=reference, lines_mm=lines, arrows_mm=arrows,
                   texts=[text(tl, outer, 0.0, align)])

    # -- angles ---------------------------------------------------------------------------------

    def angle(self, view, a, b, offset=10.0, value=None, tol=None):
        # the intersection of the two lines
        d1, d2 = a.d, b.d
        det = d1[0] * (-d2[1]) - d1[1] * (-d2[0])
        assert abs(det) > 1e-9
        rhs = sub2(b.p, a.p)
        t = (rhs[0] * (-d2[1]) - rhs[1] * (-d2[0])) / det
        X_ = add2(a.p, mul2(d1, t))
        ma, mb = a.middle(), b.middle()
        da, db = unit2(sub2(ma, X_)), unit2(sub2(mb, X_))
        v = math.degrees(math.acos(max(-1.0, min(1.0, dot2(da, db)))))
        if value is not None:
            assert abs(v - value) < 1e-9, (v, value)
        Xs = view.at(X_)
        R_ = view.s * max(norm2(sub2(ma, X_)), norm2(sub2(mb, X_))) + offset
        a0 = ang(da) % 360
        cross_ = da[0] * db[1] - da[1] * db[0]
        sweep = v if cross_ > 0 else -v
        a1 = a0 + sweep
        mid = math.radians(a0 + sweep / 2)
        anchor = add2(Xs, mul2((math.cos(mid), math.sin(mid)), R_ + 1.5))
        ends = [add2(Xs, mul2((math.cos(math.radians(q)), math.sin(math.radians(q))), R_))
                for q in (a0, a1)]
        main = self.f.angle(v)
        t, up, lo, tl = tolerance_angle(self.f, main, tol)
        lo_deg = min(a0, a1) % 360
        return ann("angle", view, sources=[a.sources, b.sources], value=float(v), text=t,
                   upper=up, lower=lo, text_line=tl,
                   arcs=[{"center_mm": fl(Xs), "radius_mm": float(R_), "from_deg": float(lo_deg),
                          "to_deg": float((lo_deg + v) % 360)}],
                   arrows_mm=[fl(e) for e in ends], texts=[text(tl, anchor, 0.0, "center")])

    # -- ordinate --------------------------------------------------------------------------------

    def ordinate(self, view, origin, items, direction="horizontal", offset=10.0, values=None):
        m = (1.0, 0.0) if direction == "horizontal" else (0.0, 1.0)
        els = [origin] + items
        for e in els:
            if e.kind == "line":
                assert abs(dot2(e.d, m)) < 1e-12
        n, h, _ = self.placement(view, els, m, offset, None)
        vals, lines, texts = [], [], []
        for e in els:
            vals.append(dot2(sub2(e.p, origin.p), m))
            p = self.attach(view, e, n, h)
            ext, foot = self.extension(p, n, h)
            run = unit2(sub2(foot, p))
            lines.append([fl(add2(p, mul2(run, self.g))), fl(foot)])
            anchor = add2(foot, mul2(run, self.x))
            nn = n if -90 < ang(n) <= 90 + 1e-9 else mul2(n, -1)
            align = "left" if dot2(run, nn) > 0 else "right"
            texts.append(text(self.f.length(vals[-1]), anchor, ang(nn), align))
        if values is not None:
            assert all(abs(p - q) < 1e-9 for p, q in zip(vals, values)), vals
        return ann("ordinate", view, sources=[e.sources for e in els], value=[float(v) for v in vals],
                   lines_mm=lines, texts=texts)

    # -- leaders ---------------------------------------------------------------------------------

    def leader(self, view, kind, tip_plane, w, label, sources=(), at=None, **kw):
        tip = view.at(tip_plane)
        end = add2(tip, mul2(w, 10.0)) if at is None else at
        align = "left" if (sub2(end, tip)[0] if at is not None else w[0]) >= -1e-12 else "right"
        return ann(kind, view, sources=list(sources), lines_mm=[[fl(tip), fl(end)]],
                   arrows_mm=[fl(tip)], texts=lines_of(label, end, align), **kw)


def tolerance_angle(f, main, tol):
    if tol is None:
        return main, None, None, main
    if tol[0] == "pm":
        t = main + " ±" + f.angle(tol[1])
        return t, None, None, t
    raise ValueError(tol)


# --- collisions (spec/drawing.md § Collisions) ----------------------------------------------------

def boxes_of(a):
    if "items" in a:
        out = []
        for it in a["items"].values():
            out += boxes_of(it)
        return out
    return [t["box_mm"] for t in a["texts"]]


def check_clear(anns, tname="iso_a3"):
    fl_, fb, fr, ft = gd.frame(gd.STD[tname])
    rects = gv.keepouts(tname)
    seen = []
    for name, a in anns.items():
        for b in boxes_of(a):
            assert b[0] >= fl_ and b[1] >= fb and b[2] <= fr and b[3] <= ft, (name, b)
            for r in rects:
                assert min(b[2], r[2]) - max(b[0], r[0]) <= EPS or min(b[3], r[3]) - max(b[1], r[1]) <= EPS, (name, r)
            for other, ob in seen:
                assert min(b[2], ob[2]) - max(b[0], ob[0]) <= EPS or \
                    min(b[3], ob[3]) - max(b[1], ob[1]) <= EPS, (name, other, b, ob)
        seen += [(name, b) for b in boxes_of(a)]


# --- models ----------------------------------------------------------------------------------------

CAP0, CAP1 = "body.cap_start", "body.cap_end"
B, R, T, L = gv.B, gv.R, gv.T, gv.L
CH = "ch.face(body.cap_end & body.side(s.r.right))"
RND = "blend.face(body.side(s.r.left) & body.side(s.r.top))"
BORE = "bore.wall"
P1, P2 = "bolts.p1.wall", "bolts.p2.wall"
edge = gv.edge


def bracket(configs="", pmi=""):
    """100 x 60 x 20 with a bore (d 20 at (0, 10)), two bolt holes (d 8 at (+-35, -15)), a 5 mm
    chamfer along the top right edge and an 8 mm round on the back left vertical edge."""
    return ('pardl 0.2\n\npart bracket "Bracket" {\n'
            '  material "S355" density=7.85 g/cm^3\n'
            '  meta number="BR-7" revision="A"\n\n'
            "  param w = 100 mm\n"
            "  param d = 60 mm\n"
            "  param t = 20 mm\n\n"
            "  sketch s on plane.XY {\n"
            "    rect r center=(0 mm, 0 mm) w=w h=d\n"
            "  }\n"
            "  extrude body from s.r distance=t\n"
            "  hole bore on=body.cap_end at=(0 mm, 10 mm) d=20 mm end=through_all\n"
            "  hole bolts on=body.cap_end at=[(-35 mm, -15 mm), (35 mm, -15 mm)] d=8 mm end=through_all\n"
            "  chamfer ch edges=[edge(body.cap_end & body.side(s.r.right))] d=5 mm\n"
            "  fillet blend edges=[edge(body.side(s.r.left) & body.side(s.r.top))] r=8 mm\n"
            f"{pmi}{configs}"
            "}\n")


def bracket_views(sheet="s1", std="iso", gap=40, at=(120, 200)):
    third = std == "asme"
    solids = [box_solid(-50, 50, -30, 30, 0, 20)]
    front = View("front", sheet, orientation("front"), 1, solids, center=at)
    top = View("top", sheet, projected(orientation("front"), "up" if third else "down", third), 1,
               solids, parent=front, direction="up" if third else "down", gap=gap)
    assert top.e == Z
    return V(front), V(top)


def bracket_elements(front, top):
    """The elements of the bracket's references in its front and top views (spec/drawing.md
    § Elements): planar faces edge on as lines with the extent of their visible pieces, holes and the
    round by their axes."""
    fe = {
        CAP0: line((-50, 0), (50, 0), [edge(CAP0, B)]),
        CAP1: line((-50, 20), (45, 20), [edge(CAP1, B)]),
        L: line((-50, 0), (-50, 20), [edge(B, L)]),
        R: line((50, 0), (50, 15), [edge(B, R)]),
        CH: line((45, 20), (50, 15), [edge(B, CH)]),
    }
    te = {
        L: line((-50, -30), (-50, 22), [edge(CAP1, L)]),
        B: line((-50, -30), (50, -30), [edge(CAP1, B), edge(B, CH)]),
        T: line((-42, 30), (50, 30), [edge(CAP1, T), edge(T, CH)]),
        BORE: point((0, 10), [edge(CAP1, BORE)]),
        P1: point((-35, -15), [edge(CAP1, P1)]),
        P2: point((35, -15), [edge(CAP1, P2)]),
    }
    return fe, te


def drawing(name, body, header="", of='part("../parts/bracket.pdlprt")'):
    return gd.drawing(name, body, header=header, of=of)


def case(name, files, expected, note):
    if "annotations" in expected:
        check_clear(expected["annotations"], expected.pop("_template", "iso_a3"))
    gd.case(name, files, expected, note=note)


def stacked(dims, view, specs):
    """Offsets of the auto-placed linear dimensions of one view: grouped by measuring direction
    and side, ordered by value then statement order, the k-th at 10 + 7 k mm."""
    groups = {}
    for i, (name, a, b, direction, value) in enumerate(specs):
        m, side = dims.side_key(view, a, b, direction)
        groups.setdefault((m, side), []).append((value, i, name))
    out = {}
    for g in groups.values():
        for k, (_, _, name) in enumerate(sorted(g)):
            out[name] = 10.0 + 7.0 * k
    return out


# --- cases -----------------------------------------------------------------------------------------

def valid():
    # ddm_bracket: every kind of dimension, ISO, decimals 2, comma
    front, top = bracket_views()
    fe, te = bracket_elements(front, top)
    D = Dims(Fmt())
    off_f = stacked(D, front, [("height", fe[CAP0], fe[CAP1], "aligned", 20),
                               ("width", fe[L], fe[R], "aligned", 100)])
    off_t = stacked(D, top, [("pos", te[L], te[BORE], "horizontal", 50),
                             ("depth", te[B], te[T], "vertical", 60),
                             ("bore_y", te[BORE], te[T], "vertical", 20)])
    # depth and bore_y share the right side: bore_y (20) first, depth (60) 7 mm further out
    assert off_t == {"pos": 10.0, "depth": 17.0, "bore_y": 10.0}
    anns = {
        "height": D.linear(front, fe[CAP0], fe[CAP1], value=20, offset=off_f["height"]),
        "width": D.linear(front, fe[L], fe[R], value=100, offset=off_f["width"]),
        "pos": D.linear(top, te[L], te[BORE], "horizontal", value=50, offset=off_t["pos"]),
        "depth": D.linear(top, te[B], te[T], "vertical", value=60, offset=off_t["depth"]),
        "bore_y": D.linear(top, te[BORE], te[T], "vertical", value=20, offset=off_t["bore_y"]),
        "bore_d": D.round_end_on(top, "diameter", (0, 10), 10, (SQ, SQ), tol=("pm", 0.05),
                                 sources=[[edge(CAP1, BORE)]]),
        "bolt_d": D.round_end_on(top, "diameter", (-35, -15), 4, (SQ, SQ), count=2,
                                 sources=[[edge(CAP1, P1), edge(CAP1, P2)]]),
        "corner": D.round_end_on(top, "radius", (-42, 22), 8, (-SQ, SQ),
                                 sources=[[edge(CAP1, RND)]]),
        "xs": D.ordinate(top, te[L], [te[P1], te[BORE], te[P2]], values=[0, 15, 50, 85]),
    }
    # the chamfer: 5 x 45 deg, its leader along the face's outward normal (1, 0, 1) / sqrt 2
    tip = fe[CH].middle()
    anns["c1"] = D.leader(front, "chamfer", tip, (SQ, SQ), "5 × 45°", sources=[fe[CH].sources],
                          value=[5.0, 45.0], text="5 × 45°")
    assert anns["width"]["texts"][0]["anchor_mm"][1] < front.box[1]  # below the front view
    assert anns["corner"]["texts"][0]["align"] == "right"
    order = ["height", "width", "c1", "pos", "depth", "bore_y", "bore_d", "bolt_d", "corner", "xs"]
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down gap=40 mm",
            f"dim height in=front linear between=[{CAP0}, {CAP1}]",
            f"dim width in=front linear between=[{L}, {R}]",
            f"dim c1 in=front chamfer of={CH}",
            f"dim pos in=top linear between=[{L}, bore] direction=horizontal",
            f"dim depth in=top linear between=[{B}, {T}] direction=vertical",
            f"dim bore_y in=top linear between=[bore, {T}] direction=vertical",
            "dim bore_d in=top diameter of=bore pm=0.05 mm",
            "dim bolt_d in=top diameter of=bolts",
            f"dim corner in=top radius of={RND}",
            f"dim xs in=top ordinate origin={L} items=[{P1}, bore, {P2}]"]
    case("ddm_bracket", {"parts/bracket.pdlprt": bracket(),
                         "drawings/ddm_bracket.pdldrw": drawing("ddm_bracket", body)},
         {"codes": [], "fails": False, "annotations": {k: anns[k] for k in order}},
         note="Every kind of dimension on a bracket (100 x 60 x 20, a bore, two bolt holes, a "
              "chamfer and a round) in its front and top views under ISO: linear dimensions "
              "between faces seen edge on and to a hole's axis, a diameter with a tolerance and a "
              "count, a radius, an ordinate dimension and a chamfer. Each is placed by the rule: "
              "on the side of the view nearer its elements, 10 mm out, its text above the "
              "dimension line (rotated for a vertical one) with a comma as the decimal sign.")

    # ddm_asme_inch: ASME, third angle, inches: deviations, limits, +-, basic and reference
    front, top = bracket_views(std="asme", at=(120, 120))
    fe, te = bracket_elements(front, top)
    assert top.box == (70, 170, 170, 230)
    D = Dims(Fmt("asme", "inch"))
    anns = {
        "width": D.linear(front, fe[L], fe[R], value=100, tol=("dev", 0.1, 0.0)),
        "pos": D.linear(top, te[L], te[BORE], "horizontal", value=50, basic=True),
        "depth": D.linear(top, te[B], te[T], "vertical", value=60, reference=True),
        "bore_d": D.round_end_on(top, "diameter", (0, 10), 10, (SQ, SQ),
                                 tol=("limits", 19.95, 20.05), sources=[[edge(CAP1, BORE)]]),
        "bolt_d": D.round_end_on(top, "diameter", (-35, -15), 4, (SQ, SQ), count=2,
                                 tol=("pm", 0.1), sources=[[edge(CAP1, P1), edge(CAP1, P2)]]),
    }
    assert (anns["width"]["text"], anns["width"]["upper"], anns["width"]["lower"]) == \
        ("3.937", "+.004", "-.000")
    assert anns["bore_d"]["text_line"] == "⌀.789/.785"
    assert anns["bolt_d"]["text"] == "2X ⌀.315 ±.004"
    assert anns["depth"]["text"] == "(2.362)" and anns["pos"]["text"] == "1.969"
    body = [f"sheet s1 size=ansi_b {ANSI}",
            "view front on=s1 orient=front at=(120 mm, 120 mm)",
            "view top on=s1 projected_from=front direction=up gap=40 mm",
            f"dim width in=front linear between=[{L}, {R}] dev=(0.1 mm, 0 mm)",
            f"dim pos in=top linear between=[{L}, bore] direction=horizontal basic",
            f"dim depth in=top linear between=[{B}, {T}] direction=vertical reference",
            "dim bore_d in=top diameter of=bore limits=(19.95 mm, 20.05 mm)",
            "dim bolt_d in=top diameter of=bolts pm=0.1 mm"]
    exp = {"codes": [], "fails": False, "annotations": anns, "_template": "ansi_b"}
    case("ddm_asme_inch", {"parts/bracket.pdlprt": bracket(),
                           "drawings/ddm_asme_inch.pdldrw":
                               drawing("ddm_asme_inch", body,
                                       header=" standard=asme units=inch")},
         exp, note="The bracket under ASME in inches, in third-angle projection: three places, no "
                   "zero before the point, a zero deviation with the other's places and the "
                   "opposite sign (`+.004`, `-.000`), limits written max over min, `±` with a count "
                   "(`2X`), a basic dimension (framed) and a reference dimension (in parentheses). "
                   "Texts are horizontal, in the middle of the dimension line; extension lines "
                   "start 1.5 mm from the part and run 3 mm past the dimension line.")

    # ddm_iso_formats: decimals, dual units, a class, a deviation, {value} and reference
    front, top = bracket_views()
    fe, te = bracket_elements(front, top)
    f = Fmt(decimals=1, dual="inch")
    D = Dims(f)
    D2 = Dims(f.with_decimals(2))
    anns = {
        "height": D.linear(front, fe[CAP0], fe[CAP1], value=20, txt="{value} TYP"),
        "width": D2.linear(front, fe[L], fe[R], value=100, tol=("dev", 0.1, -0.25)),
        "depth": D.linear(top, te[B], te[T], "vertical", value=60, reference=True),
        "bore_d": D.round_end_on(top, "diameter", (0, 10), 10, (SQ, SQ), tol=("class", "H7"),
                                 sources=[[edge(CAP1, BORE)]]),
    }
    assert anns["height"]["text"] == "20 [0,787] TYP"
    assert anns["width"]["text_line"] == "100 +0,10/-0,25 [3,937]"
    assert anns["depth"]["text"] == "(60 [2,362])"
    assert anns["bore_d"]["text"] == "⌀20 H7 [0,787]"
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down gap=40 mm",
            f'dim height in=front linear between=[{CAP0}, {CAP1}] text="{{value}} TYP"',
            f"dim width in=front linear between=[{L}, {R}] decimals=2 dev=(0.1 mm, -0.25 mm)",
            f"dim depth in=top linear between=[{B}, {T}] direction=vertical reference",
            'dim bore_d in=top diameter of=bore class="H7"']
    case("ddm_iso_formats", {"parts/bracket.pdlprt": bracket(),
                             "drawings/ddm_iso_formats.pdldrw":
                                 drawing("ddm_iso_formats", body, header=" dual=inch decimals=1")},
         {"codes": [], "fails": False, "annotations": anns},
         note="Number writing under ISO: one decimal place for the drawing, two for one dimension "
              "(its deviations padded to the same places, `+0,10` over `-0,25`), inches as a "
              "secondary unit in brackets with their own three places, a tolerance class, a "
              "`{value} TYP` text that keeps the value driven, and a reference dimension in "
              "parentheses.")

    # ddm_angle: the angles of a wedge's corners, from above
    wedge = ('pardl 0.2\n\npart wedge "Wedge" {\n'
             "  sketch s on plane.XY {\n"
             "    line l1 start=(-30 mm, -20 mm) end=(30 mm, -20 mm)\n"
             "    line l2 start=(30 mm, -20 mm) end=(30 mm, 0 mm)\n"
             "    line l3 start=(30 mm, 0 mm) end=(-30 mm, 20 mm)\n"
             "    line l4 start=(-30 mm, 20 mm) end=(-30 mm, -20 mm)\n"
             "  }\n"
             "  extrude body from s distance=10 mm\n"
             "}\n")
    top = V(View("top", "s1", orientation("top"),
                 1, [box_solid(-30, 30, -20, 20, 0, 10)], center=(150, 150)))
    ws = {k: f"body.side(s.{k})" for k in ("l1", "l2", "l3", "l4")}
    ends = {"l1": ((-30, -20), (30, -20)), "l2": ((30, -20), (30, 0)), "l3": ((30, 0), (-30, 20)),
            "l4": ((-30, 20), (-30, -20))}
    we = {k: line(a, b, [edge("body.cap_end", ws[k])]) for k, (a, b) in ends.items()}
    D = Dims(Fmt())
    a1 = math.degrees(math.pi - math.atan2(60, 20))  # 180 - atan 3
    a2 = math.degrees(math.atan2(60, 20))
    assert abs(a1 + a2 - 180) < 1e-12
    anns = {"corner": D.angle(top, we["l2"], we["l3"], value=a1),
            "acute": D.angle(top, we["l4"], we["l3"], value=a2, tol=("pm", 0.5))}
    assert anns["corner"]["text"] == "108,43°" and anns["acute"]["text"] == "71,57° ±0,5°"
    body = [f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(150 mm, 150 mm)",
            "dim corner in=top angle between=[body.side(s.l2), body.side(s.l3)]",
            "dim acute in=top angle between=[body.side(s.l4), body.side(s.l3)] pm=0.5 deg"]
    case("ddm_angle", {"parts/wedge.pdlprt": wedge,
                       "drawings/ddm_angle.pdldrw": drawing("ddm_angle", body,
                                                            of='part("../parts/wedge.pdlprt")')},
         {"codes": [], "fails": False, "annotations": anns},
         note="Two angles of a wedge seen from above: the obtuse corner (180° - atan 3) and the "
              "acute one (atan 3) with `±0,5°`, each an arc about the corner, 10 mm beyond the "
              "farther middle, the shorter way between the two sides.")

    pmi_valid()
    pmi_placed()
    holes_valid()
    weld_valid()
    round_valid()


def pmi_valid():
    """ddm_pmi: the model's PMI shown in the views, and a dimension taking a size's class."""
    pmi = ("\n  pmi standard=iso_1101_2017 general=iso_2768_m {\n"
           "    size bore_d on=bore class=\"H7\"\n"
           "    size thick on=[body.cap_start, body.cap_end] pm=0.1 mm\n"
           "    datum_feature a on=body.cap_start\n"
           "    gdt flat on=body.cap_end flatness=0.05 mm\n"
           "    gdt pos1 on=bolts position=0.2 mm dia mmc datums=[a]\n"
           "    finish side_ra on=body.side(s.r.right) ra=3.2 um process=removal\n"
           "    note n1 text=\"Deburr\" on=body.cap_end flag=1\n"
           "  }\n")
    front, top = bracket_views()
    fe, te = bracket_elements(front, top)
    D = Dims(Fmt())

    def item(kind, a, **kw):
        a = dict(a)
        a["kind"] = kind
        a.update(kw)
        return a

    # leaders: the middle of the longest visible piece of the first target, along the face's
    # outward normal on the view plane, or (sqrt 1/2, sqrt 1/2)
    a_ = D.leader(front, "datum_feature", (0, 0), (0, -1), "A", sources=[fe[CAP0].sources])
    flat = D.leader(front, "gdt", fe[CAP1].middle(), (0, 1), "⏥|0,05", sources=[fe[CAP1].sources])
    side_ra = D.leader(front, "finish", fe[R].middle(), (1, 0), "Ra 3,2", sources=[fe[R].sources])
    thick = D.linear(front, fe[CAP0], fe[CAP1], value=20, tol=("pm", 0.1))
    p1_tip = (-35 + 4 * SQ, -15 + 4 * SQ)  # a whole circle's middle
    pos1 = D.leader(top, "gdt", p1_tip, (SQ, SQ), "⌖|⌀0,2Ⓜ|A",
                    sources=[[edge(CAP1, P1), edge(CAP1, P2)]])
    # cap_end from above: its longest visible piece is its edge with the bottom side (95 mm)
    n1 = D.leader(top, "note", (-2.5, -30), (SQ, SQ), "1",
                  sources=[sorted([edge(CAP1, B), edge(CAP1, CH), edge(CAP1, L), edge(CAP1, RND),
                                   edge(CAP1, T), edge(CAP1, BORE), edge(CAP1, P1),
                                   edge(CAP1, P2)])])
    show_front = ann("show_pmi", front, items={
        "a": item("datum_feature", a_, label="A"),
        "flat": item("gdt", flat, compartments=[["⏥", "0,05"]]),
        "side_ra": item("finish", side_ra, process="removal", lay=None, lines=["Ra 3,2"],
                        method=None, allowance_mm=None),
        "thick": item("size", thick)})
    show_top = ann("show_pmi", top, items={
        "pos1": item("gdt", pos1, compartments=[["⌖", "⌀0,2Ⓜ", "A"]]),
        "n1": item("note", n1, flag=1)})
    for v in (show_front, show_top):
        v["items"] = {k: dict(i, text=i["texts"][0]["text"] if i["text"] is None else i["text"])
                      for k, i in v["items"].items()}
    bore_d = D.round_end_on(top, "diameter", (0, 10), 10, (SQ, SQ), tol=("class", "H7"),
                            sources=[[edge(CAP1, BORE)]])
    assert thick["text"] == "20 ±0,1" and bore_d["text"] == "⌀20 H7"
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down gap=40 mm",
            "show_pmi p_front in=front items=[a, flat, side_ra, thick]",
            "show_pmi p_top in=top items=[pos1, n1]",
            "dim bore_d in=top diameter of=bore"]
    case("ddm_pmi", {"parts/bracket.pdlprt": bracket(pmi=pmi),
                     "drawings/ddm_pmi.pdldrw": drawing("ddm_pmi", body)},
         {"codes": [], "fails": False,
          "annotations": {"p_front": show_front, "p_top": show_top, "bore_d": bore_d}},
         note="The bracket's PMI in its views: a datum feature symbol, a flatness frame, a surface "
              "texture symbol and a size with `±` in the front view; a position frame (`⌀`, MMC, "
              "datum A) on the bolt holes and a flag note in the top view. A plain diameter of the "
              "bore takes the class `H7` of the size item on it; the general tolerance shows "
              "nothing.")


def pmi_placed():
    """ddm_pmi_at: single PMI items placed by `at=`, each as a statement of its kind is."""
    pmi = ("\n  pmi standard=iso_1101_2017 {\n"
           "    size bore_d on=bore class=\"H7\"\n"
           "    size thick on=[body.cap_start, body.cap_end] pm=0.1 mm\n"
           "    datum_feature a on=body.cap_start\n"
           "    gdt flat on=body.cap_end flatness=0.05 mm\n"
           "    finish all ra=6.3 um\n"
           "  }\n")
    front, top = bracket_views()
    fe, te = bracket_elements(front, top)
    D = Dims(Fmt())

    def shown(view, name, kind, a, **kw):
        a = dict(a, kind=kind, **kw)
        if a["text"] is None:
            a["text"] = a["texts"][0]["text"]
        return ann("show_pmi", view, items={name: a})

    a_ = D.leader(front, "datum_feature", (0, 0), None, "A", sources=[fe[CAP0].sources],
                  at=(105.0, 178.0))
    flat = D.leader(front, "gdt", fe[CAP1].middle(), None, "⏥|0,05", sources=[fe[CAP1].sources],
                    at=(140.0, 226.0))
    thick = D.linear(front, fe[CAP0], fe[CAP1], value=20, tol=("pm", 0.1), at=(186.0, 216.0))
    bore_d = D.round_end_on(top, "diameter", (0, 10), 10, None, tol=("class", "H7"),
                            sources=[[edge(CAP1, BORE)]], at=(100.0, 150.0))
    every = ann("finish", front, texts=lines_of("Ra 6,3", (30.0, 40.0), "left"))
    # the end of a leader left of its tip turns the text
    assert a_["texts"][0]["align"] == bore_d["texts"][0]["align"] == "right"
    assert flat["texts"][0]["align"] == "left"
    # the width's line stands at x = 186 and its text at the height of `at=`
    assert thick["lines_mm"][0] == [[186.0, 190.0], [186.0, 210.0]]
    assert thick["texts"][0]["anchor_mm"][1] == 216.0
    anns = {"p_a": shown(front, "a", "datum_feature", a_, label="A"),
            "p_flat": shown(front, "flat", "gdt", flat, compartments=[["⏥", "0,05"]]),
            "p_thick": shown(front, "thick", "size", thick),
            "p_bore": shown(top, "bore_d", "size", bore_d),
            "p_all": shown(front, "all", "finish", every, process="any", lay=None,
                           lines=["Ra 6,3"], method=None, allowance_mm=None)}
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            "view top on=s1 projected_from=front direction=down gap=40 mm",
            "show_pmi p_a in=front items=[a] at=(105 mm, 178 mm)",
            "show_pmi p_flat in=front items=[flat] at=(140 mm, 226 mm)",
            "show_pmi p_thick in=front items=[thick] at=(186 mm, 216 mm)",
            "show_pmi p_bore in=top items=[bore_d] at=(100 mm, 150 mm)",
            "show_pmi p_all in=front items=[all] at=(30 mm, 40 mm)"]
    case("ddm_pmi_at", {"parts/bracket.pdlprt": bracket(pmi=pmi),
                        "drawings/ddm_pmi_at.pdldrw": drawing("ddm_pmi_at", body)},
         {"codes": [], "fails": False, "annotations": anns},
         note="Single PMI items placed by `at=`: a datum symbol to the left of its tip (its text ends "
              "there), a flatness frame to the right, a width whose line and text stand where `at=` "
              "says, a diameter turned toward it, and the part's default finish.")


def cover():
    return ('pardl 0.2\n\npart cover "Cover" {\n'
            '  material "S355" density=7.85 g/cm^3\n\n'
            "  sketch s on plane.XY {\n"
            "    rect r center=(0 mm, 0 mm) w=120 mm h=80 mm\n"
            "  }\n"
            "  extrude body from s.r distance=30 mm\n"
            '  hole taps on=body.cap_end at=[(-35 mm, -20 mm), (35 mm, -20 mm)] thread="M8x1.25" '
            "depth=20 mm thread_depth=16 mm\n"
            "  hole cb on=body.cap_end at=(-30 mm, 20 mm) d=9 mm cbore_d=15 mm cbore_depth=8 mm "
            "end=through_all\n"
            "  hole cs on=body.cap_end at=(30 mm, 20 mm) d=6.6 mm csk_d=12 mm end=through_all\n"
            "}\n")


def holes_valid():
    """ddm_holes: hole callouts, a leader with fields and `at=`, a note with bindings."""
    top = V(View("top", "s1", orientation("top"), 1, [box_solid(-60, 60, -40, 40, 0, 30)],
                 center=(150, 150)))
    D = Dims(Fmt())
    tap_r = (8 - 1.25) / 2  # the tap drill: nominal - pitch

    def callout(name, c, r, text, srcs):
        C = top.at(c)
        tip = add2(C, mul2((SQ, SQ), r))
        a = ann("hole_callout", top, sources=srcs, lines_mm=[[fl(tip), fl(add2(C, mul2((SQ, SQ), r + 10)))]],
                arrows_mm=[fl(tip)], text=text,
                texts=lines_of(text, add2(C, mul2((SQ, SQ), r + 10)), "left"))
        return a

    T1, T2 = "taps.p1.wall", "taps.p2.wall"
    anns = {
        "h_taps": callout("h_taps", (-35, -20), tap_r, "2× ⌀6,75 ↧20\nM8x1.25 ↧16",
                          [[edge(CAP1, T1), edge(CAP1, T2)]]),
        "h_cb": callout("h_cb", (-30, 20), 4.5, "⌀9\n⌴ ⌀15 ↧8", [[edge("cb.cbore_floor", "cb.wall")]]),
        "h_cs": callout("h_cs", (30, 20), 3.3, "⌀6,6\n⌵ ⌀12 × 90°", [[edge("cs.csk", "cs.wall")]]),
    }
    tip = add2(top.at((-35, -20)), mul2((SQ, SQ), tap_r))
    at = (80.0, 100.0)
    lab = "2× M8x1.25 - 16 deep"
    anns["l_taps"] = ann("leader", top, sources=[[edge(CAP1, T1), edge(CAP1, T2)]],
                         lines_mm=[[fl(tip), fl(at)]], arrows_mm=[fl(tip)], text=lab,
                         texts=lines_of(lab, at, "right"))
    anns["n1"] = ann("note", None, sheet="s1", text="Part cover\nMaterial: S355",
                     texts=lines_of("Part cover\nMaterial: S355", (30.0, 60.0), "left"))
    body = [f"sheet s1 size=a3 {ISO}",
            "view top on=s1 orient=top at=(150 mm, 150 mm)",
            "hole_callout h_taps in=top of=taps",
            "hole_callout h_cb in=top of=cb",
            "hole_callout h_cs in=top of=cs",
            'leader l_taps in=top to=taps at=(80 mm, 100 mm) text="{count}{thread} - {depth} deep"',
            r'note n1 on=s1 at=(30 mm, 60 mm) text="Part {model.name}\nMaterial: {model.material}"']
    case("ddm_holes", {"parts/cover.pdlprt": cover(),
                       "drawings/ddm_holes.pdldrw": drawing("ddm_holes", body,
                                                            of='part("../parts/cover.pdlprt")')},
         {"codes": [], "fails": False, "annotations": anns},
         note="Hole callouts on a flange seen from above: two blind tapped holes (the tap drill "
              "8 - 1.25 = 6.75 mm, the drilled depth and the thread depth), a counterbored and a "
              "countersunk through hole (no `THRU` under ISO); a leader to the tapped holes with "
              "the fields `{count}`, `{thread}` and `{depth}` and its end moved by `at=`; and a "
              "note of two lines with bindings.")


def sleeve():
    """A sleeve: 40 mm across, 60 mm long, a through bore of 20 mm; its top end's outer edge
    chamfered 3 mm and the bore's entry there 2 mm, both at 45 deg."""
    return ('pardl 0.2\n\npart sleeve "Sleeve" {\n'
            "  sketch s on plane.XY {\n"
            "    circle c center=(0 mm, 0 mm) d=40 mm\n"
            "  }\n"
            "  extrude body from s.c distance=60 mm\n"
            "  hole bore on=body.cap_end at=(0 mm, 0 mm) d=20 mm end=through_all\n"
            "  chamfer ch_out edges=[edge(body.cap_end & body.side(s.c))] d=3 mm\n"
            "  chamfer ch_in edges=[edge(body.cap_end & bore.wall)] d=2 mm\n"
            "}\n")


OUT = "ch_out.face(body.cap_end & body.side(s.c))"
IN = "ch_in.face(body.cap_end & bore.wall)"


def cone_outline(view, c, a, ends, inward):
    """The outline of a conical chamfer face seen side on (spec/drawing.md § Chamfers) and `w`:
    `ends` are (t, radius) at the face's least and greatest q . a along the axis `a` through `c`;
    `inward` when the material lies away from the axis (a bore's chamfer: `w` turns towards it).
    The whole outline is visible in the cases here, so its extent is the line."""
    v = view.v
    assert abs(dot(a, v.e)) <= 1e-12, "seen side on"
    s3 = unit(cross(v.e, a))

    def line(sg):
        return [view.plane(gv.add(gv.add(c, gv.mul(a, t)), gv.mul(s3, sg * rad))) for t, rad in ends]

    def middle(ln):
        return mul2(add2(ln[0], ln[1]), 0.5)
    lines = [line(1.0), line(-1.0)]
    m0, m1 = middle(lines[0]), middle(lines[1])
    k = (0 if m0[1] > m1[1] else 1) if abs(m0[1] - m1[1]) > 1e-9 else (0 if m0[0] >= m1[0] else 1)
    ln, sg = lines[k], (1.0, -1.0)[k]
    g = unit2(sub2(ln[1], ln[0]))
    n = (-g[1], g[0])
    away = view.plane(gv.mul(s3, sg))
    if dot2(n, away) < 0:
        n = mul2(n, -1.0)
    if inward:
        n = mul2(n, -1.0)
    return middle(ln), n


def round_valid():
    """ddm_chamfer_round: chamfers of round edges, seen side on."""
    ff = orientation("front")
    solids = [gv.cyl_solid(20, 0, 60)]
    front = V(View("front", "s1", ff, 1, solids, center=(100, 180)))
    sf = gs.section_frame(ff, (0, 1))
    # the section cuts through the axis: the kept half's extent across and along the axis is the
    # whole sleeve's
    sec = V(View("sec_a", "s1", sf, 1, solids, center=(220, 180)))
    D = Dims(Fmt())
    # the shaft's end: from radius 20 at z = 57 to 17 at z = 60; away from the axis
    tip, w = cone_outline(front, (0, 0, 0), Z, [(57, 20), (60, 17)], inward=False)
    assert close2(tip, (18.5, 58.5)) and close2(w, (SQ, SQ)), (tip, w)
    c1 = D.leader(front, "chamfer", tip, w, "3 × 45°",
                  sources=[sorted([gv.edge(CAP1, OUT), gv.edge("body.side(s.c)", OUT),
                                   f"silhouette({OUT})#1", f"silhouette({OUT})#2"])],
                  value=[3.0, 45.0], text="3 × 45°")
    # the bore's entry: from radius 10 at z = 58 to 12 at z = 60, cut through by the section;
    # its outline is on the cut, drawn by the cut's edges, and `w` turns towards the axis
    tip, w = cone_outline(sec, (0, 0, 0), Z, [(58, 10), (60, 12)], inward=True)
    assert abs(abs(tip[0]) - 11) < 1e-12 and abs(tip[1] - 59) < 1e-12 and w[1] > 0 and w[0] * tip[0] < 0
    c2 = D.leader(sec, "chamfer", tip, w, "2 × 45°",
                  sources=[sorted([gv.edge(CAP1, IN), gv.edge("bore.wall", IN),
                                   gv.edge(IN, "cut(sec_a)#1"), gv.edge(IN, "cut(sec_a)#2")])],
                  value=[2.0, 45.0], text="2 × 45°")
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(100 mm, 180 mm)",
            "section sec_a on=s1 of=front cut=line((0 mm, -10 mm), (0 mm, 70 mm)) at=(220 mm, 180 mm)",
            f"dim c1 in=front chamfer of={OUT}",
            f"dim c2 in=sec_a chamfer of={IN}"]
    case("ddm_chamfer_round", {"parts/sleeve.pdlprt": sleeve(),
                               "drawings/ddm_chamfer_round.pdldrw":
                                   drawing("ddm_chamfer_round", body, of='part("../parts/sleeve.pdlprt")')},
         {"codes": [], "fails": False, "annotations": {"c1": c1, "c2": c2}},
         note="Chamfers of round edges on a sleeve (40 mm across, 60 mm long, a 20 mm bore): the "
              "conical chamfer of its end seen side on in the front view, dimensioned on its "
              "outline (the upper one, then the one on the right: here the right) with the leader "
              "away from the axis; and the chamfer of the bore's entry in a section through the "
              "axis, on the cut's edges, with the leader towards the axis, out of the material.")


def weld_assembly():
    def block(name, title, w, d, t):
        return (f'pardl 0.2\n\npart {name} "{title}" {{\n'
                '  material "S235" density=7.85 g/cm^3\n\n'
                "  sketch s on plane.XY {\n"
                f"    rect r center=(0 mm, 0 mm) w={w} mm h={d} mm\n"
                "  }\n"
                f"  extrude body from s.r distance={t} mm\n"
                "}\n")
    asm = ('pardl 0.2\n\nassembly frame "A post welded to a base" {\n'
           '  instance base = part("../parts/base.pdlprt") weldment=frame\n'
           '  instance post = part("../parts/post.pdlprt") at=(0 mm, 0 mm, 10 mm) weldment=frame\n\n'
           "  ground base\n"
           "  ground post\n\n"
           "  weld w1 between=[post, base] type=fillet size=6 mm\n"
           "}\n")
    return {"parts/base.pdlprt": block("base", "Base", 100, 60, 10),
            "parts/post.pdlprt": block("post", "Post", 20, 20, 40),
            "assemblies/frame.pdlasm": asm}


def weld_valid():
    """ddm_weld: a fillet weld's symbol in an isometric view."""
    iso = View("iso", "s1", orientation("iso"), 1,
               [box_solid(-50, 50, -30, 30, 0, 10), box_solid(-10, 10, -10, 10, 10, 50)],
               center=(150, 150))
    v = V(iso)
    # the common edges, the post's bottom square, by their middles (x, then y, then z)
    mids = sorted([(-10, 0, 10), (0, -10, 10), (0, 10, 10), (10, 0, 10)])
    e = iso.e

    def hidden(q):
        # inside the post along the line of sight toward the eye
        t = 1e-3
        p = tuple(q[i] + t * e[i] for i in range(3))
        return -10 < p[0] < 10 and -10 < p[1] < 10 and 10 < p[2] < 50
    first = next(m for m in mids if not hidden(m))
    assert first == (0, -10, 10) and hidden(mids[0])
    tip_plane = v.plane(first)
    src = "post/" + edge("body.cap_start", "body.side(s.r.bottom)")
    w1 = Dims(Fmt()).leader(v, "weld_symbol", tip_plane, (SQ, SQ), "z6", sources=[[src]],
                            text="z6", type="fillet", side="arrow", size_text="z6",
                            length_text=None, all_around=False, field=False)
    files = weld_assembly()
    files["drawings/ddm_weld.pdldrw"] = drawing(
        "ddm_weld", [f"sheet s1 size=a3 {ISO}", "view iso on=s1 orient=iso at=(150 mm, 150 mm)",
                     "weld_symbol w1 in=iso of=w1"], of='assembly("../assemblies/frame.pdlasm")')
    case("ddm_weld", files, {"codes": [], "fails": False, "annotations": {"w1": w1}},
         note="A fillet weld of 6 mm between a post and a base, its symbol in an isometric view: "
              "the leader points at the middle of the first common edge, by its middle's "
              "coordinates, that is not hidden (the edge at x = -10 mm lies behind the post), and "
              "the size text is `z6` under ISO.")


# --- warnings and errors ---------------------------------------------------------------------------

def warnings():
    front, top = bracket_views()
    fe, te = bracket_elements(front, top)
    D = Dims(Fmt())
    width = D.linear(front, fe[L], fe[R], value=100, txt="approx. 4 in")
    assert width["value"] == 100.0 and width["text"] == "approx. 4 in"
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            f'dim width in=front linear between=[{L}, {R}] text="approx. 4 in"']
    gd.case("ddm_warn_text", {"parts/bracket.pdlprt": bracket(),
                              "drawings/ddm_warn_text.pdldrw": drawing("ddm_warn_text", body)},
            {"codes": ["W9019"], "fails": False, "annotations": {"width": width}},
            note="A dimension text without `{value}` hides the measured value: `W9019`. The "
                 "dimension still measures 100 mm.")
    body = [f"sheet s1 size=a3 {ISO}",
            "view front on=s1 orient=front at=(120 mm, 200 mm)",
            'note n1 on=s1 at=(30 mm, 100 mm) text="Deburr"',
            'note n2 on=s1 at=(32 mm, 101 mm) text="Paint"',
            'note n3 on=s1 at=(300 mm, 30 mm) text="Over the title block"']
    gd.case("ddm_warn_collision", {"parts/bracket.pdlprt": bracket(),
                                   "drawings/ddm_warn_collision.pdldrw":
                                       drawing("ddm_warn_collision", body)},
            {"codes": ["W9020", "W9020"], "fails": False},
            note="Two notes whose text boxes overlap, and a note over the title block's "
                 "rectangle: `W9020` once for each.")


def errors():
    def err(name, codes, note, body, files=None, of='part("../parts/bracket.pdlprt")', header="",
            part=None):
        files = dict(files or {})
        if of.startswith("part"):
            files.setdefault("parts/bracket.pdlprt", part or bracket())
        files[f"drawings/{name}.pdldrw"] = drawing(
            name, [f"sheet s1 size=a3 {ISO}",
                   "view front on=s1 orient=front at=(120 mm, 200 mm)",
                   "view top on=s1 projected_from=front direction=down gap=40 mm"] + body,
            of=of, header=header)
        gd.case(name, files, {"codes": codes, "fails": True}, note=note)

    pmi = ("\n  pmi standard=iso_1101_2017 {\n"
           "    datum_feature a on=body.cap_start\n"
           "    datum_system drf_a datums=[a]\n"
           "  }\n")
    err("ddm_err_orphan", ["E9017"], "`of=` names no feature of the bracket (`bores`): an orphan.",
        ["dim d1 in=top diameter of=bores"])
    err("ddm_err_suppressed", ["E9017"], "The drawing's configuration suppresses the bore: a "
        "dimension to it is an orphan.", ["dim d1 in=top diameter of=bore"],
        part=bracket(configs="\n  config nobore { suppress bore }\n"), header=" config=nobore")
    err("ddm_err_hidden", ["E9017"], "The bore is hidden in the front view: it has no visible "
        "piece there, so a dimension to it is an orphan.",
        ["dim d1 in=front diameter of=bore"])
    sleeve_files = {"parts/sleeve.pdlprt": sleeve()}
    err("ddm_err_chamfer_end_on", ["E9018"], "The conical chamfer of the sleeve's end seen end on, "
        "from above: it is no line of the view.", [f"dim c1 in=top chamfer of={OUT}"],
        files=sleeve_files, of='part("../parts/sleeve.pdlprt")')
    err("ddm_err_chamfer_hidden", ["E9017"], "The chamfer of the bore's entry in the front view, "
        "which does not cut the sleeve: none of its visible pieces lies on its outline, so the "
        "dimension is an orphan.", [f"dim c1 in=front chamfer of={IN}"],
        files=sleeve_files, of='part("../parts/sleeve.pdlprt")')
    err("ddm_err_not_edge_on", ["E9018"], "The top face is seen face on from above, not edge on: "
        "it is no line of the view.", [f"dim d1 in=top linear between=[{CAP1}, {L}]"])
    err("ddm_err_parallel", ["E9018"], "An angle between two parallel faces.",
        [f"dim a1 in=front angle between=[{L}, {R}]"])
    err("ddm_err_perpendicular", ["E9018"], "A horizontal dimension between faces that are "
        "horizontal lines in the view.",
        [f"dim d1 in=front linear between=[{CAP0}, {CAP1}] direction=horizontal"])
    err("ddm_err_radius_side_on", ["E9018"], "A radius of the round seen side on, from the left "
        "(where its tangent edge with the left side is visible): radii are dimensioned end on.",
        ["view left on=s1 projected_from=front direction=right gap=40 mm",
         f"dim r1 in=left radius of={RND}"])
    err("ddm_err_chamfer_face", ["E9018"], "`chamfer of=` names a face that no chamfer makes.",
        [f"dim c1 in=front chamfer of={R}"])
    err("ddm_err_no_kind", ["E9001"], "A dimension without its kind.",
        [f"dim d1 in=front between=[{L}, {R}]"])
    err("ddm_err_two_kinds", ["E9001"], "A dimension with two kinds.",
        [f"dim d1 in=front linear angle between=[{L}, {R}]"])
    err("ddm_err_two_tolerances", ["E9001"], "A dimension with two tolerances.",
        [f"dim d1 in=front linear between=[{L}, {R}] pm=0.1 mm dev=(0.1 mm, 0 mm)"])
    err("ddm_err_ordinate_tolerance", ["E9001"], "An ordinate dimension takes no tolerance.",
        [f"dim o1 in=top ordinate origin={L} items=[bore] pm=0.1 mm"])
    err("ddm_err_basic_tolerance", ["E9001"], "A basic dimension takes no tolerance.",
        [f"dim d1 in=front linear between=[{L}, {R}] pm=0.1 mm basic"])
    err("ddm_err_basic_reference", ["E9001"], "`basic` and `reference` exclude each other.",
        [f"dim d1 in=front linear between=[{L}, {R}] basic reference"])
    err("ddm_err_offset_at", ["E9001"], "`offset=` with `at=`.",
        [f"dim d1 in=front linear between=[{L}, {R}] at=(120 mm, 175 mm) offset=12 mm"])
    err("ddm_err_class", ["E7008"], "A tolerance class that ISO 286 does not have.",
        ['dim d1 in=top diameter of=bore class="Q7"'])
    err("ddm_err_dual", ["E9001"], "`dual=` naming the drawing's own unit.",
        [f"dim d1 in=front linear between=[{L}, {R}]"], header=" dual=mm")
    err("ddm_err_direction", ["E2501"], "An unknown `direction=`.",
        [f"dim d1 in=front linear between=[{L}, {R}] direction=diagonal"])
    err("ddm_err_view", ["E2102"], "`in=` names no view of the drawing.",
        [f"dim d1 in=side linear between=[{L}, {R}]"])
    err("ddm_err_field", ["E9018"], "`{thread}` on a leader to a hole without a thread.",
        ['leader l1 in=top to=bore text="{thread}"'])
    err("ddm_err_binding", ["E9004"], "An unknown binding in a note.",
        ['note n1 on=s1 at=(30 mm, 60 mm) text="{model.colour}"'])
    err("ddm_err_pmi_unknown", ["E9017"], "`show_pmi` names no PMI item of the bracket.",
        ["show_pmi p1 in=front items=[b]"], part=bracket(pmi=pmi))
    err("ddm_err_pmi_kind", ["E9018"], "A datum system has no symbol of its own in a view.",
        ["show_pmi p1 in=front items=[drf_a]"], part=bracket(pmi=pmi))
    err("ddm_err_pmi_at", ["E9001"], "`at=` with two PMI items.",
        ["show_pmi p1 in=front items=[a, flat] at=(150 mm, 230 mm)"],
        part=bracket(pmi=pmi.replace("  }\n", "    gdt flat on=body.cap_end flatness=0.05 mm\n  }\n")))
    err("ddm_err_weld_part", ["E9001"], "A weld symbol in a drawing of a part.",
        ["weld_symbol w1 in=top of=w1"])
    asm = weld_assembly()
    files = dict(asm)
    files["drawings/ddm_err_callout_asm.pdldrw"] = drawing(
        "ddm_err_callout_asm", [f"sheet s1 size=a3 {ISO}",
                                "view iso on=s1 orient=iso at=(150 mm, 150 mm)",
                                "hole_callout h1 in=iso of=bore"],
        of='assembly("../assemblies/frame.pdlasm")')
    gd.case("ddm_err_callout_asm", files, {"codes": ["E9001"], "fails": True},
            note="A hole callout in a drawing of an assembly.")


def main():
    for d in os.listdir(ROOT):
        if d.startswith("ddm_"):
            shutil.rmtree(os.path.join(ROOT, d))
    valid()
    warnings()
    errors()


if __name__ == "__main__":
    main()
