# Drawings

Status: **draft** (format 0.2, #69: #77, #78, #79). Decisions: ADR 0055, ADR 0056, ADR 0057.

A **drawing** shows a part or an assembly on sheets of paper, the way a workshop or a supplier reads
it: views, dimensions, notes and tables around a title block. A drawing is a file of its own, beside
its model; everything it shows is computed from the model and refers to the model's entities by
their persistent names (spec/naming.md), so a drawing follows its model when the model changes.

This chapter defines drawing files, sheets, templates, the title block, the revision table, views
and derived views: sections, details, auxiliary views, breakouts and broken views.

## Files

```
pardl 0.2

drawing rod_clevis_dwg "Rod clevis" of=part("../parts/rod_clevis.pdlprt") config=standard {
  sheet s1 size=a3 scale=1 template="lib:std/templates/iso_a3.pdldrw"
  title_block drawn_by="R. Miller" date="2026-11-25" tolerances="ISO 2768-m"
  revision_table {
    rev "A" date="2026-11-25" text="Initial release"
  }
}
```

- A `.pdldrw` file (spec/name.md) holds exactly one `drawing` or one `template` (§ Templates); a
  file with anything else, or with more than one, is `E2701`. Drawings of a bundle lie in
  `drawings/`; the bundle's `entry` may be a drawing.
- `drawing` and `template` are keywords from format 0.2 (spec/versioning.md § Keywords added in a
  minor version). Under a `pardl 0.1` header `drawing` is a reserved word (`E0001`) and `template`
  is `E0103`. Inside a drawing block, the drawing statements below are keywords, `view` and
  `section` among them; elsewhere `view` and `section` stay reserved words (spec/reserved.md).
- An implementation that does not implement drawings reports a `drawing` or `template` statement as
  `E0001` (spec/versioning.md).

### The drawing statement

```
drawing <name> ["<title>"] of=part("<path>") | of=assembly("<path>") [config=<name>]
        [standard=iso | asme] [projection=first_angle | third_angle] {
  <drawing statements>
}
```

| Argument | Value | Default |
| --- | --- | --- |
| `of=` | `part("<path>")` or `assembly("<path>")`: the **model**, resolved like an instance's file (spec/assembly.md § Files and bundles) | required |
| `config=` | a configuration of the model | the model's default configuration |
| `standard=` | `iso` or `asme`: the drawing standard, which sets the defaults below and how later sections draw and write things | `iso` |
| `projection=` | `first_angle` or `third_angle`: the projection method of ISO 5456-2 (ISO 128-30) and ASME Y14.3 | `first_angle` with `iso`, `third_angle` with `asme` |

- `of=` is required and written right after the name and title; a missing `of=`, a `skeleton(...)`
  source, and any other argument are `E9001`. A path that leaves the bundle, a file that does not
  exist and a file whose content is not what the call says are `E6002`; a configuration the model
  does not declare is `E6006`. An unknown `standard` or `projection` is `E2501`.
- The model is built in its configuration as an assembly builds an instance's file: its diagnostics
  are reported against its file, and a drawing whose model has errors does not build.
- The **title** of a drawing is the string after its name; without one the drawing has none.

### Drawing statements

| Statement | Form | Section |
| --- | --- | --- |
| `sheet` | `sheet <name> size=... [orientation=...] [scale=...] [template="<path>"]` | § Sheets |
| `title_block` | `title_block <field>=<value> ...` | § Title block |
| `revision_table` | `revision_table { rev "<label>" date="..." text="..." [by="..."] ... }` | § Revision table |
| `view` | `view <name> on=<sheet> orient=... at=(x, y) ...` or `view <name> on=<sheet> projected_from=<view> direction=...` | § Views |
| `section` | `section <name> on=<sheet> of=<view> cut=... at=(x, y) ...` | § Derived views |
| `detail` | `detail <name> on=<sheet> of=<view> center=... radius=... at=(x, y) ...` | § Derived views |
| `auxiliary` | `auxiliary <name> on=<sheet> of=<view> normal_to=... at=(x, y) ...` | § Derived views |
| `breakout` | `breakout <name> in=<view> boundary=... depth=...` | § Derived views |

- A drawing has at least one sheet (`E9002`). Sheets are numbered 1, 2, ... in the order of their
  statements; a drawing's sheet count is the number of its sheets.
- `title_block` and `revision_table` may each appear once (`E2303`). Names of sheets and views are
  unique in the drawing, together (`E2101`), and are not keywords of the drawing block (`E1104`).
- Any other statement in a drawing block is `E1201`.

## Sheets

```
sheet s1 size=a3 orientation=landscape scale=1 / 2 template="lib:std/templates/iso_a3.pdldrw"
sheet s2 size=(500 mm, 250 mm)
```

| Argument | Value | Default |
| --- | --- | --- |
| `size=` | a sheet size of the table below, or `(<width>, <height>)`: two positive lengths | required |
| `orientation=` | `landscape` (the longer side horizontal) or `portrait`; only with a named size | `portrait` for `a4`, `landscape` for every other size |
| `scale=` | a positive dimensionless number: the sheet scale, paper length per model length; `1 / 2` is 1:2, `2` is 2:1 | `1` |
| `template=` | the path of a template file (§ Templates), resolved like `of=` | none: a blank sheet |

| Size | Sheet (mm), shorter × longer side | Standard |
| --- | --- | --- |
| `a0` | 841 × 1189 | ISO 216, ISO 5457 |
| `a1` | 594 × 841 | |
| `a2` | 420 × 594 | |
| `a3` | 297 × 420 | |
| `a4` | 210 × 297 | |
| `ansi_a` | 215.9 × 279.4 (8.5 × 11 in) | ASME Y14.1 |
| `ansi_b` | 279.4 × 431.8 (11 × 17 in) | |
| `ansi_c` | 431.8 × 558.8 (17 × 22 in) | |
| `ansi_d` | 558.8 × 863.6 (22 × 34 in) | |
| `ansi_e` | 863.6 × 1117.6 (34 × 44 in) | |

- A sheet's **width** is its horizontal side and its **height** its vertical one: for a named size
  in landscape, the longer side and the shorter; in portrait the other way round; for `(w, h)`, `w`
  and `h`. **Sheet coordinates** are in millimetres on paper, from the sheet's lower left corner, x
  to the right and y up.
- `size=` is required; a size that is neither a name of the table nor two positive lengths, and
  `orientation=` with a `(w, h)` size, are `E9001`; an unknown size name or orientation is `E2501`.
  A non-positive or non-numeric `scale=` is `E9001`.
- The **scale text** of a sheet is `<s>:1` for a scale s of 1 or more and `1:<1/s>` below 1, the
  number rounded to 4 decimals with trailing zeros and a trailing point removed: `1:1`, `1:2`,
  `5:1`, `1:2.5`, `1:3` for `1 / 3`.
- The **template** gives the sheet its border, zones, title block and revision table. Its size and
  orientation must be the sheet's: a template of another size, of another orientation, or for a
  `(w, h)` sheet of other dimensions (within 1e-9 mm) is `E9003`, which names both. A template
  path that does not resolve, or a file that is not a template, is `E6002`.

## Templates

A **template** is the fixed content of a sheet: its border, its zones, and the lines, texts and
fields of a title block. It is written in a `.pdldrw` file of its own, so that many drawings share
it. The standard library has templates (§ Standard templates).

```
pardl 0.2

template iso_a3 "ISO A3, landscape" size=a3 orientation=landscape {
  border left=20 mm right=10 mm top=10 mm bottom=10 mm
  zones columns=8 rows=6
  rect at=(230 mm, 10 mm) size=(180 mm, 40 mm) weight=thick
  line from=(230 mm, 30 mm) to=(410 mm, 30 mm)
  text "Title" at=(232 mm, 26 mm) height=2.5 mm
  field title at=(232 mm, 20 mm) height=5 mm default=model.title
  projection_symbol at=(380 mm, 15 mm) height=10 mm
  revision_table at=(230 mm, 50 mm) width=180 mm row_height=7 mm
}
```

`template <name> ["<title>"] size=... [orientation=...]` takes `size=` and `orientation=` as a sheet
does; a template's sheet is that size, and its content lies in that sheet's coordinates. Its
statements:

| Statement | Arguments | Meaning |
| --- | --- | --- |
| `border` | `left=`, `right=`, `top=`, `bottom=`: non-negative lengths | the **frame**: the rectangle inside the sheet edges at these distances (ISO 5457: 20 mm on the left for filing, 10 mm elsewhere). At most once (`E2303`). |
| `zones` | `columns=`, `rows=`: positive integers | the grid reference zones along the frame (below). Only with a `border`; at most once (`E2303`). |
| `line` | `from=(x, y)`, `to=(x, y)`, `weight=thin\|thick` | a straight line |
| `rect` | `at=(x, y)`: lower left corner, `size=(w, h)`: positive lengths, `weight=thin\|thick` | the four sides of a rectangle |
| `text` | a string, then `at=(x, y)`, `height=`: positive length, `align=left\|center\|right` | fixed lettering |
| `field <name>` | `at=(x, y)`, `height=`, `align=`, `default=<binding>` | lettering filled in from the drawing: the title block's value for `<name>`, else the `default=` binding (§ Bindings), else empty |
| `projection_symbol` | `at=(x, y)`: the centre, `height=`: positive length | the symbol of the drawing's projection method (below) |
| `revision_table` | `at=(x, y)`: lower left corner, `width=`, `row_height=`: positive lengths | where the revision table is drawn (below). At most once (`E2303`). |

- Points are written `(x, y)` with two lengths. `weight=` defaults to `thin`, `align=` to `left`.
  Required arguments are the frame margins of `border`, `columns=` and `rows=`, `from=` and `to=`,
  `at=` and `size=` of `rect`, the string and `at=` and `height=` of `text`, `at=` and `height=` of
  `field`, `projection_symbol` and `revision_table`, and `width=` and `row_height=`. A missing,
  unknown or repeated argument, a value of the wrong kind or outside its rule, and `zones` without
  `border` are `E9001`; an unknown `weight` or `align` is `E2501`.
- Field names are unique in a template (`E2101`). Templates hold no parameters and no expressions
  other than literal quantities and numbers.
- Every point of a template's content (line ends, rectangle corners, the anchors of texts, fields,
  the symbol and the table, and the frame) lies on its sheet, within 1e-9 mm: anything else is
  `E9008`.
