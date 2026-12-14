# 0052. Feature control frames

- Status: accepted
- Date: 2026-12-12

## Context

Geometric tolerances are the core of PMI: a characteristic, a tolerance, the feature it applies to,
modifiers and datum references, as one feature control frame (ASME Y14.5-2018, ISO 1101:2017). Two
tools must accept and reject the same frames and report them alike, so that an export can carry them
as semantic PMI (#59, #61).

## Options

1. **Syntax:** (a) one `gdt` item per frame, the characteristic an argument whose value is the
   tolerance (`position=0.2 mm`), modifiers as flags; (b) a frame string as on a drawing.
2. **Validity:** (a) a fixed table of characteristic against toleranced feature, and rules for datums
   and modifiers, each with a code; (b) only the syntax, validity left to tools.
3. **The toleranced feature:** (a) derived from the targets, as for sizes and datums; (b) a
   `feature=` argument.
4. **Orientation in the model:** (a) the model must agree with the characteristic (parallel,
   perpendicular, at an angle); (b) not checked.
5. **Composite and multiple single-segment frames:** (a) `composite=` lists lower segments;
   multiple single-segment frames are separate items; (b) one syntax for both.
6. **Between and all around:** (a) the extent of a profile is its target list; (b) modifiers that name
   the extent on a drawing view.

## Decision

- 1(a): an argument per value keeps every part checkable and machine-written; the characteristic as
  the argument name makes "one characteristic per frame" a rule of the arguments.
- 2(a): a frame that the standards forbid (flatness with datums, position of a plane, Ⓜ on a plane)
  is a mistake in the model; catching it in every tool alike is the point of the format. The table is
  the common ground of the two standards; the differences are explicit rules (`E7018`).
- 3(a): the geometry already tells a plane from a cylinder or a width; what a characteristic controls
  (`applies_to`: the surface, the axis, the centre plane) follows from the pair, as on a drawing where
  the frame's placement says it.
- 4(a): a perpendicularity tolerance on a face that the model makes parallel to its datum cannot be
  meant; checking costs one angle. The angle is also the basic angle that angularity needs.
- 5(a): a composite frame couples its segments (the lower one controls spacing and orientation only),
  so its segments belong to one item; two single-segment frames are independent requirements, exactly
  two items.
- 6(a): a profile between two points or all around a view describes a set of faces in a drawing's
  words; the model names the faces directly, which is exact and survives regeneration.

## Consequences

- `spec/pmi.md` § Feature control frames; the codes `E7015` to `E7020`; `gdt` is an item kind of the
  block (it stays a reserved word as a part statement).
- The cases `pmi_gdt_plate` (ASME), `pmi_gdt_shaft` and `pmi_gdt_symmetry` (ISO) and one case per rule
  from `corpus/tools/gen_pmi_gdt.py`, which measures every orientation and datum on the build123d
  models.
