# 0056. Drawing views

- Status: accepted
- Date: 2026-12-15

## Context

#78 asks for the views of a drawing (ADR 0055): base, projected and axonometric views, what a view
shows (visible and hidden edges, tangent edges, silhouettes, centre lines, cosmetic threads), an
identity for every curve so that dimensions (#80) can attach to it, assembly views, and hidden-line
results that two implementations compute alike within a stated tolerance. Hidden-line removal is
numerically delicate: kernels split, merge and classify edges that lie along a face or behind
another edge differently.

## Options

1. **Orientation:** (a) named views fixed in the model frame (`front` looks along +Y, Z up), the
   axonometries of ISO 5456-3 and a view normal to a plane or frame; (b) a free camera only.
2. **Projected views:** (a) a parent and the side it lies on (`direction=`), the eye following from
   the projection method; (b) the eye given, the side derived.
3. **Placement:** (a) a view's centre is the centre of the model's extent on paper, projected views
   placed by a gap; (b) the model origin at `at=`.
4. **Visibility:** (a) a point is hidden when a point of the model lies on its ray toward the viewer,
   and curves that lie on one another are drawn once, by a fixed order; (b) the result of a kernel's
   hidden-line algorithm.
5. **Identity:** (a) every curve names its model entity, `edge(a & b)` or `silhouette(face)`, with
   the instance path in assemblies; (b) numbered curves.
6. **What is compared:** (a) per view: piece counts, total lengths, the length of every source,
   centre lines and marks, thread lines; (b) every curve's geometry.
7. **Collisions:** (a) views must keep within the frame and clear of each other, of the title block
   and of the revision table (errors); (b) warnings; (c) not checked.

## Decision

- 1(a). Named views are what drawings use, and a fixed frame makes them the same in every tool; the
  ISO 5456-3 axonometries are exact directions. `normal_to(...)` gives the true shape of an inclined
  face, as an auxiliary view does, and `up=` turns it.
- 2(a). Writing the side is how a drafter places a view; first- and third-angle projection then
  differ only by the sign of the eye, as ISO 5456-2 and ASME Y14.3 define them.
- 3(a). The extent is exact (the support of the solids in two directions), independent of how a
  kernel splits curves, and keeps a view inside its box; the box is what layout and collisions need.
- 4(a). The rule defines the result without reference to an algorithm: a point that only touches a
  face along its ray lies on a nearer curve, which the coincidence order keeps, so the uncertain
  cases never show. Pieces under 0.01 mm are dropped, below any drawing's resolution.
- 5(a). The names are those of spec/naming.md, so they survive parameter changes, and they are what
  a dimension (#80) will refer to.
- 6(a). Totals and per-source lengths catch a wrong classification or a missing curve while staying
  independent of how a curve is split or parametrised; 1e-4 mm is well below what a drawing shows.
- 7(a). An overlapping view is unreadable, and the check is exact on the boxes; the #84 gate asks for
  drawings without collisions.

Shaded views are not part of the format: a drawing is a line drawing, and every result above is a
line. Cosmetic threads follow ISO 6410-1 or ASME Y14.6 by the drawing's standard; a thread seen
obliquely shows no thread lines, as neither standard draws them there.

## Consequences

`view` becomes a statement of the drawing block. Drawing results gain `views`; the conformance
runner compares them at 1e-4 mm, and `corpus/tools/compare_reference.py` cross-checks each view's
total visible and hidden length against an independent hidden-line drawing (build123d). Codes
`E9010` to `E9013` are added. Sections and derived views (#79) reuse the identity and visibility
rules.
