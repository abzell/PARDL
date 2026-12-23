"""Volume, area, first moments and box of pieces made from a profile, without a CAD kernel: a prism between two
end surfaces, a sector of a revolution, and a slab whose two faces differ (a bevelled edge).

A profile is a list of loops of segments in plane coordinates (u, v): ("L", a, b), ("A", a, m, b) through three
points, ("C", c, r) or ("P", c, r, a0, a1) by angles. Integrals over its inside are sums over the
segments of the signed fan from the origin to the segment (Green's theorem in polar form), so a loop that is
a hole counts negative whichever way it runs. All integrals are Gauss quadrature of smooth functions.

A piece is measured as `Measure`: they add up, and faces where two pieces touch are taken off twice.
"""
import math

import numpy as np

GX, GW = np.polynomial.legendre.leggauss(32)
UX, UW = (GX + 1) / 2, GW / 2


class Measure:
    def __init__(self, volume=0.0, area=0.0, moment=(0, 0, 0), points=None):
        self.volume, self.area, self.moment = volume, area, np.array(moment, float)
        self.lo, self.hi = points if points is not None else (np.full(3, np.inf), np.full(3, -np.inf))

    def __add__(self, o):
        return Measure(self.volume + o.volume, self.area + o.area, self.moment + o.moment,
                       (np.minimum(self.lo, o.lo), np.maximum(self.hi, o.hi)))

    def less(self, o):
        """A part taken out of a larger one: its volume only."""
        return Measure(self.volume - o.volume, self.area, self.moment - o.moment, (self.lo, self.hi))

    def touching(self, area):
        return Measure(self.volume, self.area - 2 * area, self.moment, (self.lo, self.hi))

    def moved(self, m):
        """By a 4 x 4 matrix; the box is left out."""
        m = np.asarray(m, float)
        return Measure(self.volume, self.area, m[:3, :3] @ self.moment + self.volume * m[:3, 3])

    @property
    def centre(self):
        return self.moment / self.volume


def curve(seg):
    """The segment as functions of s in [0, 1]: the points and their derivatives."""
    if seg[0] == "L":
        a, b = np.array(seg[1], float), np.array(seg[2], float)
        return (lambda s: a + np.multiply.outer(s, b - a)), (lambda s: np.broadcast_to(b - a, (len(s), 2)))
    if seg[0] == "A":
        a, m, b = (np.array(p, float) for p in seg[1:4])
        k = 2 * np.array([m - a, b - a])
        c = np.linalg.solve(k, [m @ m - a @ a, b @ b - a @ a])
        r = np.linalg.norm(a - c)
        a0, am, a1 = (math.atan2(*(p - c)[::-1]) for p in (a, m, b))
        turn = (a1 - a0) % (2 * math.pi)
        if (am - a0) % (2 * math.pi) > turn:
            turn -= 2 * math.pi
        a1 = a0 + turn
    elif seg[0] == "C":
        c, r, a0, a1 = np.array(seg[1], float), seg[2], 0.0, 2 * math.pi
    else:
        c, r, a0, a1 = np.array(seg[1], float), seg[2], seg[3], seg[4]
    w = a1 - a0
    return ((lambda s: c + r * np.stack([np.cos(a0 + w * s), np.sin(a0 + w * s)], axis=1)),
            (lambda s: r * w * np.stack([-np.sin(a0 + w * s), np.cos(a0 + w * s)], axis=1)))


class Profile:
    def __init__(self, loops):
        """The first loop is the outer one, the others are holes."""
        self.rim, area, inside = [], [], []
        for k, loop in enumerate(loops):
            here = []
            for seg in loop:
                p, d = curve(seg)
                n = 1 if seg[0] == "L" else 4
                s = np.add.outer(np.arange(n), UX).ravel() / n
                w = np.tile(UW, n) / n
                here.append((p(s), d(s), w))
                self.rim.append((p, *here[-1]))
            a = sum(np.sum(w * (p[:, 0] * d[:, 1] - p[:, 1] * d[:, 0])) / 2 for p, d, w in here)
            sign = (1 if k == 0 else -1) * math.copysign(1, a)
            for p, d, w in here:
                cross = sign * w * (p[:, 0] * d[:, 1] - p[:, 1] * d[:, 0])
                for t, wt in zip(UX, UW):
                    inside.append(np.column_stack([t * p, wt * t * cross]))
        self.inside = np.concatenate(inside)
        self.area = float(self.inside[:, 2].sum())

    def over(self, f):
        """The integral of f(q) over the profile's inside, q an array of points."""
        return self.inside[:, 2] @ f(self.inside[:, :2])

    def around(self, f):
        return sum((w * np.linalg.norm(d, axis=1)) @ f(p) for _, p, d, w in self.rim)

    def most(self, f):
        """The largest value of f(q) on the outline."""
        best = -np.inf
        for c, *_ in self.rim:
            s = np.linspace(0, 1, 721)
            v = f(c(s))
            i = int(np.argmax(v))
            lo, hi = s[max(i - 1, 0)], s[min(i + 1, 720)]
            for _ in range(60):
                a, b = lo + (hi - lo) * 0.382, lo + (hi - lo) * 0.618
                fa, fb = f(c(np.array([a, b])))
                lo, hi = (lo, b) if fa > fb else (a, hi)
            best = max(best, v[i], float(f(c(np.array([(lo + hi) / 2])))[0]))
        return best


