"""The sheet model of spec/sheet-metal.md, for the sheet-metal corpus generator (gen_sheet_metal.py).

A sheet-metal part is a **blank**, a flat plate in its own plane, cut into pieces: flat regions
(polygons, possibly with holes) and bend strips (rectangles of width BA across a bend line). Each
piece has a rigid **fold** transform G that takes it from the blank to its place in the part. The
blank's 3D frame has the plate between z = 0 (face_a) and z = t (face_b); a point (x, y) of the
blank is a point of the flat pattern.

Everything here is plain geometry (numpy): lines and circular arcs in the plane, 4x4 rigid
transforms, closed forms for volumes and boxes. Nothing depends on a CAD kernel; the generator checks
the part that these pieces describe against an independent build123d model.
"""
import math

import numpy as np

PI = math.pi
EPS = 1e-9


# --- 2D curves ------------------------------------------------------------------------------------
# A loop is a list of segments, each ("L", a, b, name) or ("A", c, r, a0, a1, name): the arc's points
# are c + r (cos s, sin s) for s from a0 to a1 (a1 < a0 runs clockwise). `name` is the role text of
# the side face the segment makes (None for an edge attached to a bend).

def P(x, y):
    return np.array([float(x), float(y)])


def seg_start(s):
    if s[0] == "L":
        return s[1]
    return s[1] + s[2] * np.array([math.cos(s[3]), math.sin(s[3])])


def seg_end(s):
    if s[0] == "L":
        return s[2]
    return s[1] + s[2] * np.array([math.cos(s[4]), math.sin(s[4])])


def seg_len(s):
    if s[0] == "L":
        return float(np.linalg.norm(s[2] - s[1]))
    return abs(s[4] - s[3]) * s[2]


def seg_area2(s):
    """Twice the signed area the segment contributes: the integral of x dy - y dx."""
    if s[0] == "L":
        a, b = s[1], s[2]
        return float(a[0] * b[1] - b[0] * a[1])
    c, r, a0, a1 = s[1], s[2], s[3], s[4]
    return float(c[0] * r * (math.sin(a1) - math.sin(a0)) + r * r * (a1 - a0)
                 - c[1] * r * (math.cos(a1) - math.cos(a0)))


def loop_area(loop):
    return sum(seg_area2(s) for s in loop) / 2


def loop_len(loop):
    return sum(seg_len(s) for s in loop)


def arc_points(s):
    """The arc's end points and the points where it is extreme in x or y."""
    c, r, a0, a1 = s[1], s[2], s[3], s[4]
    lo, hi = min(a0, a1), max(a0, a1)
    pts = [seg_start(s), seg_end(s)]
    k = math.ceil(lo / (PI / 2) - 1e-12)
    while k * PI / 2 <= hi + 1e-12:
        a = k * PI / 2
        pts.append(c + r * np.array([math.cos(a), math.sin(a)]))
        k += 1
    return pts


def loop_points(loop):
    """The points that bound the loop: line ends and arc extremes."""
    out = []
    for s in loop:
        out.extend([s[1], s[2]] if s[0] == "L" else arc_points(s))
    return out


def polyline(loop, n=64):
    """The loop as a polygon, arcs cut into n chords (for inside tests only, never for values)."""
    out = []
    for s in loop:
        if s[0] == "L":
            out.append(s[1])
        else:
            c, r, a0, a1 = s[1], s[2], s[3], s[4]
            for i in range(n):
                a = a0 + (a1 - a0) * i / n
                out.append(c + r * np.array([math.cos(a), math.sin(a)]))
    return out


