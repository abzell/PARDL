# 0059. Sheet metal

- Status: proposed
- Date: 2026-12-17

## Context

#62, #63 and #64 ask for sheet-metal parts: a sheet of constant thickness with flanges, bends, hems,
jogs, reliefs, corners and formed shapes, and its flat pattern, gated by flat lengths within 0.01 mm
of the analytic bend allowance. Two tools must agree on the folded solid and on the flat pattern, and
a conformance case must give both without a CAD kernel's sheet-metal module.

## Options

1. **Model:** (a) a flat blank cut into flat regions and bend zones, each with a rigid fold; the solid
   and the flat pattern both follow from it; (b) the solid alone, unfolded by recognising bends; (c) a
   graph of walls and bends without a blank.
2. **Bend allowance:** (a) the K factor, `θ (R + K t)`, with an optional table of allowances or
   deductions per thickness and radius, interpolated linearly in the angle; (b) the K factor only;
   (c) a table only.
3. **Features:** (a) the usual brake and punch operations, each defined by what it does to the blank
   and the folds (edge, contour and miter flanges, sketched bends, jogs, hems, corners, forms); (b)
   generic solid features on a sheet, checked afterwards.
4. **Reliefs and corners:** (a) constructive: rectangles, obrounds and quarter discs cut from known
   places, closed corners by extending walls to a plane of the other wall; (b) general polygon
   clipping of everything that overlaps.
5. **Forming tools:** (a) a part file with the bodies `form` and `cut`, placed on a face, not
   unfolded, shown as a marker; (b) formed shapes unfolded by stretching.
6. **Flat pattern results:** (a) size, area, outline length, holes, a bend table with each bend's
   line, and form markers, after a deterministic orientation; (b) the outline's geometry itself.

## Decision

- 1(a). A blank makes the flat pattern exact by construction: no unfolding of a solid, no
  recognition. Every piece is a prism or a cylindrical sector, so the solid's volume and box are
  closed-form and a reference model needs only extrusions, revolutions and transforms.
- 2(a). Shops work from either the K factor or a press brake's table; a table of allowances or of
  deductions keyed by thickness and radius is what bend charts give, and linear interpolation is the
  least two tools can agree on.
- 3(a). Generic features would leave the sheet model undefined; the listed operations cover what a
  brake and a punch do, and each says exactly how the blank changes, so the flat pattern follows.
  Holes and cuts through one flat region are kept, since they are what a laser cuts.
- 4(a). Constructive reliefs give exact outlines that two tools compute alike; validity rules (the
  relief fits, the corner is 90 deg, the pieces do not overlap) replace clipping.
- 5(a). A formed shape stretches the material in ways no simple rule unfolds; manufacturing marks its
  place on the blank and forms it afterwards, so the flat pattern carries a marker.
- 6(a). Summary values compare within tight tolerances and show every bend; the outline is
  determined by them and by the model, and a DXF export is the implementation's business.

## Consequences

The format gains the chapter spec/sheet-metal.md (draft), the codes `E8001` to `E8011`, and the
part-level keywords `sheet_metal`, `flange`, `bend`, `flat_pattern` (leaving the reserved words),
`edge_flange`, `miter_flange`, `hem`, `jog`, `corner` and `form`. Thirty-one `sm_*` cases come from
`corpus/tools/gen_sheet_metal.py` and its sheet model `corpus/tools/smlib.py`. Flanges on curved
edges, lofted bends, cross breaks and unfolding of formed shapes are not part of this chapter; a
later chapter may add them as new statements.
