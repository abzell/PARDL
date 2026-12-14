# 0051. Datum features, datum targets and datum reference frames

- Status: accepted
- Date: 2026-12-12

## Context

Geometric tolerances refer to datums: a plane, an axis or a centre plane taken from a datum feature or
from datum targets, ordered as primary, secondary and tertiary in a datum reference frame (ASME
Y14.5-2018, ISO 5459:2011). PMI needs labels, the datum each kind of feature gives, targets on
faces, and a frame that two tools derive alike from the same datums (#58).

## Options

1. **Labels:** (a) the item's name, an identifier of one or two lowercase letters, reported in
   capitals; (b) a string argument (`label="A"`); (c) identifiers in capitals.
2. **Letters:** (a) A to Z without I, O and Q under both standards; (b) per standard.
3. **Datum features:** (a) the datum follows from what the target resolves to: a plane, an axis, a
   centre plane or a pattern of holes; (b) a `type=` argument.
4. **Datum targets:** (a) points, lines, circles and rectangles on one planar face, in the face's
   hole frame, establishing the plane of their faces; (b) targets on any surface, establishing the
   datum by fitting.
5. **The frame:** (a) derived by fixed rules (z from the primary, x from the first datum that can set
   it, the origin as the least-norm point on the datums in order of precedence) and reported;
   (b) left to the inspection software.

## Decision

- 1(a): identifiers are lowercase in PARDL (`E1006`), and the name of an item is already unique in
  the block, so the label needs no second name; reporting it in capitals matches every drawing. A
  string (b) would allow labels that are not letters; capitals (c) would break the identifier rule.
- 2(a): ASME excludes I, O and Q, which read as digits; using the same rule under ISO keeps a part's
  labels valid if its standard changes. Double letters follow Z as on drawings.
- 3(a): the geometry already tells a plane from a cylinder and a width (§ Sizes measures the same
  forms), so a type argument (b) could only repeat it or contradict it. A pattern of holes is a datum
  feature in both standards; its clocking from the first feature that does not lie on its axis makes
  its frame unique.
- 4(a): targets are used on castings and forgings, whose datum is a plane touched at a few points; the
  hole frame of the face gives the positions without a sketch. Fitting a datum to targets on curved
  surfaces (b) needs rules this version does not have; such datums are written as datum features.
  Targets of one label must lie on one plane, which is the datum.
- 5(a): a frame that every tool derives the same way can be compared in the corpus and exported as
  is. The rules follow the 3-2-1 principle of both standards: the primary fixes the most, each later
  datum only what is left; a datum that fixes nothing is an error, since a drawing that lists it means
  something else.

## Consequences

- `spec/pmi.md` § Datums, § Datum targets, § Datum reference frames; the PMI result gains `datums`;
  the codes `E7011` to `E7014`.
- The cases `pmi_datums` and one per new code from `corpus/tools/gen_pmi_datums.py`, which checks every
  datum's geometry and every target's position against the build123d model and every frame by hand.
