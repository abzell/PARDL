# 0025. Kernel-independent topology counts

- Status: accepted
- Date: 2026-12-07

## Context

The corpus checks exact `solids`, `faces`, `edges` and `vertices` counts for the eight primitives
(`corpus/README.md`). They were the counts a particular modeller reports: a cylinder's side has one
seam edge, a sphere's poles are degenerate edges, so `prim_cylinder` expected 3 edges and 2 vertices.
A conforming tool on a kernel that splits periodic surfaces differently, or has no seam edges, failed
the corpus while following the specification. That contradicts the locked decision that the format
never encodes the behaviour of a particular geometry kernel (requirements section 2) and the rule
`spec/naming.md` already uses, which counts connected pieces of one surface however a kernel stores
them. (#119)

## Options

1. Count by a kernel-independent rule: faces as connected pieces of one surface, edges as maximal
   curves between two different faces (no seams, no degenerate edges), vertices as end points of edges
   that are not closed curves. Keeps all four counts; needs a precise rule.
2. Check only `solids` and faces counted as connected pieces; drop edge and vertex counts. Simpler, but
   loses checks that catch a missing or extra edge.
3. Keep the counts of one modeller as a baseline. Simplest, but not kernel-independent.

## Decision

Option 1. The rule is in `corpus/README.md` § Topology. A full circle is one edge with no vertex; a
pole or an apex is neither an edge nor a vertex. The expected counts are derived from each primitive's
profile in its generator and asserted against a table, and the build123d reference models count by the
same rule, so the cross-check compares counts rather than storage.

## Consequences

`prim_cylinder`, `prim_cone`, `prim_sphere`, `prim_torus` and `prim_tube` have new counts; the block,
wedge and hexagonal prism are unchanged. Tools that compared raw kernel counts must count by the rule.
The other cases check only `solids`, which every kernel counts alike.
