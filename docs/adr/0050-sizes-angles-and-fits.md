# 0050. Sizes, angles, tolerance classes and fits

- Status: accepted for sizes and angles; proposed for tolerance classes, general tolerances and fits until
  the table is checked (#141)
- Date: 2026-12-12

## Context

The first kinds of PMI after notes are size tolerances: a diameter or a width with its limits, an
angle between two faces, tolerance classes from ISO 286, general tolerances, and the fit between a
hole and a shaft (#57). Each needs a measure that two tools compute alike from the model, a way to
write its tolerance, and a result to compare. The block, the targets and the names are settled
(ADR 0049).

## Options

1. **What a size measures:** (a) one feature of size given by its targets: a hole, faces on one
   cylinder, or faces on two opposed parallel planes; (b) a distance between any two references, as a
   dimension on a drawing.
2. **The nominal size:** (a) the model's size, with `nominal=` for a model drawn at another size;
   (b) always written.
3. **Writing the tolerance:** (a) one of `pm=`, `dev=`, `limits=`, `class=`, or none for the general
   tolerance; (b) a single string as on a drawing (`"20 H7"`, `"±0.1"`).
4. **Tolerance classes:** (a) ISO 286 as a versioned table of the format, with the rules that derive
   the classes from it; (b) a list of every class's deviations; (c) left to tools.
5. **Inch fits (ANSI B4.1):** (a) written as limits or deviations in inch units; (b) classes such as
   `RC4` from the B4.1 tables.
6. **General tolerances:** (a) an ISO 2768-1 class on the block, applied to sizes without a
   tolerance; (b) a tolerance required on every size.
7. **Envelope:** (a) the standard's default (ASME Rule #1, ISO 8015 independency), changed by one flag
   per size; (b) always written.
8. **Fits:** (a) an assembly statement that pairs two size items; (b) a fit written on one part
   (`class="H7/g6"`).

## Decision

- 1(a): a feature of size has one size whatever the drawing shows, so the measure is defined by the
  geometry and two tools agree; dimensions between arbitrary references belong to drawings and to
  geometric tolerances (location), not to size. A hole keeps its count, as for notes.
- 2(a): models are drawn at the nominal size in most cases, so the nominal costs nothing; `nominal=`
  covers a model drawn at the middle of the tolerance, and the check that the model lies within the
  limits catches a wrong nominal. Written always (b) would repeat the model.
- 3(a): named arguments are checked one by one (`E7001` names the rule) and take expressions, so a
  tolerance can follow a parameter (`limits=(l - 0.1 mm, l + 0.1 mm)`); a drawing string (b) would be a
  second language inside a string.
- 4(a): the classes follow from the grades and the fundamental deviations with a few rules (ISO 286-1),
  so the table holds about 500 values and the rules give every class of the letters it covers; (b) would hold
  thousands of values that the rules already determine, and (c) would let two tools disagree on
  `H7`. The table covers nominal sizes up to 500 mm and the letters of common fits (c to s); other
  letters and sizes are `E7008`, and are added by a new version of the table.
- 5(a): an inch size given by its limits is exact and needs no table; the B4.1 class tables are not
  part of version 1 of the table, and adding them is a new version of it (#140).
- 6(a): one class on the block is how drawings state general tolerances; a size without a tolerance
  then has defined limits. Angles do not take the general angular tolerance, whose value depends on the
  length of the shorter leg, which the faces do not define without more rules: an angle item states
  its tolerance.
- 7(a): the default follows the standard the block names (ADR 0049); the flag that would restate the
  default is an error, so the text shows only departures from it.
- 8(a): a fit is between two parts, and only an assembly knows which hole a shaft sits in; the parts
  keep their own limits, which the fit combines. `H7/g6` on one part (b) would say nothing about the
  part it mates with.

## Consequences

- `spec/pmi.md` § Sizes, § Tolerance classes, § General tolerances, § Angles and § Fits; the codes
  `E7006` to `E7010`; `fit` as a soft keyword of assemblies; the table `spec/tables/tolerances.toml`,
  version 1.
- The cases `pmi_sizes`, `pmi_classes`, `asm_fit` and one case per new code; the generator checks the
  table against values published for the preferred fits and against the formulas of ISO 286-1.
- The values of the table's version 1 are checked against the standard texts before the chapter is
  promoted (#141).
