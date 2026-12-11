# 0042. Threads and the table of designations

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
5. **Tapered threads (NPT, ISO 7):** (a) on cones, with the diameters at the gauge plane; (b) on
   cylinders, as many CAD systems draw them; (c) left out.
6. **Modeled threads:** (a) a flag on `thread` that cuts the basic profile's screw motion into the
   body; (b) a sweep the user writes along a helix; (c) none.
7. **A connector at a thread:** (a) `connector from=<thread>`, origin at the start, z out of the
   thread; (b) only through `origin=` and `z=` on the face.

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
- 5(a). A tapered thread seals on its taper; the face that carries it is a cone of 1:16, and the
  gauge plane (L1 of ASME B1.20.1, the gauge length of ISO 7-1, or the start of an internal thread)
  fixes its diameters, so the face's diameter there is checked like a parallel thread's. A start at
  the wrong end, a designation for the other side, and a class (these standards have one tolerance)
  are errors; a cone of another taper is `W5009`.
- 6(a). A modeled thread is the same data as a cosmetic one plus one flag, so a part switches between
  them without rewriting the thread. The region is defined exactly in the profile's coordinates and
  the helix (the screw motion of spec/curves.md), not by a sweep a kernel approximates, so its volume,
  area and centre of mass have closed forms up to one quadrature over the profile. The Whitworth form
  is defined from its angle (H = P / (2 tan 27.5 deg), r from the tangency); the standards' printed
  constants disagree with each other by 2e-7 P, enough to leave a sliver at the root. A tapered thread
  stays cosmetic: its form changes along the taper and its standards fix it at the gauge plane only. A
  modeled thread on a face outside the diameter range is an error: the region would not meet the
  face as the profile does.
- 7(a). A fitting's port is placed by its thread; the hole-frame rule gives x, as for holes.
- New expected key `threads` (by name), compared like `curves`: only the listed names.
- `thread` is a soft keyword: format 0.2 parts already declare parameters named `thread` (the
  designation of a tapped hole), and reserving the word would make them invalid within the same
  version. It starts a statement where one starts and is a name everywhere else.

## Consequences

- Threads are part data that tools must list identically; the corpus checks every value from the
  table and the formulas.
- The table is versioned with the format; a corrected value needs a new `version`.
- A modeled thread's faces are named by role (`root`, `flank_start`, `flank_end`, `crest_start`, `crest_end`, `end`);
  kernels split them at the seams of periodic surfaces differently, so the corpus does not count them.
