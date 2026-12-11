"""Diagnostic and canonical-form cases for the conformance levels (spec/conformance.md; issue #85).

Writes `diag_*`: one small part per diagnostic code that no other case covers, with the exact codes
and the line each is reported on (`lines`); and `fmt_*`: parts written out of canonical form, with the
exact canonical text a formatter must produce (`canonical`). No geometry, so no build123d model.

    python3 corpus/tools/gen_diagnostics.py

The line of each expected diagnostic is found from a marker in the source (asserted to occur once),
so the expected values do not depend on how any tool counts lines.
"""
import json
import os
import re
import shutil

from corpuslib import ROOT, write

SKETCH = (
    "  sketch s on plane.XY {\n"
    "    rect plate corner=(0 mm, 0 mm) w=40 mm h=20 mm\n"
    "    constrain fix(plate.bottom_left)\n"
    "  }\n"
)
BLOCK = (
    "  sketch s on plane.XY {\n"
    "    rect r corner=(0 mm, 0 mm) w=60 mm h=40 mm\n"
    "    constrain fix(r.bottom_left)\n"
    "  }\n"
    "  extrude base from s.r distance=40 mm\n"
)

CASES = []


def part(name, title, body, version="0.2"):
    return f'pardl {version}\n\npart {name} "{title}" {{\n{body}}}\n'


def line_of(text, marker):
    """The 1-based line that holds `marker`; the part's own line only if the marker starts with part.
    A number is the line itself."""
    if isinstance(marker, int):
        return marker
    hits = [i + 1 for i, line in enumerate(text.split("\n"))
            if marker in line and (marker.startswith("part ") or not line.startswith("part "))]
    assert len(hits) == 1, (marker, hits)
    return hits[0]


