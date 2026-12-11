# 0046. Ribs along arcs and splines, webs and draft

- Status: proposed
- Date: 2026-12-11

## Context

`rib` in format 0.1 takes a centerline of straight lines only, dropped along a direction onto a plane
and thickened across the sketch plane. Cast housings use curved ribs, and walls and vanes that stand
on a floor: a curve thickened in its own plane and extruded along the normal. Molded ribs also carry
draft (#24). The format did not fix the order of a sketch chain either, so the names `top<k>` depended
on how the entities were written.

## Options

1. **Curved ribs along a direction:** (a) the region swept by the centerline along the direction down
   to the foot line, which needs the centerline not to turn back; (b) the region between the
   centerline and its projection, whatever its shape.
2. **The thickened chain of a web:** (a) the union of bands of half the thickness about each segment,
   with a disk at each joint (round joins on the outer side) and square ends; (b) offset curves joined
   by extending them to their intersection (mitre joins); (c) the points within half the thickness of
   the chain (round ends too).
3. **The mode:** (a) `thicken=normal` beside `direction=`; (b) a separate statement `web`.
4. **Draft:** (a) as the `draft` feature on the rib's sides, before the rib joins the body; (b) a
   tapered extrusion.
5. **The chain's order:** (a) from the free end first by (x, y), counterclockwise for a closed chain;
   (b) the order the entities are written.

## Decision

- 1(a): every point of the region is the point of the centerline above it moved along the direction,
  so the region has the four sides of format 0.1 (`top<k>`, `end1`, `foot`, `end0`) and a closed-form
  area; a centerline that turns back would fold the region over itself.
- 2(a): round joins exist for every pair of curves (mitres of two arcs need not meet), the region is
  exact for lines, arcs and splines, and square ends meet the walls a web usually runs into.
- 3(a): a web is still a rib, with the same profile, thickness and end arguments; one statement keeps
  the names and the canonical order together.
- 4(a): it reuses a defined operation with a stated neutral plane and pull, so the faces and their
  names are those of the undrafted rib.
- 5(a): the names of segments then follow from the geometry, as the start of a variable fillet does.

## Consequences

- Ribs and webs along curves are exact: an arc web is an annular sector, an arc rib a segment of a
  disk over a trapezoid.
- A sketch's chain order is now defined for ribs; other users of chains keep their own rules.
- A web whose bands of non-neighbouring segments meet is refused rather than merged.
