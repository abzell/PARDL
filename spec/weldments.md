# Weldments

Status: **normative** (format 0.2, #65). Decisions: ADR 0060.

A weldment part is a frame of structural members, cut to length and welded: rolled sections and
hollow sections swept along the lines and arcs of a layout, their ends mitered, butted, trimmed or
coped, with gussets and end caps, and the welds that join them. Each piece is a body of the part; the
part keeps a **cut list**, the pieces a shop saws, grouped and counted, which a bill of materials
shows under the part.

```
part frame "Machine frame" {
  material "S235" density=7.85 g/cm^3
  weldment
  sketch outline on plane.XY {
    rect r corner=(0 mm, 0 mm) w=800 mm h=500 mm
  }
  curve3d leg polyline points=[(0 mm, 0 mm, 0 mm), (0 mm, 0 mm, -600 mm)]
  member rails profile="EN 10219 SHS 50x50x4" path=outline.r align=top_right
  member post profile="EN 10219 SHS 50x50x4" path=leg align=top_left
  trim t1 members=[post] to=rails.bottom
  gusset g1 between=[rails.bottom, post] size=80 mm thickness=6 mm chamfer=10 mm offset=-25 mm
  end_cap c1 member=post end=end thickness=4 mm
  weld w1 between=[post, rails.bottom] type=fillet size=4 mm all_around
}
```

## Statements

| Statement | Form | Section |
| --- | --- | --- |
| `weldment` | `weldment [profiles="<path>"]` | § The weldment |
| `member` | `member <name> profile="<designation>" path=<element or list> [align=...] [rotate=<angle>] [mirror]` | § Members |
| `corner` | `corner <name> members=[<segment>, <segment>] type=miter\|butt [through=<segment>] [gap=<length>]` | § Corners |
| `trim` | `trim <name> members=[<segment>, ...] to=<plane or segment> [type=plane\|cope] [gap=<length>]` | § Trims |
| `gusset` | `gusset <name> between=[<segment>, <segment>] size=<length> thickness=<length> [chamfer=<length>] [offset=<length>]` | § Gussets |
| `end_cap` | `end_cap <name> member=<segment> end=start\|end thickness=<length> [inset=<length>]` | § End caps |
| `weld` | `weld <name> between=[<body>, <body>] type=... ...` | § Welds |

`weldment` leaves the reserved words in format 0.2; with `member`, `trim`, `gusset`, `end_cap` and
`weld` it is a part-level keyword of format 0.2 (spec/versioning.md). `member`, `trim`, `gusset`,
`end_cap` and `weld` are soft keywords: they start a statement where a statement starts and may still
be declared as names.
`corner` is the soft keyword of spec/sheet-metal.md: in a weldment part it takes `members=`. Under a
`pardl 0.1` header `weldment` stays reserved (`E0001`).

Lengths are positive unless a section says otherwise (`gap=`, `offset=`, `chamfer=` and `inset=` may
be 0); a value out of its range is `E5001` and the message names the range. Every argument a statement
does not take is `E5001`.

## The weldment

```
weldment [profiles="<path>"]
```

The statement makes the part a **weldment part**. It has no name, may appear once (`E2303`) and must
come before the part's first feature (`E8101`). `profiles=` is the profile library its members take
their sections from, resolved like a library file (spec/library.md): by default the standard library's
`lib:std/profiles.toml`. Its bytes enter the part's source hash as the piece `profiles:<path>`
(spec/bundle.md § Source hash).

A weldment part takes, besides parameters, sketches, reference geometry, 3D curves, tags, connectors,
published geometry, `meta`, `material`, `pmi` and configurations:

- the statements of this chapter, in any order among themselves;
- after the last of them, `hole` and `extrude ... op=subtract` on its bodies, and `linear_pattern`,
  `circular_pattern` and `mirror` of those (spec/bodies.md says which body each acts on).

Any other feature, `new_body=`, a statement of this chapter after a hole or cut, and a statement of
this chapter in a part without `weldment` or before it, are `E8101`.

## Profiles

A **profile library** is a TOML file:

```toml
format = "0.2"

[profiles."EN 10219 SHS 50x50x4"]
family = "EN 10219 SHS"
standard = "EN 10219-2"
shape = "rect_tube"
h = "50 mm"
b = "50 mm"
t = "4 mm"
ro = "8 mm"
ri = "4 mm"
mass_per_length = "5.45 kg/m"
```

- `format` is `"0.2"`. The table `profiles` holds one table per profile, keyed by its
  **designation**, the string `profile=` names.
- `shape` is one of the shapes of § Shapes; the profile has exactly that shape's dimensions, each a
  string holding a length with its unit (spec/units.md). `family` and `standard` are strings.
- `mass_per_length` is the mass per length the standard lists (mass / length, `"13 lb/ft"`). It is
  information, not geometry: a tool may compare it with the section's area times the density, and the
  standard library's are within 2 % of the area times 7850 kg/m³.
- A missing or unreadable file, a file that breaks these rules (an unknown key, a missing dimension, a
  quantity of the wrong dimension, a dimension that breaks its shape's rule), and a designation the
  library does not hold are `E8102`; the message names the file and, for a designation, the nearest
  designations it holds.

The standard library (`library/std/profiles.toml`, spec/library.md) holds the European I sections
IPE, HEA and HEB and the parallel-flange channels UPE (EN 10365), equal angles (EN 10056-1), cold
formed square, rectangular and circular hollow sections (EN 10219-2) and hot finished square hollow
sections (EN 10210-2), and the American W shapes (ASTM A6) and square and rectangular HSS (ASTM
A500), in the sizes `library/std/README.md` lists, under designations such as `"IPE 100"`,
`"UPE 120"`, `"L 50x50x5"`, `"EN 10219 SHS 50x50x4"`, `"EN 10219 RHS 100x50x4"`,
`"EN 10219 CHS 48.3x3.2"`, `"EN 10210 SHS 50x50x4"`, `"W8x31"` and `"HSS4x4x1/4"`.

## Shapes

A section lies in its own (u, v) plane, with its origin at the centre of its bounding box. Its
boundary is made of lines and circular arcs: an outer loop and, for tubes, an inner loop. Its faces'
**roles** name the boundary's pieces in order, counterclockwise from the first.

| `shape` | Dimensions | Section | Roles |
| --- | --- | --- | --- |
| `i` | `h` depth, `b` flange width, `tw` web, `tf` flange thickness, `r` root radius | two flanges b × tf at v = ±(h/2 − tf/2), a web tw wide between them, centred on u = 0, and four root fillets of radius r between web and flanges | `bottom`, `bottom_right`, `inner_bottom_right`, `root_bottom_right`, `web_right`, `root_top_right`, `inner_top_right`, `top_right`, `top`, `top_left`, `inner_top_left`, `root_top_left`, `web_left`, `root_bottom_left`, `inner_bottom_left`, `bottom_left` |
| `channel` | as `i` | the web at the left (u from −b/2 to −b/2 + tw), flanges b × tf, parallel, and two root fillets of radius r | `bottom`, `bottom_right`, `inner_bottom`, `root_bottom`, `web`, `root_top`, `inner_top`, `top_right`, `top`, `back` |
| `angle` | `a` the vertical leg, `b` the horizontal leg, `t` thickness, `r1` root radius, `r2` toe radius | the vertical leg at the left and the horizontal leg at the bottom, the root rounded by r1 and the inner corners of both toes by r2 | `bottom`, `end_bottom`, `toe_bottom`, `inner_bottom`, `root`, `inner_left`, `toe_left`, `end_left`, `left` |
| `rect_tube` | `h` height, `b` width, `t` wall, `ro` outer and `ri` inner corner radius | a b × h rectangle with corners rounded by ro, less a (b − 2t) × (h − 2t) rectangle with corners rounded by ri | `bottom`, `bottom_right`, `right`, `top_right`, `top`, `top_left`, `left`, `bottom_left`; the same after `inner_` for the inner loop |
| `round_tube` | `d` outer diameter, `t` wall | a ring | `outer`, `inner` |

A role whose piece has zero length (a radius of 0) names no face. The rules: every dimension positive
except radii (≥ 0); `i` and `channel`: 2 tf + 2 r < h and tw + 2 r < b (`i`: (b − tw)/2 > r); `angle`:
t + r1 < a, b and r2 ≤ t; `rect_tube`: 2 t < b, h, ro ≤ b/2, h/2, ri ≤ ro and ri ≤ (b − 2t)/2,
(h − 2t)/2; `round_tube`: 2 t < d. The areas are

    i:          A = b h − (b − tw)(h − 2 tf) + (4 − π) r²
    channel:    A = b h − (b − tw)(h − 2 tf) + (2 − π/2) r²
    angle:      A = t (a + b − t) + (1 − π/4)(r1² − 2 r2²)
    rect_tube:  A = b h − (4 − π) ro² − ((b − 2t)(h − 2t) − (4 − π) ri²)
    round_tube: A = π/4 (d² − (d − 2t)²)

The **support** of a placed section in a direction w normal to its path is the largest value of
(p − a) · w over its points p, a the point of the path: how far its material reaches from the path
toward w.

## Members

```
member <name> profile="<designation>" path=<element or list> [align=<anchor>] [rotate=<angle>] [mirror]
```

**The path.** `path=` is one element or a list of them, each:

- a `line` or `arc` of a sketch, or a segment of another sketch entity (`s.r.top`, `s.p.e2`); an
  entity of several segments (`s.r`, a polygon) stands for its segments in their order;
- a `curve3d` polyline (its pieces in order, spec/curves.md) or one piece of one (`leg.s1`, `leg.b1`).

The elements of one member come from one sketch, or are pieces of one curve. Each element is a
**segment** of the member: straight or circular. In order, each must share an end point with the next
(within ε); the member's path runs from the first element's end that the second does not share (a
member of one element runs from its own start). Where the last element ends at the first's start,
the path is **closed**. Anything else (an entity of another kind, a spline or helix, a gap, a branch)
is `E8103`, naming the element.

**Bodies.** Each segment is one body, named `<member>.<n>` with n the last part of the element's
name (`rails.top` for `s.r.top`, `post.s1` for `leg.s1`, `post.leg` for a curve `leg` of one piece).
A **segment reference** is that body's name,
or the member's name for a member of one segment.

**The frame.** Along the path the section is carried by a frame (x, y, t): t the path's unit tangent
in the path's direction, y and x normal to it. At the start of a sketch's path y is the sketch's
normal; at the start of a curve's, y is the component of +Z normal to t, normalized (+Y when t is
parallel to Z within 1e-9); x = y × t. The frame is then rotation-minimizing along the path
(spec/curves.md § Sweeping along a curve): fixed along a line, turned about the arc's axis along an
arc. For a sketch, y stays the sketch's normal and x points to the left of the path seen from it.

**Placement.** The section's point (u, v) lies at

    p = a + q_u x + q_v y,    q = R(rotate) · M · ((u, v) − k)

with a the path's point, k the **anchor** given by `align=`, M the reflection u → −u with `mirror`
(else the identity) and R a rotation by `rotate=` (default 0 deg) counterclockwise from x toward y.
`align=centroid` (the default) is the section's centroid; `center`, `top`, `bottom`, `left`, `right`,
`top_left`, `top_right`, `bottom_left` and `bottom_right` are the centre, the middles of the sides and
the corners of its bounding box (u to the right, v up).

**The solid.** A segment's body is the section swept along the segment, between its two **end
planes**: the part of the infinite prism (straight) or of the full ring about the arc's axis (circular)
between them, on the side of each toward the segment. Where the path's ends are free, the end planes
are normal to the path (**square**). Where two segments of one member meet, they meet in a miter
(§ Corners) with no gap. `corner` and `trim` change the end planes; the bodies are built after the
last statement of this chapter, from the end planes the statements leave, each later statement
replacing what an earlier one set at the same end.

An arc's end planes are always normal to the path: at an arc's end only a free end, or a joint with a
segment tangent to it (where the miter plane is the normal plane), is taken. A `corner`, a trim or a
gusset that would change an arc's end, and a joint of a member at an arc's end that is not tangent,
are `E8105`.

**Measures.** For a straight body with unit tangent t, let s₀(p) and s₁(p) be where the start and end
planes cross the line through the section's point p along t. Every point of the section must have
s₀(p) < s₁(p) (`E8109`, naming the body, reported on the statement that last set one of its end
planes: the end cuts meet inside the section, or leave nothing). The
body's volume is A (s₁(c) − s₀(c)), c the section's centroid, less what copes take, and its **cut
length** its extent along t, from long point to long point: the largest s₁ less the smallest s₀ over
the section, where a coped end counts from the body's nearest point to the cope's plane. A circular body of angle θ
about an axis at distance R_c from the centroid has volume A θ R_c; its cut length is R θ, R the
path's radius.

**Faces.** A body's faces are `<member>.<role>(<element>)` for each role of § Shapes (`rails.top(s.r.top)`),
`<member>.start(<element>)` and `<member>.end(<element>)` for its end faces, with `<element>` the
segment's element as a path name (`s.r.top`, `leg.s1`). A cope's faces are `<trim>.cope`.

## Corners

```
corner <name> members=[<A>, <B>] type=miter|butt [through=<segment>] [gap=<length>]
```

`members=` names two segments, of one member or of two, with an end in common: the point P (within
ε; `E8105` if they share no end). From P, d_A and d_B are the unit directions into each segment.

- **`miter`.** Both segments are cut by the plane through P normal to n = (d_A − d_B)/|d_A − d_B|: A
  keeps (x − P) · n ≥ g/2 and B keeps (x − P) · n ≤ −g/2, g the `gap=` (default 0). Segments that
  fold back (d_A = d_B within 1e-9) are `E8105`.
- **`butt`.** The segments are straight and perpendicular (|d_A · d_B| ≤ 1e-9, else `E8105`).
  `through=` names the one that runs through, T (default A; another segment is `E5001`); the other is
  B. T's end at P moves out to the plane normal to d_T through P − e d_T, e the support of B's section
  in −d_T, so that T covers B's end. B's end moves to the plane normal to d_B through
  P + (h + g) d_B, h the support of T's section in d_B, so that B stops at T's face, g from it.

## Trims

```
trim <name> members=[<segment>, ...] to=<plane or segment> [type=plane|cope] [gap=<length>]
```

A trim cuts or extends one end of each segment of `members=` to a target: a plane (a datum plane,
`plane.XY`, a planar face; spec/features.md) or a straight segment T of another member. The end it
acts on is the one nearer the target (by the distance from the end's path point to the plane, or to
T's line); a tie within ε is `E8106`. d is the unit direction from that end into the segment.

- **To a plane** with unit normal m through Q: the end's plane becomes the target plane moved toward
  the segment by g (`gap=`, default 0), keeping the side that holds the segment's other end. A plane
  parallel to the segment (|d · m| ≤ 1e-9) is `E8106`.
- **To a segment** T with unit tangent t_T through A_T: n = d − (d · t_T) t_T, normalized; a segment
  parallel to T (|n| ≤ 1e-9 before normalizing) is `E8106`. With `type=plane` (the default) the end
  plane becomes the plane normal to n at distance h + g from T's line, h the support of T's section
  in n: the segment keeps (x − A_T) · n ≥ h + g, so that it stops at T's face. With `type=cope` the
  end plane becomes the plane through T's line normal to n, (x − A_T) · n ≥ 0, and T's **outer prism**,
  the infinite prism along T's line of the region inside the outer loop of T's placed section, is
  taken from the body: the segment's end fits around T. `gap=` with `type=cope` is `E5001`.

The target must be a straight segment or a plane (`E8104`). A trim extends as well as cuts: the end
plane moves wherever the target puts it.

## Gussets

```
gusset <name> between=[<S1>, <S2>] size=<length> thickness=<length> [chamfer=<length>] [offset=<length>]
```

A gusset is a triangular plate in the inner corner of two straight, perpendicular segments whose
lines meet at a point P (within ε; `E8107` otherwise). d₁ and d₂ are the unit directions from P along
each segment toward its end farther from P (a tie is `E8107`). With h₁ the support of S1's section in
d₂ and h₂ the support of S2's in d₁, the plate's corner is Q = P + h₂ d₁ + h₁ d₂, on both members'
faces. In the plane through P spanned by d₁ and d₂, its outline is the triangle Q, Q + size d₁,
Q + size d₂, less the triangle Q, Q + c d₁, Q + c d₂ with c the `chamfer=` (default 0; c < size). The
plate is `thickness` thick, centred on the plane moved by `offset=` (default 0) along n = d₁ × d₂. Its
volume is thickness (size² − c²)/2. It is a body named `<name>`, with the faces `<name>.face_a` (at
−n), `<name>.face_b`, `<name>.side1` (along d₁, on S1), `<name>.side2`, `<name>.hypotenuse` and, with a
chamfer, `<name>.chamfer`.

## End caps

```
end_cap <name> member=<segment> end=start|end thickness=<length> [inset=<length>]
```

An end cap closes the end of a segment with a plate. The end must be square (`E8108`). The plate's
outline is the outer loop of the segment's placed section, moved inward by `inset=` (default 0): for
a `round_tube` a circle of diameter d − 2 inset, for a `rect_tube` the rectangle (b − 2 inset) ×
(h − 2 inset) with corners rounded by ro − inset (sharp where that is 0 or less); `inset=` must be
less than t (`E8108`), and above 0 only on tubes (`E8108`). The plate lies outside the end, `thickness`
thick, against the end plane. It is a body named `<name>`, with the faces `<name>.inner` (on the end),
`<name>.outer` and `<name>.side(<role>)` for each role of the section's outer loop.

## Welds

```
weld <name> between=[<body>, <body>] type=fillet|butt|plug|spot ...
```

A weld in a weldment part is the weld of spec/assembly.md § Welds between two bodies of the part:
the same arguments and rules, the same common edges, welded length and bead, with bodies in the place
of instances: `between=` names two bodies, by their names or by segment references (a name that is no
body is `E3001`; two bodies without a common edge are `E8110`). It
comes after the bodies it joins. A bead is a body named `<name>`: it counts in the part's volume and
mass, and is not in the cut list. Every weld is a row of the part's **weld table**, with the fields of
spec/assembly.md § The weld table, `between` the two bodies' names.

## The cut list

The **cut list** is part of a weldment part's result: its pieces, grouped. Every body made by a
member, gusset or end cap is a **piece** (not beads), with:

| Field | Value |
| --- | --- |
| `kind` | `member`, `gusset` or `end_cap` |
| `description` | the profile's designation for a member, `gusset` or `end cap` |
| `profile` | the designation (an end cap: its member's), or `null` for a gusset |
| `length_mm` | a member's cut length, or `null` |
| `angles_deg` | a straight member's end cuts: for each end, the angle between t and the end plane's normal (a cope's plane), from 0 to 90 deg (0 for a square end), the larger first; `[0, 0]` for a circular member; `null` otherwise |
| `radius_mm` | a circular member's path radius R, or `null` |
| `thickness_mm` | a gusset's or end cap's thickness, or `null` |
| `size_mm`, `chamfer_mm` | a gusset's size and chamfer, or `null` |
| `inset_mm` | an end cap's inset, or `null` |
| `mass_kg` | the density times the body's volume (holes and cuts included), or `null` without a density |

Pieces whose fields are equal (lengths within 1e-6 mm, angles within 1e-9 deg, masses within 1e-9
relative) form one line of the cut list, which adds `quantity`, the number of its pieces, and
`bodies`, their names in the part's body order; `mass_kg` is one piece's. Lines are ordered by their
first body. A member's cut length may be checked against `mass_per_length` from the library.

**In a bill of materials** (spec/assembly.md § BOM) the line of a weldment part has the cut list's
lines as its **children**: each a line with the parent's `kind` (`made`), `file`, `config`,
`overrides` and `mirrored`, `machined` `[]`, `number`, `revision`, `vendor` and `vendor_number`
`null`, the part's `material`, the cut list line's `description`, `quantity` (per one weldment) and
`mass_kg`, and `length_mm` its cut length (`null` for a gusset or end cap). Item numbers count from
1 in the cut list's order. In a flat BOM a weldment part's line is dissolved into these lines, each
keyed by the parent's key and its position in the cut list. The weldment part's own `mass_kg` is the
part's mass: its pieces and its beads.

## Diagnostics

| Code | Meaning |
| --- | --- |
| E8101 | a statement a weldment part does not take, a statement of this chapter after a hole or cut, or one without or before `weldment` |
| E8102 | a profile library that cannot be read or breaks its rules, or a designation it does not hold |
| E8103 | a member path that is not a chain of lines and arcs of one sketch or one polyline curve |
| E8104 | a reference that is not the segment or plane its argument needs |
| E8105 | a corner whose segments do not meet as its type requires, or an end of an arc that would not be normal to the path |
| E8106 | a trim whose end or target cannot be found: a tie, a segment parallel to its target |
| E8107 | a gusset whose segments are not straight, perpendicular and meeting |
| E8108 | an end cap on an end that is not square, or an inset that does not fit |
| E8109 | a body whose end cuts meet inside its section |
| E8110 | a weld between two bodies without a common edge |

## Conformance

`corpus/wm_*` (corpus/tools/gen_weldments.py). Valid cases give, besides the part's volume, area,
centre of mass and box, `cut_list` and, with welds, `welds` in `expected.json` (corpus/README.md
§ Weldments); `wm_bom` gives an assembly's BOM with a weldment part, indented and flat. Cut lengths
are compared to 1e-6 mm, angles to 1e-9 deg and masses to 1e-9 relative. The gate: `wm_frame`, a frame
of square hollow sections with mitered corners, whose cut lengths and masses are closed forms.