- Any other statement in a template is `E1201`.

**Lettering.** A text or field is one line of lettering of ISO 3098 type B, upright, `height=` its
capital height. `at=` is the left end (`align=left`), the middle (`center`) or the right end
(`right`) of its baseline.

**Lines.** `thin` and `thick` are the line widths of the drawing's standard: 0.25 mm and 0.5 mm
under `iso` (ISO 128-20, line group 0.5) and 0.3 mm and 0.6 mm under `asme` (ASME Y14.2). The frame
is a thick line.

**Zones.** `zones columns=n rows=m` divides the frame into n equal columns and m equal rows.
Columns are numbered 1 to n from the left, rows lettered from the top, A, B, ... skipping I and O
(ISO 5457, ASME Y14.1). The **zone** of a point inside the frame is its row letter and column
number, `C4`; a point on a line between two zones lies in the zone to its right and below it, and a
point on the frame's right or bottom side in the last column or row.

**Projection symbol.** With h its `height=`, the symbol is a truncated cone drawn in two views,
around the centre `at=`: a side view, an isosceles trapezoid of length h whose parallel sides are h
(the large end, on the right) and h/2 (the small end, on the left), and an end view, two concentric
circles of diameters h and h/2. The views lie h/2 apart, their centres on one horizontal line through
`at=`, the symbol's whole width (2.5 h) centred on `at=`. In first-angle projection the end view is
on the right of the side view, in third-angle projection on its left (ISO 5456-2, ASME Y14.3). A
thin chain line, the axis, runs through both views.

**Revision table.** The table is drawn upward from `at=`: a heading row, then one row per revision
in the order of the drawing's `revision_table`, each `row_height=` high and `width=` wide. Its columns,
left to right, take these shares of the width: `rev` 0.1, `date` 0.2, `text` 0.55, `by` 0.15; the
heading row holds their names, `REV`, `DATE`, `DESCRIPTION`, `BY`. Its lettering is 0.5
`row_height` high, left aligned, 0.2 `row_height` from each cell's left and bottom side.

## Title block

```
title_block owner="Acme" drawn_by="R. Miller" date="2026-11-25" number=model.meta.number
```

`title_block` gives the values of the templates' fields by name: each `<field>=<value>` fills the
field of that name on every sheet whose template has it. A value is a string or a binding
(§ Bindings). A field that the title block does not give shows its template's `default=`, else
nothing.

- A name that no sheet's template has as a field is `E9005` (the message lists the nearest field
  names); a value that is neither a string nor a binding is `E9001`; a binding the table below does
  not have is `E9004` (with the nearest names).
- A binding of the title block that resolves to nothing (an unset metadata key, a part without a
  material, a model without a mass, a drawing without a revision) leaves the field empty and is
  warning `W9006`. A template's `default=` that resolves to nothing leaves its field empty without a
  warning.

### Bindings

A binding names a value of the drawing, its sheet or its model, written as a reference:

| Binding | Text |
| --- | --- |
| `model.name` | the model's name |
| `model.title` | the model's description, the string after its name (spec/features.md § Part metadata) |
| `model.config` | the name of the configuration the drawing shows; nothing for a model without configurations |
| `model.meta.<key>` | the model's metadata under that configuration, for the keys `number`, `mirrored_number`, `revision`, `vendor` and `vendor_number` (strings, as they are) and `kind` (its word) |
| `model.material` | a part's material name (spec/materials.md); nothing for an assembly |
| `model.mass` | the model's mass: a part's or an assembly's `mass_kg` (spec/assembly.md § BOM, Fields), rounded to 0.001 kg (ties away from zero) and written with three decimals and ` kg`, `0.840 kg` |
| `drawing.name`, `drawing.title` | the drawing's name and title |
| `drawing.revision` | the label of the last row of the revision table |
| `sheet.number`, `sheet.count` | the sheet's number and the sheet count, in decimal |
| `sheet.label` | `<number>/<count>`, `1/2` |
| `sheet.scale` | the sheet's scale text (§ Sheets) |
| `sheet.size` | the size's name in capitals (`A3`, `ANSI B`, with a space for `_`), or `<w> x <h>` in millimetres for a `(w, h)` size, each number written as the scale text's |

