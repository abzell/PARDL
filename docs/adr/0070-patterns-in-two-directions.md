# 0070. A second direction for `linear_pattern`

- Status: accepted
- Date: 2026-12-26

## Context

A grid was a pattern of a pattern, and `skip=` of the outer one leaves out whole rows. One copy in the middle of a grid,
a bolt that would hit a rib, could not be left out (#161).

## Options

1. **A second direction in one statement**: `dir2=`, `count2=`, `spacing2=`, and pairs in `skip=`. Every copy but the
   original can be left out.
2. **Labels in `skip=` of a pattern of a pattern**: `skip=[i2.i3]`. No new arguments, for any depth. But the copies of
   the first row belong to the inner pattern, so none of those can be left out alone.
3. **A keyword of its own**, `grid_pattern`. It would repeat every rule of `linear_pattern`.

For the names of the copies: a pair of its own form (`grid.i2_3`), or the labels that two patterns give.

## Decision

Option 1, from format 0.2, with the labels of two patterns, the second direction outside the first. The names of all copies past the
first row are those that two statements give when the second has the grid's name, and nothing new has to be learnt. The
copies of the first row are `grid.i1.i<i>`: they are copies of `grid`, as there is no inner pattern to name them by.

Patterns of patterns keep their meaning, and a grid may be repeated or mirrored like any pattern.

A grid of the original alone is an error, as a point or curve pattern of one copy is. A grid with one row is not: a
count of a parametric part may come down to 1 in one direction. Parallel directions are an error, since
copies would fall on each other.

## Consequences

- A tool that leaves out one copy of an existing pattern of a pattern writes it as one statement; references to copies in the first
  row then change (`row.i2.wall` becomes `grid.i1.i2.wall`).
- Circular patterns get no second direction; a grid about an axis stays a pattern of a pattern.
