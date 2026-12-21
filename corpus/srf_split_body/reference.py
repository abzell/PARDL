"""Independent build123d model of the same part (CI only; never part of the product)."""
import json
from math import cos, sin, pi, tan, radians
from build123d import *

import math
import types
_SRC = '"""The constructions of spec/surfaces.md as formulas: curves by normalized arc length, the Coons\npatches of § Boundary and § Fill, the quintic blend of § Blends and the fillet cross-sections of\n§ Conic and curvature-continuous fillets.\n\nThis file is plain Python with numpy and no CAD kernel. gen_surfaces.py integrates the formulas by\nquadrature for the expected values; each case\'s reference model (reference.py) carries a copy of this\nfile\'s text and fits the same formulas with the kernel of build123d, as a cross-check.\n"""\nimport math\n\nimport numpy as np\n\n\ndef unit(v):\n    v = np.asarray(v, float)\n    return v / np.linalg.norm(v)\n\n\nclass Line:\n    """A straight curve from a to b."""\n\n    closed = False\n\n    def __init__(self, a, b):\n        self.a, self.b = np.asarray(a, float), np.asarray(b, float)\n\n    def p(self, t):\n        return self.a + t * (self.b - self.a)\n\n    def d(self, t):\n        return self.b - self.a\n\n    def dd(self, t):\n        return np.zeros(3)\n\n\nclass Arc:\n    """A circular arc about c in the plane of the unit vectors e1, e2 (e2 = n x e1), from angle a0 to\n    a1 (a1 > a0: counterclockwise about n). A full circle has a1 = a0 + 2 pi."""\n\n    def __init__(self, c, e1, e2, r, a0, a1):\n        self.c, self.e1, self.e2 = np.asarray(c, float), unit(e1), unit(e2)\n        self.r, self.a0, self.a1 = float(r), float(a0), float(a1)\n        self.closed = abs(abs(a1 - a0) - 2 * math.pi) < 1e-12\n\n    def p(self, t):\n        th = self.a0 + t * (self.a1 - self.a0)\n        return self.c + self.r * (math.cos(th) * self.e1 + math.sin(th) * self.e2)\n\n    def d(self, t):\n        th = self.a0 + t * (self.a1 - self.a0)\n        w = self.a1 - self.a0\n        return self.r * w * (-math.sin(th) * self.e1 + math.cos(th) * self.e2)\n\n    def dd(self, t):\n        th = self.a0 + t * (self.a1 - self.a0)\n        w = self.a1 - self.a0\n        return -self.r * w * w * (math.cos(th) * self.e1 + math.sin(th) * self.e2)\n\n\ndef arc3(start, through, end):\n    """The arc from start through `through` to end (three points in space)."""\n    s, m, e = (np.asarray(x, float) for x in (start, through, end))\n    n = unit(np.cross(m - s, e - s))\n    # the centre: equidistant from the three points, in their plane\n    a, b = m - s, e - s\n    ab = np.cross(a, b)\n    c = s + (np.dot(a, a) * np.cross(b, ab) + np.dot(b, b) * np.cross(ab, a)) / (2 * np.dot(ab, ab))\n    r = float(np.linalg.norm(s - c))\n    e1 = unit(s - c)\n    e2 = np.cross(n, e1)\n\n    def ang(p):\n        q = p - c\n        return math.atan2(float(np.dot(q, e2)), float(np.dot(q, e1))) % (2 * math.pi)\n\n    return Arc(c, e1, e2, r, 0.0, ang(e))\n\n\ndef circle(c, e1, e2, r):\n    """A sketch circle: from angle 0 on the sketch\'s x axis e1, counterclockwise about e1 x e2."""\n    return Arc(c, e1, e2, r, 0.0, 2 * math.pi)\n\n\nclass Reversed:\n    """A curve read the other way."""\n\n    def __init__(self, k):\n        self.k, self.closed = k, k.closed\n\n    def p(self, t):\n        return self.k.p(1 - t)\n\n    def d(self, t):\n        return -self.k.d(1 - t)\n\n    def dd(self, t):\n        return self.k.dd(1 - t)\n\n\nclass Point:\n    """A side collapsed into a point (a three-sided fill)."""\n\n    closed = False\n\n    def __init__(self, q):\n        self.q = np.asarray(q, float)\n\n    def p(self, t):\n        return self.q\n\n    def d(self, t):\n        return np.zeros(3)\n\n    def dd(self, t):\n        return np.zeros(3)\n\n\n# --- Coons patches (spec/surfaces.md § Boundary, § Fill) -------------------------------------------\n\ndef H(t):\n    """The cubic Hermite basis H0, H1, H2, H3."""\n    return (2 * t**3 - 3 * t**2 + 1, -2 * t**3 + 3 * t**2, t**3 - 2 * t**2 + t, t**3 - t**2)\n\n\ndef deriv(f, x, h=1e-4):\n    """A derivative of a smooth function by Richardson-extrapolated central differences."""\n    d1 = (f(x + h) - f(x - h)) / (2 * h)\n    d2 = (f(x + h / 2) - f(x - h / 2)) / h\n    return (4 * d2 - d1) / 3\n\n\nclass Coons:\n    """The boundary patch: C1 (v = 0) and C2 (v = 1) run along u, C3 (u = 0) and C4 (u = 1) along v.\n\n    `g1` maps a side index (1..4) to the outward conormal k(t) of the face the side lies on; those sides\n    are G1 with magnitude tm times the distance to the opposite side; without any, the bilinearly\n    blended patch. `collapsed` marks side 2 as a point (a three-sided fill)."""\n\n    def __init__(self, c1, c2, c3, c4, g1=None, tm=1.0, collapsed=False):\n        self.c = {1: c1, 2: c2, 3: c3, 4: c4}\n        self.g1 = g1 or {}\n        self.tm = tm\n        self.collapsed = collapsed\n        self.P00, self.P10 = c1.p(0.0), c1.p(1.0)\n        self.P01, self.P11 = c2.p(0.0), c2.p(1.0)\n        for name, a, b in (("P00", c1.p(0.0), c3.p(0.0)), ("P10", c1.p(1.0), c4.p(0.0)),\n                           ("P01", c2.p(0.0), c3.p(1.0)), ("P11", c2.p(1.0), c4.p(1.0))):\n            assert np.linalg.norm(a - b) < 1e-9, (name, a, b)\n        if self.g1:\n            self._corners()\n\n    def g0(self, u, v):\n        c = self.c\n        return ((1 - v) * c[1].p(u) + v * c[2].p(u) + (1 - u) * c[3].p(v) + u * c[4].p(v)\n                - ((1 - u) * (1 - v) * self.P00 + u * (1 - v) * self.P10 + (1 - u) * v * self.P01\n                   + u * v * self.P11))\n\n    def _g0_cross(self, k, t):\n        """The cross derivative of the G0 patch along side k."""\n        c = self.c\n        if k in (1, 2):\n            v = 0.0 if k == 1 else 1.0\n            return (c[2].p(t) - c[1].p(t) + (1 - t) * c[3].d(v) + t * c[4].d(v)\n                    - (-(1 - t) * self.P00 - t * self.P10 + (1 - t) * self.P01 + t * self.P11))\n        u = 0.0 if k == 3 else 1.0\n        return (c[4].p(t) - c[3].p(t) + (1 - t) * c[1].d(u) + t * c[2].d(u)\n                - (-(1 - t) * self.P00 + (1 - t) * self.P10 - t * self.P01 + t * self.P11))\n\n    def D(self, k, t):\n        """The cross derivative D_k at parameter t of side k."""\n        if self.collapsed and k == 2:\n            return np.zeros(3)\n        if k in self.g1:\n            c = self.c\n            opp = {1: 2, 2: 1, 3: 4, 4: 3}[k]\n            m = self.tm * float(np.linalg.norm(c[opp].p(t) - c[k].p(t)))\n            sign = 1.0 if k in (1, 3) else -1.0\n            return sign * m * unit(self.g1[k](t))\n        return self._g0_cross(k, t)\n\n    def _corners(self):\n        D = self.D\n        # derivatives of each side\'s cross derivative along the side, at its two ends\n        self.dD = {(k, e): (np.zeros(3) if (self.collapsed and k == 2) else deriv(lambda t: D(k, t), e))\n                   for k in (1, 2, 3, 4) for e in (0.0, 1.0)}\n\n    def twist(self, a, b, u, v):\n        """Gregory\'s twist at the corner (a, b)."""\n        if self.collapsed and b == 1.0:\n            return np.zeros(3)\n        s, w = abs(u - a), abs(v - b)\n        if s + w == 0:\n            return np.zeros(3)\n        du = self.dD[(3 if a == 0.0 else 4, b)]   # D of the side u = a, along v\n        dv = self.dD[(1 if b == 0.0 else 2, a)]   # D of the side v = b, along u\n        return (s * du + w * dv) / (s + w)\n\n    def __call__(self, u, v):\n        if not self.g1:\n            return self.g0(u, v)\n        c, D = self.c, self.D\n        hu, hv = H(u), H(v)\n        pu = hu[0] * c[3].p(v) + hu[1] * c[4].p(v) + hu[2] * D(3, v) + hu[3] * D(4, v)\n        pv = hv[0] * c[1].p(u) + hv[1] * c[2].p(u) + hv[2] * D(1, u) + hv[3] * D(2, u)\n        Q = {(0, 0): self.P00, (1, 0): self.P10, (0, 1): self.P01, (1, 1): self.P11,\n             (2, 0): D(3, 0.0), (2, 1): D(3, 1.0), (3, 0): D(4, 0.0), (3, 1): D(4, 1.0),\n             (0, 2): D(1, 0.0), (1, 2): D(1, 1.0), (0, 3): D(2, 0.0), (1, 3): D(2, 1.0),\n             (2, 2): self.twist(0.0, 0.0, u, v), (3, 2): self.twist(1.0, 0.0, u, v),\n             (2, 3): self.twist(0.0, 1.0, u, v), (3, 3): self.twist(1.0, 1.0, u, v)}\n        puv = sum(hu[i] * hv[j] * q for (i, j), q in Q.items())\n        return pu + pv - puv\n\n\ndef fill_patch(curves, g1=None, tm=1.0):\n    """§ Fill: three or four curves of a loop, as a boundary patch. `g1` maps a curve\'s index in the loop\n    (1..n) to its face\'s outward conormal at the curve\'s own parameter."""\n    g1 = g1 or {}\n    if len(curves) == 4:\n        c1, c2, c3, c4 = curves\n        # boundary u = [C1, C3 reversed], v = [C4 reversed, C2]: loop curve -> (side, reversed)\n        sides = {1: (1, False), 3: (2, True), 4: (3, True), 2: (4, False)}\n        patch = (c1, Reversed(c3), Reversed(c4), c2)\n        collapsed = False\n    else:\n        c1, c2, c3 = curves\n        sides = {1: (1, False), 3: (3, True), 2: (4, False)}\n        patch = (c1, Point(c2.p(1.0)), Reversed(c3), c2)\n        collapsed = True\n    g = {}\n    for k, f in g1.items():\n        side, rev = sides[k]\n        g[side] = (lambda f: (lambda t: f(1 - t)))(f) if rev else f\n    return Coons(*patch, g1=g, tm=tm, collapsed=collapsed)\n\n\n# --- the blend (spec/surfaces.md § Blends) ------------------------------------------------------------\n\ndef G(v):\n    """The quintic Hermite basis G0 .. G5."""\n    return (1 - 10 * v**3 + 15 * v**4 - 6 * v**5,\n            v - 6 * v**3 + 8 * v**4 - 3 * v**5,\n            (v**2 - 3 * v**3 + 3 * v**4 - v**5) / 2,\n            (v**3 - 2 * v**4 + v**5) / 2,\n            -4 * v**3 + 7 * v**4 - 3 * v**5,\n            10 * v**3 - 15 * v**4 + 6 * v**5)\n\n\nclass Blend:\n    """A(u), B(u): the two edges; side data (continuity, conormal k(u), normal n(u), curvature kappa(u))\n    for each side; mu: the tangent magnitudes."""\n\n    def __init__(self, A, B, side_a, side_b, mu=(1.0, 1.0)):\n        self.A, self.B, self.sa, self.sb, self.mu = A, B, side_a, side_b, mu\n\n    def __call__(self, u, v):\n        a, b = self.A.p(u), self.B.p(u)\n        dist = float(np.linalg.norm(b - a))\n        ca, ka, na, kpa = self.sa\n        cb, kb, nb, kpb = self.sb\n        ma, mb = self.mu[0] * dist, self.mu[1] * dist\n        av = (b - a) if ca == "G0" else ma * unit(ka(u))\n        avv = ma * ma * kpa(u) * unit(na(u)) if ca == "G2" else np.zeros(3)\n        bv = (b - a) if cb == "G0" else -mb * unit(kb(u))\n        bvv = mb * mb * kpb(u) * unit(nb(u)) if cb == "G2" else np.zeros(3)\n        g = G(v)\n        return g[0] * a + g[1] * av + g[2] * avv + g[3] * bvv + g[4] * bv + g[5] * b\n\n\n# --- fillet cross-sections (spec/surfaces.md § Conic and curvature-continuous fillets) ----------------\n\ndef bezier(P, t, w=None):\n    """A (rational) Bezier curve\'s point."""\n    n = len(P) - 1\n    P = [np.asarray(p, float) for p in P]\n    w = w or [1.0] * (n + 1)\n    b = [math.comb(n, i) * t**i * (1 - t) ** (n - i) * w[i] for i in range(n + 1)]\n    return sum(bi * p for bi, p in zip(b, P)) / sum(b)\n\n\ndef bezier_d(P, t, w=None):\n    """The derivative of a (rational) Bezier curve, from its numerator and denominator."""\n    n = len(P) - 1\n    P = [np.asarray(p, float) for p in P]\n    w = w or [1.0] * (n + 1)\n    b = [math.comb(n, i) * t**i * (1 - t) ** (n - i) for i in range(n + 1)]\n    db = [math.comb(n, i) * ((i * t ** (i - 1) if i else 0.0) * (1 - t) ** (n - i)\n                             - t**i * ((n - i) * (1 - t) ** (n - i - 1) if n - i else 0.0))\n          for i in range(n + 1)]\n    N = sum(bi * wi * p for bi, wi, p in zip(b, w, P))\n    W = sum(bi * wi for bi, wi in zip(b, w))\n    dN = sum(bi * wi * p for bi, wi, p in zip(db, w, P))\n    dW = sum(bi * wi for bi, wi in zip(db, w))\n    return (dN * W - N * dW) / (W * W)\n\n\ndef section(Ta, C, Tb, continuity, shape):\n    """Control points and weights of the cross-section from Ta to Tb about the corner C."""\n    Ta, C, Tb = (np.asarray(x, float) for x in (Ta, C, Tb))\n    if continuity == "G2":\n        return [Ta, Ta + shape * (C - Ta), C, Tb + shape * (C - Tb), Tb], None\n    return [Ta, C, Tb], [1.0, shape / (1 - shape), 1.0]\n'
SL = types.ModuleType('surflib')
exec(_SRC, SL.__dict__)
np = SL.np