Other metadata keys (`mass`, `com`, `color`, extension keys) are not bindings (`E9004`): use
`model.mass` for the mass.

## Revision table

```
revision_table {
  rev "A" date="2026-11-25" text="Initial release"
  rev "B" date="2027-02-03" text="Bore 25H7 was 24H7" by="R. Miller"
}
```

Each `rev "<label>"` is one revision, oldest first; `date=` and `text=` are required strings and
`by=` an optional one (`E9001` otherwise). A label is used once (`E9007`). Any other statement in
the block is `E1201`. A drawing with revisions where no sheet's template has a `revision_table` is
warning `W9009`: the revisions are kept but not shown.

## Views

```
view front on=s1 orient=front at=(120 mm, 150 mm)
view top   on=s1 projected_from=front direction=down
view right on=s1 projected_from=front direction=left gap=25 mm
view iso   on=s1 orient=iso at=(330 mm, 220 mm) scale=1 / 2 hidden=none
view flange on=s2 orient=normal_to(flange.cap_end) up=+X at=(100 mm, 100 mm) tangent_edges=thin
```

A **view** shows the model on a sheet in an orthographic projection: the model's edges and the
outlines of its curved faces, seen from one direction, visible ones as continuous lines and hidden
ones as dashed lines, with centre lines, centre marks and cosmetic threads. A **base view** has
its own orientation and position; a **projected view** is placed beside another view of the same
sheet and looks at the model from that side.

```
view <name> on=<sheet> orient=<orientation> at=(<x>, <y>) [up=<direction>] [scale=<number>]
     [hidden=dashed | none] [tangent_edges=none | thin] [centers=auto | none]
     [exclude=[<instance>, ...]] [explode=<name>] [breaks=[(<a>, <b>), ...]]
     [break_direction=horizontal | vertical] [break_gap=<length>]
view <name> on=<sheet> projected_from=<view> direction=up | down | left | right [gap=<length>]
     [hidden=...] [tangent_edges=...] [centers=...] [breaks=...] [break_direction=...] [break_gap=...]
```

| Argument | Value | Default |
| --- | --- | --- |
| `on=` | the sheet the view lies on | required |
| `orient=` | an orientation (§ Orientations); base views only | required in a base view |
| `up=` | with `orient=normal_to(...)` only: the model direction that points up on the sheet, `+X`, `(0, 1, 1)`, ... | § Orientations |
| `at=` | `(x, y)`: the view's centre in sheet coordinates (§ Placement); base views only | required in a base view |
| `scale=` | a positive dimensionless number, as a sheet's `scale=`; base views only | the sheet's scale |
| `projected_from=` | an earlier view of the same sheet | required in a projected view |
| `direction=` | the side of the parent view where the projected view lies | required in a projected view |
| `gap=` | a non-negative length: the distance on paper between the parent's box and the projected view's box | `20 mm` |
| `hidden=` | `dashed`: hidden lines are drawn, dashed; `none`: they are not | `dashed`, but `none` for `iso`, `dimetric` and `trimetric` |
| `tangent_edges=` | `none`: tangent edges are not drawn; `thin`: they are drawn as thin continuous lines | `none` |
| `centers=` | `auto`: centre lines and centre marks (§ Centre lines and centre marks); `none`: none | `auto` |
| `exclude=` | instances of an assembly that the view leaves out, by path (spec/assembly.md § References): a part instance, a sub-assembly instance with everything in it, a pattern copy or a pattern | none |
| `explode=` | an exploded view of the assembly (spec/assembly.md § Exploded views): the view shows every instance at its exploded placement | none |
| `breaks=`, `break_direction=`, `break_gap=` | stretches of the model the view leaves out (§ Broken views) | none, `horizontal`, `10 mm` |

- A view is a drawing statement; its name is unique among the drawing's sheets and views (`E2101`)
  and is not a keyword of the drawing block (`E1104`). `view` is a keyword inside a drawing block
  only (spec/reserved.md).
- A base view takes `orient=` and `at=` and no `projected_from=`, `direction=` or `gap=`; a projected
  view takes `projected_from=` and `direction=` and no `orient=`, `up=`, `at=` or `scale=`. A
  missing, unknown, repeated or misplaced argument, and a value of the wrong kind or outside its rule,
  are `E9001`. An unknown orientation, direction or value of `hidden=`, `tangent_edges=` or
  `centers=` is `E2501`.
- `on=` names a sheet of the drawing and `projected_from=` a view (a section or an auxiliary view
  too, § Derived views) declared before this one on the same sheet: an unknown name is `E2102` (with the nearest names), a view declared later `E2103`, a
  view on another sheet `E9012`.
- `exclude=` and `explode=` apply to drawings of assemblies (`E9001` in a drawing of a part). An
  unknown instance path or exploded view is `E6001` with the nearest names. A projected view takes
  `exclude=` and `explode=` from its parent and does not take them itself (`E9001`).

### Orientations

A view has three unit vectors in the model frame (the assembly frame for an assembly): the **eye**
`e`, pointing from the model toward the viewer, the **right** `r` and the **up** `u`, the directions
of the sheet's x and y axes in the view, with `r × u = e`. A point `q` of the model lies at
`(q · r, q · u)` in the view, before placement and scale.

| Orientation | Eye `e` | Up `u` | Right `r` |
| --- | --- | --- | --- |
| `front` | `-Y` | `+Z` | `+X` |
| `back` | `+Y` | `+Z` | `-X` |
| `top` | `+Z` | `+Y` | `+X` |
| `bottom` | `-Z` | `-Y` | `+X` |
| `right` | `+X` | `+Z` | `+Y` |
| `left` | `-X` | `+Z` | `-Y` |
| `iso` | `(1, -1, 1) / √3` | below | `u × e` |
| `dimetric` | `(1, -√7, 1) / 3` | below | `u × e` |
| `trimetric` | `(1, -3, 2) / √14` | below | `u × e` |
| `normal_to(<ref>)` | below | `up=`, else below | `u × e` |

- The **front** view looks at the model's `XZ` plane from the side of `-Y`, with `+Z` up; the other
  five follow from it (ISO 5456-2). `iso` is the isometric axonometry of ISO 5456-3 from the front,
  right and top: the model's axes are foreshortened alike. `dimetric` is the dimetric axonometry
  of ISO 5456-3, its `Y` axis foreshortened to half the others. `trimetric` is the direction in the
  table. In these three, `u` is the unit vector of `+Z − (Z · e) e`: the model's `Z` axis points up
  on the sheet.
