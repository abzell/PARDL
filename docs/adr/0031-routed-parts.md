# 0031. Routed parts

- Status: accepted
- Date: 2026-12-08

## Context

`spec/assembly.md` § Routed parts named `route` with `from=`, `to=`, `via=`, `profile=tube(...)` and
`min_bend=`, but did not say where the path runs between its points, how its corners bend, what
section a sketch profile has along a 3D path, or how a route appears in the bill of materials (#49).
3D curves in parts (#14), which would define a sweep's frame law along a non-planar path, are not
specified yet.

## Options

1. **Section:** (a) `profile=tube(od=, wall=)`, a new call form, or any sketch profile; (b) flat
   arguments `d=` and `wall=` for the round sections only, other sections with #14.
2. **Path:** (a) a spline through the points; (b) straight legs with every corner rounded to one
   radius.
3. **End conditions:** (a) the path starts at the connector's origin in any direction; (b) a
   straight lead along the connector's z axis.
4. **BOM:** (a) a line per route; (b) routes with the same section and material merged, lengths
   summed.

## Decision

- 1(b). A round section looks the same however it turns about the path, so a route needs no frame
  law, and its volume is exact (area times centreline length). Any other section needs the frame law
  that #14 is to decide for parts; routes take it from there. Flat arguments add no new call syntax
  to the grammar (`profile_call` takes sketch entities only).
- 2(b). Tube benders and hose routing work with legs and one bend radius. The centreline and its
  length then have closed forms that any implementation reproduces. A corner that cannot take the
  radius is an error (`E6402`), not a silently smaller bend.
- 3(b). A fitting is entered along its axis, so a straight lead (default twice the bend radius)
  leaves and enters each port along its connector's z axis, which points out of the port.
- 4(a). Routes are cut to their own length; a line per route, with the new field `length_mm`, is
  what a cut list needs. Merging can be a later BOM option.
- `min_bend=` is renamed `bend=`: it is the radius every corner gets, matching `bend=` of the 3D
  polyline proposed in #14.
- A route is placed after the solve and is no body of it, like fastener stacks (ADR 0029): mates,
  patterns, mirrors and assembly features cannot name it.

## Consequences

- Every BOM document gains the field `length_mm` (`null` except on route lines); the BOM cases are
  regenerated.
- Tools build the solid from cylinders along the legs and torus segments at the bends, or by
  sweeping; conformance compares the length in closed form and the volume as area times length,
  both checked against build123d.
- Non-round sections, splines through the points and per-corner radii wait for #14.
