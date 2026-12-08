# 0030. Assembly-level features

- Status: proposed
- Date: 2026-12-08

## Context

`spec/assembly.md` § Assembly-level features listed `hole` and subtracting `extrude` with `affects=`
but did not say which planes they stand on, where the tool is when the parts move, what a cut does
to connectors and mates, how patterns work, or how a machined part appears in the bill of materials
(#48). Match drilling (one hole through several stacked parts) is the common case.

## Options

1. **Planes:** (a) only connector planes; (b) connector planes and published planar faces; (c) any
   face of an instance by persistent name.
2. **Order:** (a) cut before solving, so mates see the cut parts; (b) solve first, then cut.
3. **What is cut:** (a) the instances in `affects=` only; (b) everything the tool meets.
4. **BOM:** (a) one line per part file, a flag on the line; (b) machined instances on their own line,
   keyed by the features that cut them; (c) a new part number.

## Decision

- 1(b). An assembly refers to instances only through their interface (principle 1): connectors and
  published geometry. Raw faces (c) would make an assembly break when a part is remodelled. The
  frame of a published planar face is the part hole frame, taken in the assembly's frame, so a hole
  on a face of an assembly behaves as on a part.
- 2(b). The tool is placed from the solved pose, so it cannot change the solve that places it (no
  cycle), and a connector made from a hole keeps its frame even where the assembly cuts the hole
  away. A cut that should drive a mate belongs in the part.
- 3(a). The designer says which parts are machined together; a tool that passes near another
  part must not cut it silently. A listed instance the tool misses is a warning (`W6017`): the
  assembly still builds, but the list is probably wrong.
- 4(b), one line per machined instance. The machined part is still the part with the same number
  (the drawing adds the operation), but an instance machined in the assembly is not interchangeable
  with a plain one, and two instances cut by the same feature are generally cut differently (a blind
  hole through one plate into the next), so each is a line of its own, with the mass of its cut
  solid. The features that cut it name the operation; no new number is invented. The canonical BOM
  gains the field `machined` (`[]` on every other line).
- Only `hole`, subtracting `extrude` and linear and circular patterns of them are allowed: they are
  what assembly drawings call for (drilling, reaming, milling a relief through a welded frame), and
  adding material in an assembly would create a part that has no file. Other statements are `E5003`.

## Consequences

- Tools regenerate each affected instance as its own part solid minus the tools taken into its frame;
  a cache key for the cut solid must cover the part's key and the features' tools.
- Every BOM document gains the field `machined`; the BOM cases are regenerated.
- Conformance cases give the cut volumes in closed form and check them against build123d.