- `normal_to(<ref>)` looks at a plane straight on. In a drawing of a part, `<ref>` is a planar face
  (spec/naming.md), a datum plane or a connector of the part; in a drawing of an assembly, a frame
  or a plane of an instance (spec/assembly.md § References: `rod.thread_end`, `rod.origin.xy`). For a
  face, `e` is its outward normal; for a datum plane, its normal; for a frame or a connector, its
  `z` axis; for a plane `.xy`, `.yz` or `.xz` of a frame, its normal (`z`, `x`, `y`). A reference
  that does not resolve is `E3001` (`E6001` in an assembly), and one to anything else, a face that is
  not planar included, `E3005`.
- `up=` gives the direction `d` that points up: `u` is the unit vector of `d − (d · e) e`. Without
  `up=`, `d` is the frame's `y` axis for a frame or a connector, and `+Z` otherwise, or `+Y` if `+Z`
  is within 1e-9 of parallel to `e`. A `d` within 1e-9 of parallel to `e` (`|d̂ · e| ≥ 1 − 1e-9`)
  is `E9013`.

### Projected views

A projected view looks at the model from the side of its parent named by `direction=`, turned by a
right angle, as ISO 5456-2 and ASME Y14.3 place the views of a multiview drawing. With `e`, `r`,
`u` the parent's vectors and `d` the model direction of the side (`u` for `up`, `-u` for `down`, `r`
for `right`, `-r` for `left`):

- in **third-angle** projection the projected view's eye is `d` (the view lies on the side it shows
  the model from: the top view above the front view); in **first-angle** projection it is `-d` (the
  top view below the front view);
- for `up` and `down` its right is the parent's `r` and its up is `e' × r`; for `left` and `right`
  its up is the parent's `u` and its right is `u × e'`, with `e'` its eye.

The drawing's `projection=` decides. A projected view takes its parent's scale and its parent's
`exclude=` and `explode=`; it may be the parent of further projected views. With `front` the parent
in first-angle projection, `direction=down` gives `top`, `up` gives `bottom`, `right` gives `left`
and `left` gives `right`; in third-angle projection the other way round.

### Placement

The **extent** of a view is the range of `q · r` and of `q · u` over every point `q` of the solids it
shows: the part's bodies, or the assembly's part instances (not excluded, not suppressed; skeletons
are never shown), at their solved or exploded placements. With `[r0, r1]` and `[u0, u1]` the
extent, the view's **scale** `s` and its **centre** `(cx, cy)`, the model point `q` lies on the
sheet at

    x = cx + s (q · r − (r0 + r1) / 2),   y = cy + s (q · u − (u0 + u1) / 2)

and the view's **box** is the rectangle `cx ± s (r1 − r0) / 2`, `cy ± s (u1 − u0) / 2`: the
extent of the model on paper. A base view's centre is `at=`. A projected view's box lies at `gap=`
from its parent's box on the side `direction=`, centred on the parent's: for `down`, `cx` is the
parent's and the top of its box lies `gap` below the bottom of the parent's box.

On its sheet, a view's box lies within the frame of the sheet's template, or within the sheet if
the template has no `border` or the sheet no template; a box that leaves it by more than 1e-6 mm is
`E9010`. Two boxes of views of one sheet that overlap (in a rectangle wider and higher than
1e-6 mm), and a box that overlaps a `rect` of the sheet's template or the area of its revision table
(from its `at=`, `width=` wide and `row_height=` times the number of revisions plus one high), are
`E9011`, once for each such pair, at the later view, naming both. A view with a caption takes part
with its frame (§ Labels and captions) in place of its box.

### What a view shows

A view's **curves** come from the solids it shows:

- every **edge** (spec/naming.md § Edges: kernel edges that continue one another are one edge),
  except seams and degenerate edges, projected as spec/projection.md § Projecting an edge does with
  the normal `e`: an edge whose projection is a point gives nothing;
- the **silhouette** of every face whose surface normal is perpendicular to `e` along a curve of the
  face (spec/projection.md § Silhouettes gives it for cylinders, cones, spheres and tori with their
  axis along `e`; for any other curved face it is the set of the face's points where the normal is
  perpendicular to `e`, computed within the T2 tolerances of spec/kernel.md). A face whose projection
  is a curve (a plane or a cylinder seen edge on) has no silhouette in a view: its boundary edges
  draw it.

An edge is **tangent** when its two faces are tangent along it: their normals agree within 1e-6
rad at every point. Every other edge and every silhouette is **sharp**.

**Visibility.** A point `p` of a curve is **hidden** when a point of a shown solid lies on the ray
`p + t e` for some `t > ε` (ε = 1e-6 mm, spec/kernel.md): something is between it and the viewer, or
the ray runs along a face. Otherwise it is **visible**. A point where the ray only runs along a face
lies on the projection of that face, which is a curve nearer the viewer; the rule below removes it
there, so the choice never shows.

**Coincidence.** Curves of a view **lie on one another** along a stretch where their projections are
the same curve there, as the near and far edges of a block seen from the front are; curves that
only cross or touch at a point do not, however close they come near it. Projections are compared
within 1e-5 mm, ten times the modeling tolerance: the distance by which the curves of two tools may
differ under T2 (spec/kernel.md). Where curves lie on one another, the stretch is drawn once, by the
first of them in this order:

1. visible before hidden;
2. nearer the viewer: the greater `q · e` at the middle of the stretch;
3. a sharp edge, then a silhouette, then a tangent edge;
4. the curve whose source (§ Identity) comes first in code point order.

Then a **piece** is a maximal connected part of one curve on the sheet that has one visibility and is
drawn. Pieces shorter than 0.01 mm on the sheet are left out, and two pieces of one curve and one
visibility less than 0.01 mm apart are one piece. Lengths are measured on the sheet.

**What is drawn.** Visible sharp pieces are thick continuous lines and visible tangent pieces, with
`tangent_edges=thin`, thin continuous lines. Hidden sharp pieces, with `hidden=dashed`, are thin
dashed lines (ISO 128-20 line types 01.2, 01.1 and 02.1; the visible and hidden lines of ASME Y14.2). Hidden tangent pieces are never drawn. The settings change only what is drawn, never the
pieces.

### Identity

Every curve of a view has a **source**: the model entity it comes from, so that dimensions and
notes can refer to it.

- An edge's source is `edge(<a> & <b>)` with its two faces' IDs in code point order, and the edge's
  ordinal `#k` where several edges join the same faces (spec/naming.md § Edges); an edge of a single
  face is `edge(<a>)`. A face's ID is its primary ID (spec/naming.md: the earliest contributing
  feature), with its ordinal if it is split.
- A silhouette's source is `silhouette(<face>)`; a face with several silhouette curves gives them
  ordinals `#1`, `#2`, ... in the order of spec/projection.md § The pieces, on the sheet.
- In a part with several bodies, the source starts with the body's name and `/`; in an assembly,
  with the instance's path and `/` (`rod/edge(body.cap_end & body.side(s.c1))`), then the body if its
  part has several.

A source stays the same when the model's parameters change within its sweeps
(spec/naming.md § Robustness in the conformance corpus), as the names of its faces do.

### Centre lines and centre marks

