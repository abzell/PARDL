"""Run the conformance corpus against a tool through the runner protocol (spec/conformance.md).

    python3 corpus/tools/run_conformance.py --tool "<command>" corpus
    python3 corpus/tools/run_conformance.py --tool "<command>" --level 2 --case 'sketch_*' corpus
    python3 corpus/tools/run_conformance.py --self-test corpus

For every case the runner copies the case's files (not `expected.json` or the reference model) into a
temporary folder, sends the tool one request (JSON on standard input), reads one reply (JSON on
standard output) and compares it with `expected.json` by the rules of spec/conformance.md § Comparing.
It prints a report per level and scope and the levels the tool may claim; `--json FILE` writes the
report as JSON, and `--require-level N` (with `--scope`) makes the exit status 1 unless level N passes.

`--self-test` drives the runner with its own oracle, a stand-in tool that answers from the expected
values: unchanged answers must pass every check, answers moved by a tenth of each tolerance must still
pass, and answers moved by ten times each tolerance must fail every case that has such values. It is
test tooling for this script, not an implementation of the format.
"""
import argparse
import concurrent.futures
import copy
import fnmatch
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

PROTOCOL = "pardl-conformance/1"

# Keys of expected.json that are not values a tool reports.
NOT_COMPARED = {"note", "baseline", "implementation_defined"}
# Keys the runner checks itself, from the reply's diagnostics, lock, connectors or migration.
DERIVED = {"codes", "info", "lines", "fails", "strict_codes", "lock_written", "absent", "canonical",
           "conflict", "not_named"}
# Keys whose value is a map from configuration name to a result: the request lists the names.
CONFIG_MAPS = {"bom", "mass_properties", "checks", "fasteners", "routes", "volumes_configs",
               "explode_configs"}
# Keys whose value is a map from a name to a result, of which only the listed names are compared.
NAMED = {"points", "entities", "parts", "topology", "curves", "threads", "views", "annotations",
         "tables", "balloons"}
# Statements that make a part's case Level 3: features, connectors and published geometry, which a
# tool evaluates when it regenerates the part (spec/conformance.md § Levels).
GEOMETRY_STATEMENTS = re.compile(
    r"^\s*(extrude|revolve|sweep|loft|hole|fillet|chamfer|shell|draft|rib|linear_pattern|"
    r"circular_pattern|mirror|combine|connector|publish|boolean|split|delete_body|move|curve3d|helix|thread)\b", re.M)
# Numbers that are counts or ordinals, compared exactly.
EXACT = {"dof", "solids", "faces", "edges", "vertices", "translations", "rotations", "item",
         "quantity", "steps", "entity_count", "step", "pieces"}
UNIT_VECTORS = {"x", "y", "z", "axis", "normal"}
ANGLE_COORDINATES = {"angle", "angle1", "angle2", "rx", "ry", "rz"}

SCOPES = ("parts", "assemblies", "all")
SCOPE_NAMES = {"parts": "parts", "assemblies": "parts and assemblies", "all": "every case"}


# --- cases -----------------------------------------------------------------------------------------

def reader_code(code):
    """Codes a reader reports without evaluating: general (E0/W0/I0) and lexical/syntax (1xxx)."""
    return code[1] in "01"


SYNTAX_CODES = ("E1", "E0101", "E0103", "E0001")


def sources(case_dir):
    out = []
    for root, dirs, files in os.walk(case_dir):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
        for f in sorted(files):
            if f.endswith((".pdlprt", ".pdlasm", ".pdldrw")):
                out.append(os.path.relpath(os.path.join(root, f), case_dir).replace(os.sep, "/"))
    return out


def entry_of(case_dir, name):
    toml = os.path.join(case_dir, "bundle.toml")
    if os.path.isfile(toml):
        for line in open(toml, encoding="utf-8"):
            key, _, value = line.partition("=")
            if key.strip() == "entry":
                return value.strip().strip('"')
    if os.path.isfile(os.path.join(case_dir, "before.pdlprt")):
        return "before.pdlprt"
    return f"parts/{name}.pdlprt"


