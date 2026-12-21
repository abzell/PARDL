# 0060. Weldments

- Status: accepted
- Date: 2026-12-20

## Context

#65 asks for weldments: frames of structural members swept from a public profile library, with end
treatments, gussets and end caps, welds, a cut list that feeds the bill of materials, and a corpus case
whose cut lengths and masses are closed forms. Two tools must build the same bodies and the same cut
list from the same text, and a conformance case must give both without a CAD kernel's weldment module.

## Options

1. **Members:** (a) a profile swept along sketch segments and polyline pieces, one body per segment,
   between two end planes; (b) one body per member, its corners filled; (c) generic sweeps along any
   curve, splines and helices included.
2. **Profiles:** (a) a TOML library of the standards' dimensions per shape, five parametric shapes of
   lines and arcs, with the listed mass per length as a check; (b) sketched sections in part files;
   (c) the standards' tables of section properties without geometry.
3. **End treatments:** (a) every treatment sets an end plane (miter, butt, trim to a plane or a
   member), copes subtract the target's outer prism, and the bodies are built from the final planes;
   (b) booleans of members against each other in statement order.
4. **Cut list:** (a) pieces grouped by equal profile, cut length (long point to long point), end
   angles and mass, the children of the part's line in a BOM; (b) one line per body; (c) a separate
   report outside the BOM.
5. **Welds:** (a) the assembly weld of spec/assembly.md between bodies; (b) a new weld statement.

## Decision

- 1(a). Shops cut straight members and roll arcs; a body per segment is one sawn piece, and a body
  between two planes has a closed-form volume (the area times the centroid's length between the
  planes) and cut length. Splines and helices are not how structural sections are bent, and joints at
  an arc's end are tangent, so an arc's ends stay normal to its path and Pappus gives its volume.
- 2(a). Standards publish dimensions, not models; five shapes with fixed fillet rules cover the
  European and American rolled and hollow sections, and their areas are closed forms that the listed
  masses confirm within 2 %. A library is a file, so a shop can add its own.
- 3(a). Planes make the result independent of the order of the bodies, keep cut lengths and angles
  exact, and are what a saw does; a cope is the one treatment that is not a plane, and its target's
  outer prism is the fit a cope makes. Later statements replace earlier ones at the same end, so
  extending and cutting are the same operation.
- 4(a). A cut list groups what a shop cuts once and counts; its lines are the BOM's children of the
  weldment, as for an assembly's `weldment=`, so one BOM shows both.
- 5(a). The welds of assemblies already define common edges, welded lengths and beads; reusing them
  between bodies keeps one definition and one weld table.

## Consequences

The format gains the chapter spec/weldments.md, the codes `E8101` to `E8110`, the part-level keywords
`weldment` (leaving the reserved words), `member`, `trim`, `gusset`, `end_cap` and `weld` in parts,
`members=` and `through=` on `corner`, the standard library's `profiles.toml` and the source-hash
piece `profiles:<path>`. Twenty-six `wm_*` cases come from `corpus/tools/gen_weldments.py` and the
profile tables of `corpus/tools/profiles.py`. Tapered flanges and toe radii of rolled sections are not
modelled; members along splines, twisted members and notches other than copes are not part of the
chapter, and a later chapter may add them as new statements.
