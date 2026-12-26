# Canonical form

Status: **normative** (format 0.1). Source requirements: 4.6.

A syntactically valid file has exactly one canonical text form up to the author's choice of blank
lines and comments. A conforming formatter produces it; the examples and the conformance corpus are
in canonical form (except the cases that must fail to parse).

A file with **syntax errors** has no canonical form. A syntax error is one where the file does not
match the grammar of the version its header declares. These are the `E1xxx` codes; `E0101`, an
unsupported major version; `E0103`, a statement that starts with a keyword of a newer version; and
`E0001` for a statement that starts with a reserved word (spec/diagnostics.md). Any other error
(names, types, units, references, sketches, features, assemblies) does not affect the canonical form:
a formatter formats such a file like a valid one.

## Rules

1. **Header.** `pardl <major>.<minor>`, then one blank line before anything else.
2. **Indentation.** 2 spaces per block level, no tabs. One statement per line.
3. **Spacing.** One space between the words of a statement. `=` has no spaces in `key=value`
   arguments and one space on each side in declarations (`param a = 1 mm`, `tag t = x.y`). No space
   inside brackets or before `,`; one after `,`. Binary operators have one space on each side,
   except `^`, which has none (`2^-1`). Unary `-` has none; `not` has one. `&` in a generator list
   has one on each side. A unit follows its number after one space (`25 mm`); composite units have
   none (`g/cm^3`).
4. **Numbers.** Normalized without floating point: leading zeros of the integer part and trailing
   zeros of the fraction are dropped (`040`, `25.50`, `25.0` become `40`, `25.5`, `25`), the
   exponent is lowercase `e` without `+` or leading zeros (`1E-06` becomes `1e-6`), and a zero
   exponent is removed.
5. **Arguments.** After the name of a reference-geometry, feature or sketch-entity statement or a PMI
   item (and after the keywords `pmi`, `sheet_metal` and `weldment`),
   arguments are ordered: the `from` clause; known `key=value` arguments in the order of the
   per-keyword table below; unknown `key=value` arguments alphabetically; flags alphabetically; the
   flag `construction`; the clause `suppress if ...`; the solver `@hint(...)`. The same table orders
   the arguments inside `rect(...)` profile calls and `query(...)` (after its entity kind).
   Equal keys keep their relative order. Parentheses and brackets written by the author are kept.
6. **Config blocks.** A `config` block is written on one line, `config heavy { a = 1 mm; b = 2 mm }`,
   if it contains no comments and the line is at most 100 columns wide; otherwise one override per
   line. An empty block is `{ }`. All other blocks (`part`, `sketch`, `pmi`, and in format 0.2 `drawing`, `template` and
   `revision_table`) are multi-line.
7. **Blank lines and comments.** Runs of blank lines collapse to one; blank lines at the start and end
   of a block are removed. Comments keep their text. A trailing comment is preceded by two spaces. A
   comment on its own line is indented like the statement that follows it. A comment inside brackets
   stays at its token; a line comment there moves the rest of the statement to a continuation line.
8. **End of file.** Exactly one trailing line break.

Formatting is idempotent: `format(format(x)) == format(x)` for every input that formats at all.

## Argument order table

