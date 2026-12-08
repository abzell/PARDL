# 0032. Welds

- Status: proposed
- Date: 2026-12-08

## Context

`spec/assembly.md` § Welds named `weld` with `between=`, `type=`, `size=`, `length=`, `side=` and a
`bead` flag, and `weldment=` on instances, but did not say which edges a weld runs along, what an
intermittent weld's length is, what the bead is, where its mass goes, or how a weldment appears in
the bill of materials (#50).

## Options

1. **Path:** (a) explicit edges only (`edges=` naming published edges); (b) the edges where the two
   solids meet, found from the geometry, with explicit edges later.
2. **"Where they meet":** (a) the boundary of the contact area of the two solids; (b) the edges of
   their union along which a face of one meets a face of the other at a concave corner.
3. **Bead:** (a) a right triangle swept along the path; (b) a triangle with its legs along the two
   faces, whatever the corner's angle.
4. **Weldment metadata:** (a) a `weldment` statement with number and description; (b) the name on
   the instances only, for now.

## Decision

- 1(b). Most welds join parts that touch, and the edges then follow from the solved pose without
  publishing anything in the parts. `edges=` needs published edges of parts in assemblies, which no
  other statement uses yet; it is left for a later revision.
- 2(b). A fillet weld sits in a corner: where both solids continue past the edge of the contact area.
  Where one solid ends flush with the other, the faces are coplanar and there is no corner, and (a)
  would weld it. The union's edges, the faces' origins and the oriented normals and in-face
  directions are what every B-rep kernel offers, and the test `(d_A + d_B) · (n_A + n_B) > 0` is
  independent of how a kernel splits faces. It also reaches circular edges (a tube on a plate).
- 3(b). For a right-angled corner it is the right triangle the issue proposed; on other corners the
  legs still lie on the faces. The volumes have closed forms on straight and circular edges
  (`½ s² sin φ` times the length, or times `α ρ` by Pappus), which conformance checks.
- Intermittent welds are counted per common edge: welders lay out the segments along each run,
  and a total over a path of several edges would not say where they go.
- 4(b). The weldment's line takes its name as description; part number and revision for a welded
  item wait for weldment metadata, which can come with drawings (Phase 3) without changing lines.
- The bead is a part instance of kind `exclude`: its mass counts in the assembly and the weldment,
  it is in the scene and the exports, and it adds no BOM line (filler metal is not ordered per
  weld).

## Consequences

- A tool needs the union of two solids with the origin of each face (lineage), and the oriented
  normal and in-face direction of the faces at a point of an edge.
- Weld tables, weldment lines and bead volumes are checked by the corpus; the volumes in closed form,
  checked against build123d.
- `edges=`, weldment metadata, weld symbols on drawings (PMI) and the interference exception for
  beads in `check` come later.
