"""Volume, area and centre of mass of a solid from its definition, without a CAD kernel.

A solid is a combination (`+` union, `-` difference, `&` intersection) of half spaces, cylinders, cones,
spheres and tori, placed by `Pos(...) * Rot(...) * solid`. Its boundary lies on the surfaces of these. Each surface
is covered by lines (the rulings of a plane, cylinder or cone, the tube circles of a torus, the meridians of a
sphere). Where a line crosses the other surfaces follows from the roots of a polynomial, and between
two crossings it is on the boundary where the solid is on one side of the surface only. Area, and by the
divergence theorem volume and centre of mass, are integrals over these pieces: along the line by
Gauss quadrature, across the lines by Gauss quadrature between the places where the pattern of
the pieces changes, found by bisection. Exact to rounding for the pieces, about 1e-10 relative overall.

`Box`, `Cylinder`, `Cone`, `Sphere`, `Torus`, `Pos` and `Rot` take the arguments of the reference models, so a
case that is built of these alone is written once.
"""
import math
from enum import Enum

import numpy as np

GX, GW = np.polynomial.legendre.leggauss(20)
UX, UW = (GX + 1) / 2, GW / 2


class Align(Enum):
    MIN = 0.0
    CENTER = -0.5
    MAX = -1.0


# --- placements: a point p of a solid is at m p + o ---------------------------------------------------
class Place:
    def __init__(self, m, o):
        self.m, self.o = np.array(m, float), np.array(o, float)

    def __mul__(self, other):
        if isinstance(other, Place):
            return Place(self.m @ other.m, self.m @ other.o + self.o)
        return other.moved(self)


def Pos(x=0.0, y=0.0, z=0.0):
    return Place(np.eye(3), (x, y, z))


def turn(axis, deg):
    a = math.radians(deg)
    x, y, z = np.array(axis, float) / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return Place(np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k, (0, 0, 0))


def Rot(x=0.0, y=0.0, z=0.0):
    """About X, then the turned Y, then the twice turned Z."""
    return turn((1, 0, 0), x) * turn((0, 1, 0), y) * turn((0, 0, 1), z)


# --- surfaces in a frame (o; x, y, z), inside where `f` is negative -----------------------------------
class Surface:
    def __init__(self, o, x, y, z):
        self.o, self.x, self.y, self.z = (np.array(v, float) for v in (o, x, y, z))
        self.named = None

    def moved(self, t):
        s = object.__new__(type(self))
        s.__dict__.update(self.__dict__, named=None)
        s.o, s.x, s.y, s.z = t.m @ self.o + t.o, t.m @ self.x, t.m @ self.y, t.m @ self.z
        return s

    def local(self, p):
        d = p - self.o
        return d @ self.x, d @ self.y, d @ self.z

    def world(self, a, b, c):
        return self.o + np.multiply.outer(a, self.x) + np.multiply.outer(b, self.y) + np.multiply.outer(c, self.z)

    def key(self):
        """Equal for two surfaces with the same points."""
        if self.named is None:
            self.named = tuple(np.round(np.concatenate(self.same()), 7) + 0.0)
        return self.named

    @property
    def inward(self):
        """Tells the two sides of a plane apart; the inside of the others is where the axis is."""
        return self.z if isinstance(self, Plane) else np.ones(1)

    def axis(self):
        """The line of the axis: its direction with a fixed sign, and its point nearest to the origin."""
        z = self.z * (1 if self.z[np.argmax(np.abs(self.z) > 1e-9)] > 0 else -1)
        return z, self.o - (self.o @ z) * z


class Plane(Surface):
    """Inside is below: z < 0."""
    degree = 1

    def f(self, p):
        return self.local(p)[2]

    inside = f

    def same(self):
        z = self.z * (1 if self.z[np.argmax(np.abs(self.z) > 1e-9)] > 0 else -1)
        return [[1], z, [self.o @ z]]

    def lines(self, box):
        c = [self.local(p) for p in box]
        a, b = [q[0] for q in c], [q[1] for q in c]
        return (min(a), max(a)), (min(b), max(b)), False

    def at(self, u, v):
        return self.world(np.full_like(v, u), v, np.zeros_like(v)), np.broadcast_to(self.z, (len(v), 3)), np.ones_like(v)


