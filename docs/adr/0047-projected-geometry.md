# 0047. Projected geometry in sketches

- Status: proposed
- Date: 2026-12-11

## Context

`project p edges=[...]` has been in the grammar since format 0.1, but its meaning was not specified:
the solver ignored it (`W4601`). Sketches drawn on a part need its edges as references, for a boss
tangent to a rounded end or a pad that follows a rod's outline, and the sketch must follow the model
when a parameter changes (#72).

## Options

1. **What a curve projects to:** (a) the exact orthogonal projection, held in any form within T2; (b) a
   spline through points sampled on the edge by a fixed rule.
2. **When the sketch is solved:** (a) at its place in the feature order, on the part built so far; (b)
   before the features, with the projections taken from a previous build.
3. **A check without a kernel:** (a) solves the rest of the sketch and leaves the projected geometry
   and the constraints on it to the regeneration, with no diagnostic; (b) reports an information code.
4. **Silhouettes:** (a) exact for cylinders, cones, spheres and tori seen along their axis; other
   surfaces are an error; (b) also other surfaces, by sampled contour points; (c) no silhouettes.
5. **Several edges in one `project`:** (a) numbered pieces with a fixed order; (b) one chain only.

## Decision

- 1(a): an orthogonal projection maps lines to lines, conics to conics and NURBS to NURBS with
  projected control points, so the exact result is cheap and any two tools agree. Sampling would add a
  rule and an error.
- 2(a): the geometry is that of the model the sketch is drawn on. Option (b) would make the result
  depend on an earlier run.
- 3(a): whether a sketch is under-constrained or in conflict depends on the geometry. The diagnostics
  come from the solve at regeneration, so the conformance output does not depend on whether a tool
  also checks without regenerating.
- 4(a): the silhouettes of analytic faces are lines and circles in closed form. An oblique torus or a
  free-form surface has no such outline, and a sampled one would need tolerances of its own.
- 5(a): one statement can take a face's whole boundary. The order by the pieces' first points makes
  the names independent of the kernel's edge order.

Under format 0.1 `project` keeps its old meaning (`W4601`), so files of that version read the same.

## Consequences

`spec/projection.md` (draft), with the rows in spec/sketch.md, naming.md and canonical-form.md. The
corpus has `sketch_project` (a boss tangent to a projected rim, in a sweep of the rim's radius) and
`prj_*` cases from `tools/gen_projection.py`.
