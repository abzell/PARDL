# 0043. Grooves and keyways by their dimensions

- Status: proposed
- Date: 2026-12-11

## Context

Hydraulic and mechanical parts are full of grooves (seal and retaining-ring grooves, undercuts at
shoulders, face seal grooves) and keyways (#19, #20). Format 0.1 makes them as a revolve or extrude of
a sketch, which loses the intent, needs a sketch placed by hand on the right plane, and names the faces
by sketch segments. Standards fix many of these shapes (ISO 3601-2 for O-ring housings, DIN 471/472 for
retaining-ring grooves, DIN 509 for undercuts, DIN 6885-1 and ASME B17.1 for keys), but their tables
are sold, not published, and only partial copies of uncertain edition are free.

## Options

1. **Features:** (a) `groove` and `keyway` statements; (b) one `cut` statement with a shape argument;
   (c) none: keep sketches.
2. **Sizes:** (a) dimensions only (`width=`, `depth=`, radii); (b) tables of the standards in the
   format, sizes by designation; (c) both.
3. **Where a groove sits:** (a) `from=` an end of the face and `at=` the distance to the near flank,
   as a thread starts; (b) a sketch point; (c) a datum plane.
4. **Keyway depth:** (a) from the crest line, as drawings and the key standards measure it; (b) from
   the axis; (c) from the bottom of the shaft.
5. **The keyway's angle:** (a) `angle=` from the hole-frame `x` about the oriented axis; (b) a
   direction vector; (c) from a sketch.

## Decision

- 1(a). The two shapes recur in almost every shaft and housing; features keep the intent, place
  themselves on the face, and give their faces names that say what they are (`floor`, `flank_near`,
  `side_a`).
- 2(a). A table belongs in the format only when its values can be cited from the standard itself, in
  the edition named; for these standards they cannot be, here. With dimensions a model states the
  values it uses, whatever their source, and the shapes (a rectangular groove with corner radii and
  edge breaks, an undercut with a corner radius and a run-out, keyseats with round, square or sled
  ends) are exact.
- 3(a). The same rule as threads (spec/threads.md): `from=` is the end the shop measures from, and
  the groove sees the body as the features before it leave it.
- 4(a). The crest line is where a depth gauge rests, and it makes `depth` the value printed on a
  drawing of the keyseat.
- 5(a). The frame is the one connectors and threads use, so a keyway and a connector at the same
  shaft agree on `x` without a separate convention.

## Consequences

- `groove` (soft, since parts name features `groove`) and `keyway` are keywords of format 0.2.
- The regions are exact, so conformance cases give closed-form or quadrature measures and need no
  kernel's tolerance beyond ε.
- A model that follows a standard's table carries the table's values as dimensions.
