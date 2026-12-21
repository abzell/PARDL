# Surfaces

Status: **normative** (format 0.2, #66, #67). Decisions: ADR 0061, ADR 0062.

A surface is a **sheet body**: faces joined at their edges that enclose no volume. Surfaces are made
from curves and faces, trimmed, extended and knit together, and turned into solids by knitting a
closed set or by thickening. A split line divides a face of a solid so that a later feature can act on
one piece. Blends join two faces with a stated continuity, and a fillet can be conic or curvature
continuous.

```
surface s1 offset of=[housing.side(h.c1)] distance=3 mm
surface s2 ruled from=[lo.c, hi.c]
surface s3 boundary u=[c1, c2] v=[c3, c4] continuity=[G1, G0, G0, G0] support=[base.cap_end]
surface s4 fill boundary=[e1, e2, e3] continuity=G0
trim    t1 surface=s3 with=[plane.XY] keep=side(+Z)
extend  e1 surface=s1 edges=[s1.edge(housing.cap_end)] distance=5 mm type=natural
knit    k1 surfaces=[s2, cap_lo, cap_hi] solid tolerance=0.01 mm
thicken th1 surface=s4 thickness=2.5 mm side=both
split_line sl1 face=body.side(s.r.bottom) with=w.l
blend   b1 between=[a.face, b.face] edges=[a.edge(top), b.edge(bottom)] continuity=[G2, G2] tangent_magnitude=[1.0, 1.0]
fillet  soft edges=[edge(box.cap_end & box.side(s.r.top))] r=5 mm continuity=G2 shape=0.5
```

## Statements

| Statement | Form | Section |
| --- | --- | --- |
| `surface` | `surface <name> offset of=[<face>, ...] distance=<length>` | § Offset |
| | `surface <name> ruled from=[<curve>, <curve>]` | § Ruled |
| | `surface <name> boundary u=[<curve>, <curve>] v=[<curve>, <curve>] [continuity=[...]] [support=[...]] [tangent_magnitude=<number>]` | § Boundary |
| | `surface <name> fill boundary=[<curve>, ...] [continuity=G0\|G1] [support=[...]] [tangent_magnitude=<number>]` | § Fill |
| `blend` | `blend <name> between=[<face>, <face>] edges=[<edge>, <edge>] [continuity=[<c>, <c>]] [tangent_magnitude=[<number>, <number>]]` | § Blends |
| `trim` | `trim <name> surface=<sheet> with=[<cutter>, ...] keep=side(<direction>)\|side_of(<point>)\|contains(<point>) [keep_input]` | § Trim |
| `extend` | `extend <name> surface=<sheet> edges=[<edge>, ...] distance=<length> [type=natural\|linear] [keep_input]` | § Extend |
| `knit` | `knit <name> surfaces=[<sheet>, ...] [solid] [tolerance=<length>] [keep_input]` | § Knit |
| `thicken` | `thicken <name> surface=<sheet> thickness=<length> [side=front\|back\|both] [keep_input]` | § Thicken |
| `split_line` | `split_line <name> face=<face> with=<curve, plane or sheet>` | § Split lines |
| `fillet` | `... [continuity=G1\|G2] [shape=<number>]` | § Conic and curvature-continuous fillets |

`surface` leaves the reserved words in format 0.2, and so do `boundary` and `fill`, which name two of
its constructions (spec/reserved.md). `blend`, `extend`, `knit`, `thicken` and `split_line` are
part-level keywords of format 0.2 (spec/versioning.md), all soft: they start a statement where a
statement starts and may still be declared as names. `trim` is the soft keyword of
spec/weldments.md: with `surface=` it is the trim of this chapter, with `members=` a weldment's. Under a
`pardl 0.1` header `surface`, `boundary` and `fill` stay reserved (`E0001`) and the other statements
are `E0103`; `continuity=` and `shape=` on `fillet` are `E5001`.

The continuity words `G0`, `G1` and `G2` are upper names (spec/lexical.md); a continuity is written
as one of them, and `continuity=` with one word where a list is taken stands for every side.

Lengths are positive unless a section says otherwise (`distance=` of an offset may be negative); a
value out of its range is `E5001` and the message names the range. Every argument a statement does
not take is `E5001`. ε is 1e-9 mm, the modeling tolerance τ (spec/units.md) where a section says so.

## Sheet bodies

Each `surface`, `blend`, `trim`, `extend` and `knit` starts a body named after the statement
(spec/bodies.md § Body names); a sheet body is a body like any other in its name scope, its order and
its ending. `thicken` and a `knit` with `solid` start a solid body.

- **Inputs.** `trim`, `extend`, `knit` and `thicken` end the sheet bodies they take (`surface=`,
  `surfaces=`), as a `boolean` ends its tools; with the flag `keep_input` the inputs stay as they were.
  A reference to an ended body is `E3001`.
- **What takes a sheet.** Sheets are the input of `trim`, `extend`, `knit` and `thicken`; their faces
  and edges are references like any other (a sketch plane on a planar sheet face, a `to=` of an
  extrusion, a cutter of `trim`, a `between=` of `blend`), and `split` and `to=` take a sheet whole
  (§ Sheets in other features). A solid feature with `body=` naming a sheet, a detail feature
  (`hole`, `fillet`, `chamfer`, `shell`, `draft`, `rib`) on a sheet's faces or edges, a pattern or
  mirror of a feature of this chapter, and a sheet in `boolean`, are `E8202`; so is a solid body
  where this chapter wants a sheet.
- **Normals.** Every sheet face has a normal, which each construction defines. Where a face's normal
  is wanted (a `side=` of `thicken`, a keep rule, a split's `above`), it is that one.
- **The part's result.** A sheet body has no volume. The part's volume, centre of mass and inertia
  are those of its solid bodies; its area is the sum over all bodies, each sheet face counted once;
  its box holds every body. A part whose bodies are all sheets has volume 0, and its centre of mass is
  the centroid of its area. Per body (spec/bodies.md § The part's result) a sheet reports its kind
  `sheet`, its area, the centroid of its area, its box and its counts of faces and free edges.

## Curves

The constructions read curves. A **curve** is a sketch line, arc, circle or spline, or an element of
one (a rectangle's side, spec/naming.md § Segment names), placed by its sketch's plane; a `curve3d`
(spec/curves.md), whole; or an edge, by its persistent name (`edge(a & b)`, a sheet's
`<sheet>.edge(...)`). Several edges that continue one another end to end form one curve when written
as one reference.

Each curve has a **direction** and is read by its **normalized arc length** t ∈ [0, 1]: C(t) is the
point at the fraction t of its length from its start.

- A sketch element runs from its start to its end as spec/sketch.md defines them; a circle starts at
  the point at angle 0 in the sketch's x direction and runs counterclockwise about the sketch's
  normal. A `curve3d` runs from its first point.
- An edge with two ends runs from the end that comes first when the ends' coordinates (x, y, z) in the
  part's frame, each rounded to 1e-6 mm, are compared in that order (spec/fillets.md). A closed edge
  starts at its point that comes first by that rule, and runs in the direction whose unit tangent
  there comes first by the same comparison of its components.
- Where a construction chains curves end to end, each later curve is read in the direction whose
  start meets the previous curve's end (§ Boundary, § Fill); where it pairs two curves, the second is
  read in the direction whose start is nearer to the first's start (§ Ruled, § Blends).

## Offset

`surface <name> offset of=[<face>, ...] distance=<length>` makes, for each face F of `of=` (faces of
one body, solid or sheet; `E3005` otherwise), the face

```
O(p) = p + d·n(p),   p ∈ F
```

with d the distance (positive along the normal, negative against it, 0 is `E5001`) and n(p) the
outward normal of a solid's face or the normal of a sheet's face. O's normal is n. A face of a plane
offsets to a plane, of a cylinder, cone, sphere or torus to the same kind with its radius changed by d
(the offset of a cylinder of radius r with outward normal is a cylinder of radius r + d). With κ a
principal curvature of F (positive where F bends toward n), a point where 1 − d·κ ≤ ε (the offset
would reach or pass a centre of curvature) is `E8203`.

The offsets of all faces form one sheet body: offsets that meet along the offsets of a common edge
(faces that meet tangentially) are joined there, within τ; elsewhere they stay apart, each with its
own free edges. Names: `<name>.face(<ID of F>)`; a free edge is `<name>.edge(<g>)` where `<g>` is the
ID of the other face at the source edge (`s1.edge(housing.cap_end)`), or the name of the source edge
when it is a free edge of a sheet.

## Ruled

`surface <name> ruled from=[A, B]` joins two curves by straight lines:

```
S(u, v) = (1 − v)·A(u) + v·B(u),   u, v ∈ [0, 1]
```

with A read in its direction and B in the direction whose start is nearer to A's start (§ Curves).
Both curves are open or both closed (`E8201`). For closed curves, B starts at its point nearest A's
start, and runs the way whose tangent there makes the smaller angle with A's tangent at its start.
Two circles of radii r₁ and r₂ on parallel planes about one axis make a frustum's side (a cylinder's
when r₁ = r₂). The normal is ∂S/∂u × ∂S/∂v, normalized; a point where it vanishes inside the face (the
curves cross) is `E8203`.

Names: the face `<name>.face`; the free edges `<name>.edge(<A>)` and `<name>.edge(<B>)` (the curves'
references as written), and for open curves `<name>.edge(start)` (u = 0) and `<name>.edge(end)`.

## Boundary

`surface <name> boundary u=[C₁, C₂] v=[C₃, C₄]` spans four curves that form a closed loop: C₁ and C₂
the sides v = 0 and v = 1, C₃ and C₄ the sides u = 0 and u = 1. C₁ is read in its direction; C₃ and C₄
start at C₁'s start and end respectively, and C₂ runs from C₃'s end to C₄'s end. The four corners
P₀₀ = C₁(0), P₁₀ = C₁(1), P₀₁ = C₂(0), P₁₁ = C₂(1) must each be met by both its curves within τ
(`E8201`, naming the corner).

**G0 (every side G0).** The bilinearly blended Coons patch:

```
S(u, v) = (1 − v)·C₁(u) + v·C₂(u) + (1 − u)·C₃(v) + u·C₄(v)
          − [(1 − u)(1 − v)·P₀₀ + u(1 − v)·P₁₀ + (1 − u)v·P₀₁ + uv·P₁₁]
```

**Continuity.** `continuity=[c₁, c₂, c₃, c₄]` gives G0 or G1 for the sides in the order C₁, C₂, C₃, C₄
(one value stands for all four; G2 is `E8207`: curvature-continuous joins are `blend`s). A G1 side
joins the face it lies on tangentially: the face that holds the curve when it is an edge of a face, or
else the face of `support=` that holds the curve within τ (`E8207` when none does). `support=` lists
faces; one that holds no G1 side is `E8207`. A patch passes through its curves, so at each end of a
G1 side its cross tangent is the neighbouring curve's: that curve must leave the corner in the face's
tangent plane, its tangent within 1e-3 deg of the plane (`E8207`, naming the corner). With a G1 side
the patch is the cubically blended Coons patch with Gregory's twists:

```
S = P_u + P_v − P_uv
P_u(u, v)  = H₀(u)·C₃(v) + H₁(u)·C₄(v) + H₂(u)·D₃(v) + H₃(u)·D₄(v)
P_v(u, v)  = H₀(v)·C₁(u) + H₁(v)·C₂(u) + H₂(v)·D₁(u) + H₃(v)·D₂(u)
P_uv(u, v) = Σᵢ Σⱼ Hᵢ(u)·Hⱼ(v)·Qᵢⱼ(u, v)
H₀(t) = 2t³ − 3t² + 1,  H₁(t) = −2t³ + 3t²,  H₂(t) = t³ − 2t² + t,  H₃(t) = t³ − t²
```

- **Cross derivatives.** Dₖ is the derivative across side k (∂S/∂v along C₁ and C₂, ∂S/∂u along C₃
  and C₄). On a G1 side, Dₖ = m·k̂, where k̂ is the unit vector in the tangent plane of the side's face,
  normal to the curve, pointing out of that face (its outward conormal), and m is
  `tangent_magnitude` (default 1, above 0) times the distance from the side's point to the point of
  the opposite side at the same parameter (|C₂(u) − C₁(u)| on C₁ and C₂; |C₄(v) − C₃(v)| on C₃ and
  C₄); on C₂ and C₄, which the patch reaches at parameter 1, Dₖ = −m·k̂. On a G0 side, Dₖ is the cross
  derivative of the G0 patch above along that side.
- **Corner data.** Qᵢⱼ for i, j ∈ {0, 1} are the corners (Q₀₀ = P₀₀, Q₁₀ = P₁₀, Q₀₁ = P₀₁, Q₁₁ = P₁₁);
  Q₂ⱼ and Qᵢ₂ the cross derivatives at the corners (Q₂₀ = D₃(0), Q₂₁ = D₃(1), Q₃₀ = D₄(0),
  Q₃₁ = D₄(1), Q₀₂ = D₁(0), Q₁₂ = D₁(1), Q₀₃ = D₂(0), Q₁₃ = D₂(1)); the twists Q₂₂, Q₃₂, Q₂₃, Q₃₃ are
  Gregory's, at the corner (a, b) ∈ {0, 1}² with distances s = |u − a| and w = |v − b|:
  `(s·∂D_u/∂v + w·∂D_v/∂u) / (s + w)`, where D_u is the cross derivative of the side u = a and D_v that
  of the side v = b, each differentiated along its own side at the corner. On the side v = b the twist
  is then the one D_u needs, on the side u = a the one D_v needs; at the corner itself its weight is 0.

The normal is ∂S/∂u × ∂S/∂v, normalized; a point where it vanishes inside the face is `E8203`. Names:
the face `<name>.face`; the free edges `<name>.edge(<Cₖ>)` with each curve's reference as written.

## Fill

`surface <name> fill boundary=[C₁, ..., Cₙ]` covers a closed loop of curves: C₁ read in its
direction, each next curve starting at the previous one's end, Cₙ ending at C₁'s start, each joint
within τ (`E8201`). One closed curve is a loop on its own.

- **Planar.** When the whole loop lies in one plane (within τ) and the continuity is G0, the fill is the
  region of the plane it encloses; its normal is the one about which the loop runs counterclockwise.
- **Four sides** (n = 4): the boundary patch of § Boundary with u = [C₁, C₃ reversed] and
  v = [C₄ reversed, C₂]: C₁ is the side v = 0, C₂ the side u = 1, C₃ the side v = 1, C₄ the side u = 0.
- **Three sides** (n = 3): the same patch with its side v = 1 collapsed into the corner C₂(1): C₁ is
  the side v = 0, C₂ the side u = 1, C₃ reversed the side u = 0, and the side v = 1 is the point
  P = C₂(1) (its cross derivative 0, its Gregory twists 0).
- Other loops (two curves, or more than four, unless planar) are `E8201`.

`continuity=` (G0 or G1, for every side) and `support=` act as in § Boundary; the collapsed side of a
three-sided fill is G0. Names: the face `<name>.face`; the free edges `<name>.edge(<Cₖ>)`.

## Blends

`blend <name> between=[F_a, F_b] edges=[E_a, E_b]` joins two faces that need not share an edge with
a surface that starts at the edge E_a of F_a and ends at the edge E_b of F_b. Each edge is an edge of
its face (`E8209`). E_a is read with F_a on its left seen from the side F_a's normal points to; E_b in
the direction whose start is nearer to E_a's start. A(u) and B(u) are the two edges by normalized arc
length.

```
S(u, v) = G₀(v)·A + G₁(v)·A_v + G₂(v)·A_vv + G₃(v)·B_vv + G₄(v)·B_v + G₅(v)·B
G₀ = 1 − 10v³ + 15v⁴ − 6v⁵      G₁ = v − 6v³ + 8v⁴ − 3v⁵      G₂ = (v² − 3v³ + 3v⁴ − v⁵) / 2
G₅ = 10v³ − 15v⁴ + 6v⁵          G₄ = −4v³ + 7v⁴ − 3v⁵         G₃ = (v³ − 2v⁴ + v⁵) / 2
```

the quintic Hermite interpolant of the position, first and second derivatives across each side.
`continuity=[c_a, c_b]` gives each side G0, G1 or G2 (default G2 for both), and
`tangent_magnitude=[μ_a, μ_b]` scales the derivatives (default 1, above 0). With m_a = μ_a·|B(u) −
A(u)|, k̂_a the outward conormal of F_a along E_a (§ Boundary), n_a F_a's normal and κ_a F_a's normal
curvature in the direction k̂_a (positive where the face bends toward n_a):

| Side a | A_v | A_vv |
| --- | --- | --- |
| G0 | B − A | 0 |
| G1 | m_a·k̂_a | 0 |
| G2 | m_a·k̂_a | m_a²·κ_a·n_a |

and the same for side b with B_v = −m_b·k̂_b (B − A for G0) and B_vv = m_b²·κ_b·n_b, so that the blend
continues F_b's normal section across E_b. The blend's normal is ±∂S/∂u × ∂S/∂v, normalized, with the
sign that agrees with F_a's normal along E_a; a point where it vanishes is `E8203`. Names: the face `<name>.face`, the free edges `<name>.edge(<E_a>)`,
`<name>.edge(<E_b>)`, `<name>.edge(start)` and `<name>.edge(end)`. The blend is a sheet; knit it with
sheets, or thicken it, to make it part of a solid.

## Continuity

A join is **G0** when the two faces meet, **G1** when their normals agree along the join, and **G2**
when, in addition, their normal curvatures across the join agree. A tool measures each join of a
`boundary`, `fill` or `blend` side with continuity G1 or G2, and each boundary of a round of a
`fillet` with `continuity=` (§ Conic and curvature-continuous fillets), at 101 points of the join
spaced evenly by arc length:

| Measure | At each point | Limit (T2) |
| --- | --- | --- |
| `gap_mm` | the distance between the two faces' boundaries | 1e-5 mm |
| `angle_deg` | the angle between the two faces' normal lines (0 to 90°) | 1e-3 deg (G1, G2) |
| `curvature_jump_per_mm` | the difference of the two faces' normal curvatures in the direction normal to the join, both taken with respect to the normal of the face the construction continues | 1e-4 /mm (G2) |

The result `continuity` gives, per feature, an object keyed by the join's name: the construction's own
free edge (`b1.edge(<E_a>)`, `s3.edge(<C₁>)`), or for a fillet `edge(<round> & <face>)`; for each, the
join's continuity (`G1` or `G2`) and the largest value of each measure that it calls for. The constructions above meet them exactly; an implementation that approximates
them must stay within the limits.

## Trim

`trim <name> surface=<sheet> with=[<cutter>, ...] keep=<rule>` cuts the sheet's faces where the
cutters cross them and keeps the pieces the rule selects. A cutter is a plane (a datum plane or a
planar face, taken as the whole plane), a sheet body or a solid body (its boundary). A cutter that
crosses no face of the sheet is `E8204`.

The **pieces** are the connected regions of the sheet's faces between the cuts. g is a piece's
centroid of area; for a cutter X, q_X(g) the point of X nearest g, and n_X its normal there (a solid's
outward normal, a plane's or a sheet's normal). The rules:

| Rule | Keeps |
| --- | --- |
| `keep=side(<direction>)` | the pieces with (g − q(g))·d > ε, where q is the point of all the cutters nearest g and d the direction |
| `keep=side_of(<point>)` | the pieces on the same side of every cutter as the point: sign((g − q_X(g))·n_X) = sign((p − q_X(p))·n_X) for each X |
| `keep=contains(<point>)` | the one piece nearest the point (its distance to the point the least) |

A piece whose test is within ε of 0, two pieces equally near the point (within ε), a point within ε of
a cutter, and a rule that keeps no piece or every piece, are `E8204`. Kept faces keep their IDs (two
pieces of one face are told apart by ordinal, spec/naming.md); the free edges a cutter makes are
`<name>.edge(<cutter>)`, with the cutter's reference as written; other edges keep their names.

## Extend

`extend <name> surface=<sheet> edges=[<edge>, ...] distance=<length>` lengthens the sheet across free
edges of it (an edge that is not a free edge of that sheet is `E8205`). For a point c of an edge, k̂ is
the face's outward conormal there (§ Boundary).

- **`type=linear`** adds to each edge the ruled strip `c + w·k̂(c)`, w ∈ [0, distance]. Each strip is a
  face `<name>.face(<edge>)`; its far edge takes the edge's name, its ends are
  `<name>.edge(<edge>, start)` and `<name>.edge(<edge>, end)`.
- **`type=natural`** (the default) continues the face's own surface: the face grows by the points of
  its surface within geodesic distance `distance` of the edge, reached by the geodesics that leave
  the edge along k̂. It takes faces that are planes, cylinders, cones, spheres or tori (`E8205`
  otherwise; `type=linear` takes any face). The face keeps its ID, the edge its name, and the new
  edges at the ends of the extension are named as for `linear`.

Edges of one face that meet at a corner are extended each on its own. Where two extensions overlap
(at a corner where the face's angle exceeds 180°), the plane through the corner that bisects the
angle between their k̂ cuts both, and each keeps the side its own edge leaves the corner on; the ends
cut there join and are no free edges.

## Knit

`knit <name> surfaces=[<sheet>, ...]` joins sheets along edges that coincide within `tolerance=`
(default τ, at least τ): two free edges coincide when each point of either lies within the tolerance
of the other. The joined edges are shared; the faces keep their IDs, the remaining free edges their
names. The sheets must join into one connected sheet (`E8206`, naming the sheets that stay apart).
A face whose normal disagrees with its neighbour's across a joined edge has its normal turned so
that the sheet's normals agree; the first sheet of `surfaces=` keeps its normals.

With the flag `solid` the knit sheet must have no free edge (`E8206`, naming the free edges), and the
result is the solid body it encloses, with outward normals.

## Thicken

`thicken <name> surface=<sheet> thickness=t side=front|back|both` makes the solid swept by each point
p of the sheet along its normal n(p):

| `side=` | The points |
| --- | --- |
| `front` (default) | p + s·n(p), s ∈ [0, t] |
| `back` | p + s·n(p), s ∈ [−t, 0] |
| `both` | p + s·n(p), s ∈ [−t/2, t/2] |

Where 1 − s·κ ≤ ε for a principal curvature κ and an s of the range (the sweep passes a centre of
curvature) it is `E8203`. Names: for each face F of the sheet, `<name>.front(<ID of F>)` (the offset
by the range's upper end) and `<name>.back(<ID of F>)`; for each free edge E, the ruled face along the
normals `<name>.side(<name of E>)`. For `front`, `<name>.back(...)` lies on the sheet, for `back`
`<name>.front(...)`.

## Split lines

`split_line <name> face=<face> with=<tool>` divides a face of a solid into pieces, so that a later
feature (a `draft`, a sketch, a reference) can take one of them; the body's shape does not change.
The tool is

- a curve of a sketch, projected onto the face along the sketch's normal: the cutting surface is the
  curve swept along that normal, with normal n_sketch × T (T the curve's tangent);
- a plane, or a sheet body: the cutting surface is it, with its normal.

The face is cut where the cutting surface crosses it; a tool that does not divide it is `E8208`. The
pieces on the side the cutting surface's normal points to are `<name>.above`, the others
`<name>.below`; several pieces on one side are told apart by ordinal. The face's former ID names all
the pieces, with ordinals (spec/naming.md § What later features do to IDs). The edges along the cut
are `edge(<name>.above & <name>.below)`.

## Sheets in other features

- **`to=` a sheet.** `extrude ... to=<sheet>` ends at the sheet's faces, as `to=` a face
  (spec/end-conditions.md § `to=` a face), every face of the sheet together being the target.
- **`split` by a sheet.** `split <name> body=<body> with=<sheet>` cuts a solid body by a sheet that
  crosses it completely (no free edge of the sheet inside the body, `E5004` otherwise): `<name>.above`
  holds the pieces on the side the sheet's normal points to, `<name>.below` the others. `with=` and
  `plane=` together, or neither, are `E5001`. The faces each half has on the sheet are `<name>.cut`.

## Conic and curvature-continuous fillets

`fillet` takes `continuity=G1|G2` (default G1) and `shape=ρ` (0 < ρ < 1) with a constant `r=` on
`edges=`, and on a face blend (`faces=` and `to=`, spec/fillets.md § Face blends); with a variable
radius or a full round they are `E5001`. With `shape=` or `continuity=G2`, each edge of `edges=` is a
straight edge between two planar faces (`E8207`: the round's cross-section is defined in the plane
normal to the edge).

In a plane normal to the edge, C is the point of the edge (of the line ℓ for a face blend), â and b̂
the unit directions from C along the two faces (into each face, away from the edge), φ the angle
between them, and the round touches the faces at T_a = C + d·â and T_b = C + d·b̂ with d = r / tan(φ/2),
where a circular round of radius r would touch them. The cross-section runs from T_a to T_b:

| `continuity=`, `shape=` | Cross-section |
| --- | --- |
| G1, no `shape=` | the circular arc of radius r (spec/features.md, spec/fillets.md) |
| G1, `shape=ρ` | the conic: the rational quadratic Bézier curve with control points T_a, C, T_b and weights 1, ρ/(1 − ρ), 1 |
| G2, `shape=ρ` (default 0.5) | the quartic Bézier curve with control points T_a, T_a + ρ·(C − T_a), C, T_b + ρ·(C − T_b), T_b |

The quartic leaves each face tangentially with zero curvature, as a plane has: its first three control
points lie on the line of one face, its last three on the other's. The round region is the region
between C, T_a, the cross-section and T_b; a convex edge loses it, a concave one gains it, along the
edge or the face blend's extent as for a circular round. Names are those of the circular round.
`continuity=` reports the joins of the round's face with the two faces (§ Continuity).

## Canonical form

| Statement | Order |
| --- | --- |
| `surface` | the construction word, of, distance, from, u, v, boundary, continuity, support, tangent_magnitude |
| `blend` | between, edges, continuity, tangent_magnitude |
| `trim` (with `surface=`) | surface, with, keep, then the flag `keep_input` |
| `extend` | surface, edges, distance, type, then `keep_input` |
| `knit` | surfaces, tolerance, then the flags `solid`, `keep_input` |
| `thicken` | surface, thickness, side, then `keep_input` |
| `split_line` | face, with |
| `fillet` | as spec/fillets.md, with continuity and shape after r |

## Diagnostics

| Code | Meaning |
| --- | --- |
| E8201 | curves that do not form what a construction needs: corners or joints of a loop that do not meet, an open and a closed curve in `ruled`, a fill loop of two curves or of more than four that is not planar |
| E8202 | a body of the wrong kind: a solid where a sheet is wanted, a sheet in a solid or detail feature, a pattern, mirror or `boolean` |
| E8203 | a degenerate construction: an offset or thickening that passes a centre of curvature, a patch or blend whose normal vanishes |
| E8204 | a trim that cannot decide: a cutter that crosses nothing, a piece or point on a cutter, a tie, a rule that keeps no piece or every piece |
| E8205 | an extension of an edge that is not a free edge of the sheet, or a natural extension of a face that is not a plane, cylinder, cone, sphere or torus |
| E8206 | sheets that a knit does not join into one, or a `solid` knit with free edges |
| E8207 | a continuity a construction does not take: G2 in `boundary` or `fill`, a G1 side without a face, a support that holds no G1 side, a neighbouring curve that leaves a G1 side's corner out of the face's tangent plane, a G1/G2 fillet on an edge that is not a straight edge between planar faces |
| E8208 | a split line whose tool does not divide the face |
| E8209 | a blend edge that is not an edge of its face |

## Conformance

`corpus/srf_*` (corpus/tools/gen_surfaces.py). Valid cases give the part's volume, area, centre of
mass and box, and per body (`bodies`) its kind and measures; blends and continuity fillets give
`continuity`. The constructions are evaluated from their formulas, and areas and volumes integrated by
Gauss–Legendre quadrature to 1e-11 relative, or taken in closed form. The gate, at T2: the offset of a
cylinder (`srf_offset_cylinder`, exact), a ruled frustum (`srf_ruled_frustum`), a boundary patch
over four arcs (`srf_boundary_arcs`), a three-sided fill (`srf_fill_three`), a knit solid and a
thickened sheet (`srf_knit_solid`, `srf_thicken`), and a split line used by a draft
(`srf_split_draft`); for #67 a block edge with a G2 fillet (`srf_g2_blend`), whose volume follows from
the quartic's area.
