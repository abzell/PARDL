# 0041. 3D curves, helices and the frame of a sweep

- Status: proposed
- Date: 2026-12-11

## Context

A sweep takes a sketch as its path, so every path is planar (spec/features.md). Hoses, tubes, wires
and springs need paths in space (#14, #15). Two implementations must build the same solid from the
same text, so the curves must be exact, and the way a profile turns along a path must be fixed: a
round section does not show it, any other section does.

## Options

1. **Polyline corners:** (a) circular bends of a given radius, tangent to both legs, as routed parts
   have them (spec/assembly.md § Routed parts); (b) sharp corners, mitred by the sweep.
2. **Spline:** (a) an interpolating cubic with chord-length parameters, C2, natural ends unless a
   tangent is given, defined by its conditions; (b) a B-spline given by poles and knots; (c) whatever
   a kernel's interpolation gives.
3. **Frame along a path:** (a) rotation-minimizing (no twist); (b) Frenet (the normal of the curve);
   (c) a fixed binormal.
4. **Frame along a helix:** (a) the same rotation-minimizing frame; (b) the helical frame, fixed to
   the axis.
5. **Names along a path of several pieces:** (a) `side(<segment>, <piece>)`, merged faces named by
   their first piece with aliases for the others; (b) `side(<segment>)` with ordinals by position.
6. **Placing the profile:** (a) as before, the profile at the start, normal to the path, plus a
   flag-like `align=start` that moves it there; (b) always move it.

## Decision

- 1(a). Bends are what tube and hose drawings give, and the construction already exists for routes:
  one definition for both. A sharp corner cannot be swept without a choice of mitre.
- 2(a). Interpolation through points is what authors write; a definition by its conditions gives one
  curve whatever the representation, and chord-length parameters make the derivative about unit
  length, so a given tangent's length need not be chosen. Kernel interpolations differ in their end
  conditions and parametrization (2(c)), and poles (2(b)) are not something authors write.
- 3(a). It is the only law that is defined on lines (Frenet has no normal there), never flips at an
  inflection, and is exact and simple on lines and arcs: no change along a leg, a rotation about the
  arc's axis around a bend. Paths of legs and bends, the common case, are then built of exact
  surfaces. On plane curves it is the frame of the curve's normals, so sweeps along sketches keep
  their meaning.
- 4(b). A spring's wire and a thread's profile must keep their attitude to the axis; the
  rotation-minimizing frame turns relative to it along a helix (by the torsion), which nobody wants.
- 5(a). A name that says which piece a face comes from survives a change of a radius or a leg, while
  ordinals by position would change with the path. Merging follows spec/naming.md (one surface, one
  face); the first piece names it so the name does not depend on how many pieces it spans.
- 6(a). Existing sweeps are unchanged, and drawing a profile on `plane.XY` for a path that starts
  anywhere stays easy. The start frame uses the hole-frame rule (and the radial direction on a
  helix), so it is the same in every implementation.
- One new code, `E5008`, for curves that cannot be built (with the largest radius that fits where a
  bend does not). Wrong or missing arguments stay `E5001`.
- New `expected.json` key `curves` (each curve's length), so a curve is checked without a sweep.
- Modeled threads wait for threads (#18).

## Consequences

- Volumes, areas and centres of mass of round and rectangular sections along these paths have
  closed forms (Pappus's rules for curved paths), so the corpus does not depend on any kernel's
  sweep. The rectangle's box pins the frame law.
- Splines are not approximated: an implementation computes the spline's conditions itself rather than
  call a kernel's interpolation with different end conditions.
- `curve3d` and `helix` are format 0.2 keywords.