def inside(pt, loops):
    """Point in the region bounded by loops (even-odd), by its polyline."""
    c = False
    for loop in loops:
        poly = polyline(loop)
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            if (a[1] > pt[1]) != (b[1] > pt[1]):
                x = a[0] + (pt[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                if x > pt[0]:
                    c = not c
    return c


def circle(c, r, name, cw=False):
    a0, a1 = (2 * PI, 0.0) if cw else (0.0, 2 * PI)
    return [("A", np.asarray(c, float), r, a0, a1, name)]


def poly(points, names):
    """A loop of lines through the points (closed), the k-th named names[k]."""
    n = len(points)
    return [("L", P(*points[i]), P(*points[(i + 1) % n]), names[i]) for i in range(n)]


def reverse(loop):
    out = []
    for s in reversed(loop):
        if s[0] == "L":
            out.append(("L", s[2], s[1], s[3]))
        else:
            out.append(("A", s[1], s[2], s[4], s[3], s[5]))
    return out


def map_loop(loop, f, rot):
    """The loop moved by the rigid 2D map f (points) whose rotation is the angle rot (no
    reflection)."""
    out = []
    for s in loop:
        if s[0] == "L":
            out.append(("L", f(s[1]), f(s[2]), s[3]))
        else:
            out.append(("A", f(s[1]), s[2], s[3] + rot, s[4] + rot, s[5]))
    return out


# --- 3D transforms --------------------------------------------------------------------------------

def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def rot_about(point, axis, angle):
    """The rigid transform turning by angle (right-handed) about the line through point."""
    k = unit(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R = np.eye(3) + math.sin(angle) * K + (1 - math.cos(angle)) * K @ K
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(point, float) - R @ np.asarray(point, float)
    return M


def translate(v):
    M = np.eye(4)
    M[:3, 3] = v
    return M


def frame(origin, x, y):
    """The transform taking the blank (x, y, z) to origin + x X + y Y + z (X cross Y)."""
    X, Y = unit(x), unit(y)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = X, Y, np.cross(X, Y), origin
    return M


def app(M, p):
    return (M @ np.append(np.asarray(p, float), 1.0))[:3]


def vec(M, v):
    return M[:3, :3] @ np.asarray(v, float)


# --- the sheet model ------------------------------------------------------------------------------

class Region:
    """A flat region: loops on face_a (z = 0) and on face_b (z = t) of the blank, outer first, and the
    fold G. The loops on the two faces are the same except at a miter (spec § Miter flanges)."""

    def __init__(self, feature, loops, G, ids, loops_b=None, loops_mid=None):
        self.feature = feature
        self.loops = loops
        self.loops_b = loops_b if loops_b is not None else loops
        self.loops_mid = loops_mid if loops_mid is not None else loops
        self.G = G
        self.ids = ids  # (face_a id, face_b id)
        self.used = set()  # outer-loop segments that carry a bend


class Bend:
    """A bend: its strip in the blank starts at the tangent line q0 -> q1 of the parent region and
    reaches BA along m; `up` folds toward +z of the blank."""

    def __init__(self, name, parent, q0, q1, m, R, theta, up, k, ba, ids):
        self.name, self.parent = name, parent
        self.q0, self.q1, self.m = q0, q1, unit(m)
        self.R, self.theta, self.up, self.k, self.ba = R, theta, up, k, ba
        self.ids = ids  # (inner, outer, side at q0, side at q1)

    def width(self):
        return float(np.linalg.norm(self.q1 - self.q0))

    def strip(self):
        """The strip's loop in the blank (counterclockwise)."""
        a, b = self.q0, self.q1
        m = self.m * self.ba
        pts = [a, b, b + m, a + m]
        if loop_area(poly(pts, [None] * 4)) < 0:
            pts = [a, a + m, b + m, b]
        return poly(pts, [None] * 4)


class Sheet:
    def __init__(self, t, R, k=0.5, table=None, relief="rectangular", relief_w=None, relief_d=None,
                 corner_relief_size=None):
        self.t, self.R, self.k, self.table = t, R, k, table
        self.relief = relief
        self.relief_w = t if relief_w is None else relief_w
        self.relief_d = t if relief_d is None else relief_d
        self.corner_size = R + t if corner_relief_size is None else corner_relief_size
        self.regions = []
        self.bends = []
        self.forms = []  # (name, tool, region, blank point, blank angle, volume)
        self.extra = 0.0  # volume of forming tools (added minus removed)
        self.extra_box = []  # world points of forming tools, for the box

    # -- bend allowance (spec § Bend allowance) --
    def allowance(self, R, theta, k=None):
        if k is None and self.table is not None:
            kind, rows = self.table
            for (tt, rr), (angles, values) in rows.items():
                if abs(tt - self.t) < 1e-6 and abs(rr - R) < 1e-6:
                    a = math.degrees(theta)
                    for i in range(len(angles) - 1):
                        if angles[i] - 1e-9 <= a <= angles[i + 1] + 1e-9:
                            f = (a - angles[i]) / (angles[i + 1] - angles[i])
                            v = values[i] + f * (values[i + 1] - values[i])
                            if kind == "allowance":
                                return v, None
                            return 2 * (R + self.t) * math.tan(theta / 2) - v, None
                    raise ValueError("angle outside the table")
            raise ValueError("no row")
        k = self.k if k is None else k
        return theta * (R + k * self.t), k

    # -- folding --
    def fold(self, b):
        """The transform of the blank beyond the strip of bend b, in the parent's blank frame."""
        t, R = self.t, b.R
        a3 = np.append(b.q0, 0.0)
        d3 = np.append(unit(b.q1 - b.q0), 0.0)
        m3 = np.append(b.m, 0.0)
        z = np.array([0.0, 0.0, 1.0])
        if b.up:
            c = a3 + z * (t + R)
            ax = np.cross(m3, z)
        else:
            c = a3 - z * R
            ax = np.cross(z, m3)
        del d3
        return rot_about(c, ax, b.theta) @ translate(-m3 * b.ba)

    def bend_axis(self, b):
        """The bend's axis in the parent's blank frame: a point and the rotation vector."""
        t, R = self.t, b.R
        a3 = np.append(b.q0, 0.0)
        m3 = np.append(b.m, 0.0)
        z = np.array([0.0, 0.0, 1.0])
        if b.up:
            return a3 + z * (t + R), unit(np.cross(m3, z))
        return a3 - z * R, unit(np.cross(z, m3))

    # -- measures --
    def volume(self):
        v = self.extra
        t = self.t
        for r in self.regions:
            aa = sum(loop_area(lp) for lp in r.loops)
            ab = sum(loop_area(lp) for lp in r.loops_b)
            am = sum(loop_area(lp) for lp in r.loops_mid)
            v += t / 6 * (aa + 4 * am + ab)
        for b in self.bends:
            v += b.theta / 2 * ((b.R + t) ** 2 - b.R ** 2) * b.width()
        return v

    def box(self):
        pts = list(self.extra_box)
        t = self.t
        for r in self.regions:
            G = self.region_G(r)
            for lp in r.loops:
                pts += [app(G, np.append(p, 0.0)) for p in loop_points(lp)]
            for lp in r.loops_b:
                pts += [app(G, np.append(p, t)) for p in loop_points(lp)]
        for b in self.bends:
            G = self.region_G(b.parent)
            c, ax = self.bend_axis(b)
            m3 = np.append(b.m, 0.0)
            z = np.array([0.0, 0.0, 1.0])
            e0 = m3 * 0.0
            # the radial direction at phi = 0 points from the axis to the tangent line
            r0 = -z if b.up else z
            for s in (0.0, b.width()):
                base = c + np.append(unit(b.q1 - b.q0), 0.0) * s
                for rho in (b.R, b.R + t):
                    # point(phi) = base + rho (cos phi r0 + sin phi m3), placed by G
                    w0 = vec(G, rho * r0)
                    w1 = vec(G, rho * m3)
                    o = app(G, base) + e0
                    cand = [0.0, b.theta]
                    for i in range(3):
                        ph = math.atan2(w1[i], w0[i])
                        for q in (ph, ph + PI, ph - PI, ph + 2 * PI):
                            if 0 < q < b.theta:
                                cand.append(q)
                    for q in cand:
                        pts.append(o + math.cos(q) * w0 + math.sin(q) * w1)
            del ax
        pts = np.array(pts)
        return pts.min(axis=0), pts.max(axis=0)

    def region_G(self, r):
        return r.G

    # -- the flat pattern (spec § Flat pattern) --
    def flat(self, fixed, face="a", orient=None, x_along=None, grain=None):
        """The flat pattern about `fixed` (a region) seen from its face `face`."""
        t = self.t
        G = fixed.G
        z = 0.0 if face == "a" else t
        n = vec(G, [0, 0, 1])
        normal = -n if face == "a" else n  # the fixed face's outward normal
        o3 = app(G, [0, 0, z])
        # the face's frame (spec/features.md § Hole frames)
        origin = normal * float(np.dot(o3, normal))
        if abs(normal[2]) > 1 - 1e-12:
            fx = np.array([1.0, 0.0, 0.0])
        else:
            fx = unit(np.cross([0, 0, 1.0], normal))
        fy = np.cross(normal, fx)

        def to2(p):
            w = app(G, [p[0], p[1], z]) - origin
            return P(np.dot(w, fx), np.dot(w, fy))

        # the blank's x axis in the view, to turn arcs; the view mirrors the blank when the
        # face is face_a (seen from -z of the blank)
        mirror = face == "a"
        bx = to2(P(1, 0)) - to2(P(0, 0))
        rot0 = math.atan2(bx[1], bx[0])

        def map_l(loop):
            out = []
            for s in loop:
                if s[0] == "L":
                    out.append(("L", to2(s[1]), to2(s[2]), s[3]))
                elif mirror:
                    out.append(("A", to2(s[1]), s[2], rot0 - s[3], rot0 - s[4], s[5]))
                else:
                    out.append(("A", to2(s[1]), s[2], s[3] + rot0, s[4] + rot0, s[5]))
            return reverse(out) if mirror else out

        pieces = []  # (loops, kind)
        for r in self.regions:
            loops = r.loops if face == "a" else r.loops_b
            pieces.append([map_l(lp) for lp in loops])
        for b in self.bends:
            pieces.append([map_l(b.strip())])
        lines = []
        for b in self.bends:
            m = b.m * (b.ba / 2)
            lines.append((to2(b.q0 + m), to2(b.q1 + m)))
        forms = [(f[0], f[1], to2(f[3]), f[4]) for f in self.forms]
        # orientation
        psi = 0.0
        if x_along is not None:
            r, i = x_along
            s = r.loops[0][i]
            d = to2(s[2]) - to2(s[1])
            psi = -math.atan2(d[1], d[0])
        elif orient == "min_area":
            best = None
            for loops in pieces:
                for s in loops[0]:
                    if s[0] != "L" or shared(s, pieces):
                        continue
                    d = s[2] - s[1]
                    cand = -math.atan2(d[1], d[0])
                    area = bbox_area(pieces, norm_angle(cand))
                    key = (round(area, 6), abs(round(math.degrees(norm_angle(cand)), 9)),
                           -round(math.degrees(norm_angle(cand)), 9))
                    if best is None or key < best[0]:
                        best = (key, cand)
            psi = best[1]
        psi = norm_angle(psi)
        c, s_ = math.cos(psi), math.sin(psi)

        def rot(p):
            return P(c * p[0] - s_ * p[1], s_ * p[0] + c * p[1])

        pieces = [[map_loop(lp, rot, psi) for lp in loops] for loops in pieces]
        pts = [p for loops in pieces for lp in loops for p in loop_points(lp)]
        lo = np.min(pts, axis=0)
        hi = np.max(pts, axis=0)

        def fin(p):
            return rot(p) - lo

        out_bends = []
        for b, (p0, p1) in zip(self.bends, lines):
            e0, e1 = sorted([fin(p0), fin(p1)], key=lambda q: (round(q[0], 6), round(q[1], 6)))
            down_world = not b.up
            # seen from the fixed face: face_b's side views +z of the blank
            toward_viewer = b.up if face == "b" else down_world
            entry = {
                "name": b.name,
                "direction": "up" if toward_viewer else "down",
                "angle_deg": math.degrees(b.theta),
                "radius_mm": b.R,
                "k_factor": b.k,
                "allowance_mm": b.ba,
                "line_mm": [list(e0), list(e1)],
            }
            if grain is not None:
                d = e1 - e0
                ang = abs(math.degrees(math.atan2(d[1], d[0])))
                ang = ang % 180
                g = ang if grain == "x" else abs(90 - ang)
                entry["grain_deg"] = min(g, 180 - g) if grain == "x" else g
            out_bends.append(entry)
        area = sum(sum(loop_area(lp) for lp in loops) for loops in pieces)
        outline = sum(sum(loop_len(lp) for lp in loops) for loops in pieces) - 2 * shared_len(pieces)
        holes = sum(len(r.loops) - 1 for r in self.regions)
        out = {
            "size_mm": list(hi - lo),
            "area_mm2": area,
            "outline_mm": outline,
            "holes": holes,
            "bends": out_bends,
        }
        if forms:
            out["forms"] = [
                {"name": f[0], "tool": f[1], "at_mm": list(fin(f[2])),
                 "angle_deg": math.degrees(norm_angle_full(
                     (rot0 - f[3] if mirror else f[3] + rot0) + psi))}
                for f in forms
            ]
        self.check_flat(pieces)
        return out

    def check_flat(self, pieces):
        """Raises if two pieces of the flat pattern overlap (spec: E8010)."""
        polys = [[polyline(lp, 32) for lp in loops] for loops in pieces]
        for i in range(len(pieces)):
            for j in range(i + 1, len(pieces)):
                if overlap(polys[i], polys[j]):
                    raise ValueError(f"flat pieces {i} and {j} overlap")


def norm_angle(a):
    """The angle in (-90, 90] degrees (radians)."""
    while a <= -PI / 2 + 1e-12:
        a += PI
    while a > PI / 2 + 1e-12:
        a -= PI
    return a


def norm_angle_full(a):
    """The angle in [0, 360) degrees (radians)."""
    a = math.fmod(a, 2 * PI)
    if a < -1e-12:
        a += 2 * PI
    if a >= 2 * PI - 1e-12:
        a = 0.0
    return max(a, 0.0)


def bbox_area(pieces, psi):
    c, s = math.cos(psi), math.sin(psi)
    pts = []
    for loops in pieces:
        for lp in loops:
            for seg in lp:
                if seg[0] == "L":
                    pts += [seg[1], seg[2]]
                else:
                    sh = ("A", seg[1], seg[2], seg[3] + psi, seg[4] + psi, None)
                    rc = seg[1]
                    for q in arc_points(sh):
                        # arc_points of the turned arc, turned back to the unturned frame
                        d = q - P(c * rc[0] - s * rc[1], s * rc[0] + c * rc[1])
                        pts.append(rc + P(c * d[0] + s * d[1], -s * d[0] + c * d[1]))
    pts = np.array([[c * p[0] - s * p[1], s * p[0] + c * p[1]] for p in pts])
    d = pts.max(axis=0) - pts.min(axis=0)
    return float(d[0] * d[1])


def collinear_overlap(a, b):
    """The length along which line segments a and b lie on one line in opposite senses."""
    p0, p1 = a[1], a[2]
    q0, q1 = b[1], b[2]
    d = p1 - p0
    L = np.linalg.norm(d)
    if L < 1e-12:
        return 0.0
    u = d / L
    nrm = P(-u[1], u[0])
    if abs(np.dot(q0 - p0, nrm)) > 1e-7 or abs(np.dot(q1 - p0, nrm)) > 1e-7:
        return 0.0
    if np.dot(q1 - q0, u) > 0:
        return 0.0
    s0, s1 = sorted([np.dot(q0 - p0, u), np.dot(q1 - p0, u)])
    return max(0.0, min(L, s1) - max(0.0, s0))


def shared(s, pieces):
    for loops in pieces:
        for lp in loops:
            for o in lp:
                if o is s or o[0] != "L":
                    continue
                if collinear_overlap(s, o) > 1e-9:
                    return True
    return False


def shared_len(pieces):
    segs = [(i, s) for i, loops in enumerate(pieces) for lp in loops for s in lp if s[0] == "L"]
    tot = 0.0
    for x in range(len(segs)):
        for y in range(x + 1, len(segs)):
            if segs[x][0] != segs[y][0]:
                tot += collinear_overlap(segs[x][1], segs[y][1])
    return tot


def overlap(pa, pb):
    """Whether the interiors of two polygon sets (outer first) overlap."""
    def edges(ps):
        out = []
        for p in ps:
            for i in range(len(p)):
                out.append((p[i], p[(i + 1) % len(p)]))
        return out

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    for a0, a1 in edges(pa):
        for b0, b1 in edges(pb):
            d1, d2 = cross(b0, b1, a0), cross(b0, b1, a1)
            d3, d4 = cross(a0, a1, b0), cross(a0, a1, b1)
            if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and \
               ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)):
                return True

    def inside_poly(pt, ps):
        c = False
        for p in ps:
            n = len(p)
            for i in range(n):
                a, b = p[i], p[(i + 1) % n]
                if (a[1] > pt[1]) != (b[1] > pt[1]):
                    x = a[0] + (pt[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                    if x > pt[0]:
                        c = not c
        return c

    # one inside the other: a point just inside the first edge of each outer loop
    for x, y in ((pa, pb), (pb, pa)):
        p0, p1 = x[0][0], x[0][1]
        d = p1 - p0
        q = (p0 + p1) / 2 + P(-d[1], d[0]) / np.linalg.norm(d) * 1e-6
        if inside_poly(q, y):
            return True
    return False


# --- features -------------------------------------------------------------------------------------

def ccw(loop):
    return loop if loop_area(loop) > 0 else reverse(loop)


def rect_loop(pts, names):
    """A loop through four points with the names of its sides, turned counterclockwise."""
    return ccw(poly(pts, names))


class SheetError(ValueError):
    """A problem the spec reports with a code: args (code, message)."""


def tan2(theta):
    return math.tan(theta / 2)


def _feat(self, name):
    return self.features[name]


Sheet.features = None


def _init_features(self):
    if self.features is None:
        self.features = {}


def base(self, name, loops, G=None):
    """A base flange from closed loops in the blank (spec § Base flange)."""
    _init_features(self)
    lps = [ccw(loops[0])] + [reverse(ccw(lp)) for lp in loops[1:]]
    r = Region(name, lps, np.eye(4) if G is None else G, (f"{name}.face_a", f"{name}.face_b"))
    self.regions.append(r)
    return r


def to_blank(region, p):
    """The blank point of a region under the world point p."""
    q = np.linalg.inv(region.G) @ np.append(np.asarray(p, float), 1.0)
    return P(q[0], q[1])


def contour(self, name, pts, width, origin, X, Y, flip=False, R=None, k=None, segnames=None):
    """A contour flange (spec § Contour flange): the chain pts (sketch coordinates) is face_a's
    trace; the sheet lies to its left seen from the sketch normal (right with flip) and is width
    deep along the normal. Returns the regions in chain order."""
    _init_features(self)
    t = self.t
    R = self.R if R is None else R
    Z = np.cross(unit(X), unit(Y))
    w3 = lambda p: np.asarray(origin, float) + p[0] * unit(X) + p[1] * unit(Y)  # noqa: E731
    P3 = [w3(p) for p in pts]
    n_seg = len(pts) - 1
    e = [unit(P3[i + 1] - P3[i]) for i in range(n_seg)]
    side = -1.0 if flip else 1.0
    nrm = [side * np.cross(Z, ei) for ei in e]
    turns = []
    for i in range(n_seg - 1):
        c = float(np.clip(np.dot(e[i], e[i + 1]), -1, 1))
        th = math.acos(c)
        up = float(np.dot(e[i + 1], nrm[i])) > 0  # turns toward the material side
        turns.append((th, up))
    sb = []
    for th, up in turns:
        sb.append((R + t) * tan2(th) if up else R * tan2(th))
    flats = []
    for i in range(n_seg):
        L = float(np.linalg.norm(P3[i + 1] - P3[i]))
        f = L - (sb[i - 1] if i > 0 else 0.0) - (sb[i] if i < n_seg - 1 else 0.0)
        if f <= 1e-9:
            raise SheetError("E8004", f"segment {i} leaves no flat")
        flats.append(f)
    # blank: x along the unrolled chain, y across the width (y from 0 at the sketch plane)
    ey = -Z * side
    G0 = frame(P3[0], e[0], ey)
    assert np.allclose(vec(G0, [0, 0, 1]), nrm[0])
    sy = -1.0  # width goes to y = -width in the blank (ey points against the sketch normal)
    regions = []
    x = 0.0
    G = G0
    names = segnames or [f"l{i}" for i in range(n_seg)]
    for i in range(n_seg):
        x0, x1 = x, x + flats[i]
        sides = [f"{name}.end_start" if i == 0 else None, f"{name}.cap_start",
                 f"{name}.end_end" if i == n_seg - 1 else None, f"{name}.cap_end"]
        lp = rect_loop([P(x0, 0), P(x0, sy * width), P(x1, sy * width), P(x1, 0)],
                       [sides[0], sides[3], sides[2], sides[1]])
        r = Region(name, [lp], G, (f"{name}.face_a({names[i]})", f"{name}.face_b({names[i]})"))
        self.regions.append(r)
        regions.append(r)
        if i < n_seg - 1:
            th, up = turns[i]
            ba, kk = self.allowance(R, th, k)
            b = Bend(f"{name}.bend{i + 1}", r, P(x1, 0), P(x1, sy * width), P(1, 0), R, th, up, kk, ba,
                     (f"{name}.bend{i + 1}.inner", f"{name}.bend{i + 1}.outer", f"{name}.cap_start",
                      f"{name}.cap_end"))
            self.bends.append(b)
            G = r.G @ self.fold(b)
            x = x1 + ba
            # the fold must put the next flat on the chain's next line
            want = P3[i + 1] + e[i + 1] * sb[i]
            got = app(G, [x, 0, 0])
            assert np.allclose(got, want, atol=1e-9), (got, want)
    self.features[name] = {"kind": "contour", "regions": regions}
    return regions


def find_seg(region, name):
    for i, s in enumerate(region.loops[0]):
        if s[3] == name:
            return i
    raise KeyError(name)


def flange_child(self, name, region, bend, a, b, d, m, y0, Lf, prefix=None):
    pre = prefix or name
    pt = lambda u, dep: None  # noqa: E731
    del pt
    p = lambda u, dep: bend._p0 + u * d - dep * m  # noqa: E731
    lp = rect_loop([p(a, y0), p(a, y0 - Lf), p(b, y0 - Lf), p(b, y0)],
                   [f"{pre}.side_start", f"{pre}.tip", f"{pre}.side_end", f"{pre}.root"])
    G = region.G @ self.fold(bend)
    r = Region(name, [lp], G, (f"{pre}.face_a", f"{pre}.face_b"))
    self.regions.append(r)
    return r


def edge_flange(self, name, region, seg, length, theta=PI / 2, up=True, position="bend_outside",
                length_ref="outer_virtual_sharp", R=None, k=None, trim_start=0.0, trim_end=0.0,
                relief=None, relief_w=None, relief_d=None, hem_len=None):
    """An edge flange on the outer-loop side named seg of region (spec § Edge flanges)."""
    _init_features(self)
    t = self.t
    R = self.R if R is None else R
    relief = relief or self.relief
    wr = self.relief_w if relief_w is None else relief_w
    dr = self.relief_d if relief_d is None else relief_d
    i = find_seg(region, seg) if isinstance(seg, str) else seg
    outer = region.loops[0]
    s = outer[i]
    assert s[0] == "L"
    p0, p1 = s[1], s[2]
    L = float(np.linalg.norm(p1 - p0))
    d = unit(p1 - p0)
    m = P(d[1], -d[0])
    c = {"bend_outside": 0.0, "material_inside": (R + t) * tan2(theta),
         "material_outside": R * tan2(theta)}[position]
    ba, kk = self.allowance(R, theta, k)
    if hem_len is not None:
        Lf = hem_len
    else:
        sb = {"tangent": 0.0, "outer_virtual_sharp": (R + t) * tan2(theta),
              "inner_virtual_sharp": R * tan2(theta)}[length_ref]
        Lf = length - sb
    if Lf <= 1e-9:
        raise SheetError("E8004", "the flange leaves no flat")
    a, b = trim_start, L - trim_end
    pt = lambda u, dep: p0 + u * d - dep * m  # noqa: E731
    if c > 0:
        new = []
        n = len(outer)
        prev, nxt = outer[(i - 1) % n], outer[(i + 1) % n]
        D = c if relief == "tear" else c + dr
        if relief == "obround" and dr < wr / 2 - 1e-12:
            raise SheetError("E8006", "an obround relief needs relief_d >= relief_w / 2")
        rs, re_ = f"{name}.relief_start", f"{name}.relief_end"
        if a > 1e-12:
            if a < wr - 1e-12:
                raise SheetError("E8006", "the relief passes the start of the edge")
            new.append(("L", pt(0, 0), pt(a - wr, 0), s[3]))
            new += relief_path(pt, a - wr, a, c, D, relief, wr, rs, start=True)
        else:
            if prev[0] != "L" or abs(np.dot(unit(prev[2] - prev[1]), m) - 1) > 1e-9:
                raise SheetError("E8006", "the corner at the start of the edge is not 90 deg")
            if np.linalg.norm(prev[2] - prev[1]) <= c + 1e-9:
                raise SheetError("E8006", "the side before the edge is shorter than the cut-back")
            prev = ("L", prev[1], pt(0, c), prev[3])
        new.append(("L", pt(a, c), pt(b, c), None))
        if b < L - 1e-12:
            if L - b < wr - 1e-12:
                raise SheetError("E8006", "the relief passes the end of the edge")
            new += relief_path(pt, b, b + wr, c, D, relief, wr, re_, start=False)
            new.append(("L", pt(b + wr, 0), pt(L, 0), s[3]))
        else:
            if nxt[0] != "L" or abs(np.dot(unit(nxt[2] - nxt[1]), m) + 1) > 1e-9:
                raise SheetError("E8006", "the corner at the end of the edge is not 90 deg")
            if np.linalg.norm(nxt[2] - nxt[1]) <= c + 1e-9:
                raise SheetError("E8006", "the side after the edge is shorter than the cut-back")
            nxt = ("L", pt(L, c), nxt[2], nxt[3])
        out = []
        for j, sg in enumerate(outer):
            if j == i:
                out += new
            elif j == (i - 1) % n:
                out.append(prev)
            elif j == (i + 1) % n:
                out.append(nxt)
            else:
                out.append(sg)
        # every new point lies in the region
        for sg in new:
            for q in (seg_start(sg), seg_end(sg)):
                mid = q - m * 1e-7
                if not inside(mid, region.loops) and not on_loop(q, outer):
                    raise SheetError("E8006", "a relief or cut-back leaves the region")
        region.loops = [out] + region.loops[1:]
        region.loops_b = region.loops
        region.loops_mid = region.loops
    bend = Bend(name, region, pt(a, c), pt(b, c), m, R, theta, up, kk, ba,
                (f"{name}.inner", f"{name}.outer", f"{name}.side_start", f"{name}.side_end"))
    bend._p0 = p0
    self.bends.append(bend)
    y0 = c - ba
    child = flange_child(self, name, region, bend, a, b, d, m, y0, Lf)
    self.features[name] = {"kind": "edge_flange", "region": region, "bend": bend, "child": child,
                           "p0": p0, "p1": p1, "d": d, "m": m, "a": a, "b": b, "L": L, "c": c,
                           "up": up, "theta": theta, "position": position}
    return child


def on_loop(q, loop):
    for s in loop:
        if s[0] == "L":
            a, b = s[1], s[2]
            d = b - a
            L = np.linalg.norm(d)
            u = np.dot(q - a, d) / L
            if -1e-9 <= u <= L + 1e-9 and abs(d[0] / L * (q - a)[1] - d[1] / L * (q - a)[0]) < 1e-9:
                return True
    return False


def relief_path(pt, u0, u1, c, D, relief, wr, nm, start):
    """The path of a bend relief beside the span, from the edge at u0 to u1 (spec § Bend
    reliefs). At the start of the span the path ends at the cut-back's bottom (u1, c); at its end it
    starts there (u0, c)."""
    out = []
    if start:
        out.append(("L", pt(u0, 0), pt(u0, D if relief != "obround" else D - wr / 2), nm))
        if relief == "obround":
            ctr = pt((u0 + u1) / 2, D - wr / 2)
            a0 = math.atan2(*(pt(u0, D - wr / 2) - ctr)[::-1])
            out.append(("A", ctr, wr / 2, a0, a0 - PI, nm))
            out.append(("L", pt(u1, D - wr / 2), pt(u1, c), nm))
        else:
            out.append(("L", pt(u0, D), pt(u1, D), nm))
            if D > c + 1e-12:
                out.append(("L", pt(u1, D), pt(u1, c), nm))
    else:
        if relief == "obround":
            out.append(("L", pt(u0, c), pt(u0, D - wr / 2), nm))
            ctr = pt((u0 + u1) / 2, D - wr / 2)
            a0 = math.atan2(*(pt(u0, D - wr / 2) - ctr)[::-1])
            out.append(("A", ctr, wr / 2, a0, a0 - PI, nm))
            out.append(("L", pt(u1, D - wr / 2), pt(u1, 0), nm))
        else:
            if D > c + 1e-12:
                out.append(("L", pt(u0, c), pt(u0, D), nm))
            out.append(("L", pt(u0, D), pt(u1, D), nm))
            out.append(("L", pt(u1, D), pt(u1, 0), nm))
    return out


def hem(self, name, region, seg, kind, length=None, gap=None, radius=None, angle=None, up=True,
        k=None):
    """A hem on a side (spec § Hems)."""
    t = self.t
    if kind == "closed":
        R, th = 0.0, PI
        Lr = length - (R + t)
    elif kind == "open":
        R, th = gap / 2, PI
        Lr = length - (R + t)
    elif kind == "teardrop":
        R, th = radius, angle
        Lr = length
    else:
        R, th = radius, angle
        Lr = None
    if Lr is None:
        # a rolled hem: the bend alone
        i = find_seg(region, seg)
        s = region.loops[0][i]
        p0, p1 = s[1], s[2]
        d = unit(p1 - p0)
        m = P(d[1], -d[0])
        ba, kk = self.allowance(R, th, k)
        bend = Bend(name, region, p0, p1, m, R, th, up, kk, ba,
                    (f"{name}.inner", f"{name}.outer", f"{name}.side_start", f"{name}.side_end"))
        self.bends.append(bend)
        self.features[name] = {"kind": "hem", "bend": bend}
        return None
    if Lr <= 1e-9:
        raise SheetError("E8004", "the hem leaves no flat")
    return edge_flange(self, name, region, seg, None, theta=th, up=up, R=R, k=k, hem_len=Lr)


def split_line(self, region, o, g, x0, x1):
    """Splits the region's outer loop at x0 and x1 (x the distance from the line through o along
    g): the part with x <= x0, the strip and the part with x >= x1. Returns (fixed loop, moving
    loop, crossing points (A0, B0) at x0 and (A1, B1) at x1, crossing names)."""
    outer = region.loops[0]
    X = lambda p: float(np.dot(p - o, g))  # noqa: E731
    cross = []
    for j, s in enumerate(outer):
        pts = [s[1], s[2]] if s[0] == "L" else arc_points(s)
        xs = [X(p) for p in pts]
        if max(xs) <= x0 + 1e-9 or min(xs) >= x1 - 1e-9:
            continue
        if s[0] != "L" or abs(abs(np.dot(unit(s[2] - s[1]), g)) - 1) > 1e-9 or \
                min(xs) > x0 + 1e-9 or max(xs) < x1 - 1e-9:
            raise SheetError("E8005", "the region's outline does not cross the bend zone as two "
                                      "straight sides normal to the line")
        cross.append(j)
    if len(cross) != 2:
        raise SheetError("E8005", "the line does not cross the region once")
    for lp in region.loops[1:]:
        xs = [X(p) for p in loop_points(lp)]
        if not (max(xs) <= x0 + 1e-9 or min(xs) >= x1 - 1e-9):
            raise SheetError("E8005", "a hole lies in the bend zone")
    # walk from a segment on the fixed side
    n = len(outer)
    start = next(j for j in range(n) if j not in cross and
                 X(seg_start(outer[j])) <= x0 + 1e-9 and X(seg_end(outer[j])) <= x0 + 1e-9)
    fixed, moving = [], []
    pts0, pts1 = [], []
    names = []
    cur = fixed
    for jj in range(n):
        j = (start + jj) % n
        s = outer[j]
        if j in cross:
            a, b = s[1], s[2]
            xa, xb = X(a), X(b)
            at = lambda x: a + (b - a) * (x - xa) / (xb - xa)  # noqa: E731
            names.append(s[3])
            if xa < xb:  # leaving the fixed side
                fixed.append(("L", a, at(x0), s[3]))
                pts0.append(at(x0))
                pts1.append(at(x1))
                moving.append(("L", at(x1), b, s[3]))
                cur = moving
                fixed.append(("L", at(x0), None, None))  # closed below
            else:
                moving.append(("L", a, at(x1), s[3]))
                pts1.append(at(x1))
                pts0.append(at(x0))
                fixed.append(("L", at(x0), b, s[3]))
                moving.append(("L", at(x1), None, None))
                cur = fixed
        else:
            cur.append(s)
    # close the two open segments: each runs along the zone's edge to the other crossing
    def close(lp, other):
        out = []
        for s in lp:
            if s[0] == "L" and s[2] is None:
                out.append(("L", s[1], other, None))
            else:
                out.append(s)
        return out
    fixed = close(fixed, pts0[1])
    moving = close(moving, pts1[0])
    # fix: the moving loop's closing segment ends where its walk resumes
    return fixed, moving, pts0, pts1, names


def holes_split(region, o, g, x1):
    fx, mv = [], []
    for lp in region.loops[1:]:
        xs = [float(np.dot(p - o, g)) for p in loop_points(lp)]
        (mv if min(xs) >= x1 - 1e-9 else fx).append(lp)
    return fx, mv


def sketched_bend(self, name, region, o, e, g, theta, up=True, R=None, k=None):
    """A bend along a line of a flat region (spec § Sketched bends): o, e the line in the blank, g
    the direction toward the side that moves."""
    _init_features(self)
    R = self.R if R is None else R
    ba, kk = self.allowance(R, theta, k)
    g = unit(g)
    fixed, moving, p0, p1, names = split_line(self, region, o, g, -ba / 2, ba / 2)
    fh, mh = holes_split(region, o, g, ba / 2)
    bend = Bend(name, region, p0[0], p0[1], g, R, theta, up, kk, ba,
                (f"{name}.inner", f"{name}.outer", names[0], names[1]))
    region.loops = [fixed] + fh
    region.loops_b = region.loops_mid = region.loops
    self.bends.append(bend)
    G = region.G @ self.fold(bend)
    mr = Region(region.feature, [moving] + mh, G, region.ids)
    self.regions.append(mr)
    self.features[name] = {"kind": "bend", "bend": bend, "moving": mr}
    return mr


def jog(self, name, region, o, e, g, offset, theta=PI / 2, up=True, position="face", R=None, k=None):
    """A jog (spec § Jogs)."""
    _init_features(self)
    t = self.t
    R = self.R if R is None else R
    dd = {"face": offset, "outside": offset - t, "inside": offset + t}[position]
    Lw = (dd - (2 * R + t) * (1 - math.cos(theta))) / math.sin(theta)
    if Lw <= 1e-9:
        raise SheetError("E8004", "the offset is too small for the jog's bends")
    ba, kk = self.allowance(R, theta, k)
    g = unit(g)
    x_end = ba / 2 + Lw + ba
    fixed, moving, p0, p1, names = split_line(self, region, o, g, -ba / 2, x_end)
    fh, mh = holes_split(region, o, g, x_end)
    b1 = Bend(f"{name}.bend1", region, p0[0], p0[1], g, R, theta, up, kk, ba,
              (f"{name}.bend1.inner", f"{name}.bend1.outer", names[0], names[1]))
    region.loops = [fixed] + fh
    region.loops_b = region.loops_mid = region.loops
    self.bends.append(b1)
    Gw = region.G @ self.fold(b1)
    a0, a1 = p0[0] + g * ba, p0[1] + g * ba
    c0, c1 = a0 + g * Lw, a1 + g * Lw
    web = Region(name, [rect_loop([a0, c0, c1, a1], [names[0], None, names[1], None])], Gw,
                 (f"{name}.face_a", f"{name}.face_b"))
    self.regions.append(web)
    b2 = Bend(f"{name}.bend2", web, c0, c1, g, R, theta, not up, kk, ba,
              (f"{name}.bend2.inner", f"{name}.bend2.outer", names[0], names[1]))
    self.bends.append(b2)
    G = Gw @ self.fold(b2)
    mr = Region(region.feature, [moving] + mh, G, region.ids)
    self.regions.append(mr)
    self.features[name] = {"kind": "jog", "moving": mr, "web": web}
    return mr


def clip(loop, f, keep, name):
    """Sutherland-Hodgman: the convex loop (lines only) cut to f(p) >= keep; the new side is named
    name."""
    pts = [s[1] for s in loop]
    nms = [s[3] for s in loop]
    out, onm = [], []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        fa, fb = f(a) - keep, f(b) - keep
        if fa >= -1e-12:
            out.append(a)
            onm.append(nms[i] if fb >= -1e-12 else nms[i])
        if (fa >= -1e-12) != (fb >= -1e-12):
            q = a + (b - a) * fa / (fa - fb)
            out.append(q)
            onm.append(name if fa >= -1e-12 else nms[i])
    # the side from each point to the next carries onm
    res = []
    for i in range(len(out)):
        a, b = out[i], out[(i + 1) % len(out)]
        if np.linalg.norm(b - a) > 1e-12:
            res.append(("L", a, b, onm[i]))
    return res


def miter(self, name, region, segs, length, theta=PI / 2, up=True, R=None, k=None, gap=0.0,
          length_ref="outer_virtual_sharp"):
    """A miter flange along consecutive sides of a region (spec § Miter flanges)."""
    _init_features(self)
    t = self.t
    R = self.R if R is None else R
    ba, kk = self.allowance(R, theta, k)
    sb = {"tangent": 0.0, "outer_virtual_sharp": (R + t) * tan2(theta),
          "inner_virtual_sharp": R * tan2(theta)}[length_ref]
    Lf = length - sb
    if Lf <= 1e-9:
        raise SheetError("E8004", "the flange leaves no flat")
    idx = [find_seg(region, s) for s in segs]
    outer = region.loops[0]
    walls = []
    nk = len(idx)
    big = 10 * (length + R + t + 10)
    info = []
    for kk_, i in enumerate(idx, 1):
        s = outer[i]
        p0, p1 = s[1], s[2]
        L = float(np.linalg.norm(p1 - p0))
        d = unit(p1 - p0)
        m = P(d[1], -d[0])
        bend = Bend(f"{name}.bend{kk_}", region, p0, p1, m, R, theta, up, kk, ba,
                    (f"{name}.bend{kk_}.inner", f"{name}.bend{kk_}.outer",
                     f"{name}.bend{kk_}.side_start", f"{name}.bend{kk_}.side_end"))
        self.bends.append(bend)
        G = region.G @ self.fold(bend)
        u0 = -big if kk_ > 1 else 0.0
        u1 = L + big if kk_ < nk else L
        pt = lambda u, dep, p0=p0, d=d, m=m: p0 + u * d - dep * m  # noqa: E731
        y0 = -ba
        w = f"{name}.wall{kk_}"
        lp = rect_loop([pt(u0, y0), pt(u0, y0 - Lf), pt(u1, y0 - Lf), pt(u1, y0)],
                       [f"{w}.side_start", f"{w}.tip", f"{w}.side_end", f"{w}.root"])
        info.append((G, lp, w, pt(L / 2, y0 - Lf / 2)))
    for j in range(nk):
        G, lp, w, own = info[j]
        loops = {}
        for zf, key in ((0.0, "a"), (t / 2, "mid"), (t, "b")):
            cur = lp
            for nb, nmk in ((j - 1, "miter_start"), (j + 1, "miter_end")):
                if nb < 0 or nb >= nk:
                    continue
                Gn = info[nb][0]
                n1, a1 = vec(G, [0, 0, 1]), app(G, [0, 0, 0])
                n2, a2 = vec(Gn, [0, 0, 1]), app(Gn, [0, 0, 0])
                nn = np.linalg.norm(n1 - n2)

                def f(q, zf=zf, G=G, n1=n1, a1=a1, n2=n2, a2=a2, nn=nn):
                    p = app(G, [q[0], q[1], zf])
                    return (np.dot(n1, p - a1) - np.dot(n2, p - a2)) / nn
                # the wall keeps the side of its own middle
                sgn = 1.0 if f(own) > 0 else -1.0
                cur = clip(cur, lambda q, f=f, sgn=sgn: sgn * f(q), gap / 2, f"{w}.{nmk}")
            loops[key] = cur
        r = Region(name, [loops["a"]], G, (f"{w}.face_a", f"{w}.face_b"), loops_b=[loops["b"]],
                   loops_mid=[loops["mid"]])
        self.regions.append(r)
        walls.append(r)
    self.features[name] = {"kind": "miter", "walls": walls}
    return walls


def corner(self, name, f1, f2, kind, gap=0.0, size=None):
    """A closed corner or a corner relief where two edge flanges meet (spec § Corners)."""
    t = self.t
    A, B = self.features[f1], self.features[f2]
    if A["region"] is not B["region"]:
        raise SheetError("E8009", "the flanges are on different regions")
    for F in (A, B):
        if F["position"] != "bend_outside":
            raise SheetError("E8009", "a corner needs flanges with position=bend_outside")
    # the common vertex and the end of each flange there
    ends = {}
    for key, F in (("A", A), ("B", B)):
        for v, end in ((F["p0"], "start"), (F["p1"], "end")):
            ends.setdefault(key, []).append((v, end))
    v = None
    for va, ea in ends["A"]:
        for vb, eb in ends["B"]:
            if np.linalg.norm(va - vb) < 1e-9:
                v, endA, endB = va, ea, eb
    if v is None:
        raise SheetError("E8009", "the flanges' edges share no vertex")
    if abs(np.dot(A["d"], B["d"])) > 1e-9:
        raise SheetError("E8009", "the corner is not 90 deg")
    for F, end in ((A, endA), (B, endB)):
        if (end == "start" and F["a"] > 1e-9) or (end == "end" and F["b"] < F["L"] - 1e-9):
            raise SheetError("E8009", "a flange does not reach the corner")
    if kind in ("square", "circular"):
        s = self.corner_size if size is None else size
        for F, end in ((A, endA), (B, endB)):
            bend, child = F["bend"], F["child"]
            # the flange loses its last s at the vertex: its strip and its wall
            sh = F["d"] * (s if end == "start" else -s)
            if end == "start":
                bend.q0 = bend.q0 + sh
                F["a"] += s
            else:
                bend.q1 = bend.q1 + sh
                F["b"] -= s
            child.loops = [move_side(child.loops[0], f"{F['bend'].name}.side_{end}", sh)]
            child.loops_b = child.loops_mid = child.loops
        reg = A["region"]
        outer = reg.loops[0]
        # the side ending at v and the side starting at v
        i_in = next(j for j, sg in enumerate(outer) if sg[0] == "L" and np.linalg.norm(sg[2] - v) < 1e-9)
        i_out = next(j for j, sg in enumerate(outer) if sg[0] == "L" and np.linalg.norm(sg[1] - v) < 1e-9)
        si, so = outer[i_in], outer[i_out]
        d1, d2 = unit(si[2] - si[1]), unit(so[2] - so[1])
        pa, pb = v - d1 * s, v + d2 * s
        nm = f"{name}.relief"
        if kind == "square":
            path = [("L", pa, pa + d2 * s, nm), ("L", pa + d2 * s, pb, nm)]
        else:
            a0 = math.atan2(-d1[1], -d1[0])
            a1 = math.atan2(d2[1], d2[0])
            while a1 > a0:
                a1 -= 2 * PI
            path = [("A", v, s, a0, a1, nm)]
        out = []
        for j, sg in enumerate(outer):
            if j == i_in:
                out.append(("L", sg[1], pa, sg[3]))
                out += path
            elif j == i_out:
                out.append(("L", pb, sg[2], sg[3]))
            else:
                out.append(sg)
        reg.loops = [out] + reg.loops[1:]
        reg.loops_b = reg.loops_mid = reg.loops
        return
    for F in (A, B):
        if abs(F["theta"] - PI / 2) > 1e-9:
            raise SheetError("E8009", "a closed corner needs 90 deg flanges")
    if A["up"] != B["up"]:
        raise SheetError("E8009", "the flanges bend to different sides")
    # each wall's end at v moves to a plane of the other wall
    up = A["up"]
    targets = {"overlap": ("outer", "inner"), "underlap": ("inner", "outer"),
               "butt": ("inner", "inner")}[kind]
    for (F, end, O, tgt, k_) in ((A, endA, B, targets[0], 1), (B, endB, A, targets[1], 2)):
        child = F["child"]
        oc = O["child"]
        # the other wall's outer face: face_a for an upward bend (it lies on the bend's outside)
        zf = 0.0 if (tgt == "outer") == up else t
        n2 = vec(oc.G, [0, 0, 1])
        a2 = app(oc.G, [0, 0, zf])
        G = child.G
        sgn_end = 1.0 if end == "end" else -1.0
        dir3 = vec(G, np.append(F["d"] * sgn_end, 0.0))
        # the side at the end, in the wall's blank: u where the plane is met, less the gap
        side_nm = f"{F['bend'].name}.side_{end}"
        lp = child.loops[0]
        sg = next(x for x in lp if x[3] == side_nm)
        p = app(G, [sg[1][0], sg[1][1], 0.0])
        dist = np.dot(a2 - p, n2) / np.dot(dir3, n2)
        g_ = 0.0 if tgt == "outer" else gap
        shift = (dist - g_) * F["d"] * sgn_end
        child.loops = [move_side(lp, side_nm, shift, rename=f"{name}.end{k_}")]
        child.loops_b = child.loops_mid = child.loops


def move_side(loop, name, shift, rename=None):
    """Moves the side named name by shift; its neighbours stretch."""
    n = len(loop)
    i = next(j for j, s in enumerate(loop) if s[3] == name)
    out = list(loop)
    s = loop[i]
    out[i] = ("L", s[1] + shift, s[2] + shift, rename or s[3])
    pr = loop[(i - 1) % n]
    out[(i - 1) % n] = ("L", pr[1], pr[2] + shift, pr[3])
    nx = loop[(i + 1) % n]
    out[(i + 1) % n] = ("L", nx[1] + shift, nx[2], nx[3])
    return out


def add_hole(self, region, loop):
    """A hole or cut through a flat region (spec § Holes and cuts): the loop, in the blank, inside
    the region."""
    for q in polyline(loop, 16):
        if not inside(q, region.loops):
            raise SheetError("E8008", "the hole does not lie inside one flat region")
    lp = reverse(ccw(loop))
    region.loops = region.loops + [lp]
    region.loops_b = region.loops_mid = region.loops


for _f in (base, contour, edge_flange, hem, sketched_bend, jog, miter, corner, add_hole):
    setattr(Sheet, _f.__name__, _f)
