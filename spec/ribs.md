# Ribs and webs

Status: **normative** (format 0.2, #24). Decisions: ADR 0046.

Format 0.1 makes a rib from a centerline of straight lines, dropped along a direction in the sketch
plane onto a plane and thickened across the sketch plane (spec/features.md § Rib). This chapter lets the
centerline hold arcs and splines, adds webs (the centerline thickened in the sketch plane and extruded
along the sketch normal), and adds draft on a rib's sides.

```
rib gusset profile=g thickness=4 mm direction=-Z to=top                   # an arc or spline centerline
rib wall   profile=w thickness=3 mm thicken=normal reach=15 mm            # a web on the sketch plane
rib vane   profile=v thickness=4 mm thicken=normal to=housing.cap_end draft=1 deg
```

A value out of its range is `E5001`, and the message names the range. Under a `pardl 0.1` header the
arguments `thicken=` and `draft=`, and a centerline with an arc or a spline, are `E5001`.

## The centerline

`profile=` names a sketch, or one entity of a sketch, holding one chain of lines, arcs and splines that
meet end to end within ε (spec/features.md § Profiles: a break is `E5005`). The chain's segments are
numbered from 0 in its order, which is fixed by the format:

- An **open** chain starts at the free end that comes first when the ends' sketch coordinates (x, y),
  each rounded to 1e-6 mm, are compared in that order; it runs from there to the other free end.
- A **closed** chain (a circle, a closed spline, a loop of segments) starts at the end point of a
  segment that comes first by the same rule (for a circle or a closed spline: its point at the largest
  x, and of those the smallest y), and runs counterclockwise as seen from the sketch normal.

The **left** of the chain at a point is the side of `z × t`, where `t` is the unit tangent in the chain's
direction and `z` the sketch normal; the right is the other side.

## Ribs along a direction

`rib <name> profile= thickness= direction=` with `to=` or `reach=` is the rib of format 0.1, now along
any open chain. `direction` lies in the sketch plane (`E5001`); `d` is its unit vector and `m` the unit
vector in the sketch plane normal to `d`. A closed chain is `E5002`.

- **The foot.** With `to=<plane or planar face>` the foot line `L` is where that plane meets the sketch
  plane (a plane parallel to `d` is `E5001`; a face that is not planar is `E5002`). With `reach=<length>`
  `L` is the line through the chain's two ends, each moved by `reach` along `d`.
- **Every point reaches the foot.** For a point `p` of the chain, `t(p)` is the distance along `d` from
  `p` to `L`. Every point has `t(p) ≥ −ε` (`E5002`: the centerline crosses its foot).
- **The chain does not turn back.** `p · m` strictly increases, or strictly decreases, along the chain
  (`E5002`: the centerline turns back along `direction`; a segment parallel to `d` turns back).
- **The region** is the set of points `p + s d` with `p` on the chain and `0 ≤ s ≤ t(p)`. It is bounded
  by the chain, the segment `end1` from the chain's last point along `d` to `L`, the segment of `L`
  between the two ends' feet (`foot`), and the segment `end0` from the first point's foot back to it.
  An end segment shorter than ε is left out.
- **The solid** is the region extruded symmetrically by `thickness` about the sketch plane, added to the
  body.

## Webs

`rib <name> profile= thickness= thicken=normal` with `reach=` or `to=` thickens the chain in the sketch
plane and extrudes it along the sketch normal: a wall standing on a floor, a vane in a housing.
`direction=` with `thicken=normal` is `E5001`; `normal` is the only value of `thicken=` (`E2501`).

- **Bands.** Let `h` be half of `thickness`. The band of a segment is the set of points `c(u) + s n(u)`
  for the points `c(u)` of the segment, `n(u)` the unit normal to its left and `−h ≤ s ≤ h`. Every
  radius of curvature of the chain (an arc's radius; a spline's at every point) must exceed `h`
  (`E5001`).
- **Joins.** At each point where two segments meet, a disk of radius `h` about that point joins their
  bands. Where the segments' tangents differ, the disk rounds the outer side of the corner (a **round
  join**) and the bands overlap on the inner side.
- **The region** is the union of the bands and the disks. An open chain has no disk at its two free ends:
  each band ends there on the line normal to the chain (**square ends**). Bands of segments that are not
  neighbours in the chain must not meet (`E5002`: the web overlaps itself).
- **The solid** is the region extruded from the sketch plane along the sketch normal **n**: by
  `reach=<length>` (positive along **n**, negative against it; zero is `E5001`), or up to `to=` a plane
  or a face of the body as `extrude ... to=` does (spec/end-conditions.md, its direction rule and
  `E5007` included). It is added to the body.

## Draft

`draft=<angle>` (0 < angle < 90 deg, `E5001`) leans the rib's sides so that the rib is thinner away from
its foot. The sides are drafted as `draft faces=<sides> angle=<draft> pull=<pull> neutral=<neutral>`
would draft them (spec/features.md § Draft geometry), before the rib joins the body:

| Form | Sides | Pull | Neutral plane |
| --- | --- | --- | --- |
| along a direction | `cap_start` and `cap_end` | `−d` | the plane through `L` that holds the sketch normal |
| web | every `offset_a<k>`, `offset_b<k>` and `join<k>` face; the ends stay square | the direction of the extrusion | the sketch plane |

Where the drafted sides would meet inside the rib, the draft closes it: `E5001`, and the message gives
the largest angle that keeps a thickness.

## Names

| Form | Faces |
| --- | --- |
| along a direction | `cap_start`, `cap_end` (the sides, on the two sides of the sketch plane), `side(top<k>)` (segment k of the chain), `side(foot)`, `side(end0)`, `side(end1)` |
| web | `cap_start` (in the sketch plane), `cap_end` (at the far end), `side(offset_a<k>)` and `side(offset_b<k>)` (to the left and right of segment k), `side(join<k>)` (the round join where segment k meets the segment before it; `join0` closes a closed chain), `side(end0)` and `side(end1)` (the square ends of an open chain) |

A face that a band leaves where the bands overlap is gone; its name does not resolve (`E3001`).

## Canonical form

| Statement | Order |
| --- | --- |
| `rib` | profile, thickness, direction, thicken, to, reach, draft, body |

## Conformance

`tools/gen_ribs.py` writes the `rib_*` cases and `feat_rib_arc` (an arc rib along a direction and an arc
web, whose bands are annular sectors): ribs along an arc and a spline, webs with a corner, around a ring
and up to a sloping plane, draft in both forms, and the errors above. Volumes, areas and centres are
computed in closed form and checked against an independent build.