def emit(name, text, codes, at, note, fails=True):
    """A case whose diagnostics are `codes`, the i-th reported on the line holding `at[i]`."""
    assert len(codes) == len(at)
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "parts"))
    with open(os.path.join(d, "parts", f"{name}.pdlprt"), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    expected = {"codes": codes, "lines": [line_of(text, m) for m in at], "fails": fails, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    CASES.append((name, codes))
    print("wrote", name)


def diag(code, title, body, at, note, version="0.2", fails=None, text=None):
    name = f"diag_{code.lower()}"
    src = text if text is not None else part(name, title, body, version)
    emit(name, src, [code], [at], note, fails=code.startswith("E") if fails is None else fails)


# 1. versions and lexical structure (Level 1: a reader reports them) -------------------------------

diag("E0101", "A newer major version", SKETCH, "pardl 1.0",
     "A reader rejects a different major version (spec/versioning.md § Header).", version="1.0")
diag("W0102", "A newer minor version", SKETCH, "pardl 0.9",
     "A newer minor version of the same major version is read with a warning (spec/versioning.md "
     "§ Header).", version="0.9")
diag("E1001", "A character that is not a token", SKETCH + "  param a = 2 mm ~ 3\n", "~ 3",
     "`~` is not an operator or punctuation (spec/lexical.md § Operators and punctuation).")
diag("E1002", "A string without its closing quote", '  param label = "plate\n' + SKETCH, "label",
     "A string ends on its line; a missing closing quote is E1002 (spec/lexical.md § Strings).")
diag("E1004", "An unknown escape in a string", '  param label = "a\\qb"\n' + SKETCH, "label",
     "Only \\\" \\\\ \\n and \\t are escapes (spec/lexical.md § Strings).")
diag("E1006", "An identifier with an uppercase letter", "  param wallThick = 2 mm\n" + SKETCH,
     "wallThick", "Identifiers are lowercase (spec/lexical.md § Identifiers and keywords).")
diag("E1202", "An unknown plane name",
     SKETCH.replace("plane.XY", "plane.XW"), "plane.XW",
     "The only upper names are X, Y, Z, XY, YZ and XZ (spec/lexical.md § Identifiers and keywords).")

name = "diag_e1003"
emit(name, part(name, "A block comment without its end", SKETCH) + "/* the end\n", ["E1003"],
     ["/* the end"], "An unclosed block comment is E1003 (spec/lexical.md § Comments).")
name = "diag_e1005"
emit(name, part(name, "A carriage return", "  param a = 2 mm\r\n" + SKETCH), ["E1005"], ["param a"],
     "Line endings are LF; a carriage return outside a string is E1005 (spec/lexical.md § Source "
     "text).")
name = "diag_e1101"
emit(name, f'part {name} "No file header" {{\n' + SKETCH + "}\n", ["E1101"], [f"part {name}"],
     "Every file starts with the header `pardl <major>.<minor>` (spec/versioning.md § Header).")

# 2. syntax (Level 1; after a syntax error only the first error is compared, spec/conformance.md) ---

diag("E1102", "A parameter without its =", "  param a 2 mm\n" + SKETCH, "param a",
     "A parameter is `param <name> = <expression>`; the = is missing (spec/grammar.ebnf).")
diag("E1201", "An unknown statement", SKETCH + "  widget w size=3 mm\n", "widget",
     "`widget` starts no statement of a part (spec/grammar.ebnf).")
diag("E1203", "Two expressions in one statement", "  param a = 2 mm 3 mm\n" + SKETCH, "param a",
     "A statement ends after its expression; `3 mm` is left over (spec/lexical.md § Statement "
     "termination).")
diag("E1204", "A parameter without a value", "  param a =\n" + SKETCH, "param a",
     "An expression must follow = (spec/grammar.ebnf).")
name = "diag_e1205"
emit(name, f'pardl 0.2\n\npart {name} "A block that is not closed" {{\n' + SKETCH, ["E1205"],
     [f"part {name}"], "The part's block is not closed before the end of the file (spec/grammar.ebnf).")
name = "diag_e1103"
text = part(name, "A closing brace that closes nothing", SKETCH) + "}\n"
emit(name, text, ["E1103"], [text.count("\n")],
     "The last `}` closes no block: an unexpected token (spec/grammar.ebnf).")

# 3. values, parameters and configurations (Level 2) -----------------------------------------------

diag("E2104", "A sketch used as a value", SKETCH + "  param a = s\n", "param a",
     "`s` is a sketch, not a value (spec/expressions.md § Names).")
diag("E2201", "A length plus a mass", "  param a = 2 mm + 3 kg\n" + SKETCH, "param a",
     "`+` needs operands of the same dimension (spec/units.md § Rules).")
diag("E2204", "The square root of a length", "  param a = sqrt(2 mm)\n" + SKETCH, "param a",
     "The square root of mm has a fractional exponent (spec/expressions.md § Functions).")
diag("E2205", "Division by zero", "  param a = 2 mm / 0\n" + SKETCH, "param a",
     "A result must be finite (spec/units.md § Rules).")
diag("E2206", "A function given two arguments", "  param a = sqrt(4, 9)\n" + SKETCH, "param a",
     "`sqrt` takes one argument (spec/expressions.md § Functions).")
diag("E2302", "A negative modeling tolerance", "  tolerance -0.001 mm\n" + SKETCH, "tolerance -",
     "The modeling tolerance is a positive length (spec/units.md § Rules).")
diag("E2304", "A range whose low end is above its high end",
     "  param a = 5 mm range(10 mm, 1 mm)\n" + SKETCH, "param a",
     "`range(lo, hi)` needs lo not above hi (spec/parameters.md § Parameters).")
diag("E2305", "A material with a negative density",
     '  material "foam" density=-0.1 g/cm^3\n' + SKETCH, "material",
     "A material's density is a positive density (spec/units.md § Rules).")
diag("E2403", "A configuration that suppresses a parameter",
     "  param t = 2 mm\n" + SKETCH + "  config default thin { suppress t }\n", "config default thin",
     "`suppress` lists features, sketches or reference geometry; `t` is a parameter "
     "(spec/parameters.md § Configurations).")
diag("E2404", "Two default configurations",
     "  param t = 2 mm\n" + SKETCH + "  config default a { t = 3 mm }\n  config default b { t = 4 mm }\n",
     "config default b", "At most one configuration is default (spec/parameters.md § Configurations).")
diag("W2405", "Configurations without a default",
     "  param t = 2 mm\n" + SKETCH + "  config a { t = 3 mm }\n  config b { t = 4 mm }\n",
     "config a", "Configurations exist but none is default: the base part is the default "
     "(spec/parameters.md § Configurations).")

# 4. sketches (Level 2) ----------------------------------------------------------------------------

diag("E4001", "A sketch entity with an argument it does not take",
     SKETCH.replace("h=20 mm", "h=20 mm depth=3 mm"), "depth=3 mm",
     "`rect` takes `corner` or `center`, `w` and `h` (spec/sketch.md § Entities).")
diag("E4002", "An unknown constraint",
     SKETCH.replace("    constrain fix", "    constrain wobble(plate.top)\n    constrain fix"), "wobble",
     "`wobble` is not a constraint (spec/sketch.md § Constraints).")
diag("E4003", "A constraint with a value it does not take",
     SKETCH.replace("    constrain fix", "    constrain horizontal(plate.top) = 3 mm\n    constrain fix"),
     "horizontal", "`horizontal` is not a dimension and takes no value (spec/sketch.md § Constraints).")
diag("W4102", "A redundant constraint",
     SKETCH.replace("    constrain fix(plate.bottom_left)\n",
                    "    constrain fix(plate.bottom_left)\n    constrain horizontal(plate.top)\n"),
     "horizontal", "A rectangle's top is already horizontal; the constraint adds nothing "
     "(spec/sketch.md § Degrees of freedom and diagnostics).", fails=False)
diag("W4601", "Projected geometry",
     BLOCK + "  sketch u on base.cap_end {\n    project p edges=base.cap_end\n  }\n", "project p",
     "Under format 0.1 the solver ignores projected geometry (spec/sketch.md § Entities; format 0.2 "
     "solves the sketch with it, spec/projection.md).", version="0.1", fails=False)

# 5. references and features --------------------------------------------------------------------------

diag("E3004", "An unknown query filter",
     BLOCK + "  fillet f edges=query(edges, colour=3 mm) r=1 mm\n", "colour",
     "`colour` is not a query filter (spec/naming.md § Queries).")
diag("E5005", "A profile that does not close",
     "  sketch s on plane.XY {\n"
     "    line a start=(0 mm, 0 mm) end=(40 mm, 0 mm)\n"
     "    line b start=(40 mm, 0 mm) end=(40 mm, 20 mm)\n"
     "    constrain fix(a.start)\n"
     "    constrain fix(a.end)\n"
     "    constrain fix(b.start)\n"
     "    constrain fix(b.end)\n"
     "  }\n"
     "  extrude base from s distance=10 mm\n", "extrude base",
     "Two lines make an open chain, not a profile (spec/features.md § Profiles).")
diag("E5006", "A part that starts by removing material",
     SKETCH + "  extrude cut from s.plate distance=10 mm op=subtract\n", "extrude cut",
     "The first solid feature must add material (spec/features.md § Profiles).")
# these need the regenerated geometry (Level 3)
diag("E3002", "A split face named without an ordinal",
     BLOCK + "  sketch u on base.cap_end {\n    rect r corner=(0 mm, 12 mm) w=60 mm h=16 mm\n    constrain fix(r.bottom_left)\n  }\n"
     "  extrude slot from u.r distance=-30 mm op=subtract\n"
     "  sketch v on base.cap_end {\n    circle c center=(10 mm, 5 mm) r=2 mm\n    constrain fix(c.center)\n  }\n",
     "sketch v", "The slot splits the top face in two; `base.cap_end` needs an ordinal (spec/naming.md "
     "§ What later features do to IDs).")
diag("E3003", "A query that selects nothing",
     BLOCK + "  fillet f edges=query(edges, radius=7 mm) r=1 mm\n", "fillet f",
     "A block has no circular edges, so the query selects nothing (spec/naming.md § Queries).")

# 6. canonical form (Level 1) ----------------------------------------------------------------------

def fmt(name, title, source, canonical, note):
    d = os.path.join(ROOT, name)
    shutil.rmtree(d, ignore_errors=True)
    path = f"parts/{name}.pdlprt"
    write(os.path.join(d, path), source)
    expected = {"codes": [], "fails": False, "canonical": {path: canonical}, "note": note}
    write(os.path.join(d, "expected.json"), json.dumps(expected, indent=2) + "\n")
    CASES.append((name, []))
    print("wrote", name)


name = "fmt_layout"
fmt(name, "Spacing, indentation and blank lines",
    f'pardl 0.2\n\n\npart {name}   "Spacing, indentation and blank lines"{{\n'
    "param  t=2  mm # wall\n"
    "      sketch s on plane.XY {\n\n"
    "        rect plate h=20 mm corner=( 0 mm,0 mm ) w=40 mm   \n"
    "    constrain fix( plate.bottom_left )\n"
    "  }\n\n\n"
    "}\n",
    f'pardl 0.2\n\npart {name} "Spacing, indentation and blank lines" {{\n'
    "  param t = 2 mm  # wall\n"
    + SKETCH +
    "}\n",
    "Arguments in the order of the keyword's table, two-space indentation, one space around `=` in a parameter and none inside parentheses, no "
    "trailing spaces, at most one blank line and none after `{` or before `}` (spec/canonical-form.md).")

name = "fmt_numbers"
fmt(name, "Numbers in canonical form",
    f'pardl 0.2\n\npart {name} "Numbers in canonical form" {{\n'
    "  param a = 2.50 mm\n"
    "  param b = 1E+03 mm\n"
    "  param c = 007 mm\n"
    "  param d = 25.0e0 mm\n"
    "  param e = 1E-06 mm\n"
    + SKETCH +
    "}\n",
    f'pardl 0.2\n\npart {name} "Numbers in canonical form" {{\n'
    "  param a = 2.5 mm\n"
    "  param b = 1e3 mm\n"
    "  param c = 7 mm\n"
    "  param d = 25 mm\n"
    "  param e = 1e-6 mm\n"
    + SKETCH +
    "}\n",
    "Numbers lose leading zeros and trailing zeros of the fraction; an exponent is a lowercase e without "
    "+ or leading zeros, and a zero exponent goes; the value is not rewritten "
    "(spec/canonical-form.md § Numbers).")

name = "fmt_statements"
fmt(name, "One statement per line",
    f'pardl 0.2\n\npart {name} "One statement per line" {{\n'
    "  param a = 2 mm; param b = 3 mm\n"
    + SKETCH +
    "  config default big { a = 4 mm; b = 5 mm }\n"
    "}\n",
    f'pardl 0.2\n\npart {name} "One statement per line" {{\n'
    "  param a = 2 mm\n"
    "  param b = 3 mm\n"
    + SKETCH +
    "  config default big { a = 4 mm; b = 5 mm }\n"
    "}\n",
    "Statements separated by `;` go on lines of their own, except inside a configuration's block, "
    "which stays on one line (spec/canonical-form.md).")

# every code in the registry is covered by some case, or listed in spec/conformance.md as not covered
registry = set(re.findall(r"^\| ([EWI]\d{4}) \|", open(os.path.join(ROOT, "..", "spec", "diagnostics.md"),
                                                         encoding="utf-8").read(), re.M))
covered = set()
for case in os.listdir(ROOT):
    path = os.path.join(ROOT, case, "expected.json")
    if os.path.isfile(path):
        covered |= set(re.findall(r'"([EWI]\d{4})"', open(path, encoding="utf-8").read()))
NOT_COVERED = {"E4301", "E6301"}
missing = registry - covered - NOT_COVERED
assert not missing, f"codes without a case: {sorted(missing)}"
assert not (NOT_COVERED & covered), NOT_COVERED & covered
print(f"{len(CASES)} cases; {len(registry - NOT_COVERED)} of {len(registry)} codes covered")