from OCP.OCP.collections import Array2_gp_Pnt
from OCP.Approx import Approx_ParametrizationType
from OCP.gp import gp_Pnt
from OCP.GeomAPI import GeomAPI_PointsToBSplineSurface
from OCP.GeomAbs import GeomAbs_C2
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing


def fit(S, n=61):
    """The kernel's B-spline approximation of a formula surface, through an n x n grid."""
    arr = Array2_gp_Pnt(1, n, 1, n)
    for i in range(n):
        for j in range(n):
            p = S(i / (n - 1), j / (n - 1))
            arr.SetValue(i + 1, j + 1, gp_Pnt(float(p[0]), float(p[1]), float(p[2])))
    srf = GeomAPI_PointsToBSplineSurface(arr, Approx_ParametrizationType.Approx_IsoParametric, 3, 8,
                                         GeomAbs_C2, 1e-8).Surface()
    return Face(BRepBuilderAPI_MakeFace(srf, 1e-7).Face())


def sew(*faces):
    """Faces sewn along their common edges into one shell."""
    s = BRepBuilderAPI_Sewing(1e-6)
    for f in faces:
        s.Add(f.wrapped)
    s.Perform()
    return Shell(s.SewedShape())

blk = Box(60, 40, 30, align=(Align.MIN, Align.MIN, Align.MIN))
cy = Cylinder(50, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))
s = Cylinder(50, 50, align=(Align.CENTER, Align.CENTER, Align.MIN)).moved(Location((0, 0, -10))).faces().filter_by(GeomType.CYLINDER)[0]
ramp = Face(Polyline((-40, -10, 50), (70, -10, 50), (70, 50, 70), (-40, 50, 70), close=True))
post = Pos(-30, 0, 0) * extrude(Rectangle(20, 20, align=(Align.MIN, Align.MIN)), 100)
post = split(post, bisect_by=Plane(origin=(0, -10, 50), z_dir=(0, -1 / 3, 1)), keep=Keep.BOTTOM)
bodies = {'halves.above': (blk - cy, 'solid'), 'halves.below': (blk & cy, 'solid'),
          's': (Shell([s]), 'sheet'), 'ramp': (Shell([ramp]), 'sheet'), 'post': (post, 'solid')}


