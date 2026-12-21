#!/usr/bin/env python3
"""Cross-checks each corpus part's expected.json against its independent build123d model.

For every corpus/<name>/reference.py: run it, and compare the printed properties with
expected.json at determinism tier T2 (requirements 8.2): volume and area to 1e-6 relative,
center of mass and bounding box to 1e-5 mm (10 x the default modeling tolerance of 1e-6 mm);
connector frames: origins to 1e-5 mm, axis components to 1e-9; published entities likewise;
the nominal of every PMI size, where the reference measures them (`pmi_nominals`), to 1e-5 mm;
topology: every count in expected.json exactly, counted by the rule of corpus/README.md § Topology;
drawing views: the total visible and hidden length of each view on the sheet, to 1e-4 mm, and
the total area of a section's or a breakout's cut faces, to 1e-6 relative.

Usage: python3 corpus/tools/compare_reference.py [corpus_dir]
Needs `pip install build123d==0.14.0`. Run in CI only; build123d is never part of the product.
"""
import json
import os
import subprocess
import sys

REL = 1e-6
ABS = 1e-5
AXIS = 1e-9
VIEW = 1e-4


def close_rel(a, b):
    return abs(a - b) <= REL * max(1.0, abs(b))


def close_abs(a, b):
    return abs(a - b) <= ABS


