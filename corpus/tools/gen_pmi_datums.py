#!/usr/bin/env python3
"""Corpus cases for datum features, datum targets and datum reference frames (spec/pmi.md § Datums):
pmi_datums and its invalid cases.

The valid part is a plate with a pin hole, a pattern of four bolt holes and a slot across its top,
which splits the top face in two. It has a datum feature of every type (a plane, an axis, a centre
plane, a pattern) and two datums made of targets of every shape, and six datum reference frames. The
datums' geometry is read from the independent build123d model (planes and their outward normals,
cylinder axes), and every target's position, mapped through the face's hole frame, is checked to lie
on the face its name gives. The frames are computed by the rules of spec/pmi.md and each is also
asserted against values worked out by hand. A configuration suppresses the bolt pattern, and with it
the datum and the frame that uses it (I7001); a sweep moves the slot and the pattern.

Usage: B123_PYTHON=/path/to/python-with-build123d python3 corpus/tools/gen_pmi_datums.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write  # noqa: E402
from defined import settled  # noqa: E402

EPS = 1e-9


# --- vectors -----------------------------------------------------------------------------------------

def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def mul(a, k):
    return [x * k for x in a]


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    return mul(a, 1 / norm(a))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def canonical(d):
    """The sign of spec/pmi.md: the first component beyond 1e-9 is positive."""
    for c in d:
        if abs(c) > EPS:
            return d if c > 0 else mul(d, -1)
    raise ValueError(d)


def clean(v):
    """Rounds away the kernel's last bits (the values are exact to far less than the runner's tolerance)."""
    return [round(x, 10) + 0.0 for x in v]


# --- datums and frames (spec/pmi.md § Datums, § Datum reference frames) -----------------------------

def plane_datum(point, outward=None, normal=None):
    """A plane through `point`: from faces (`outward`, reversed into the material) or a centre plane."""
    d = mul(outward, -1) if outward is not None else canonical(normal)
    p = mul(d, dot(point, d))   # the plane's point closest to the origin
    return {"type": "plane" if outward is not None else "center_plane", "point_mm": clean(p),
            "direction": clean(d), "clock": None}


def axis_point(point, d):
    return sub(point, mul(d, dot(point, d)))


def axis_datum(point, direction):
    d = canonical(unit(direction))
    return {"type": "axis", "point_mm": clean(axis_point(point, d)), "direction": clean(d), "clock": None}


def pattern_datum(points, direction):
    d = canonical(unit(direction))
    feet = [axis_point(p, d) for p in points]
    c = mul([sum(x) for x in zip(*feet)], 1 / len(feet))
    first = next(f for f in feet if norm(sub(f, c)) > EPS)
    k = sub(first, c)
    k = unit(sub(k, mul(d, dot(k, d))))
    return {"type": "pattern", "point_mm": clean(c), "direction": clean(d), "clock": clean(k)}


class NotAFrame(Exception):
    pass


def frame(datums):
    """(origin, x, y, z, translations, rotations) by the rules of spec/pmi.md, or NotAFrame (E7014)."""
    if len(datums) > 3 or len({id(d) for d in datums}) < len(datums):
        raise NotAFrame("more than three, or one twice")
    z = datums[0]["direction"]
    x = None
    rows, values = [], []   # orthonormal constraint directions and the origin's component along each

    def origin():
        return [sum(r[i] * v for r, v in zip(rows, values)) for i in range(3)]

    def constrain(c, value):
        """Adds O . c = value, orthogonalised against the rows before it; True if it fixes something."""
        r, v = list(c), value
        for q, w in zip(rows, values):
            k = dot(r, q)
            r, v = sub(r, mul(q, k)), v - k * w
        if norm(r) < EPS:
            return False
        n = norm(r)
        rows.append(mul(r, 1 / n))
        values.append(v / n)
        return True

    def perp(d):
        """Two directions perpendicular to d."""
        a = [1.0, 0.0, 0.0] if abs(d[0]) < 0.9 else [0.0, 1.0, 0.0]
        e1 = unit(cross(d, a))
        return [e1, cross(d, e1)]

    for i, dt in enumerate(datums):
        new = i == 0
        d, p = dt["direction"], dt["point_mm"]
        line = dt["type"] in ("axis", "pattern")
        if x is None and i > 0 and not line:
            if abs(abs(dot(d, z)) - 1) > EPS:
                x, new = unit(sub(d, mul(z, dot(d, z)))), True
        if x is None and line and dt["type"] == "pattern":
            k = dt["clock"]
            x, new = unit(sub(k, mul(z, dot(k, z)))), True
        elif x is None and line and i > 0:
            if abs(abs(dot(d, z)) - 1) > EPS:
                x, new = unit(sub(d, mul(z, dot(d, z)))), True
            else:
                # do the datums before it fix both directions perpendicular to z?
                both = all(norm(sub(e, [sum(q[j] * dot(e, q) for q in rows) for j in range(3)])) < EPS
                           for e in perp(z))
                if both:
                    to = sub(p, origin())
                    to = sub(to, mul(z, dot(to, z)))
                    if norm(to) > EPS:
                        x, new = unit(to), True
        if line:
            for e in perp(d):
                new = constrain(e, dot(e, p)) or new
        else:
            new = constrain(d, dot(d, p)) or new
        if not new:
            raise NotAFrame(f"datum {i + 1} constrains nothing new")
    o = origin()
    y = cross(z, x) if x is not None else None
    return {"origin_mm": clean(o), "x": clean(x) if x else None, "y": clean(y) if y else None, "z": clean(z),
            "translations": len(rows), "rotations": 3 if x is not None else 2}


def hole_frame(outward):
    """spec/features.md § Hole frames: x = Z cross n (world X for horizontal faces), y = n cross x."""
    n = outward
    x = cross([0, 0, 1], n)
    x = [1.0, 0.0, 0.0] if norm(x) < EPS else unit(x)
    return x, cross(n, x)


def on_face(origin_point, outward, u, v):
    """The point (u, v) of a planar face's hole frame; the frame's origin is where its plane is closest
    to the world origin."""
    x, y = hole_frame(outward)
    o = mul(outward, dot(origin_point, outward))
    return clean(add(o, add(mul(x, u), mul(y, v))))


# --- the part ----------------------------------------------------------------------------------------

W, T, DEPTH = 60.0, 20.0, 5.0
PIN = (20.0, 30.0, 10.0)
R_BOLT = 3.0


def bolts(l):
    return [(l - 25, 15.0), (l - 25, 45.0), (l - 10, 45.0), (l - 10, 15.0)]


BODY = (
    "  param l = 100 mm range(80 mm, 120 mm)\n"
    "  param w = 10 mm range(8 mm, 12 mm)\n\n"
    "  sketch s on plane.XY {\n    rect r corner=(0 mm, 0 mm) w=l h=60 mm\n  }\n"
    "  extrude base from s.r distance=20 mm\n"
    "  hole pin on=base.cap_end at=(20 mm, 30 mm) d=10 mm end=through_all\n"
    "  hole bolts on=base.cap_end at=[(l - 25 mm, 15 mm), (l - 25 mm, 45 mm), (l - 10 mm, 45 mm), "
    "(l - 10 mm, 15 mm)] d=6 mm end=through_all\n"
    "  sketch g on base.cap_end {\n    rect c corner=(l / 2 - w / 2, -1 mm) w=w h=62 mm\n  }\n"
    "  extrude slot from g.c distance=-5 mm op=subtract\n"
    "  connector seat origin=base.cap_start z=-Z\n"
)
DATUMS = (
    "  pmi standard=asme_y14_5_2018 {\n"
    "    datum_feature a on=base.cap_start\n"
    "    datum_feature b on=pin\n"
    "    datum_feature c on=[slot.side(g.c.left), slot.side(g.c.right)]\n"
    "    datum_feature d on=bolts\n"
    "    datum_feature e on=base.side(s.r.left)\n"
    "    datum_target f1 on=base.cap_end#1 point at=(10 mm, 50 mm)\n"
    "    datum_target f2 on=base.cap_end#2 circle at=(l - 5 mm, 5 mm) d=6 mm\n"
    "    datum_target f3 on=base.cap_end#1 line from=(5 mm, 5 mm) to=(30 mm, 5 mm)\n"
    "    datum_target g1 on=base.side(s.r.bottom) rect at=(30 mm, 10 mm) w=10 mm h=6 mm\n"
    "    datum_target g2 on=base.side(s.r.bottom) point at=(l - 5 mm, 10 mm)\n"
    "    datum_system drf_ab datums=[a, b]\n"
    "    datum_system drf_abc datums=[a, b, c]\n"
    "    datum_system drf_ad datums=[a, d]\n"
    "    datum_system drf_fge datums=[f, g, e]\n"
    "    datum_system drf_b datums=[b]\n"
    "    datum_system drf_bc datums=[b, c]\n"
    "  }\n"
)
CONFIG = "\n  config bare { suppress bolts }\n"
TOP, BOTTOM_SIDE = [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]


def targets(l):
    """(name, face, outward normal, shape, the (u, v) written, extra keys)."""
    return [
        ("f1", "base.cap_end#1", TOP, "point", [(10, 50)], {}),
        ("f2", "base.cap_end#2", TOP, "circle", [(l - 5, 5)], {"d_mm": 6.0}),
        ("f3", "base.cap_end#1", TOP, "line", [(5, 5), (30, 5)], {}),
        ("g1", "base.side(s.r.bottom)", BOTTOM_SIDE, "rect", [(30, 10)], {"w_mm": 10.0, "h_mm": 6.0}),
        ("g2", "base.side(s.r.bottom)", BOTTOM_SIDE, "point", [(l - 5, 10)], {}),
    ]


def face_point(name):
    return [0.0, 0.0, T] if name.startswith("base.cap_end") else [0.0, 0.0, 0.0]


def ref(l, w):
    x0 = l / 2 - w / 2
    holes = f"shape = shape - Pos({PIN[0]}, {PIN[1]}, {T / 2}) * Cylinder({PIN[2] / 2}, 40)\n"
    holes += "".join(f"shape = shape - Pos({x}, {y}, {T / 2}) * Cylinder({R_BOLT}, 40)\n" for x, y in bolts(l))
    return (f"shape = Box({l}, {W}, {T}, align=(Align.MIN, Align.MIN, Align.MIN))\n" + holes
            + f"shape = shape - Pos({x0 + w / 2}, {W / 2}, {T - DEPTH / 2}) * Box({w}, {W + 2}, {DEPTH})\n")


def volume(l, w):
    return l * W * T - PI * (PIN[2] / 2) ** 2 * T - 4 * PI * R_BOLT ** 2 * T - w * W * DEPTH


GEOMETRY_CODE = (
    "faces = []\n"
    "for f in shape.faces():\n"
    "    c = f.center(CenterOf.MASS)\n"
    "    if f.geom_type == GeomType.PLANE:\n"
    "        n = f.normal_at(c)\n"
    "        faces.append({'type': 'plane', 'center': [c.X, c.Y, c.Z], 'normal': [n.X, n.Y, n.Z]})\n"
    "    elif f.geom_type == GeomType.CYLINDER:\n"
    "        ax = f.axis_of_rotation\n"
    "        faces.append({'type': 'cylinder', 'radius': f.radius, 'center': [c.X, c.Y, c.Z],\n"
    "                      'axis': [ax.position.X, ax.position.Y, ax.position.Z,\n"
    "                               ax.direction.X, ax.direction.Y, ax.direction.Z]})\n"
    "hits = []\n"
    "for p in PROBES:\n"
    "    v = Vector(*p)\n"
    "    hits.append([[f.geom_type == GeomType.PLANE, [f.center(CenterOf.MASS).X, f.center(CenterOf.MASS).Y,\n"
    "                  f.center(CenterOf.MASS).Z]] for f in shape.faces() if f.distance_to(v) < 1e-7])\n"
)


def run(l, w, probes):
    code = (REF_HEAD + ref(l, w) + f"\nPROBES = {json.dumps(probes)}\n" + GEOMETRY_CODE
            + REF_TAIL.replace("print(json.dumps({", "print(json.dumps({'faces': faces, 'hits': hits, "))
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1]), REF_HEAD + ref(l, w) + "\n" + REF_TAIL


def planes_at(faces, axis, value, sign):
    return [f for f in faces if f["type"] == "plane" and abs(f["center"][axis] - value) < EPS
            and f["normal"][axis] * sign > 0.5]


def datums(l, w, faces, with_bolts=True):
    """The datums of the part, from the build123d faces found by position."""
    a = planes_at(faces, 2, 0.0, -1)
    e = planes_at(faces, 0, 0.0, -1)
    x0 = l / 2 - w / 2
    c1, c2 = planes_at(faces, 0, x0, +1), planes_at(faces, 0, x0 + w, -1)
    assert len(a) == 1 and len(e) == 1 and len(c1) == 1 and len(c2) == 1, (a, e, c1, c2)
    cyl = {(round(f["axis"][0], 6), round(f["axis"][1], 6)): f for f in faces if f["type"] == "cylinder"}
    pin = cyl[(PIN[0], PIN[1])]
    assert abs(pin["radius"] - PIN[2] / 2) < EPS
    out = {
        "A": plane_datum(a[0]["center"], outward=a[0]["normal"]),
        "B": axis_datum(pin["axis"][:3], pin["axis"][3:]),
        "C": plane_datum(mul(add(c1[0]["center"], c2[0]["center"]), 0.5), normal=c1[0]["normal"]),
    }
    if with_bolts:
        axes = [cyl[(round(x, 6), round(y, 6))]["axis"] for x, y in bolts(l)]
        for ax in axes:
            assert abs(abs(ax[5]) - 1) < EPS
        out["D"] = pattern_datum([ax[:3] for ax in axes], axes[0][3:])
    out["E"] = plane_datum(e[0]["center"], outward=e[0]["normal"])
    # F and G from their targets: the plane of the faces they lie on
    top = planes_at(faces, 2, T, +1)
    side = planes_at(faces, 1, 0.0, -1)
    assert len(top) == 2 and len(side) == 1, (top, side)
    out["F"] = plane_datum(top[0]["center"], outward=top[0]["normal"])
    out["G"] = plane_datum(side[0]["center"], outward=side[0]["normal"])
    # by hand
    assert out["A"] == {"type": "plane", "point_mm": [0, 0, 0], "direction": [0, 0, 1.0], "clock": None}, out["A"]
    assert out["B"]["point_mm"] == [PIN[0], PIN[1], 0.0] and out["B"]["direction"] == [0, 0, 1.0], out["B"]
    assert abs(out["C"]["point_mm"][0] - l / 2) < EPS and out["C"]["direction"] == [1.0, 0, 0], out["C"]
    assert out["E"]["direction"] == [1.0, 0, 0] and out["F"]["direction"] == [0, 0, -1.0]
    assert out["F"]["point_mm"] == [0, 0, T] and out["G"]["direction"] == [0, 1.0, 0], (out["F"], out["G"])
    if with_bolts:
        k = out["D"]["clock"]
        assert abs(k[0] + 1 / math.sqrt(5)) < EPS and abs(k[1] + 2 / math.sqrt(5)) < EPS, k
        assert all(abs(a - b) < EPS for a, b in zip(out["D"]["point_mm"], [l - 17.5, 30, 0])), out["D"]
    return out


def target_items(l, hits):
    items = []
    for (name, face, n, shape, uvs, extra), hit in zip(targets(l), hits):
        pts = [on_face(face_point(face), n, u, v) for u, v in uvs]
        item = {"name": name, "kind": "datum_target", "label": name[0].upper(), "on": {"faces": [face]},
                "shape": shape, "points_mm": pts}
        item.update(extra)
        if shape == "rect":
            item["x"] = clean(hole_frame(n)[0])
        items.append(item)
    return items


def check_hits(l, w, hits):
    """Each target point lies on one face of the model: the piece of the top face its name gives
    (#1 left of the slot, #2 right of it), or the bottom side."""
    flat = [(t, pt) for t in targets(l) for pt in [on_face(face_point(t[1]), t[2], u, v) for u, v in t[4]]]
    assert len(flat) == len(hits)
    for (t, pt), hit in zip(flat, hits):
        assert len(hit) == 1 and hit[0][0], (t[0], pt, hit)
        cx = hit[0][1][0]
        if t[1] == "base.cap_end#1":
            assert cx < l / 2 - w / 2, (t[0], cx)
        elif t[1] == "base.cap_end#2":
            assert cx > l / 2 + w / 2, (t[0], cx)
        else:
            assert abs(hit[0][1][1]) < EPS, (t[0], hit)


SYSTEMS = [("drf_ab", "AB"), ("drf_abc", "ABC"), ("drf_ad", "AD"), ("drf_fge", "FGE"), ("drf_b", "B"),
           ("drf_bc", "BC")]


def pmi(l, w, faces, hits, with_bolts=True):
    ds = datums(l, w, faces, with_bolts)
    check_hits(l, w, hits)
    feats = [
        ("a", {"faces": ["base.cap_start"]}),
        ("b", {"features": [["pin.wall"]]}),
        ("c", {"faces": ["slot.side(g.c.left)", "slot.side(g.c.right)"]}),
        ("d", {"features": [[f"bolts.p{i}.wall"] for i in range(1, 5)]}),
        ("e", {"faces": ["base.side(s.r.left)"]}),
    ]
    items = [{"name": n, "kind": "datum_feature", "label": n.upper(), "on": on} for n, on in feats
             if with_bolts or n != "d"]
    items += target_items(l, hits)
    s5 = 1 / math.sqrt(5)
    hand = {
        "drf_ab": ([PIN[0], PIN[1], 0], None, None, [0, 0, 1], 3, 2),
        "drf_abc": ([PIN[0], PIN[1], 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], 3, 3),
        "drf_ad": ([l - 17.5, 30, 0], [-s5, -2 * s5, 0], [2 * s5, -s5, 0], [0, 0, 1], 3, 3),
        "drf_fge": ([0, 0, T], [0, 1, 0], [1, 0, 0], [0, 0, -1], 3, 3),
        "drf_b": ([PIN[0], PIN[1], 0], None, None, [0, 0, 1], 2, 2),
        "drf_bc": ([PIN[0], PIN[1], 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], 2, 3),
    }
    for name, labels in SYSTEMS:
        if not with_bolts and "D" in labels:
            continue
        f = frame([ds[c] for c in labels])
        o, x, y, z, t, r = hand[name]
        assert all(abs(a - b) < 1e-9 for a, b in zip(f["origin_mm"], o)), (name, f)
        for got, want in ((f["x"], x), (f["y"], y), (f["z"], z)):
            assert (got is None) == (want is None), (name, f)
            if want is not None:
                assert all(abs(a - b) < 1e-9 for a, b in zip(got, want)), (name, f)
        assert (f["translations"], f["rotations"]) == (t, r), (name, f)
        items.append({"name": name, "kind": "datum_system", "datums": list(labels)} | f)
    # frames that are not frames (E7014)
    for bad in (["A", "F"], ["A", "A"], ["A", "B", "C", "E"], ["B", "B"], ["A", "B", "B"]):
        try:
            frame([ds[c] for c in bad])
        except NotAFrame:
            continue
        raise AssertionError(bad)
    return {"standard": "asme_y14_5_2018", "general": None, "datums": ds, "threads": [], "items": items}


def probes(l):
    return [on_face(face_point(t[1]), t[2], u, v) for t in targets(l) for u, v in t[4]]


def source(name, title, body):
    return f'pardl 0.2\n\npart {name} "{title}" {{\n{body}}}\n'


def bundle(name, text, expected, reference=None):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), text)
    write(os.path.join(d, "expected.json"), json.dumps(settled(name, expected, reference), indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), reference)
    print("wrote", name)