class Round(Surface):
    """A cylinder or a cone about z: the radius is r + k z."""

    def __init__(self, o, x, y, z, r, k=0.0):
        super().__init__(o, x, y, z)
        self.r, self.k = r, k

    degree = 2

    def f(self, p):
        a, b, c = self.local(p)
        return a * a + b * b - (self.r + self.k * c) ** 2

    def inside(self, p):
        a, b, c = self.local(p)
        return np.hypot(a, b) - (self.r + self.k * c)

    def same(self):
        z, at = self.axis()
        if self.k == 0:
            return [[2], z, at, [self.r]]
        return [[3], z, self.o - self.r / self.k * self.z, [self.k if z @ self.z > 0 else -self.k]]

    def lines(self, box):
        c = [self.local(p)[2] for p in box]
        lo, hi = min(c), max(c)
        if self.k > 0:
            lo = max(lo, -self.r / self.k)
        elif self.k < 0:
            hi = min(hi, -self.r / self.k)
        return (0.0, 2 * math.pi), (lo, hi), False

    def at(self, u, v):
        r, c, s = self.r + self.k * v, math.cos(u), math.sin(u)
        n = (c * self.x + s * self.y - self.k * self.z) / math.hypot(1, self.k)
        return self.world(r * c, r * s, v), np.broadcast_to(n, (len(v), 3)), r * math.hypot(1, self.k)


class Tube(Surface):
    """A torus about z with the radii R and r; a sphere for R = 0."""

    def __init__(self, o, x, y, z, R, r):
        super().__init__(o, x, y, z)
        self.R, self.r = R, r
        self.degree = 4 if R else 2

    def f(self, p):
        a, b, c = self.local(p)
        if not self.R:
            return a * a + b * b + c * c - self.r ** 2
        return (a * a + b * b + c * c + self.R ** 2 - self.r ** 2) ** 2 - 4 * self.R ** 2 * (a * a + b * b)

    def inside(self, p):
        a, b, c = self.local(p)
        return np.hypot(np.hypot(a, b) - self.R, c) - self.r

    def same(self):
        return [[4], self.axis()[0] if self.R else [0, 0, 0], self.o, [self.R, self.r]]

    def lines(self, box):
        return (0.0, 2 * math.pi), ((-math.pi, math.pi) if self.R else (-math.pi / 2, math.pi / 2)), True

    def at(self, u, v):
        rho, c, s = self.R + self.r * np.cos(v), math.cos(u), math.sin(u)
        n = np.multiply.outer(np.cos(v), c * self.x + s * self.y) + np.multiply.outer(np.sin(v), self.z)
        return self.world(rho * c, rho * s, self.r * np.sin(v)), n, self.r * rho


# --- solids ---------------------------------------------------------------------------------------------
class Solid:
    """`op` "all" is the intersection of its parts, "any" the union, "not" the outside of the one part."""

    def __init__(self, op, parts, box):
        self.op, self.parts, self.box = op, parts, np.array(box, float)  # box: corners of a region around it

    def __add__(self, o):
        return Solid("any", [self, o], np.concatenate([self.box, o.box]))

    def __sub__(self, o):
        return Solid("all", [self, Solid("not", [o], o.box)], self.box)

    def __and__(self, o):
        return Solid("all", [self, o], self.box if np.ptp(self.box, axis=0).prod() <= np.ptp(o.box, axis=0).prod() else o.box)

    def moved(self, t):
        return Solid(self.op, [p.moved(t) for p in self.parts], self.box @ t.m.T + t.o)

    def holds(self, p, s, inner):
        """Whether the solid is there at points p of the surface s, just inside of s or just outside."""
        if self.op == "not":
            return ~self.parts[0].holds(p, s, inner)
        out = None
        for q in self.parts:
            if not isinstance(q, Surface):
                h = q.holds(p, s, inner)
            elif q.key() == s.key():
                h = np.full(len(p), inner == (q.inward @ s.inward > 0))
            else:
                h = q.inside(p) < 0
            out = h if out is None else (out & h if self.op == "all" else out | h)
        return out

    def surfaces(self, out=None):
        out = {} if out is None else out
        for q in self.parts:
            if isinstance(q, Surface):
                out.setdefault(q.key(), q)
            else:
                q.surfaces(out)
        return out

    def boxes(self):
        """The regions around the solids this one is made of."""
        inner = [b for q in self.parts if isinstance(q, Solid) for b in q.boxes()]
        return inner or [self.box]


