# Spline constraints

Status: **normative** (format 0.2, #73). Decisions: ADR 0048.

From format 0.2 a sketch spline is a curve argument like a line or an arc. A point can lie on it,
lines, arcs, circles and other splines can be tangent to it, and a join can have the same
curvature on both sides. A `through=` spline can also be given end tangents.

```
sketch side on plane.XZ {
  line base start=(0 mm, 0 mm) end=(40 mm, 0 mm)
  spline flank through=[base.end, (55 mm, 3 mm), (62 mm, 30 mm)]
  arc top center=(50 mm, 30 mm) start=flank.p2 end=(38 mm, 30 mm)
  constrain tangent(base, flank)
  constrain tangent(flank, top)
}
```

The shape of a spline, in every format version, is defined in [sketch.md](sketch.md) § Splines.
This chapter uses its notation: `s(u)` is the spline over its parameter range, `s'` and `s''` its
first and second derivatives. An open spline has a **start** `s(u_start)` (its first point `p0`) and an
**end** (its last point). A closed spline has neither.

## End tangents

| Argument | Value |
| --- | --- |
| `start_tangent=` | an angle: the direction of the spline at its start, counterclockwise from the sketch's x axis |
| `end_tangent=` | an angle: the direction at its end, in the direction of travel |

Both are optional and only on an open `through=` spline. On a `points=` spline or with `closed` they
are `E4001`. A given end tangent replaces the natural end condition of that end: `s'` there is the
unit vector at that angle (sketch.md § Splines).

An end tangent is a dimension, like the `angle` of an ellipse: it holds exactly. It is a constraint
of its own and can be named in a conflict (`E4101`) by its argument, such as
`spline s start_tangent=0 deg`. It adds no degree of freedom.

## Constraints with splines

| Constraint | With a spline | Meaning |
| --- | --- | --- |
| `on_curve(p, s)` | a point and a spline | `p` lies on the spline |
| `tangent(a, s)` | a line, an arc or a circle and a spline, either order | touch tangentially: at a shared end, or anywhere along the spline (below) |
| `tangent(s, t)` | two splines | at a shared end only |
| `curvature(a, b)` | two curves that share an end, at least one of them a spline; the other a line, an arc or a spline | the same tangent and the same curvature at the join (G2) |

Any other constraint that names a spline as a curve is `E4003`, as is a spline with an ellipse.

### A point on a spline

`on_curve(p, s)` holds when the distance from `p` to the spline is zero. The spline's parameter at
`p` is not a variable and is not stored: it is the parameter of the point of the spline nearest to
`p`. The constraint therefore takes no degree of freedom from the spline and one from the point.

### Tangent at a shared end

As for lines and arcs (sketch.md § Constraints), a `tangent` between two curves that share an end
point (the same point, or points related by `coincident`) is stated at that point. The spline's
direction there is `s'` at that end:

- with a **line**, `s'` is parallel to the line;
- with an **arc**, `s'` is perpendicular to the radius to the shared point;
- with another **spline**, the two end derivatives are parallel.

The join is smooth: the curves continue each other in the direction of travel through the shared
point, and do not meet in a cusp. A circle has no end point, so a circle is always tangent along the
spline (below).

### Tangent along a spline

A line, an arc (as its full circle) or a circle that shares no end with the spline touches it at a
**contact** `s(u)` with `u` in the spline's range:

- a **line** is tangent where `s'(u)` is parallel to the line and `s(u)` lies on it;
- a **circle** is tangent where `s'(u)` is perpendicular to `s(u) - c` and `|s(u) - c| = r`.

Equivalently, the contact is a point where the distance from the spline to the other curve is
stationary, and that distance is zero there. The contact moves along the spline as the sketch is
solved; it is not a variable and is not stored. When the spline can touch the curve at several
points, the solution is the one whose contact continues the **starting contact**: the point of the
starting geometry where the distance is stationary and smallest, or, where it is stationary nowhere,
the point where the spline's direction is nearest to the line's (for a circle, nearest to
perpendicular to the radius). A `tangent` between two splines that share no end is `E4003`.

### Curvature at a join

`curvature(a, b)` states G2 continuity at the end point the two curves share (`E4003` if they share
none, or if neither is a spline). It holds when:

1. the curves are tangent there, as `tangent` at a shared end states (so a `tangent` of the same
   join after it adds nothing, `W4102`);
2. their signed curvatures are equal in the direction of travel from `a` through the join into `b`.

The signed curvature of a spline is `κ = (s' × s'') / |s'|³`, positive where the curve turns
counterclockwise as `u` grows; it changes sign when the curve is travelled the other way. A line has
`κ = 0`. An arc has `κ = 1/r` travelled counterclockwise (from `start` to `end`) and `-1/r` the other
way.

## Degenerate splines

A constraint that needs the spline's direction at an end (a tangent or a curvature at a shared end)
is `E4003` if `s'` is zero there in the starting geometry: a `points=` spline whose first two (or last
two) points are the same. The message names the end. Consecutive equal points of a `through=` spline
and a `closed` spline with fewer than three points are `E4001` (sketch.md § Splines).

## Degrees of freedom and hints

A spline's variables are its points, in `@hint` order `x0, y0, x1, y1, ...` (sketch.md § Entities); a
spline of `m` points has `2m` degrees of freedom before constraints. End tangents add none, and
neither do the contact parameters of `on_curve` and of a tangent along the spline: nothing about a
spline constraint is stored in `@hint` beyond the points.

## Format 0.1

Under a `pardl 0.1` header a spline enters constraints only through its points: naming it as a curve
is `E4003`, `curvature` is an unknown constraint (`E4002`), and `start_tangent=` and `end_tangent=`
are `E5001`. The shape of the spline (sketch.md § Splines) is the same in both versions.

## Diagnostics

| Code | When |
| --- | --- |
| `E4001` | an end tangent on a `points=` or `closed` spline; consecutive equal `through=` points; a closed spline with fewer than three points |
| `E4003` | a spline with an ellipse, or in a constraint that takes no spline; two splines tangent without a shared end; `curvature` without a shared end or without a spline; a zero derivative at a constrained end |
| `E4101` | constraints that cannot all be satisfied, end tangents included |
| `W4102` | a `tangent` after a `curvature` of the same join, or any other redundant constraint |
| `E5001` | `start_tangent=` or `end_tangent=` under format 0.1 |
