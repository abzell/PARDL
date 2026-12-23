# 0065. How a guide turns the profile of a sweep

- Status: accepted
- Date: 2026-12-23

## Context

`guide=` "controls the orientation of the profile along the path" (#111). The specification did not say
which point of the guide belongs to a point of the path, or what the guide does to the profile, or
when it cannot do it. No conformance case used a guide. The path of a sketch had gaps as well: what
happens at a corner, and where a chain starts, was not said.

## Options

For the point of the guide that belongs to a point of the path:

1. **The same fraction of the length.** It always exists. Which way the profile turns then depends on how long the
   guide is drawn, and a guide that is extended past the path turns every section.
2. **The point of the guide nearest to the path's point.** It jumps where the guide bends around the path.
3. **Where the plane of the section crosses the guide.** It depends only on where the guide runs, and the
   guide's point lies in the section, where a designer sees it.

For what the guide does:

1. **Turn the profile only.**
2. **Turn and scale it**, so that a point of it stays on the guide.

For a corner of the path:

1. **A mitre**, or a round added by the rule.
2. **An error.**

## Decision

- **The plane of the section crosses the guide** (option 3). At the start the crossing nearest to the path is
  taken, and it is followed without a jump, so a closed guide or one that winds around the path has one
  meaning.
- **The guide turns the profile and does not scale it.** A section that changes size is a loft; a sweep keeps
  its section.
- **A guide without a crossing is an error**, `E5002`, as is one that meets the path, runs back, or does not
  close with a closed path. Holding the last direction would hide a guide that is too short.
- **A corner is an error**, `E5002`, in a path and in a guide. A polyline of spec/curves.md already asks for
  a bend at every corner, and a sketch rounds one with an arc. A mitre can be added later, as an error
  that becomes a result breaks no file.
- **Profiles with holes** can be guided; nothing in the rule needs a single loop.
- **A solid that would cut through itself** is `E5004` for a path of a sketch, as it is for a path in space.

## Consequences

- The volume of a guided sweep along a line is the section's area times the length, and its area is an
  integral of one variable, so the cases `swp_*` have expected values from the definition.
- The sides of a turning section are not analytic surfaces; an implementation fits them within ε.
- A sweep along a sketch with a corner, which some tools built with a part missing, no longer builds.