def corners(lo, hi):
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def plane(p, n):
    """The half space behind the point p, n pointing out of it."""
    n = np.array(n, float) / np.linalg.norm(n)
    x = np.cross(n, (1, 0, 0) if abs(n[0]) < 0.6 else (0, 1, 0))
    x /= np.linalg.norm(x)
    return Plane(p, x, np.cross(n, x), n)


def Convex(points, faces):
    """The solid between planes: `faces` are lists of indices of points, in any order, of each face."""
    pts = np.array(points, float)
    mid = pts.mean(axis=0)
    out = []
    for f in faces:
        n = np.cross(pts[f[1]] - pts[f[0]], pts[f[2]] - pts[f[0]])
        out.append(plane(pts[f[0]], n if n @ (pts[f[0]] - mid) > 0 else -n))
    return Solid("all", out, corners(pts.min(axis=0), pts.max(axis=0)))


def Prism(points, z0, z1):
    """Over a convex polygon."""
    n = len(points)
    pts = [(*p, z) for z in (z0, z1) for p in points]
    return Convex(pts, [list(range(n)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + i] for i in range(n)])


def Box(w, d, h, align=(Align.CENTER,) * 3):
    lo = np.array([a.value * s for a, s in zip(align, (w, d, h))])
    hi = lo + (w, d, h)
    return Solid("all", [plane(lo, -e) for e in np.eye(3)] + [plane(hi, e) for e in np.eye(3)], corners(lo, hi))


def Cone(r0, r1, h, align=(Align.CENTER,) * 3):
    z, r = align[2].value * h, max(r0, r1)
    o, k = (align[0].value * 2 * r + r, align[1].value * 2 * r + r, z), (r1 - r0) / h
    return Solid("all", [Round(o, *np.eye(3), r0, k), plane(o, (0, 0, -1)), plane((0, 0, z + h), (0, 0, 1))],
                 corners((o[0] - r, o[1] - r, z), (o[0] + r, o[1] + r, z + h)))


def Cylinder(r, h, align=(Align.CENTER,) * 3):
    return Cone(r, r, h, align)


def Sphere(r):
    return Solid("all", [Tube((0, 0, 0), *np.eye(3), 0.0, r)], corners((-r,) * 3, (r,) * 3))


def Torus(R, r):
    return Solid("all", [Tube((0, 0, 0), *np.eye(3), R, r)], corners((-R - r, -R - r, -r), (R + r, R + r, r)))


