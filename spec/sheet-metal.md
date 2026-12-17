# Sheet metal

Status: **normative** (format 0.2, #62, #63, #64). Decisions: ADR 0059.

A sheet-metal part is a plate of constant thickness, cut flat and folded. Its features are those a
press brake and a punch make: flanges, bends, hems and jogs, reliefs and corners, holes and cut-outs
through the sheet, and formed shapes. The part keeps the **sheet model** alongside its solid: the
flat **blank** it is folded from, so that the flat pattern, what a laser cuts, follows from the part
exactly.

```
part guard "Cylinder guard" {
  sheet_metal thickness=2 mm bend_radius=2 mm k_factor=0.44 relief_w=2 mm relief_d=1 mm
  sketch s on plane.XY {
    rect r corner=(0 mm, 0 mm) w=200 mm h=120 mm
  }
  flange base from s.r
  edge_flange f1 edge=base.side(s.r.top) length=30 mm
  edge_flange f2 edge=base.side(s.r.right) length=30 mm position=material_inside trim_start=5 mm trim_end=5 mm
  hem h1 edge=f1.tip type=closed length=8 mm
  corner c1 flanges=[f1, f2] type=square
  hole vent on=base.face_b at=(100 mm, 60 mm) d=20 mm
  flat_pattern fp fixed=base.face_a
}
```

## Statements

| Statement | Form | Section |
| --- | --- | --- |
| `sheet_metal` | `sheet_metal thickness=... bend_radius=... [k_factor=...] [bend_table="<path>"] [relief=...] [relief_w=...] [relief_d=...] [corner_relief_size=...]` | § The sheet |
| `flange` | `flange <name> from <profile> [flip]`, or `from <open chain> width=... [radius=...] [k_factor=...] [flip]` | § Base flange, § Contour flange |
| `edge_flange` | `edge_flange <name> edge=<side> length=... ...` | § Edge flanges |
| `miter_flange` | `miter_flange <name> edges=[<side>, ...] length=... ...` | § Miter flanges |
| `bend` | `bend <name> line=<sketch line> angle=... ...` | § Sketched bends |
| `jog` | `jog <name> line=<sketch line> offset=... ...` | § Jogs |
| `hem` | `hem <name> edge=<side> type=closed\|open\|teardrop\|rolled ...` | § Hems |
| `corner` | `corner <name> flanges=[<f1>, <f2>] type=...` | § Corners |
| `form` | `form <name> tool="<path>" on=<face> at=(x, y) [angle=...]` | § Forming tools |
| `flat_pattern` | `flat_pattern <name> fixed=<face> [orient=min_area \| x_along=<side>] [grain=x\|y]` | § Flat pattern |

`sheet_metal`, `flange`, `bend` and `flat_pattern` leave the reserved words in format 0.2; with
`edge_flange`, `miter_flange`, `jog`, `hem`, `corner` and `form` they are part-level keywords of format
0.2 (spec/versioning.md). `corner` is a soft keyword (spec/versioning.md): it may still be declared
as a name. Under a `pardl 0.1` header the four reserved words stay reserved (`E0001`).

Lengths are positive and angles lie in (0 deg, 180 deg) unless a section says otherwise; a value out
of its range is `E5001` and the message names the range. Every argument a statement does not take is
`E5001`.

## The sheet

```
sheet_metal thickness=<length> bend_radius=<length> [k_factor=<number>] [bend_table="<path>"]
            [relief=rectangular|obround|tear] [relief_w=<length>] [relief_d=<length>]
            [corner_relief_size=<length>]
```

The statement makes the part a **sheet-metal part**. It has no name, may appear once (`E2303`) and
must come before the part's first solid or sheet-metal feature (`E8001`). Its arguments are the part's
defaults:

| Argument | Meaning | Default |
| --- | --- | --- |
| `thickness=` | the sheet's thickness t | required |
| `bend_radius=` | the inner radius R of bends | required, ≥ 0 |
| `k_factor=` | K, the neutral layer's place in the thickness, 0 ≤ K ≤ 1 | 0.5 |
| `bend_table=` | a bend table (§ Bend tables), resolved like a part file (spec/assembly.md § Files and bundles) | none |
| `relief=` | the kind of bend relief (§ Bend reliefs) | `rectangular` |
| `relief_w=`, `relief_d=` | the relief's width and how far it reaches past the bend | t, t |
| `corner_relief_size=` | the size of a corner relief (§ Corners) | R + t |

A sheet-metal part has one body, `main`. It takes, besides parameters, sketches, reference geometry,
tags, connectors, published geometry, `meta`, `material`, `pmi` and configurations, only:

- the statements of this chapter;
- `hole` with `on=` a face of a flat region, `at=` and `d=`, and nothing else: a through hole
  (§ Holes and cuts);
- `extrude <name> from <profile> op=subtract through_all` with the profile's sketch on a face of a
  flat region: a cut (§ Holes and cuts);
- `linear_pattern`, `circular_pattern` and `mirror` of such holes and cuts.

Any other feature, `body=` or `new_body=`, is `E8001`; so is a statement of this chapter in a part
without `sheet_metal`, or before it.

## The sheet model

The part is described by its **blank**: a flat plate in a plane of its own, between z = 0 (the side
**face_a**) and z = t (the side **face_b**), cut into **pieces**:

- **flat regions**: plane regions bounded by loops of lines and circular arcs, an outer loop and
  holes, the same on both sides of the plate except at a miter (§ Miter flanges);
- **bend zones**: rectangles across a bend, w × BA, w the bend's width along its line and BA its
  allowance (§ Bend allowance).

Each piece has a **fold**: the rigid motion that takes it from the blank to its place in the part.
The part's solid is the union of the folded pieces: a flat region is its region swept through the
thickness; a bend zone of a bend with radius R and angle θ is the sector between the cylinders of
radius R and R + t about the bend's axis, θ wide, w long. Every rule below says what a feature does
to the blank and to the folds; the solid and the flat pattern follow.

The two sides of the sheet are kept through every bend: face_a of a flange continues face_a of the
region it is bent from. On a piece, **n** is the direction from face_a to face_b.

**Folding.** A bend joins a parent region to a child piece along the bend's **tangent line** on the
parent, a segment of length w in the blank; the zone reaches from it a distance BA along m, the
direction in the blank pointing away from the parent. The bend folds **up** (toward +n of the parent)
or **down**. Its axis is parallel to the tangent line, at height t + R above it (up) or R below it
(down), and its inner cylinder (radius R) lies on face_b's side for an up bend and on face_a's for a
down one. A point p of the blank beyond the zone is folded by the parent's fold after

```
fold(p) = rotation about the axis by θ, toward n (up) or toward -n (down), of (p - BA m)
```

so that the zone's far edge lands where the bend ends, and every piece beyond it is turned with it.
The bend zone itself is the sector swept from its tangent line.

**Invariants.** Pieces meet only along tangent lines, and folded pieces do not overlap: the volume of
the union equals the sum of the pieces' volumes (`E8003` otherwise, reported on the feature that
makes the overlap; the message names the two pieces). The **volume** of the part is the sum of
t × area over the flat regions (at a miter, the volume of the region between its two sides), of
θ/2 ((R + t)² − R²) w over the bends, and of what forming tools add and remove.

