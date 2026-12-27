"""Copies of holes and bosses that patterns and mirrors repeat, with the names of spec/naming.md § Nested patterns
and mirrors. Shared by the generators of nested copies and of patterns in two directions."""
import json
import os
import shutil
import subprocess
import sys

from corpuslib import PI, PY, REF_HEAD, REF_TAIL, ROOT, write

ORIGINAL = ("i1", "m1")

# the reference model measures its own bores: each published wall is the cylinder it has at that place
assert REF_TAIL.count("print(json.dumps({") == 1 and REF_TAIL.endswith("}))\n")
TAIL = REF_TAIL.replace("print(json.dumps({", "out = ({")[:-len("}))\n")] + (
    "})\n"
    "bores = []\n"
    "for f in shape.faces().filter_by(GeomType.CYLINDER):\n"
    "    ax, b = f.axis_of_rotation, f.bounding_box()\n"
    "    bores.append((ax.position.X, ax.position.Y, f.radius, b.min.Z, b.max.Z, abs(ax.direction.Z)))\n"
    "out['published'] = {}\n"
    "for i, (x, y) in enumerate(at):\n"
    "    x0, y0, r, lo, hi, dz = min(bores, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)\n"
    "    out['published'][f'w{i + 1}'] = [{'type': 'cylinder', 'axis': [0.0, 0.0, dz],\n"
    "                                      'axis_point_mm': [x0, y0, 0.0], 'radius_mm': r, 'span_mm': [lo, hi]}]\n"
    "print(json.dumps(out))\n"
)


def run_reference(code):
    out = subprocess.run([PY, "-c", REF_HEAD + code + "\n" + TAIL], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"build123d failed:\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


class Copy:
    """A hole's axis at (x, y): the feature that made the copy, its labels from that level inwards,
    the role of its wall, and the labels of every level (for the levels outside it)."""

    def __init__(self, x, y, feature, role, labels=(), path=()):
        self.x, self.y, self.feature, self.role = x, y, feature, role
        self.labels, self.path = tuple(labels), tuple(path)

    def name(self):
        labels = list(self.labels)
        if labels and labels[0] == "m2":
            labels = labels[1:]
        while labels and labels[-1] in ORIGINAL:
            labels.pop()
        return ".".join([self.feature, *labels, self.role])


def repeat(feature, seeds, maps):
    """The copies of `seeds` under `maps`, a list of (label, function of (x, y)), the first the
    original: it keeps the names it has."""
    out = []
    for i, (label, f) in enumerate(maps):
        for s in seeds:
            x, y = f(s.x, s.y)
            path = (label, *s.path)
            out.append(Copy(x, y, s.feature, s.role, s.labels, path) if i == 0
                       else Copy(x, y, feature, s.role, path, path))
    return out


def linear(feature, seeds, count, dx=0.0, dy=0.0, skip=()):
    return repeat(feature, seeds, [(f"i{k}", lambda x, y, k=k: (x + (k - 1) * dx, y + (k - 1) * dy))
                                   for k in range(1, count + 1) if k not in skip])


def mirror(feature, seeds, x0=None, y0=None):
    """About the plane x = x0 or y = y0."""
    def f(x, y):
        return (2 * x0 - x, y) if x0 is not None else (x, 2 * y0 - y)
    return repeat(feature, seeds, [("m1", lambda x, y: (x, y)), ("m2", f)])


def clean(v):
    return [float(x) + 0.0 for x in v]


def plate(lo, hi, t, d, holes):
    """Volume, area and centre of mass of the plate lo ... hi, 0 ... t, less through holes of
    diameter d; the holes lie inside it and apart from each other."""
    for i, a in enumerate(holes):
        assert lo[0] + d / 2 < a.x < hi[0] - d / 2 and lo[1] + d / 2 < a.y < hi[1] - d / 2, a.name()
        for b in holes[:i]:
            assert (a.x - b.x) ** 2 + (a.y - b.y) ** 2 > (d + 0.5) ** 2, (a.name(), b.name())
    w, h, n = hi[0] - lo[0], hi[1] - lo[1], len(holes)
    v = w * h * t - n * PI * d * d / 4 * t
    a = 2 * w * h + 2 * t * (w + h) + n * (PI * d * t - PI * d * d / 2)
    c = [((lo[i] + hi[i]) / 2 * w * h * t - sum(PI * d * d / 4 * t * (q.x, q.y)[i] for q in holes)) / v
         for i in range(2)]
    return v, a, [*c, t / 2]


def wall(c, t, d):
    return {"type": "cylinder", "axis": [0.0, 0.0, 1.0], "axis_point_mm": clean([c.x, c.y, 0]),
            "radius_mm": d / 2, "span_mm": [0.0, float(t)]}


def write_part(name, title, body, expected, reference=None, version="0.2", tail=TAIL):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    write(os.path.join(d, "bundle.toml"),
          f'format = "0.1"\nname = "{name}"\nentry = "parts/{name}.pdlprt"\nunits = "mm"\nlicense = "Apache-2.0"\n')
    write(os.path.join(d, "parts", f"{name}.pdlprt"), f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n')
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    if reference:
        write(os.path.join(d, "reference.py"), REF_HEAD + reference + "\n" + tail)
    print("wrote", name)
