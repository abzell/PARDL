# Diagnostics

Status: **normative** (format 0.2). Source requirements: 4.7.

A file is **valid** if it has no diagnostic of severity `error`. The codes below are the format's
standard names for problems, so that every tool reports the same problem the same way and an agent or
a person can look a code up here. Implementations must report the listed condition as an error (or
warning) and should use the listed code; they may add tool-specific codes outside the ranges below, in the
range the table leaves to them.

## Shape

Every diagnostic has:

- a **stable code**: `E` (error) or `W` (warning) and four digits. A code is never renumbered or
  reused; retired codes stay in the registry.
- a **severity**: an `error` makes the file invalid; `warning` and `info` do not. Codes start with `E`, `W` or `I` accordingly.
- a **message** for humans.
- a **span**: a byte range in the source, reported with 1-based line and column of both ends
  (columns count Unicode scalar values).
- optional **related locations**: other spans that explain the diagnostic (the other halves of a
  conflict), each with a message.
- an optional **fix hint**: a message and a list of text edits (byte range plus replacement) that
  can be applied mechanically.



## Ranges

| Range | Area |
| --- | --- |
| E0xxx, W0xxx | General: unsupported features, versioning |
| E1xxx | Lexical and syntax |
| E2xxx | Types, units, parameters, expressions, configurations |
| E3xxx | Naming and references |
| E4xxx | Sketches and constraints |
| E5xxx | Features and geometry |
| E6xxx | Assemblies and connectors (spec/assembly.md: the codes listed here are normative, the others draft) |
| E7xxx, I7xxx | Product and manufacturing information (spec/pmi.md) |
| E8xxx | Phase 5: sheet metal E80xx (spec/sheet-metal.md), weldments E81xx (spec/weldments.md), surfaces E82xx (spec/surfaces.md) |
| E9xxx, W9xxx | Drawings (spec/drawing.md), up to 9899 |
| E99xx, W99xx, I99xx | Never used by the format: left to implementations for codes of their own |

## Codes