# --- integration ----------------------------------------------------------------------------------------
def crossings(s, u, lo, hi, circle, others):
    """The parameters on the line u of the surface s where another surface is crossed."""
    out = []
    if circle:
        # on a circle, f is a trigonometric polynomial of the degree of f in the coordinates
        for d in sorted({o.degree for o in others}):
            group = [o for o in others if o.degree == d]
            m = 2 * d + 2
            p = s.at(u, 2 * math.pi * np.arange(m) / m)[0]
            for o in group:
                c = np.fft.fft(o.f(p)) / m
                # c_k z^k for k = d ... -d, times z^d
                poly = np.array([c[k % m] for k in range(d, -d - 1, -1)])
                scale = np.max(np.abs(poly))
                if scale < 1e-12:
                    continue
                z = np.roots(np.where(np.abs(poly) < 1e-14 * scale, 0, poly))
                z = z[np.abs(np.abs(z) - 1) < 1e-5]
                out += [t for t in np.angle(z) if lo < t < hi]
        return out
    mid, half = (lo + hi) / 2, (hi - lo) / 2
    p3 = s.at(u, mid + half * np.array([-1.0, 0.0, 1.0]))[0]
    for o in others:
        if o.degree <= 2:
            a, b, c = o.f(p3)
            q2, q1, q0 = (a + c) / 2 - b, (c - a) / 2, b
            big = max(abs(a), abs(b), abs(c))
            if abs(q2) <= 1e-13 * big or o.degree == 1:
                if abs(q1) > 1e-13 * big:
                    out.append(-q0 / q1)
                continue
            disc = q1 * q1 - 4 * q2 * q0
            if disc < 0:
                continue
            q = -(q1 + math.copysign(math.sqrt(disc), q1)) / 2
            out += [q / q2] + ([q0 / q] if q else [])
        else:
            x = np.cos(math.pi * np.arange(5) / 4)
            z = np.roots(np.polyfit(x, o.f(s.at(u, mid + half * x)[0]), 4))
            out += list(z.real[np.abs(z.imag) < 1e-6])
    return [mid + half * t for t in out if -1 < t < 1]


def pieces(solid, s, u, span, circle, others):
    """The intervals of the line u of s on the boundary: (from, to, 1 if s's normal points out, else -1)."""
    lo, hi = span
    t = np.array(sorted([lo, hi] + crossings(s, u, lo, hi, circle, others)))
    m = (t[1:] + t[:-1]) / 2
    # ends that are nearer than this are one crossing found twice
    size = (t[1:] - t[:-1]) * (s.r if circle else 1.0) > 1e-9
    p = s.at(u, m)[0]
    a, b = solid.holds(p, s, True), solid.holds(p, s, False)
    out = []
    for i in np.nonzero((a != b) & size)[0]:
        sign = 1 if a[i] else -1
        if out and out[-1][2] == sign and abs(out[-1][1] - t[i]) < 1e-9:
            out[-1][1] = t[i + 1]
        else:
            out.append([t[i], t[i + 1], sign])
    return out


def on_line(solid, s, u, span, circle, others):
    """(area, volume, moments) per unit of u, and the pattern of the pieces."""
    total = np.zeros(5)
    found = pieces(solid, s, u, span, circle, others)
    for lo, hi, sign in found:
        cuts = np.linspace(lo, hi, 2 + int((hi - lo) / 1.6) if circle else 2)
        v = (cuts[:-1, None] + np.diff(cuts)[:, None] * UX).ravel()
        w = (np.diff(cuts)[:, None] * UW).ravel()
        p, n, j = s.at(u, v)
        flux = p * n * sign
        total += np.array([np.sum(w * j), np.sum(w * j * flux.sum(axis=1)) / 3, *((w * j) @ (p * flux) / 2)])
    return total, [sign for *_, sign in found]


def stations(solid, s, a, b):
    """Lines to look at first."""
    n = 97
    us = {a + (b - a) * (k + 0.37) / n for k in range(n)}
    if isinstance(s, Plane):  # between the ends of every solid, so that a narrow one is not missed
        ends = {a, b}
        for q in solid.boxes():
            x = s.local(q)[0]
            ends |= {float(min(x)), float(max(x))}
        ends = sorted(e for e in ends if a <= e <= b)
        us |= {p + (q - p) * k for p, q in zip(ends, ends[1:]) for k in (0.01, 0.5, 0.99) if q - p > 1e-9}
    return sorted(us)


