# 0045. Fillet extras

- Status: accepted
- Date: 2026-12-11

## Context

`r=(start, end)` on a fillet varies the radius from one end of each edge to the other, but format 0.1
did not say which end is which: a kernel takes the start from the orientation of the edge's curve,
which the format does not define, so two implementations could put the radii at opposite ends.
Nor did it say how the radius varies or what shape the round has, and kernels differ: a kernel may
blend two radii by a cubic rather than a line. Castings and ribs also need blends between faces
that do not share an edge, and full rounds on the tops of ribs (#22).

## Options

1. **The round:** (a) in every plane normal to the edge, the arc of radius r(s) tangent to both
   faces; (b) the envelope of a rolling ball of radius r(s).
2. **The start of a variable radius:** (a) the end that sorts first by (x, y, z), and `start_at=` to
   choose; (b) the edge's orientation; (c) always require `start_at=`.
3. **The law:** (a) linear in arc length, piecewise for a list of radii; (b) a smooth interpolation.
4. **Face blends and full rounds:** (a) between planar faces, by an exact region (a circle tangent to
   the planes); (b) a rolling ball between any surfaces.

## Decision

- 1(a): the sections are circles, so the removed area in each section is closed-form (for a right
  angle, (1 − π/4) r²) and kernels that build fillets from sections agree; for a constant radius it is
  the same as a rolling ball.
- 2(a) with `start_at=`: a default keeps 0.1 files valid and deterministic, and the choice of the
  start is the designer's when it matters. The edge's orientation is a kernel detail.
- 3(a): a linear law is what a drawing gives (radii at stations), and its value at every point is
  defined without a choice of end slopes.
- 4(a): the forms that castings and ribs use are planar corners and planar rib tops, and for them the
  blend is an exact region that every implementation can build with booleans. A blend between curved
  surfaces stays the work of `fillet edges=` where they meet.

## Consequences

- `start_at=`, `r=[...]`, `faces=` with `to=`, and `full_round` with `side_a=`, `middle=` and
  `side_b=` are format 0.2 arguments of `fillet` (spec/fillets.md); the start rule, the circular
  sections and the linear law also define `r=(start, end)` in format 0.1 files.
- `feat_fillet_variable` now asserts which end has which radius, with expected values computed
  independently of any kernel.
- An implementation whose kernel uses another law passes the kernel what makes it follow this one (for
  example radii at many stations along the edge) and orients it by the start rule.
