"""The constructions of spec/surfaces.md as formulas: curves by normalized arc length, the Coons
patches of § Boundary and § Fill, the quintic blend of § Blends and the fillet cross-sections of
§ Conic and curvature-continuous fillets.

This file is plain Python with numpy and no CAD kernel. gen_surfaces.py integrates the formulas by
quadrature for the expected values; each case's reference model (reference.py) carries a copy of this
file's text and fits the same formulas with the kernel of build123d, as a cross-check.
"""
import math

import numpy as np


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


class Line:
    """A straight curve from a to b."""

    closed = False

    def __init__(self, a, b):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)

    def p(self, t):
        return self.a + t * (self.b - self.a)

    def d(self, t):
        return self.b - self.a

    def dd(self, t):
        return np.zeros(3)


class Arc:
    """A circular arc about c in the plane of the unit vectors e1, e2 (e2 = n x e1), from angle a0 to
    a1 (a1 > a0: counterclockwise about n). A full circle has a1 = a0 + 2 pi."""

    def __init__(self, c, e1, e2, r, a0, a1):
        self.c, self.e1, self.e2 = np.asarray(c, float), unit(e1), unit(e2)
        self.r, self.a0, self.a1 = float(r), float(a0), float(a1)
        self.closed = abs(abs(a1 - a0) - 2 * math.pi) < 1e-12

    def p(self, t):
        th = self.a0 + t * (self.a1 - self.a0)
        return self.c + self.r * (math.cos(th) * self.e1 + math.sin(th) * self.e2)

    def d(self, t):
        th = self.a0 + t * (self.a1 - self.a0)
        w = self.a1 - self.a0
        return self.r * w * (-math.sin(th) * self.e1 + math.cos(th) * self.e2)

    def dd(self, t):
        th = self.a0 + t * (self.a1 - self.a0)
        w = self.a1 - self.a0
        return -self.r * w * w * (math.cos(th) * self.e1 + math.sin(th) * self.e2)


def arc3(start, through, end):
    """The arc from start through `through` to end (three points in space)."""
    s, m, e = (np.asarray(x, float) for x in (start, through, end))
    n = unit(np.cross(m - s, e - s))
    # the centre: equidistant from the three points, in their plane
    a, b = m - s, e - s
    ab = np.cross(a, b)
    c = s + (np.dot(a, a) * np.cross(b, ab) + np.dot(b, b) * np.cross(ab, a)) / (2 * np.dot(ab, ab))
    r = float(np.linalg.norm(s - c))
    e1 = unit(s - c)
    e2 = np.cross(n, e1)

    def ang(p):
        q = p - c
        return math.atan2(float(np.dot(q, e2)), float(np.dot(q, e1))) % (2 * math.pi)

    return Arc(c, e1, e2, r, 0.0, ang(e))


def circle(c, e1, e2, r):
    """A sketch circle: from angle 0 on the sketch's x axis e1, counterclockwise about e1 x e2."""
    return Arc(c, e1, e2, r, 0.0, 2 * math.pi)


class Reversed:
    """A curve read the other way."""

    def __init__(self, k):
        self.k, self.closed = k, k.closed

    def p(self, t):
        return self.k.p(1 - t)

    def d(self, t):
        return -self.k.d(1 - t)

    def dd(self, t):
        return self.k.dd(1 - t)


class Point:
    """A side collapsed into a point (a three-sided fill)."""

    closed = False

    def __init__(self, q):
        self.q = np.asarray(q, float)

    def p(self, t):
        return self.q

    def d(self, t):
        return np.zeros(3)

    def dd(self, t):
        return np.zeros(3)


# --- Coons patches (spec/surfaces.md § Boundary, § Fill) -------------------------------------------

def H(t):
    """The cubic Hermite basis H0, H1, H2, H3."""
    return (2 * t**3 - 3 * t**2 + 1, -2 * t**3 + 3 * t**2, t**3 - 2 * t**2 + t, t**3 - t**2)


def deriv(f, x, h=1e-4):
    """A derivative of a smooth function by Richardson-extrapolated central differences."""
    d1 = (f(x + h) - f(x - h)) / (2 * h)
    d2 = (f(x + h / 2) - f(x - h / 2)) / h
    return (4 * d2 - d1) / 3


