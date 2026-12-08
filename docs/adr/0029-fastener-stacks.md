# 0029. Fastener stacks

- Status: accepted
- Date: 2026-12-08

## Context

`spec/assembly.md` § Fastener stacks sketched a `fastener` statement that places a bolt, washers and a
nut and picks the length from the grip, without saying how the grip is measured, where the parts sit,
how a length is chosen and checked, or what is an error (#47). Two tools must pick the same length and
place the parts identically.

## Options

1. **Measuring the grip:** (a) along the axis line itself; (b) along probe lines parallel to the axis
   at a fixed multiple of the nominal diameter; (c) from the hole features' depths; (d) only by hand
   (`far=`).
2. **The near side:** (a) always the seat's origin; (b) measured like the far side.
3. **Placing the parts:** (a) mates the solver sees; (b) rigid placements after solving.
4. **Length rule:** protrusion in pitches past the nut; engagement in diameters for tapped holes.

## Decision

- 1(b) with (d) as the kernel-free alternative. The axis of a clearance hole runs through empty space,
  so (a) meets nothing; hole features do not know which other parts are stacked (c). Four probes at
  `0.75 d` lie in the material around any clearance hole narrower than `1.5 d` (ISO 273 coarse is
  about `1.1 d`) and under the head and washer. The intersection is exact, so two kernels agree to the
  modelling tolerance. `far=` lets a tool without a kernel, or a designer with an unusual part,
  give the far side directly.
- 2(b). The probes then meet a counterbore's floor (wider than `1.5 d`), so a socket head sunk in a
  counterbore seats correctly without an extra argument; for a plain hole the near side is the seat.
- 3(b). The parts are purchased items that follow their hole; letting the solver see them would add
  six unknowns per part and nothing to solve. Mates and patterns cannot refer to them, which keeps the
  order of evaluation simple: solve, then place stacks.
- 4 as in common practice (protrusion of 1 to 2 pitches; engagement of 1 to 1.5 diameters in steel),
  with defaults 1.5 and 1.0. The shortest standard length that fits is chosen; a blind tapped hole
  limits the length by its measured or given depth.
- Codes: `E6401` (no length fits), `E6404` (the part does not follow spec/library.md or lacks the
  size), `E6405` (a `through` instance is off the axis). `E6402` and `E6403` are kept for routes and
  checks.

## Consequences

- Tools need one new kernel operation: the exact intersection of a line with a solid as depth
  segments.
- Interference checks (§ Checks) must exclude a stack's parts from interference with the holes they
  pass through; that is specified with the checks.
