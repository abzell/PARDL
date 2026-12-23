# Point and curve patterns

Status: **normative** (format 0.2, #21). Decisions: ADR 0044.

Format 0.1 repeats a feature along a direction (`linear_pattern`), about an axis
(`circular_pattern`) and in a plane (`mirror`), and a pattern of a pattern repeats every instance of
the first, which covers grids and patterns about several axes (spec/features.md § Patterns). This
chapter adds a pattern at a list of points and a pattern along a curve.

```
point_pattern bosses of=boss on=plane.XY points=[(0 mm, 0 mm), (40 mm, 10 mm), (80 mm, 0 mm)]
point_pattern vents of=vent from=layout skip=[3]
curve_pattern teeth of=tooth path=rim.c count=24 orient=tangent
curve_pattern clips of=clip path=hose count=5 spacing=150 mm start=20 mm
```

Both copy the tool of an earlier feature (or of a pattern or mirror of one) and apply it again with the
same operation, as the patterns of format 0.1 do: `of=` names it (`E5002` otherwise), instance 1 is the
original and keeps its own names, and `skip=[...]` leaves out instances by number (instance 1 cannot
be skipped, and a number above the count is `E5001`).

## `point_pattern`

| Argument | Value |
| --- | --- |
| `of=` | the feature to repeat |
| `on=` with `points=` | a plane or planar face, and a list of two or more positions `(x, y)` in its frame (spec/features.md § Hole frames) |
| `from=` | a sketch whose `point` entities, in the order they are written, are the positions (in the sketch's plane); the sketch is used as a whole, like a hole's `from=` |
| `skip=` | optional |

`points=` and `from=` exclude each other, and `points=` needs `on=` (`E5001`). There are as many
instances as positions, at least two (`E5001`). With the positions `P_1 ... P_n` in space,
instance k is the original moved by `P_k − P_1`: the seed is wherever the original is, and the first
position only fixes where the offsets are measured from.

## `curve_pattern`

| Argument | Value |
| --- | --- |
| `of=` | the feature to repeat |
| `path=` | a sketch `line`, `arc` or `circle`, a sketch holding one chain of lines and arcs, a `curve3d`, a `helix`, or a piece of a polyline (`hose.b1`) |
| `count=` | the number of instances, at least 2 (`E5001`) |
| `spacing=` | `equal` (default) or a length above 0 |
| `start=` | with a length `spacing=`, where instance 1 is, as a length along the path (default 0 mm) |
| `orient=` | `fixed` (default) or `tangent` |
| `skip=` | optional |

A sketch path of any other entity (an ellipse, a spline, a slot) or of several chains is `E5002`; a
spline in space is a `curve3d`.

**The path.** A path runs from its start to its end as the sweep along it would (spec/features.md
§ Sweep; spec/curves.md): a sketch line from `start` to `end`, an arc from `start` to `end`, a chain
from its first entity, a curve from its first point. A sketch `circle` starts at the point at angle 0 in
the sketch's frame (center + (r, 0)) and runs counterclockwise about the sketch's normal. A path is
**closed** when its end is its start (within ε): a circle, or a chain that closes. `L` is its length
and `C(s)` the point at the length `s` from the start, measured along the curve (the arc length, so
`|C'(s)| = 1`); a closed path continues past its end from its start.

**Where the instances are.** Instance k (1 ... `count`) is at the length `s_k`:

- `spacing=equal` on an open path: `s_k = (k − 1) L / (count − 1)`, so the first instance is at the
  start and the last at the end;
- `spacing=equal` on a closed path: `s_k = (k − 1) L / count`, evenly round it;
- `spacing=<d>`: `s_k = start + (k − 1) d`. On an open path `s_count` may not pass `L` (within ε;
  `E5001`, the message gives the largest count that fits); on a closed path the lengths go round.

`start=` without a length `spacing=` is `E5001`; a `start` below 0 or past `L` is `E5001`.

**How they are placed.** Instance k is the original moved by the rigid motion that takes the path's
frame at `s_1` to its frame at `s_k`:

- `orient=fixed`: the translation by `C(s_k) − C(s_1)`; every instance keeps the original's attitude.
- `orient=tangent`: the motion that takes `C(s_1)` to `C(s_k)` and the frame `(T, U, V)` there to the
  frame at `s_k`, with the frame of a sweep along the same path (spec/curves.md § The frame along the
  path): rotation-minimizing along sketch paths, polylines and splines, helical along a helix. So an
  instance keeps its attitude to the path, as a profile swept along it does. Which `U` the frame
  starts with does not matter: the motion is the same for every start.

Lengths along lines, arcs and circles, and the pieces of a polyline, are exact. Along a spline or a
tapered helix an implementation finds `s_k` and the frame there within ε of the exact arc length and
frame; along a helix of constant radius the length is exact, `turns · √((2πr)² + pitch²)`.

## Names

The faces of instance k are `<pattern>.i<k>.<role of the copied face>`, and patterns and mirrors of
these patterns add their labels, as for the patterns of format 0.1 (spec/naming.md § Nested patterns
and mirrors). A connector `from=` a point or
curve pattern of a hole gives `<name>.i<k>` for every instance that is not skipped
(spec/features.md § Connectors); its frame moves with the instance.

## Canonical form

| Statement | Order |
| --- | --- |
| `point_pattern` | of, on, points, from, skip |
| `curve_pattern` | of, path, count, spacing, start, orient, skip |

## Versions

`point_pattern` and `curve_pattern` are keywords of format 0.2 (spec/versioning.md): under 0.1 they
are `E0103`.

## Conformance

`corpus/pat_*` cases (tools/gen_point_patterns.py): bosses at points, holes at the points of a sketch
with a skip, tabs round a circle turned with it, collars along a polyline that turn through its bend,
and the errors above; positions, volumes, areas, centres of mass and boxes in closed form, checked against
build123d.
