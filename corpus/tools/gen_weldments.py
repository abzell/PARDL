#!/usr/bin/env python3
"""Corpus cases for weldments (spec/weldments.md): wm_* cases.

Each valid case is built twice. The weldment model below places every member's section (from
corpus/tools/profiles.py, the tables of the standard profile library) along its path, sets the end
planes the statements give, and computes each body's volume, cut length and end angles in closed form:
a straight body's volume is the section's area times the distance between its end planes along the
centroid's line, a circular one's the area times the angle times the centroid's radius (Pappus), a
cope's the integral of the round target's height over the coped section, gussets and end caps are
prisms. A build123d model of the same part, made of the sections extruded or revolved and cut by the
end planes as half spaces (not by the formulas above), checks the volume, the area, the
centre of mass and the box, which are asserted; the values themselves are integrals over the sections
(profiles3d.py). The cut list's lengths, angles and masses are the gate
(`wm_frame`: closed-form cut lengths and masses of a mitered frame); each member's mass is also checked
against the profile's listed mass per length within 2 %. Invalid cases give the code and its line.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_weldments.py
"""
import json
import math
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import profiles as PR  # noqa: E402
import profiles3d as P3  # noqa: E402
from corpuslib import ROOT, run_reference, settle, write, REF_HEAD, REF_TAIL  # noqa: E402

PI = math.pi
DEG = PI / 180
RHO = 7.85e-6  # kg/mm^3 (7.85 g/cm^3)
LIB = {p[0]: p for p in PR.build()}


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def rot(axis, ang, v):
    axis = unit(axis)
    v = np.asarray(v, float)
    return v * math.cos(ang) + np.cross(axis, v) * math.sin(ang) + axis * np.dot(axis, v) * (1 - math.cos(ang))


def fmt(v):
    return repr(round(float(v), 12))


def p3(p):
    return f"({fmt(p[0])}, {fmt(p[1])}, {fmt(p[2])})"


def polyline(Q, bends):
    """The pieces (name, kind, data) of a curve3d polyline (spec/curves.md); bends: one radius per
    corner. Lines (a, b); arcs (centre, axis, r, theta, start)."""
    Q = [np.array(q, float) for q in Q]
    n = len(Q) - 1
    d = [unit(Q[k] - Q[k - 1]) for k in range(1, n + 1)]
    t = [0.0] * (n + 1)
    th = [0.0] * (n + 1)
    for k in range(1, n):
        th[k] = math.acos(max(-1.0, min(1.0, float(np.dot(d[k - 1], d[k])))))
        t[k] = bends[k - 1] * math.tan(th[k] / 2) if th[k] > 1e-9 else 0.0
    pieces = []
    for k in range(1, n + 1):
        a = Q[k - 1] + d[k - 1] * t[k - 1]
        b = Q[k] - d[k - 1] * t[k]
        if np.linalg.norm(b - a) > 1e-6:
            pieces.append((f"s{k}", "line", (a, b)))
        if k < n and th[k] > 1e-9:
            r = bends[k - 1]
            axis = unit(np.cross(d[k - 1], d[k]))
            p0 = Q[k] - d[k - 1] * t[k]
            centre = p0 + np.cross(axis, d[k - 1]) * r
            pieces.append((f"b{k}", "arc", (centre, axis, r, th[k], p0)))
    return pieces


# --- sections ---------------------------------------------------------------------------------------

def half_extents(shape, d):
    if shape in ("i", "channel", "rect_tube"):
        return d["b"] / 2, d["h"] / 2
    if shape == "angle":
        return d["b"] / 2, d["a"] / 2
    return d["d"] / 2, d["d"] / 2


ANCHORS = {"center": (0, 0), "top": (0, 1), "bottom": (0, -1), "left": (-1, 0), "right": (1, 0),
           "top_left": (-1, 1), "top_right": (1, 1), "bottom_left": (-1, -1), "bottom_right": (1, -1)}


class Section:
    """A profile placed by align=, rotate= and mirror (spec/weldments.md § Members, Placement)."""

    def __init__(self, designation, align="centroid", rotate=0.0, mirror=False):
        p = LIB[designation]
        self.designation = designation
        self.shape = p[3]
        self.dims, self.mpl = PR.in_mm(p)
        self.loops = PR.section(self.shape, self.dims)
        self.A, self.c = PR.props(self.loops)
        assert abs(self.A - PR.closed_area(self.shape, self.dims)) < 1e-9 * self.A
        hx, hy = half_extents(self.shape, self.dims)
        if align == "centroid":
            self.k = np.array(self.c)
        else:
            a = ANCHORS[align]
            self.k = np.array([a[0] * hx, a[1] * hy])
        self.rot = rotate
        self.mir = mirror

    def M(self):
        return np.diag([-1.0, 1.0]) if self.mir else np.eye(2)

    def R(self):
        c, s = math.cos(self.rot), math.sin(self.rot)
        return np.array([[c, -s], [s, c]])

    def q(self, uv):
        return self.R() @ (self.M() @ (np.asarray(uv, float) - self.k))

    def support_q(self, w2):
        """max over the placed section of q . w2."""
        wb = self.M() @ (self.R().T @ np.asarray(w2, float))
        return PR.support(self.loops, (wb[0], wb[1])) - float(self.k @ wb)

    def qc(self):
        return self.q(self.c)

    def loops_q(self, loops=None):
        """The section's loops in q coordinates, as ('L', a, b), ('A', a, mid, b), ('C', centre, r)."""
        out = []
        for loop in (loops if loops is not None else self.loops):
            lq = []
            for s in loop:
                if s[0] == "L":
                    lq.append(("L", self.q(s[1]), self.q(s[2])))
                elif s[0] == "A":
                    c, r, a0, a1 = s[1], s[2], s[3], s[4]
                    pts = [np.array(c) + r * np.array([math.cos(a), math.sin(a)]) for a in (a0, (a0 + a1) / 2, a1)]
                    lq.append(("A",) + tuple(self.q(pt) for pt in pts))
                else:
                    lq.append(("C", self.q(s[1]), s[2]))
            out.append(lq)
        return out


# --- members ----------------------------------------------------------------------------------------

class Seg:
    """One segment of a member: one body."""

    def __init__(self, member, element, body, kind, data):
        self.member, self.element, self.body, self.kind = member, element, body, kind
        if kind == "line":
            self.a, self.b = np.asarray(data[0], float), np.asarray(data[1], float)
        else:
            self.centre, self.axis, self.r, self.theta, self.a = data
            self.centre, self.axis, self.a = (np.asarray(v, float) for v in (self.centre, self.axis, self.a))
            self.b = self.centre + rot(self.axis, self.theta, self.a - self.centre)
        self.ends = [None, None]      # (point, n): keep (X - point) . n >= 0
        self.copes = []               # (point on T's line, t_T, outer radius)
        self.cope_removed = 0.0
        self.cope_depth = None        # the lowest point of a coped end above its plane

    def point(self, end):
        return self.a if end == 0 else self.b

    def tangent(self, end):
        if self.kind == "line":
            return unit(self.b - self.a)
        v = (self.a if end == 0 else self.b) - self.centre
        return unit(np.cross(self.axis, v))

    def reverse(self):
        if self.kind == "line":
            self.a, self.b = self.b, self.a
        else:
            self.a, self.b = self.b, self.a
            self.axis = -self.axis


