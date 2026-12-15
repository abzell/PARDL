"""Independent build123d drawing of the same views (CI only; never part of the product)."""
import json
from build123d import *
shape = extrude(Polygon((-30, -20), (30, -20), (30, 0), (-30, 20), align=None), 10)
kept = shape & Pos(0, 495.0, 0) * Box(1000, 1000, 1000)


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
vis, hid = totals(*(shape).drawing_view((0.0, 0.0, 1000.0), (0.0, 1.0, 0.0), (0, 0, 0)))
views['top'] = {'visible_mm': 1 * vis, 'hidden_mm': 1 * hid}
vis, hid = totals(*(shape).drawing_view((316.22776601683796, 948.6832980505137, 0.0), (-0.3000000000000001, 0.10000000000000003, -0.9486832980505138), (0, 0, 0)))
views['aux_a'] = {'visible_mm': 1 * vis, 'hidden_mm': 1 * hid}
vis, hid = totals(*(kept).drawing_view((0.0, -1000.0, 0.0), (0.0, 0.0, 1.0), (0, 0, 0)))
views['sec_b'] = {'visible_mm': 1 * vis, 'hidden_mm': 1 * hid}
areas['sec_b'] = cut_area(kept, (0, -5, 0), (0.0, 1.0, 0.0))
print(json.dumps({"views": views, "cut_areas": areas}))