def valid():
    name = "pmi_datums"
    sweeps = []
    for l, w in ((80.0, 12.0), (120.0, 8.0)):
        got, _ = run(l, w, probes(l))
        v = volume(l, w)
        assert abs(got["volume_mm3"] - v) < 1e-6 * v, (l, w, got["volume_mm3"], v)
        sweeps.append({"set": {"l": f"{l:g} mm", "w": f"{w:g} mm"}, "volume_mm3": v,
                       "pmi": pmi(l, w, got["faces"], got["hits"])})
    got, code = run(100.0, 10.0, probes(100.0))
    v = volume(100.0, 10.0)
    assert abs(got["volume_mm3"] - v) < 1e-6 * v, (got["volume_mm3"], v)
    for a, b in zip(got["bbox_min_mm"] + got["bbox_max_mm"], [0, 0, 0, 100.0, W, T]):
        assert abs(a - b) < 1e-5, (a, b)
    full = pmi(100.0, 10.0, got["faces"], got["hits"])
    bare = pmi(100.0, 10.0, got["faces"], got["hits"], with_bolts=False)
    expected = {
        "note": "A plate l by 60 by 20 with a pin hole, four bolt holes and a slot w wide across the top, "
                "which splits the top face. Datum features of every type: A the bottom (a plane, its "
                "direction into the material), B the pin hole (an axis), C the slot's walls (the centre "
                "plane), D the bolt holes (a pattern, clocked towards the first hole), E a side. Datums F "
                "and G from targets of every shape on the two pieces of the top and on a side, positioned "
                "in each face's hole frame. Six frames: A|B leaves rotation free, A|B|C, A|D clocked by the "
                "pattern, the 3-2-1 frame F|G|E, B alone, and B|C. The configuration bare suppresses the "
                "pattern, its datum feature and the frame A|D (I7001); the sweep moves C and D.",
        "volume_mm3": v,
        "area_mm2": got["area_mm2"],
        "center_of_mass_mm": got["center_of_mass_mm"],
        "bbox_min_mm": [0, 0, 0],
        "bbox_max_mm": [100.0, W, T],
        "topology": {"solids": 1},
        "pmi": full,
        "configs": {"bare": {"pmi": bare, "info": ["I7001", "I7001"]}},
        "baseline": ["area_mm2", "center_of_mass_mm"],
        "sweeps": sweeps,
    }
    bundle(name, source(name, "Datums of a plate", BODY + "\n" + DATUMS + CONFIG), expected, code)


