# 0054. Threads by profile and dimensions

- Status: proposed
- Date: 2026-12-15

## Context

`thread ... spec=` accepts only the designations of `spec/tables/threads.toml` (ADR 0042): ISO metric,
Unified, G, NPT and ISO 7. Power-transmission threads (trapezoidal, ACME, stub ACME, buttress),
metric or Unified threads with a pitch the table does not list, multi-start threads and in-house
threads cannot be written, and PMI (spec/pmi.md § Threads) and drawings need them as much as the
designated ones (#145).

## Options

1. **How such a thread is given:** (a) a profile and its dimensions, `form=`, `d=`, `pitch=` or
   `tpi=`, beside `spec=`; (b) more table rows (Tr, ACME, buttress); (c) designations parsed by rule
   (`Tr20x4`, `1-5 ACME`).
2. **Profiles:** (a) defined by formula from d and P, the standards' basic profiles; (b) the design
   profiles with their clearances and root radii.
3. **What the result, PMI and drawings show:** (a) a required `label=`; (b) text generated from the
   arguments.
4. **Classes:** (a) free text; (b) checked per profile.
5. **Tapered threads by profile:** (a) `taper=` with `gauge=`, on cones, as the designations; (b)
   parallel only.
6. **Multi-start threads:** (a) `starts=`, lead n P; (b) `lead=`.
7. **The profile of a designation in the result:** (a) a new key `form` for every thread, with a
   profile `npt_60` for NPT; (b) `form` only for threads by profile.

## Decision

- 1(a). The designations stay, because they make `"M24x2"` mean the same geometry everywhere and
  refuse sizes that do not exist; a table of every power thread and special pitch would never be
  complete, and a parsing rule would let any string through while still failing on special threads.
  The two ways are exclusive (`E5001`), so a thread has one source for its dimensions.
- 2(a). The basic profile is what the existing families use (ADR 0042), and what both mating threads
  share; clearances and root radii depend on the tolerance class. Every profile beside `iso_60` and
  `whitworth_55` has straight flanks and flat crests and roots of equal width, so one formula with
  two flank angles and a height covers trapezoidal, ACME, stub ACME, buttress and the NPT form, and a
  new profile is a row of angles and a height, never a table of sizes. The buttress's asymmetric
  flanks are fixed by role (`flank_end` is the 7 deg load flank on both sides) so that an internal and
  an external thread made with the same arguments mate.
- 3(a). Engineers write these threads in many ways (`Tr20x4-7e`, `1-5 ACME-2G`, `special 1/2-14`), so
  the format carries the text given and does not check it.
- 4(a). The classes of these standards differ per profile and special threads have drawing-specific
  ones; checking only the designations' classes keeps the table the single checked source.
- 5(a). Special taper threads (API, other tapers) work as NPT does: the diameters at a gauge plane, on
  a cone whose taper is checked by `W5009`. `gauge=` defaults to the start, as for internal NPT.
- 6(a). The number of starts is what drawings state, and n P keeps the profile's period P, so the
  removed volume does not change with n while the helices do.
- 7(a). The result says which profile a thread has however it is given; NPT's form (60 deg, flat
  crests and roots, height 0.8 P) is one of the flat profiles, so it gets a name, which also lets a
  special taper thread use it. `family` is `null` for a thread by profile.

## Consequences

The result of every thread gains `form` and `starts`. Implementations build modeled threads of any
straight-flanked profile and of several starts; the conformance cases check them against closed forms
(Pappus's theorem over the trapezoidal space) as well as quadrature. Threads by profile are promoted
with the rest of spec/threads.md (#138).