With `centers=auto`, a view draws centre lines and marks, as thin chain lines (ISO 128-20 type
04.1, ASME Y14.2 centerline), for the **full faces of revolution** it shows: the cylindrical and
conical faces that go all the way round their axis. Coaxial ones (axes on one line within ε) count
as one group.

- A group whose axis is perpendicular to `e` (within 1e-9) gets a **centre line**: the projection
  of its axis from the smallest to the largest `q · a` over its faces (`a` the axis), lengthened by
  3 mm on the sheet at each end.
- A group whose axis is parallel to `e` (within 1e-9) gets a **centre mark** at the projected axis:
  two lines through it along the sheet's x and y axes, each as long as the group's largest diameter
  plus 6 mm on the sheet. Groups whose axes project to the same point (within ε) give one mark.
- A group whose axis is oblique gets nothing.

Centre lines and marks are drawn whether their faces are visible or hidden, and do not take part in
coincidence.

### Cosmetic threads

A **cosmetic thread** (spec/threads.md) is drawn in the views whose eye is perpendicular to its axis
or parallel to it (within 1e-9), after ISO 6410-1 under `standard=iso` and ASME Y14.6 under
`standard=asme`. Let `d` be its major and `d1` its minor diameter, the **crest** the thread's face
(the cylinder or cone it lies on) and the **root** the crest moved radially by `(d − d1) / 2` toward
the material: inward for an external thread, outward for an internal one.

- **Side on** (eye perpendicular to the axis): the root's two generators, over the thread's length,
  and the **thread limit**: a line across the axis at the thread's end, as long as the crest's
  diameter there.
- **End on** (eye along the axis): the root's circle in the plane of the thread's end nearer the
  viewer. Under `iso` it is an arc of three quarters of a turn, open in the quarter between the
  sheet's `+x` and `+y` directions (from 90° to 360° counterclockwise from `+x`); under `asme` the
  full circle.

A point of these lines is visible or hidden as the point of the crest nearest the viewer that
projects onto it (side on), or as itself (end on). Under `iso` visible root lines and arcs are thin
continuous lines; under `asme` they are thin dashed lines. The thread limit, where visible, is a
thick continuous line. Hidden thread lines are thin dashed lines, drawn with `hidden=dashed`. Thread lines do not take
part in coincidence. A modeled thread is geometry: its edges and faces are drawn like any others.

### View results

What a view gives, by name, under the drawing's configuration:

- its sheet, its scale and scale text, its eye, up and right vectors, its centre and its box (left,
  bottom, right, top in sheet coordinates), and its `hidden=`, `tangent_edges=` and `centers=`
  settings;
- `visible`, `hidden` and `tangent`: the number of visible sharp pieces, hidden sharp pieces and
  visible tangent pieces and their total length on the sheet, whatever `hidden=` and
  `tangent_edges=` draw;
- for each source that has a piece, the total length on the sheet of its visible pieces (tangent
  ones included) and of its hidden pieces;
- its centre lines (their two ends) and centre marks (centre and size), sorted by their first point
  as spec/projection.md § The pieces sorts;
- its thread lines: their number (root lines, root arcs or circles and thread limits) and total
  length on the sheet.

Two tools agree on a view when the counts are equal and every length and coordinate is within 1e-4
mm, or 1e-6 of it relative where that is larger.

## Derived views

```
section sec_a on=s1 of=front cut=line((0 mm, -40 mm), (0 mm, 40 mm)) at=(320 mm, 150 mm)
section sec_b on=s1 of=front cut=pin.origin.xz at=(120 mm, 60 mm) no_section=[pin]
section sec_c on=s2 of=top cut=steps([(-60 mm, 10 mm), (-20 mm, 10 mm), (-20 mm, -10 mm), (60 mm, -10 mm)]) at=(150 mm, 100 mm)
section sec_d on=s2 of=top cut=aligned([(0 mm, 60 mm), (0 mm, 0 mm), (52 mm, -30 mm)]) at=(300 mm, 100 mm)
detail det_e on=s1 of=front center=(35 mm, 10 mm) radius=12 mm at=(330 mm, 60 mm) scale=4
auxiliary aux_f on=s1 of=front normal_to=body.side(s.p.slope) at=(330 mm, 230 mm)
breakout window in=front boundary=circle((0 mm, 10 mm), 15 mm) depth=30 mm
view long on=s3 orient=front at=(210 mm, 150 mm) breaks=[(80 mm, 300 mm)]
```

A **derived view** is made from another view of the same sheet, its **parent**: a **section** shows
the model cut by a plane, or by several, with the cut faces hatched; a **detail** shows a part of its
parent at a larger scale; an **auxiliary view** looks at an inclined plane of the model straight on.
A **breakout** removes material inside a boundary of a view to show what lies behind it, and a
**broken view** (`breaks=`) leaves out stretches of a long model.

```
section <name> on=<sheet> of=<view> cut=<cut> at=(<x>, <y>) [scale=<number>] [label="<letters>"]
        [hatch_angle=<angle>] [hatch_spacing=<length>] [no_section=[<instance>, ...]]
        [hidden=...] [tangent_edges=...] [centers=...] [breaks=...] [break_direction=...] [break_gap=...]
        [flip]
detail <name> on=<sheet> of=<view> center=<point> radius=<length> | size=(<w>, <h>) at=(<x>, <y>)
       [scale=<number>] [label="<letters>"]
auxiliary <name> on=<sheet> of=<view> normal_to=<ref> at=(<x>, <y>) [scale=<number>]
          [label="<letters>"] [hidden=...] [tangent_edges=...] [centers=...] [breaks=...]
          [break_direction=...] [break_gap=...]
breakout <name> in=<view> boundary=circle(<point>, <radius>) | polygon([<point>, ...])
         depth=<length> | depth=to(<ref>) [hatch_angle=<angle>] [hatch_spacing=<length>]
```

- `section`, `detail`, `auxiliary` and `breakout` are drawing statements; `section` is a keyword
  inside a drawing block only and stays a reserved word elsewhere (spec/reserved.md), and `detail`,
  `auxiliary` and `breakout` are keywords inside a drawing block only. Their names share the
  namespace of sheets and views (`E2101`, `E1104`). A section, a detail and an auxiliary view are
  **views**: they may be the parent of a projected view or of another derived view, and what
  § Views says of every view holds for them unless this section says otherwise.
- `of=` and `in=` name a view declared before the statement (`E2102` with the nearest names,
  `E2103` for a later one); a derived view's parent lies on its sheet (`E9012`). A missing, unknown,
  repeated or misplaced argument, a flag other than `flip` on a section, and a value of the wrong
  kind or outside its rule are `E9001`; an unknown value of `hidden=`, `tangent_edges=`, `centers=`
  or `break_direction=` is `E2501`.
- The values `line(...)`, `steps(...)`, `aligned(...)`, `circle(...)` and `polygon(...)` are
  **shape calls** (§ Grammar): the word, `(` directly after it, and values separated by commas.
  They are values of `cut=` and `boundary=` only, not references, and the words are not reserved:
  a shape call as another argument's value, or with a value of the wrong number or kind, is `E9001`.