class Case:
    def __init__(self, root, name):
        self.name = name
        self.dir = os.path.join(root, name)
        path = os.path.join(self.dir, "expected.json")
        self.migration = not os.path.isfile(path)
        self.expected = {} if self.migration else json.load(open(path, encoding="utf-8"))
        # values spec/kernel.md § Implementation-defined results leaves open: asked for, not compared
        self.open = [n.split(".") for n in self.expected.get("implementation_defined", [])]
        self.entry = entry_of(self.dir, name)
        if os.path.isdir(os.path.join(self.dir, "drawings")) or self.entry.endswith(".pdldrw"):
            self.scope = "drawings"
        elif (os.path.isdir(os.path.join(self.dir, "assemblies"))
              or self.entry.endswith(".pdlasm")):
            self.scope = "assemblies"
        else:
            self.scope = "parts"
        codes = self.expected.get("codes", [])
        texts = [open(os.path.join(self.dir, p), encoding="utf-8", newline="").read()
                 for p in sources(self.dir)]
        if self.migration:
            self.level = 2
        elif self.scope != "parts" or any(GEOMETRY_STATEMENTS.search(t) for t in texts):
            self.level = 3
        else:
            self.level = 2
        self.naming = "sweeps" in self.expected and self.scope == "parts"
        syntax = any(c.startswith(SYNTAX_CODES) for c in codes)
        self.canonical = {} if (syntax or self.migration) else {
            p: open(os.path.join(self.dir, p), encoding="utf-8", newline="").read()
            for p in sources(self.dir)}
        self.canonical.update(self.expected.get("canonical", {}))


def load_cases(root, patterns):
    names = sorted(d for d in os.listdir(root)
                   if os.path.isdir(os.path.join(root, d)) and d not in ("tools", "__pycache__")
                   and (os.path.isfile(os.path.join(root, d, "expected.json"))
                        or os.path.isfile(os.path.join(root, d, "before.pdlprt"))))
    if patterns:
        names = [n for n in names if any(fnmatch.fnmatch(n, p) for p in patterns)]
    return [Case(root, n) for n in names]


# --- requests --------------------------------------------------------------------------------------

def want_of(key, value):
    """What the request asks for an expected key: its inputs, without the expected values."""
    if key in ("sweeps", "builds"):
        return [{k: e[k] for k in ("set", "config") if k in e}
                | {"keys": [k for k in e if k not in ("set", "config")]} for e in value]
    if key == "sweep":
        first = value["results"][0] if value["results"] else {}
        return {k: value[k] for k in ("param", "from", "to", "steps")} | {
            "keys": [k for k in first if k != "value"]}
    if key == "configs":
        return {c: list(v) for c, v in value.items()}
    if key in CONFIG_MAPS:
        return list(value)
    if key == "source_hashes":
        return {p: list(v) for p, v in value.items()}
    if key in NAMED:
        return list(value)
    return True


def request(case, level):
    """The request for a case, asking only for what checks up to `level` compare."""
    want = {}
    if case.canonical:
        want["canonical"] = sorted(case.canonical)
    if case.migration:
        if level >= 2:
            want["migrate"] = {"file": "before.pdlprt", "to": "0.2"}
    else:
        want["diagnostics"] = True
    full = level >= case.level
    if full and not case.migration:
        e = case.expected
        if "fails" in e:
            want["fails"] = True
        if "strict_codes" in e:
            want["strict_diagnostics"] = True
        if e.get("lock_written"):
            want["lock"] = True
        if "absent" in e:
            want["connectors"] = True
        for k, v in e.items():
            if k not in NOT_COMPARED and k not in DERIVED:
                want[k] = want_of(k, v)
    if case.naming and level >= 4:
        want["names"] = True
        want["sweeps"] = want_of("sweeps", case.expected["sweeps"])
        for s in want["sweeps"]:
            s["keys"] = sorted(set(s["keys"]) | {"names"})
    return {"protocol": PROTOCOL, "case": case.name, "entry": case.entry, "level": level,
            "want": want}


def copy_case(case, into):
    def ignore(d, names):
        drop = {"expected.json", "reference.py", "__pycache__", "after.pdlprt", "refused"}
        return [n for n in names if n in drop] if os.path.abspath(d) == os.path.abspath(case.dir) \
            else [n for n in names if n == "__pycache__"]
    dest = os.path.join(into, case.name)
    shutil.copytree(case.dir, dest, ignore=ignore)
    return dest