## Bend allowance

The **bend allowance** BA is the length of a bend zone in the blank: the length of the neutral
layer, at K t from the bend's inner face,

    BA = θ (R + K t)        (θ in radians)

The **outside setback** is OSSB = (R + t) tan(θ / 2) and the **bend deduction** BD = 2 OSSB − BA (for
θ < 180 deg). A bend takes R from its own `radius=`, else the part's `bend_radius`; its BA from:

1. the bend's own `k_factor=`, if given;
2. otherwise the part's bend table, if it has one;
3. otherwise the part's `k_factor`.

**Bend tables.** A bend table is a TOML file:

```toml
format = "0.2"
kind = "allowance"            # or "deduction"

[[bend]]
thickness = "1.5 mm"
radius = "2 mm"
angles = ["30 deg", "60 deg", "90 deg", "120 deg"]
values = ["1.3 mm", "2.6 mm", "3.9 mm", "5.3 mm"]
```

- `format` is `"0.2"`. Each `[[bend]]` row is one thickness and inner radius (lengths), with
  `angles`, strictly increasing angles in (0 deg, 360 deg), and `values`, one length per angle: the
  BA (`kind = "allowance"`) or the BD (`kind = "deduction"`, angles below 180 deg) of a bend of that
  angle. Quantities are strings with units, as in the material library (spec/materials.md).