def level(o, x, y, t, point, normal):
    """The end of a prism on a plane: its height along t at q, and its area per area of the profile."""
    k = normal @ t
    return (lambda q: ((point - o) @ normal - q[:, 0] * (x @ normal) - q[:, 1] * (y @ normal)) / k), (lambda q: np.full(len(q), 1 / abs(k)))


def on_tube(o, x, y, t, point, axis, r, side):
    """The end on a round bar around the line through `point` along `axis`, on its side along t (1 or -1)."""
    axis = axis / np.linalg.norm(axis)
    assert abs(axis @ t) < 1e-9
    w = np.cross(axis, t)

    def away(q):
        return q[:, 0] * (x @ w) + q[:, 1] * (y @ w) - (point - o) @ w
    return ((lambda q: (point - o) @ t + side * np.sqrt(r * r - away(q) ** 2)), (lambda q: r / np.sqrt(r * r - away(q) ** 2)))


def prism(profile, o, x, y, start, end):
    """Along t = x × y between two ends (height, area factor)."""
    o, x, y = (np.array(v, float) for v in (o, x, y))
    t = np.cross(x, y)
    (z0, g0), (z1, g1) = start, end
    vol = profile.over(lambda q: z1(q) - z0(q))
    mom = (vol * o + profile.over(lambda q: q[:, 0] * (z1(q) - z0(q))) * x + profile.over(lambda q: q[:, 1] * (z1(q) - z0(q))) * y
           + profile.over(lambda q: (z1(q) ** 2 - z0(q) ** 2) / 2) * t)
    area = profile.over(g0) + profile.over(g1) + profile.around(lambda q: z1(q) - z0(q))

    def far(d):
        return max(profile.most(lambda q: q[:, 0] * (x @ d) + q[:, 1] * (y @ d) + z(q) * (t @ d)) for z in (z0, z1)) + o @ d
    return Measure(vol, area, mom, box(far))


def slab(profile, o, x, y, height):
    o, x, y = (np.array(v, float) for v in (o, x, y))
    t = np.cross(x, y)
    lo, hi = sorted((0.0, height))
    return prism(profile, o, x, y, level(o, x, y, t, o + lo * t, t), level(o, x, y, t, o + hi * t, t))


def box(far):
    return -np.array([far(-e) for e in np.eye(3)]), np.array([far(e) for e in np.eye(3)])


def sector(profile, o, x, y, centre, axis, angle):
    """The profile in the plane (o; x, y), which holds the axis, turned about it by `angle` (radians)."""
    o, x, y, centre, axis = (np.array(v, float) for v in (o, x, y, centre, axis))
    axis = axis / np.linalg.norm(axis)
    qc = profile.over(lambda q: q[:, 0]) / profile.area, profile.over(lambda q: q[:, 1]) / profile.area
    e = o + qc[0] * x + qc[1] * y - centre
    e = e - (e @ axis) * axis
    e /= np.linalg.norm(e)
    f = np.cross(axis, e)

    def rho(q):
        return (o - centre) @ e + q[:, 0] * (x @ e) + q[:, 1] * (y @ e)

    def along(q):
        return (o - centre) @ axis + q[:, 0] * (x @ axis) + q[:, 1] * (y @ axis)
    vol = angle * profile.over(rho)
    second = profile.over(lambda q: rho(q) ** 2)
    mom = (vol * centre + second * (math.sin(angle) * e + (1 - math.cos(angle)) * f) + angle * profile.over(lambda q: rho(q) * along(q)) * axis)
    area = 2 * profile.area + angle * profile.around(rho)

    def far(d):
        a = math.atan2(f @ d, e @ d) % (2 * math.pi)
        c = [math.cos(p) * (e @ d) + math.sin(p) * (f @ d) for p in [0.0, angle] + ([a] if a < angle else [])]
        return max(profile.most(lambda q: rho(q) * k + along(q) * (axis @ d)) for k in c) + centre @ d
    return Measure(vol, area, mom, box(far))


def ruled(points_a, points_b):
    """The solid between two polygons in space with the same number of corners, sides ruled (both ways round)."""
    a, b = np.array(points_a, float), np.array(points_b, float)
    n, o = len(a), a.mean(axis=0)
    total = np.zeros(5)

    def patch(p00, p10, p01, p11):
        s, t = np.meshgrid(UX, UX)
        w = np.outer(UW, UW).ravel()
        s, t = s.ravel()[:, None], t.ravel()[:, None]
        p = (1 - t) * ((1 - s) * p00 + s * p10) + t * ((1 - s) * p01 + s * p11) - o
        nn = np.cross((1 - t) * (p10 - p00) + t * (p11 - p01), (1 - s) * (p01 - p00) + s * (p11 - p10))
        return np.array([w @ np.linalg.norm(nn, axis=1), w @ (p * nn).sum(axis=1) / 3, *(w @ (p * p * nn) / 2)])
    for i in range(n):
        j = (i + 1) % n
        total += patch(a[i], a[j], b[i], b[j])
        for ring, sign in ((a, -1), (b, 1)):
            c = ring.mean(axis=0)
            part = sign * patch(c, c, ring[j], ring[i])
            total[1:] += part[1:]
    for ring in (a, b):
        total[0] += np.linalg.norm(sum(np.cross(ring[i] - o, ring[(i + 1) % n] - o) for i in range(n))) / 2
    sign = math.copysign(1, total[1])
    vol = sign * total[1]
    pts = np.concatenate([a, b])
    return Measure(vol, total[0], sign * total[2:] + vol * o, (pts.min(axis=0), pts.max(axis=0)))
