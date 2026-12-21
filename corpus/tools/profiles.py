"""The structural profiles of the standard library (spec/weldments.md § Profiles).

The tables below are the sizes `library/std/profiles.toml` lists, from the dimension tables of the
cited standards. `section(shape, dims)` gives a profile's cross-section as loops of lines and arcs in
its (u, v) plane, origin at the centre of its bounding box (spec/weldments.md § Shapes), and
`props(loops)` its area, centroid and second moments by Green's theorem on the boundary. Every area is
checked against the shape's closed form (`closed_area`), and every listed mass per length against the
area times the density of steel (7850 kg/m^3) within 2 %.
"""
import math

PI = math.pi
STEEL = 7850.0  # kg/m^3
IN = 25.4
LB_FT = 0.45359237 / 0.3048  # kg/m per lb/ft

# --- the tables ------------------------------------------------------------------------------------

# EN 10365: h b tw tf r, mass kg/m
IPE = {80: (80, 46, 3.8, 5.2, 5, 6.0), 100: (100, 55, 4.1, 5.7, 7, 8.1), 120: (120, 64, 4.4, 6.3, 7, 10.4),
       140: (140, 73, 4.7, 6.9, 7, 12.9), 160: (160, 82, 5.0, 7.4, 9, 15.8), 180: (180, 91, 5.3, 8.0, 9, 18.8),
       200: (200, 100, 5.6, 8.5, 12, 22.4)}
HEA = {100: (96, 100, 5, 8, 12, 16.7), 120: (114, 120, 5, 8, 12, 19.9), 140: (133, 140, 5.5, 8.5, 12, 24.7),
       160: (152, 160, 6, 9, 15, 30.4), 180: (171, 180, 6, 9.5, 15, 35.5), 200: (190, 200, 6.5, 10, 18, 42.3)}
HEB = {100: (100, 100, 6, 10, 12, 20.4), 120: (120, 120, 6.5, 11, 12, 26.7), 140: (140, 140, 7, 12, 12, 33.7),
       160: (160, 160, 8, 13, 15, 42.6), 180: (180, 180, 8.5, 14, 15, 51.2), 200: (200, 200, 9, 15, 18, 61.3)}
UPE = {80: (80, 50, 4, 7, 10, 7.90), 100: (100, 55, 4.5, 7.5, 10, 9.82), 120: (120, 60, 5, 8, 12, 12.1),
       140: (140, 65, 5, 9, 12, 14.5), 160: (160, 70, 5.5, 9.5, 12, 17.0), 180: (180, 75, 5.5, 10.5, 12, 19.7),
       200: (200, 80, 6, 11, 13, 22.8)}
# EN 10056-1, equal legs: a t r1 r2, mass kg/m
ANGLE = {(40, 4): (40, 4, 6, 3, 2.42), (50, 5): (50, 5, 7, 3.5, 3.77), (60, 6): (60, 6, 8, 4, 5.42),
         (70, 7): (70, 7, 9, 4.5, 7.38), (80, 8): (80, 8, 10, 5, 9.63), (100, 10): (100, 10, 12, 6, 15.0)}
# EN 10219-2 (cold formed): (h, b, t) -> mass kg/m; corner radii by the standard's rule below
EN10219_RECT = {(40, 40, 3): 3.30, (50, 50, 4): 5.45, (60, 60, 4): 6.71, (80, 80, 5): 11.3, (100, 100, 5): 14.4,
                (100, 100, 8): 21.4, (80, 40, 3): 5.19, (100, 50, 4): 8.59, (120, 60, 5): 12.8}
EN10219_CHS = {(33.7, 2.6): 1.99, (48.3, 3.2): 3.56, (60.3, 3.2): 4.51, (76.1, 3.2): 5.75, (88.9, 4): 8.38,
               (114.3, 4): 10.9}