- A **point of a view** is written `(a, b)`: the model point `q` with `q · r = a` and `q · u = b`,
  in the view's right and up vectors (§ Orientations); in a drawing of a part, a frame or a
  connector of the part (a drawing of an assembly: a frame of an instance, spec/assembly.md
  § References) stands for its origin. A view's points are model coordinates, not sheet
  coordinates, so they stay with the model when the view moves on the sheet.
- A derived view shows the solids of its parent: the part's bodies, or the assembly's part
  instances with the parent's `exclude=` and `explode=` (it takes neither itself, `E9001`). A
  section and an auxiliary view show the whole model, as their parent's solids are before any cut,
  never their parent's breakouts or breaks; a projected view of a derived view likewise. A detail
  shows exactly what its parent shows (§ Details). A detail cannot be the parent of a section, an
  auxiliary view, a breakout or a projected view (`E9001`).

### Sections

A section's **cut** is given in its parent view, where every cutting plane is seen edge on, as a
line:

| `cut=` | The cut |
| --- | --- |
| `line(<p0>, <p1>)` | the plane through the line from `p0` to `p1` and along the parent's eye: a full section |
| `<ref>` | the plane of a reference: a planar face, a datum plane, a built-in plane (`plane.XY`, `plane.YZ`, `plane.XZ`), a frame or a connector (its `xy` plane) or a plane of one (`.xy`, `.yz`, `.xz`), as `normal_to(...)` takes them (§ Orientations); it must contain the parent's eye |
| `steps([<p0>, <p1>, ..., <pn>])` | a stepped section: the planes through the segments of the polyline, three points or more, each segment perpendicular to the one before it (within 1e-9) and each segment parallel to the first running the same way as the first; with three points and the last segment leaving the model, a half section |
| `aligned([<p0>, <c>, <p1>])` | an aligned section: two planes through the segments `p0`–`c` and `c`–`p1`, which meet at `c` at an angle that is not a straight one (its sine more than 1e-9 from zero) |

- The **cut line** is the polyline `p0, p1, ...` (for a reference: the line where its plane meets
  the parent's view plane, from left to right on the sheet, or from bottom to top for a vertical
  one), its first and last segments extended without end. Two points closer than ε, a reference
  whose normal is not perpendicular to the parent's eye (`|n · e| > 1e-9`), steps that are not
  perpendicular or that run back and an aligned cut whose segments lie on one line are `E9014`, naming the angle.
- **Viewing direction.** Seen in the parent, the viewer stands on the left of the cut line, going
  from its first point toward its last, and looks to the right; the material on the left of the
  cut line is removed and the material on its right is **kept**. With `d` the direction of the
  first segment in the model (`d = d_r r + d_u u` for its direction `(d_r, d_u)` in the parent),
  the section's eye is `e_s = e × d`, with `e` the parent's eye. Its right and up are the parent's
  `r` and `u` turned a quarter turn about the cut line, the turn that brings `e` to `e_s`, as a
  projected view folds out of its parent: a vector `v` becomes `(v · d) d + (v · e) e_s − (v · e_s) e`.
  A horizontal cut drawn from left to right in a front view gives the top view of what lies behind
  it, and one drawn from right to left in a top view the front view; an oblique cut gives a view
  turned on the sheet by the cut line's angle. For a reference, `d` follows the cut line's
  direction; the flag `flip` reverses it, and so the side that is kept.
- **Kept material.** For `line` and a reference, the kept material is the solids' material on the
  kept side of the plane: the points `q` with `q · e_s ≤ p · e_s` for a point `p` of the plane. For `steps`, it is the material
  whose projection on the parent's view plane lies on the right of the cut line, an unbounded
  polygon (steps that run the same way never cross themselves). For `aligned`, the material on the right of the cut line is split by the plane through
  `c` along the parent's eye and the bisector of the two segments (the direction of
  `unit(p0 − c) + unit(p1 − c)`): the part on the side of `p0` stays where it is, and the part on
  the side of `p1` is turned about the line through `c` along the parent's eye until the second
  segment lies on the first one's line beyond `c`, so that both planes lie in one. The two parts are
  then shown as two solids, with the sources and prefix of the solid they come from; the centre
  lines, centre marks and cosmetic threads of faces that lie wholly in the turned part are turned
  with it. The faces the split makes on the bisecting plane are not drawn, and
  no curve of them is, like step faces.
- A section shows the kept material of every solid of its parent but the instances of
  `no_section=` (spec/assembly.md § References, as `exclude=`; `E9001` in a drawing of a part,
  `E6001` for an unknown path), which are shown whole and are not cut: shafts, pins, fasteners
  and the like (ISO 128-44, ASME Y14.3). The section is then a view of these solids with its own
  eye, right and up (§ What a view shows, § Placement): its extent is theirs, and its curves are
  their edges and silhouettes.
- **Cut faces.** A face of the kept material that lies on a cutting plane is a **cut face**. A cut
  face on a plane of `steps` that is perpendicular to the first segment is a **step face**: it is
  seen edge on, is not hatched, no curve of it is drawn and it is not one of the section's cut faces
  in its results, so the section shows the planes of a stepped cut as one (ISO 128-44); for a half section, the line between the cut and uncut halves is
  the centre line of the axis there. A section whose cutting planes meet no material is `W9016`.
- **Defaults.** `scale=` is the parent's scale; `hidden=` defaults to `none` (sections do not show
  hidden lines unless asked, ISO 128-44); `tangent_edges=` and `centers=` default as for a view.
  Centre lines and marks of a section are those of the solids before the cut (§ Centre lines and
  centre marks), for the faces of which some part is kept; cosmetic threads likewise.

### Identity of cut faces

A cut face's source is `cut(<view>)`, with `<view>` the section's or breakout's name, and the prefix
of its solid (§ Identity: `rod/cut(sec_a)`). Several cut faces of one solid get ordinals `#1`, `#2`, ...
ordered by their centroids in the model frame (x, then y, then z, rounded to 1e-6 mm), as split faces
are (spec/naming.md); in an aligned section the cut faces of both parts of a solid are counted
together, with their centroids where the section shows them. Every other face of the kept material keeps the source of the model face it is a
part of, and an edge the source of § Identity with these faces: an edge between a face `F` and a cut
face is `edge(<F> & cut(<view>))` (with the two in code point order, and ordinals by the middle of the
edge as spec/naming.md § Edges orders them); an edge between two model faces is the model's edge it
lies on, with that edge's ordinal. In an aligned section the turned part keeps its sources.

### Hatching

