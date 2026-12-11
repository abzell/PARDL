# 3D curves and helices

Status: **draft** (format 0.2, #14, #15). Decisions: ADR 0041.

Format 0.1 sweeps along a sketch, so every path is planar. This chapter adds curves in space, for
tubes, hoses, wires and springs: a polyline with bends, an interpolating spline and a helix. Each is
a path for `sweep` (spec/features.md § Solid features).

```
curve3d hose polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, 80 mm), (120 mm, 0 mm, 80 mm), p_end] bend=20 mm
curve3d cable spline through=[(0 mm, 0 mm, 0 mm), (50 mm, 20 mm, 10 mm), (90 mm, 0 mm, 40 mm)] start_tangent=+Z end_tangent=+X
helix coil axis=axis.Z radius=12 mm pitch=5 mm turns=4.5
sweep tube from s.ring path=hose align=start
```

The kind, `polyline` or `spline`, follows the name. A curve is reference geometry: it adds no material, has no faces, and is evaluated where it is
written, like `point` and `axis`. Its name is in the part's name scope (`E2101`).

## Points

A point of a curve is a tuple `(x, y, z)` of lengths in the part frame, the name of a `point`, a
vertex reference ([vertices.md](vertices.md)), or a connector (its origin; spec/features.md
§ Connectors). A connector used as a point is evaluated where the curve is declared, on the body as the
features before the curve leave it, not after the last feature: it must be declared before the curve,
and the features it refers to must come before the curve as well (`E2103` otherwise). Two points are the same when they are less than the modeling tolerance ε apart
(spec/kernel.md).

## `curve3d <name> polyline`

| Argument | Value | |
| --- | --- | --- |
| `points=` | a list of two or more points `Q0 ... Qn` | required |
| `bend=` | a length, the radius of every bend; or a list of `n - 1` lengths, one per corner `Q1 ... Qn-1` in order | required when a corner turns |

The **legs** are the segments `Q_{k-1} Q_k`. At a **corner** `Q_k` (`k = 1 ... n - 1`) the path turns
by the angle `θ_k` between leg `k` and leg `k + 1`. A corner with `θ_k = 0` (collinear legs, within
1e-9 rad) is no bend, and its entry of a `bend=` list is not used. Every other corner is rounded by a
circular arc of radius `r_k` (its `bend`), tangent to both legs and in their plane. The arc starts and
ends at the distance `t_k = r_k · tan(θ_k / 2)` from the corner (`t_0 = t_n = 0`). This is the
construction of routed parts (spec/assembly.md § Routed parts).

The curve is the legs shortened by those distances, joined by the arcs. Its **pieces**, in order
along it, are `s1, b1, s2, b2, ..., sn`: `s<k>` the remaining part of leg `k`, `b<k>` the arc at corner
`Q_k`. A corner with `θ_k = 0` has no `b<k>`, and a leg whose remaining length is zero (within ε) has no
`s<k>`. The curve's **length** is `L = Σ |Q_k - Q_{k-1}| - Σ (2 t_k - r_k θ_k)`.

`E5008`, with the corner or leg in the message, when two consecutive points are the same, a corner
turns back (`θ_k = 180°`, within 1e-9 rad), or a leg is too short for its arcs
(`t_{k-1} + t_k > |Q_k - Q_{k-1}| + ε`). For a bend that does not fit, the message gives the largest
radius that would fit at that corner with the other radii kept:
`min(|leg k| - t_{k-1}, |leg k+1| - t_{k+1}) / tan(θ_k / 2)`. A missing `bend=` where a corner turns, a
radius that is not positive, and a list of the wrong length are `E5001`.

## `curve3d <name> spline`

| Argument | Value | |
| --- | --- | --- |
| `through=` | a list of two or more points `P0 ... Pn` | required |
| `start_tangent=`, `end_tangent=` | directions (`+Z`, `(1, 1, 0)`; spec/features.md § Connectors) | optional |

The spline is the cubic spline through the points with **chord-length** parameters: `u_0 = 0` and
`u_i = u_{i-1} + |P_i - P_{i-1}|`. On each interval `[u_{i-1}, u_i]` it is a cubic polynomial `s(u)`
with `s(u_i) = P_i`; `s` and its first and second derivatives are continuous at `u_1 ... u_{n-1}`.
At each end, `s'(u) = t` for the given tangent `t` normalized to unit length, and without one
`s''(u) = 0` (a natural end). These conditions give one linear system with a single solution, so the
curve is exact: an implementation may represent it as it likes (a B-spline of degree 3 with knots
`u_i` is one way) but not approximate its shape beyond ε.

Two consecutive points that are the same are `E5008`; a zero tangent is `E5001`. The spline has one
piece, `s1`. Its length is the length of `s` over `[0, u_n]`.

## `helix <name>`

| Argument | Value | |
| --- | --- | --- |
| `axis=` | an axis (`axis.Z`, an `axis` feature, a line of a sketch) | required |
| `radius=` or `start=` | a length (the start radius), or a point (where the helix starts) | exactly one (`E5001`) |
| `pitch=`, `turns=`, `height=` | a length, a number, a length: the rise per turn, the number of turns, the total rise | exactly two (`E5001`); `height = pitch · turns` |
| `hand=` | `right` or `left` | optional, `right` |
| `taper=` | an angle, between -90 deg and 90 deg: how much the radius grows along the axis | optional, `0 deg` |

The helix has a frame `(O, x, y, a)`: `a` is the axis direction (unit length), `y = a × x`.

- With `radius=`, `O` is the axis's origin (the first point of an `axis through=`, the point of an
  `axis from=`, the start of a sketch line, the world origin for `axis.X`/`.Y`/`.Z`), `r0` the radius,
  and `x` is `world Z × a` normalized, or world X when `a` is parallel to world Z (the hole-frame
  rule, spec/features.md § Connectors).