def ask(tool, case, level, timeout):
    """Runs the tool on one case; returns (reply, error)."""
    with tempfile.TemporaryDirectory(prefix="pardl-conf-") as tmp:
        bundle = copy_case(case, tmp)
        req = request(case, level) | {"bundle": bundle}
        try:
            p = subprocess.run(tool, input=json.dumps(req), capture_output=True, text=True,
                               cwd=bundle, timeout=timeout, encoding="utf-8")
        except subprocess.TimeoutExpired:
            return None, f"no reply within {timeout} s"
        except OSError as e:
            return None, f"cannot run the tool: {e}"
        if p.returncode != 0:
            return None, f"exit status {p.returncode}: {p.stderr.strip()[-400:]}"
        try:
            reply = json.loads(p.stdout)
        except ValueError as e:
            return None, f"reply is not JSON: {e}"
        if not isinstance(reply, dict) or reply.get("protocol") != PROTOCOL:
            return None, f"reply does not name protocol {PROTOCOL}"
        return reply, None


# --- comparing -------------------------------------------------------------------------------------

CONTINUITY_LIMITS = {"gap_mm": 1e-5, "angle_deg": 1e-3, "curvature_jump_per_mm": 1e-4}


def tolerance(path):
    """(kind, amount) for a number at `path` (a list of keys and indices from the top)."""
    top = path[0]
    keys = [p for p in path if isinstance(p, str)]
    leaf = keys[-1]
    if "dimensions" in keys and keys.index("dimensions") == len(keys) - 2:  # a drawing's dimensions
        return ("abs", 1e-6)
    if leaf in EXACT:
        return ("abs", 0.0)
    if top == "continuity":  # spec/surfaces.md § Continuity: each measure at most its limit
        return ("limit", CONTINUITY_LIMITS.get(leaf, 0.0))
    if top == "views":
        if leaf in ("eye", "up", "right", "scale", "hatch_angle_deg"):
            return ("abs", 1e-9)
        if leaf == "area_mm2":  # spec/drawing.md § Derived view results
            return ("rel_abs", (1e-6, 1e-4))
        return ("abs", 1e-4)
    if top in ("annotations", "tables", "balloons"):  # spec/drawing.md § Annotation results
        return ("abs", 1e-6) if leaf == "value" else ("abs", 1e-4)
    if top in ("explode", "explode_configs"):
        return ("abs", 1e-9)
    if top == "points":
        return ("abs", 1e-6)
    if top == "welds":
        return ("rel", 1e-6)
    if top == "cut_list":  # spec/weldments.md § Conformance
        return {"mass_kg": ("rel", 1e-9), "angles_deg": ("abs", 1e-9)}.get(leaf, ("abs", 1e-6))
    if top == "material":
        return ("rel", 1e-9)
    if top == "bom":
        return ("rel", 1e-9) if leaf == "mass_kg" else ("abs", 1e-6)
    if top in ("fasteners", "routes"):
        return ("abs", 1e-6)
    if top == "checks":
        return ("rel", 1e-6) if leaf == "volume_mm3" else ("abs", 1e-6)
    if "joints" in keys and keys.index("joints") == len(keys) - 3:
        return ("abs", 1e-6) if leaf in ANGLE_COORDINATES else ("abs", 1e-5)
    if leaf in UNIT_VECTORS:
        return ("abs", 1e-9)
    if leaf.endswith(("_mm3", "_mm2")) or "volumes_mm3" in keys or top == "volumes_configs":
        return ("rel", 1e-6)
    if leaf == "mass_kg":
        return ("rel", 1e-6)
    if leaf.endswith("_deg"):
        return ("abs", 1e-6)
    if leaf.endswith("_mm") or leaf in ("bbox_min_mm", "bbox_max_mm", "center_of_mass_mm"):
        return ("abs", 1e-5)
    return ("abs", 1e-9)


def allowed(kind, tol, value):
    """The largest difference from `value` that a tolerance allows."""
    if kind == "rel_abs":  # relative or absolute, whichever is larger
        return max(tol[0] * abs(value), tol[1])
    return tol * max(abs(value), 1e-300) if kind == "rel" else tol


