# 0040. Vertices named by their faces or their edge

- Status: accepted
- Date: 2026-12-10

## Context

Format 0.1 names faces and edges and refuses vertices (`E5003`). Connector origins at a corner, datum
points on geometry, and later `project`, vertex blends and GD&T datum targets need them (#23). A name
must keep meaning the same corner when parameters change, without depending on kernel numbering.

## Options

1. **Identity:** (a) derived from faces (or an edge) every time it is used; (b) a lineage of its own,
   recorded per feature like face IDs.
2. **Which vertices exist:** (a) the ends of edges that are not closed, with edges merged as
   spec/naming.md merges them; (b) whatever the kernel stores.
3. **Edge ends:** (a) `start` and `end` by position order; (b) by the edge's parametrisation.
4. **Choosing among several:** (a) ordinals by position order, as for faces and edges; (b) the first
   the kernel lists.

## Decision

- 1(a). Every vertex lies where edges end, and edges are named by their faces, so faces are enough. No
  feature has to record what it does to vertices, and a vertex keeps its meaning exactly as long as its
  faces keep theirs.
- 2(a). Kernels cut closed curves at seams that lie in different places; counting those points would
  make names and counts differ between kernels. The corpus already counts vertices this way.
- 3(a). The direction of an edge's parametrisation differs between kernels; position order does not.
  (It also gives fillets with a varying radius a kernel-independent start, which #22 can reuse.)
- 4(a), with `E3002` listing the candidates when an ordinal is missing, as for faces.
- Queries take only the filters that mean something for a point: `created_by`, `adjacent_to`,
  `nearest`. Size and direction filters are `E3004`.
- Vertex references are from format 0.2; under 0.1 they stay `E5003`.

## Consequences

- One reference form more; no new diagnostic codes.
- A vertex reference fails (`E3001`) or needs an ordinal (`E3002`) exactly when its faces do or when a
  change of topology adds or removes corners on them; the sweep of `vtx_corners` checks a case where it
  does not.
- The corpus gains `vtx_*` cases (corpus/tools/gen_vertices.py).