- A bend uses the row whose thickness is the part's and whose radius is the bend's, each within 1e-6
  mm. Its value is interpolated linearly in the angle between the two listed angles around θ, or is
  the listed value at a listed angle (within 1e-9 deg). A table value of BD gives BA = 2 OSSB − BD.
- The bytes of the bend table and the source hash of each forming tool enter the part's source hash
  (spec/bundle.md § Source hash).
- A file that is missing, is not TOML, or breaks these rules (an unknown key, a wrong `format` or
  `kind`, a quantity of the wrong dimension, lists of different lengths, angles not increasing), a
  bend with no row, or an angle outside its row is `E8007`; the message names the file and, for a row
  or an angle, the thickness, the radius and the row's range.

## Base flange

```
flange <name> from <profile> [flip]
```

With a profile of closed loops (spec/features.md § Profiles) the flange is the sheet's first region:
the profile is face_a, and the sheet lies on the side of the sketch's normal (with `flip`, on the
other side). The blank's frame is the sketch's: x and y are the sketch's x and y, z the sketch's
normal (with `flip`, y and z are reversed, so that the blank is the sketch seen from below). A part has
one `flange` (`E8001` for a second).

The **outline**'s segments are the profile's, each loop counterclockwise seen from +n, holes
clockwise. Its faces: `<name>.face_a`, `<name>.face_b`, and `<name>.side(<segment>)` for the face
through the thickness along each segment (the segment names of spec/naming.md: `s.r.top`, `s.c`).

## Contour flange

```
flange <name> from <open chain> width=<length> [radius=<length>] [k_factor=<number>] [flip]
```

With an open chain of lines (one or more `line` entities of one sketch, end to end: spec/features.md
§ Profiles; any other entity is `E5005`) the chain is the trace of face_a, the sheet lies to the left
of the chain seen from the sketch's normal (with `flip`, to the right), and the flange is `width`
deep along the sketch's normal. The chain's **start** is the free end that belongs to the entity
declared first in the sketch.

At each corner the chain turns by θ, the angle between the two lines' directions (0 < θ < 180 deg); the
corner becomes a bend of radius R, up where the chain turns toward the material and down where it
turns away. The lines are face_a's virtual sharps, so each line loses a **setback** at each corner,
(R + t) tan(θ/2) where face_a is outside the bend (up) and R tan(θ/2) where it is inside (down). The
flat that is left must be longer than 0 (`E8004`, naming the line).

The blank is laid out along the chain: its x axis runs along the first line from the chain's start,
its y axis against the sketch normal (with `flip`, along it), so that the width runs from y = 0 at the
sketch plane to y = −width, and its z axis toward the material,
and each flat follows the previous one after its bend's BA. Faces:

| Face | Role |
| --- | --- |
| a flat's face_a and face_b | `face_a(<line>)`, `face_b(<line>)` |
| the bend at the k-th corner (1 from the start) | `bend<k>.inner`, `bend<k>.outer` |
| the faces at the width's ends | `cap_start` (on the sketch plane), `cap_end` |
| the ends of the chain | `end_start`, `end_end` |

## Edge flanges

```
edge_flange <name> edge=<side> length=<length> [angle=<angle>] [direction=up|down]
            [position=bend_outside|material_inside|material_outside]
            [length_ref=outer_virtual_sharp|inner_virtual_sharp|tangent]
            [radius=<length>] [k_factor=<number>] [trim_start=<length>] [trim_end=<length>]
            [relief=rectangular|obround|tear] [relief_w=<length>] [relief_d=<length>]
```

`edge=` is a **side**: a planar face through the thickness that lies along one whole straight segment
of a flat region's outer loop, which carries no other bend (`E8002` for anything else, and for a side
that several regions share). The segment runs from p0 to p1 counterclockwise seen from +n; L is its
length, d its direction and m its outward normal in the blank.

The flange is a bend of `angle=` θ (default 90 deg), up by default, and a rectangular **wall** after
it:

- **Span.** The bend runs along the segment from `trim_start` after p0 to `trim_end` before p1 (both
  default 0, and leaving a width above 0).
