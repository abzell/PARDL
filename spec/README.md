# PARDL specification

Normative. This directory defines the PARDL format: how a part or an assembly is
written as text, what every statement means, and what geometry it describes. It says nothing about any
particular program; any tool that reads, checks, regenerates or exports PARDL files follows it.

If a tool and this specification disagree, the specification is right. Changes to the format are made
here first, recorded as ADRs in [`../docs/adr/`](../docs/adr/), and covered by conformance cases in
[`../corpus/`](../corpus/).

| Chapter | Topic | Status |
| --- | --- | --- |
| [name.md](name.md) | Name and extensions | normative |
| [grammar.ebnf](grammar.ebnf) | Grammar | normative (format 0.2) |
| [lexical.md](lexical.md) | Lexical structure | normative |
| [canonical-form.md](canonical-form.md) | Canonical text form | normative |
| [versioning.md](versioning.md) | Versions, evolution rules, migration | normative |
| [reserved.md](reserved.md) | Reserved keywords | normative |
| [units.md](units.md) | Values and units | normative |
| [expressions.md](expressions.md) | Expressions and scopes | normative |
| [parameters.md](parameters.md) | Parameters and configurations | normative |
| [sketch.md](sketch.md) | Sketches and constraints | normative |
| [features.md](features.md) | Features, part metadata, connectors, published geometry | normative |
| [materials.md](materials.md) | Material properties and material libraries | normative (format 0.2) |
| [bodies.md](bodies.md) | Multi-body parts: named bodies, `boolean`, `split`, `delete_body`, `move` | normative (format 0.2) |
| [end-conditions.md](end-conditions.md) | Extrude end conditions: `to=` any face, `to_next`, `to_body=`, `offset=`, `reverse` | normative (format 0.2) |
| [vertices.md](vertices.md) | Vertex references `vertex(a & b & c)`, `vertex(<edge>, start\|end)` and `query(vertices, ...)` | normative (format 0.2) |
| [curves.md](curves.md) | 3D curves (polylines with bends, splines) and helices; sweeps along them | normative (format 0.2) |
| [holes.md](holes.md) | Hole extras: drill point, thread depth, clearance fits, counterbores and countersinks for screws; the hole tables (`tables/holes.toml`) | draft (format 0.2) |
| [patterns.md](patterns.md) | Patterns at a list of points and along a curve, by arc length, keeping their attitude or turning with the curve | normative (format 0.2) |
| [fillets.md](fillets.md) | Fillet extras: the start of a variable radius, a radius list, blends between faces and full rounds | normative (format 0.2) |
| [projection.md](projection.md) | Projected geometry in sketches: model edges and the silhouettes of curved faces, fixed, constrained against and used in profiles | normative (format 0.2) |
| [spline-constraints.md](spline-constraints.md) | Splines as curves in sketch constraints: on a spline, tangent at a shared end and along it, curvature (G2) at a join, end tangents | normative (format 0.2) |
| [ribs.md](ribs.md) | Ribs along arcs and splines, webs thickened in the sketch plane, draft on a rib's sides | normative (format 0.2) |
| [grooves.md](grooves.md) | Grooves on cylindrical and planar faces (seal and ring grooves, undercuts, face grooves) and keyways on shafts and in bores, by their dimensions | normative (format 0.2) |
| [threads.md](threads.md) | Threads on cylindrical and conical faces, parallel and tapered, cosmetic or modeled; the table of thread designations (`tables/threads.toml`) | draft (format 0.2) |
| [pmi.md](pmi.md) | Product and manufacturing information: the `pmi` block, its attachment to the part's faces, features of size and connectors, notes, sizes and angles with their tolerances (ISO 286 classes, ISO 2768-1 general tolerances; the table `tables/tolerances.toml`), fits in assemblies, datum features, datum targets and datum reference frames, feature control frames, surface texture, treatments, flagged notes, threads and welds as PMI | normative (format 0.2); tolerance classes, general tolerances and fits draft |
| [sheet-metal.md](sheet-metal.md) | Sheet metal: the sheet and its bend allowance (K factor, bend tables), base and contour flanges, edge and miter flanges, bend reliefs, hems, sketched bends, jogs, corners, holes and cuts, forming tools and the flat pattern | normative (format 0.2) |
| [weldments.md](weldments.md) | Weldments: structural members swept from a profile library along lines, arcs and 3D curves, miters, butts, trims and copes, gussets, end caps, welds between bodies and the cut list in the BOM | normative (format 0.2) |
| [surfaces.md](surfaces.md) | Surfaces: sheet bodies, offset, ruled, boundary (Coons) and fill surfaces, trims by text-stable keep rules, extensions, knitting into solids, thickening, split lines, G2 blends, conic and curvature-continuous fillets, continuity measured as numbers | normative (format 0.2) |
| [naming.md](naming.md) | Persistent naming | normative |
| [kernel.md](kernel.md) | Geometric semantics, conformance tiers | normative |
| [bundle.md](bundle.md) | Bundle layout, archive, source hash | normative |
| [io.md](io.md) | STEP import | normative |
| [diagnostics.md](diagnostics.md) | Validity and standard diagnostic codes | normative |
| [conformance.md](conformance.md) | Conformance levels, comparing, the runner protocol | normative |
| [library.md](library.md) | Libraries and the standard library | normative (Phase 2) |
| [assembly.md](assembly.md) | Assemblies, mates, BOM | draft (Phase 2); files, instances, references and placement normative |
| [drawing.md](drawing.md) | Drawings: drawing files, sheets, templates, title blocks and revision tables | normative (format 0.2) |

Examples live in [`examples/`](examples/); they are valid and in canonical form.

## Conformance

A tool conforms at one of four levels (reader, evaluator, geometry, naming) for parts, for parts and
assemblies, or for every case (drawings included), when it passes every check of that level and below over the conformance corpus, run by the
open runner through the runner protocol; results are compared at determinism tier T2
([kernel.md](kernel.md)). See [conformance.md](conformance.md).