def over(solid, s, others, box):
    (a, b), span, circle = s.lines(box)
    if span[1] - span[0] < 1e-9:
        return np.zeros(5)
    memo = {}

    def line(u):
        if u not in memo:
            memo[u] = on_line(solid, s, u, span, circle, others)
        return memo[u]

    # the places where the pattern of pieces changes: near those the ends move like a square root
    us = stations(solid, s, a, b)
    breaks = [a]
    for u0, u1 in zip(us[:-1], us[1:]):
        stack = [(u0, u1)]
        while stack:
            p, q = stack.pop()
            lp, lq = line(p), line(q)
            if lp[1] == lq[1]:
                continue
            while q - p > 1e-13 * max(1.0, abs(p), abs(q)):
                m = (p + q) / 2
                if not p < m < q:
                    break
                lm = line(m)
                if lm[1] == lp[1]:
                    p = m
                else:
                    if lm[1] != lq[1]:
                        stack.append((m, q))
                    q, lq = m, lm
            breaks.append((p + q) / 2)
    breaks = sorted(breaks + [b])
    total = np.zeros(5)
    for lo, hi in zip(breaks[:-1], breaks[1:]):
        if hi - lo < 1e-11:
            continue
        total += smooth_part(line, lo, hi)
    return total


def smooth_part(line, lo, hi, depth=0):
    """Gauss quadrature with the ends drawn out (u = lo + (hi - lo) (1 - cos(pi x)) / 2), halved until two orders agree.
    Kinks where a piece ends on one surface and then on another are found by the halving."""
    def gauss(p, q):
        x = p + (q - p) * UX
        return sum((q - p) * w * math.pi / 2 * math.sin(math.pi * t) * (hi - lo) * line(lo + (hi - lo) * (1 - math.cos(math.pi * t)) / 2)[0]
                   for t, w in zip(x, UW))

    def halve(p, q, whole, depth):
        m = (p + q) / 2
        left, right = gauss(p, m), gauss(m, q)
        if depth > 34 or np.all(np.abs(left + right - whole) <= 1e-11 * (np.abs(whole) + SCALE[0])):
            return left + right
        return halve(p, m, left, depth + 1) + halve(m, q, right, depth + 1)
    return halve(0.0, 1.0, gauss(0.0, 1.0), 0)


SCALE = [np.ones(5)]


def region(solid):
    size = np.ptp(solid.box, axis=0).max()
    return corners(solid.box.min(axis=0) - 1e-3 * size, solid.box.max(axis=0) + 1e-3 * size)


def extent(solids):
    """The box around solids: the farthest points of their boundaries, found by golden section between lines."""
    best = np.full(6, -np.inf)
    ways = np.concatenate([-np.eye(3), np.eye(3)])
    for solid in solids:
        surfaces = list(solid.surfaces().values())
        for s in surfaces:
            others = [o for o in surfaces if o is not s]
            (a, b), span, circle = s.lines(region(solid))
            memo = {}

            def far(u):
                if u not in memo:
                    v = [np.linspace(p, q, 65 if circle else 2) for p, q, _ in pieces(solid, s, u, span, circle, others)]
                    memo[u] = (s.at(u, np.concatenate(v))[0] @ ways.T).max(axis=0) if v else np.full(6, -np.inf)
                return memo[u]
            us = stations(solid, s, a, b)
            table = np.array([far(u) for u in us])
            for k in range(6):
                i = int(np.argmax(table[:, k]))
                if table[i, k] < best[k] - 0.02 * abs(best[k]) - 0.1:
                    continue
                p, q = us[max(i - 1, 0)], us[min(i + 1, len(us) - 1)]
                for _ in range(50):
                    x, y = p + (q - p) * 0.382, p + (q - p) * 0.618
                    p, q = (p, y) if far(x)[k] >= far(y)[k] else (x, q)
                best[k] = max([best[k]] + [v[k] for v in memo.values()])
    return -best[:3], best[3:]


def measure(solid):
    """Volume, area and centre of mass."""
    size = np.ptp(solid.box, axis=0).max()
    SCALE[0] = np.array([size ** 2, size ** 3, *[size ** 4] * 3])
    surfaces = list(solid.surfaces().values())
    box = region(solid)
    total = sum(over(solid, s, [o for o in surfaces if o is not s], box) for s in surfaces)
    return total[1], total[0], total[2:] / total[1]
