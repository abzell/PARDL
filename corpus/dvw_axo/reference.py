"""Independent build123d drawing of the same views (CI only; never part of the product)."""
import json
from build123d import *

shape = Box(60, 40, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))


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


views = {}
vis, hid = totals(*shape.drawing_view((577.3502691896258, -577.3502691896258, 577.3502691896258), (-0.40824829046386313, 0.40824829046386313, 0.8164965809277258), (0, 0, 0)))
views['iso'] = {'visible_mm': 1 * vis, 'hidden_mm': 1 * hid}
vis, hid = totals(*shape.drawing_view((333.3333333333333, -881.9171036881969, 333.3333333333333), (-0.11785113019775792, 0.3118047822311618, 0.9428090415820634), (0, 0, 0)))
views['dimetric'] = {'visible_mm': 1 * vis, 'hidden_mm': 1 * hid}
vis, hid = totals(*shape.drawing_view((267.2612419124244, -801.7837257372732, 534.5224838248488), (-0.16903085094570333, 0.50709255283711, 0.8451542547285165), (0, 0, 0)))
views['trimetric'] = {'visible_mm': 1 * vis, 'hidden_mm': 1 * hid}
print(json.dumps({"views": views}))