def where(path):
    return "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in path).lstrip(".")


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def compare(path, exp, got, out):
    """Appends a message to `out` for every difference between `exp` and `got`."""
    if len(out) > 20:
        return
    key = [p for p in path if isinstance(p, str)]
    if path and path[0] == "mass_properties" or (key and key[-1] == "mass_properties"):
        if isinstance(exp, dict) and "mass_kg" in exp:
            return compare_mass(path, exp, got, out)
    if number(exp):
        if not number(got) or not math.isfinite(got):
            out.append(f"{where(path)}: expected {exp}, got {json.dumps(got)}")
            return
        kind, tol = tolerance(path)
        if kind == "limit":
            if not 0 <= got <= tol:
                out.append(f"{where(path)}: {got} is not between 0 and the limit {tol:g}")
            return
        bound = allowed(kind, tol, exp)
        if kind == "rel_abs":
            kind, tol = "abs", bound
        if abs(got - exp) > bound:
            out.append(f"{where(path)}: expected {exp}, got {got} (tolerance {kind} {tol:g})")
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append(f"{where(path)}: expected an object, got {json.dumps(got)[:80]}")
            return
        named = path and isinstance(path[-1], str) and path[-1] in NAMED and len(path) == 1
        if not named and set(exp) != set(got):
            missing, extra = sorted(set(exp) - set(got)), sorted(set(got) - set(exp))
            out.append(f"{where(path) or 'reply'}: missing {missing[:8]}, unexpected {extra[:8]}")
        for k in exp:
            if k in got:
                compare(path + [k], exp[k], got[k], out)
            elif named:
                out.append(f"{where(path + [k])}: missing")
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append(f"{where(path)}: expected {json.dumps(exp)[:120]}, got {json.dumps(got)[:120]}")
            return
        if key and key[-1] == "ends_mm" and len(exp) == 2:  # a line's ends are an unordered pair
            a, b = [], []
            compare(path + [0], exp[0], got[0], a)
            compare(path + [1], exp[1], got[1], a)
            compare(path + [0], exp[0], got[1], b)
            compare(path + [1], exp[1], got[0], b)
            if a and b:
                out.extend(a)
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            compare(path + [i], e, g, out)
        return
    if exp != got:
        out.append(f"{where(path)}: expected {json.dumps(exp)}, got {json.dumps(got)}")


def compare_mass(path, exp, got, out):
    """Mass properties, as spec/assembly.md § Mass properties, Comparing says."""
    if not isinstance(got, dict) or set(got) != set(exp):
        out.append(f"{where(path)}: expected the keys {sorted(exp)}, got {json.dumps(got)[:120]}")
        return
    try:
        largest = max(abs(m) for m in exp["principal_moments_kg_mm2"]) or 1.0
        if abs(got["mass_kg"] - exp["mass_kg"]) > 1e-6 * abs(exp["mass_kg"]):
            out.append(f"{where(path)}.mass_kg: expected {exp['mass_kg']}, got {got['mass_kg']}")
        for a, b in zip(exp["center_of_mass_mm"], got["center_of_mass_mm"], strict=True):
            if abs(a - b) > 1e-5:
                out.append(f"{where(path)}.center_of_mass_mm: expected {exp['center_of_mass_mm']}, "
                           f"got {got['center_of_mass_mm']}")
                break
        rows = zip(exp["inertia_kg_mm2"], got["inertia_kg_mm2"], strict=True)
        if any(abs(a - b) > 1e-6 * largest for r, s in rows for a, b in zip(r, s, strict=True)):
            out.append(f"{where(path)}.inertia_kg_mm2: differs by more than 1e-6 of {largest:g}")
        moments = exp["principal_moments_kg_mm2"]
        for a, b in zip(moments, got["principal_moments_kg_mm2"], strict=True):
            if abs(a - b) > 1e-6 * largest:
                out.append(f"{where(path)}.principal_moments_kg_mm2: expected {moments}, "
                           f"got {got['principal_moments_kg_mm2']}")
                break
        for i, (ea, ga) in enumerate(zip(exp["principal_axes"], got["principal_axes"], strict=True)):
            others = [m for j, m in enumerate(moments) if j != i]
            if all(abs(moments[i] - m) > 1e-6 * largest for m in others):
                same = all(abs(a - b) <= 1e-6 for a, b in zip(ea, ga, strict=True))
                flipped = all(abs(a + b) <= 1e-6 for a, b in zip(ea, ga, strict=True))
                if not (same or flipped):
                    out.append(f"{where(path)}.principal_axes[{i}]: expected {ea}, got {ga}")
        if got["warnings"] != exp["warnings"]:
            out.append(f"{where(path)}.warnings: expected {exp['warnings']}, got {got['warnings']}")
    except (KeyError, TypeError, ValueError) as e:
        out.append(f"{where(path)}: malformed ({e})")


