# Vertices

Status: **normative** (format 0.2, #23). Decisions: ADR 0040.

Format 0.1 names faces and edges (spec/naming.md) and has no way to refer to a vertex (`E5003`). This
chapter names vertices by the faces or the edge they belong to, adds `query(vertices, ...)`, and lets a
vertex stand for a point where geometry needs one: a connector origin, a datum point, the points of a
datum plane or axis.

```
point p at=vertex(block.cap_start & block.side(s.r.left) & block.side(s.r.bottom))
connector corner origin=vertex(block.cap_end & block.side(s.r.right) & block.side(s.r.top)) z=+Z
connector tip origin=vertex(edge(block.cap_end & block.side(s.r.bottom)), end) z=+Z
connector low origin=vertex(block.side(s.r.left))#2 z=+X
connector far origin=query(vertices, adjacent_to=block.side(s.r.top), nearest=(100 mm, 100 mm, 0 mm)) z=+Z
```

## What a vertex is

The vertices of a shape are the end points of its edges that are not closed curves, with edges as
spec/naming.md § Edges defines them: pieces of one smooth curve between the same two faces are one edge, so
a point where a kernel only cuts an edge (the seam of a periodic surface) is not a vertex. A full circle
has no vertex, nor has any other edge that closes without a corner; the apex of a cone or the pole of a sphere where no edge ends is not a vertex. A vertex
*lies on* a face when it is an end of an edge of that face, and *belongs to* an edge when it is one of
the edge's two ends.

**Position order.** Vertices are ordered by position: x, then y, then z, each rounded to 1e-6 mm. It
gives ordinals and the order of query results, and never depends on kernel numbering.

## Named vertices

| Form | Denotes |
| --- | --- |
| `vertex(<face> & <face> & ...)` | the vertices that lie on every named face (the order does not matter; aliases are accepted) |
| `vertex(<face>)` | the vertices that lie on the face |
| `vertex(<edge>)` | the two ends of the edge |
| `vertex(<edge>, start)`, `vertex(<edge>, end)` | one end of the edge: `start` is the end that comes first in position order, `end` the other |

- The generators are faces, or one edge (a reference to an edge: `edge(...)` or a tag of one);
  a mix, or a vertex among them, is `E3005`. In `vertex(<edge>, ...)` the reference must denote exactly
  one edge (`E3002` with the candidates when it denotes several). A closed edge has no ends: `vertex` of
  it is `E3005`. A second argument other than `start` or `end` is `E2501`.
- When a form denotes several vertices where one is needed, an ordinal `#k` (1-based) selects by
  position order: `vertex(block.side(s.r.left))#2`. Without it that is `E3002`, which lists the
  candidates. A form that denotes no vertex is `E3001`.
- A vertex has no history of its own. Its name is worked out from the faces or the edge each time it is
  used, so it keeps meaning the same corner exactly as long as those names do (spec/naming.md § What
  later features do to IDs).
- `tag` binds a vertex as it binds a face or an edge, and a tag of a vertex is a vertex reference.

## Queries

`query(vertices, ...)` takes these filters; all must hold, also when one is given more than once, and the
result is in position order.

| Filter | Value | Selects |
| --- | --- | --- |
| `created_by` | feature name | vertices that lie on a face with an ID from that feature |
| `adjacent_to` | face or edge reference, or a query for faces or edges | vertices that lie on the face, or belong to the edge; of a query, on any of its faces or to any of its edges |
| `nearest` | point | the single closest vertex (a tie within 1e-6 mm is `E3003`, with the candidates) |

Any other filter (`type`, `normal`, `parallel_to`, `axis`, `radius`, `largest`, `smallest`) is `E3004`.
The count rules of spec/naming.md § Queries apply: `E3003` for nothing or the wrong number.

A query inside a query tells a corner of one piece of a split face from those of the others without an ordinal:

```
query(vertices, adjacent_to=block.cap_end, adjacent_to=block.side(s.r.left),
      adjacent_to=query(faces, normal=+Y, created_by=slot))
```

A query is no generator of `vertex(...)` (spec/grammar.ebnf). The end of an edge that a query finds is
`query(vertices, adjacent_to=query(edges, ...), ...)`, with a face at that end or `nearest` as a further filter.

## Where a vertex goes

A vertex reference stands for its position wherever a point is taken:

- `point p at=<vertex>` (spec/features.md § Reference geometry);
- the points of `plane p through=[...]` and `axis a through=[...]`, and `axis a from=<vertex>`;
- `connector c origin=<vertex>` (spec/features.md § Connectors);
- `nearest=` of a query.

Where a face or an edge is wanted, a vertex is `E3005`; where a point is wanted, a face or an edge is
the rule of that argument (a connector `origin=` takes some faces and edges, spec/features.md).

## Versions

`vertex(...)` and `query(vertices, ...)` are from format 0.2. Under a `pardl 0.1` header they are not
supported (`E5003`), as format 0.1 says.

## Conformance

`corpus/vtx_*` (corpus/tools/gen_vertices.py). The valid case resolves every form above to the same
corners over a sweep of the block's length and height, past a later boss and hole; the invalid cases
cover each code. `corpus/edg_*` (corpus/tools/gen_smooth_edges.py) cover the ends of smooth curves that
kernels store in pieces, and queries inside queries.