from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRep import BRep_Tool


def box(s):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(s.wrapped, b, False, False)
    p, q = b.CornerMin(), b.CornerMax()
    return [p.X(), p.Y(), p.Z()], [q.X(), q.Y(), q.Z()]


def free_edges(s):
    """Edges bounding one face only, a face's seam excluded."""
    count = {}
    for f in s.faces():
        for e in f.edges():
            if BRep_Tool.IsClosed_s(e.wrapped, f.wrapped):
                continue
            count[e] = count.get(e, 0) + 1
    return sum(1 for n in count.values() if n == 1)


def measure(s, kind):
    v, a = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(s.wrapped, v, 1e-12, False)
    BRepGProp.SurfaceProperties_s(s.wrapped, a, 1e-12)
    lo, hi = box(s)
    if kind == "sheet":
        c = a.CentreOfMass()
        return {"kind": "sheet", "area_mm2": a.Mass(), "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
                "bbox_min_mm": lo, "bbox_max_mm": hi,
                "topology": {"faces": len(s.faces()), "free_edges": free_edges(s)},
                "_a": a.Mass(), "_v": 0.0, "_vc": [0, 0, 0], "_ac": [c.X(), c.Y(), c.Z()]}
    c, ac = v.CentreOfMass(), a.CentreOfMass()
    return {"volume_mm3": v.Mass(), "center_of_mass_mm": [c.X(), c.Y(), c.Z()],
            "bbox_min_mm": lo, "bbox_max_mm": hi, "topology": {"solids": len(s.solids())},
            "_a": a.Mass(), "_v": v.Mass(), "_vc": [c.X(), c.Y(), c.Z()], "_ac": [ac.X(), ac.Y(), ac.Z()]}


ms = {n: measure(s, k) for n, (s, k) in bodies.items()}
vol = sum(m["_v"] for m in ms.values())
area = sum(m["_a"] for m in ms.values())
if vol > 0:
    com = [sum(m["_v"] * m["_vc"][i] for m in ms.values()) / vol for i in range(3)]
else:
    com = [sum(m["_a"] * m["_ac"][i] for m in ms.values()) / area for i in range(3)]
out = {
    "volume_mm3": vol, "area_mm2": area, "center_of_mass_mm": com,
    "bbox_min_mm": [min(m["bbox_min_mm"][i] for m in ms.values()) for i in range(3)],
    "bbox_max_mm": [max(m["bbox_max_mm"][i] for m in ms.values()) for i in range(3)],
    "topology": {"solids": sum(m["topology"].get("solids", 0) for m in ms.values())},
    "bodies": {n: {k: v for k, v in m.items() if not k.startswith("_")} for n, m in ms.items()},
}
print(json.dumps(out))