class Member:
    def __init__(self, name, designation, elements, ref, align="centroid", rotate=0.0, mirror=False):
        """elements: list of (element name, body suffix, kind, data); ref: the start frame's
        reference ('sketch', normal) or ('curve', None)."""
        self.name = name
        self.sec = Section(designation, align, rotate * DEG, mirror)
        self.segs = [Seg(self, el, f"{name}.{suffix}", kind, data) for el, suffix, kind, data in elements]
        # orient the chain
        if len(self.segs) > 1:
            s0, s1 = self.segs[0], self.segs[1]
            if not (close(s0.b, s1.a) or close(s0.b, s1.b)):
                s0.reverse()
            for i in range(1, len(self.segs)):
                if not close(self.segs[i - 1].b, self.segs[i].a):
                    self.segs[i].reverse()
                assert close(self.segs[i - 1].b, self.segs[i].a), (name, i)
        self.closed = len(self.segs) > 1 and close(self.segs[-1].b, self.segs[0].a)
        # the frame at the start, carried rotation-minimizing
        t = self.segs[0].tangent(0)
        if ref[0] == "sketch":
            r = np.asarray(ref[1], float)
        else:
            r = np.array([0, 0, 1.0]) if abs(abs(t[2]) - 1) > 1e-9 else np.array([0, 1.0, 0])
        y = unit(r - np.dot(r, t) * t)
        x = np.cross(y, t)
        for s in self.segs:
            if ref[0] == "sketch":
                # a plane path: y stays the sketch's normal, x left of the path at every segment
                x = np.cross(y, s.tangent(0))
            s.x, s.y = x, y
            if s.kind == "arc":
                x, y = rot(s.axis, s.theta, x), rot(s.axis, s.theta, y)
        # default end planes: free ends square, joints mitered
        n = len(self.segs)
        for i, s in enumerate(self.segs):
            s.ends[0] = (s.a, s.tangent(0))
            s.ends[1] = (s.b, -s.tangent(1))
        joints = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if self.closed else [])
        for i, j in joints:
            miter(self.segs[i], self.segs[j], 0.0)

    def seg(self, element=None):
        if element is None:
            assert len(self.segs) == 1
            return self.segs[0]
        return next(s for s in self.segs if s.body == f"{self.name}.{element}")


def close(p, q):
    return np.linalg.norm(np.asarray(p) - np.asarray(q)) < 1e-6


def common_end(A, B):
    for ea in (0, 1):
        for eb in (0, 1):
            if close(A.point(ea), B.point(eb)):
                return ea, eb
    raise AssertionError("no common end")


def into(s, end):
    """Unit direction from an end into the segment."""
    return s.tangent(end) if end == 0 else -s.tangent(end)


def miter(A, B, gap):
    ea, eb = common_end(A, B)
    P = A.point(ea)
    dA, dB = into(A, ea), into(B, eb)
    n = unit(dA - dB)
    if A.kind == "arc" or B.kind == "arc":
        assert np.linalg.norm(dA + dB) < 1e-9, "an arc's joint must be tangent"
    A.ends[ea] = (P + n * gap / 2, n)
    B.ends[eb] = (P - n * gap / 2, -n)


def support3(s, w):
    """Support of the segment's placed section in a 3D direction w normal to its line."""
    return s.member.sec.support_q((float(np.dot(w, s.x)), float(np.dot(w, s.y))))


def butt(T, B, gap):
    eT, eB = common_end(T, B)
    P = T.point(eT)
    dT, dB = into(T, eT), into(B, eB)
    assert abs(np.dot(dT, dB)) < 1e-9 and T.kind == B.kind == "line"
    e = support3(B, -dT)
    T.ends[eT] = (P - e * dT, dT)
    h = support3(T, dB)
    B.ends[eB] = (P + (h + gap) * dB, dB)


def line_dist(p, a, t):
    v = np.asarray(p) - a
    return np.linalg.norm(v - np.dot(v, t) * t)


def trim_to_segment(S, T, gap=0.0, cope=False):
    tT = T.tangent(0)
    da, db = line_dist(S.a, T.a, tT), line_dist(S.b, T.a, tT)
    assert abs(da - db) > 1e-6
    end = 0 if da < db else 1
    d = into(S, end)
    n = d - np.dot(d, tT) * tT
    assert np.linalg.norm(n) > 1e-9
    n = unit(n)
    if not cope:
        h = support3(T, n)
        S.ends[end] = (T.a + (h + gap) * n, n)
    else:
        S.ends[end] = (T.a.copy(), n)
        S.copes.append((T, end))
    return end


def trim_to_plane(S, Q, m, gap=0.0):
    m = unit(m)
    da, db = abs(np.dot(S.a - Q, m)), abs(np.dot(S.b - Q, m))
    assert abs(da - db) > 1e-6
    end = 0 if da < db else 1
    other = S.point(1 - end)
    sign = 1.0 if np.dot(other - Q, m) > 0 else -1.0
    n = sign * m
    S.ends[end] = (Q + gap * n, n)
    return end


# --- measures ---------------------------------------------------------------------------------------

def straight_measures(s):
    """(volume, cut length, angles) of a straight body."""
    t = s.tangent(0)
    sec = s.member.sec

    def alpha_beta(plane):
        P, n = plane
        nt = float(np.dot(n, t))
        return float(np.dot(n, P - s.a)) / nt, n / nt

    (a0, b0), (a1, b1) = alpha_beta(s.ends[0]), alpha_beta(s.ends[1])

    def qdir(v):
        return np.array([np.dot(v, s.x), np.dot(v, s.y)])

    qc = sec.qc()
    # s(q) = alpha - beta . q (q the placed section point, in the frame)
    s0c = a0 - float(qdir(b0) @ qc)
    s1c = a1 - float(qdir(b1) @ qc)
    vol = sec.A * (s1c - s0c)
    # the end cuts must not meet in the section: (a1 - a0) - max (b1 - b0) . q > 0
    gap_min = (a1 - a0) - sec.support_q(qdir(b1 - b0))
    assert gap_min > 1e-6, (s.body, gap_min)
    smax = a1 + sec.support_q(-qdir(b1))
    smin = a0 - sec.support_q(qdir(b0))
    for T, end in s.copes:
        rem, low = cope(s, T, end)
        vol -= rem
        if end == 0:
            smin = low
        else:
            smax = low
    length = smax - smin
    angles = sorted((math.degrees(math.atan2(float(np.linalg.norm(np.cross(n, t))), abs(float(np.dot(n, t)))))
                     for _, n in s.ends), reverse=True)
    return vol, length, angles


def gauss(f, a, b, n=64):
    x, w = np.polynomial.legendre.leggauss(n)
    return sum(wi * f((b - a) / 2 * xi + (a + b) / 2) for xi, wi in zip(x, w)) * (b - a) / 2


def cope(s, T, end):
    """Removed volume and the coped end's position along t, for a round tube coped onto a round tube
    whose line crosses s's line at right angles (the cases' use)."""
    sec, tsec = s.member.sec, T.member.sec
    assert sec.shape == tsec.shape == "round_tube"
    t = s.tangent(0)
    tT = T.tangent(0)
    assert abs(np.dot(t, tT)) < 1e-9
    RT = tsec.dims["d"] / 2
    Ro, Ri = sec.dims["d"] / 2, sec.dims["d"] / 2 - sec.dims["t"]
    # s's section centre must lie on s's line (centroid alignment) and T's on T's line
    assert np.linalg.norm(sec.qc()) < 1e-9 and np.linalg.norm(tsec.qc()) < 1e-9
    w = np.cross(t, tT)
    assert line_dist(s.a, T.a, tT) < 1e9 and abs(np.dot(s.a - T.a, w)) < 1e-9  # the lines meet

    def disk(R):
        # int over the disk of radius R of sqrt(RT^2 - y^2), y = R sin(phi)
        return gauss(lambda ph: 2 * R * math.cos(ph) * math.sqrt(RT * RT - (R * math.sin(ph)) ** 2)
                     * R * math.cos(ph), -PI / 2, PI / 2)

    removed = disk(Ro) - disk(Ri)
    # the end's lowest point: where the outer wall meets T's surface, sqrt(RT^2 - Ro^2) above the plane
    P, n = s.ends[end]
    lowest = math.sqrt(RT * RT - Ro * Ro)
    base = float(np.dot(P - s.a, t))
    pos = base + (lowest if end == 0 else -lowest)
    return removed, pos


