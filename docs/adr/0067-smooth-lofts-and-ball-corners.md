# 0067. The surface of a smooth loft and the corner of three equal rounds

- Status: accepted
- Date: 2026-12-23

## Context

ADR 0066 listed the sides of a smooth loft and the patch at a corner of rounded edges as implementation-defined. Both are
common: a smooth loft is open over its whole side, so its volume differs from tool to tool, and a
block with every edge rounded is among the first parts anyone draws (#108, #110).

## Options

For the sides of a smooth loft, which pass through corresponding points of the sections:

1. **A cubic spline through each row of points, with the parameters of its own chords.** Rows of different
   lengths have different parameters, and the surface is not one that a B-spline can hold.
2. **The same with one set of parameters for all rows**, from the distances of the sections' centroids.
3. **An approximation** with a tolerance or a smoothing weight. It would not pass through the sections exactly,
   and its result would be that of an algorithm.

For the ends of these splines: natural, as for `curve3d spline`, or a tangent such as the normal of the section.

For corners: define every one of them; only those where a ball fits; or none.

## Decision

- **Option 2 with natural ends.** Every side is then a linear combination of the sections' curves: exact, one
  B-spline surface, and the same in every tool. Two sections give straight lines, which is the rule
  for them already, and sections whose sizes and distances are in proportion give the ruled loft.
- **The parameters come from the centroids** and not from a mean over the points: a section's centroid is already what
  the direction of a loft is told from, and it is independent of how the sketch is drawn.
- **A corner of three equal rounds between planes is a ball**, at any angles and for convex and concave corners
  alike. The ball that rolls along one edge arrives in the position from which it rolls along the others, so
  nothing is chosen. It needs one constant radius: with others there is no such common position.
- **The other corners stay open**: different radii, chamfers, curved faces, convex with concave, more than three edges. There
  the shape is a matter of choice, and differences are small and near the corner.
- **A loft whose sides cross is `E5004`.** A spline can overshoot, and what is left is no solid.

## Consequences

- The row of smooth lofts leaves the list of spec/kernel.md, and the row of corner patches is narrower. A tool reports no
  `I5011` for what is now defined.
- `lft_smooth*` and `fil_corners`, `fil_corner_*` have expected values computed from the definitions, in place of
  `imp_loft_smooth` and `imp_corners_fillet`.
- A tool that took smooth lofts from its kernel has to build the surface of the definition; the volume
  of such a loft can change by some percent (3% for `lft_smooth`).
