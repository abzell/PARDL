"""Independent build123d drawing of the same views (CI only; never part of the product)."""
import json
from build123d import *
body = Box(70, 58, 40, align=(Align.MIN, Align.CENTER, Align.CENTER))
shape = body - Pos(30, 0, 0) * Box(45, 26, 100, align=(Align.MIN, Align.CENTER, Align.CENTER))
shape = fillet([e for e in shape.edges() if e.geom_type == GeomType.LINE and abs(e.start_point().X - (30)) < 1e-6 and abs(e.end_point().X - (30)) < 1e-6 and abs(e.start_point().Y - (13)) < 1e-6 and abs(e.end_point().Y - (13)) < 1e-6] + [e for e in shape.edges() if e.geom_type == GeomType.LINE and abs(e.start_point().X - (30)) < 1e-6 and abs(e.end_point().X - (30)) < 1e-6 and abs(e.start_point().Y - (-13)) < 1e-6 and abs(e.end_point().Y - (-13)) < 1e-6], 4)
shape = fillet([e for e in shape.edges() if e.geom_type == GeomType.LINE and abs(e.start_point().X - (70)) < 1e-6 and abs(e.end_point().X - (70)) < 1e-6 and abs(e.start_point().Y - (29)) < 1e-6 and abs(e.end_point().Y - (29)) < 1e-6] + [e for e in shape.edges() if e.geom_type == GeomType.LINE and abs(e.start_point().X - (70)) < 1e-6 and abs(e.end_point().X - (70)) < 1e-6 and abs(e.start_point().Y - (-29)) < 1e-6 and abs(e.end_point().Y - (-29)) < 1e-6], 4)
shape = shape - Pos(50, 0, 0) * (Rot(90, 0, 0) * Cylinder(10, 100))
shape = shape - Pos(14, 0, 0) * (Rot(0, 90, 0) * Cylinder(11, 28))
rim = [e for e in shape.edges() if e.geom_type == GeomType.CIRCLE and abs(e.radius - 10) < 1e-6 and abs(abs(e.arc_center.Y) - 29) < 1e-6]
shape = chamfer(rim, 1.5)
kept = shape & Pos(550.0, 0, 0) * Box(1000, 1000, 1000)


def _carrier(e):
    a, b = e.start_point(), e.end_point()
    d = (b - a).normalized()
    if d.X < -1e-9 or (abs(d.X) <= 1e-9 and d.Y < 0):
        d = -d
    off = d.X * a.Y - d.Y * a.X
    key = (round(d.X, 6), round(d.Y, 6), round(off, 6))
    t = sorted([d.X * a.X + d.Y * a.Y, d.X * b.X + d.Y * b.Y])
    return key, t


def _union(ivs):
    out = []
    for a, b in sorted(ivs):
        if out and a <= out[-1][1] + 1e-9:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _minus(ivs, cut):
    """Length of the union of `ivs` outside the union of `cut`."""
    total = 0.0
    for a, b in _union(ivs):
        covered = sum(max(0.0, min(b, d) - max(a, c)) for c, d in _union(cut))
        total += b - a - covered
    return total


def totals(vis, hid):
    """Visible and hidden length, a hidden line counted only where no visible line lies on
    it (build123d drops a hidden line only when a visible one covers all of it)."""
    seen = {}
    v = 0.0
    h = 0.0
    for e in vis:
        if e.geom_type == GeomType.LINE:
            k, t = _carrier(e)
            seen.setdefault(k, []).append(t)
        v += e.length
    for e in hid:
        if e.geom_type == GeomType.LINE:
            k, t = _carrier(e)
            h += _minus([t], seen.get(k, []))
        else:
            h += e.length
    return v, h


def cut_area(s, p, n):
    total = 0.0
    for f in s.faces():
        if f.geom_type != GeomType.PLANE:
            continue
        c = f.center()
        m = f.normal_at(c)
        if abs(abs(m.X * n[0] + m.Y * n[1] + m.Z * n[2]) - 1) < 1e-9 and \
                abs((c.X - p[0]) * n[0] + (c.Y - p[1]) * n[1] + (c.Z - p[2]) * n[2]) < 1e-6:
            total += f.area
    return total


views = {}
areas = {}
vis, hid = totals(*(kept).drawing_view((-1000.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0, 0, 0)))
views['sec_a'] = {'visible_mm': 1 * vis}
areas['sec_a'] = cut_area(kept, (50, 0, 0), (1.0, 0.0, 0.0))
print(json.dumps({"views": views, "cut_areas": areas}))