def arc_measures(s):
    sec = s.member.sec
    qc = sec.qc()
    c3 = s.a + qc[0] * s.x + qc[1] * s.y - s.centre
    Rc = np.linalg.norm(c3 - np.dot(c3, s.axis) * s.axis)
    for e in (0, 1):
        P, n = s.ends[e]
        assert np.linalg.norm(np.cross(n, s.tangent(e))) < 1e-9, "an arc's end must be square"
    return sec.A * s.theta * Rc, s.r * s.theta, [0.0, 0.0]


# --- gussets and end caps ---------------------------------------------------------------------------

class Gusset:
    def __init__(self, name, S1, S2, size, th, chamfer=0.0, offset=0.0):
        e1, e2 = common_point(S1, S2)
        self.name = name
        P = e1
        d1 = far_dir(S1, P)
        d2 = far_dir(S2, P)
        assert abs(np.dot(d1, d2)) < 1e-9
        h1 = support3(S1, d2)
        h2 = support3(S2, d1)
        Q = P + h2 * d1 + h1 * d2
        self.n = np.cross(d1, d2)
        c = chamfer
        pts = [Q + c * d1, Q + size * d1, Q + size * d2] + ([Q + c * d2] if c > 0 else [])
        if c == 0:
            pts = [Q, Q + size * d1, Q + size * d2]
        self.pts = [p + (offset - th / 2) * self.n for p in pts]
        self.th = th
        self.size, self.chamfer = size, chamfer
        self.volume = th * (size * size - c * c) / 2


def common_point(S1, S2):
    """The point where two straight segments' lines meet."""
    t1, t2 = S1.tangent(0), S2.tangent(0)
    # solve a1 + x t1 = a2 + y t2
    A = np.array([t1, -t2]).T
    sol, *_ = np.linalg.lstsq(A, S2.a - S1.a, rcond=None)
    p = S1.a + sol[0] * t1
    assert np.linalg.norm(p - (S2.a + sol[1] * t2)) < 1e-9
    return p, p


def far_dir(S, P):
    da, db = np.linalg.norm(S.a - P), np.linalg.norm(S.b - P)
    assert abs(da - db) > 1e-6
    return unit((S.a if da > db else S.b) - P)


class EndCap:
    def __init__(self, name, S, end, th, inset=0.0):
        self.name = name
        P, n = S.ends[end]
        t = S.tangent(end)
        assert np.linalg.norm(np.cross(n, t)) < 1e-9 and not S.copes, "the end must be square"
        sec = S.member.sec
        d = sec.dims
        if sec.shape == "round_tube":
            loops = [[("C", (0.0, 0.0), d["d"] / 2 - inset, 1)]]
            area = PI / 4 * (d["d"] - 2 * inset) ** 2
        elif sec.shape == "rect_tube":
            r = max(d["ro"] - inset, 0.0)
            loops = [PR.rounded_rect(d["b"] - 2 * inset, d["h"] - 2 * inset, r)]
            area = (d["b"] - 2 * inset) * (d["h"] - 2 * inset) - (4 - PI) * r * r
        else:
            assert inset == 0
            loops = [sec.loops[0]]
            area = sec.A
        assert abs(PR.props(loops)[0] - area) < 1e-9 * area
        self.loops_q = sec.loops_q(loops)
        # the plate: from the end plane outward (against n), th thick
        axis_pt = S.point(end)
        s_end = float(np.dot(P - axis_pt, n))  # the end plane is normal to t: offset along it
        self.origin = axis_pt + s_end * n
        self.out = -n
        self.x, self.y = S.x, S.y
        self.th, self.inset, self.profile = th, inset, sec.designation
        self.volume = area * th


# --- the build123d model ----------------------------------------------------------------------------

REF_HELPERS = """\
def face3(loops):
    ws = []
    for loop in loops:
        es = []
        for s in loop:
            if s[0] == 'L':
                es.append(Line(s[1], s[2]))
            elif s[0] == 'A':
                es.append(ThreePointArc(s[1], s[2], s[3]))
            else:
                es.append(Edge.make_circle(s[2], Plane(origin=s[1], z_dir=s[3])))
        ws.append(Wire(es))
    return Face(ws[0], ws[1:])


def halfspace(shape, P, n):
    return split(shape, bisect_by=Plane(origin=P, z_dir=n), keep=Keep.TOP)


parts = []
"""


def loops3(loops_q, origin, x, y):
    t = np.cross(x, y)
    out = []
    for lq in loops_q:
        l3 = []
        for s in lq:
            if s[0] == "C":
                c = origin + s[1][0] * x + s[1][1] * y
                l3.append(f"('C', {p3(c)}, {fmt(s[2])}, {p3(t)})")
            else:
                pts = [origin + q[0] * x + q[1] * y for q in s[1:]]
                l3.append(f"('{s[0]}', " + ", ".join(p3(p) for p in pts) + ")")
        out.append("[" + ", ".join(l3) + "]")
    return "[" + ", ".join(out) + "]"


def ref_seg(s):
    sec = s.member.sec
    lq = sec.loops_q()
    if s.kind == "arc":
        code = (f"_f = face3({loops3(lq, s.a, s.x, s.y)})\n"
                f"parts.append(revolve(_f, axis=Axis({p3(s.centre)}, {p3(s.axis)}), "
                f"revolution_arc={fmt(math.degrees(s.theta))}))\n")
        return code
    t = s.tangent(0)
    L = float(np.linalg.norm(s.b - s.a))
    lo, hi = -L - 200.0, 2 * L + 200.0
    o = s.a + lo * t
    code = f"_f = face3({loops3(lq, o, s.x, s.y)})\n_b = extrude(_f, amount={fmt(hi - lo)}, dir={p3(t)})\n"
    for P, n in s.ends:
        code += f"_b = halfspace(_b, {p3(P)}, {p3(n)})\n"
    for T, _ in s.copes:
        R = T.member.sec.dims["d"] / 2
        tT = T.tangent(0)
        code += (f"_b = _b - Solid.make_cylinder({fmt(R)}, 4000, Plane(origin={p3(T.a - 2000 * tT)}, "
                 f"z_dir={p3(tT)}))\n")
    code += "parts.append(_b)\n"
    return code


def measure_seg(s):
    """The body of a segment, from its section."""
    sec = P3.Profile(s.member.sec.loops_q())
    if s.kind == "arc":
        return P3.sector(sec, s.a, s.x, s.y, s.centre, s.axis, s.theta)
    t = s.tangent(0)
    ends = [P3.level(s.a, s.x, s.y, t, P, n) for P, n in s.ends]
    for T, end in s.copes:
        ends[end] = P3.on_tube(s.a, s.x, s.y, t, T.a, T.tangent(0), T.member.sec.dims["d"] / 2, 1 - 2 * end)
    return P3.prism(sec, s.a, s.x, s.y, *ends)


def measure_gusset(g):
    x = unit(g.pts[1] - g.pts[0])
    y = np.cross(g.n, x)
    q = [((p - g.pts[0]) @ x, (p - g.pts[0]) @ y) for p in g.pts]
    return P3.slab(P3.Profile([[("L", a, b) for a, b in zip(q, q[1:] + q[:1])]]), g.pts[0], x, y, g.th)


def measure_cap(c):
    return P3.slab(P3.Profile(c.loops_q), c.origin, c.x, c.y, c.th if np.cross(c.x, c.y) @ c.out > 0 else -c.th)


def ref_gusset(g):
    pts = ", ".join(p3(p) for p in g.pts)
    return (f"_f = Face(Wire.make_polygon([Vector(*p) for p in [{pts}]], close=True))\n"
            f"parts.append(extrude(_f, amount={fmt(g.th)}, dir={p3(g.n)}))\n")


def ref_cap(c):
    return (f"_f = face3({loops3(c.loops_q, c.origin, c.x, c.y)})\n"
            f"parts.append(extrude(_f, amount={fmt(c.th)}, dir={p3(c.out)}))\n")


