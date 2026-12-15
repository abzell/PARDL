# Product and manufacturing information (PMI)

Status: **normative** (format 0.2, #56, #57, #58, #59, #60), except § Tolerance classes, § General
tolerances and § Fits with the table `spec/tables/tolerances.toml`, which are a **draft** until the
table's values are checked against the standard texts (#141). Decisions: ADR 0049, ADR 0050, ADR 0051,
ADR 0052, ADR 0053.

PMI is what a part needs besides its shape to be made and inspected: tolerances, datums, geometric
tolerances, surface finish and notes. In PARDL it lives in the part file, in one `pmi` block, and every
item is attached to the part's geometry through persistent names (spec/naming.md), never through a
kernel's numbering. Because the attachments re-resolve on every regeneration, a parameter change
keeps every item on its faces, or stops with an error that names the item.

```
part plate "Mounting plate" {
  ...
  hole bolts on=base.cap_end at=[(10 mm, 10 mm), (70 mm, 10 mm)] d=6.6 mm end=through_all
  connector seat origin=base.cap_start z=-Z

  pmi standard=iso_1101_2017 general=iso_2768_m {
    size bolt_d on=bolts class="H11"
    size thick on=[base.cap_start, base.cap_end]
    note burrs text="Remove all burrs and sharp edges"
    note top text="Machined after welding" on=base.cap_end
    note holes text="Drilled together with the frame" on=bolts
    note datum text="Inspection origin" on=seat
  }
}
```

## The block

`pmi standard=<standard> { <items> }` is a statement of a part. A part has at most one (`E7002`); it may
stand anywhere in the part's body, and the canonical form does not move it.

`standard=` is required (`E7001`) and names the system the PMI is written in:

| Value | System |
| --- | --- |
| `asme_y14_5_2018` | ASME Y14.5-2018 and the ASME standards it builds on |
| `iso_1101_2017` | ISO 1101:2017 and the ISO GPS standards it builds on (ISO 8015, ISO 5459, ISO 14405-1) |

Any other value is `E2501`. The standard decides the rules on which the two systems differ; each
section of this chapter names them where they apply.

`general=` is optional and names the general tolerances for linear sizes that carry no tolerance of
their own (§ General tolerances): `iso_2768_f`, `iso_2768_m`, `iso_2768_c` or `iso_2768_v` (fine,
medium, coarse, very coarse). Any other value is `E2501`. It applies under both standards: an ASME
drawing that names ISO 2768-1 in its title block means the same.

A tool reports the block as its `standard`, its `general` (or `null`), the datums it establishes
(`datums`, § Datums), the part's threads (`threads`, § Threads) and its items in the order written,
less those suppressed (§ Configurations).

The block is evaluated **after the last feature and after the connectors**, once for each
configuration that is built, wherever it stands in the part. Its expressions may use the part's
parameters (with the configuration's values), declared anywhere in the part, and its references may
name any feature, tag, datum or connector of the part. A name in a value that is none of the part's
names is `E2102`, found without regenerating the part.

## Items

Every item is one line inside the block: `<kind> <name> <arguments>`.

- `<name>` is an identifier, unique within the block (`E7004`). Item names have a scope of their own:
  they do not clash with the part's names (a parameter, a feature or a connector may have the same
  name) and expressions cannot refer to them.
- Every argument an item kind does not take, a missing required argument, an argument given twice and a
  flag where a value is needed are `E7001`.
- A word that is not an item kind is `E1201`. An implementation that does not implement the draft
  sections reports `class=`, `general=` and `fit` as `E0001`, as for any statement of a draft chapter.

| Kind | Arguments | Section |
| --- | --- | --- |
| `note` | `text=`, optional `on=` and `flag=` | § Notes |
| `size` | `on=`, optional `nominal=`, at most one tolerance (`pm=`, `dev=`, `limits=`, `class=`), optional flag `envelope` or `independency` | § Sizes |
| `angle` | `on=`, one tolerance (`pm=`, `dev=`, `limits=`) | § Angles |
| `datum_feature` | `on=` | § Datums |
| `datum_target` | `on=`, one of the flags `point`, `line`, `circle`, `rect` and its arguments | § Datum targets |
| `datum_system` | `datums=` | § Datum reference frames |
| `gdt` | `on=`, one characteristic, its modifiers and `datums=` | § Feature control frames |
| `finish` | optional `on=`, `ra=`, `rz=`, `rmax=`, `process=`, `lay=`, `method=`, `allowance=` | § Surface texture |
| `treatment` | `process=`, optional `on=`, `hardness=`, `scale=`, `depth=`, `thickness=`, `text=` | § Treatments |

## Targets

`on=` attaches an item to the part's geometry. Each kind says which of these forms it accepts; a form
it does not accept is `E7003`.

| `on=` | Denotes |
| --- | --- |
| omitted | the whole part |
| a face reference: a semantic ID, a tag or a query (spec/naming.md), or a list of them | **faces** |
| a `hole`, or a pattern or mirror of one (also nested), or a list of them | **features of size**: one for each position of each hole, and for each copy |
| a connector (spec/features.md § Connectors), or a list of them | **frames** |

- **Faces.** Each reference denotes the faces it resolves to: a query all the faces it selects (at
  least one; it may select several), a face split into pieces (spec/naming.md § What later features do
  to IDs) without an ordinal all of its pieces, and with an ordinal that piece. A reference to an edge
  or a vertex is `E3005`; one that does not resolve fails as any reference does (`E3001` to `E3004`).
- **Features of size.** A hole with one position is one feature, a hole with several positions one per
  position, and a pattern or mirror one per instance and position that it makes (instances it skips
  are not there). They come in the order connectors number them (spec/features.md § Connectors): a
  pattern's instances in its order, a mirror's original before its copy, a hole's positions in the
  order written. Each feature is the hole's `wall` at that position (all its pieces, if later features
  split it). A feature that is not a hole, a pattern of one or a mirror of one is `E7003`.