# --- invalid cases -----------------------------------------------------------------------------------

def invalid(name, title, lines, at, code, note_text):
    text = source(name, title, BODY + "\n  pmi standard=asme_y14_5_2018 {\n"
                  + "".join(f"    {x}\n" for x in lines) + "  }\n")
    found = [i + 1 for i, t in enumerate(text.split("\n")) if t.strip() == at.strip()]
    assert len(found) == 1, (name, found)
    bundle(name, text, {"codes": [code], "lines": found, "fails": True, "note": note_text})


def one(name, title, line, code, note_text, before=()):
    invalid(name, title, list(before) + [line], line, code, note_text)


A = "datum_feature a on=base.cap_start"
B = "datum_feature b on=pin"


def invalid_cases():
    # the outside point: (95, 50) on the top face lies right of the slot (45 to 55 mm), on piece #2
    assert on_face([0, 0, T], TOP, 95, 50) == [95, 50, T]
    one("pmi_err_datum_label", "The label I", "datum_feature i on=base.cap_start", "E7011",
        "I, O and Q are not datum labels.")
    one("pmi_err_datum_label_long", "A label of three letters", "datum_feature abc on=base.cap_start", "E7011",
        "A label has one or two letters.")
    one("pmi_err_target_name", "A target without a number",
        "datum_target f on=base.cap_end#1 point at=(10 mm, 50 mm)", "E7011",
        "A target's name is its label and a number.")
    one("pmi_err_target_zero", "A target numbered 0",
        "datum_target f0 on=base.cap_end#1 point at=(10 mm, 50 mm)", "E7011", "Targets are numbered from 1.")
    one("pmi_err_datum_both", "A label established twice",
        "datum_target a1 on=base.cap_end#1 point at=(10 mm, 50 mm)", "E7011",
        "A is a datum feature already; a label has a datum feature or targets, not both.", before=[A])
    one("pmi_err_datum_faces", "A datum feature on two faces that meet",
        "datum_feature a on=[base.cap_start, base.side(s.r.left)]", "E7012",
        "Two faces at a right angle are no plane, axis or centre plane.")
    one("pmi_err_target_curved", "A target on a cylinder",
        "datum_target a1 on=pin.wall point at=(0 mm, 0 mm)", "E7012", "Datum targets lie on planar faces.")
    one("pmi_err_target_outside", "A target outside its face",
        "datum_target f1 on=base.cap_end#1 point at=(95 mm, 50 mm)", "E7012",
        "(95, 50) lies on the other piece of the top face, right of the slot.")
    one("pmi_err_target_planes", "Targets of one label on two planes",
        "datum_target f2 on=base.cap_start point at=(10 mm, -10 mm)", "E7012",
        "F1 is on the top and F2 on the bottom.",
        before=["datum_target f1 on=base.cap_end#1 point at=(10 mm, 50 mm)"])
    one("pmi_err_target_faces", "A target on a split face without an ordinal",
        "datum_target f1 on=base.cap_end point at=(10 mm, 50 mm)", "E7003",
        "The top face is in two pieces; a target lies on one face.")
    one("pmi_err_datum_connector", "A datum feature on a connector", "datum_feature a on=seat", "E7003",
        "A datum feature is faces or holes.")
    one("pmi_err_datum_on", "A datum feature without targets", "datum_feature a", "E7001",
        "A datum feature needs on=.")
    one("pmi_err_target_shape", "A target without a shape",
        "datum_target f1 on=base.cap_end#1 at=(10 mm, 50 mm)", "E7001",
        "One of point, line, circle and rect gives the shape.")
    one("pmi_err_target_shapes", "A target of two shapes",
        "datum_target f1 on=base.cap_end#1 point circle at=(10 mm, 50 mm) d=6 mm", "E7001",
        "A target has one shape.")
    one("pmi_err_target_line", "A line of no length",
        "datum_target f1 on=base.cap_end#1 line from=(5 mm, 5 mm) to=(5 mm, 5 mm)", "E7001",
        "A line's ends differ.")
    one("pmi_err_target_circle", "A circle without a diameter",
        "datum_target f1 on=base.cap_end#1 circle at=(10 mm, 50 mm)", "E7001", "A circle needs d=.")
    one("pmi_err_system_unknown", "A frame with a datum that is not there",
        "datum_system drf datums=[a, z]", "E7013", "No item establishes datum Z.", before=[A])
    one("pmi_err_system_twice", "A frame that lists a datum twice",
        "datum_system drf datums=[a, a]", "E7014", "A is listed twice.", before=[A])
    one("pmi_err_system_parallel", "A secondary datum parallel to the primary",
        "datum_system drf datums=[a, h]", "E7014",
        "H is parallel to A: it fixes neither a direction nor x.",
        before=[A, "datum_feature h on=base.cap_end#1"])
    one("pmi_err_system_four", "A frame of four datums",
        "datum_system drf datums=[a, b, c, e]", "E7014", "A frame has one to three datums.",
        before=[A, B, "datum_feature c on=[slot.side(g.c.left), slot.side(g.c.right)]",
                "datum_feature e on=base.side(s.r.left)"])
    one("pmi_err_system_empty", "A frame of no datums", "datum_system drf datums=[]", "E7001",
        "A frame needs at least one datum.")


if __name__ == "__main__":   # gen_pmi_gdt.py imports the datum rules
    valid()
    invalid_cases()