| Keyword | Argument order |
| --- | --- |
| material | library, density, youngs, poisson, yield, uts, thermal_expansion, conductivity, standard, finish |
| meta | number, mirrored_number, revision, kind, vendor, vendor_number, mass, com, color |
| point | at |
| line | start, end |
| arc | center, start, end, through, tangent_to, r |
| circle | center, d, r |
| ellipse | center, a, b, angle |
| spline | points, through, start_tangent, end_tangent, closed |
| slot | start, end, center, w, length |
| rect | on, corner, center, w, h |
| polygon | center, sides, d, r |
| project | edges, mode, then the flag `profile` (spec/projection.md) |
| plane | from, offset, angle, about, through |
| axis | through, from, direction |
| csys | origin, x, y |
| surface, blend, extend, knit, thicken, split_line, and trim with `surface=` | spec/surfaces.md § Canonical form |
| curve3d | the kind (`polyline`, `spline`), then points, bend, through, start_tangent, end_tangent (spec/curves.md) |
| helix | axis, radius, start, pitch, turns, height, hand, taper (spec/curves.md) |
| thread | on, spec, form, d, pitch, tpi, taper, gauge, starts, length, from, class, hand, label, then the flag `modeled` (draft, spec/threads.md) |
| groove | on, center, d, from, at, width, depth, r, break, runout, then the flag `undercut` (spec/grooves.md) |
| keyway | on, from, at, length, width, depth, end, cutter_d, angle (spec/grooves.md) |
| extrude | distance, to, to_body, offset, draft, op, body, new_body, affects (in an assembly) |
| revolve | axis, angle, op, body, new_body |
| sweep | path, guide, align, op, body, new_body (`align`: spec/curves.md) |
| loft | sections, guides, op, body, new_body |
| hole | on, at, from, type, d, clearance, fit, thread, cbore_for, cbore_d, cbore_depth, csk_for, csk_d, csk_angle, depth, thread_depth, point_angle, end, flip, body, affects (in an assembly); `clearance`, `fit`, `cbore_for`, `csk_for`, `thread_depth` and `point_angle` are draft (spec/holes.md) |
| connector | from, csys, origin, z, x, origin_at, rotate, offset, flip |
| pmi | standard, general; `general` is draft (spec/pmi.md) |
| note (in `pmi`) | text, on, flag (spec/pmi.md) |
| size (in `pmi`) | on, nominal, pm, dev, limits, class, envelope, independency; `class` is draft (spec/pmi.md) |
| angle (in `pmi`) | on, pm, dev, limits (spec/pmi.md) |
| datum_feature (in `pmi`) | on (spec/pmi.md) |
| datum_target (in `pmi`) | on, point, line, circle, rect, at, from, to, d, w, h (spec/pmi.md) |
| datum_system (in `pmi`) | datums (spec/pmi.md) |
| gdt (in `pmi`) | on, the characteristic, dia, mmc, lmc, datums, composite, projected, unequal, tangent_plane, free_state, statistical (spec/pmi.md) |
| finish (in `pmi`) | on, ra, rz, rmax, process, lay, method, allowance (spec/pmi.md) |
| treatment (in `pmi`) | on, process, hardness, scale, depth, thickness, text (spec/pmi.md) |
| fit (in an assembly) | hole, shaft (draft, spec/pmi.md § Fits) |
| instance | config, rev, at, rotate, bom, item, weldment, then the flag `flexible`; then the override block; then `@hint(...)` |
| pattern | of, follow, dir, axis, count, spacing, angle, skip |
| mirror_instance | of, plane, part |
| bom | numbering, structure, columns |
| step (in `explode`) | move, along, radial, distance |
| fastener | at, through, into, far, bolt, size, washer, nut, length, engage, engage_depth, depth |
| route | from, to, via, d, wall, bend, lead, material, density, number, description, kind |
| weld | between, type, size, throat, length, pitch, side, density, then the flags `all_around`, `field`, `bead` |
| check | the kind and its references, then among, ignore, min_volume, min, over, from, to, steps |
| mate | the value (`= ...`), then about, rotate, ratio, offset, radius, lead; then `drive` and the `drive_<coordinate>` arguments, `min` and the `min_<coordinate>` arguments, `max` and the `max_<coordinate>` arguments, each group in the joint's coordinate order ([assembly.md § Joints](assembly.md#joints)); then the flags `aligned`, `opposed`, `outside`, `inside`, `tangent` |
| fillet | edges, faces, to, side_a, middle, side_b, r, start_at, body, then the flag `full_round` (the arguments after `edges` and `r`: spec/fillets.md) |
| chamfer | edges, d, d2, angle, body |
| shell | faces, thickness, outward, body |
| draft | faces, angle, pull, neutral, body |
| rib | profile, thickness, direction, thicken, to, reach, draft, body (`thicken` and `draft`: spec/ribs.md) |
| linear_pattern | of, dir, count, spacing, dir2, count2, spacing2, skip (the second direction: spec/features.md § Patterns) |
| circular_pattern | of, axis, count, angle, skip |
| point_pattern | of, on, points, from, skip (spec/patterns.md) |
| curve_pattern | of, path, count, spacing, start, orient, skip (spec/patterns.md) |
| mirror | of, plane |
| combine | with, at, op, body, new_body |
| boolean | op, target, tools |
| split | body, then plane or with |
| delete_body | body |
| move | body, translate, rotate, axis, from, to, copy |
| sheet_metal | thickness, bend_radius, k_factor, bend_table, relief, relief_w, relief_d, corner_relief_size (spec/sheet-metal.md) |
| flange | width, radius, k_factor, then the flag `flip` (spec/sheet-metal.md) |
| edge_flange | edge, length, angle, direction, position, length_ref, radius, k_factor, trim_start, trim_end, relief, relief_w, relief_d (spec/sheet-metal.md) |
| miter_flange | edges, length, angle, direction, length_ref, radius, k_factor, gap (spec/sheet-metal.md) |
| bend | line, angle, direction, keep, radius, k_factor (spec/sheet-metal.md) |
| jog | line, offset, angle, position, direction, keep, radius, k_factor (spec/sheet-metal.md) |
| hem | edge, type, length, gap, radius, angle, direction, k_factor (spec/sheet-metal.md) |
| corner | flanges, members, type, through, gap, size (spec/sheet-metal.md; `members` and `through`, spec/weldments.md) |
| weldment | profiles (spec/weldments.md) |
| member | profile, path, align, rotate, then the flag `mirror` (spec/weldments.md) |
| trim | members, to, type, gap (spec/weldments.md) |
| gusset | between, size, thickness, chamfer, offset (spec/weldments.md) |
| end_cap | member, end, thickness, inset (spec/weldments.md) |
| form | tool, on, at, angle (spec/sheet-metal.md) |
| flat_pattern | fixed, orient, x_along, grain (spec/sheet-metal.md) |
| query | type, normal, parallel_to, axis, radius, created_by, adjacent_to, nearest |

The statements of drawings and templates are ordered by the table in spec/drawing.md § Canonical
form.
