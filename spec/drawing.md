# Drawings

Status: **draft** (format 0.2, #69: #77). Decisions: ADR 0055.

A **drawing** shows a part or an assembly on sheets of paper, the way a workshop or a supplier reads
it: views, dimensions, notes and tables around a title block. A drawing is a file of its own, beside
its model; everything it shows is computed from the model and refers to the model's entities by
their persistent names (spec/naming.md), so a drawing follows its model when the model changes.

This chapter defines drawing files, sheets, templates, the title block and the revision table.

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
  is `E0103`. Inside a drawing block, the drawing statements below are keywords; elsewhere `view`
  and `section` stay reserved words (spec/reserved.md).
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

- A drawing has at least one sheet (`E9002`). Sheets are numbered 1, 2, ... in the order of their
  statements; a drawing's sheet count is the number of its sheets.
- `title_block` and `revision_table` may each appear once (`E2303`). Names of sheets are unique in
  the drawing (`E2101`) and are not keywords of the drawing block (`E1104`).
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

## Grammar (format 0.2)

```ebnf
drawing_decl    = "drawing" , IDENT , [ STRING ] , [ "of" , "=" , source_call ] , { named_arg } ,
                  "{" , { drawing_item } , "}" ;
drawing_item    = sheet_decl | title_block_decl | revision_table_decl | reserved_stmt ;
sheet_decl      = "sheet" , IDENT , { named_arg } ;
title_block_decl = "title_block" , { named_arg } ;
revision_table_decl = "revision_table" , "{" , { "rev" , STRING , { named_arg } , [ ";" ] } , "}" ;

template_decl   = "template" , IDENT , [ STRING ] , { named_arg } , "{" , { template_item } , "}" ;
template_item   = ( "border" | "zones" | "line" | "rect" | "projection_symbol" | "revision_table" ) ,
                  { named_arg }
                | "text" , STRING , { named_arg }
                | "field" , IDENT , { named_arg } ;
```
