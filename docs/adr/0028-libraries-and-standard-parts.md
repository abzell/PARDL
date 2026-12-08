# 0028. Libraries and standard parts

- Status: proposed
- Date: 2026-12-08

## Context

`spec/assembly.md` reserved `[libraries]` in `bundle.toml` and `lib:` paths but left them a draft
(#46). Fastener stacks (#47), the BOM of real machines and the excavator model need standard purchased
parts that every tool reads the same way: a shared catalogue with sizes, lengths and part numbers.
Open points were how a library is declared and found, whether the standard library must be
declared, how a family's sizes and lengths are expressed (the format has no list-valued parameters),
and what a stack needs to know about a part.

## Options

1. **Sizes and lengths:** (a) a configuration per purchasable item (size, or size and length);
   (b) a configuration per size and a list-valued parameter of standard lengths, which the format
   would have to add; (c) free parameters with ranges, the length set by an override.
2. **The standard library:** (a) always declared in `[libraries]`; (b) implicit, shipped by tools,
   overridable by a declaration.
3. **What a stack reads from a part:** (a) named parameters and connectors by convention; (b) new
   statements (`fastener_spec`) in the part.

## Decision

- 1(a). Every configuration is one item with its own `meta.number`, so a BOM line is right without
  extra rules; the stack's "standard lengths" are simply the lengths of the configurations of a
  size, and no new syntax is needed. Files get long (about 150 configurations for ISO 4762), but they
  are generated, and every configuration is checked as the configuration rules already require.
  (b) would need list values in expressions and a second notion of a valid length; (c) cannot say
  which lengths exist.
- 2(b). A bundle that uses `lib:std/iso4762.pdlprt` works without set-up, and `bundle.lock` still
  records the hash of every standard file used, so a tool update that changes one is reported
  (`W6003`). A bundle that must stay fixed declares `std` with its own copy.
- 3(a). Parameters `size`, `d`, `pitch`, `length`, `h`, `m` and connectors `head_seat`, `tip`,
  `seat_a`, `seat_b` are ordinary statements; any library can follow the convention, and a part that
  does not is reported (`E6404`) when a stack uses it.
- Geometry is simplified (no threads, no chamfers, a cylindrical head for ISO 4762) so the volume,
  area and centre of mass of every standard part have closed forms the corpus can check.
- A `.pdlz` archive as a library stays a draft until a tool reads archives.

## Consequences

- Tools ship `library/std/` and resolve `lib:std/` without a declaration.
- Families beyond screws, nuts and washers (pins, bushings, O-rings, grease nipples) are added the
  same way in later versions.
