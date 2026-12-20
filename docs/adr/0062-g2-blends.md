# 0062. G2 blends and conic fillets

- Status: proposed
- Date: 2026-12-20

## Context

#67 asks for curvature-continuous (G2) fillets with a shape parameter, blends between faces that need
not share an edge, and continuity stated as numbers. A circular fillet is G1: the curvature jumps from
0 on a plane to 1/r on the round, which shows as a line in reflections. Modelers offer conic and
"curvature continuous" rounds, each with its own cross-section; as with surfaces (ADR 0061), two tools
agree only if the cross-section is written down.

## Options

1. **G2 fillet cross-section:** (a) the quartic Bézier curve T_a, T_a + ρ(C − T_a), C, T_b + ρ(C − T_b),
   T_b between the circular round's contact points; (b) a clothoid pair; (c) a quintic matching
   arbitrary face curvatures.
2. **Where G2 fillets apply:** (a) straight edges between planar faces, and face blends, whose
   cross-section is one plane curve swept along a line; (b) every edge.
3. **Blend:** (a) the quintic Hermite interpolant across two edges of two faces, its derivatives from
   the faces' conormals and normal curvatures, scaled by the distance between the edges and
   `tangent_magnitude`; (b) a fill with constraints solved by a kernel.
4. **Continuity as a result:** (a) gap, normal angle and normal-curvature jump measured at 101 points,
   with limits; (b) a flag G0/G1/G2.

## Decision

1(a), 2(a), 3(a) and 4(a).

- 1(a). A Bézier curve whose first three and last three control points are collinear has zero
  curvature at its ends, so it joins planes with G2; the quartic is the lowest degree that does, its
  area is a polynomial integral, and ρ moves it from close to the corner to close to the chord. The
  conic with weight ρ/(1 − ρ) is the long-standing ρ of conic rounds (0.5 a parabola), and the
  circular arc stays the default. Clothoids (b) need numerical integration to place; a general quintic
  (c) needs face curvatures that differ along curved edges.
- 2(a). On a straight edge between planes the round is a prism, so its volume is the cross-section's
  area times the length and its continuity exact. Curved edges and curved faces take a `blend`.
- 3(a). The quintic Hermite form is the lowest degree that matches position, first and second
  derivatives at both sides, and its terms are the faces' own geometry, so the blend is defined
  without a solver. Constrained filling (b) is how a tool may build it, but then the result would be
  the filler's; the formula lets any tool check its own approximation.
- 4(a). A flag cannot fail; numbers at fixed points can, and the limits (1e-5 mm, 1e-3 deg, 1e-4 /mm)
  leave room for fitted surfaces while catching a circular round where a G2 one was asked for.

## Consequences

`fillet` gains `continuity=` and `shape=` (spec/surfaces.md § Conic and curvature-continuous fillets),
the format gains `blend` and the result `continuity`, and the corpus gains `srf_g2_blend` (a block
edge with a G2 fillet, volume from the quartic's area), a conic fillet and a blend between two
sheets. Tools that build blends by filling and sewing measure the continuity they reach against the
limits.
