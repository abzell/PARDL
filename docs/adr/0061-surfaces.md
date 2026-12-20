# 0061. Surfaces: sheet bodies, defined constructions, T1 and T2

- Status: proposed
- Date: 2026-12-20

## Context

#66 asks for surfacing: offset, ruled, boundary and fill surfaces, trimming, extending, knitting,
thickening and split lines, with continuity per boundary, and a corpus gated at T2. Freeform surfaces
are where modelers differ most: two kernels asked for "a patch through these four curves" or "a fill
of this loop" build different surfaces, each acceptable to its user and each far outside the T2
tolerances of the other (spec/kernel.md). A format whose meaning is "whatever the kernel's filler
returns" cannot be checked between tools, and a file would change shape when it moves.

## Options

1. **Meaning of a construction:** (a) a formula: every construction is a map from its inputs to a
   point set, written in the chapter, and a tool may approximate it within the T2 limits; (b) a
   description ("a smooth surface through the curves") left to the kernel; (c) a variational
   definition (least energy, minimal area) solved numerically.
2. **Agreement:** (a) T2 between tools, measured by volume, area, centre of mass, box and Hausdorff
   distance, with continuity measured in numbers at fixed points; T1 within one tool; (b) T1
   everywhere; (c) agreement of the control nets.
3. **What a surface is:** (a) a sheet body, named and ended like a solid body; (b) a new kind of entity
   beside bodies; (c) faces kept inside a solid body.
4. **Choosing what to keep after a trim:** (a) rules of the text (a side of the cutter in a
   direction, the side of a point, the piece nearest a point); (b) a pick of a piece by index.
5. **Continuity in `boundary` and `fill`:** (a) the bilinear Coons patch for G0, the cubically blended
   Coons patch with Gregory's twists where a side is G1, G2 left to `blend`; (b) G2 in every
   construction; (c) degree raising to meet any continuity.

## Decision

1(a), 2(a), 3(a), 4(a) and 5(a).

- 1(a). A formula is the only meaning two tools can both compute without each other: the Coons patch,
  the ruled surface, the offset and the thickened sweep are classical, closed, and cheap to sample.
  A tool that cannot represent one exactly fits it, and the chapter states how close it must stay.
  Descriptions (b) make every kernel conformant and none comparable; variational definitions (c) need
  a solver whose discretization would itself have to be specified.
- 2(a). Surfaces built by fitting are not bit-identical across tools and need not be; the T2 measures
  (volume and area to 1e-6 relative, positions and Hausdorff distance to ten times the modeling
  tolerance) are what a user can see. Within one tool T1 stays required: the same text, version and
  platform give the same exact result, so the sampling and fitting a tool uses must be deterministic
  (fixed grids, fixed iteration orders, no dependence on thread scheduling). Continuity is stated as
  numbers (gap, normal angle, jump of normal curvature at 101 points) so that a tool's approximation
  is checked as the exact construction would be.
- 3(a). Bodies already have names, order, ending and references (spec/bodies.md, ADR 0037); a sheet is
  a body without volume. Trims, extensions and knits end their inputs as booleans end their tools, so
  references to a superseded surface fail loudly.
- 4(a). A pick by index depends on how a kernel splits faces. A side, a point's side and a nearest
  piece follow from the geometry and survive parameter changes; ties are errors.
- 5(a). G1 by Hermite data across the side, with Gregory's rational twists so that adjacent
  derivative data need not agree at corners, is the classical answer and needs no choice beyond the
  magnitude of the cross derivative, which the chapter fixes (the distance to the opposite side, scaled
  by `tangent_magnitude`). Curvature continuity across all four sides of a patch needs corner
  compatibility conditions that users cannot see; across two sides it is the quintic Hermite blend of
  ADR 0062.

## Consequences

The format gains spec/surfaces.md, sheet bodies in spec/bodies.md, `with=<sheet>` on `split`, `to=` a
sheet, the statements `surface` (`offset`, `ruled`, `boundary`, `fill`), `trim` with `surface=`,
`extend`, `knit`, `thicken` and `split_line`, the codes `E8201` to `E8209`, and names for every face
and free edge they make. `surface`, `boundary` and `fill` leave the reserved words. The `srf_*` cases
of `corpus/tools/gen_surfaces.py` evaluate each construction from its formula and integrate areas and
volumes by quadrature; their reference models fit the same formulas. A tool's surfacing module is not
what the format describes, so a file that needs a construction outside the chapter (a loft through
guide curves on surfaces, a variable offset) needs a new construction defined the same way.