# --- the cut list -----------------------------------------------------------------------------------

def piece_member(s, extra_volume=0.0):
    if s.kind == "line":
        vol, length, angles = straight_measures(s)
        radius = None
    else:
        vol, length, angles = arc_measures(s)
        radius = s.r
    vol -= extra_volume
    return {"kind": "member", "description": s.member.sec.designation, "profile": s.member.sec.designation,
            "length_mm": length, "angles_deg": angles, "radius_mm": radius, "thickness_mm": None,
            "size_mm": None, "chamfer_mm": None, "inset_mm": None, "mass_kg": vol * RHO, "_volume": vol,
            "_body": s.body}


def piece_gusset(g):
    return {"kind": "gusset", "description": "gusset", "profile": None, "length_mm": None, "angles_deg": None,
            "radius_mm": None, "thickness_mm": g.th, "size_mm": g.size, "chamfer_mm": g.chamfer,
            "inset_mm": None, "mass_kg": g.volume * RHO, "_volume": g.volume, "_body": g.name}


def piece_cap(c):
    return {"kind": "end_cap", "description": "end cap", "profile": c.profile, "length_mm": None,
            "angles_deg": None, "radius_mm": None, "thickness_mm": c.th, "size_mm": None, "chamfer_mm": None,
            "inset_mm": c.inset, "mass_kg": c.volume * RHO, "_volume": c.volume, "_body": c.name}


FIELDS = ["kind", "description", "profile", "length_mm", "angles_deg", "radius_mm", "thickness_mm", "size_mm",
          "chamfer_mm", "inset_mm", "mass_kg"]


def same(a, b):
    for f in FIELDS:
        x, y = a[f], b[f]
        if x is None or y is None or isinstance(x, str):
            if x != y:
                return False
        elif f == "angles_deg":
            if any(abs(p - q) > 1e-9 for p, q in zip(x, y)):
                return False
        elif f == "mass_kg":
            if abs(x - y) > 1e-9 * max(abs(x), abs(y)):
                return False
        elif abs(x - y) > 1e-6:
            return False
    return True


def cut_list(pieces):
    lines = []
    for p in pieces:
        for ln in lines:
            if same(ln, p):
                ln["quantity"] += 1
                ln["bodies"].append(p["_body"])
                break
        else:
            ln = {k: p[k] for k in FIELDS}
            ln["quantity"] = 1
            ln["bodies"] = [p["_body"]]
            lines.append(ln)
    out = []
    for ln in lines:
        out.append({"kind": ln["kind"], "description": ln["description"], "profile": ln["profile"],
                    "quantity": ln["quantity"], "length_mm": ln["length_mm"], "angles_deg": ln["angles_deg"],
                    "radius_mm": ln["radius_mm"], "thickness_mm": ln["thickness_mm"], "size_mm": ln["size_mm"],
                    "chamfer_mm": ln["chamfer_mm"], "inset_mm": ln["inset_mm"], "mass_kg": ln["mass_kg"],
                    "bodies": ln["bodies"]})
    return out


def check_listed_mass(s, piece):
    """A member's mass against the library's mass per length times its centroid length."""
    sec = s.member.sec
    lc = piece["_volume"] / sec.A
    listed = sec.mpl * lc / 1000
    assert abs(piece["mass_kg"] - listed) < 0.02 * listed, (s.body, piece["mass_kg"], listed)


# --- writing ----------------------------------------------------------------------------------------

def bundle_toml(name):
    return f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n'


def emit(name, source, note, volume, ref, solids, extra, m):
    code = REF_HELPERS + ref + "shape = Compound(children=parts)\n"
    got = run_reference(code)
    if abs(got["volume_mm3"] - volume) > 1e-6 * volume:
        sys.exit(f"{name}: closed-form volume {volume} disagrees with build123d {got['volume_mm3']}")
    assert got["topology"]["solids"] == solids, (name, got["topology"])
    expected = {
        "note": note,
        "volume_mm3": got["volume_mm3"],
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": got["bbox_min_mm"],
        "bbox_max_mm": got["bbox_max_mm"],
        "topology": {"solids": solids},
    }
    assert abs(m.volume - volume) < 1e-9 * volume, (name, m.volume, volume)
    settle(name, expected, m.volume, m.area, m.centre, m.lo, m.hi)
    expected.update(extra)
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"), bundle_toml(name))
    write(os.path.join(d, "parts", f"{name}.pdlprt"), source)
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    write(os.path.join(d, "reference.py"), REF_HEAD + code + "\n" + REF_TAIL)
    print("wrote", name)


def part(name, title, body):
    return f'pardl 0.2\n\npart {name} "{title}" {{\n  material "S235" density=7.85 g/cm^3\n{body}}}\n'


def finish(name, title, body, note, segs, others=(), extra_ref="", extra_volume=0.0, welds=None,
           removed=None, solids=None, extra_measure=None):
    """Builds the expected values of a case from its bodies: segments, then gussets and caps."""
    removed = removed or {}
    pieces, ref, vol = [], "", 0.0
    m = extra_measure or P3.Measure()
    for s in segs:
        p = piece_member(s, removed.get(s.body, 0.0))
        check_listed_mass(s, p) if s.body not in removed else None
        pieces.append(p)
        ref += ref_seg(s)
        m += measure_seg(s)
        vol += p["_volume"]
    for o in others:
        if isinstance(o, Gusset):
            pieces.append(piece_gusset(o))
            ref += ref_gusset(o)
            m += measure_gusset(o)
        else:
            pieces.append(piece_cap(o))
            ref += ref_cap(o)
            m += measure_cap(o)
        vol += o.volume
    ref += extra_ref
    vol += extra_volume
    extra = {"cut_list": cut_list(pieces)}
    if welds is not None:
        extra["welds"] = welds
    nsol = solids if solids is not None else len(segs) + len(others)
    emit(name, part(name, title, body), note, vol, ref, nsol, extra, m)
    return extra["cut_list"]


# --- cases ------------------------------------------------------------------------------------------

def sketch_line(name, a, b):
    return (name, name.split(".")[-1], "line", (np.array([a[0], a[1], 0.0]), np.array([b[0], b[1], 0.0])))


def rect_segments(sk, ent, x0, y0, w, h):
    p = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    names = ["bottom", "right", "top", "left"]
    return [(f"{sk}.{ent}.{n}", n, "line", (np.array([*p[i], 0.0]), np.array([*p[(i + 1) % 4], 0.0])))
            for i, n in enumerate(names)]


XY = ("sketch", (0, 0, 1.0))
CURVE = ("curve", None)


def curve_elements(curve, points, bend=None):
    pieces = polyline([np.array(p, float) for p in points], bend or [])
    if len(pieces) == 1:
        nm, kind, data = pieces[0]
        return [(curve, curve, kind, data if kind == "line" else data)]
    out = []
    for nm, kind, data in pieces:
        if kind == "line":
            out.append((f"{curve}.{nm}", nm, "line", data))
        else:
            centre, axis, r, th, p0 = data
            out.append((f"{curve}.{nm}", nm, "arc", (centre, axis, r, th, p0)))
    return out


def fix_arc(el):
    """gen_curves' arc data (centre, axis, r, theta, p0) is what Seg takes."""
    return el


def wm_frame():
    m = Member("rails", "EN 10219 SHS 50x50x4", rect_segments("outline", "r", 0, 0, 600, 400), XY,
               align="top_left")
    body = """  weldment
  sketch outline on plane.XY {
    rect r corner=(0 mm, 0 mm) w=600 mm h=400 mm
  }
  member rails profile="EN 10219 SHS 50x50x4" path=outline.r align=top_left
"""
    cl = finish("wm_frame", "SHS frame with mitered corners", body,
                "The gate: a rectangle of EN 10219 SHS 50x50x4 around a 600 x 400 mm outline (its outer edge, "
                "top at z = 0), the four corners mitered at 45 deg by default. Cut lengths long point to long "
                "point 600 and 400 mm; masses are the area times the centroid's length (550 and 350 mm) times "
                "7850 kg/m^3.", m.segs)
    sec = m.sec
    assert abs(cl[0]["length_mm"] - 600) < 1e-9 and abs(cl[1]["length_mm"] - 400) < 1e-9
    assert abs(cl[0]["mass_kg"] - sec.A * 550 * RHO) < 1e-12 and cl[0]["quantity"] == 2
    assert cl[0]["angles_deg"] == [45.0, 45.0] or abs(cl[0]["angles_deg"][0] - 45) < 1e-9


