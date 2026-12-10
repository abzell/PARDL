# 0037. Multi-body parts, body booleans, split and move

- Status: proposed
- Date: 2026-12-09

## Context

Every solid feature of format 0.1 combines with the one body of its part (spec/features.md). Tool
bodies, weldment members, imported solids kept apart, and the halves of a split need several bodies
in one part, with statements that combine, cut, remove and place whole bodies (#11, #12). Files
without bodies must keep their meaning, names and geometry exactly (spec/versioning.md).

## Options

1. **Naming a new body:** (a) `body=new:<name>`; (b) a separate argument `new_body=<name>`.
2. **Body names:** (a) declared names in the part's scope; (b) a scope of their own.
3. **Body of a detail feature:** (a) always `body=` (default `main`); (b) the body that holds the
   faces it refers to, `body=` where that is not clear.
4. **Operation words of `boolean`:** (a) `union|subtract|intersect`; (b) `add|subtract|intersect`.
5. **Mass of overlapping bodies:** (a) the union counted once; (b) the sum over bodies.
6. **Split by:** (a) a plane; (b) a plane or a tool body.

## Decision

- 1(b). `new:` has no place in the grammar (a colon is not a token), and an argument of its own says
  at a glance which feature starts a body.
- 2(b). A body is not a feature: the halves of a split are `<split>.above`/`.below`, a copy is named
  by `copy=`, and `main` exists without a declaration. Keeping body names apart means no 0.1 file can
  clash with them, and the checks that they exist belong to regeneration (a configuration may
  suppress the feature that starts a body), which reports `E3001` like any reference that does not
  resolve.
- 3(b). A fillet names its edges, and the edges say which body they are in; requiring `body=` on
  every detail feature of a single-body part would change nothing and add noise. Semantic IDs are
  kept per body (a split leaves the same ID in both halves; a kept tool leaves its faces in two
  bodies), so a reference is resolved in one body, and a name found in several is `E3002`, fixed by
  `body=`.
- 4(b). The words of the solid features' `op=`, so one vocabulary covers both.
- 5(b). Bodies are separate solids, like the instances of an assembly (spec/assembly.md § Mass
  properties); counting an overlap once would need a boolean of every pair to measure a part.
- 6(a). Splitting by a plane is two half-space intersections with names fixed by the plane's normal.
  A tool body would need an ordering rule for an arbitrary number of pieces; it is left for later.
- `move` takes exactly one of a translation, a right-handed rotation about an axis, or a
  frame-to-frame placement (`from=`, `to=`) from a `csys` or plane to another (connectors are
  evaluated after the last feature, so they cannot be used); `copy=` makes the moved body a new one,
  whose faces are `<move>.<ID>`.
- No new diagnostic codes: an unknown or ended body is `E3001`, a name in several bodies `E3002`, a
  detail feature across bodies `E3005`, conflicting arguments `E5001`, an empty result `E5004`.
- The new statements are part-level keywords from format 0.2, gated by the header (spec/versioning.md).

## Consequences

- A part's result is a list of bodies in a fixed order (creation, a split's halves in place); exporters
  write one solid per body. A tool reports mass properties per body and in total.
- Single-body parts keep their meaning and their geometry: every 0.1 case is unchanged.
- The corpus gains `body_*` cases (corpus/tools/gen_bodies.py) whose `expected.json` lists `bodies`,
  each body's volume, centre of mass, bounding box and solid count, cross-checked against build123d.
