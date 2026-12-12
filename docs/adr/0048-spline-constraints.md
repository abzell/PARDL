# 0048. Splines as constrained curves

- Status: proposed
- Date: 2026-12-11

## Context

Under format 0.1 a sketch spline enters constraints only through its points, and its shape was not
defined beyond "control points" or "interpolated". Profiles that join a spline smoothly to a line or
an arc (cam flanks, transitions, fairings) need tangency and curvature at the joins, a point on the
spline, and a line or circle that touches it anywhere (#73). Constraining those needs an exact shape.

## Options

1. **Shape:** (a) defined exactly: a clamped B-spline for control points, the chord-length cubic of
   spec/curves.md for interpolation, periodic forms for `closed`; (b) left to the implementation
   within a tolerance.
2. **The parameter of a point on the spline or of a contact:** (a) not a variable: the nearest point,
   or the point where the distance is stationary, found from the geometry; (b) an extra variable per
   constraint, stored in `@hint`.
3. **End tangents:** (a) `start_tangent=` and `end_tangent=` on a `through=` spline, as dimensions;
   (b) a constraint form such as `direction(s.start) = 30 deg`.
4. **G2:** (a) a `curvature(a, b)` constraint at a shared end; (b) a flag on `tangent`.

## Decision

- 1(a): two tools can only agree on solved coordinates if they agree on the curve. The interpolating
  form is the one `curve3d` already defines, so a sketch spline and a 3D curve through the same points
  are the same curve. The periodic B-spline is the usual meaning of a closed control polygon.
- 2(a): a stored parameter is state that the text does not show, goes stale when the spline is
  edited, and adds a degree of freedom that every DOF report would have to explain. The nearest point
  and the stationary point are defined by the geometry alone; the branch is chosen from the starting
  geometry, as for every other two-solution constraint.
- 3(a): the same arguments as on `curve3d`, with angles in the plane. A dimension is exact and can be
  named in a conflict; a separate constraint form would add a new kind of reference to a spline's ends.
- 4(a): G2 is a property of a join, not a variant of tangency. It implies G1, so `tangent` after it is
  redundant.

Format 0.1 files read as before: a spline named as a curve stays `E4003`.

## Consequences

`spec/spline-constraints.md` (draft) and § Splines in spec/sketch.md, with rows in canonical-form.md.
The corpus has `spl_*` cases from `tools/gen_spline_constraints.py`: solved coordinates computed from
the definitions by an independent Newton solve, and extruded profiles checked against build123d.