def wm_profiles():
    specs = [("ipe", "IPE 100", {}, (0, 0), (500, 0)),
             ("upe", "UPE 100", {"align": "bottom_left", "rotate": 90.0}, (0, 300), (500, 300)),
             ("ang", "L 50x50x5", {"align": "top_right", "mirror": True}, (0, 600), (0, 1100)),
             ("chs", "EN 10219 CHS 48.3x3.2", {}, (300, 600), (600, 900)),
             ("w", "W8x31", {"align": "center", "rotate": 30.0}, (800, 0), (800, 600)),
             ("hss", "HSS4x2x1/4", {"align": "left"}, (1200, 600), (1200, 0)),
             ("shs", "EN 10210 SHS 50x50x4", {"align": "bottom", "rotate": -45.0}, (1500, 0), (1900, 400))]
    lines, members, segs = [], [], []
    for i, (nm, des, kw, a, b) in enumerate(specs):
        lines.append(f"    line l{i + 1} start=({a[0]} mm, {a[1]} mm) end=({b[0]} mm, {b[1]} mm)\n")
        m = Member(nm, des, [sketch_line(f"s.l{i + 1}", a, b)], XY, **kw)
        args = ""
        if "align" in kw:
            args += f" align={kw['align']}"
        if "rotate" in kw:
            args += f" rotate={PR.num(kw['rotate'])} deg"
        if kw.get("mirror"):
            args += " mirror"
        members.append(f'  member {nm} profile="{des}" path=s.l{i + 1}{args}\n')
        segs += m.segs
    body = "  weldment\n  sketch s on plane.XY {\n" + "".join(lines) + "  }\n" + "".join(members)
    finish("wm_profiles", "One member of every shape", body,
           "One member per shape of the standard profile library (I, channel, angle, round and rectangular "
           "tubes, metric and inch), along lines of one sketch in several directions, placed by align=, "
           "rotate= and mirror; free ends square. Each volume is the section's area times the length.",
           segs)


def wm_butt():
    ma = Member("ma", "EN 10219 SHS 50x50x4", [sketch_line("s.a", (0, 0), (500, 0))], XY)
    mb = Member("mb", "EN 10219 SHS 50x50x4", [sketch_line("s.b", (0, 0), (0, 300))], XY)
    butt(mb.seg(), ma.seg(), 1.0)
    mc = Member("mc", "EN 10219 RHS 100x50x4", [sketch_line("s.c", (600, 0), (900, 0))], XY, align="bottom")
    md = Member("md", "EN 10219 RHS 100x50x4", [sketch_line("s.d", (900, 0), (900, 300))], XY, align="bottom")
    miter(mc.seg(), md.seg(), 2.0)
    body = """  weldment
  sketch s on plane.XY {
    line a start=(0 mm, 0 mm) end=(500 mm, 0 mm)
    line b start=(0 mm, 0 mm) end=(0 mm, 300 mm)
    line c start=(600 mm, 0 mm) end=(900 mm, 0 mm)
    line d start=(900 mm, 0 mm) end=(900 mm, 300 mm)
  }
  member ma profile="EN 10219 SHS 50x50x4" path=s.a
  member mb profile="EN 10219 SHS 50x50x4" path=s.b
  member mc profile="EN 10219 RHS 100x50x4" path=s.c align=bottom
  member md profile="EN 10219 RHS 100x50x4" path=s.d align=bottom
  corner c1 members=[ma, mb] type=butt through=mb gap=1 mm
  corner c2 members=[mc, md] type=miter gap=2 mm
"""
    cl = finish("wm_butt", "Butt and mitered corners with gaps", body,
                "A butt corner: mb runs through, extended 25 mm past the corner to cover ma, which stops 1 mm "
                "short of mb's face (474 mm); a miter corner of two RHS with a 2 mm gap, each 1 mm from the "
                "miter plane.", ma.segs + mb.segs + mc.segs + md.segs)
    assert abs(cl[0]["length_mm"] - 474) < 1e-9 and abs(cl[1]["length_mm"] - 325) < 1e-9


def wm_trim():
    rail = Member("rail", "EN 10219 SHS 80x80x5", [sketch_line("s.l1", (0, 0), (1000, 0))], XY)
    posts = []
    for i, x in enumerate((100, 900, 500)):
        z1 = 0 if i < 2 else 100
        el = curve_elements(f"c{i + 1}", [(x, 0, 300), (x, 0, z1)])
        posts.append(Member(f"p{i + 1}", "EN 10219 SHS 50x50x4", el, CURVE))
    T = rail.seg()
    trim_to_segment(posts[0].seg(), T)
    trim_to_segment(posts[1].seg(), T)
    trim_to_plane(posts[2].seg(), np.zeros(3), (0, 0, 1), gap=40.0)
    for p in posts:
        trim_to_plane(p.seg(), np.array([0, 0, 250.0]), (0, 0, 1))
    # the hole through the rail's top and bottom walls (flat there): two discs of the walls
    r_h, t_w = 6.0, 5.0
    hole_vol = 2 * PI * r_h * r_h * t_w
    body = """  weldment
  sketch s on plane.XY {
    line l1 start=(0 mm, 0 mm) end=(1000 mm, 0 mm)
  }
  plane cut_top from=plane.XY offset=250 mm
  curve3d c1 polyline points=[(100 mm, 0 mm, 300 mm), (100 mm, 0 mm, 0 mm)]
  curve3d c2 polyline points=[(900 mm, 0 mm, 300 mm), (900 mm, 0 mm, 0 mm)]
  curve3d c3 polyline points=[(500 mm, 0 mm, 300 mm), (500 mm, 0 mm, 100 mm)]
  member rail profile="EN 10219 SHS 80x80x5" path=s.l1
  member p1 profile="EN 10219 SHS 50x50x4" path=c1
  member p2 profile="EN 10219 SHS 50x50x4" path=c2
  member p3 profile="EN 10219 SHS 50x50x4" path=c3
  trim t1 members=[p1, p2] to=rail
  trim t2 members=[p3] to=plane.XY gap=40 mm
  trim t3 members=[p1, p2, p3] to=cut_top
  hole h1 on=rail.top(s.l1) at=(700 mm, 0 mm) d=12 mm end=through_all
"""
    ref_hole = (f"parts[0] = parts[0] - Solid.make_cylinder({fmt(r_h)}, 400, Plane(origin=(700, 0, -200), "
                f"z_dir=(0, 0, 1)))\n")
    cl = finish("wm_trim", "Posts trimmed to a rail and to planes, a hole in the rail", body,
                "Three posts on a rail: two trimmed to the rail (they stop on its top face, z = 40 mm), one "
                "extended down to a plane 40 mm above plane.XY (gap=), all three cut at a datum plane at "
                "z = 250 mm; a 12 mm through hole in the rail goes through its top and bottom walls, so its "
                "mass is the profile's less two discs.", rail.segs + [p.seg() for p in posts],
                extra_ref=ref_hole, removed={"rail.l1": hole_vol},
                extra_measure=P3.Measure(-hole_vol, 4 * PI * r_h * t_w - 4 * PI * r_h ** 2, (-hole_vol * 700, 0, 0)))
    assert cl[1]["quantity"] == 3 and abs(cl[1]["length_mm"] - 210) < 1e-9