- With `start=S`, `O` is the point of the axis nearest `S`, `r0 = |S - O|`, and `x = (S - O) / r0`.

With `p` the pitch, `Φ = 2π · turns`, `h = +1` for `right` and `-1` for `left`, the helix is, for
`0 ≤ φ ≤ Φ`:

    P(φ) = O + r(φ) (cos(hφ) x + sin(hφ) y) + (p φ / 2π) a,   r(φ) = r0 + (p φ / 2π) tan(taper)

A right-hand helix turns counter-clockwise seen from the tip of `a`, as it rises along `a`. It is exact
(a curve on a cylinder, or on a cone for a taper), with one piece, `s1`. A cylindrical helix has the
length `turns · sqrt((2π r0)² + p²)`; a conical one, the integral of `|P'(φ)|`.

`E5008` when `r0` is zero or `r(φ)` reaches zero. A `hand=` other than `right` or `left` is `E2501`. `pitch=`, `turns=` and `height=` not positive, and a
`taper=` outside the range, are `E5001`.

## Sweeping along a curve

`sweep s from <profile> path=<curve>` takes a `curve3d`, a `helix` or a piece of a polyline
(`hose.s2`, `hose.b1`) as its path, besides a sketch. The rules of spec/features.md (`op=`, `body=`,
the profile's loops) are unchanged.

**The profile at the start.** Without `align=`, the profile must lie at the start of the path, in the
plane normal to the path there (within ε; `E5002` otherwise), as for any sweep. `align=start` moves it
there first: the rigid motion that takes the frame of the profile's plane (its origin, x and y;
spec/kernel.md) to the path's start frame. The start frame has its origin at the path's first point,
z along the path's tangent there, and x by the hole-frame rule; for a helix, x is the outward
direction from the axis, made normal to z (`x - (x · z) z`, normalized). `align=` takes only `start`;
another value is `E2501`, as for any enumerated argument.

**The frame along the path.** The profile is carried along the path by a moving frame `(T, U, V)`, `T`
the unit tangent, starting from the start frame (`U` = its x). It is **rotation-minimizing**: `U` and
`V` turn only as much as `T` makes them (`U' = -(T' · U) T`). On a leg the frame does not change;
around an arc it turns about the arc's axis by the arc's angle. These are exact, so a sweep along a
polyline is made of exact pieces (cylinders, planes and tori for circles and straight segments). Along a
spline an implementation follows the same law within ε. Along a **helix** the frame is instead the
helical one: `U` is the outward direction from the axis, made normal to `T`, so a profile keeps its
attitude to the axis (a screw motion for a cylindrical helix). A sweep along a sketch keeps the
rotation-minimizing frame (for a plane curve it is the frame of its normals).

The swept solid is the set of the profile's positions. Where it would cut through itself (a section
wider than twice the path's radius of curvature, a spring whose wire is thicker than its pitch), the
feature is `E5004`.

**Measures.** A section whose centroid lies on the path gives a solid of volume `A · L` (the
section's area by the path's length) and a side of area `P · L` (its perimeter); a round section of
radius `r` along a curve with unit tangents `T_0`, `T_1` at its ends has its centre of mass at
`(∫ C ds - (r² / 4)(T_1 - T_0)) / L`, `C` the path (Pappus's rules for curved paths). The conformance
cases use these.

## Names

A sweep along a path of one piece names its faces as before (spec/naming.md): `cap_start`,
`cap_end`, `side(<segment>)`. Along a polyline of several pieces, the face that profile segment `g`
makes along piece `q` is `side(<g>, <curve>.<q>)`, for example `tube.side(s.ring.outer, hose.b1)`.
Where the faces of one segment along consecutive pieces lie on one surface and meet (a straight
segment in the plane of a bend, along the legs on both sides), they are one face (spec/naming.md):
it is named by its first piece along the path, and the names of the later pieces are its aliases.
`side(<g>)` alone on such a sweep is `E3002`, listing the faces it could mean.

## Canonical form

`curve3d`: the kind, then `points`, `bend`, `through`, `start_tangent`, `end_tangent`. `helix`: `axis`,
`radius`, `start`, `pitch`, `turns`, `height`, `hand`, `taper`. `sweep` gains `align` after `guide`
(spec/canonical-form.md § Argument order table).

## Grammar (draft)

```ebnf
curve3d_stmt = "curve3d" , IDENT , ( "polyline" | "spline" ) , { arg } , [ suppress_clause ] ;
helix_stmt   = "helix" , IDENT , { arg } , [ suppress_clause ] ;
```

Both are part items, like `ref_geom_stmt`; `arg` is as in spec/grammar.ebnf.

## Versions

`curve3d` and `helix` are part-level keywords from format 0.2 (spec/versioning.md): under a `pardl 0.1`
header a statement starting with one is `E0103` (requires format 0.2), and the words may be declared
names there. `align=` and a curve as `path=` exist only with them.

## Not yet

Closed splines, splines with tangents at inner points, a variable pitch, and **modeled threads**
(a thread profile swept along a helix, the flag `modeled` on a thread; with #18) are not yet part of
the format.

## Conformance

`corpus/crv_*` and `corpus/hlx_*` (corpus/tools/gen_curves.py): tubes and a flat duct along a 3D
polyline with bends, a rod along a spline, springs (right and left hand, cylindrical and conical),
with closed-form volumes, areas, centres of mass and boxes; the published faces of a bend and of a
face that runs over several pieces; each curve's length under `curves`; and one invalid case per
diagnostic.
