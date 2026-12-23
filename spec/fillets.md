# Fillet extras

Status: **normative** (format 0.2, #22). Decisions: ADR 0045.

Format 0.1 rounds edges with a constant radius or one that varies from one end of each edge to the
other (spec/features.md § Fillet geometry). This chapter adds a way to choose which end is the start,
a radius given at several points along the edge, a blend between two sets of faces that need not
share an edge, and a full round that replaces a face by a round tangent to its two neighbours.
Conic and curvature-continuous (G2) cross-sections, `shape=` and `continuity=`, are in
spec/surfaces.md § Conic and curvature-continuous fillets.

```
fillet taper edges=[edge(boss.cap_end & boss.side(s.r.bottom))] r=(2 mm, 5 mm) start_at=boss.side(s.r.right)
fillet wave  edges=[edge(boss.cap_end & boss.side(s.r.top))] r=[(0, 2 mm), (0.5, 5 mm), (1, 3 mm)]
fillet root  faces=[web.side(r.top)] to=[plate.cap_end] r=3 mm
fillet crest side_a=web.side(r.bottom) middle=web.cap_end side_b=web.side(r.top) full_round
```

A value out of its range is `E5001`, and the message names the range. The three forms exclude each
other: `edges=` with `faces=`, `to=` or `full_round`, or `faces=` with `full_round`, is `E5001`.

## Variable radius

**Which end is the start.** For `r=(r_start, r_end)` and for the list below, each edge in `edges=`
runs from its start to its other end, and `s` is the arc length from the start (L the edge's length).
`start_at=` names a point (a tuple of three lengths in the part's frame), a vertex (spec/vertices.md)
or a face; the end of each edge nearest to it is the start. The distance to a face is the distance to
the nearest point of the face. When both ends are equally near (within ε) it is `E5001`. Without
`start_at=`, the start is the end that comes first when the ends' coordinates (x, y, z) in the part's
frame, each rounded to 1e-6 mm, are compared in that order (spec/features.md § Fillet geometry).
`start_at=` with a constant radius is `E5001`.

**A radius list.** `r=[(t_1, r_1), ..., (t_n, r_n)]` gives the radius `r_i` at the fraction `t_i`
of the edge's length from its start; between two of them the radius varies linearly with `s`:

```
r(s) = r_i + (r_{i+1} − r_i) · (s/L − t_i) / (t_{i+1} − t_i)      for t_i ≤ s/L ≤ t_{i+1}
```

The list has two or more pairs, `t_1 = 0`, `t_n = 1`, the `t_i` increasing (`E5001` otherwise), and
every radius is above 0 (`E5001`). `r=(a, b)` is the same as `r=[(0, a), (1, b)]`.

A variable radius goes on an edge with two ends whose faces do not continue tangentially past them
into another edge (a closed edge, or an edge in a chain of tangent edges, is `E5001`), so that the
radius law belongs to that one edge.

## Face blends

`fillet <name> faces=[...] to=[...] r=<length>` rounds the corner between two sets of faces with a
constant radius `r`, whether they meet at an edge or other faces lie between them (a chamfer, a small
step, a strip that a casting does not want).

- Each set is one or more faces that lie in one plane, the plane `A` of `faces=` and the plane `B`
  of `to=` (`E5002` for a face that is not planar or a set that is not in one plane). The two planes
  are not parallel (`E5002`). `nA` and `nB` are the faces' outward normals, `d` the direction of
  the line where the planes meet, `ℓ` that line.
- **Convex or concave.** The faces of `faces=` decide. The corner is **convex** when every face of
  `faces=` lies on the material side of `B` (the distance of each of its points to `B` along `nB` is
  at most ε), as at the outside edge of a block; it is **concave** when every face of `faces=` lies on
  the air side of `B` (at least −ε), as where a rib stands on a plate. A face of `faces=` on both
  sides of `B` is `E5002`. The faces of `to=` may reach past the corner, as the plate's top reaches
  past the rib on both sides; give the face that stands on the other as `faces=`.
- **The round.** In a plane normal to `d`, the circle of radius `r` tangent to both planes lies on
  the material side of both (convex) or on the air side of both (concave); its centre `O` is at
  distance `r` from `A` and from `B`. `TA` and `TB` are its points of contact with `A` and `B`, and
  `C` the point of `ℓ` in that plane. The **blend region** is the quadrilateral `C, TA, O, TB` less
  the disk: the region between the corner, the two planes and the arc from `TA` to `TB`.
- **Extent.** The blend runs along `d` over the interval where both sets reach: the positions along
  `d` that the vertices of `faces=` span, intersected with those that the vertices of `to=` span
  (`E5002` when the intersection is empty or shorter than ε).
- **Result.** A convex blend removes the blend region, extruded over the extent, from the body; a
  concave one adds it. Whatever of other faces lay in the region is removed with it (convex) or
  covered by it (concave).

## Full round

`fillet <name> side_a=<face> middle=<face> side_b=<face> full_round` replaces `middle` by a round
tangent to `side_a`, `middle` and `side_b`, as on the top of a rib; the radius follows from the faces
(`r=` is `E5001`, and so is a missing `side_a=`, `middle=` or `side_b=`).

- The three faces are planar (`E5002`). `middle` meets `side_a` along a straight edge and `side_b`
  along another, and the two edges are parallel (`E5002` otherwise); `d` is their direction.
- In a plane normal to `d` the faces are lines `A`, `M`, `B`, meeting at the corners `CA` (A and M)
  and `CB` (M and B). The round is the circle tangent to the three lines on the material side of
  each: its centre `O` is at the same distance `r` from all three. (For parallel sides `r` is half
  the distance between them.) `TA`, `TM` and `TB` are its points of contact; `TA` and `TB` must lie
  on the sides, within their faces (`E5002`: the sides are too short for the round).
- The **round region** is the pentagon `O, TA, CA, CB, TB` less the disk: the material between the
  arc `TA` – `TM` – `TB` and the corners. It is removed over the extent of `middle` along `d`.

## Names

The round of a face blend is `<fillet>.face(<a> & <b>)`, and the round of a full round is
`<fillet>.face(<side_a> & <side_b>)`, where `<a>`, `<b>`, `<side_a>` and `<side_b>` are the semantic
IDs of the first face of `faces=` and of `to=`, and of the sides (spec/naming.md); as in
`edge(...)`, the order of the two does not matter. A face that a blend
or a full round makes elsewhere (a cap where its extent ends inside the body) is `<fillet>.extra`.

## Canonical form

| Statement | Order |
| --- | --- |
| `fillet` | edges, faces, to, side_a, middle, side_b, r, continuity, shape, start_at, body, then the flag `full_round` |

## Versions

`start_at=`, a radius list, `faces=`, `to=`, `side_a=`, `middle=`, `side_b=` and `full_round` are
format 0.2; under a `pardl 0.1` header they are `E5001`.

## Conformance

`feat_fillet_variable` (which end has which radius), `corpus/fil_*` cases (tools/gen_fillets.py): a
start at a face, a radius list, a variable radius along a curved edge, a convex blend that removes a chamfer, a concave blend and a full round
on a rib (`feat_fillet_faces`), a full round on a tapered rib, and the errors above; volumes, areas,
centres of mass and boxes in closed form or by Gauss-Legendre quadrature, checked against build123d.