class Coons:
    """The boundary patch: C1 (v = 0) and C2 (v = 1) run along u, C3 (u = 0) and C4 (u = 1) along v.

    `g1` maps a side index (1..4) to the outward conormal k(t) of the face the side lies on; those sides
    are G1 with magnitude tm times the distance to the opposite side; without any, the bilinearly
    blended patch. `collapsed` marks side 2 as a point (a three-sided fill)."""

    def __init__(self, c1, c2, c3, c4, g1=None, tm=1.0, collapsed=False):
        self.c = {1: c1, 2: c2, 3: c3, 4: c4}
        self.g1 = g1 or {}
        self.tm = tm
        self.collapsed = collapsed
        self.P00, self.P10 = c1.p(0.0), c1.p(1.0)
        self.P01, self.P11 = c2.p(0.0), c2.p(1.0)
        for name, a, b in (("P00", c1.p(0.0), c3.p(0.0)), ("P10", c1.p(1.0), c4.p(0.0)),
                           ("P01", c2.p(0.0), c3.p(1.0)), ("P11", c2.p(1.0), c4.p(1.0))):
            assert np.linalg.norm(a - b) < 1e-9, (name, a, b)
        if self.g1:
            self._corners()

    def g0(self, u, v):
        c = self.c
        return ((1 - v) * c[1].p(u) + v * c[2].p(u) + (1 - u) * c[3].p(v) + u * c[4].p(v)
                - ((1 - u) * (1 - v) * self.P00 + u * (1 - v) * self.P10 + (1 - u) * v * self.P01
                   + u * v * self.P11))

    def _g0_cross(self, k, t):
        """The cross derivative of the G0 patch along side k."""
        c = self.c
        if k in (1, 2):
            v = 0.0 if k == 1 else 1.0
            return (c[2].p(t) - c[1].p(t) + (1 - t) * c[3].d(v) + t * c[4].d(v)
                    - (-(1 - t) * self.P00 - t * self.P10 + (1 - t) * self.P01 + t * self.P11))
        u = 0.0 if k == 3 else 1.0
        return (c[4].p(t) - c[3].p(t) + (1 - t) * c[1].d(u) + t * c[2].d(u)
                - (-(1 - t) * self.P00 + (1 - t) * self.P10 - t * self.P01 + t * self.P11))

    def D(self, k, t):
        """The cross derivative D_k at parameter t of side k."""
        if self.collapsed and k == 2:
            return np.zeros(3)
        if k in self.g1:
            c = self.c
            opp = {1: 2, 2: 1, 3: 4, 4: 3}[k]
            m = self.tm * float(np.linalg.norm(c[opp].p(t) - c[k].p(t)))
            sign = 1.0 if k in (1, 3) else -1.0
            return sign * m * unit(self.g1[k](t))
        return self._g0_cross(k, t)

    def _corners(self):
        D = self.D
        # derivatives of each side's cross derivative along the side, at its two ends
        self.dD = {(k, e): (np.zeros(3) if (self.collapsed and k == 2) else deriv(lambda t: D(k, t), e))
                   for k in (1, 2, 3, 4) for e in (0.0, 1.0)}

    def twist(self, a, b, u, v):
        """Gregory's twist at the corner (a, b)."""
        if self.collapsed and b == 1.0:
            return np.zeros(3)
        s, w = abs(u - a), abs(v - b)
        if s + w == 0:
            return np.zeros(3)
        du = self.dD[(3 if a == 0.0 else 4, b)]   # D of the side u = a, along v
        dv = self.dD[(1 if b == 0.0 else 2, a)]   # D of the side v = b, along u
        return (s * du + w * dv) / (s + w)

    def __call__(self, u, v):
        if not self.g1:
            return self.g0(u, v)
        c, D = self.c, self.D
        hu, hv = H(u), H(v)
        pu = hu[0] * c[3].p(v) + hu[1] * c[4].p(v) + hu[2] * D(3, v) + hu[3] * D(4, v)
        pv = hv[0] * c[1].p(u) + hv[1] * c[2].p(u) + hv[2] * D(1, u) + hv[3] * D(2, u)
        Q = {(0, 0): self.P00, (1, 0): self.P10, (0, 1): self.P01, (1, 1): self.P11,
             (2, 0): D(3, 0.0), (2, 1): D(3, 1.0), (3, 0): D(4, 0.0), (3, 1): D(4, 1.0),
             (0, 2): D(1, 0.0), (1, 2): D(1, 1.0), (0, 3): D(2, 0.0), (1, 3): D(2, 1.0),
             (2, 2): self.twist(0.0, 0.0, u, v), (3, 2): self.twist(1.0, 0.0, u, v),
             (2, 3): self.twist(0.0, 1.0, u, v), (3, 3): self.twist(1.0, 1.0, u, v)}
        puv = sum(hu[i] * hv[j] * q for (i, j), q in Q.items())
        return pu + pv - puv