- **Frames.** A connector name as connectors are named: `seat`, `bolts.p2`, `row.i3`. A name that is not
  a connector of the part is `E3001`.
- **Lists.** A list must hold references of one form (`E7003` for a mix of faces, holes and
  connectors). The targets keep the order of the list, each reference expanded in its own order. A face,
  feature or connector that the list names twice (also through a tag, a query or a pattern) is `E7005`.

### Names of targets

A tool reports a target by the persistent names of what it resolved to, so that two tools can compare
them: faces as spec/conformance.md § Names writes them (the semantic ID, with its ordinal where several
faces carry it: `base.cap_end#2`; aliases are not used), a feature of size as the list of its faces, a
frame by the connector's name. A tag or a query is never reported as written: `on=top`, where
`tag top = base.cap_end`, is the face `base.cap_end`.

### Configurations

An item whose `on=` names a feature that the configuration suppresses (by its `suppress` list or a
feature's `suppress if`), directly, through a tag, or through a pattern or mirror of it, or a
connector that is suppressed (spec/features.md § Connectors), is suppressed with it: it is left out of
that configuration's PMI and reported with the information `I7001`, not an error.

### Robustness

Targets are resolved again on every regeneration. A parameter change that keeps the topology keeps
every target on the same names (the conformance cases sweep parameters and compare the PMI of every
parameter set); a change after which a target no longer resolves stops with the reference's error, at
the item.

## Notes

```
note burrs  text="Remove all burrs and sharp edges"
note hard   text=hardness on=pin.wall
note pocket text="Leave as cast" on=[cast.side(s.r.left), cast.side(s.r.right)]
note chips  text="Ports free of chips" on=ports flag=1
```

A note is text attached to the whole part, to faces, to features of size or to frames (every form of
§ Targets). `text=` is a string literal or a string parameter, not empty (`E7001`; a value of another
type is `E2202`). The text is reported as written, after the string's escapes are read
(spec/lexical.md).

`flag=` makes it a **flagged note**: a drawing shows the note's number in a flag (a triangle in ASME,
a box in ISO practice) at each of its targets and lists the note under that number. The number is an
integer from 1 to 99 (`E7001` otherwise); two notes of the block with the same number are `E7022`. A
note reports `text`, `flag` (the number, or `null`) and `on`.

## Sizes

```
size bore_d  on=bore class="H7"
size pin_d   on=boss.side(b.c) nominal=16 mm class="g6"
size slot_w  on=[slot.side(g.c.left), slot.side(g.c.right)] class="P9"
size thick   on=[base.cap_start, base.cap_end]
size length  on=[base.side(s.r.left), base.side(s.r.right)] limits=(l - 0.1 mm, l + 0.1 mm)
size width   on=[base.side(s.r.bottom), base.side(s.r.top)] dev=(0 mm, -0.1 mm) envelope
size bolts_d on=bolts pm=0.1 mm
```

A size gives a linear size of a feature of size its limits. `on=` is required (`E7001`) and is one
feature of size, in one of three forms (any other target form is `E7003`):

| `on=` | Measure | Internal |
| --- | --- | --- |
| a hole, or a pattern or mirror of one, or a list of them | `diameter` of the hole's `wall`, the same for every feature (`count` of them) | yes |
| faces that all lie on one cylindrical surface | `diameter` of the cylinder | when the faces' normals point towards the axis (a bore) |
| faces that all lie on two parallel planes, with opposite normals | `width`: the distance between the planes | when the normals point towards each other (a slot) |

Faces that lie on no single cylinder and on no such pair of planes, two planes whose normals point the
same way, and holes of different diameters are `E7006`. A cylinder is one surface when the axes and
radii of its faces agree within the modeling tolerance; the same holds for a plane. The `count` is the
number of features of size (§ Targets); for faces it is 1.

**The nominal size.** Without `nominal=`, the nominal size is the model's size rounded to 0.000001 mm
(so a model drawn at the nominal size gives it exactly). `nominal=<length>` states it instead, for a
model drawn at another size, such as the middle of the tolerance; the model's size must then lie
within the limits that follow from it (`E7007`). `nominal=` with `limits=` is `E7001`.

**The tolerance**, at most one of these (two are `E7001`):

| Argument | Limits |
| --- | --- |
| `pm=<length>` | nominal ± the value; the value is positive (`E7001`) |
| `dev=(<upper>, <lower>)` | nominal + upper, nominal + lower; upper above lower (`E7001`) |
| `limits=(<min>, <max>)` | as written; 0 < min < max (`E7001`); the deviations are taken from the nominal |
| `class="<class>"` | the ISO 286 tolerance class (§ Tolerance classes), a string literal or a string parameter (a value of another type is `E2202`) |
| none | the block's general tolerance (§ General tolerances) |

