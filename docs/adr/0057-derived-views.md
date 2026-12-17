# 0057. Sections and derived views

- Status: accepted
- Date: 2026-12-15

## Context

#79 asks for section views (full, stepped, aligned and half sections, assembly sections with parts
left uncut), hatching, detail views, auxiliary views, broken views and breakouts, with labels and
arrows after ISO 128-44 and ASME Y14.3, and cut faces with an identity. Each must give results two
implementations compute alike, and each must reuse the visibility and identity rules of views
(ADR 0056) rather than add a second hidden-line model.

## Options

1. **What a section is:** (a) a view of the kept material, a new solid, with the views' visibility
   rules unchanged; (b) the parent view with the cut faces drawn over it.
2. **How a cut is given:** (a) in the parent view, where every cutting plane is a line: a line, a
   stepped polyline, an aligned polyline, or a model plane that contains the parent's eye; (b) as
   planes in the model only.
3. **Viewing direction:** (a) fixed by the cut line's direction (viewer on its left, material on its
   right kept), with `flip` for a model plane; (b) an argument naming the side.
4. **Cut face identity:** (a) `cut(<view>)` with the solid's prefix and ordinals by centroid; (b) the
   cutting plane's reference.
5. **Hatching:** (a) the general hatching of ISO 128-50 for every material, lines anchored to the
   sheet, angle and spacing per section, and a fixed cycle over an assembly's instances; (b)
   patterns per material class; (c) adjacency-based alternation.
6. **Labels:** (a) letters in statement order without I, O, Q, explicit ones reserved, duplicates an
   error; captions in a band above the view that takes part in collisions; (b) names only.
7. **Details, auxiliary views, breaks, breakouts:** (a) a detail is its parent's curves within a
   boundary at a larger scale; an auxiliary view is a view along a plane's normal perpendicular to
   the parent's eye; a broken view removes stretches of the extent and closes them to a gap; a
   breakout removes material within a boundary in front of a depth plane; (b) each with its own
   visibility.

## Decision

- 1(a). A section's visible and hidden lines then follow from the rules every view already has,
  and an implementation needs only a boolean with a half-space or a prism.
- 2(a). This is how a drafter draws a cut, and a stepped, aligned or half section is a polyline; a
  model plane keeps a section associative.
- 3(a). One rule covers every form, and a cut line drawn from left to right in a front view gives the
  top view of what lies behind it.
- 4(a). A cut face is not a model face; its name is the view that makes it, and the edges around it
  are named with it like any edge, so dimensions (#80) can attach to them.
- 5(a). ISO 128-50 hatches every material alike and ASME Y14.2 no longer standardises material
  symbols; the format has no material classes (spec/materials.md). Anchoring the lines to the sheet
  makes their number exact. The cycle `45°, 135°` with growing spacing gives every instance its own
  pattern without computing which parts touch, and keeps a part's pattern in every section.
- 6(a). Labels are what the standards use; reserving explicit letters keeps automatic ones from
  colliding. A fixed caption band keeps the collision check exact without font metrics.
- 7(a). Each is defined through views, so visibility and identity stay one model. Detail and break
  results are computed from the parent's pieces, and lengths in the model are unchanged by breaks.

## Consequences

`section`, `detail`, `auxiliary` and `breakout` become statements of the drawing block, and views take
`breaks=`. View results gain cut faces with areas and hatch lines, cutting lines, arrows, labels and
captions; the corpus checks section areas against closed-form cross-sections and an independent
reader (build123d's section of the same solid). Codes `E9014`, `E9015` and `W9016` are added. A conformance
request names the views it compares (spec/conformance.md), so that a case about one section of a
larger drawing lists only that section.
