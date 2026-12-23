# Conformance

Status: **normative** (format 0.2, #85). Decisions: ADR 0034.

This chapter says what an implementation must do to claim conformance to a format version: the four
**levels**, which cases of the conformance corpus (`corpus/`) count toward each, how results are
**compared**, and the **runner protocol**, a tool-neutral interface through which the open runner
(`corpus/tools/run_conformance.py`) checks any implementation. The runner is test tooling for the
format, not an implementation of it.

## Levels

Each level includes the ones below it.

| Level | Name | An implementation at this level |
| --- | --- | --- |
| 1 | Reader | reads every file: reports the versioning and syntax diagnostics (`E0xxx`, `W0xxx`, `E1xxx`) on the right lines, and writes the canonical form of every file that has one (spec/canonical-form.md) |
| 2 | Evaluator | evaluates parts without geometry: parameters, units and expressions, configurations, sketches (solved coordinates and degrees of freedom), metadata, and migration (spec/versioning.md); reports every diagnostic of such parts |
| 3 | Geometry | regenerates parts and assemblies: mass properties, boxes and topology counts at tier T2 (spec/kernel.md), connectors and published geometry, placements, joints, BOMs, mass properties of assemblies, exploded views, fasteners, routes, welds and checks; reports every diagnostic |
| 4 | Naming | keeps persistent names (spec/naming.md): the same set of names in every parameter set a case sweeps |

Results are compared at **tier T2**. Tier T1 (identical results) is required of one implementation on
one platform (spec/kernel.md) but is not part of conformance between implementations; a tool may
state, beside its level, that it reproduces T1 across platforms.

### Scopes

A level is claimed for one of three scopes:

- **parts**: the cases whose entry is a part;
- **parts and assemblies**: the cases whose entry is a part or an assembly;
- **every case**: the drawings too (spec/drawing.md), whose entry is a drawing.

### Which cases count toward which level

Every case is checked at Level 1. Each case is also checked as a whole, with every key of its
`expected.json`, at the level its content needs:

- **Level 2**: a part with no feature, connector or published geometry (none of the statements
  `extrude revolve sweep loft hole fillet chamfer shell draft rib linear_pattern circular_pattern
  mirror combine connector publish boolean split delete_body move curve3d helix thread`), and every
  migration case (`mig_*`).
- **Level 3**: every other part, every assembly (placing an instance needs the geometry of its
  connectors) and every drawing (its model is built).

A part case with `sweeps` is also checked at **Level 4**. A drawing's `sweeps` are Level 3 results
(§ Request).

So a tool without a geometry kernel can reach Level 2. A diagnostic of features or references is a
Level 3 result even where it could be found without geometry: a tool may report it when it
regenerates the part.

An implementation **passes** a level for a scope when it passes every check of that level and of the
levels below it, over every case of that scope in the corpus of the format version it claims. No case
may be skipped: a key the tool does not support fails its case.

## What each check compares

**Level 1** (every case):

- `canonical`: for every source file of a case that has a canonical form (all but the cases whose
  `codes` include a syntax error, spec/canonical-form.md), the canonical text the tool writes must
  equal the file, byte for byte; for the `fmt_*` cases, it must equal the text that `canonical` in
  `expected.json` gives for the file.
- The reader's diagnostics: the codes of `codes` that start with `E0`, `W0`, `E1` or `W1`, in order,
  must equal those the tool reports, in order; where `expected.json` has `lines`, on the same lines.

**Level 2 and 3** (the case as a whole): every key of `expected.json` as `corpus/README.md` defines it,
by the rules of § Comparing. `note`, `baseline` and `implementation_defined` are not compared, nor are the
values the last one names (§ Implementation-defined values).

**Level 4** (cases with `sweeps`): the tool lists the persistent names of the part (§ Names) in the
default build and in every parameter set of `sweeps`; the lists must not be empty and must be the same
set in every one.

## Comparing

- **Diagnostics.** `codes` lists every diagnostic that is not information (`E` and `W`) in the order
  the tool reports them, `info` every information code (`I`). Where `lines` is given, the i-th entry
  is the 1-based line on which the i-th entry of `codes` starts. **After a syntax error that a
  parser recovers from** (`E1001` to `E1005`, `E1101` to `E1103`, `E1201`, `E1203` to `E1205`)
  only the first diagnostic is compared, with its line: which errors follow depends on how a parser
  recovers, which this specification does not fix.
- **Objects** have exactly the expected keys, except `points`, `entities`, `parts`, `topology`, `curves`, `threads`,
  `views`, `annotations`, `tables` and `balloons`, of which only the listed names are compared. **Lists** have the expected length and order, except a published
  line's `ends_mm`, an unordered pair.
- **Strings, booleans and `null`** are equal. **Counts** are equal: `dof`, `solids`, `faces`,
  `edges`, `vertices`, `translations`, `rotations`, `item`, `quantity`, `steps`, `entity_count` and a
  check's `step`.
- **Numbers** are compared within these tolerances (the first row that applies):

| Where | Tolerance |
| --- | --- |
| `explode`, `explode_configs` | 1e-9 mm |
| `views` (spec/drawing.md) | `eye`, `up`, `right`, `scale` and `hatch_angle_deg` 1e-9; `area_mm2` 1e-6 relative or 1e-4 mm², whichever is larger; other numbers 1e-4 mm |
| `annotations`, `tables`, `balloons` (spec/drawing.md) | values 1e-6 mm or 1e-6 deg; other numbers 1e-4 mm or 1e-4 deg |
| `dimensions` of a drawing, and in its `sweeps` | 1e-6 mm or 1e-6 deg |
| `points` (sketches) | 1e-6 mm |
| `welds` | 1e-6 relative |
| `continuity` (spec/surfaces.md § Continuity) | each measure at most its limit: `gap_mm` 1e-5 mm, `angle_deg` 1e-3 deg, `curvature_jump_per_mm` 1e-4 /mm |
| `bom` | `mass_kg` 1e-9 relative; other numbers 1e-6 |
| `material` (spec/materials.md) | 1e-9 relative |
| `fasteners`, `routes` | 1e-6 mm |
| `checks` | `volume_mm3` 1e-6 relative; distances 1e-6 mm |
| a joint coordinate (`joints`) | angles (`angle`, `angle1`, `angle2`, `rx`, `ry`, `rz`) 1e-6 deg; lengths 1e-5 mm |
| `mass_properties` | as spec/assembly.md § Mass properties, Comparing; a principal axis may point either way |
| unit vectors (`x`, `y`, `z`, `axis`, `normal`) | 1e-9 |
| volumes and areas (`*_mm3`, `*_mm2`, `volumes_mm3`, `volumes_configs`) | 1e-6 relative |
| `mass_kg` | 1e-6 relative |
| angles (`*_deg`) | 1e-6 deg |
| lengths and positions (`*_mm`) | 1e-5 mm (T2: ten times the default modeling tolerance) |
| anything else | 1e-9 |

- **Derived keys.** `fails` is whether the build of the entry fails (it can be false with errors, as
  for a failing check, `E6403`). `conflict` and `not_named` are words the message of the first error
  must contain, and must not contain. `strict_codes` are the codes of a build in strict lock mode (spec/assembly.md
  § Version lock). `lock_written` is true if the lock the tool writes must equal `bundle.lock` byte
  for byte. `absent` lists connectors that must not exist.

### Implementation-defined values

`implementation_defined` lists the values of a case that spec/kernel.md § Implementation-defined results
leaves open: a key of `expected.json` (`volume_mm3`), or a key and a member of its object
(`topology.faces`). A name holds at the top and in every entry of `sweeps` and `builds`. The runner asks for
such a value, so that a tool that cannot give one fails, but does not compare it; `expected.json`
gives it for information, from one implementation.

### Names

For Level 4 a tool lists the persistent names of the regenerated part's faces and edges as
spec/naming.md writes them: a face by its semantic ID (`boss.side(s.r.top)`), with its ordinal where
several faces carry it (`base.cap_end#2`); an edge as `edge(<face> & <face>)` with the two faces in
byte order of their names, and its ordinal where several edges join the same faces. A free edge of a sheet (format 0.2, spec/surfaces.md)
is listed by its own name, `<feature>.edge(<generator>)`. Aliases are not
listed.

## Runner protocol

Version: `pardl-conformance/1`.

An implementation provides a **command**. The runner starts it once per case, in a fresh copy of the
case's folder (without `expected.json`, the reference model, `after.pdlprt` and `refused`), with that
folder as the working directory; writes one **request** to its standard input; and reads one **reply**
from its standard output. Both are a single JSON object in UTF-8. The command exits with status 0
when it has answered, whatever the case's own result; any other status, a reply that is not JSON, or
no reply within the time limit (600 s by default) fails every check of the case. Standard error is
shown to the user and not read.

### Request

```json
{
  "protocol": "pardl-conformance/1",
  "case": "con_hole_frames",
  "bundle": "/tmp/pardl-conf-x1/con_hole_frames",
  "entry": "parts/con_hole_frames.pdlprt",
  "level": 3,
  "want": { "diagnostics": true, "canonical": ["parts/con_hole_frames.pdlprt"], "volume_mm3": true }
}
```

`bundle` is the absolute path of the case's copy; `entry` is the entry file relative to it (the
`entry` of `bundle.toml`, or the case's only part). `level` is the highest level the runner checks.
`want` names what the reply must hold:

| Want | Value in the request | Result in the reply |
| --- | --- | --- |
| `canonical` | the files to format | `{ file: text }`: the canonical text of each file |
| `diagnostics` | `true` | `[ { "code", "file", "line", "message" } ]`: every diagnostic of checking and (from Level 3) regenerating the entry in the default configuration, information included, in the order the tool reports them; `line` is the 1-based line where its span starts |
| `strict_diagnostics` | `true` | the same, in strict lock mode |
| `fails` | `true` | `true` if the build of the entry fails |
| `lock` | `true` | the text of the `bundle.lock` the tool writes for the bundle |
| `migrate` | `{ "file", "to" }` | `{ "text" }`: the migrated file; or `{ "refused": true }` |
| `names` | `true` | the persistent names of the part (§ Names) |
| `sweeps`, `builds` | `[ { "set": { param: value }, "config"?, "keys": [...] } ]` | the results for each parameter set, in order: each an object with `set` (and `config`) as asked and the listed keys (and `names`, at Level 4) |
| `sweep` | `{ "param", "from", "to", "steps", "keys" }` | `{ "param", "from", "to", "steps", "results" }`, each result with `value` and the listed keys |
| `configs` | `{ config: [keys] }` | `{ config: { key: value } }` |
| `bom`, `mass_properties`, `checks`, `fasteners`, `routes`, `volumes_configs`, `explode_configs` | `[configs]` | `{ config: value }` |
| `source_hashes` | `{ file: [configs] }` | `{ file: { config: hash } }` |
| `points`, `entities`, `parts`, `topology`, `curves`, `threads`, `views`, `annotations`, `tables`, `balloons` | `[names]` | `{ name: value }` |
| any other key of `expected.json` | `true` | its value, in the form `corpus/README.md` defines |

A parameter value in `set` is written as in source (`"6 mm"`). In a drawing's `sweeps`, `set` gives
values of the drawn model's parameters, and `config`, where an entry has it, the configuration the
drawing shows (as `config=` of its `of=`); a value in `set` takes the place of the one the
configuration gives. Each result has `codes`, the codes of the diagnostics of checking and building
the drawing at that set, in code point order, and `dimensions`, `{ name: value }`: the value of each
of the drawing's dimensions (spec/drawing.md § Annotation results). A configuration name is as in the
source; `default` names the default configuration of an assembly that declares none.

### Reply

```json
{
  "protocol": "pardl-conformance/1",
  "results": { "diagnostics": [ { "code": "W2405", "file": "parts/a.pdlprt", "line": 9 } ] },
  "unsupported": ["sweep"]
}
```

`results` holds a result for each want the tool supports; `unsupported` may list the wants it does
not (they fail, and the report says so). Numbers are JSON numbers; the runner compares them within
the tolerances above, so their formatting does not matter. Extra keys in `results` are ignored.

### The runner

```
python3 corpus/tools/run_conformance.py --tool "<command>" corpus
```

It prints each failing check and a table of passed checks per level and scope, and the highest level
passed for each scope. `--level N` checks up to level N only; `--case PATTERN` selects cases;
`--json FILE` writes the report; `--require-level N --scope parts|assemblies|all` makes the exit status 1 unless
level N is passed. `--self-test` checks the runner itself against a stand-in tool that answers from
the expected values (answers within the tolerances must pass, answers outside them must fail).

## Claims

An implementation that passes a level may say so as

> PARDL Level *N* conformant (format *M.m*, *scope*)

for example "PARDL Level 3 conformant (format 0.2, parts and assemblies)" or "(format 0.2, every
case)", when it publishes the
runner's JSON report together with the format version and the corpus commit it was run against, and
the implementation's version. A claim is made by the implementation's authors; no one certifies it.
The name's other uses are governed by `GOVERNANCE.md` § Name.

## Codes without a case

Every code of spec/diagnostics.md has a case, except two whose condition depends on the solver more
than on the source: `E4301` (a sketch that cannot be solved near its start) and `E6301` (an assembly
with no solution near the start and no conflicting set). `E5004` (the kernel fails to build a
feature) has a case where the failure follows from the source: a split plane that misses its body
(`body_err_split_miss`). The generator `corpus/tools/gen_diagnostics.py` checks this list against the
registry.
