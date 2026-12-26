# 0069. A smooth curve between two faces is one edge

- Status: accepted
- Date: 2026-12-26

## Context

Pieces of one line or one circle between the same two faces are one edge (spec/naming.md § Edges). Pieces of any other
curve were not: the curve in which a bore meets the side of a round bar counted as two or four edges, by where a
kernel puts the seams of its cylinders. Only an ordinal told the pieces apart, the ordinal differed between kernels, and their
common ends counted as vertices (#160).

A corner of one piece of a split face had no reference but an ordinal either: a query for vertices took faces by name only,
and the pieces of a split face share one.

## Options

1. **Leave it to the curve's type**: join pieces of one ellipse, one spline. Kernels disagree on the type and
   fit splines piece by piece, so the same curve would still be cut in some.
2. **Join what goes on without a corner**, between the same two faces, where no other edge ends. This asks only for the shape.
3. **Join everything between the same two faces**, corners included. A square pocket in a cylinder's side would lose its corners.

For the position of such an edge, which gives its ordinal: the point halfway along needs a start, which a closed curve
has not; the centroid of the curve does not depend on a start or on the pieces.

## Decision

Option 2 with the centroid, from format 0.2; lines and circles keep their rule and their positions. The directions agree within
0.01 rad, as where a fillet follows edges that meet without a corner (spec/features.md § Fillet geometry). Files with a `pardl 0.1`
header keep their meaning. Topology counts in the corpus follow the rule for every file, as they describe the shape
and not the names.

`adjacent_to` of every query takes a query, and a filter may be given more than once.

## Consequences

- An edge has the same name in every kernel, and a closed one has no ends, whatever its curve.
- An ordinal on such an edge can denote another edge after a migration from 0.1; a migration names the references to check
  (spec/versioning.md § What 0.2 names otherwise).
- Where two smooth curves of the same two faces cross or touch, they stay cut: another edge ends there.
