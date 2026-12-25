# PARDL

**PARDL, the Parametric Assembly & Representation Design Language: an open, human- and
LLM-readable text format for parametric CAD.** A PARDL file carries the full design intent of a
mechanical part: parameters with units, sketches with constraints, the feature tree,
stable references to faces and edges, configurations and part metadata. Assemblies, PMI, drawings,
surfacing and sheet metal follow in later phases.

```
pardl 0.2

part rod_clevis "Rod clevis, 20 mm pin" {
  material "AISI 1045" density=7.85 g/cm^3
  meta number="TC-HYD-001" revision="A"

  param pin_dia = 20 mm range(10 mm, 36 mm)
  sketch side on plane.XY {
    rect outline corner=(0 mm, -29 mm) w=70 mm h=58 mm
  }
  extrude body from side.outline distance=40 mm symmetric
  hole pin_bore on=body.side(side.outline.top) at=(-50 mm, 0 mm) d=pin_dia end=through_all
  config heavy { pin_dia = 25 mm }
  config default standard { }
}
```

This repository is the **format**: what a valid file is and what geometry it describes. It contains no
program. Any tool, open or proprietary, may read, check, regenerate, edit, view or export PARDL files
by following it.

| Path | Content |
| --- | --- |
| [`spec/`](spec/README.md) | The normative specification: grammar, statements, units, naming, geometric semantics, diagnostics |
| [`spec/examples/`](spec/examples/) | Example parts |
| [`corpus/`](corpus/README.md) | The conformance corpus: 1139 cases with expected results (computed independently of any CAD kernel; parts also checked against build123d models) and 4 migration cases, and the open runner that checks a tool against them ([`spec/conformance.md`](spec/conformance.md)) |
| [`docs/PARDL-Requirements.md`](docs/PARDL-Requirements.md) | What the format must achieve |
| [`docs/roadmap.md`](docs/roadmap.md) | Phases and open work |
| [`docs/adr/`](docs/adr/) | Decisions about the format |
| [`GOVERNANCE.md`](GOVERNANCE.md) | Who decides, how the format changes and is released, extensions, use of the name |

Status: format 0.2. Parts (Phase 1), including their connectors and published geometry, materials,
several bodies, extrude end conditions, vertex references, 3D curves and helices, grooves and keyways, point and curve
patterns, fillet extras, ribs and webs, projected geometry and spline constraints, are specified; hole extras and threads
are drafts. Of assemblies (Phase 2), files and placement, mates, joints, couplings, surface mates,
sub-assemblies, configurations, patterns and mirrors, skeletons, BOMs and mass properties are
normative; the rest of `spec/assembly.md` is a draft. PMI (Phase 3: tolerances, datums, feature control
frames, finish, treatments and notes) is normative; its tolerance classes, general tolerances and fits are drafts. Drawings
(Phase 4: sheets, templates, views, sections, dimensions, annotations, parts lists and balloons) are
normative. Sheet metal, weldments and surfacing (Phase 5) are normative. Later phases are drafts or
planned.

Licensed under Apache-2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)). Contributions: see
[`CONTRIBUTING.md`](CONTRIBUTING.md) and [`DEVELOPMENT.md`](DEVELOPMENT.md); governance and the use of
the name: [`GOVERNANCE.md`](GOVERNANCE.md).
