# 0049. The PMI block and how PMI attaches to a part

- Status: proposed
- Date: 2026-12-12

## Context

Phase 3 adds product and manufacturing information: size tolerances, datums, geometric tolerances,
surface finish and notes (requirements, Phase 3). Every kind needs the same things: a place in the
file, names, a way to attach to geometry that survives regeneration, the standard it is written in, and
a result two tools can compare (#56). These are settled once, before the kinds (#57–#60).

## Options

1. **Where PMI lives:** (a) in the part file, in one block; (b) in a separate file next to the part;
   (c) as arguments of the features it describes (`hole ... tol=H7`).
2. **What it attaches to:** (a) faces by persistent name, holes as features of size, and connectors;
   (b) faces only; (c) kernel entities recorded at export.
3. **The standard:** (a) required on the block; (b) a default in `bundle.toml`; (c) a fixed default.
4. **Item names:** (a) a scope of their own; (b) the part's name scope.
5. **A face split by later features, named without an ordinal:** (a) all its pieces; (b) `E3002` as
   elsewhere.
6. **Comparing results:** (a) targets reported by the persistent names they resolve to; (b) by
   geometry (centroids, normals).

## Decision

- 1(a): the requirements lock PMI to semantic IDs in the part file. One block keeps PMI together and
  out of the feature order, so it is evaluated after the last feature like connectors, and a feature
  can be changed without touching its tolerances. A separate file (b) would need cross-file references
  for every target; arguments on features (c) cannot express a tolerance between two features.
- 2(a): a hole is the most common feature of size, and its positions and copies give the counts of a
  callout ("4×") with no extra syntax; connectors place notes and datum targets. Every target is
  resolved by persistent naming (spec/naming.md), never by a kernel's numbering (c). Other features of
  size (widths, grooves) are named by their faces.
- 3(a): a part's PMI means different things under ASME and ISO (the envelope principle, datum rules,
  allowed characteristics). A default in `bundle.toml` (b) would change a part's meaning without
  changing its text or its source hash (spec/bundle.md); a fixed default (c) would let a file look
  complete while meaning one standard to its author and another to the reader. Writing it is one word.
- 4(a): datum letters and short item names (`a`, `flat1`) would clash with parameters and features;
  nothing in an expression needs an item's name.
- 5(a): PMI targets are sets of faces. A datum plane or a finish on a face that a later slot cuts in
  two still means the whole face; requiring an ordinal would force the author to list the pieces and
  would break when a parameter change merges them again. Connectors already take a split face of
  revolution whole (spec/features.md § Connectors).
- 6(a): names are what persistent naming guarantees and what the naming sweeps already compare
  (spec/conformance.md § Names); the kinds add the geometric results they need (nominal sizes, datum
  frames).

## Consequences

- `pmi` leaves the reserved words in format 0.2; `datum_feature` and `gdt` stay reserved at part level
  and become item kinds inside the block in the sections that define them.
- New units `um` and `uin` for finishes and small tolerances.
- New codes `E7001`–`E7005` and `I7001`.
- The corpus gains `pmi` results: per part, per configuration (`configs`) and per sweep parameter set.