def same_entity(a, b):
    """Published entities agree: type and parameters (points and lengths at T2, unit vectors to
    1e-9, areas to 1e-6 relative, angles to 1e-9 deg; `ends_mm` as an unordered pair)."""
    if a.get("type") != b.get("type") or set(a) != set(b):
        return False
    for k, v in a.items():
        w = b[k]
        if k == "type":
            continue
        if k == "ends_mm":
            pairs = [zip(v, w), zip(v, w[::-1])]
            if not any(all(close_abs(p, q) for e, f in pr for p, q in zip(e, f)) for pr in pairs):
                return False
        elif k in ("normal", "axis"):
            if any(abs(p - q) > AXIS for p, q in zip(v, w)):
                return False
        elif k == "area_mm2":
            if not close_rel(w, v):
                return False
        elif k == "half_angle_deg":
            if abs(v - w) > 1e-9:
                return False
        elif isinstance(v, list):
            if not all(close_abs(p, q) for p, q in zip(v, w)):
                return False
        elif not close_abs(v, w):
            return False
    return True


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..")
    failures = 0
    checked = 0
    for name in sorted(os.listdir(root)):
        ref = os.path.join(root, name, "reference.py")
        exp_path = os.path.join(root, name, "expected.json")
        if not (os.path.isfile(ref) and os.path.isfile(exp_path)):
            continue
        with open(exp_path) as f:
            exp = json.load(f)
        out = subprocess.run([sys.executable, ref], capture_output=True, text=True)
        if out.returncode != 0:
            print(f"FAIL {name}: reference.py failed\n{out.stderr}")
            failures += 1
            continue
        got = json.loads(out.stdout.strip().splitlines()[-1])
        problems = []
        for key in ("volume_mm3", "area_mm2"):
            if key not in exp:
                continue
            if not close_rel(got[key], exp[key]):
                problems.append(f"{key}: build123d {got[key]!r} vs expected {exp[key]!r}")
        for key in ("center_of_mass_mm", "bbox_min_mm", "bbox_max_mm"):
            if key not in exp:
                continue
            for a, b in zip(got[key], exp[key]):
                if not close_abs(a, b):
                    problems.append(f"{key}: build123d {got[key]} vs expected {exp[key]}")
                    break
        # connector frames: origins at T2 (1e-5 mm), axes to 1e-9; the implicit `origin` is not modelled
        for key, f in exp.get("connectors", {}).items():
            if key == "origin":
                continue
            g = got.get("connectors", {}).get(key)
            if g is None:
                problems.append(f"connector {key}: no frame in the build123d model")
                continue
            if not all(close_abs(a, b) for a, b in zip(g["origin_mm"], f["origin_mm"])):
                problems.append(f"connector {key} origin: build123d {g['origin_mm']} vs expected {f['origin_mm']}")
            for axis in "xyz":
                if not all(abs(a - b) <= AXIS for a, b in zip(g[axis], f[axis])):
                    problems.append(f"connector {key}.{axis}: build123d {g[axis]} vs expected {f[axis]}")
        # published entities: same type and parameters, in order
        for key, ents in exp.get("published", {}).items():
            g = got.get("published", {}).get(key)
            if g is None or len(g) != len(ents):
                problems.append(f"published {key}: build123d {g} vs expected {ents}")
                continue
            for e, h in zip(ents, g):
                if not same_entity(e, h):
                    problems.append(f"published {key}: build123d {h} vs expected {e}")
        # bodies of a multi-body part (spec/bodies.md): the same names, each measured like the part
        if "bodies" in exp:
            gb = got.get("bodies", {})
            if list(gb) != list(exp["bodies"]):
                problems.append(f"bodies: build123d {list(gb)} vs expected {list(exp['bodies'])}")
            for n, eb in exp["bodies"].items():
                b = gb.get(n)
                if b is None:
                    continue
                # a sheet body (spec/surfaces.md) has an area where a solid has a volume
                key = "area_mm2" if eb.get("kind") == "sheet" else "volume_mm3"
                if not close_rel(b[key], eb[key]):
                    problems.append(f"bodies.{n}.{key}: build123d {b[key]} vs expected {eb[key]}")
                for key in ("center_of_mass_mm", "bbox_min_mm", "bbox_max_mm"):
                    if not all(close_abs(x, y) for x, y in zip(b[key], eb[key])):
                        problems.append(f"bodies.{n}.{key}: build123d {b[key]} vs expected {eb[key]}")
                if b.get("topology") != eb.get("topology"):
                    problems.append(f"bodies.{n}.topology: build123d {b.get('topology')} vs expected {eb.get('topology')}")
        # PMI: the nominal of every size, measured on the model by the reference (corpus/README.md § PMI)
        if "pmi_nominals" in got:
            sizes = {i["name"]: i["nominal_mm"] for i in exp.get("pmi", {}).get("items", []) if i["kind"] == "size"}
            if set(sizes) != set(got["pmi_nominals"]):
                problems.append(f"pmi sizes: build123d measures {sorted(got['pmi_nominals'])}, expected {sorted(sizes)}")
            for n, v in sizes.items():
                g = got["pmi_nominals"].get(n)
                if g is not None and not close_abs(g, v):
                    problems.append(f"pmi.{n}.nominal_mm: build123d {g} vs expected {v}")
        # drawing views (corpus/README.md § Drawings): the total visible (with tangent) and hidden
        # length on the sheet, at 1e-4 mm
        for v, g in got.get("views", {}).items():
            e = exp.get("views", {}).get(v)
            if e is None:
                problems.append(f"views.{v}: not in expected.json")
                continue
            want_v = e["visible"]["length_mm"] + e["tangent"]["length_mm"]
            want_h = e["hidden"]["length_mm"]
            # a reference may give only the visible length (hidden tangent edges, which views do
            # not count, are hidden lines to build123d)
            if abs(g["visible_mm"] - want_v) > VIEW or abs(g.get("hidden_mm", want_h) - want_h) > VIEW:
                problems.append(f"views.{v}: build123d visible {g['visible_mm']}, hidden {g['hidden_mm']} "
                                f"vs expected {want_v}, {want_h}")
        # sections and breakouts (corpus/README.md § Derived views): the total area of each view's
        # cut faces in the model, to 1e-6 relative
        for v, g in got.get("cut_areas", {}).items():
            e = exp.get("views", {}).get(v)
            if e is None:
                problems.append(f"cut_areas.{v}: not in expected.json")
                continue
            want = sum(c["area_mm2"] for c in e.get("cut_faces", []))
            if not close_rel(g, want):
                problems.append(f"cut_areas.{v}: build123d {g} vs expected {want}")
        for key, want in exp.get("topology", {}).items():
            have = got.get("topology", {}).get(key)
            if have != want:
                problems.append(f"topology {key}: build123d {have} vs expected {want}")
        checked += 1
        if problems:
            failures += 1
            print(f"FAIL {name}:\n  " + "\n  ".join(problems))
        else:
            print(f"ok   {name}")
    print(f"{checked} part(s) cross-checked, {failures} failure(s)")
    return 1 if failures or checked == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
