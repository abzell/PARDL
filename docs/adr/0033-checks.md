# 0033. Interference and clearance checks

- Status: accepted
- Date: 2026-12-08

## Context

`spec/assembly.md` § Checks named `check ... interference` and `check ... clearance(a, b) min=` with a
sweep, and reserved `E6403`, but did not say what overlaps count, what `ignore=` takes, what the
distance is between sub-assemblies, which step a result reports, or what a failing check does to the
build (#51).

## Options

1. **Interference measure:** (a) any common point beyond the tolerance; (b) the volume of the
   intersection, compared with a threshold `min_volume=`.
2. **Default threshold:** (a) zero; (b) a fixed small volume derived from the modeling tolerance.
3. **Failing check:** (a) an error that stops the build; (b) an error reported by a geometry check,
   with the assembly still built and every check's values reported.
4. **Order of results:** (a) the order bodies are met in the instance tree; (b) the byte order of
   their paths.

## Decision

- 1(b). A volume has an exact value that every B-rep kernel computes (`boolean` intersect and mass
  properties), so conformance can compare it; "any common point" depends on how a kernel treats faces
  that touch. Parts meant to touch (fastened, coincident, concentric faces) intersect in nothing but
  boolean noise, which the threshold absorbs.
- 2(b). The default `min_volume` is `1000 mm² · t` (`1e-3 mm³` at the default tolerance of
  `1e-6 mm`): the sliver a contact of 1000 mm² misplaced by `t` leaves. It scales with the
  tolerance, is far below any real clash (a 0.1 mm cube), and `min_volume=` changes it per check.
- A weld's bead overlaps the instances it joins by design (its legs lie on their faces); it is never
  paired with them, as ADR 0032 announced. Other deliberate overlaps (a thread modelled as a plain
  cylinder in a tapped hole) are named in `ignore=`, which takes instances, copies, patterns, fastener
  stacks, routes, welds and pairs of them.
- Clearance is the exact minimum distance between the two sets of bodies, zero when they touch or
  overlap. A sub-assembly stands for its bodies, so `clearance(eye, barrel)` works whichever of them
  is a part.
- Sweeps reuse § Joints, Sweeps: each step is solved from the one before, and everything placed after
  the solve (patterns, stacks, routes, welds) is placed again at each step. A check reports its worst
  value and the first step where it occurs.
- 3(b). Checks are requirements of the design, not of its construction: a clash in a draft must not
  hide the BOM, the mass properties or the other checks. A geometry check reports `E6403` per failing
  check and the whole table.
- 4(b). Byte order of paths is independent of how a tool walks the instance tree and of the order in
  which its broad phase finds candidate pairs, so check tables compare exactly.
- Only the checks of the assembly being checked are evaluated: a sub-assembly's checks are written for
  its own context, where a flexible sub-assembly is posed as its own file says.

## Consequences

- A kernel needs the minimum distance between two shapes (`distance`, spec/kernel.md), besides the
  intersection volume it already has.
- How a tool finds the overlapping pairs (bounding-box trees, a broad phase on meshes) is its own
  business; the results are defined on the exact solids.
- The conformance corpus checks overlap volumes, distances and the step of a sweep's minimum in closed
  form, against build123d.
- Checks in configurations other than the one checked, checks between bodies of different
  configurations, and dynamic (swept-volume) interference are left for later.