Cut faces are hatched with thin continuous lines (ISO 128-50, ASME Y14.2): parallel lines on the
sheet at the **angle** `hatch_angle=` (counterclockwise from the sheet's `+x`, default `45 deg`) and
`hatch_spacing=` apart (a positive length on paper, default `3 mm`). The lines of an angle `α` and a
spacing `s` are the lines `−x sin α + y cos α = k s` for every integer `k`, in sheet coordinates; a
**hatch line** is a maximal segment of one of them inside a cut face as drawn (where an instance of
`no_section=` in front of it hides a part of it, outside that part), and segments shorter than
0.01 mm are left out. Every material is hatched alike (the general hatching of ISO 128-50).

In a drawing of an assembly, the part instances (not skeletons) are numbered from 0 in code point
order of their paths, and instance `k` is hatched at the angle `α + 90° · (k mod 2)` and the spacing
`s · (1 + ⌊k / 2⌋ / 2)`: neighbouring parts always differ, and a part is hatched the same way in every
section of the drawing. The bodies of one part are hatched alike.

### Labels and captions

Sections, details and auxiliary views have a **label**: `label=`, one to three capital letters
other than `I`, `O` and `Q` (`E9001` otherwise), or else the first letter of `A`, `B`, ..., `Z`,
`AA`, `BB`, ..., `ZZ` (without `I`, `O`, `Q`, `II`, `OO`, `QQ`) that no earlier derived view of the
drawing uses and that no `label=` of the drawing names, taking the derived views in statement order.
A label used by two views is `E9015`, naming both (ISO 128-44, ASME Y14.3).

A derived view has a **caption** above it, centred on its box: its anchor is the middle of the
box's top edge raised by 3 mm, its height 5 mm.

| | `standard=iso` | `standard=asme` |
| --- | --- | --- |
| section | `A-A` | `SECTION A-A` |
| detail | `B (2:1)` | `DETAIL B SCALE 2:1` |
| auxiliary view | `C` | `VIEW C` |

A section or an auxiliary view whose scale is not its sheet's adds the scale: ` (1:2)` under `iso`,
` SCALE 1:2` under `asme`. A detail always shows its own scale. The **frame** of a view with a
caption is its box extended upward by 10 mm: what § Placement says of boxes (`E9010`, `E9011`)
holds for the frame.

**In the parent.** A section's **cutting line** is its cut line on the parent's sheet: the inner
points as given, and each end where the line from the next inner point through it leaves the
parent's box, moved 5 mm farther along it (a cut by a reference or `line(...)`: both ends where the
whole line leaves the box, plus 5 mm). It is a thin chain line, thick at its ends and where it
changes direction (ISO 128-44: type 04.2 there, 04.1 between). At each end an **arrow** points in
the viewing direction of that end's plane: with `w` the unit vector on the sheet perpendicular to
the end's segment and on its right (toward the kept material), its tip lies at the end and its tail
at the end `− 10 mm w`, on the side of the viewer. An end of `steps` whose segment is perpendicular
to the first one (the last segment of a half section) has no arrow. A section whose cut line does
not meet the parent's box has no cutting line.

### Details

