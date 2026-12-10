# 0039. Drill points, clearance fits and screw seats from tables in the format

- Status: proposed
- Date: 2026-12-10

## Context

Format 0.1 drills a hole of a stated diameter with a flat floor (spec/features.md). Drilled blind holes
have a point, and clearance holes, counterbores and countersinks are chosen from standards by screw
size: "M8 normal fit" is 9 mm (ISO 273). Writing the diameter loses that intent, and every author
copies the same tables by hand (#17). Two tools must give the same diameter for the same text.

## Options

1. **Depth of a pointed hole:** (a) to the shoulder, the point below it; (b) to the apex.
2. **Where the tables live:** (a) a data file in the format repository, versioned with the format; (b)
   left to each tool; (c) written out in the source by a library of parameters.
3. **Choosing a seat:** (a) by screw standard (`cbore_for="ISO 4762"`), the size from `clearance=`;
   (b) by a size alone, for one built-in screw type.
4. **A value the table does not have:** (a) an error; (b) the nearest size.

## Decision

- 1(a). Drawings and drill catalogues give the full-diameter depth; a point angle then changes only the
  cone, and a tapped hole's thread depth compares with the same depth.
- 2(a): `spec/tables/holes.toml`, each table with its source and the file with a `version`. Tables left
  to tools would make the same text give different solids; parameters in the source would be repeated
  in every part. A tool loads the file it ships with the format version it implements.
- 3(a). A head is a matter of the screw standard, and naming it keeps the intent readable. Explicit
  `cbore_d`, `cbore_depth`, `csk_d` and `csk_angle` override the table, for special screws and washers.
- 4(a), `E2501`, the message listing the nearest sizes. Rounding to a neighbouring size would silently
  give a hole for another screw.
- Counterbore depth is the head height of ISO 4762, so the head is flush, and the countersink diameter
  the theoretical head diameter of ISO 10642: DIN 974-1 gives several depths for different stacks
  under the head, and the format needs one.
- The first table version has metric sizes only; inch clearance holes (ASME B18.2.8) and counterbores
  for ASME B18.3 come in a later version.

## Consequences

- The format carries data, not only rules. A correction to a table is a format change with a new table
  version and a CHANGELOG entry; a tool that caches built parts compares the table version too.
- The values of the first version are to be checked against the standard texts before the chapter is
  promoted.
- The corpus gains `hole_*` cases (corpus/tools/gen_holes.py), which read the table and assert the
  values they use.
