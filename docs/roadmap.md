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

## Next

No large body of work is planned in the format. What is open:

- #157, a redundant constraint reported for a tangent at a point on a curve, and #110, the fillet corners that are still implementation-defined.
- What needs the text of a standard, and so a person: #131 (hole tables), #138 (thread table) and #141 (tolerance table). #140 (inch fits) follows #141.
- #92, realistic parts beyond machined metal. Constructs that such parts lack become issues of their own.
- #27, the review of `spec/assembly.md`, and #88, the evaluation of direct editing.

## Exact geometry rules (#115; done except for #110)

This work closed the places where a file's shape or its face names still depended on the
implementation. A rule fixed here must keep every valid file's meaning (spec/versioning.md), so each
decision takes, where implementations agree today, what they agree on. In this order:

| Step | Issue | Work | Conformance |
| --- | --- | --- | --- |
| 1 (done) | #8, #109 | The written rules (spec/features.md § Guided loft, § Fillet geometry; spec/fillets.md) meet each issue's acceptance | `fil_variable_curved`: a variable fillet on a curved edge, where arc length and curve parameter differ |
| 2 (done) | #142 | spec/naming.md § Nested patterns and mirrors, ADR 0063: one label per level, outermost first; a mirror's own label and the originals at the end are left out (`grid.i2.wall`, `my.m2.wall`), an original between two copies is written (`c.i2.i1.i3.wall`) | `nam_nested_*`: patterns and mirrors three levels deep and mixed, every copy's wall named; `asm_feature_nested` |
| 3 (done) | #112 | spec/features.md § Shell geometry, § Draft geometry, ADR 0064: neighbouring faces are extended until they intersect (sharp edges), no face is added, and faces that do not meet are `E5010` with the limit; the angle of a draft is measured from the pull direction, and smooth neighbours lean along | `shl_*`, `drf_*`, `ext_draft_*`: expected values from the moved planes themselves, every wall published |
| 4 (done) | #111 | spec/features.md § Sweep geometry, ADR 0065: the point of the guide that belongs to a point of the path is where the guide crosses the profile's plane; the guide turns the profile and does not scale it; errors for a guide that gives no direction, for corners and for a solid that would cut through itself | `swp_*`: guided sweeps along a line, an arc and a circle, chains, and each error |
| 5 (done) | #113 | spec/kernel.md § Implementation-defined results, ADR 0066: corner patches (#110), rounds without room and the extension of free-form faces, with what is guaranteed for each; `implementation_defined` in `expected.json`; the information `I5011`. Defined around them: the points of loft sections that belong together, chains and mitres of rounds | `imp_*` for the guaranteed properties; `lft_*`, `fil_chain*` and `fil_miter*` for what is defined |
| 6 (done) | #114 | Expected values computed from the definitions in place of the reference model's (`corpus/tools/solids.py`, `defined.py`, `profiles3d.py`): none differed by more than 4e-7 | `baseline` names only values that step 5 lists as open (five `imp_*` cases) |
| 7 (done) | #15, #17, #18, #54, #76 | These older issues compared with the chapters written since. #15, #17, #18 and #76 were done; #54 still lacked independent models of the assembly cases, which `corpus/tools/asm_models.py` now has. What needs the text of a standard has issues of its own (#131 for the hole tables, #138 for the thread table), and `spec/holes.md` and `spec/threads.md` stay drafts until those are closed | `tools/check_counts.py` (#147); every construct of #15, #17 and #18 has cases (`hlx_*`, `hole_*`, `thr_*`); 17 assembly cases are checked against build123d (corpus/README.md § Assemblies) |

**Gate:** every operation in spec/kernel.md is fully defined or listed as implementation-defined with its
guarantees, and no expected value of the corpus rests on one kernel. #108 (smooth lofts) and
the simple case of #110 (three equal rounds at a corner of plane faces) are defined since (ADR 0067, `lft_smooth*`,
`fil_corner*`); the other corners of #110 are on the list of step 5.

## Phase 1 (parts)

| Issue | Construct |
| --- | --- |
| #8 | Guided loft rules |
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