def diagnostics(reply, key="diagnostics"):
    """(codes, info, lines) from the reply's diagnostics list, in the order reported."""
    ds = reply.get("results", {}).get(key)
    if not isinstance(ds, list):
        return None
    codes = [d.get("code") for d in ds if isinstance(d, dict) and not str(d.get("code")).startswith("I")]
    info = [d.get("code") for d in ds if isinstance(d, dict) and str(d.get("code")).startswith("I")]
    lines = [d.get("line") for d in ds if isinstance(d, dict) and not str(d.get("code")).startswith("I")]
    return codes, info, lines


# Syntax errors after which a parser's recovery decides what else it reports: after one of these only
# the first error is compared (spec/conformance.md § Comparing).
RECOVERY_CODES = {"E1001", "E1002", "E1003", "E1004", "E1005", "E1101", "E1102", "E1103", "E1201",
                  "E1203", "E1204", "E1205"}


def codes_differ(what, exp, exp_lines, got, got_lines):
    """A message if the reported codes (and, where expected, their lines) differ, else None."""
    if any(c in RECOVERY_CODES for c in exp):
        exp, got = exp[:1], got[:1]
        exp_lines, got_lines = (exp_lines or [])[:1] or None, got_lines[:1]
        what += " (the first only, after a syntax error)"
    if got != exp:
        return f"{what}: expected {exp}, got {got}"
    if exp_lines and list(got_lines) != list(exp_lines):
        return f"{what} lines: expected {exp_lines}, got {got_lines}"
    return None


def check_reader(case, reply):
    """Level 1: canonical text, and the reader's diagnostics (their codes and lines)."""
    out = []
    res = reply.get("results", {})
    got = res.get("canonical", {})
    for p, text in sorted(case.canonical.items()):
        if not isinstance(got, dict) or got.get(p) != text:
            out.append(f"canonical form of {p} differs")
    if not case.migration:
        d = diagnostics(reply)
        if d is None:
            out.append("no diagnostics in the reply")
        else:
            exp = case.expected.get("codes", [])
            exp_lines = case.expected.get("lines")
            mine = [(c, exp_lines[i] if exp_lines else None) for i, c in enumerate(exp) if reader_code(c)]
            theirs = [(c, d[2][i]) for i, c in enumerate(d[0]) if reader_code(str(c))]
            diff = codes_differ("reader codes", [c for c, _ in mine],
                                [n for _, n in mine] if exp_lines else None,
                                [c for c, _ in theirs], [n for _, n in theirs])
            if diff:
                out.append(diff)
    return out


def check_full(case, reply):
    """The case at its own level: every key of expected.json."""
    out = []
    res = reply.get("results", {})
    e = case.expected
    if case.migration:
        got = res.get("migrate")
        after = os.path.join(case.dir, "after.pdlprt")
        if os.path.isfile(after):
            text = open(after, encoding="utf-8", newline="").read()
            if not isinstance(got, dict) or got.get("text") != text:
                out.append("migrated text differs from after.pdlprt")
        elif not isinstance(got, dict) or got.get("refused") is not True:
            out.append("the migration must be refused")
        return out
    d = diagnostics(reply)
    if d is None:
        return ["no diagnostics in the reply"]
    if "codes" in e:
        diff = codes_differ("codes", e["codes"], e.get("lines"), d[0], d[2])
        if diff:
            out.append(diff)
    if "conflict" in e or "not_named" in e:
        errors = [x for x in reply["results"]["diagnostics"]
                  if isinstance(x, dict) and str(x.get("code")).startswith("E")]
        message = str(errors[0].get("message", "")) if errors else ""
        missing = [w for w in e.get("conflict", []) if w not in message]
        named = [w for w in e.get("not_named", []) if w in message]
        if missing or named:
            out.append(f"conflict: the first error's message {json.dumps(message)} must name "
                       f"{missing} and not {named}")
    if "info" in e and d[1] != e["info"]:
        out.append(f"info: expected {e['info']}, got {d[1]}")
    if "fails" in e and res.get("fails") is not e["fails"]:
        out.append(f"fails: expected {e['fails']}, got {json.dumps(res.get('fails'))}")
    if "strict_codes" in e:
        s = diagnostics(reply, "strict_diagnostics")
        if s is None or s[0] != e["strict_codes"]:
            out.append(f"strict_codes: expected {e['strict_codes']}, got {s and s[0]}")
    if e.get("lock_written"):
        lock = open(os.path.join(case.dir, "bundle.lock"), encoding="utf-8", newline="").read()
        if res.get("lock") != lock:
            out.append("the lock written differs from bundle.lock")
    if "absent" in e:
        conns = res.get("connectors")
        if not isinstance(conns, dict):
            out.append("absent: no connectors in the reply")
        else:
            present = sorted(set(e["absent"]) & set(conns))
            if present:
                out.append(f"absent: {present} must not exist")
    for k, v in e.items():
        if k in NOT_COMPARED or k in DERIVED:
            continue
        if k not in res:
            out.append(f"{k}: " + ("unsupported" if k in reply.get("unsupported", []) else "missing"))
            continue
        compare([k], v, settled(case, k, v, strip_names(k, res[k])), out)
    return out


