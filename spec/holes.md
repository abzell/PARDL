# Hole extras

Status: **draft** (format 0.2, #17). Decisions: ADR 0039.

Format 0.1 drills a hole of a given diameter with a flat floor (spec/features.md). This chapter adds a
drill point, the depth of a thread, clearance holes chosen by screw size and fit, and counterbores
and countersinks chosen by screw standard, from tables that are part of the format.

```
hole h1 on=plate.cap_end at=(20 mm, 20 mm) d=8.5 mm depth=25 mm point_angle=118 deg
hole h2 on=plate.cap_end at=[(10 mm, 10 mm), (50 mm, 10 mm)] clearance="M8" fit=normal
hole h3 on=plate.cap_end at=(30 mm, 30 mm) clearance="M8" fit=close cbore_for="ISO 4762"
hole h4 on=plate.cap_end at=(40 mm, 20 mm) thread="M10" depth=20 mm thread_depth=16 mm point_angle=118 deg
```

## Drill point

`point_angle=<angle>` gives a blind hole a conical tip of that included angle θ, 0 < θ < 180 deg
(`E5001` otherwise). `depth` is still measured from the surface (or the plane), to the shoulder where
the cylinder ends; the cone continues from the shoulder to its apex on the axis, at a further
r / tan(θ/2), with r the radius of the drilled cylinder (the tap drill for a tapped hole). The hole's
volume below the surface is π r² depth + π r³ / (3 tan(θ/2)), less what a counterbore or countersink
takes from it.

The cone's face has the role `tip` (spec/naming.md); a hole with a point has no `floor`.
`point_angle=` on a through hole is `E5001`.

## Thread depth

`thread_depth=<length>` goes with `thread=` on a blind hole: the length of full thread from the
surface, 0 < `thread_depth` ≤ `depth`. It is metadata stored with the thread designation; it does not
change the solid (threads are cosmetic, spec/features.md). Without `thread=`, on a through hole, or out
of that range it is `E5001`. Without it, the thread runs the full `depth` (through holes: the full
length).

## Clearance holes

`clearance="<size>"` chooses the drill diameter of a hole for a screw of that size, and
`fit=close|normal|loose` (default `normal`) the series, from the table `clearance` below. `d=` together
with `clearance=`, `thread=` together with `clearance=`, and `fit=` without `clearance=` are `E5001`. A
size the table does not have is `E2501`, and the message lists the nearest sizes; a fit other than the
three is `E2501`.

## Counterbores and countersinks for a screw

`cbore_for="<standard>"` makes a counterbore for the head of a screw of that standard, of the size
given by `clearance=`: `cbore_d` and `cbore_depth` from the table `counterbore`. `csk_for="<standard>"`
makes a countersink for it: `csk_d` from the table `countersink` and `csk_angle` 90 deg. An explicit
`cbore_d`, `cbore_depth`, `csk_d` or `csk_angle` overrides the value from the table.

- `cbore_for=` or `csk_for=` without `clearance=`, and both together, are `E5001`; `cbore_for=` with
  `csk_d` or `csk_angle`, or `csk_for=` with `cbore_d` or `cbore_depth`, is `E5001` too.
- A standard the table does not have, or a size the table has not for that standard, is `E2501`; the
  message lists the standards, or that standard's sizes.
- `type=` follows: `counterbore` for `cbore_for=`, `countersink` for `csk_for=`, and `simple` for a
  clearance hole without either (spec/features.md); a contradicting `type=` is `E5001`.

## The tables

`spec/tables/holes.toml` is part of the format. It has a `version` (an integer) and these tables, each
with the `source` it is taken from:

| Table | Key | Value | Standard |
| --- | --- | --- | --- |
| `clearance` | metric size, `"M1.6"` to `"M36"` | `[close, normal, loose]` diameters | ISO 273 (fine, medium, coarse series) |
| `counterbore."ISO 4762"` | size, `"M3"` to `"M24"` | `{ d, depth }` | DIN 974-1 series 1 diameter; depth the head height k of ISO 4762 |
| `countersink."ISO 10642"` | size, `"M3"` to `"M20"` | `{ d }` at the surface, 90 deg included | ISO 10642 theoretical head diameter |

Sizes are written as the table writes them; `"m8"` is not `"M8"`. A later format version may add
tables, standards and sizes (inch clearance holes per ASME B18.2.8, counterbores for ASME B18.3), and
corrects a value only with a new `version` and a CHANGELOG entry. A part's geometry depends on the
table version: a tool that caches built parts includes it in what it compares.

## Canonical order

The `hole` arguments in canonical order (spec/canonical-form.md): `on`, `at`, `from`, `type`, `d`,
`clearance`, `fit`, `thread`, `cbore_for`, `cbore_d`, `cbore_depth`, `csk_for`, `csk_d`, `csk_angle`,
`depth`, `thread_depth`, `point_angle`, `end`, `flip`, `body`, `affects`.

## Versions

`point_angle=`, `thread_depth=`, `clearance=`, `fit=`, `cbore_for=` and `csk_for=` are arguments from
format 0.2; under a `pardl 0.1` header they are `E5001`.

## Conformance

`corpus/hole_*` (corpus/tools/gen_holes.py). The valid cases have a drill point on a plain and on a
tapped blind hole, the three fits, and a counterbore and countersink from the tables with and without
an explicit override; their volumes are closed form.