# EN 10210-2 (hot finished): (h, b, t) -> mass kg/m
EN10210_RECT = {(50, 50, 4): 5.64, (60, 60, 5): 8.42, (80, 80, 5): 11.6, (100, 100, 6): 17.4}
# ASTM A6 W shapes (inches): d bf tw tf r (= k_des - tf), mass lb/ft
W = {"W4x13": (4.16, 4.06, 0.280, 0.345, 0.25, 13), "W6x9": (5.90, 3.94, 0.170, 0.215, 0.25, 9),
     "W8x10": (7.89, 3.94, 0.170, 0.205, 0.30, 10), "W8x31": (8.00, 8.00, 0.285, 0.435, 0.394, 31),
     "W10x12": (9.87, 3.96, 0.19, 0.21, 0.30, 12)}
# ASTM A500 HSS (inches), nominal wall t; ro = 2t, ri = t: h b t, mass lb/ft
HSS = {"HSS3x3x3/16": (3, 3, 0.1875, 6.87), "HSS4x4x1/4": (4, 4, 0.25, 12.21),
       "HSS4x2x1/4": (4, 2, 0.25, 8.81), "HSS6x6x1/4": (6, 6, 0.25, 19.02)}


def num(x):
    """A number as the canonical form writes it."""
    s = repr(float(x))
    if s.endswith(".0"):
        s = s[:-2]
    return s


def size_text(x):
    return num(x)


def en10219_radii(t):
    """EN 10219-2 Table A.1 (external, internal corner radii for calculation)."""
    return (2 * t, t) if t <= 6 else (2.5 * t, 1.5 * t)


def build():
    """Every profile: (designation, family, standard, shape, unit, dims (in the unit), mass, mass unit)."""
    out = []
    for fam, table in (("IPE", IPE), ("HEA", HEA), ("HEB", HEB)):
        for size, (h, b, tw, tf, r, m) in table.items():
            out.append((f"{fam} {size}", fam, "EN 10365", "i", "mm",
                        {"h": h, "b": b, "tw": tw, "tf": tf, "r": r}, m, "kg/m"))
    for size, (h, b, tw, tf, r, m) in UPE.items():
        out.append((f"UPE {size}", "UPE", "EN 10365", "channel", "mm",
                    {"h": h, "b": b, "tw": tw, "tf": tf, "r": r}, m, "kg/m"))
    for (a, t), (_, _, r1, r2, m) in ANGLE.items():
        out.append((f"L {a}x{a}x{t}", "L", "EN 10056-1", "angle", "mm",
                    {"a": a, "b": a, "t": t, "r1": r1, "r2": r2}, m, "kg/m"))
    for (h, b, t), m in EN10219_RECT.items():
        ro, ri = en10219_radii(t)
        kind = "SHS" if h == b else "RHS"
        out.append((f"EN 10219 {kind} {size_text(h)}x{size_text(b)}x{size_text(t)}", f"EN 10219 {kind}",
                    "EN 10219-2", "rect_tube", "mm", {"h": h, "b": b, "t": t, "ro": ro, "ri": ri}, m, "kg/m"))
    for (d, t), m in EN10219_CHS.items():
        out.append((f"EN 10219 CHS {size_text(d)}x{size_text(t)}", "EN 10219 CHS", "EN 10219-2", "round_tube",
                    "mm", {"d": d, "t": t}, m, "kg/m"))
    for (h, b, t), m in EN10210_RECT.items():
        out.append((f"EN 10210 SHS {size_text(h)}x{size_text(b)}x{size_text(t)}", "EN 10210 SHS", "EN 10210-2",
                    "rect_tube", "mm", {"h": h, "b": b, "t": t, "ro": 1.5 * t, "ri": t}, m, "kg/m"))
    for name, (d, bf, tw, tf, r, m) in W.items():
        out.append((name, "W", "ASTM A6", "i", "in", {"h": d, "b": bf, "tw": tw, "tf": tf, "r": r}, m, "lb/ft"))
    for name, (h, b, t, m) in HSS.items():
        out.append((name, "HSS", "ASTM A500", "rect_tube", "in",
                    {"h": h, "b": b, "t": t, "ro": 2 * t, "ri": t}, m, "lb/ft"))
    return out