def open_places(case, key, value):
    """(object, member) of every implementation-defined value of the case that is below `key`: at the
    top, and in each entry of `sweeps` and `builds`."""
    entries = value if key in ("sweeps", "builds") and isinstance(value, list) else [{key: value}]
    for i, entry in enumerate(entries):
        for name in case.open:
            at = entry
            for step in name[:-1]:
                at = at.get(step) if isinstance(at, dict) else None
            if isinstance(at, dict) and name[-1] in at:
                yield (i, *name), at, name[-1]


def settled(case, key, exp, got):
    """The reply's value with its implementation-defined parts replaced by the expected ones; a part
    that is missing stays missing and is reported."""
    box = {key: copy.deepcopy(got)}
    if [key] in case.open:
        return exp
    want = {where: at[last] for where, at, last in open_places(case, key, exp)}
    for where, at, last in open_places(case, key, box[key]):
        if where in want:
            at[last] = want[where]
    return box[key]


def strip_names(key, value):
    """The level 4 `names` inside sweep results are checked by check_naming, not here."""
    if key == "sweeps" and isinstance(value, list):
        return [{k: v for k, v in s.items() if k != "names"} if isinstance(s, dict) else s for s in value]
    return value


def check_naming(case, reply):
    """Level 4: the same persistent names in the default build and in every swept parameter set."""
    res = reply.get("results", {})
    base = res.get("names")
    if not isinstance(base, list) or not base:
        return ["names: missing or empty"]
    if sorted(set(base)) != sorted(base):
        return ["names: listed more than once"]
    out = []
    sweeps = res.get("sweeps")
    if not isinstance(sweeps, list) or len(sweeps) != len(case.expected["sweeps"]):
        return ["sweeps: missing"]
    for i, s in enumerate(sweeps):
        names = s.get("names") if isinstance(s, dict) else None
        if not isinstance(names, list) or sorted(names) != sorted(base):
            lost = sorted(set(base) - set(names or []))[:5]
            new = sorted(set(names or []) - set(base))[:5]
            out.append(f"sweeps[{i}] {case.expected['sweeps'][i]['set']}: names lost {lost}, new {new}")
    return out


# --- running ---------------------------------------------------------------------------------------

def run_case(tool, case, level, timeout):
    reply, error = ask(tool, case, level, timeout)
    checks = []  # (level, failures)

    def add(lv, fn):
        if lv <= level:
            checks.append((lv, [error] if error else fn(case, reply)))
    add(1, check_reader)
    add(case.level, check_full)
    if case.naming:
        add(4, check_naming)
    return {"case": case.name, "scope": case.scope, "level": case.level,
            "checks": [{"level": lv, "ok": not f, "failures": f} for lv, f in checks]}


def summarize(results, level):
    rows = []
    claims = {}
    within = {"parts": ("parts",), "assemblies": ("parts", "assemblies"),
              "all": ("parts", "assemblies", "drawings")}
    for scope in SCOPES:
        claim = 0
        for lv in range(1, level + 1):
            relevant = [c for r in results if r["scope"] in within[scope]
                        for c in r["checks"] if c["level"] == lv]
            passed = sum(c["ok"] for c in relevant)
            rows.append((lv, scope, passed, len(relevant)))
            if claim == lv - 1 and passed == len(relevant):
                claim = lv
        claims[scope] = claim
    return rows, claims


