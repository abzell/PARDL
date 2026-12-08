# 0027. Exploded views

- Status: proposed
- Date: 2026-12-08

## Context

`spec/assembly.md` § Exploded views showed the `explode` block and said only that a view is a named,
ordered list of displacements applied after solving. Two tools could not agree on a view without
knowing what a step may move, which frame its direction is taken in, how a radial step chooses each
instance's direction, whether a direction follows earlier steps, how steps combine, and what is an
error.

## Options

1. **What `move=` names:** instances only; or instances, sub-assembly instances (as a whole),
   pattern and mirror copies, patterns by name and nested instances by path.
2. **The point a radial step moves away from:** each instance's centre of mass; its bounding-box
   centre; or the origin of its file's frame.
3. **When directions are evaluated:** in the solved pose; or in the pose left by the earlier steps.
4. **How steps combine:** translations that add up; or rigid motions that compose (rotations too).
5. **Views of sub-assemblies:** applied inside the parent; or only where the assembly is shown.

## Decision

- Option 1, the wide set: a service view usually moves "all the bolts" or "the whole cylinder", and
  naming a pattern or a sub-assembly says that directly. Each instance moves once per step, however
  often it is named, so a pattern and one of its copies in one list do not double its distance.
- Option 2, the origin. A centre of mass needs the geometry and a density (and would make a view
  depend on materials), a bounding box depends on the kernel's tolerances; the origin is in the
  cache and is exact. Bolts and pins, the usual radial case, are modelled with their origin on
  their axis. An origin on the line has no direction and is an error (`E6701`) rather than a
  silent zero.
- Option 3, the solved pose. A step then means the same thing whatever comes before it, the
  displacement of a step can be computed alone, and a view can be checked against the solution
  without replaying it.
- Option 4, translations. An exploded view separates parts along lines; turning them is a pose,
  which joints and configurations already express. Translations commute, so the final exploded
  placement is the solved one plus the sum, and the step order matters only for showing the view
  step by step.
- Option 5, only where shown: a parent's view decides how far its sub-assemblies come apart, and
  applying the children's views too would move them twice in ways the parent's author cannot see.

## Consequences

- A view is computed from the solution and the frames in the cache; no kernel is needed.
- Conformance cases give each step's displacements and each instance's total, in the default and in
  another configuration, and one case per error (`asm_explode_*`, `asm_err_explode_*`).
- Rotating steps, if ever wanted, would be a new argument and a new decision.
