# 0063. Names of nested copies

- Status: accepted
- Date: 2026-12-23

## Context

A pattern names a copied face `<pattern>.i<k>.<role>` and a mirror `<mirror>.<role>`. For a pattern of a
pattern the chapter gave one example, `rows.i2.i3.wall`, without saying which index is whose or what the
inner pattern's original adds. For a mirror of a mirror both copies had the same ID, so only an ordinal
told them apart, and an ordinal follows the position: a changed dimension could move a reference to
the other copy (#142). Connectors already name every level, with `m1` and `m2` for a mirror.

## Options

1. **Every level written**, as connectors do: `grid.i2.i1.wall`, `my.m2.m1.wall`.
2. **Originals add nothing at any level**: `grid.i2.wall`, `my.m2.wall`.
3. **Trailing originals add nothing**: as 2, but an original between two copies is written,
   `c.i2.i1.i3.wall`.

## Decision

Option 3, outermost level first, and the first label of a mirror left out.

- Option 1 is the most regular, but it renames copies in every file with a pattern of a pattern or a
  mirror, also where the name had one meaning (`grid.i2.wall`, `my.wall`).
- Option 2 keeps those names and is enough for two levels. With three it fails: instance 2 of `c`, the
  original of `b` and instance 2 of `a` gives `c.i2.i2.wall`, and so does instance 2 of `c`, instance
  2 of `b` and the original of `a`.
- Option 3 gives every copy its own ID at any depth, because the labels that are left out can be put
  back: a mirror's first label is always `m2`, and the labels missing at the end are all originals. For
  one and two levels it gives the names of option 2.
- An ordinal on the ID of a nested copy is an error. It could only come from a time when several copies shared
  the ID, and would then pick whichever copy was left with it.

## Consequences

- IDs that had one meaning keep it. The copies that shared an ID have IDs of their own:
  `my.m2.wall` for the copy of a mirrored copy.
- The `nam_nested_*` cases name every copy's wall and check its position, with sweeps in which the
  copies change their order in space.
