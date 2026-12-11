# 0042. Cosmetic threads and the table of designations

- Status: proposed
- Date: 2026-12-11

## Context

Only tapped holes carry a thread, as a string the format does not define beyond the tap drill rule
(spec/features.md). Rods, studs, glands and ports need threads on faces that are not holes (#18), and
drawings, PMI and checks need to know a thread's diameters, pitch and extent, the same in every tool.

## Options

1. **Where a thread lives:** (a) a feature `thread` on a cylindrical face; (b) an argument of the
   feature that made the face; (c) a property set on a face with `tag`.
2. **Designations:** (a) a table that is part of the format, with the formulas for the basic
   diameters; (b) designations parsed by rule (`M<d>x<p>`, any numbers); (c) free text.
3. **Outside or inside:** (a) from the face's orientation; (b) an argument `kind=`.
4. **A diameter that does not fit the designation:** (a) a warning; (b) an error; (c) nothing.
5. **Tapered threads (NPT, ISO 7):** (a) now, on cones; (b) later.

## Decision

- 1(a). A thread is often added to a face that a feature made for another reason (a bore by a hole,
  a rod by an extrude), and a feature keeps the order of the model: a thread sees the body as it is
  there. It changes no geometry, so its result is the body before it with the same names.
- 2(a). `spec/tables/threads.toml` (ISO 261 metric, ASME B1.1 Unified, ISO 228-1 G), with a
  `version` like the hole tables (ADR 0039). A table refuses designations that do not exist
  (`M24x1.75`), which a rule cannot, and gives each family's pitches; the basic profiles give d2 and
  d1, so the table holds only the major diameter and the pitch. Tapped holes take the coarse metric
  pitch from it.
- 3(a). The face says it; an argument could contradict it.
- 4(a) `W5009`. A rod turned undersize or a bore drilled to a non-standard size is still a valid
  model; the range (d2 to d outside, d1 to d2 inside) catches a wrong designation or a wrong face.
- 5(b). A tapered thread needs the gauge plane and the taper's start, which belong with the cone
  geometry; deferred with modeled threads and connectors at a thread's start.
- New expected key `threads` (by name), compared like `curves`: only the listed names.
- `thread` is a soft keyword: format 0.2 parts already declare parameters named `thread` (the
  designation of a tapped hole), and reserving the word would make them invalid within the same
  version. It starts a statement where one starts and is a name everywhere else.

## Consequences

- Threads are part data that tools must list identically; the corpus checks every value from the
  table and the formulas.
- The table is versioned with the format; a corrected value needs a new `version`.
- Modeled threads (spec/curves.md) can build on the same data: the profile, pitch and hand.
