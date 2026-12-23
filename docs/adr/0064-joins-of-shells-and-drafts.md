# 0064. How the faces of shells and drafts join

- Status: accepted
- Date: 2026-12-23

## Context

`shell` was "the solid hollowed with constant walls" and a draft "the faces tilted about their intersection
with the neutral plane". Neither said how moved faces join where they come apart: at the convex edges
of an `outward` shell and the concave edges of an inward one (#112). Nor did they say what happens to
a face that would vanish, whether a second draft adds to the first, or what a draft does to a round
beside the face. The naming table gave a rim one ID per edge, although it is one face, and called the outer
walls of an `outward` shell `inner(...)`.

## Options

For the joins:

1. **Round**: every point at the thickness from the body, with a round face at each edge that opens.
2. **Sharp**: neighbouring faces are extended until they intersect.

For a wall that vanishes:

1. **Leave it out** and extend its neighbours until they meet.
2. **An error**.

## Decision

- **Sharp joins, without added faces.** It is what a designer expects of a housing with constant walls,
  every wall keeps the kind of surface its face has, and every face of the result has a name from a face
  of the body. A round is a `fillet` away.
- **A wall that vanishes is an error**, `E5010`, with the limit of the thickness. Leaving it out is defined
  only when the neighbours happen to meet, and the names of the walls would come and go with a
  parameter. A shell that is thicker than a round's radius can be written: `shell` first, `fillet`
  after it. A later version can allow more of these, as an error that becomes a result breaks no file.
- **Walls that come closer than the thickness are an error** as well: an arm not wider than two walls has no cavity, and
  a shell that silently fills it is a wrong part.
- **A draft's angle is measured from the pull direction.** It is what a mould maker measures, and it
  does not depend on the history of the face.
- **Smooth neighbours lean along.** If they did not, the drafted face would cut into the round beside
  it or miss it.
- **IDs.** `outer(<face>)` for the walls of an `outward` shell; the rim keeps the opened face's ID.
  `rim(...)` is dropped, since no face is made from an edge.

## Consequences

- Shells and drafts of planes, cylinders, cones, spheres and tori have a volume in closed form, which the cases
  `shl_*` and `drf_*` compute from the moved planes themselves.
- A reference to `inner(<face>)` of an `outward` shell becomes `outer(<face>)`.