- **Position.** The tangent line lies inside the region by the **cut-back** c: 0 for `bend_outside`
  (default: the bend starts on the edge), (R + t) tan(θ/2) for `material_inside` (the outer virtual
  sharp lies on the edge: at 90 deg the wall's outer face is flush with it), R tan(θ/2) for
  `material_outside` (the inner virtual sharp lies on the edge). The region loses the rectangle
  between the edge and the tangent line along the span, and the reliefs beside it (§ Bend reliefs).
- **Length.** `length` is measured from the outer virtual sharp (default), the inner virtual sharp
  or the tangent line, so that the wall is `length` − (R + t) tan(θ/2), `length` − R tan(θ/2) or
  `length` long. It must be longer than 0 (`E8004`).

In the blank the bend zone lies beyond the tangent line along m, and the wall beyond the zone, as wide
as the span. Faces: the bend's `<name>.inner` and `<name>.outer`; the wall's `<name>.face_a`,
`<name>.face_b`, `<name>.tip` (its free end), `<name>.side_start` and `<name>.side_end` (at the span's
ends, with the bend's faces there); `<name>.relief_start`, `<name>.relief_end` (the reliefs' faces).
Where faces lie on one plane and meet, they are one face (spec/naming.md § What later features do to
IDs): a bend's end with the region's side beside it, for example.

### Bend reliefs

With a cut-back (c > 0) the region keeps its material beside the span, so a relief is cut at each
end of the span that lies inside the edge (a trim above 0). Its kind and size are the flange's
`relief=`, `relief_w=` and `relief_d=` (defaults: the part's):

| `relief=` | The region loses, beside the span, `relief_w` wide |
| --- | --- |
| `rectangular` | a rectangle from the edge to `relief_d` past the tangent line |
| `obround` | the same rectangle with its far end rounded by a half circle of diameter `relief_w` (`relief_d` ≥ `relief_w` / 2) |
| `tear` | a rectangle from the edge to the tangent line |

The relief must lie within the edge: a trim of at least `relief_w`. At an end of the span without a
trim, the region's corner must be 90 deg and its side there longer than c: that side is shortened
by c and no relief is cut. Anything else, and a relief or cut-back that does not lie inside the
region, is `E8006`. With `bend_outside` no material lies beside the bend and nothing is cut.

## Miter flanges

```
miter_flange <name> edges=[<side>, ...] length=<length> [angle=<angle>] [direction=up|down]
             [length_ref=...] [radius=<length>] [k_factor=<number>] [gap=<length>]
```

`edges=` lists sides of one flat region (as for `edge=`) that follow each other counterclockwise
around its outer loop, each ending where the next starts, at a corner of less than 180 deg (`E8002`
otherwise). Each side gets a bend that starts on it and spans it whole (as `bend_outside` without
trims) and a wall, as an edge flange with the same `length`, `angle`, `direction`, `length_ref`,
`radius` and `k_factor`. At each corner between two sides the bends end square, and the two walls are
extended toward each other and cut by the **miter plane**, the plane of the points whose distances
from the two walls' face_a planes are equal; each wall ends `gap`/2 (default 0) from it, so that the
cut face is not normal to the wall. At the ends of the chain the walls end square.

In the blank a wall is a rectangle at its bend zone, as wide as its side, extended at each corner to
where the miter plane (less `gap`/2) crosses it: on face_a and on face_b at different places. Faces:
`<name>.bend<k>.inner`, `<name>.bend<k>.outer` and `<name>.wall<k>.face_a`, `.face_b`, `.tip`,
`.root` (the wall's edge along its bend, where it is free), `.miter_start`, `.miter_end`,
`.side_start`, `.side_end`, for the k-th side (from 1).

## Sketched bends

```
bend <name> line=<sketch line> angle=<angle> [direction=up|down] [keep=left|right]
     [radius=<length>] [k_factor=<number>]
```

`line=` is a `line` of a sketch that lies on face_a or face_b of a flat region (`E8002` otherwise).
The line, extended both ways, is the middle of the bend zone in the blank: the zone is the strip of
the region within BA/2 of it. The side of the line given by `keep=` (default `left`: left of the
line's direction seen from the sketch's normal) stays; the region beyond the zone on the other side
is folded by θ, `direction=` up (default) or down.

The region's outer loop must cross the zone in exactly two of its segments, straight and normal to
the line, each reaching across the zone; every other segment and every hole must lie wholly on one
side of the zone; and nothing may be bent from, or formed on, the side that moves (`E8005`, naming
what is in the way). The region is cut into the part that stays and the part that moves, which keeps
the region's names; the zone becomes the bend, `<name>.inner` and `<name>.outer`, whose ends lie in
the sides the zone crosses.

## Jogs

```
jog <name> line=<sketch line> offset=<length> [angle=<angle>] [position=face|outside|inside]
    [direction=up|down] [keep=left|right] [radius=<length>] [k_factor=<number>]
```

Two bends of `angle` θ (default 90 deg) in opposite directions with a flat **web** between them shift
the moving side of a region by d along n (up) or −n (down), keeping it parallel. The line is the
middle of the first bend's zone, as for `bend`. `offset` is d (`position=face`, default: from a face
of the part that stays to the same face of the part that moves), d + t (`outside`: between the two
faces farthest apart) or d − t (`inside`: between the two nearest). The web is

    Lw = (d − (2R + t)(1 − cos θ)) / sin θ

long, and must be longer than 0 (`E8004`). In the blank the first zone, the web (as wide as the
crossing) and the second zone follow each other from the line; the region beyond them moves. The
conditions of § Sketched bends hold for the whole strip. Faces: `<name>.bend1.inner`, `.outer`,
`<name>.bend2.inner`, `.outer`, and the web's `<name>.face_a`, `<name>.face_b`.

## Hems

```
hem <name> edge=<side> type=closed|open|teardrop|rolled [length=<length>] [gap=<length>]
    [radius=<length>] [angle=<angle>] [direction=up|down] [k_factor=<number>]
```

A hem folds the sheet back on itself at a side (`edge=` as for an edge flange). Its bend starts on
the side and spans it whole:

| `type=` | Bend | Return |
| --- | --- | --- |
| `closed` | R = 0, θ = 180 deg | `length` − t long: `length` is measured from the fold's outer face |
| `open` | R = `gap`/2, θ = 180 deg | `length` − (R + t) long |
| `teardrop` | R = `radius`, θ = `angle`, 180 deg < θ < 360 deg | `length` long from the bend's end |
| `rolled` | R = `radius`, θ = `angle`, 0 < θ < 360 deg | none |

`length` is required except for `rolled` (where it is `E5001`); `gap` only and always with `open`;
`radius` and `angle` only and always with `teardrop` and `rolled`. A return of 0 or less is `E8004`.
A closed hem's return lies on the region it is folded onto: the two touch and the solid is one. Faces
as an edge flange's: `<name>.inner`, `.outer` and, with a return, `.face_a`, `.face_b`, `.tip`,
`.side_start`, `.side_end`.

## Corners

```
corner <name> flanges=[<f1>, <f2>] type=square|circular [size=<length>]
corner <name> flanges=[<f1>, <f2>] type=overlap|underlap|butt [gap=<length>]
```

`flanges=` names two edge flanges with `position=bend_outside` on sides of one flat region that
meet at a vertex v at 90 deg, both reaching v (no trim at v), and with no feature bent from their
walls yet (`E8009` otherwise).

**Corner reliefs** (`square`, `circular`): both flanges, bend and wall, lose their last `size`
(default the part's `corner_relief_size`) at v, and the region loses the square of side `size` in
its corner at v (`square`) or the quarter disc of radius `size` about v (`circular`). Faces:
`<name>.relief`.

**Closed corners** (`overlap`, `underlap`, `butt`) need two 90 deg flanges that bend the same way
(`E8009` otherwise). Each wall is extended at v, square, to a plane of the other wall: its **outer**
face (the face on the outside of its bend: face_a for up, face_b for down) or its **inner** face, less
`gap` (default 0) from it:

| `type=` | `<f1>`'s wall reaches | `<f2>`'s wall reaches |
| --- | --- | --- |
| `overlap` | f2's outer face | f1's inner face, less the gap |
| `underlap` | f2's inner face, less the gap | f1's outer face |
| `butt` | f2's inner face, less the gap | f1's inner face, less the gap |

The bends are not extended. Faces: the walls' new ends, `<name>.end1` and `<name>.end2`.

## Holes and cuts

In a sheet-metal part a `hole` (with `on=` face_a or face_b of a flat region, `at=` and `d=`) and a
cut (`extrude ... op=subtract through_all`, its sketch on such a face) go through the thickness of that
region only: the region gains a hole loop, the circle or the profile in the blank. A pattern or mirror
of them repeats the loop; each copy must lie on a face of a flat region, which it goes through. Each
loop must lie inside its region's outer loop, outside its other holes, away from its sides (`E8008`).
Faces are named as for any hole or extrude (spec/naming.md).

## Forming tools

```
form <name> tool="<path>" on=<face> at=(<x>, <y>) [angle=<angle>]
```

A **forming tool** is a part file (resolved like a part file in an assembly) whose result has a body
named `form` and may have one named `cut`, and no other (`E8011`), built in its default configuration.
A tool file that cannot be read or has errors is `E6002`, with the tool's first error in the
message. `on=` is face_a or face_b of a flat
region (`E8002`). The tool's frame is placed on the face's frame (spec/features.md § Hole frames,
z out of the material) moved to `at=` and turned by `angle=` (default 0 deg) about z: the `form` body
is added to the part and the `cut` body subtracted. The footprint of the tool's bodies, the rectangle
of their extent in the tool's x and y, must lie inside the region and away from its sides (`E8008`).
A formed shape is not unfolded: the flat pattern shows a marker. Faces: `<name>.<ID>` for each face of
the tool with the ID it has in the tool part.

## Flat pattern

```
flat_pattern <name> fixed=<face> [orient=min_area | x_along=<side>] [grain=x|y]
```

A part has at most one flat pattern (`E2303`); it is evaluated after the last feature, on the part's
blank. `fixed=` is face_a or face_b of a flat region (`E8002`): the flat pattern lies in that face's
plane, seen from outside the face, so that the fixed region is where it is in the part. Every point
of the blank is placed by the fixed region's fold onto the face's plane and given in the face's frame
(spec/features.md § Hole frames) as (x, y). Each flat region is taken with its loops on the fixed
face's side of the blank (face_a or face_b, which differ only at a miter). A bend is **up** in the flat pattern when it folds toward
the viewer.

The flat pattern is then turned about its frame's origin:

- `x_along=<side>`, a straight side of the fixed region: so that the side is parallel to x, by an
  angle in (−90 deg, 90 deg];
- `orient=min_area`: by the angle, among those that make parallel to x a straight segment of a
  piece's outer loop that no other piece shares, each taken in (−90 deg, 90 deg], that makes the area of the bounding box least;
  among equal areas (to 1e-6 mm²), the angle of least magnitude, then the positive one;
- neither: not at all.

and moved so that its bounding box's lower left corner is the origin. What it holds:

| Value | |
| --- | --- |
| `size` | the bounding box's width and height |
| `area` | the sum of the pieces' areas: flat regions less their holes, bend zones w × BA |
| `outline` | the length of the boundary of the union of the pieces, holes included: every segment's length, less twice the length along which two pieces share a segment |
| `holes` | the number of hole loops |
| `bends` | per bend, in the order of the features and, within one, of the section that defines them: its name (the feature's, or `<feature>.bend<k>`), up or down, θ, R, K (none from a table), BA, and its **bend line**, the middle of its zone, as two end points (ordered by x, then y); with `grain=`, the angle between the bend line and the grain, along x or y, from 0 to 90 deg |
| `forms` | per `form`: its name, the tool's path, the point of `at=` and the angle of the tool's x axis, from 0 to 360 deg |

The pieces of the flat pattern must not overlap (`E8010`, naming two of them). A sheet-metal part
without a `flat_pattern` has none.

## Diagnostics

| Code | Meaning |
| --- | --- |
| E8001 | a statement a sheet-metal part does not take, a sheet-metal statement without or before `sheet_metal`, or a second `flange` |
| E8002 | a reference that is not the sheet entity its argument needs: a side, face_a or face_b of a flat region, a line of a sketch on such a face, or an edge flange |
| E8003 | a feature makes the sheet overlap itself; the message names the two pieces |
| E8004 | a flat that a length leaves at 0 or less: a wall, a contour's line, a hem's return, a jog's web |
| E8005 | a bend or jog line that does not cross its region as § Sketched bends requires |
| E8006 | a cut-back or bend relief that does not fit its region |
| E8007 | a bend table that cannot be read or has no value for a bend |
| E8008 | a hole, cut or forming tool that does not lie inside one flat region |
| E8009 | a corner whose flanges do not meet as § Corners requires |
| E8010 | the flat pattern overlaps itself |
| E8011 | a forming tool part without a `form` body or with another body |

## Conformance

`corpus/sm_*` (corpus/tools/gen_sheet_metal.py). Valid cases give, besides the part's volume, area,
centre of mass and box, `flat_pattern` in `expected.json` (corpus/README.md § Sheet metal); lengths
in it are compared to 1e-5 mm and areas to 1e-6 relative, well inside the gate of the requirements
(flat lengths within 0.01 mm of the analytic bend allowance).