def wm_cope():
    T = Member("main", "EN 10219 CHS 60.3x3.2", [sketch_line("s.l1", (0, 0), (400, 0))], XY)
    B = Member("branch", "EN 10219 CHS 48.3x3.2", curve_elements("c1", [(200, 0, 300), (200, 0, 0)]), CURVE)
    trim_to_segment(B.seg(), T.seg(), cope=True)
    body = """  weldment
  sketch s on plane.XY {
    line l1 start=(0 mm, 0 mm) end=(400 mm, 0 mm)
  }
  curve3d c1 polyline points=[(200 mm, 0 mm, 300 mm), (200 mm, 0 mm, 0 mm)]
  member main profile="EN 10219 CHS 60.3x3.2" path=s.l1
  member branch profile="EN 10219 CHS 48.3x3.2" path=c1
  trim t1 members=[branch] to=main type=cope
"""
    cl = finish("wm_cope", "A round tube coped onto another", body,
                "A CHS 48.3 branch coped onto a CHS 60.3 main tube (a fish mouth): extended to the main tube's "
                "axis plane and less the main tube's outer cylinder. The removed volume is the integral over "
                "the branch's ring of the cylinder's height sqrt(R^2 - y^2); the cut length runs to where the "
                "outer wall meets the cylinder, sqrt(30.15^2 - 24.15^2) above the axis.",
                T.segs + B.segs)
    assert abs(cl[1]["length_mm"] - (300 - math.sqrt(30.15 ** 2 - 24.15 ** 2))) < 1e-9


def wm_arc():
    el = curve_elements("hoop", [(0, 0, 0), (400, 0, 0), (400, 0, 300)], [100.0])
    rail = Member("rail", "EN 10219 CHS 48.3x3.2", el, CURVE)
    arc = ("s.a", "a", "arc", ((0, 0, 0), (0, 0, 1), 300.0, PI / 2, (300, -600, 0)))
    # the sketch arc: centre (0, -600), from (300, -600) to (0, -300), counterclockwise
    arc = ("s.a", "a", "arc", ((0, -600, 0), (0, 0, 1), 300.0, PI / 2, (300, -600, 0)))
    bow = Member("bow", "EN 10219 SHS 50x50x4", [arc], XY, align="left")
    body = """  weldment
  sketch s on plane.XY {
    arc a center=(0 mm, -600 mm) start=(300 mm, -600 mm) end=(0 mm, -300 mm)
  }
  curve3d hoop polyline points=[(0 mm, 0 mm, 0 mm), (400 mm, 0 mm, 0 mm), (400 mm, 0 mm, 300 mm)] bend=100 mm
  member rail profile="EN 10219 CHS 48.3x3.2" path=hoop
  member bow profile="EN 10219 SHS 50x50x4" path=s.a align=left
"""
    cl = finish("wm_arc", "Members along a bent curve and a sketch arc", body,
                "A round tube along a polyline with one 100 mm bend: three bodies (rail.s1, rail.b1, rail.s2) "
                "joined square where they are tangent; an SHS rolled along a 300 mm sketch arc with its left "
                "side on the arc, so its centroid runs at 275 mm (Pappus) while its cut length is the arc's.",
                rail.segs + bow.segs)
    assert any(ln["radius_mm"] == 100.0 for ln in cl)


def wm_gusset_cap():
    h = Member("h", "EN 10219 SHS 50x50x4", curve_elements("ch", [(0, 0, 0), (500, 0, 0)]), CURVE)
    v = Member("v", "EN 10219 SHS 50x50x4", curve_elements("cv", [(0, 0, 0), (0, 0, 400)]), CURVE)
    i = Member("beam", "IPE 100", curve_elements("ci", [(200, 300, 0), (200, 600, 0)]), CURVE)
    butt(h.seg(), v.seg(), 0.0)
    g = Gusset("g1", h.seg(), v.seg(), 100.0, 6.0, chamfer=15.0)
    e1 = EndCap("e1", v.seg(), 1, 5.0, inset=2.0)
    e2 = EndCap("e2", h.seg(), 1, 5.0)
    e3 = EndCap("e3", i.seg(), 0, 10.0)
    body = """  weldment
  curve3d ch polyline points=[(0 mm, 0 mm, 0 mm), (500 mm, 0 mm, 0 mm)]
  curve3d cv polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 400 mm)]
  curve3d ci polyline points=[(200 mm, 300 mm, 0 mm), (200 mm, 600 mm, 0 mm)]
  member h profile="EN 10219 SHS 50x50x4" path=ch
  member v profile="EN 10219 SHS 50x50x4" path=cv
  member beam profile="IPE 100" path=ci
  corner c1 members=[h, v] type=butt
  gusset g1 between=[h, v] size=100 mm thickness=6 mm chamfer=15 mm
  end_cap e1 member=v end=end thickness=5 mm inset=2 mm
  end_cap e2 member=h end=end thickness=5 mm
  end_cap e3 member=beam end=start thickness=10 mm
"""
    finish("wm_gusset_cap", "A gusset and end caps", body,
           "A butt corner of two SHS (h runs through), a chamfered gusset in its inner corner on both faces, "
           "end caps on both tubes (one inset 2 mm, its corners rounded 6 mm) and on an IPE 100 (its outline). "
           "The gusset's volume is t (size^2 - c^2) / 2; a cap's is its outline's area times its thickness.",
           h.segs + v.segs + i.segs, others=[g, e1, e2, e3])


def bead_ring(B, s):
    """The bead of a fillet weld around a rect_tube's end standing on a flat face: (volume, path
    length, edge lengths, loops). The outer loop's corners are convex, the inner loop's concave."""
    d = B.member.sec.dims
    vol, path, lengths, loops = 0.0, 0.0, [], []
    for outer in (True, False):
        w, r = (d["b"], d["ro"]) if outer else (d["b"] - 2 * d["t"], d["ri"])
        flat = w - 2 * r
        rho = r + s / 3 if outer else r - s / 3
        vol += 4 * 0.5 * s * s * flat + 4 * 0.5 * s * s * (PI / 2) * rho
        path += 4 * flat + 4 * (PI / 2) * r
        lengths += [flat] * 4 + [(PI / 2) * r] * 4
        loops.append((w, r, 1 if outer else -1))
    return vol, path, lengths, loops


def bead_measure(xs, top, loops, s):
    """The same bead: a prism along each side and a quarter turn at each corner, which touch in the triangles."""
    m = P3.Measure()
    z = np.array([0, 0, 1.0])
    for w, r, sign in loops:
        tri = P3.Profile([[("L", (0, 0), (sign * s, 0)), ("L", (sign * s, 0), (0, s)), ("L", (0, s), (0, 0))]])
        for k in range(4):
            c, d = (rot(z, k * PI / 2, v) for v in ((1.0, 0, 0), (0, 1.0, 0)))
            at = np.array([xs, 0, top]) + c * w / 2
            # the section's plane is (c, z), whose normal c x z points along -d
            m += P3.slab(tri, at + d * (w / 2 - r), c, z, w - 2 * r)
            m += P3.sector(tri, at + d * (w / 2 - r), c, z, np.array([xs, 0, 0]) + (c + d) * (w / 2 - r), z, PI / 2)
            m = m.touching(2 * s * s / 2)
    return m


def bead_code(xs, top, loops, s):
    """build123d: per loop, a triangle extruded along each flat side and revolved about each corner's
    axis, turned four times about the tube's axis; all fused into one body."""
    code = "_bead = []\n"
    for w, r, sign in loops:
        x0 = xs + w / 2
        for y0, kind in ((-w / 2 + r, "side"), (w / 2 - r, "corner")):
            tri = [(x0, y0, top), (x0, y0, top + s), (x0 + sign * s, y0, top)]
            code += f"_t = Face(Wire.make_polygon([Vector(*p) for p in {[tuple(map(float, p)) for p in tri]}], close=True))\n"
            if kind == "side":
                code += f"_s = extrude(_t, amount={fmt(w - 2 * r)}, dir=(0, 1, 0))\n"
            else:
                code += (f"_s = revolve(_t, axis=Axis(({fmt(xs + w / 2 - r)}, {fmt(w / 2 - r)}, 0), (0, 0, 1)), "
                         f"revolution_arc=90)\n")
            code += (f"for _k in range(4):\n"
                     f"    _bead.append(_s.rotate(Axis(({fmt(xs)}, 0, 0), (0, 0, 1)), 90 * _k))\n")
    code += "parts.append(_bead[0].fuse(*_bead[1:]).clean())\n"
    return code