def run(tool, cases, level, timeout, jobs, quiet=False):
    results = [None] * len(cases)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(run_case, tool, c, level, timeout): i for i, c in enumerate(cases)}
        for f in concurrent.futures.as_completed(futures):
            i = futures[f]
            results[i] = f.result()
            r = results[i]
            if not quiet:
                for c in r["checks"]:
                    if not c["ok"]:
                        print(f"FAIL {r['case']} (level {c['level']}): " + "; ".join(c["failures"][:4]),
                              flush=True)
    return results


def print_report(rows, claims):
    print()
    print("| Level | Scope | Passed | Checks |")
    print("| --- | --- | ---: | ---: |")
    names = {1: "1 reader", 2: "2 evaluator", 3: "3 geometry", 4: "4 naming"}
    for lv, scope, passed, total in rows:
        print(f"| {names[lv]} | {SCOPE_NAMES[scope]} "
              f"| {passed} | {total} |")
    print()
    for scope, claim in claims.items():
        print(f"Level passed for {SCOPE_NAMES[scope]}: {claim or 'none'}")


# --- the self-test oracle --------------------------------------------------------------------------

def perturb(path, value, scale):
    """Moves every toleranced number by `scale` times its tolerance."""
    if number(value):
        kind, tol = tolerance(path)
        if tol == 0.0 or isinstance(value, bool):
            return value
        step = scale * (tol * abs(value) if kind == "rel" else allowed(kind, tol, value))
        return value + step if value >= 0 else value - step
    if isinstance(value, dict):
        if (path and path[-1] == "mass_properties") or (len(path) >= 2 and path[0] == "mass_properties"):
            if "mass_kg" in value:
                v = copy.deepcopy(value)
                v["mass_kg"] += scale * 1e-6 * abs(v["mass_kg"])
                return v
        return {k: perturb(path + [k], v, scale) for k, v in value.items()}
    if isinstance(value, list):
        return [perturb(path + [i], v, scale) for i, v in enumerate(value)]
    return value


def oracle(corpus, scale, mutate=False, vary=False):
    """Answers a request from the case's expected values (stand-in tool for --self-test)."""
    req = json.load(sys.stdin)
    case = Case(corpus, req["case"])
    want, e, res = req["want"], case.expected, {}
    if "canonical" in want:
        res["canonical"] = {p: case.canonical[p] for p in want["canonical"]}
    if "migrate" in want:
        after = os.path.join(case.dir, "after.pdlprt")
        res["migrate"] = {"text": open(after, encoding="utf-8", newline="").read()} \
            if os.path.isfile(after) else {"refused": True}
    if "diagnostics" in want:
        lines = e.get("lines") or [1] * len(e.get("codes", []))
        message = " ".join(e.get("conflict", []))
        res["diagnostics"] = [{"code": c, "file": case.entry, "line": lines[i], "message": message}
                              for i, c in enumerate(e.get("codes", []))] + \
            [{"code": c, "file": case.entry, "line": 1} for c in e.get("info", [])]
    if "strict_diagnostics" in want:
        res["strict_diagnostics"] = [{"code": c, "file": case.entry, "line": 1} for c in e["strict_codes"]]
    if "fails" in want:
        res["fails"] = e["fails"]
    if "lock" in want:
        res["lock"] = open(os.path.join(case.dir, "bundle.lock"), encoding="utf-8", newline="").read()
    if "names" in want:
        res["names"] = ["face:a", "edge:a.b"]
    for k, w in want.items():
        if k in e and k not in res:
            res[k] = perturb([k], e[k], scale) if scale else e[k]
    if want.get("connectors") is True and "connectors" not in e:
        res["connectors"] = {}
    if vary:  # implementation-defined values may be anything
        for k in list(res):
            if [k] in case.open:
                res[k] = perturb([k], e[k], 1e6)
                continue
            res[k] = copy.deepcopy(res[k])
            for _, at, last in open_places(case, k, res[k]):
                at[last] = at[last] + 1 if last in EXACT else perturb([k, last], at[last], 1e6)
    if "names" in want:
        res["sweeps"] = [dict(s, names=["face:a", "edge:a.b"]) for s in res["sweeps"]]
    if mutate:  # a wrong first diagnostic, and a space at the end of every canonical text
        res.get("diagnostics", []).insert(0, {"code": "W0999", "file": case.entry, "line": 1})
        res["canonical"] = {p: t + " " for p, t in res.get("canonical", {}).items()}
        if "migrate" in res:
            res["migrate"] = {"refused": True} if "text" in res["migrate"] else {"text": ""}
    json.dump({"protocol": PROTOCOL, "results": res}, sys.stdout)