The lengths are expressions of the part's parameters (§ The block). The limits are computed in
millimetres, without rounding.

**Envelope.** Under ASME (`asme_y14_5_2018`) the envelope requirement applies to every size (Rule #1);
the flag `independency` lifts it from one size. Under ISO (`iso_1101_2017`) a size is independent of
form (ISO 8015); the flag `envelope` requires the envelope for one size (ISO 14405-1, (E)). The flag of
the other standard, which only restates its default, is `E7001`.

**Result.** A tool reports each size with its targets and these keys:

| Key | Value |
| --- | --- |
| `measure` | `"diameter"` or `"width"` |
| `internal` | `true` for a hole or a slot, `false` for a shaft or a tab |
| `count` | the number of features of size |
| `nominal_mm` | the nominal size |
| `upper_mm`, `lower_mm` | the upper and lower deviation |
| `min_mm`, `max_mm` | the limits of size |
| `tolerance` | `"pm"`, `"dev"`, `"limits"`, `"class"` or `"general"`: where the limits come from |
| `class` | the class as written, or `null` |
| `envelope` | whether the envelope requirement applies |

## Tolerance classes

Status: **draft** until `spec/tables/tolerances.toml` is checked against ISO 286-1 (#141).

A class is a fundamental deviation (letters) and a standard tolerance grade (a number from 1 to 18),
written without a space: `H7`, `g6`, `JS9`. Capitals are classes of holes and apply to internal
sizes, small letters classes of shafts and apply to external ones. The values come from the table
`spec/tables/tolerances.toml`, section `iso_286` (ISO 286-1), which lists nominal sizes from over
0 mm up to and including 500 mm. A size range runs from over the previous end up to and including its
own; `IT` is the grade's tolerance and `D` the nominal size, both looked up in the table.

| Shafts | Upper deviation `es` | Lower deviation `ei` | Grades |
| --- | --- | --- | --- |
| `c` `d` `e` `f` `g` `h` | the table's value | es − IT | 1 to 18 |
| `js` | +IT/2 | −IT/2 | 1 to 18 |
| `k` | ei + IT | the table's value for the grades 4 to 7, 0 for the others | 1 to 18 |
| `m` `n` `p` `r` `s` | ei + IT | the table's value | 1 to 18 |

| Holes | Lower deviation `EI` | Upper deviation `ES` | Grades |
| --- | --- | --- | --- |
| `C` `D` `E` `F` `G` `H` | −es of the small letter | EI + IT | 1 to 18 |
| `JS` | −IT/2 | +IT/2 | 1 to 18 |
| `K` | ES − IT | −ei of `k` (the value of the grades 4 to 7) + Δ | 3 to 8 |
| `M` `N` | ES − IT | −ei of the small letter + Δ | 3 to 8 |
| `N` | ES − IT | 0; for D ≤ 3 mm, −ei of `n` | 9 to 18 |
| `P` `R` `S` | ES − IT | −ei of the small letter + Δ | 3 to 7 |
| `P` `R` `S` | ES − IT | −ei of the small letter | 8 to 18 |

Δ is the grade's tolerance less the tolerance of the grade below it, in the same size range
(IT7 − IT6 for a class of grade 7), and 0 for D ≤ 3 mm. A class that is not of this form, a letter or
grade outside these tables, a nominal size outside the table, and a hole class on an external size or
a shaft class on an internal one are `E7008`.

Inch fits (ANSI B4.1 classes such as RC, LC, LT, LN and FN) have no class here: an inch size is
written with `limits=` or `dev=` in inch units, which give its limits exactly.

## General tolerances

Status: **draft** until `spec/tables/tolerances.toml` is checked against ISO 2768-1 (#141).

A size without a tolerance takes the general tolerance of the block's `general=`: ± the value of the
class in `spec/tables/tolerances.toml`, section `iso_2768_1.linear` (ISO 2768-1, linear sizes), for the
row whose range holds the nominal size. A size without a tolerance in a block without `general=`, and
a nominal size outside the rows of the class (below 0.5 mm, above 4000 mm, `iso_2768_f` above
2000 mm, `iso_2768_v` up to 3 mm) are `E7009`. The general tolerance covers lengths and widths alike;
it gives `tolerance` `"general"`.

## Angles

```
angle square on=[base.cap_start, base.side(s.r.left)] pm=0.5 deg
angle bevel  on=[base.cap_start, ch.face(base.cap_start & base.side(s.r.right))] dev=(1 deg, 0 deg)
```

An angle gives the angle between two planar faces its limits. `on=` is required (`E7001`): faces that
all lie on two planes which are not parallel (anything else is `E7006`; another target form `E7003`).
The angle is 180° less the angle between the two planes' outward normals, so it lies between 0° and
180°: 90° at the corner of a block, 135° between a face and a 45° chamfer on it.

An angle needs one tolerance (none or two are `E7001`): `pm=<angle>`, `dev=(<upper>, <lower>)` or
`limits=(<min>, <max>)`, with the rules of § Sizes; `class=`, `nominal=` and the flags are `E7001`.
The nominal angle is the model's, rounded to 0.000001°. The general angular tolerances of ISO 2768-1
are not applied to angle items: an angle states its tolerance.

**Result:** `nominal_deg`, `upper_deg`, `lower_deg`, `min_deg`, `max_deg` and `tolerance`.

## Datums

```
datum_feature a on=base.cap_start
datum_feature b on=pin
datum_feature c on=[slot.side(g.c.left), slot.side(g.c.right)]
datum_feature d on=bolts
```

A `datum_feature` makes its target a datum feature and establishes the datum of its **label**, the
item's name: one or two of the letters `a` to `z` except `i`, `o` and `q` (`E7011`), reported in
capitals (`a` is datum A, `aa` datum AA). The rule is the same under both standards, so a part's labels
read alike under either. A label is established once in a part: by one `datum_feature` or by datum
targets (§ Datum targets), not both (`E7011`).

`on=` is required (`E7001`) and takes faces or holes (a connector is `E7003`). What it resolves to
decides the datum:

| Datum feature | Datum | `type` |
| --- | --- | --- |
| faces that all lie on one plane | that plane | `"plane"` |
| faces that all lie on one cylindrical surface, or a hole with one feature of size | the cylinder's axis | `"axis"` |
| faces that all lie on two parallel planes with opposite normals (a width, § Sizes) | the centre plane between them | `"center_plane"` |
| holes with two or more features of size whose axes are parallel and not all the same line | the pattern: the axis through the centroid of their axes, parallel to them, and its clocking direction | `"pattern"` |

Anything else (faces on two planes that meet, a cone, holes whose axes are not parallel) is
`E7012`. A tool reports each established datum under `datums`, by its label in capitals:

| Key | Value |
| --- | --- |
| `type` | as in the table |
| `point_mm` | for a plane or centre plane, its point closest to the part's origin; for an axis, the axis's point closest to it; for a pattern, the centroid of those points of its axes |
| `direction` | a plane datum from faces or targets: the faces' normal reversed, pointing into the material; an axis, a centre plane or a pattern: the unit vector of its line or normal whose first component that is not zero (x, then y, then z, beyond 1e-9) is positive |
| `clock` | for a pattern, the unit vector perpendicular to its axis from the centroid towards the axis of the first of its features (in the order of § Targets) that does not pass through it; otherwise `null` |

The item itself is reported with its `label` and its targets (`on`).

### Datum targets

```
datum_target f1 on=base.cap_end#1 point at=(10 mm, 50 mm)
datum_target f2 on=base.cap_end#2 circle at=(80 mm, 50 mm) d=6 mm
datum_target f3 on=base.cap_end#1 line from=(5 mm, 5 mm) to=(30 mm, 5 mm)
datum_target g1 on=base.side(s.r.bottom) rect at=(30 mm, 10 mm) w=10 mm h=6 mm
```

A datum target is a point, a line or an area of a face that establishes a datum where the whole face
should not (a casting, a forging). Its name is the label of the datum followed by a number from 1
without leading zeros: `f1`, `f2`, `aa3` (`E7011` otherwise). The targets of one label establish its
datum together.

`on=` is one planar face (a reference that resolves to several faces, a hole or a connector is `E7003`;
a face that is not planar `E7012`). Exactly one of these flags gives its shape (none or two are
`E7001`); the positions are in the face's frame (spec/features.md § Hole frames):

| Flag | Arguments | Reported |
| --- | --- | --- |
| `point` | `at=(u, v)` | `points_mm`: the point |
| `line` | `from=(u, v)`, `to=(u, v)`, not the same point (`E7001`) | `points_mm`: the two ends |
| `circle` | `at=(u, v)` the centre, `d=<length>` positive (`E7001`) | `points_mm`: the centre; `d_mm` |
| `rect` | `at=(u, v)` the centre, `w=` and `h=` positive (`E7001`), along the frame's x and y | `points_mm`: the centre; `w_mm`, `h_mm`; `x`: the frame's x |

Every point written (`at=`, `from=`, `to=`) lies on its face, inside its boundary (`E7012`). The targets
of one label lie on faces of one plane (`E7012`); their datum is that plane, of type `"plane"`, with the
direction into the material as for a planar datum feature. A target is reported with its `label`, its
face (`on`), `shape` (the flag) and the keys of its shape.

### Datum reference frames

```
datum_system abc datums=[a, b, c]
```

A datum reference frame orders one to three datums as primary, secondary and tertiary. `datums=` is a list of
labels written as identifiers, one to three of them (`E7001` for none, `E7014` for more); a label the
block does not establish is `E7013`, and a label listed twice is `E7014`.

The frame is derived from the datums' geometry: a plane or centre plane gives a plane (its point and
direction), an axis a line, and a pattern a line and its clocking direction.

1. **z** is the direction of the primary datum.
2. **x** is set by the first datum, in order, that can set it:
   - a pattern sets it, as its clocking direction with its component along z removed;
   - a plane whose direction is not parallel to z: its direction with the component along z removed;
   - a line not parallel to z: its direction with the component along z removed;
   - a line parallel to z, when the datums before it fix the origin in both directions perpendicular to
     z (an axis or a pattern before it): the direction, perpendicular to z, from that origin (step 3)
     towards the line, if the line does not pass through it. After a primary plane alone, a line
     parallel to z fixes the origin but not x: rotation about the line stays free.
   **y** is z × x. Directions are unit vectors; "parallel" means within 1e-9 of it.
3. **The origin** is the point closest to the part's origin that lies on every datum, each datum
   constraining only what the datums before it leave free: a plane constrains the origin along its
   direction, a line in the two directions perpendicular to it, and a constraint along a direction that
   the earlier ones already fix is dropped. (In linear algebra: the rows are the constraint directions in
   order, each orthogonalised against the rows before it and dropped when nothing remains; the origin is
   the solution of least norm.)
4. Every datum after the primary must constrain the origin in a direction the datums before it leave
   free, or set x; a datum that does neither is `E7014` (a plane parallel to the primary, a second axis
   on the same line).

A tool reports the frame with `datums` (the labels in capitals, in order), `origin_mm`, `x`, `y` and
`z` (`x` and `y` are `null` when no datum sets x), `translations` (the number of directions in which
the origin is constrained, 0 to 3) and `rotations` (2 when x is not set, 3 when it is).

### Datums in configurations

A datum whose datum feature or targets are suppressed (§ Configurations) is not established in that
configuration, and every item that refers to it is suppressed with it (`I7001`), not an error.

## Feature control frames

```
gdt flat     on=base.cap_start flatness=0.05 mm
gdt perp_pin on=pin perpendicularity=0.02 mm dia mmc datums=[a]
gdt pos      on=bolts position=0.2 mm dia mmc datums=[a, b max, c]
gdt pattern  on=bolts position=0.4 mm dia datums=[a, b, c] composite=[(0.1 mm, [a])]
gdt prof     on=[base.side(s.r.right), ch.face(base.cap_start & base.side(s.r.right))] profile_surface=0.2 mm datums=[a, b, c] unequal=0.05 mm
gdt run      on=mid.side(m.c) circular_runout=0.02 mm datums=[a - b]
```

A `gdt` item is one feature control frame: a geometric characteristic with its tolerance, the feature it
applies to, its modifiers and its datum references. `on=` is required (`E7001`); the item takes exactly
one characteristic as an argument whose value is the tolerance, a positive length (none, two or a value
that is not positive are `E7001`).

| Characteristic | Kind | Datums |
| --- | --- | --- |
| `straightness`, `flatness`, `circularity`, `cylindricity` | form | none |
| `parallelism`, `perpendicularity`, `angularity` | orientation | one or more |
| `position` | location | one or more (a lower segment of a composite frame may have none) |
| `concentricity`, `symmetry` | location; ISO only | one or more |
| `profile_line`, `profile_surface` | profile | optional |
| `circular_runout`, `total_runout` | runout | one or more, the primary an axis |

`concentricity` and `symmetry` are not part of ASME Y14.5-2018, and `statistical` is not part of ISO
1101; under the other standard they are `E7018`.

### The toleranced feature

The targets of § Targets decide the feature, as for sizes and datums:

| `on=` | `feature` |
| --- | --- |
| faces that all lie on one plane | `"plane"` |
| faces that all lie on one cylindrical surface, or a hole with one feature of size | `"cylinder"` |
| faces that all lie on two parallel planes with opposite normals | `"width"` |
| holes with two or more features of size | `"pattern"` (with their `count`) |
| any other faces | `"surface"` |

A connector is `E7003`. Which characteristic applies to which feature, and what it controls
(`applies_to`), is fixed; any other pairing is `E7015`:

| Characteristic | `plane` | `cylinder` | `width` | `pattern` | `surface` |
| --- | --- | --- | --- | --- | --- |
| `straightness` | surface (line elements) | surface; with `dia` the axis | | | |
| `flatness` | surface | | centre plane (the derived median plane) | | |
| `circularity`, `cylindricity` | | surface | | | |
| `parallelism`, `perpendicularity`, `angularity` | surface | axis | centre plane | axes | |
| `position` | | axis | centre plane | axes | |
| `concentricity` | | axis | | | |
| `symmetry` | | | centre plane | | |
| `profile_line`, `profile_surface` | surface | surface | surface | | surface |
| `circular_runout`, `total_runout` | surface | surface | | | |

### Datum references

`datums=[<ref>, ...]` lists one to three datum references in the order primary, secondary, tertiary.
A reference is a label (`a`), or a common datum of two labels (`a - b`, reported `"A-B"`), optionally
followed by `max` (the maximum material boundary, Ⓜ) or `least` (the least material boundary, Ⓛ).
Labels and the frame follow § Datum reference frames: an unknown label is `E7013`; more than three
references, a label used twice, or a reference that constrains nothing new is `E7014`.

- A common datum joins two datums of the same type that lie on one line (two axes) or one plane (two
  planes or two centre planes); it is that line or plane, with the direction of the first. Anything
  else is `E7016`.
- `max` and `least` apply to datum features of size (an axis, a centre plane, a pattern); on a plane
  they are `E7017`. They do not change the frame.
- A form tolerance with datums, an orientation, location or runout tolerance without them, a runout
  whose primary datum is not an axis, and a frame whose datum feature is the toleranced feature itself
  (the same faces or holes) are `E7016`.

### Modifiers

| Modifier | Meaning | Allowed (otherwise `E7017`) |
| --- | --- | --- |
| `dia` | a cylindrical tolerance zone (⌀) | where `applies_to` is an axis |
| `mmc`, `lmc` | the tolerance applies at maximum or least material condition (Ⓜ, Ⓛ); at most one (`E7001`); without them, regardless of feature size | where `applies_to` is an axis or a centre plane, except for concentricity, symmetry and runout |
| `projected=<length>` | a projected tolerance zone of that height (Ⓟ), positive (`E7001`) | position and orientation of a `cylinder` or `pattern` |
| `unequal=<length>` | an unequally disposed profile zone, shifted that much outside the material (UZ); from 0 to the tolerance (`E7001`) | profile |
| `tangent_plane` | the tangent plane of the surface is controlled (Ⓣ) | orientation of a `plane` |
| `free_state` | in the free state (Ⓕ) | everywhere |
| `statistical` | a statistical tolerance (ST), ASME only (`E7018`) | everywhere |

### Orientation in the model

An orientation tolerance states how its feature lies to its primary datum, and the model must agree
(`E7020` otherwise). The angle between the feature and the primary datum is computed from their
directions (a plane's normal, an axis's or a pattern's direction, a centre plane's normal): between two
planes or two lines `acos(|d1 · d2|)`, between a plane and a line `90° − acos(|n · d|)`; 0° means
parallel. `parallelism` requires 0°, `perpendicularity` 90°, and `angularity` an angle strictly between
them, all within 0.000001°. A tool reports the angle as `angle_deg`, the basic angle of an angularity
tolerance.

### Composite frames

`composite=[(<tolerance>, [<ref>, ...]), ...]` adds the lower segments of a composite frame to a
`position` or a profile tolerance (on another characteristic it is `E7019`). Each segment's tolerance
is smaller than the one above it, and its datum references repeat the first references of the segment
above, in the same order and with the same modifiers (none for a `position` segment is allowed);
otherwise `E7019`. A lower segment controls the orientation and the spacing of the features, not their
location (ASME Y14.5-2018 composite tolerancing; under ISO the same frame reads as two frames, the
lower with a pattern requirement). Two single-segment frames, which constrain independently, are written
as two `gdt` items.

The extent of a profile is its targets: a profile between two points or all around a view is written as
the list of faces it covers.

### Result

| Key | Value |
| --- | --- |
| `characteristic` | the characteristic as written |
| `feature`, `count` | the toleranced feature (§ The toleranced feature) and the number of its features of size (1 unless a pattern) |
| `applies_to` | `"surface"`, `"axis"` or `"center_plane"` |
| `tolerance_mm` | the tolerance |
| `zone` | `"diameter"` with `dia`, otherwise `"width"` |
| `material` | `"mmc"`, `"lmc"` or `null` |
| `datums` | `[ { "label": "A", "modifier": "max" \| "least" \| null } ]` |
| `frame` | the datum reference frame of the datums (§ Datum reference frames: `origin_mm`, `x`, `y`, `z`, `translations`, `rotations`), or `null` without datums |
| `angle_deg` | for an orientation tolerance, the angle to the primary datum; otherwise `null` |
| `composite` | `[ { "tolerance_mm", "datums" } ]`, empty without lower segments |
| `projected_mm`, `unequal_mm` | the values, or `null` |
| `free_state`, `tangent_plane`, `statistical` | whether the flag is given |

## Surface texture

```
finish base   ra=3.2 um process=removal
finish bore_f on=bore ra=0.4 um rz=3.2 um process=removal lay=crossed method="honed" allowance=0.05 mm
finish raw    on=[block.side(s.r.left), block.side(s.r.right)] ra=12.5 um process=no_removal
```

A `finish` item is a surface texture requirement: ISO 21920-1:2021 (the indication; ISO 1302:2002
before it) under `iso_1101_2017`, ASME Y14.36-2018 under `asme_y14_5_2018`. Both write the same
values next to the same symbol, so the item is the same under both standards.

| Argument | Value |
| --- | --- |
| `on=` | faces or features of size (§ Targets; frames are `E7003`); omitted, the **part default** (below) |
| `ra=` | the arithmetic mean height Ra: a length greater than 0 |
| `rz=` | the maximum height Rz (the mean over the sampling lengths): a length greater than 0 |
| `rmax=` | the largest single maximum height (Rmax in ASME Y14.36, Rz1max in ISO 21920-2): a length greater than 0, not less than `rz=` |
| `process=` | `any` (the basic symbol: any process), `removal` (material removal required) or `no_removal` (material removal prohibited); default `any` |
| `lay=` | the direction of the lay, by its symbol: `parallel` (=), `perpendicular` (⊥), `crossed` (X), `multidirectional` (M), `circular` (C), `radial` (R), `particulate` (P); optional |
| `method=` | the manufacturing method written above the symbol (`"ground"`, `"honed"`): a string, not empty; optional |
| `allowance=` | the machining allowance: a length greater than 0; only with `process=removal` |

At least one of `ra=`, `rz=` and `rmax=` is required. A value outside its rule, an unknown `process=` or
`lay=` word aside (`E2501`), is `E7001`. Roughness is written in `um` or `uin` (spec/units.md); any length
unit is accepted and converted.

**Part default and exceptions.** A `finish` without `on=` applies to every face of the part that no
other `finish` names: the drawing shows it once near the title block, with the exceptions' symbols in
brackets. A block has at most one part default, and a face is named by at most one `finish` (through a
face, a tag, a query or a feature of size): a second part default, and a face that two finishes name,
are `E7021`.

A finish reports `ra_um`, `rz_um` and `rmax_um` (in micrometres, `null` where not given), `process`,
`lay` (or `null`), `method` (or `null`), `allowance_mm` (or `null`) and `on`.

## Treatments

```
treatment hard   on=rod.side(s.c) process=induction_hardening hardness=[55, 60] scale=hrc depth=1.5 mm
treatment chrome on=rod.side(s.c) process=hard_chrome thickness=25 um hardness=[850] scale=hv
treatment relief process=stress_relieving text="2 h at 600 °C"
```

A `treatment` item is a heat treatment or a coating in structured form, where a note would carry the
same text. `on=` takes the forms of a finish (frames are `E7003`); omitted, the whole part.
`process=` is required and is one of:

| Group | Processes | Takes |
| --- | --- | --- |
| through | `hardening`, `annealing`, `normalizing`, `stress_relieving`, `tempering` | neither `depth=` nor `thickness=` |
| case | `case_hardening`, `carburizing`, `induction_hardening`, `flame_hardening`, `nitriding`, `nitrocarburizing` | `depth=`: the case depth, optional |
| coating | `hard_chrome`, `zinc_plating`, `nickel_plating`, `anodizing`, `hard_anodizing`, `phosphating`, `black_oxide`, `painting` | `thickness=`: the coating thickness, optional |

Another process is `E2501`; `depth=` or `thickness=` on a process of another group is `E7001`.

- `hardness=` is a list of one number, the minimum, or of two, the least and the greatest (the second
  not less than the first); every number is greater than 0. `scale=` names its scale: `hrc`, `hrb`,
  `hra` (Rockwell, ISO 6508; at most 100), `hv` (Vickers, ISO 6507) or `hbw` (Brinell, ISO 6506). Each
  of `hardness=` and `scale=` requires the other.
- `depth=` and `thickness=` are lengths greater than 0.
- `text=` is a string, not empty: the specification or conditions that the structure does not hold.

A value outside its rule is `E7001`, another scale `E2501`. A treatment reports `process`,
`hardness_min`, `hardness_max` (the second number, or `null`), `scale`, `depth_mm`, `thickness_mm`,
`text` (each `null` where not given) and `on`.

## Threads

A part's threads are PMI without an item: the block's result lists every **thread feature**
(spec/threads.md), every **tapped hole** (spec/features.md, `thread=`) and every pattern or mirror of a
tapped hole (also nested) of the part, in the order of the features, less those a configuration
suppresses (they are left out without information). A pattern or mirror is listed with every feature
of size it makes, the original's included, so a tapped hole and its pattern are two entries: the
hole's callout and the pattern's (`4x M18x1.5`). Thread features (spec/threads.md) and the
hole extras (spec/holes.md) are drafts: an implementation that does not implement them reports the
feature or argument as `E0001` under those chapters, and this list holds what it does build. Each is reported as:

| Key | Value |
| --- | --- |
| `name` | the feature's name |
| `on` | a thread feature: `{ "faces": [ face ] }`; a tapped hole, its pattern or mirror: `{ "features": [ ... ] }`, its features of size as § Targets lists them |
| `designation` | the thread's `spec=` or, for a thread by profile, its `label=`; the hole's `thread=` |
| `kind` | `external` or `internal` (a tapped hole: `internal`) |
| `class` | a thread feature's `class=`, or `null`; a tapped hole has none |
| `length_mm` | a thread feature's length (spec/threads.md § Result); a tapped hole's `thread_depth=`, else its `depth=`, else, through, the length of its wall along its axis |

A drawing shows them as thread callouts; an item may refer to them like to any face or hole.

## Fits

Status: **draft**: a fit's clearances come from the tolerance classes of its sizes (#141).

A fit pairs a hole's size and a shaft's size in an assembly and reports the clearance between them. It
is an assembly statement (spec/assembly.md § Statements):

```
fit guide hole=housing.pmi.bore_d shaft=pin.pmi.d
```

The name shares the assembly's name scope (`E2101`). `hole=` and `shaft=` are both required, and an
argument a fit does not take is `E7001`; they name a size item of an instance's part:
`<instance>[.<instance> ...].pmi.<item>`. The item is evaluated in the instance's configuration, with
its overrides. An instance or item that does not exist is `E6001`. The hole's item must be an
internal size and the shaft's an external one, both diameters or both widths, of the same nominal size
within 0.000001 mm; anything else, and an item that is not a size, is `E7010`.

| Key | Value |
| --- | --- |
| `hole`, `shaft` | the items as written |
| `min_clearance_mm` | the hole's minimum less the shaft's maximum |
| `max_clearance_mm` | the hole's maximum less the shaft's minimum |
| `type` | `"clearance"` when the minimum clearance is 0 or more, `"interference"` when the maximum clearance is 0 or less, `"transition"` otherwise |

A negative clearance is an interference. A fit whose hole or shaft instance is suppressed in a
configuration is left out of it, with the information `I7001`.

## Welds

An assembly's welds (spec/assembly.md § Welds) are its weld PMI: each weld is a callout after ISO 2553
and AWS A2.4 on the common edges of its two instances, and its row of the weld table
(spec/assembly.md § The weld table) is its result. Exports write each weld as a weld symbol on those
edges, with its type, size or throat, length and pitch, and the flags `all_around` and `field`. They
take no item in a part's `pmi` block.

## Grammar

```
pmi_decl  = "pmi" , { named_arg } , "{" , { pmi_item } , "}" ;   (* a part_item *)
pmi_item  = pmi_kind , IDENT , { arg } ;
pmi_kind  = "note" | "size" | "angle" | "datum_feature" | "datum_target" | "datum_system" | "gdt"
          | "finish" | "treatment" ;
datum_ref = IDENT , [ "-" , IDENT ] , [ "max" | "least" ] ;    (* in datums= and composite= *)
fit_decl  = "fit" , IDENT , { named_arg } ;                      (* an assembly item *)
```

`pmi` is a keyword of format 0.2 and `fit` a soft keyword of assemblies (spec/versioning.md); the item
kinds are keywords only inside the block.

## Canonical form

The block is written like a sketch: `pmi standard=<standard> general=<general> {`, one item per line indented one
level more, and `}`. Items keep their order. The arguments of an item follow the order of its kind:

| Item | Order |
| --- | --- |
| `note` | text, on, flag |
| `size` | on, nominal, pm, dev, limits, class, envelope, independency |
| `angle` | on, pm, dev, limits |
| `datum_feature` | on |
| `datum_target` | on, point, line, circle, rect, at, from, to, d, w, h |
| `datum_system` | datums |
| `gdt` | on, the characteristic, dia, mmc, lmc, datums, composite, projected, unequal, tangent_plane, free_state, statistical |
| `finish` | on, ra, rz, rmax, process, lay, method, allowance |
| `treatment` | on, process, hardness, scale, depth, thickness, text |
| `fit` (assembly) | hole, shaft |

## Diagnostics

| Code | Meaning |
| --- | --- |
| `E7001` | an invalid PMI argument: unknown, missing, given twice, a flag where a value is needed, or a value outside its rule (the message names the rule) |
| `E7002` | a part with more than one `pmi` block |
| `E7003` | a target of a form the item does not accept, a list that mixes forms, or a feature that is not a hole or a pattern or mirror of one |
| `E7004` | a PMI item name used twice in the block |
| `E7005` | an item's targets name the same face, feature of size or connector twice |
| `E7006` | the targets of a size or an angle are not one feature it measures: faces not on one cylinder or on two parallel planes with opposite normals, holes of different diameters, or an angle's faces not on two planes that meet |
| `E7007` | with `nominal=`, the model's size lies outside the limits of the size |
| `E7008` | a tolerance class that is not in the table: not of the form, an unknown letter or grade, a nominal size outside the table, or a hole class on an external size or a shaft class on an internal one |
| `E7009` | a size without a tolerance and no general tolerance for it: no `general=`, or a nominal size outside the class's rows |
| `E7010` | a fit whose hole is not an internal size or whose shaft is not an external one, whose items measure differently or have different nominal sizes, or that names an item that is not a size |
| `E7011` | a datum label or a datum target's name not of its form, or a label established both by a datum feature and by targets |
| `E7012` | a datum feature that establishes no datum (faces on two planes that meet, a cone, holes whose axes are not parallel), a datum target on a face that is not planar, a target point outside its face, or targets of one label on faces of different planes |
| `E7013` | a datum reference to a label that the block does not establish |
| `E7014` | a datum reference frame with more than three datums, a label listed twice, or a datum that constrains nothing the datums before it leave free |
| `E7015` | a characteristic that does not apply to the toleranced feature (§ The toleranced feature) |
| `E7016` | datum references a characteristic does not allow or lacks, a runout whose primary datum is not an axis, a frame whose datum is the toleranced feature itself, or a common datum of two datums that are not one line or plane |
| `E7017` | a modifier where it is not allowed: `dia`, `mmc`, `lmc`, `projected`, `unequal`, `tangent_plane`, or `max` / `least` on a datum that is not a feature of size |
| `E7018` | a characteristic or modifier of the other standard: `concentricity` or `symmetry` under ASME, `statistical` under ISO |
| `E7019` | a composite frame on a characteristic other than position and profile, or a lower segment whose tolerance is not smaller or whose datums do not repeat the first datums of the segment above |
| `E7020` | an orientation tolerance whose feature does not lie at the orientation it names to its primary datum in the model |
| `E7021` | a second `finish` without `on=`, or a face that two finishes name |
| `E7022` | two notes of the block with the same `flag=` number |
| `I7001` | a PMI item or a fit is suppressed with the feature, connector or instance it refers to (information) |

## Versions

`pmi` is a keyword from format 0.2; under a `pardl 0.1` header it stays a reserved word
(spec/reserved.md, `E0001`). `fit` is a soft keyword of assemblies (spec/versioning.md): it starts a
statement, and an assembly may still declare it as a name. The units `um` and `uin` are format 0.2
(spec/units.md). The tables are `spec/tables/tolerances.toml`, version 1.

## Conformance

The cases `corpus/pmi_*` give every target form with the names it must resolve to, the PMI of each
configuration and of each parameter set of a sweep, and one case per diagnostic: `pmi_finish_rod` and `pmi_finish_block` surface texture, treatments, flagged
notes and threads on hydraulic parts, `pmi_gdt_plate`, `pmi_gdt_shaft` and `pmi_gdt_symmetry` feature control
frames of every characteristic and modifier, `pmi_datums` every kind of datum feature, datum targets of every
shape and datum reference frames, `pmi_sizes` the forms
of sizes and angles, `pmi_classes` tolerance classes across the table, `asm_fit` fits of the three
types.