def fill_patch(curves, g1=None, tm=1.0):
    """§ Fill: three or four curves of a loop, as a boundary patch. `g1` maps a curve's index in the loop
    (1..n) to its face's outward conormal at the curve's own parameter."""
    g1 = g1 or {}
    if len(curves) == 4:
        c1, c2, c3, c4 = curves
        # boundary u = [C1, C3 reversed], v = [C4 reversed, C2]: loop curve -> (side, reversed)
        sides = {1: (1, False), 3: (2, True), 4: (3, True), 2: (4, False)}
        patch = (c1, Reversed(c3), Reversed(c4), c2)
        collapsed = False
    else:
        c1, c2, c3 = curves
        sides = {1: (1, False), 3: (3, True), 2: (4, False)}
        patch = (c1, Point(c2.p(1.0)), Reversed(c3), c2)
        collapsed = True
    g = {}
    for k, f in g1.items():
        side, rev = sides[k]
        g[side] = (lambda f: (lambda t: f(1 - t)))(f) if rev else f
    return Coons(*patch, g1=g, tm=tm, collapsed=collapsed)


# --- the blend (spec/surfaces.md § Blends) ------------------------------------------------------------

def G(v):
    """The quintic Hermite basis G0 .. G5."""
    return (1 - 10 * v**3 + 15 * v**4 - 6 * v**5,
            v - 6 * v**3 + 8 * v**4 - 3 * v**5,
            (v**2 - 3 * v**3 + 3 * v**4 - v**5) / 2,
            (v**3 - 2 * v**4 + v**5) / 2,
            -4 * v**3 + 7 * v**4 - 3 * v**5,
            10 * v**3 - 15 * v**4 + 6 * v**5)


class Blend:
    """A(u), B(u): the two edges; side data (continuity, conormal k(u), normal n(u), curvature kappa(u))
    for each side; mu: the tangent magnitudes."""

    def __init__(self, A, B, side_a, side_b, mu=(1.0, 1.0)):
        self.A, self.B, self.sa, self.sb, self.mu = A, B, side_a, side_b, mu

    def __call__(self, u, v):
        a, b = self.A.p(u), self.B.p(u)
        dist = float(np.linalg.norm(b - a))
        ca, ka, na, kpa = self.sa
        cb, kb, nb, kpb = self.sb
        ma, mb = self.mu[0] * dist, self.mu[1] * dist
        av = (b - a) if ca == "G0" else ma * unit(ka(u))
        avv = ma * ma * kpa(u) * unit(na(u)) if ca == "G2" else np.zeros(3)
        bv = (b - a) if cb == "G0" else -mb * unit(kb(u))
        bvv = mb * mb * kpb(u) * unit(nb(u)) if cb == "G2" else np.zeros(3)
        g = G(v)
        return g[0] * a + g[1] * av + g[2] * avv + g[3] * bvv + g[4] * bv + g[5] * b


# --- fillet cross-sections (spec/surfaces.md § Conic and curvature-continuous fillets) ----------------

def bezier(P, t, w=None):
    """A (rational) Bezier curve's point."""
    n = len(P) - 1
    P = [np.asarray(p, float) for p in P]
    w = w or [1.0] * (n + 1)
    b = [math.comb(n, i) * t**i * (1 - t) ** (n - i) * w[i] for i in range(n + 1)]
    return sum(bi * p for bi, p in zip(b, P)) / sum(b)


def bezier_d(P, t, w=None):
    """The derivative of a (rational) Bezier curve, from its numerator and denominator."""
    n = len(P) - 1
    P = [np.asarray(p, float) for p in P]
    w = w or [1.0] * (n + 1)
    b = [math.comb(n, i) * t**i * (1 - t) ** (n - i) for i in range(n + 1)]
    db = [math.comb(n, i) * ((i * t ** (i - 1) if i else 0.0) * (1 - t) ** (n - i)
                             - t**i * ((n - i) * (1 - t) ** (n - i - 1) if n - i else 0.0))
          for i in range(n + 1)]
    N = sum(bi * wi * p for bi, wi, p in zip(b, w, P))
    W = sum(bi * wi for bi, wi in zip(b, w))
    dN = sum(bi * wi * p for bi, wi, p in zip(db, w, P))
    dW = sum(bi * wi for bi, wi in zip(db, w))
    return (dN * W - N * dW) / (W * W)


def section(Ta, C, Tb, continuity, shape):
    """Control points and weights of the cross-section from Ta to Tb about the corner C."""
    Ta, C, Tb = (np.asarray(x, float) for x in (Ta, C, Tb))
    if continuity == "G2":
        return [Ta, Ta + shape * (C - Ta), C, Tb + shape * (C - Tb), Tb], None
    return [Ta, C, Tb], [1.0, shape / (1 - shape), 1.0]