def wm_weld():
    t = Member("t", "EN 10219 SHS 100x100x5", [sketch_line("s.l1", (0, 0), (600, 0))], XY)
    b1 = Member("b1", "EN 10219 SHS 50x50x4", curve_elements("c1", [(300, 0, 300), (300, 0, 0)]), CURVE)
    b2 = Member("b2", "EN 10219 SHS 50x50x4", curve_elements("c2", [(100, 0, 300), (100, 0, 0)]), CURVE)
    trim_to_segment(b1.seg(), t.seg())
    trim_to_segment(b2.seg(), t.seg())
    s = 3.0
    bead_vol, path, lengths, loops = bead_ring(b1.seg(), s)
    welded2 = sum(math.floor((E - 10) / 30 + 1e-9) + 1 for E in lengths if E >= 10 - 1e-9) * 10
    th = s / math.sqrt(2)
    welds = [
        {"name": "w1", "type": "fillet", "size_mm": s, "throat_mm": th, "length_mm": path, "path_mm": path,
         "pitch_mm": None, "side": "arrow", "all_around": True, "field": False, "bead": True,
         "bead_volume_mm3": bead_vol, "between": ["b1.c1", "t.l1"]},
        {"name": "w2", "type": "fillet", "size_mm": s, "throat_mm": th, "length_mm": float(welded2),
         "path_mm": path, "pitch_mm": 30.0, "side": "both", "all_around": False, "field": True, "bead": False,
         "bead_volume_mm3": None, "between": ["b2.c2", "t.l1"]},
    ]
    body = """  weldment
  sketch s on plane.XY {
    line l1 start=(0 mm, 0 mm) end=(600 mm, 0 mm)
  }
  curve3d c1 polyline points=[(300 mm, 0 mm, 300 mm), (300 mm, 0 mm, 0 mm)]
  curve3d c2 polyline points=[(100 mm, 0 mm, 300 mm), (100 mm, 0 mm, 0 mm)]
  member t profile="EN 10219 SHS 100x100x5" path=s.l1
  member b1 profile="EN 10219 SHS 50x50x4" path=c1
  member b2 profile="EN 10219 SHS 50x50x4" path=c2
  trim t1 members=[b1, b2] to=t
  weld w1 between=[b1, t] type=fillet size=3 mm all_around bead
  weld w2 between=[b2, t] type=fillet size=3 mm length=10 mm pitch=30 mm side=both field
"""
    finish("wm_weld", "Welds between members, one with a bead", body,
           "Two SHS 50 posts trimmed onto an SHS 100 rail. w1 is an all-around 3 mm fillet weld with a bead: "
           "its common edges are the post's outer loop (convex corners, radius 8) and inner loop (concave, "
           "radius 4) on the rail's face; the bead's volume is 1/2 s^2 along each line and 1/2 s^2 (pi/2) rho "
           "on each corner (Pappus, rho = r + s/3 outside, r - s/3 inside). w2 is intermittent (10 mm every "
           "30 mm on each edge at least 10 mm long) without a bead. The bead is a body (w1), not in the cut "
           "list.", t.segs + b1.segs + b2.segs, extra_ref=bead_code(300.0, 50.0, loops, s),
           extra_volume=bead_vol, welds=welds, solids=5, extra_measure=bead_measure(300.0, 50.0, loops, s))


# --- the BOM case -----------------------------------------------------------------------------------