| Code | Meaning |
| --- | --- |
| E0001 | unsupported statement: it starts with a reserved word (spec/reserved.md), or with a keyword of a draft chapter that the implementation does not implement |
| E0101 | unsupported format major version |
| W0102 | format minor version is newer than supported |
| E0103 | a statement starts with a keyword of a newer format version than the header declares (hint: update the header, or migrate the file, spec/versioning.md) |
| E1001 | unexpected character |
| E1002 | unterminated string |
| E1003 | unterminated block comment |
| E1004 | invalid escape sequence in string |
| E1005 | carriage return or byte order mark |
| E1006 | identifiers must be lowercase |
| E1101 | missing or malformed file header |
| E1102 | expected a specific token (hint: insert it, where that is unambiguous) |
| E1103 | unexpected token |
| E1104 | reserved word used as a name |
| E1201 | unknown statement |
| E1202 | unknown axis or plane name |
| E1203 | expected end of statement |
| E1204 | expected an expression |
| E1205 | unclosed block |
| E2101 | name declared more than once |
| E2102 | undefined name (with a "did you mean" hint when a close name exists) |
| E2103 | name used before its declaration |
| E2104 | name does not denote a value |
| E2201 | dimension mismatch |
| E2202 | type mismatch |
| E2204 | invalid exponent or root of a dimensional quantity; unit exponent out of range |
| E2205 | arithmetic error: division by zero or non-finite result |
| E2206 | wrong function name or number of arguments |
| E2301 | value outside the declared range |
| E2302 | invalid tolerance |
| E2303 | single-use statement declared twice |
| E2304 | invalid range |
| E2305 | invalid material: a property with the wrong dimension or type, or outside its rule (spec/materials.md) |
| E2306 | a material that is not in the material library (the message lists the nearest names) |
| E2307 | an invalid material library: not TOML, wrong `format`, an unknown key, or a value of the wrong type, unit or range (the message names the library, material and key) |
| E2401 | configuration overrides an unknown parameter |
| E2402 | override does not match the parameter's type or dimension |
| E2403 | configuration suppresses something that is not a feature |
| E2404 | more than one default configuration |
| W2405 | configurations exist but none is marked default |
| E2501 | unknown value for an enumerated argument |
| E2601 | `suppress if` condition is not boolean |
| E2701 | a file must contain exactly one part (format 0.2: one part, one assembly, one drawing or one template) |
| W2702 | the file's extension does not match what it holds (spec/name.md); the message names the right one |
| E4001 | invalid sketch entity argument |
| E4002 | unknown sketch constraint |
| E4003 | invalid constraint arguments |
| E4101 | sketch constraints conflict (names a minimal conflicting set, with related locations) |
| W4102 | redundant sketch constraint |
| I4201 | sketch has degrees of freedom (information) |
| E4301 | sketch cannot be solved near its starting geometry |
| W4601 | projected geometry is not available before the kernel runs |
| E3001 | reference does not resolve (the message gives the nearest names) |
| E3002 | reference is ambiguous: a split face needs an ordinal |
| E3003 | query does not match the expected number of entities |
| E3004 | invalid query filter |
| E3005 | reference resolves to the wrong kind of entity |
| E5001 | invalid feature argument (unknown, missing, misplaced or conflicting) |
| E5002 | reference does not resolve to the right kind of geometry |
| E5003 | a construct the format does not allow there: an argument combination, a feature kind, or a reference the declared version does not have |
| E5004 | the kernel failed to build the feature |
| E5005 | profile problem (open chain, self-intersection, empty sketch) |
| E5006 | the first solid feature must add material, or the feature needs an existing body |
| E5007 | an extrusion's end is not reached over the whole profile (the message gives the share reached), no face is next, or two are |
| E5008 | a 3D curve cannot be built: two consecutive points are the same, a corner turns back, a bend does not fit (the message names the corner and the largest radius that fits), or a helix's radius is or reaches zero (spec/curves.md) |
| W5009 | a cosmetic thread's face does not fit the thread: a diameter outside the thread's range (external: pitch to major diameter; internal: minor to pitch diameter; for a tapered thread at the gauge plane), or a cone whose taper is not the thread's (1:16 for a designation, `taper=` for a thread by profile); the message names both (draft, spec/threads.md) |
| E5010 | the walls of a shell, the faces of a draft or the sides of an extrusion with `draft=` do not meet: one vanishes, or two cross (spec/features.md § Shell geometry, § Draft geometry; the message gives the limit of the thickness or angle) |
| I5011 | a feature has an implementation-defined result: a smooth loft of three or more sections, a corner patch, a round without room on its face, or the extension of a free-form face (information; spec/kernel.md § Implementation-defined results) |
| E6001 | reference to an unknown instance, connector, published entity, datum or PMI item (with nearest names) |
| E6002 | referenced file not found, outside the bundle, or not a part / assembly as the call says |
| W6003 | a file reachable from the entry differs from `bundle.lock` or is not listed in it (the message names the file) |
| E6003 | the same as `W6003` in strict mode, and a missing or unreadable `bundle.lock` in strict mode |
| E6004 | reference cycle between files (the message lists the cycle) |
| E6005 | an instance's `rev=` differs from the referenced part's `meta revision` under the configuration it builds |
| E6006 | `config=` (or `<alias>.config` of a `uses`) names a configuration the referenced file does not declare |
| E6011 | connector axes are parallel or degenerate (x parallel to z, or a zero direction), or a zero rotation axis |
| E6012 | an assembly has no grounded instance |
| E6013 | an opposite-hand part (`mirror_instance ... part=`) lacks connectors of the seed's part (the message lists them) |
| I6014 | a connector or published entity is suppressed with the feature it refers to (information) |
| W6015 | a connector of an opposite-hand part does not land on the seed's reflected connector of that name (the message names the worst one and its distance) |
| E6401 | no standard length of a fastener stack's bolt fits its grip; the message gives the grip, the required range and the nearest standard lengths (spec/assembly.md § Fastener stacks) |
| E6402 | a route cannot keep its bend radius: two consecutive points coincide, a corner turns back, the arcs at the ends of a leg need more than its length, or the radius is not more than half the diameter; the message names the corner or leg (spec/assembly.md § Routed parts) |
| E6403 | an interference or clearance check fails; the message names the check, the configuration, the pair, the step and the measured volume or distance; the assembly still builds (spec/assembly.md § Checks) |
| E6404 | a fastener stack's part lacks a parameter spec/library.md § Standard parts requires, has no configuration of the size (or several, for a washer or nut), or a fixed `length=` is not one of its lengths |
| E6405 | a `through=` instance of a fastener stack is not met by any of its probe lines |
| E6406 | the instances of a weld have no common edge: no edge of their union where a face of one meets a face of the other at a concave corner (spec/assembly.md § Welds) |
| E6501 | a BOM item number is pinned (`item=`) twice in one list of lines, or one line's instances pin two numbers |
| W6503 | a mirrored BOM line whose file has no `meta mirrored_number`; the line uses `meta number` |
| W6601 | a part instance has no mass (no `meta mass` and no material density); it counts as zero in the mass properties |
| E6701 | an exploded view's `radial=` step moves an instance whose origin lies on the line (spec/assembly.md § Exploded views) |
| W6017 | an assembly feature's tool does not meet an instance in its `affects=`; the instance is left uncut (spec/assembly.md § Assembly-level features) |
| W6016 | a part instance reads a skeleton through `uses` in another configuration than the one the same assembly places the skeleton in (the message names the part instance, the skeleton and both configurations) |
| E6101 | mate arguments are primitives the kind does not take (the message names each argument's primitive and what a frame offers) |
| E6102 | mates that cannot all hold: a minimal set, the last in source order the primary location, the others related |
| W6103 | a mate removes no degree of freedom beyond the mates before it and is consistent with them |
| I6201 | the assembly is under-constrained: total degrees of freedom and, per mated instance, its translations and rotations (information) |
| I6202 | mates suppressed with a suppressed instance (information) |
| E6301 | no solution near the start and no conflicting set, or an `angle` whose directions are parallel to `about=` at the solution |
| I6203 | joint coordinates at a limit (information) |
| E6302 | a driving value is outside its joint coordinate's limits, after it is taken into the coordinate's window |
| E7001 | an invalid PMI argument: unknown, missing, given twice, a flag where a value is needed, or a value outside its rule (spec/pmi.md) |
| E7002 | a part with more than one `pmi` block (spec/pmi.md) |
| E7003 | a PMI target of a form the item does not accept, a list that mixes forms, or a feature that is not a hole or a pattern or mirror of one (spec/pmi.md) |
| E7004 | a PMI item name used twice in the block (spec/pmi.md) |
| E7005 | a PMI item's targets name the same face, feature of size or connector twice (spec/pmi.md) |
| E7006 | the targets of a size or an angle are not one feature it measures: faces not on one cylinder or on two parallel planes with opposite normals, holes of different diameters, or an angle's faces not on two planes that meet (spec/pmi.md) |
| E7007 | a size with `nominal=` whose model size lies outside its limits (spec/pmi.md) |
| E7008 | a tolerance class not in the ISO 286 table: not of the form, an unknown letter or grade, a nominal size outside the table, or a hole class on an external size or a shaft class on an internal one (draft, spec/pmi.md) |
| E7009 | a size without a tolerance and no general tolerance for it: no `general=`, or a nominal size outside the class's rows (draft, spec/pmi.md) |
| E7010 | a fit whose hole is not an internal size or whose shaft is not an external one, whose items measure differently or have different nominal sizes, or that names an item that is not a size (draft, spec/pmi.md) |
| E7011 | a datum label or a datum target's name not of its form, or a label established both by a datum feature and by targets (spec/pmi.md) |
| E7012 | a datum feature that establishes no datum, a datum target on a face that is not planar or a target point outside its face, or targets of one label on different planes (spec/pmi.md) |
| E7013 | a datum reference to a label that the PMI block does not establish (spec/pmi.md) |
| E7014 | a datum reference frame with more than three datums, a label listed twice, or a datum that constrains nothing the datums before it leave free (spec/pmi.md) |
| E7015 | a geometric characteristic that does not apply to the toleranced feature (spec/pmi.md) |
| E7016 | datum references a characteristic does not allow or lacks, a runout whose primary datum is not an axis, a frame whose datum is the toleranced feature itself, or a common datum that is not one line or plane (spec/pmi.md) |
| E7017 | a feature control frame modifier where it is not allowed, or `max` / `least` on a datum that is not a feature of size (spec/pmi.md) |
| E7018 | a characteristic or modifier of the other standard: `concentricity` or `symmetry` under ASME, `statistical` under ISO (spec/pmi.md) |
| E7019 | a composite frame on a characteristic other than position and profile, or a lower segment that is not smaller or does not repeat the datums above it (spec/pmi.md) |
| E7020 | an orientation tolerance whose feature does not lie at the orientation it names to its primary datum (spec/pmi.md) |
| E7021 | a second `finish` without `on=`, or a face that two finishes name (spec/pmi.md) |
| E7022 | two notes of a `pmi` block with the same `flag=` number (spec/pmi.md) |
| E8001 | a statement a sheet-metal part does not take, a sheet-metal statement without or before `sheet_metal`, or a second `flange` (spec/sheet-metal.md) |
| E8002 | a sheet-metal reference that is not the entity its argument needs: a side, face_a or face_b of a flat region, a line of a sketch on such a face, or an edge flange (spec/sheet-metal.md) |
| E8003 | a feature makes the sheet overlap itself; the message names the two pieces (spec/sheet-metal.md) |
| E8004 | a sheet-metal length leaves a flat of 0 or less: a wall, a contour's line, a hem's return, a jog's web (spec/sheet-metal.md) |
| E8005 | a bend or jog line that does not cross its region in two straight sides normal to it, a hole in its bend zone, or a feature on the side that moves (spec/sheet-metal.md) |
| E8006 | a cut-back or bend relief that does not fit its region (spec/sheet-metal.md) |
| E8007 | a bend table that cannot be read or breaks its rules, or has no value for a bend; the message names the file (spec/sheet-metal.md) |
| E8008 | a hole, cut or forming tool that does not lie inside one flat region (spec/sheet-metal.md) |
| E8009 | a corner whose flanges do not meet as its type requires (spec/sheet-metal.md) |
| E8010 | a flat pattern whose pieces overlap; the message names two (spec/sheet-metal.md) |
| E8011 | a forming tool part without a `form` body, or with a body other than `form` and `cut` (spec/sheet-metal.md) |
| E8101 | a statement a weldment part does not take, a statement of spec/weldments.md after a hole or cut, or one without or before `weldment` (spec/weldments.md) |
| E8102 | a profile library that cannot be read or breaks its rules, or a designation it does not hold; the message names the file (spec/weldments.md) |
| E8103 | a member path that is not a chain of lines and arcs of one sketch or one polyline curve (spec/weldments.md) |
| E8104 | a weldment reference that is not the segment or plane its argument needs (spec/weldments.md) |
| E8105 | a weldment corner whose segments do not meet as its type requires, or an end of an arc that would not be normal to its path (spec/weldments.md) |
| E8106 | a trim whose end or target cannot be found: a tie, a segment parallel to its target (spec/weldments.md) |
| E8107 | a gusset whose segments are not straight, perpendicular and meeting (spec/weldments.md) |
| E8108 | an end cap on an end that is not square, or an inset that does not fit (spec/weldments.md) |
| E8109 | a weldment body whose end cuts meet inside its section (spec/weldments.md) |
| E8110 | a weld in a weldment part between two bodies without a common edge (spec/weldments.md) |
| E8201 | curves that do not form what a surface construction needs: corners or joints that do not meet, an open and a closed curve in `ruled`, a fill loop that is neither planar nor of three or four curves (spec/surfaces.md) |
| E8202 | a body of the wrong kind: a solid where a sheet is wanted, a sheet in a solid or detail feature, a pattern, mirror or `boolean` (spec/surfaces.md) |
| E8203 | a degenerate surface: an offset or thickening that passes a centre of curvature, a patch or blend whose normal vanishes (spec/surfaces.md) |
| E8204 | a trim that cannot decide which pieces to keep, or a cutter that crosses nothing (spec/surfaces.md) |
| E8205 | an extension of an edge that is not a free edge of the sheet, or a natural extension of a face that is not a plane, cylinder, cone, sphere or torus (spec/surfaces.md) |
| E8206 | sheets that a knit does not join into one, or a `solid` knit with free edges; the message names them (spec/surfaces.md) |
| E8207 | a continuity a construction does not take, or a G1 side without a face to be tangent to (spec/surfaces.md) |
| E8208 | a split line whose tool does not divide the face (spec/surfaces.md) |
| E8209 | a blend edge that is not an edge of its face (spec/surfaces.md) |
| E9001 | invalid argument of a drawing or template statement: unknown, missing, misplaced, repeated, of the wrong kind or outside its rule (spec/drawing.md) |
| E9002 | a drawing without a sheet |
| E9003 | a sheet's template is for another size or orientation; the message names both |
| E9004 | an unknown binding, or a metadata key that is not a binding; the message lists the nearest names |
| E9005 | a title-block field that no sheet's template has; the message lists the nearest field names |
| W9006 | a title-block binding resolves to nothing; the field is empty |
| E9007 | a revision label used twice |
| E9008 | template content outside its sheet |
| W9009 | a drawing with revisions has no revision table on any sheet |
| E9010 | a view's box leaves its sheet's frame |
| E9011 | a view's box overlaps another view, a template rectangle or the revision table |
| E9012 | a projected view on another sheet than its parent |
| E9013 | a view's up direction is parallel to its eye |
| E9014 | a cut or an auxiliary view that does not fit its parent (perpendicularity, steps, an aligned cut on one line, coincident points, breakout depth plane); the message names the angle |
| E9015 | a label used by two views; the message names both |
| W9016 | a section or a breakout that removes or cuts no material |
| E9017 | an orphan: a reference of an annotation or balloon that does not resolve, or is not shown in its view; the message lists the nearest names |
| E9018 | a reference an annotation cannot measure or point at: wrong element, not parallel or perpendicular, zero value, several features, a missing field, a PMI item not shown in views |
| W9019 | a dimension whose `text=` hides its value |
| W9020 | annotations or balloons that overlap, or one outside the frame or over a template rectangle or the revision table |
| W9021 | a table cell whose text is wider than its column |
| W9022 | entries of a table that no table shows |
| W9023 | a line of the parts list that no `items=auto` balloon shows |
| E9024 | a balloon for an instance that has no line in the BOM |
| I7001 | a PMI item or a fit is suppressed with the feature, connector or instance it refers to (information; spec/pmi.md) |

## Recovery (recommended)

A parser should report several errors per file: after a syntax error, skip to the end of the
statement (a line break outside nested braces) and continue, so later statements are still checked.
A file with a syntax error has no canonical form; other errors do not affect it
([canonical-form.md](canonical-form.md)).