DIMS = {"i": ("h", "b", "tw", "tf", "r"), "channel": ("h", "b", "tw", "tf", "r"),
        "angle": ("a", "b", "t", "r1", "r2"), "rect_tube": ("h", "b", "t", "ro", "ri"),
        "round_tube": ("d", "t")}


def in_mm(p):
    """A profile's dimensions in mm and its mass per length in kg/m."""
    _, _, _, shape, unit, dims, m, mu = p
    k = IN if unit == "in" else 1.0
    return {key: v * k for key, v in dims.items()}, m * (LB_FT if mu == "lb/ft" else 1.0)


# --- sections --------------------------------------------------------------------------------------
# A loop is a list of segments ('L', p, q) and ('A', c, r, a0, a1) (from angle a0 to a1, radians,
# counterclockwise when a1 > a0), or [('C', c, r, sense)] for a full circle (sense +1 ccw, -1 cw).
# The outer loop runs counterclockwise, holes clockwise.

def _poly_with_fillets(pts):
    """A closed loop through `pts`, each (x, y, r, convex): a corner rounded by r (0: sharp)."""
    n = len(pts)
    corners = []
    for i in range(n):
        x, y, r = pts[i][0], pts[i][1], pts[i][2]
        if r == 0:
            corners.append(((x, y), (x, y), None))
            continue
        px, py = pts[i - 1][0], pts[i - 1][1]
        nx, ny = pts[(i + 1) % n][0], pts[(i + 1) % n][1]
        d0 = _unit((x - px, y - py))
        d1 = _unit((nx - x, ny - y))
        cross = d0[0] * d1[1] - d0[1] * d1[0]
        # 90 deg corners only: tangent points r back and r on
        a = (x - d0[0] * r, y - d0[1] * r)
        b = (x + d1[0] * r, y + d1[1] * r)
        # centre: from a, r along the inward normal of d0 (left for a left turn)
        nrm = (-d0[1], d0[0]) if cross > 0 else (d0[1], -d0[0])
        c = (a[0] + nrm[0] * r, a[1] + nrm[1] * r)
        a0 = math.atan2(a[1] - c[1], a[0] - c[0])
        a1 = math.atan2(b[1] - c[1], b[0] - c[0])
        if cross > 0:
            while a1 < a0:
                a1 += 2 * PI
        else:
            while a1 > a0:
                a1 -= 2 * PI
        corners.append((a, b, (c, r, a0, a1)))
    segs = []
    for i in range(n):
        a, b, arc = corners[i]
        if arc is not None:
            segs.append(("A",) + arc)
        nxt = corners[(i + 1) % n][0]
        if math.dist(b, nxt) > 1e-12:
            segs.append(("L", b, nxt))
    return segs


def _unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def _reverse(loop):
    out = []
    for s in reversed(loop):
        if s[0] == "L":
            out.append(("L", s[2], s[1]))
        elif s[0] == "A":
            out.append(("A", s[1], s[2], s[4], s[3]))
        else:
            out.append(("C", s[1], s[2], -s[3]))
    return out


def rounded_rect(w, h, r):
    x, y = w / 2, h / 2
    return _poly_with_fillets([(-x, -y, r), (x, -y, r), (x, y, r), (-x, y, r)])