def wm_bom():
    m = Member("rails", "EN 10219 SHS 40x40x3", rect_segments("outline", "r", 0, 0, 400, 300), XY,
               align="top_left")
    v = [Member(f"leg{i}", "EN 10219 SHS 40x40x3", curve_elements(f"c{i}", [(x, y, 0), (x, y, -500)]), CURVE,
                align="top_left") for i, (x, y) in enumerate(((0, 0), (400, 300)), 1)]
    pieces = [piece_member(s) for s in m.segs] + [piece_member(x.seg()) for x in v]
    cl = cut_list(pieces)
    mass = sum(p["_volume"] for p in pieces) * RHO
    stand = """pardl 0.2

part stand "Stand" {
  material "S235" density=7.85 g/cm^3
  meta number="ST-1"
  weldment
  sketch outline on plane.XY {
    rect r corner=(0 mm, 0 mm) w=400 mm h=300 mm
  }
  curve3d c1 polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, -500 mm)]
  curve3d c2 polyline points=[(400 mm, 300 mm, 0 mm), (400 mm, 300 mm, -500 mm)]
  member rails profile="EN 10219 SHS 40x40x3" path=outline.r align=top_left
  member leg1 profile="EN 10219 SHS 40x40x3" path=c1 align=top_left
  member leg2 profile="EN 10219 SHS 40x40x3" path=c2 align=top_left
}
"""
    plate = """pardl 0.2

part plate "Top plate" {
  material "S235" density=7.85 g/cm^3
  meta number="PL-1"
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=400 mm h=300 mm
  }
  extrude body from s.r distance=5 mm
}
"""
    asm = """pardl 0.2

assembly wm_bom "Two stands with plates" {
  bom structure=indented columns=[item, number, description, quantity, mass, length]
  instance s1 = part("../parts/stand.pdlprt")
  instance s2 = part("../parts/stand.pdlprt") at=(600 mm, 0 mm, 0 mm)
  instance p1 = part("../parts/plate.pdlprt")
  instance p2 = part("../parts/plate.pdlprt") at=(600 mm, 0 mm, 0 mm)
  ground s1
  ground s2
  ground p1
  ground p2
}
"""
    plate_mass = 400 * 300 * 5 * RHO

    def child(i, ln):
        return {"item": i, "quantity": ln["quantity"], "kind": "made", "file": "parts/stand.pdlprt", "config": None,
                "overrides": {}, "mirrored": False, "machined": [], "number": None, "revision": None,
                "description": ln["description"], "material": "S235", "mass_kg": ln["mass_kg"],
                "length_mm": ln["length_mm"], "vendor": None, "vendor_number": None}

    def line(item, qty, file, number, desc, mass):
        return {"item": item, "quantity": qty, "kind": "made", "file": file, "config": None, "overrides": {},
                "mirrored": False, "machined": [], "number": number, "revision": None, "description": desc,
                "material": "S235", "mass_kg": mass, "length_mm": None, "vendor": None, "vendor_number": None}

    children = [child(i + 1, ln) for i, ln in enumerate(cl)]
    st = line(1, 2, "parts/stand.pdlprt", "ST-1", "Stand", mass)
    st["lines"] = children
    pl = line(2, 2, "parts/plate.pdlprt", "PL-1", "Top plate", plate_mass)
    cols = ["item", "number", "description", "quantity", "mass", "length"]
    flat_lines = []
    for i, c in enumerate(children):
        c2 = dict(c)
        c2["quantity"] = c["quantity"] * 2
        c2["item"] = i + 1
        flat_lines.append(c2)
    pl_flat = dict(pl)
    pl_flat["item"] = len(flat_lines) + 1
    flat_lines.append(pl_flat)
    # independent check: the flat quantities count the pieces of every placed stand
    assert sum(ln["quantity"] for ln in flat_lines[:-1]) == 2 * (len(m.segs) + 2)
    doc = {"format": "0.2", "assembly": "assemblies/wm_bom.pdlasm", "config": None, "numbering": "first_appearance",
           "columns": cols}
    ident = {"origin_mm": [0.0, 0.0, 0.0], "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "z": [0.0, 0.0, 1.0]}
    moved = dict(ident, origin_mm=[600.0, 0.0, 0.0])
    expected = {
        "note": "An assembly of two weldment stands and two plates. In the indented BOM the stand's line has its "
                "cut list as children (two 400 mm rails, two 300 mm rails, two legs; per stand), each with the "
                "stand's file, the profile as description and the cut length; in the flat BOM the stand is "
                "dissolved into those lines, twice as many.",
        "codes": [],
        "fails": False,
        "instances": {"s1": dict(ident, file="parts/stand.pdlprt", config=None),
                      "s2": dict(moved, file="parts/stand.pdlprt", config=None),
                      "p1": dict(ident, file="parts/plate.pdlprt", config=None),
                      "p2": dict(moved, file="parts/plate.pdlprt", config=None)},
        "joints": {},
        "active": [],
        "bom": {"default": {
            "indented": dict(doc, structure="indented", lines=[st, pl]),
            "flat": dict(doc, structure="flat", lines=flat_lines)}},
    }
    for k in ("indented", "flat"):
        d = expected["bom"]["default"][k]
        expected["bom"]["default"][k] = {"format": d["format"], "assembly": d["assembly"], "config": d["config"],
                                         "structure": d["structure"], "numbering": d["numbering"],
                                         "columns": d["columns"], "lines": d["lines"]}
    for key in expected["instances"]:
        i = expected["instances"][key]
        expected["instances"][key] = {"file": i["file"], "config": i["config"], "origin_mm": i["origin_mm"],
                                      "x": i["x"], "y": i["y"], "z": i["z"]}
    name = "wm_bom"
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "assemblies/{name}.pdlasm"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", "stand.pdlprt"), stand)
    write(os.path.join(d, "parts", "plate.pdlprt"), plate)
    write(os.path.join(d, "assemblies", f"{name}.pdlasm"), asm)
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    print("wrote", name)


# --- invalid cases ----------------------------------------------------------------------------------

def err(name, body, code, at, note, header="pardl 0.2"):
    """An invalid case; `at` is a piece of the line the diagnostic is reported on."""
    src = f'{header}\n\npart {name} "Invalid" {{\n{body}}}\n'
    hits = [i + 1 for i, ln in enumerate(src.split("\n")) if at in ln]
    assert len(hits) == 1, (name, at, hits)
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"), bundle_toml(name))
    write(os.path.join(d, "parts", f"{name}.pdlprt"), src)
    write(os.path.join(d, "expected.json"), json.dumps(
        {"codes": [code], "lines": [hits[0]], "fails": True, "note": note}, indent=2) + "\n")
    print("wrote", name)


SK = """  sketch s on plane.XY {
    line a start=(0 mm, 0 mm) end=(500 mm, 0 mm)
    line b start=(0 mm, 0 mm) end=(0 mm, 300 mm)
    line c start=(600 mm, 0 mm) end=(900 mm, 0 mm)
    arc d center=(0 mm, -600 mm) start=(300 mm, -600 mm) end=(0 mm, -300 mm)
    line e start=(0 mm, 500 mm) end=(20 mm, 500 mm)
    line f start=(20 mm, 500 mm) end=(20 mm, 800 mm)
    line g start=(0 mm, 0 mm) end=(300 mm, 300 mm)
  }
"""
SHS = 'profile="EN 10219 SHS 50x50x4"'
W = "  weldment\n" + SK


def errors():
    err("wm_err_statement", f"{W}  member ma {SHS} path=s.a\n  extrude e from s.a distance=5 mm\n",
        "E8101", "extrude e", "An extrude in a weldment part: only holes and cuts follow the members.")
    err("wm_err_order", f"{SK}  member ma {SHS} path=s.a\n  weldment\n", "E8101", "member ma",
        "A member before `weldment`.")
    err("wm_err_after_hole", f"{W}  member ma {SHS} path=s.a\n"
        "  hole h1 on=ma.top(s.a) at=(100 mm, 0 mm) d=10 mm end=through_all\n"
        f"  member mb {SHS} path=s.c\n", "E8101", "member mb", "A member after a hole.")
    err("wm_err_profile", f"{W}  member ma profile=\"EN 10219 SHS 55x55x4\" path=s.a\n", "E8102", "member ma",
        "A designation the standard profile library does not hold.")
    err("wm_err_library", f"  weldment profiles=\"missing.toml\"\n{SK}  member ma {SHS} path=s.a\n", "E8102",
        "weldment", "A profile library that does not exist.")
    err("wm_err_path", f"{W}  member ma {SHS} path=[s.a, s.c]\n", "E8103", "member ma",
        "Two lines that share no end point are no chain.")
    err("wm_err_sketches", f"{W}  sketch t on plane.XY {{\n    line a start=(900 mm, 0 mm) end=(900 mm, 50 mm)\n"
        f"  }}\n  member mc {SHS} path=[s.c, t.a]\n", "E8103", "member mc",
        "Elements of two sketches in one member.")
    err("wm_err_target", f"{W}  member ma {SHS} path=s.a\n  member arc {SHS} path=s.d\n"
        "  trim t1 members=[ma] to=arc\n", "E8104", "trim t1", "A trim to a circular segment.")
    err("wm_err_corner", f"{W}  member ma {SHS} path=s.a\n  member mc {SHS} path=s.c\n"
        "  corner c1 members=[ma, mc] type=miter\n", "E8105", "corner c1",
        "A corner of two segments without a common end.")
    err("wm_err_butt", f"{W}  member ma {SHS} path=s.a\n  member mg {SHS} path=s.g\n"
        "  corner c1 members=[ma, mg] type=butt\n", "E8105", "corner c1",
        "A butt corner of two segments at 45 deg.")
    err("wm_err_trim", f"{W}  member ma {SHS} path=s.a\n  member mc {SHS} path=s.c\n"
        "  trim t1 members=[mc] to=ma\n", "E8106", "trim t1", "A trim to a segment parallel to it.")
    err("wm_err_gusset", f"{W}  member ma {SHS} path=s.a\n  member mg {SHS} path=s.g\n"
        "  gusset g1 between=[ma, mg] size=60 mm thickness=6 mm\n", "E8107", "gusset g1",
        "A gusset between segments at 45 deg.")
    err("wm_err_end_cap", f"{W}  member mab {SHS} path=[s.a, s.b]\n"
        "  end_cap e1 member=mab.a end=end thickness=5 mm\n", "E8108", "end_cap e1",
        "An end cap on the mitered end of a member's first segment, where it meets b: the path runs "
        "from a's free end at (500, 0), so the mitered end is a's end.")
    err("wm_err_inset", f"{W}  member ma {SHS} path=s.a\n"
        "  end_cap e1 member=ma end=end thickness=5 mm inset=4 mm\n", "E8108", "end_cap e1",
        "An inset as large as the tube's wall.")
    err("wm_err_emptied", f"{W}  member mef {SHS} path=[s.e, s.f]\n", "E8109", "member mef",
        "A 20 mm segment of an SHS 50 mitered at 45 deg: the miter crosses the square start inside the "
        "section.")
    err("wm_err_weld", f"{W}  member ma {SHS} path=s.a\n  member mc {SHS} path=s.c\n"
        "  weld w1 between=[ma, mc] type=fillet size=3 mm\n", "E8110", "weld w1",
        "A weld between two members that do not touch.")
    err("wm_err_version", "  weldment\n", "E0001", "weldment",
        "`weldment` is a reserved word under a pardl 0.1 header.", header="pardl 0.1")


def main():
    wm_frame()
    wm_profiles()
    wm_butt()
    wm_trim()
    wm_cope()
    wm_arc()
    wm_gusset_cap()
    wm_weld()
    wm_bom()
    errors()


if __name__ == "__main__":
    main()
