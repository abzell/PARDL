# 0038. Extrude end conditions up to faces, the next face and bodies

- Status: proposed
- Date: 2026-12-10

## Context

Format 0.1 ends an extrusion at a distance, past the body, or at a plane parallel to the profile
(spec/features.md). Bosses on cast housings, ribs under a curved roof and pockets that break into a
bore need ends on curved faces, a set distance short of a face, at the next face of the body, and at
another body (#16). The definitions must not depend on how a kernel builds the solid.

## Options

1. **Shape of the end:** (a) each point of the profile ends where its own ray first meets the
   target (a pointwise end); (b) the target split off a long prism, whatever piece holds the profile.
2. **Unreached target:** (a) an error; (b) end the unreached rays at `through_all`.
3. **Offset:** (a) a translation of the target along the direction; (b) a parallel surface of the
   face at that distance.
4. **The next face:** (a) pointwise, each ray's first qualifying hit on any face; (b) one face
   that lies across the whole profile, the nearest such face.
5. **Direction of `to_next` and `to_body=`:** (a) the profile normal, with a `reverse` flag; (b)
   whichever way some ray first meets the body.

## Decision

- 1(a). It is defined on rays alone, so two kernels agree on the region whatever they compute it
  with, and it gives closed-form volumes for the conformance cases. A kernel may build the solid by
  splitting a long prism by the target; for a target across the whole profile the result is the same.
- 2(a), new code `E5007`, with the share of the profile reached. Continuing some rays would make a
  shape the author did not draw.
- 3(a). A translation is exact for every surface type: T(p) - offset. A parallel surface of a B-spline
  is an approximation that kernels compute differently, and it can intersect itself.
- 4(b). One target face keeps one `cap_end` and makes `to_next` the same as `to=` that face, which
  an author can check. A pointwise next face would give an end cap made of patches of several faces
  and would change with every small step in the body. "Qualifying" hits enter the body for adding and
  leave it for cutting: a rib stops where it meets material, a pocket where it breaks into a cavity.
  Two faces at the same smallest distance are an error, not a choice by face order, which depends on
  the kernel.
- 5(a). Seen from inside a hollow body every direction meets it; a flag says which way without a
  search. `to=` keeps its 0.1 behaviour of going toward the target.
- `draft=` stays limited to a distance or a parallel plane (`E5003` otherwise) until a drafted end on
  a curved face is defined.
- The new arguments are from format 0.2; `to=` under a 0.1 header keeps its 0.1 meaning.

## Consequences

- Each new kind of end is one more way to state the same sort of extrusion; names do not change
  (`cap_end` is the end patch).
- The corpus gains `ext_*` cases (corpus/tools/gen_end_conditions.py). Their volumes, centres of mass
  and boxes are closed form and cross-checked against build123d.