def section(shape, d):
    """The loops of a section (dimensions in mm), outer first."""
    if shape == "i":
        h, b, tw, tf, r = d["h"], d["b"], d["tw"], d["tf"], d["r"]
        X, Y, w, f = b / 2, h / 2, tw / 2, h / 2 - tf
        return [_poly_with_fillets([(-X, -Y, 0), (X, -Y, 0), (X, -f, 0), (w, -f, r), (w, f, r), (X, f, 0),
                                    (X, Y, 0), (-X, Y, 0), (-X, f, 0), (-w, f, r), (-w, -f, r), (-X, -f, 0)])]
    if shape == "channel":
        h, b, tw, tf, r = d["h"], d["b"], d["tw"], d["tf"], d["r"]
        X, Y, f = b / 2, h / 2, h / 2 - tf
        w = -X + tw
        return [_poly_with_fillets([(-X, -Y, 0), (X, -Y, 0), (X, -f, 0), (w, -f, r), (w, f, r), (X, f, 0),
                                    (X, Y, 0), (-X, Y, 0)])]
    if shape == "angle":
        a, b, t, r1, r2 = d["a"], d["b"], d["t"], d["r1"], d["r2"]
        X, Y = b / 2, a / 2
        return [_poly_with_fillets([(-X, -Y, 0), (X, -Y, 0), (X, -Y + t, r2), (-X + t, -Y + t, r1),
                                    (-X + t, Y, r2), (-X, Y, 0)])]
    if shape == "rect_tube":
        h, b, t, ro, ri = d["h"], d["b"], d["t"], d["ro"], d["ri"]
        return [rounded_rect(b, h, ro), _reverse(rounded_rect(b - 2 * t, h - 2 * t, ri))]
    if shape == "round_tube":
        D, t = d["d"], d["t"]
        return [[("C", (0.0, 0.0), D / 2, 1)], [("C", (0.0, 0.0), D / 2 - t, -1)]]
    raise ValueError(shape)


def closed_area(shape, d):
    """The section's area by the shape's own formula (spec/weldments.md § Shapes)."""
    if shape == "i":
        h, b, tw, tf, r = d["h"], d["b"], d["tw"], d["tf"], d["r"]
        return b * h - (b - tw) * (h - 2 * tf) + (4 - PI) * r * r
    if shape == "channel":
        h, b, tw, tf, r = d["h"], d["b"], d["tw"], d["tf"], d["r"]
        return b * h - (b - tw) * (h - 2 * tf) + (2 - PI / 2) * r * r
    if shape == "angle":
        a, b, t, r1, r2 = d["a"], d["b"], d["t"], d["r1"], d["r2"]
        return t * (a + b - t) + (1 - PI / 4) * (r1 * r1 - 2 * r2 * r2)
    if shape == "rect_tube":
        h, b, t, ro, ri = d["h"], d["b"], d["t"], d["ro"], d["ri"]
        return b * h - (4 - PI) * ro * ro - ((b - 2 * t) * (h - 2 * t) - (4 - PI) * ri * ri)
    if shape == "round_tube":
        D, t = d["d"], d["t"]
        return PI / 4 * (D * D - (D - 2 * t) ** 2)
    raise ValueError(shape)


# Gauss-Legendre nodes on [-1, 1] (20 points): exact for the trigonometric polynomials of an arc
# well below 1e-15
_GL = None


def _gauss():
    global _GL
    if _GL is None:
        import numpy as np
        _GL = np.polynomial.legendre.leggauss(20)
    return _GL


def _seg_param(s):
    """(point(t), derivative(t)) on t in [0, 1]."""
    if s[0] == "L":
        p, q = s[1], s[2]
        return (lambda t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t),
                lambda t: (q[0] - p[0], q[1] - p[1]))
    if s[0] == "A":
        c, r, a0, a1 = s[1], s[2], s[3], s[4]
    else:
        c, r = s[1], s[2]
        a0, a1 = (0.0, 2 * PI) if s[3] > 0 else (2 * PI, 0.0)
    da = a1 - a0
    return (lambda t: (c[0] + r * math.cos(a0 + da * t), c[1] + r * math.sin(a0 + da * t)),
            lambda t: (-r * math.sin(a0 + da * t) * da, r * math.cos(a0 + da * t) * da))


def boundary_integrals(loops, f):
    """Sum over the boundary of the integral of f(x, y, dx, dy) dt."""
    xs, ws = _gauss()
    total = 0.0
    for loop in loops:
        for s in loop:
            pt, dpt = _seg_param(s)
            for x, w in zip(xs, ws):
                t = (x + 1) / 2
                px, py = pt(t)
                dx, dy = dpt(t)
                total += w / 2 * f(px, py, dx, dy)
    return total


