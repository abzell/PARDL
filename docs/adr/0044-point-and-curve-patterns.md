# 0044. Point and curve patterns

- Status: proposed
- Date: 2026-12-11

## Context

Format 0.1 repeats a feature along a line, about an axis and in a plane. Parts also repeat features at
irregular positions (bosses and vents placed by a layout) and along curves (teeth round a rim, clips
along a hose, bolts round a flange that is not circular) (#21). Implementations must agree on where
every instance is, to the conformance tolerance, and on how it is turned.

## Options

1. **Positions at points:** (a) a list of 2D points on a plane, or the `point` entities of a sketch,
   with instance k moved by `P_k − P_1`; (b) absolute positions, the original moved to `P_1` first;
   (c) 3D points.
2. **Positions along a curve:** (a) by arc length, equal or at a spacing from a start; (b) by the
   curve's parameter; (c) at the curve's vertices.
3. **Attitude along a curve:** (a) `orient=fixed` (translation) or `orient=tangent` (the frame of a
   sweep along the same path); (b) always tangent; (c) the Frenet frame.
4. **Several axes:** (a) a pattern of a pattern, as now; (b) a list of axes in one statement.

## Decision

- 1(a). The original stays where its own sketch put it, as for every other pattern, so the first
  point only sets where offsets are measured from and a pattern never moves its seed. Sketch points
  give a layout that constraints and parameters can drive; points of a plane suffice for a list.
- 2(a). Arc length is what a drawing dimensions and what is independent of how a curve is
  parametrized, so two implementations agree; equal spacing includes both ends of an open path and
  goes evenly round a closed one.
- 3(a). Both are needed (clips keep their attitude to a hose; studs on a curved rim keep theirs to
  the world), and the sweep frame is already defined exactly (rotation-minimizing, helical along a
  helix); the Frenet frame flips at inflections and is undefined on straight legs.
- 4(a). A pattern of a pattern repeats every instance of the first, which composes any number of axes
  and keeps each statement simple.

## Consequences

- `point_pattern` and `curve_pattern` are keywords of format 0.2; instances are named `<pattern>.i<k>`
  as before, and connectors from patterned holes follow them.
- An implementation needs a general rigid motion (rotation and translation) to place tangent
  instances, and arc length and the sweep frame along every kind of path.
