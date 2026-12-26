# Projected geometry

Status: **normative** (format 0.2, #72). Decisions: ADR 0047.

A sketch can hold geometry of the part built so far: edges of the model and the outlines of curved
faces, projected orthogonally onto the sketch plane. Projected geometry is fixed. Other entities can be
drawn from it and constrained against it, and with the flag `profile` it bounds profiles too. When a
parameter moves the model, the sketch follows it.

```
sketch top on base.cap_end {
  project rim edges=[edge(base.cap_end & base.side(outline.e0))]
  project outline edges=[pin.wall] mode=silhouette
  circle boss center=(30 mm, 0 mm) r=8 mm
  constrain tangent(boss, rim)
  constrain horizontal(boss.center, rim.center)
}
```

## The statement

`project <name> edges=<reference or list> mode=edges|silhouette` with the optional flag `profile`.

- **`edges=`** lists references to edges and faces of the part: names, generators such as
  `edge(a & b)`, vertex-free queries and tags (spec/naming.md). A single reference may be written
  without brackets. A reference to anything else (a datum, a sketch entity, a body) is `E3005`.
- **`mode=edges`** (the default) projects each edge, and each face's boundary edges (below).
- **`mode=silhouette`** projects the outline of each face as seen along the sketch normal (§ Silhouettes).
  Each reference must then be a face (`E3005`). `edges` and `silhouette` are the only values (`E2501`).
- **`profile`** makes the projected pieces part of the sketch's profiles (spec/features.md § Profiles).
  Without it they are construction geometry. The flag `construction` is `E4001` on `project`.

Under a `pardl 0.1` header `project` keeps the meaning of format 0.1: the solver ignores it (`W4601`,
spec/sketch.md), and `mode=` and `profile` are `E5001`.

## When a sketch is solved

The references of a `project` resolve on the part as it stands after the features before the sketch, in
source order, in the configuration being built. A reference to a feature declared after the sketch is
`E2103`, as for any name used before its declaration (spec/expressions.md). A reference to a face or edge
that does not exist then is `E3001`. The sketch is solved when the part is regenerated, at its
place in the feature order, with its projected pieces as fixed geometry. It is solved again in every
configuration and every parameter set, so it follows the model.

A tool that checks a file without regenerating it solves such a sketch without the projected pieces and
without the constraints that name them, and reports no `I4201`, `E4101` or `W4102` for that sketch. A
reference to a projected point in an entity's arguments (`start=rim.start`) is then a free point. These
diagnostics come from the solve at regeneration instead, with the codes of spec/sketch.md.

Hints (spec/sketch.md § Hints) of a sketch with projected geometry are the values of that solve. A
`project` has no variables and carries no hint.

## Projecting an edge

Let `n` be the sketch normal. The projection of a point `q` is `q - ((q - o) · n) n`, where `o` is the
sketch origin. Its coordinates in the sketch frame give the piece. An edge gives one piece:

| Edge | Piece |
| --- | --- |
| a line parallel to `n` | a **point** |
| any other line | a **line** between the projected ends |
| a circle or arc whose axis is parallel to `n` | a **circle** or an **arc** of the same radius about the projected center |
| a circle or arc whose axis is perpendicular to `n` | a **line** (below) |
| any other circle or arc of radius `r` | an **ellipse** or an **elliptic arc** about the projected center, with semi-axes `r` along the projection of `a × n` and `r |a · n|` across it, where `a` is the axis |
| any other curve lying in a plane that contains `n` | a **line** (below) |
| any other curve | a **curve**: the exact orthogonal projection of the edge |

A curve that lies in a plane containing `n` projects onto a straight segment. Its piece is the line
between the two extreme points of that segment. An arc of a circle or ellipse in such a plane is a
line too, even where the projection covers part of the segment twice.

A **curve** piece must be traced once. If the projection passes through one point twice, or its tangent
vanishes inside the edge (a cusp), the result is `E5002`. A helix seen along its axis is an example. The
exact projection of a B-spline or NURBS edge is the B-spline or NURBS curve with the same knots and
weights and the projected control points. A tool may hold it in any form that agrees with it within
the T2 tolerances (spec/kernel.md).

**Direction.** A line runs from its end that comes first when the ends' sketch coordinates (x, y), each
rounded to 1e-6 mm, are compared in that order. Arcs and elliptic arcs run counterclockwise as seen from
`n`. An open curve runs from its end that comes first by the same rule.

## The boundary of a face

With `mode=edges` a face stands for its boundary edges. The seams along which a face meets itself (the
seam of a full cylinder) are left out, and so are degenerate edges (the pole of a sphere). The edges are
the format's edges (spec/naming.md § Edges): kernel edges that are pieces of one smooth curve are one edge.

## Silhouettes

The silhouette of a face is the set of its points where the surface normal is perpendicular to `n`.
Its parts that lie on the face are projected as above. A silhouette that misses the face, or a face
without one, is `E5002`.

| Face | Silhouette |
| --- | --- |
| a cylinder with its axis parallel to `n` | every point qualifies: the outline is the arcs of the projected section circle covered by the face's projection, merged into maximal arcs (a full circle if they close) |
| a cylinder with any other axis `a` | the two generators through `c ± r u`, where `u = (a × n) / |a × n|` and `c` is a point on the axis: two lines |
| a cone with apex `p`, unit axis `a` toward the opening and half angle `α` | the generators in the directions `cos α a + sin α (cos φ w + sin φ (a × w))`, where `w` is the unit vector of `n - (n · a) a` and `cos φ = tan α (n · a) / |n - (n · a) a|`: two lines from the apex. If `|cos φ| > 1` the cone has no silhouette (`E5002`): this includes a cone whose axis is parallel to `n` |
| a sphere with center `c` and radius `r` | the great circle in the plane through `c` normal to `n`: a circle of radius `r` or its arcs |
| a torus with its axis parallel to `n`, major radius `R` and minor radius `r` | the circles of radius `R + r` and, if `R > r`, `R - r` in its middle plane: circles or their arcs |
| a torus with any other axis, a plane, any other surface | `E5002` |

Each silhouette curve is cut to the parts of it that lie on the face (closed sets). A part shorter than
ε is left out.

## The pieces

The pieces of a `project` are numbered from 0. The references are taken in the order they are written,
and the pieces of one reference (one edge, a face's boundary, or a face's silhouette) are sorted by
their first point: the start of an open piece or a closed curve, the center of a circle or ellipse, the
point itself for a point. Points are compared by their sketch coordinates (x, y), each rounded to
1e-6 mm, in that order. Ties are broken by the end point, then by the radius or the length.

Then:

- An edge gives one piece, however a kernel stores it (spec/naming.md § Edges). Two pieces of the same line
  or circle that share an end are one piece, also from different edges. Two arcs that close a circle are a circle.
- A piece that coincides with an earlier piece is left out: the same kind, with the same points and
  radii within ε. For example, the two circular edges of a cylinder parallel to `n` give one circle.
- A point piece that lies on an end of another piece is left out.

A `project` that ends with no pieces is `E5002`.

## Referring to the pieces

| Reference | Meaning |
| --- | --- |
| `p.e<k>` | piece `k`: a curve, or a point if the piece is a point |
| `p.start<k>`, `p.end<k>` | the ends of piece `k` (open pieces) |
| `p.center<k>` | the center of piece `k` (circles, arcs, ellipses, elliptic arcs) |
| `p`, `p.start`, `p.end`, `p.center` | the same for piece 0, if `p` has exactly one piece |

A role that the pieces do not have is `E4003` (spec/sketch.md § Constraints). In constraints, line
pieces act as lines, circle and arc pieces as circles and arcs, and ellipse pieces as ellipses. Elliptic
arcs and curves enter constraints only through their points, as splines do.

Projected pieces have no degrees of freedom. A constraint between projected pieces alone is redundant
(`W4102`) or in conflict (`E4101`) like any other, and so is a dimension on a piece (`radius(rim) =
5 mm` on a circle of 20 mm is `E4101`).

## Profiles

With `profile`, the pieces join the sketch's other entities at shared end points within ε, as other
segments do (spec/features.md § Profiles). Point pieces are not part of a profile. An elliptic arc or a
curve is an edge of the profile like an arc or a spline. Faces made from a projected piece are named by
the `project` entity, with the piece's role if it has several: `side(top.rim)` for a single piece,
`side(top.rim.e1)` otherwise (spec/naming.md § Segment names).