def props(loops):
    """Area, centroid (u, v), and second moments Iuu = int v^2, Ivv = int u^2, Iuv = int u v about
    the origin, by Green's theorem."""
    A = boundary_integrals(loops, lambda x, y, dx, dy: x * dy)
    Su = boundary_integrals(loops, lambda x, y, dx, dy: 0.5 * x * x * dy)
    Sv = boundary_integrals(loops, lambda x, y, dx, dy: -0.5 * y * y * dx)
    return A, (Su / A, Sv / A)


def perimeter(loops):
    return boundary_integrals(loops, lambda x, y, dx, dy: math.hypot(dx, dy))


def support(loops, direction):
    """max over the section of p . direction (the outer loop's points; arcs exactly)."""
    best = -math.inf
    ux, uy = direction
    for s in loops[0]:
        if s[0] == "L":
            for p in (s[1], s[2]):
                best = max(best, p[0] * ux + p[1] * uy)
        else:
            c, r = s[1], s[2]
            if s[0] == "C":
                a0, a1 = 0.0, 2 * PI
            else:
                a0, a1 = min(s[3], s[4]), max(s[3], s[4])
            cands = [a0, a1]
            phi = math.atan2(uy, ux)
            k = math.ceil((a0 - phi) / (2 * PI))
            while phi + 2 * PI * k <= a1:
                cands.append(phi + 2 * PI * k)
                k += 1
            for a in cands:
                best = max(best, (c[0] + r * math.cos(a)) * ux + (c[1] + r * math.sin(a)) * uy)
    return best


def check_all():
    for p in build():
        dims, m = in_mm(p)
        loops = section(p[3], dims)
        A, _ = props(loops)
        assert abs(A - closed_area(p[3], dims)) < 1e-9 * A, (p[0], A, closed_area(p[3], dims))
        m_calc = A * 1e-6 * STEEL
        assert abs(m_calc - m) <= 0.02 * m, (p[0], m_calc, m)
    names = [p[0] for p in build()]
    assert len(set(names)) == len(names)


def quantity(v, unit):
    return f"{num(v)} {unit}"


def toml_text():
    out = ["# The PARDL standard profile library (spec/weldments.md § Profiles).\n",
           "# Generated by corpus/tools/gen_library.py from corpus/tools/profiles.py; never edit by hand.\n",
           "# Dimensions and masses per length are those of the cited standards' tables; corner radii of\n",
           "# hollow sections are the standards' values for calculation. Sources: docs/library.md.\n",
           'format = "0.2"\n']
    for name, fam, std, shape, unit, dims, m, mu in build():
        out.append(f'\n[profiles."{name}"]\n')
        out.append(f'family = "{fam}"\nstandard = "{std}"\nshape = "{shape}"\n')
        for key in DIMS[shape]:
            out.append(f'{key} = "{quantity(dims[key], unit)}"\n')
        out.append(f'mass_per_length = "{quantity(m, mu)}"\n')
    return "".join(out)


def readme_text():
    out = ["\n## `profiles.toml`: structural profiles\n\n",
           "Weldment members (spec/weldments.md) take these by designation. Dimensions in the unit of the\n",
           "standard (mm, or in for ASTM); mass per length as the standard lists it, within 2 % of the\n",
           "section's area times 7850 kg/m^3.\n"]
    shapes = {}
    for p in build():
        shapes.setdefault(p[3], []).append(p)
    for shape in ("i", "channel", "angle", "rect_tube", "round_tube"):
        cols = list(DIMS[shape])
        out.append(f"\n### `{shape}`\n\n| designation | standard | " + " | ".join(cols) + " | mass per length |\n")
        out.append("|" + " --- |" * (len(cols) + 3) + "\n")
        for name, _, std, _, unit, dims, m, mu in shapes[shape]:
            out.append(f"| {name} | {std} | " + " | ".join(quantity(dims[c], unit) for c in cols)
                       + f" | {quantity(m, mu)} |\n")
    return "".join(out)


if __name__ == "__main__":
    check_all()
    print(len(build()), "profiles checked")