def has_numbers(case):
    def walk(path, v):
        if number(v):
            return tolerance(path)[1] != 0.0
        if isinstance(v, dict):
            return any(walk(path + [k], x) for k, x in v.items())
        if isinstance(v, list):
            return any(walk(path + [i], x) for i, x in enumerate(v))
        return False
    return any(walk([k], v) for k, v in case.expected.items()
               if k not in NOT_COMPARED and k not in DERIVED and [k] not in case.open)


def self_test(corpus, cases, jobs):
    me = [sys.executable, "-I", os.path.abspath(__file__), "--oracle", os.path.abspath(corpus)]
    ok = True
    for scale, label in ((0, "unchanged"), (0.1, "within tolerance")):
        results = run(me + ["--scale", str(scale)], cases, 4, 120, jobs, quiet=False)
        bad = [r["case"] for r in results if not all(c["ok"] for c in r["checks"])]
        print(f"self-test, answers {label}: {len(results) - len(bad)} of {len(results)} cases pass")
        ok &= not bad
    free = [c for c in cases if c.open]
    results = run(me + ["--vary"], free, 4, 120, jobs, quiet=True)
    bad = [r["case"] for r in results if not all(c["ok"] for c in r["checks"])]
    print(f"self-test, other implementation-defined values: {len(results) - len(bad)} of "
          f"{len(results)} cases with some pass" + (f"; failing: {bad[:10]}" if bad else ""))
    ok &= not bad
    numeric = [c for c in cases if has_numbers(c)]
    results = run(me + ["--scale", "10"], numeric, 4, 120, jobs, quiet=True)
    passed = [r["case"] for r in results if all(c["ok"] for c in r["checks"])]
    print(f"self-test, answers ten tolerances off: {len(results) - len(passed)} of {len(results)} "
          f"cases with values fail" + (f"; still passing: {passed[:10]}" if passed else ""))
    ok &= not passed
    results = run(me + ["--mutate"], cases, 4, 120, jobs, quiet=True)
    passed = [r["case"] for r in results if all(c["ok"] for c in r["checks"])]
    print(f"self-test, a wrong diagnostic and canonical text: {len(results) - len(passed)} of "
          f"{len(results)} cases fail" + (f"; still passing: {passed[:10]}" if passed else ""))
    ok &= not passed
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("corpus", nargs="?")
    ap.add_argument("--tool", help="the command that answers requests (split like a shell)")
    ap.add_argument("--level", type=int, default=4, choices=range(1, 5))
    ap.add_argument("--case", action="append", help="only cases matching this pattern (repeatable)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per case")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--json", help="write the report to this file")
    ap.add_argument("--require-level", type=int, choices=range(1, 5))
    ap.add_argument("--scope", choices=SCOPES, default="all",
                    help="the scope --require-level applies to")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--oracle", help=argparse.SUPPRESS)
    ap.add_argument("--scale", type=float, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--mutate", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--vary", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.oracle:
        oracle(a.oracle, a.scale, a.mutate, a.vary)
        return 0
    if not a.corpus:
        ap.error("the corpus folder is required")
    cases = load_cases(a.corpus, a.case)
    if not cases:
        print("no cases", file=sys.stderr)
        return 2
    if a.self_test:
        return 0 if self_test(a.corpus, cases, a.jobs) else 1
    if not a.tool:
        ap.error("--tool is required")
    results = run(shlex.split(a.tool), cases, a.level, a.timeout, a.jobs)
    rows, claims = summarize(results, a.level)
    print_report(rows, claims)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"protocol": PROTOCOL, "level": a.level, "cases": results,
                       "summary": [{"level": lv, "scope": s, "passed": p, "checks": t} for lv, s, p, t in rows],
                       "passed": claims}, f, indent=2)
            f.write("\n")
    if a.require_level:
        return 0 if claims[a.scope] >= a.require_level else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