A detail shows the part of its parent within a **boundary**: the circle of `radius=` about
`center=`, or the rectangle `size=(w, h)` centred on `center=` along the parent's right and up
(`center=` is a point of the parent; one of `radius=` and `size=` is required, `E9001`). Its eye,
right and up are its parent's; its scale is `scale=` (default twice its parent's). Its `hidden=`, `tangent_edges=`
and `centers=` are its parent's. Its **box** is the boundary at its scale, centred on `at=`: a model point `q` lies at `at + s_d (q · r − c_r, q · u −
c_u)` with `(c_r, c_u)` the centre.

A detail shows its parent's curves with their visibility and sources (§ What a view shows, cut into
pieces before any is left out), and its centre lines and marks, thread lines and cut faces, where
they lie within the boundary (closed), at its scale; pieces shorter than 0.01 mm on its sheet are
left out, and pieces of one curve and visibility less than 0.01 mm apart joined. Its cut faces are hatched with their parent's angles and spacings
(on paper), anchored on its own sheet as § Hatching says. A parent with `breaks=` or a breakout cannot
have a detail (`E9001`). In the parent, the boundary is drawn as a thin continuous circle or
rectangle with the detail's label beside it.

### Auxiliary views

An auxiliary view looks at a plane of the model straight on: its eye is that of `normal_to(<ref>)`
(§ Orientations), which must be perpendicular to its parent's eye (`|e_a · e| ≤ 1e-9`, else
`E9014`): the plane is seen edge on in the parent. Its right and up are the parent's turned a
quarter turn about the line `e × e_a`, the turn that brings `e` to `e_a`, as a section's are (a
vector `v` becomes `(v · d) d + (v · e) e_a − (v · e_a) e` with `d` the unit vector of `e × e_a`);
its scale defaults to its parent's. In the parent an **arrow** shows its direction: with
`m` the middle of the projection of the reference on the parent's sheet (a face projects to a
segment; a frame, a connector or a plane is taken at its origin) and `w` the unit vector of `e_a` on the parent's sheet,
its tip lies at `m + 5 mm w` and its tail at `m + 15 mm w`.

### Breakouts

A breakout removes, from the solids of the view `in=` (a base, projected or auxiliary view,
`E9001` otherwise), the material within its boundary and in front of its depth: the points whose
projection on the view lies within `boundary=` (a circle of a point and a radius, or a polygon of
three or more points of the view that does not cross itself, `E9001`) and whose `q · e` is greater
than the depth plane's. `depth=<length>` puts the depth plane that far behind the front of the
view's extent (`max q · e`); `depth=to(<ref>)` puts it through the origin of a frame or connector,
or through the plane of a reference as `cut=` takes it, parallel to the view. The view then shows
the solids with every breakout's material removed: its cut faces lie on the depth planes and are
hatched (`cut(<breakout>)`); the faces the boundary's walls make are seen edge on, and no curve of
them is drawn. The boundary is drawn as a thin continuous freehand line (ISO 128-20 type 01.1).
A breakout that removes no material is `W9016`. A view may have several breakouts; their sources
stay apart by their names. A view's extent (§ Placement) is that of its solids before any breakout.

### Broken views

`breaks=[(a, b), ...]` leaves out the stretches `a < q · r < b` of a base, projected, section or
auxiliary view (`break_direction=horizontal`, the default) or `a < q · u < b`
(`break_direction=vertical`); each stretch lies within the view's extent and they do not overlap
(`E9001`). The parts that are left are placed side by side, `break_gap=` apart on paper (a
positive length, default 10 mm), so the view's box is shorter by `s (b − a) − break_gap` for each
break. With `[r0, r1]` the extent along `r`, the box's left is `cx − w / 2` for its width `w`, and a
model point with `q · r = t`, outside every stretch, lies at

    x = left + s (t − r0 − Σ (b − a)) + n · break_gap

where the sum and the count `n` run over the breaks with `b ≤ t` (likewise along `u` for vertical
breaks). Pieces, centre lines, thread lines and hatch lines are cut at the breaks, and each break is
drawn as two **break lines** across the view's box at `x(a)` and `x(a) + break_gap` (thin
continuous freehand or zigzag lines, ISO 128-20). A projected view of a broken view is placed beside
its box and is not broken itself. Lengths in the model are not changed by a break: what is
measured on a broken view is measured on the model.

### Derived view results

A section, a detail or an auxiliary view gives what § View results gives, and:

- its kind, its parent and its label, and its caption (text and anchor);
- **cut faces** (sections, details of sections, and views with breakouts), in code point order of
  their sources: for each, its source, its area in the model (mm²), its hatch angle (degrees,
  reduced to `[0, 180)`) and spacing (mm), and its hatch lines: their
  number and total length on the sheet; in a detail, the area is the part within the boundary;
- a section: its cutting line's points on the parent's sheet, in the order of its cut line, and its
  arrows (tail and tip), first end first;
  an auxiliary view: its arrow; a detail: its boundary on the parent's sheet (centre and radius, or
  rectangle);
- a view with breaks: the x (or y) of each break line, in order;
- a view with breakouts: for each breakout, its boundary's length on the sheet.

Two tools agree on these as on a view's results; an area to 1e-6 relative or 1e-4 mm², whichever is
larger.

## Standard templates

The standard library (spec/library.md) has these templates, in `library/std/templates/`:

| File | Sheet | Fields |
| --- | --- | --- |
| `iso_a3.pdldrw` | A3 landscape, ISO 5457 frame (20 mm left, 10 mm elsewhere), 8 × 6 zones, ISO 7200 title block, 180 mm wide | the fields below |
| `ansi_b.pdldrw` | ANSI B landscape, ASME Y14.1 frame (0.5 in all round), 8 × 4 zones, title block after ASME Y14.1, 7 in wide | the fields below |

Both have the fields `owner`, `title`, `number`, `revision`, `date`, `sheet`, `scale`, `size`,
`mass`, `material`, `tolerances`, `drawn_by`, `checked_by`, `approved_by` and `document_type`, with
the defaults `title=model.title`, `number=model.meta.number`, `revision=model.meta.revision`,
`sheet=sheet.label`, `scale=sheet.scale`, `size=sheet.size`, `mass=model.mass` and
`material=model.material`; a projection symbol; and a revision table above the title block.

## Results

What a drawing gives, under the drawing's configuration:

- **Sheets**, by name: the sheet's number, its width and height in millimetres, its scale and scale
  text, its template's path (as written) or none, the frame (left, bottom, right and top in sheet
  coordinates) or none, the zones (columns and rows) or none, and the text of every field of its
  template, by field name, in the order of the template.
- **Revisions**: the rows of the revision table, in order, each with its label, date, text and
  `by` (or none).
- **Views**, by name: § View results, and for sections, details and auxiliary views § Derived view
  results; breakouts are given with their view.

## Source hash

A drawing's source hash (spec/bundle.md § Source hash) has, after `text` and an empty `config`
piece, a piece `model` (the source hash of the model under the drawing's configuration, written as
`sha256:` and 64 hexadecimal digits, UTF-8) and, for each sheet's template in sheet order and each
path once, a piece `template:<path>` (the template's source hash, written the same way). A change to
the model or to a template therefore changes the drawing's hash. `bundle.lock` lists a drawing's
model and templates as files it reaches (spec/assembly.md § Version lock).

## Canonical form

The arguments of the drawing statements are ordered (spec/canonical-form.md):

| Keyword | Argument order |
| --- | --- |
| drawing | of, config, standard, projection |
| sheet | size, orientation, scale, template |
| title_block | the fields, alphabetically |
| rev (in `revision_table`) | date, text, by |
| template | size, orientation |
| border | left, right, top, bottom |
| zones | columns, rows |
| line | from, to, weight |
| rect | at, size, weight |
| text | at, height, align (after the string) |
| field | at, height, align, default |
| projection_symbol | at, height |
| revision_table (in a template) | at, width, row_height |
| view | on, orient, projected_from, direction, at, up, scale, gap, hidden, tangent_edges, centers, exclude, explode, breaks, break_direction, break_gap |
| section | on, of, cut, at, scale, label, hatch_angle, hatch_spacing, no_section, hidden, tangent_edges, centers, breaks, break_direction, break_gap, then the flag `flip` |
| detail | on, of, center, radius, size, at, scale, label |
| auxiliary | on, of, normal_to, at, scale, label, hidden, tangent_edges, centers, breaks, break_direction, break_gap |
| breakout | in, boundary, depth, hatch_angle, hatch_spacing |

`drawing`, `template` and `revision_table` blocks are multi-line.

## Diagnostics (E9xxx)

| Code | Meaning |
| --- | --- |
| E9001 | invalid argument of a drawing or template statement: unknown, missing, misplaced, repeated, of the wrong kind or outside its rule |
| E9002 | a drawing without a sheet |
| E9003 | a sheet's template is for another size or orientation (the message names both) |
| E9004 | an unknown binding, or a metadata key that is not a binding (the message lists the nearest names) |
| E9005 | a title-block field that no sheet's template has (the message lists the nearest field names) |
| W9006 | a title-block binding resolves to nothing; the field is empty |
| E9007 | a revision label used twice |
| E9008 | template content outside its sheet |
| W9009 | a drawing with revisions has no revision table on any sheet |
| E9010 | a view's box leaves its sheet's frame (or the sheet) |
| E9011 | a view's box overlaps another view's, a `rect` of the template or the revision table (the message names both) |
| E9012 | a projected view on another sheet than its parent |
| E9013 | a view's up direction is parallel to its eye |
| E9014 | a cut or an auxiliary view that does not fit its parent: a cutting plane or an auxiliary view's eye not perpendicular to the parent's eye, steps that are not perpendicular, an aligned cut whose segments lie on one line, two points of a cut within ε, a breakout depth plane not parallel to its view (the message names the angle) |
| E9015 | a label used by two views (the message names both) |
| W9016 | a section or a breakout that removes or cuts no material |

## Grammar (format 0.2)

```ebnf
drawing_decl    = "drawing" , IDENT , [ STRING ] , [ "of" , "=" , source_call ] , { named_arg } ,
                  "{" , { drawing_item } , "}" ;
drawing_item    = sheet_decl | title_block_decl | revision_table_decl | view_decl | section_decl
                | detail_decl | auxiliary_decl | breakout_decl | reserved_stmt ;
sheet_decl      = "sheet" , IDENT , { named_arg } ;
view_decl       = "view" , IDENT , { named_arg } ;
section_decl    = "section" , IDENT , { drawing_arg | "flip" } ;
detail_decl     = "detail" , IDENT , { drawing_arg } ;
auxiliary_decl  = "auxiliary" , IDENT , { drawing_arg } ;
breakout_decl   = "breakout" , IDENT , { drawing_arg } ;
drawing_arg     = IDENT , "=" , ( shape_call | value_list ) ;
shape_call      = shape_kw , "(" , [ value , { "," , value } ] , ")" ;   (* "(" directly after the word *)
shape_kw        = "line" | "steps" | "aligned" | "circle" | "polygon" ;
title_block_decl = "title_block" , { named_arg } ;
revision_table_decl = "revision_table" , "{" , { "rev" , STRING , { named_arg } , [ ";" ] } , "}" ;

template_decl   = "template" , IDENT , [ STRING ] , { named_arg } , "{" , { template_item } , "}" ;
template_item   = ( "border" | "zones" | "line" | "rect" | "projection_symbol" | "revision_table" ) ,
                  { named_arg }
                | "text" , STRING , { named_arg }
                | "field" , IDENT , { named_arg } ;
```
