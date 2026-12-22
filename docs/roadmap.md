# Roadmap

The format grows in phases (requirements section 13). Each phase extends the specification, then the
conformance corpus. Phases may overlap; a phase is complete when its gate holds. Open work is tracked as
GitHub issues in this repository, one epic per phase. Items that need the maintainer are in #90.

| Phase | Scope | Status | Epic |
| --- | --- | --- | --- |
| 1 — Parts | Parameters, sketches, features, naming, metadata, STEP import | specified; open items below | #4, #68 |
| 2 — Assemblies and BOM | `spec/assembly.md` | draft; connectors and `publish` (#28), assembly files and placement (#29) normative | #5 |
| 3 — PMI, GD&T, MBD | `spec/pmi.md` | normative (format 0.2), except tolerance classes, general tolerances and fits (draft until #141); the gate (#61) holds | #6 |
| 4 — 2D drawings | `spec/drawing.md` | normative: drawing files, sheets, templates, title blocks (#77), views (#78), derived views (#79), dimensions and annotations (#80), tables and balloons (#81); the gate's hydraulic drawings (#84) | #69 |
| 5 — Surfacing, sheet metal, weldments | `spec/sheet-metal.md`, `spec/weldments.md`, `spec/surfaces.md` | normative: sheet-metal model, features and flat patterns (#62 to #64), weldments (#65), surfacing (#66) and G2 blends (#67) | #7 |
| Governance and evaluations | conformance levels, governance, direct editing | planned | #70 |

## Next: exact geometry rules (#115)

The next body of work closes the places where a file's shape or its face names still depend on the
implementation. A rule fixed here must keep every valid file's meaning (spec/versioning.md), so each
decision takes, where implementations agree today, what they agree on. In this order:

| Step | Issue | Work | Conformance |
| --- | --- | --- | --- |
| 1 | #8, #109 | Compare the written rules (spec/features.md § Guided loft, § Fillet geometry; spec/fillets.md) with each issue's acceptance, then close them | #109: a variable fillet on a curved edge, where arc length and curve parameter differ; the existing cases have straight edges only |
| 2 | #142 | spec/naming.md: one rule for every nesting of patterns and mirrors, outermost level first. Proposed: instance 1 and the original of a mirror add nothing, so names that are unambiguous today stay (`grid.i2.wall`, `grid.i2.i2.wall`, `my.wall`); the copy of a mirrored copy adds `m2`, as connectors do (`my.m2.wall`) | `nam_*`: pattern of a pattern, mirror of a mirror, mirror of a pattern, pattern of a mirror; every copy's wall named |
| 3 | #112 | spec/kernel.md and spec/features.md: how offset and drafted faces join. Proposed: neighbouring faces are extended until they intersect (sharp edges), no face is added, and faces that do not meet are an error with a code | an `outward` shell, an inward shell with a concave edge, a shell of a drafted block, a draft of two faces that meet; closed-form values |
| 4 | #111 | spec/features.md: the profile's orientation in a sweep with `guide=`. The frame without a guide is defined (spec/curves.md). Decide which point of the guide belongs to a point of the path, what turns the profile, and the errors for a guide that is too short or meets the path | guided sweeps along a line and an arc, and each error; no case uses `guide=` today |
| 5 | #113 | spec/kernel.md § Implementation-defined results: each result that stays open (smooth lofts #108, fillet corner patches #110), what is guaranteed for it and what is not; a mark in `expected.json` so that a runner skips such values; an information diagnostic for files that use one | a smooth loft of three sections and a block with every edge rounded, tested for the guaranteed properties only |
| 6 | #114 | Expected values computed from the definitions in place of the reference model's: 97 cases list `area_mm2`, `center_of_mass_mm` or more under `baseline` | `baseline` is empty, or names only values that step 5 lists |
| 7 | #147, #15, #17, #18, #54, #76 | Correct the case count, and compare these older issues with the chapters written since; close what is done and say in the issue what is left of the rest | |

**Gate:** every operation in spec/kernel.md is fully defined or listed as implementation-defined with its
guarantees, and no expected value of the corpus rests on one kernel. #108 and #110 stay open for a full
definition of those two surfaces; the list of step 5 covers them until then. #115 closes with them.

Decisions to record as ADRs: nested names (step 2), joins (step 3), guided sweeps (step 4) and
implementation-defined results (step 5).

## Phase 1 (parts)

| Issue | Construct |
| --- | --- |
| #8 | Guided loft rules (specified; to be checked and closed) |
| #9 | Part metadata (specified; conformance cases left) |
| #13 | Format 0.2 and migration rules (specified; conformance cases left) |
| #10 | Material properties and library |
| #11, #12 | Multi-body parts; move/copy body |
| #14, #15 | 3D curves; helix and modeled threads |
| #16 | Extrude up to any face, offset, up to next |
| #17 | Hole point angle, clearance fits, hole tables |
| #18 | External cosmetic threads |
| #145 | Threads by profile and dimensions |
| #19, #20 | Grooves; keyways |
| #21 | Point and curve patterns |
| #22 | Variable-fillet direction, face fillet, full round |
| #23 | Vertex references |
| #24 | Ribs along arcs |
| #72, #73 | Sketch `project`; spline constraints |
| #76 | Consistency sweep |

## Phase 2 (assemblies)

#27 spec review → #28 connectors → #29 files, references, placement → #30 lock file → #33 classic mates
→ #34 joints → #35 drives and poses → #36 couplings → #37 surface mates → #38 sub-assemblies → #39
configurations → #40 patterns and mirroring → #41 skeleton → #42 BOM → #43 mass properties → #45 exploded
views → #46 standard-part library → #47 fastener stacks → #48 assembly features → #49 routes → #50 welds
→ #51 checks → #54 assembly conformance cases → **#55 excavator reference model (gate)**.

## Phase 3 (PMI)

#56 chapter and core model → #57 size tolerances and fits → #58 datums → #59 feature control frames →
#60 finish and notes → **#61 PMI conformance corpus (gate)**.

## Phase 4 (drawings)

#77 drawing files and sheets → #78 views → #79 derived views → #80 dimensions and annotations → #81 BOM
tables and balloons → **#84 conformance drawings (gate)**.

## Phase 5 (surfacing, sheet metal, weldments)

#62 sheet-metal model → #63 sheet-metal features → **#64 flat patterns (gate)** · #65 weldments · **#66
surfacing (gate)** → #67 G2 blends.

## Governance

#85 conformance levels, runner, governance, spec releases · #88 direct-editing evaluation.
