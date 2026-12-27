# Changelog

Changes to the PARDL format, its specification and its conformance corpus. Format follows
[Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- A second direction for `linear_pattern` (format 0.2; #161, ADR 0070; `spec/features.md` § Patterns): `dir2=`, `count2=` and
  `spacing2=` make a grid, and `skip=[(i, j), ...]` leaves out single copies of it, in the first row and column too. The
  copies are named as those of a pattern of a pattern (`grid.i3.i2.wall`), and in an assembly it patterns the assembly's holes
  and cuts. Cases `pat_grid_*`, `pat_err_grid_*`, `pat_err_skip_pair` (`tools/gen_grid_patterns.py`) and `asm_feature_grid`.
- A smooth curve between two faces is one edge, however a kernel stores it (#160, ADR 0069; `spec/naming.md` § Edges): pieces that go
  on into one another without a corner, where no other edge ends, are one edge, as pieces of one line or circle were. The
  position of such an edge, and so its ordinal, is the centroid of its length. Files with a `pardl 0.1` header keep the
  old rule; a migration lists the references to edges by ordinal (`spec/versioning.md` § What 0.2 names otherwise).
  Topology counts follow the rule. `adjacent_to=` in every query takes a query, and a filter may be given more than
  once. Cases `edg_*` (`tools/gen_smooth_edges.py`).
- `spec/vertices.md` no longer says that a query can be the generator of `vertex(...)`; the grammar never allowed it. The end of an edge
  that a query finds is a query for vertices with that query as its `adjacent_to`.
- `at=` for a `show_pmi` with one item (#158, ADR 0068; `spec/drawing.md` § PMI in views): the item is placed as a
  dimension or the end of a leader is. With several items it is `E9001`. Cases `ddm_pmi_at` and `ddm_err_pmi_at`.
- Case `con_suppressed_tag`: a connector and a published face that refer to a suppressed feature through tags are suppressed
  with it, and the tags are no error.
- Independent build123d models of 16 more assembly cases (#54; `corpus/tools/asm_models.py`). `compare_reference.py`
  compares placements, joints, volumes, mass properties, checks, welds and routes with them, in every configuration
  and step of a sweep. `asm_pin_clevis`, `asm_plate_stack`, `asm_cylinder_basic` and `asm_four_bar` list the volume, area,
  centre of mass and box of all part instances together. The clevis of `asm_pin_clevis` has its ears' ends rounded by 3 mm
  instead of 4 mm: with its bore of 30 mm the chamfer had no room, which made the shape implementation-defined.
- The surface of a smooth loft and the ball at a corner (#108, #110, ADR 0067; `spec/features.md` § Loft geometry,
  § Fillet geometry): the sides of a smooth loft of three or more sections are the cubic splines with natural ends
  through corresponding points, over the distances of the sections' centroids; a side that lies in a plane is a `plane`.
  Three equal rounds between plane faces meet in a ball, at any angles, convex or concave. Both leave
  the list of implementation-defined results, so they have no `I5011`; corners with other radii, chamfers or curved
  faces stay on it. A loft whose sides cross is `E5004`. Cases `lft_smooth*`, `lft_err_cross`, `fil_corners`,
  `fil_corner_slant` and `fil_corner_concave`; `imp_loft_smooth` and `imp_corners_fillet` are replaced by them.
- Names of nested copies (#142, ADR 0063; `spec/naming.md` § Nested patterns and mirrors): a copy made by
  patterns and mirrors of one another is named by its label at every level, outermost first
  (`c.i2.i1.i3.wall`, `my.m2.wall`); a mirror's own label and the originals at the end are left out.
  IDs that had one meaning keep it; copies that shared an ID, told apart by an ordinal, have IDs of
  their own. An ordinal on the ID of a nested copy is `E3001`. Cases `nam_nested_*` and
  `nam_err_nested_*` (`tools/gen_nested_names.py`), and `asm_feature_nested` for a pattern of a pattern
  among assembly features.
- The joins of shells and drafts (#112, ADR 0064; `spec/features.md` § Shell geometry, § Draft geometry):
  walls and drafted faces are extended until they meet, with sharp edges and no added faces; a wall
  that vanishes or crosses another is `E5010` (new), with the limit of the thickness or angle. A draft's
  angle is measured from the pull direction, and smooth neighbours lean along. The walls of an
  `outward` shell are `outer(<face>)`; the rim keeps the opened face's ID, and `rim(...)` is dropped
  from the naming table, since no face is made from an edge. Cases `shl_*`, `drf_*` and `ext_draft_*`
  (`tools/gen_joins.py`).
- Sweeps along a sketch (#111, ADR 0065; `spec/features.md` § Sweep geometry): a `guide=` turns the
  profile towards the point where the guide crosses the profile's plane, and does nothing else; it may be
  longer than the path, and the profile may have holes. A guide that gives no direction is `E5002`, and so is
  a path or a guide with a corner. Where a chain starts is defined, and a sweep that would cut through itself
  is `E5004` for a sketch as for a path in space. Cases `swp_*` (`tools/gen_sweeps.py`).
- Consistency of the chapters (#76): `spec/naming.md` lists the roles of modeled threads and of every
  sheet-metal statement; `spec/canonical-form.md` points to the order of the surface statements and gives
  `split ... with=`; eleven example statements in `spec/assembly.md`,
  `spec/drawing.md`, `spec/pmi.md` and `spec/surfaces.md` are in canonical form. No file changes its meaning.
- Expected values from the definitions (#114): the areas, centres of mass, volumes and boxes that 97 cases
  took from the build123d model are integrated over the parts' defined surfaces, without a CAD kernel
  (`corpus/tools/solids.py`, `defined.py`, `profiles3d.py`; closed forms for `srf_*`), and the model only
  checks them. No value changed by more than 4e-7, within T2. `baseline` is left on the open values of
  `imp_*` alone; those of `imp_shell_spline`, given for information, were 1e-3 off by the model's integration
  and are corrected.
- Implementation-defined results (#113, ADR 0066; `spec/kernel.md` § Implementation-defined results): a closed
  list of the results that may differ between implementations (corner
  patches, a round without room on its face, the extension of a free-form face), with what is guaranteed for
  each. A tool reports `I5011` (new) for one, and `implementation_defined` in `expected.json` marks the values a
  runner does not compare. Around them, `spec/features.md` § Loft geometry defines the direction of the sections, which
  points belong together (`E5003` for a tie or different numbers of segments, `E5002` for a loft that
  turns back) and that two sections are joined by straight lines; § Fillet geometry defines how a round follows a smooth
  chain and that two rounds meet in a mitre. Cases `lft_*` without a guide (`tools/gen_lofts.py`), `fil_chain*`,
  `fil_miter*` and `imp_*` (`tools/gen_corners.py`).
- Conformance case `fil_variable_curved` (#109): a variable fillet along a curved edge, where the arc
  length and the curve's parameter differ. No rule changes.
- `corpus/tools/check_counts.py` compares the table of cases in `corpus/README.md` with the case
  directories, in CI (#147). The table left out the migration cases and one PMI case.
- Conformance case `con_leaning_sides` (`tools/gen_connectors.py`): a connector on every side of a ruled
  loft and of a drafted extrusion, each side referred to by the name of its segment (spec/naming.md).
  No rule changes; the names were not tested before.

- Surfaces and curvature-continuous blends (format 0.2; #66, #67, ADR 0061, ADR 0062).
  `spec/surfaces.md`: sheet bodies (faces without a closed volume, with an area and free edges) made by
  `surface ... offset|ruled|boundary|fill` and `blend`, each defined by a formula (offsets along the
  normal, ruled surfaces by normalized arc length, Coons patches with G0 and G1 sides and Gregory
  twists, fills of a planar loop or of three and four sides, quintic Hermite blends with G0 to G2 joins
  and `tangent_magnitude=`) that implementations approximate within the T2 limits. `trim` with
  `surface=` and text-stable keep rules (`side(d)`, `side_of(p)`, `contains(p)`), `extend` (natural or
  linear), `knit` (into a sheet or a solid), `thicken` (front, back, both) and `split_line`; `to=` a
  sheet in end conditions and `split ... with=` a sheet. `fillet ... continuity=G1|G2 shape=` gives the
  conic and quartic cross-sections. Continuity is stated as numbers (gap, normal angle, curvature jump
  at 101 points; limits 1e-5 mm, 1e-3 deg, 1e-4 /mm) in a part's `continuity` result. Free edges and
  the faces of every construction have persistent names. `surface`, `boundary` and `fill` leave the
  reserved words in format 0.2; `blend`, `extend`, `knit`, `thicken` and `split_line` are soft
  keywords; codes `E8201` to `E8209`. Twenty-six `srf_*` cases from `tools/gen_surfaces.py` (with
  `tools/surflib.py`); `run_conformance.py` checks `continuity` measures against their limits and
  `compare_reference.py` compares a sheet body's area.

- Weldments (format 0.2; #65, ADR 0060). `spec/weldments.md`: the statement `weldment` makes a
  part a weldment part. `member` sweeps a profile from a profile library (`lib:std/profiles.toml` by
  default) along lines, arcs and polyline curves, one body per segment, placed by `align=`, `rotate=`
  and `mirror`; consecutive segments are mitered. `corner` (miter or butt, `gap=`), `trim` (to a plane
  or a member, cutting or extending; `type=cope`), `gusset` and `end_cap` add end treatments and
  plates; `weld` joins bodies as assembly welds do. The part's cut list groups its pieces (profile, cut
  length, end angles, mass) and is the children of the part's line in a BOM. The standard library gains
  `profiles.toml` (EN 10365 IPE, HEA, HEB, UPE; EN 10056-1 angles; EN 10219-2 and EN 10210-2 hollow
  sections; ASTM A6 W shapes and A500 HSS) with each profile's mass per length. `weldment` leaves the
  reserved words in format 0.2; codes `E8101` to `E8110`; source-hash piece `profiles:<path>`.
  Twenty-six `wm_*` cases from `tools/gen_weldments.py`.

- Sheet metal (format 0.2; #62, #63, #64, ADR 0059). `spec/sheet-metal.md`: the statement
  `sheet_metal` (thickness, bend radius, K factor, bend table, relief defaults) makes a part a
  sheet-metal part, kept as a flat blank cut into flat regions and bend zones, each with its fold.
  Base and contour flanges (`flange`), `edge_flange` (angle, direction, three positions, three length
  references, trims, rectangular, obround and tear reliefs), `miter_flange`, sketched `bend`s, `jog`s,
  closed, open, teardrop and rolled `hem`s, `corner` reliefs and closed corners, holes and cuts through
  the sheet, forming tools (`form`, a part with the bodies `form` and `cut`) and the `flat_pattern`
  (fixed face, `orient=min_area`, `x_along=`, `grain=`) with its size, area, outline, holes, bend table
  and form markers. Bend allowance from the K factor, `θ (R + K t)`, or from a bend table of allowances
  or deductions (TOML, interpolated in the angle). `sheet_metal`, `flange`, `bend` and `flat_pattern`
  leave the reserved words in format 0.2; codes `E8001` to `E8011`. Thirty-one `sm_*` cases from
  `tools/gen_sheet_metal.py`.

- PMI block and attachment (format 0.2; #56, ADR 0049). `spec/pmi.md`: one
  `pmi standard=asme_y14_5_2018|iso_1101_2017 { ... }` block per part, evaluated after the last feature
  and the connectors; items `<kind> <name> ...` with names of their own scope. `on=` attaches an item to
  the whole part, to faces (a split face named without an ordinal means all its pieces), to holes and
  their patterns and mirrors as features of size, or to connectors; targets are reported by the
  persistent names they resolve to. `note` items. Units `um` and `uin`; codes `E7001` to `E7005` and
  `I7001`; `pmi` leaves the reserved words in format 0.2. Eighteen `pmi_*` cases from
  `tools/gen_pmi.py`.

- Sizes, angles, tolerance classes and fits (format 0.2; #57, ADR 0050; tolerance classes, general
  tolerances, fits and `tables/tolerances.toml` stay drafts until #141). `spec/pmi.md`:
  `size` items on a hole, faces on one cylinder or two opposed parallel planes (diameter or width,
  internal or external, a count for several holes), with `pm=`, `dev=`, `limits=`, an ISO 286 `class=`
  or the block's `general=iso_2768_f|m|c|v`, an optional `nominal=` and the flags `envelope` (ISO) and
  `independency` (ASME); `angle` items between two planar faces; the assembly statement
  `fit <name> hole=... shaft=...` (a soft keyword) with the least and greatest clearance and the type.
  The table `spec/tables/tolerances.toml` (version 1): ISO 286 grades IT1 to IT18 and the fundamental
  deviations c to s up to 500 mm, and the ISO 2768-1 linear general tolerances. Inch sizes are written
  with limits or deviations. Codes `E7006` to `E7010`; `E6001` also covers an unknown PMI item; the PMI
  result gains `general`. Thirty cases from `tools/gen_pmi_sizes.py`: `pmi_sizes`, `pmi_classes`,
  `asm_fit` and their invalid cases.

- Datums (format 0.2; #58, ADR 0051). `spec/pmi.md`: `datum_feature <label> on=...`
  (labels of one or two letters without I, O and Q, reported in capitals) establishes a plane, an
  axis, a centre plane or a pattern of holes from what its target resolves to; `datum_target` items
  (`point`, `line`, `circle`, `rect`, positioned in the face's hole frame) establish the plane they lie
  on; `datum_system <name> datums=[...]` derives a datum reference frame by fixed rules (z from the
  primary, x from the first datum that can set it, the origin of least norm on the datums in order of
  precedence) and reports it with its fixed translations and rotations. The PMI result gains `datums`.
  Codes `E7011` to `E7014`. Twenty-two cases from `tools/gen_pmi_datums.py`.

- Feature control frames (format 0.2; #59, ADR 0052). `spec/pmi.md`:
  `gdt <name> on=... <characteristic>=<tol>` for the form, orientation, location, runout and profile
  characteristics, with `dia`, `mmc` or `lmc`, `datums=[...]` (datum references with MMB or LMB and
  common datums `a - b`), `composite=[...]`, `projected=`, `unequal=`, `tangent_plane`, `free_state` and
  `statistical`. The toleranced feature's type (a plane, a cylinder, a width, a pattern or a surface)
  decides which characteristics apply and what the zone applies to; the frame's datums give its datum
  reference frame; an orientation frame must match the model's angle. Concentricity and symmetry are
  ISO only, the statistical symbol ASME only. Codes `E7015` to `E7020`. Thirty-nine cases from
  `tools/gen_pmi_gdt.py`.

- Surface texture, treatments, flagged notes, threads and welds as PMI (format 0.2; #60, ADR 0053).
  `spec/pmi.md`: `finish` items (Ra, Rz, Rmax, the process symbol, the lay, the method and the machining
  allowance, after ISO 21920-1 and ASME Y14.36), one of them without `on=` as the part
  default and every face in at most one; `treatment` items (through, case and coating processes, a
  hardness range or minimum with its scale, a case depth or a coating thickness); `flag=` on notes;
  every thread feature and tapped hole listed in the block's `threads`; an assembly's weld table as its
  weld PMI. Codes `E7021` and `E7022`; the PMI result gains `threads` and a note `flag`. Thirty-one cases
  from `tools/gen_pmi_finish.py`.

- Spline constraints (format 0.2; #73, ADR 0048). `spec/spline-constraints.md`: a
  sketch spline is a curve argument: `on_curve`, `tangent` with lines, arcs and circles at a shared end
  or anywhere along it, `tangent` between splines at a shared end, and the new `curvature(a, b)` (G2 at
  a join). Contact parameters are found from the geometry and never stored. `start_tangent=` and
  `end_tangent=` on an open `through=` spline are dimensions. spec/sketch.md § Splines now defines the
  shape exactly for every version: clamped B-splines of degree min(3, m - 1), the uniform periodic cubic
  for closed control points, the chord-length cubic of `curve3d` for interpolation (periodic when
  closed). Twenty-one `spl_*` cases from `tools/gen_spline_constraints.py`.

- Projected geometry (format 0.2; #72, ADR 0047). `spec/projection.md`: `project
  <name> edges=<references> mode=edges|silhouette` with the flag `profile` projects edges, faces'
  boundaries and the silhouettes of cylinders, cones, spheres and tori orthogonally onto the sketch:
  lines, points, circles, arcs, ellipses, elliptic arcs and exact curves, ordered, merged and named
  `p.e<k>`, `p.start<k>`, `p.end<k>`, `p.center<k>`. The pieces are fixed geometry, solved when the part
  is regenerated on the features before the sketch; a check without geometry solves the sketch without
  them. Construction unless `profile`; faces made from a piece are named `side(<sketch>.<proj>)` or
  `side(<sketch>.<proj>.e<k>)`. Under format 0.1 `project` keeps `W4601`. Twenty `prj_*` cases and
  `sketch_project` from `tools/gen_projection.py`; `diag_w4601` is now a format 0.1 case.

- Ribs and webs (format 0.2; #24, ADR 0046). `spec/ribs.md`: a rib's centerline may
  hold arcs and splines; its chain order (from the free end first by x, then y; a closed chain
  counterclockwise) fixes which side is which. Along `direction=`, the rib fills the region between the
  chain and its foot (`to=` or `reach=`) and must not turn back or cross the foot; `thicken=normal`
  makes a web of bands about each segment with round joins, extruded by `reach=` or up to `to=`.
  `draft=` tapers the sides. Faces named `side(top<k>)`, `side(foot)`, `side(end0)`, `side(end1)`,
  and for a web `side(offset_a<k>)`, `side(offset_b<k>)`, `side(join<k>)`. Nineteen `rib_*` cases
  and `feat_rib_arc` from `tools/gen_ribs.py`.

- Fillet extras (format 0.2; #22, ADR 0045). `spec/fillets.md`: `start_at=<point,
  vertex or face>` chooses which end of each edge starts a variable radius; `r=[(t, r), ...]` gives
  radii at fractions of the edge's length, linear between them; `fillet <name> faces=[...] to=[...]
  r=` blends two sets of coplanar faces that need not share an edge (convex: removes; concave: adds),
  over the stretch where both reach; `fillet <name> side_a= middle= side_b= full_round` replaces
  `middle` by the round tangent to all three. Rounds named `<fillet>.face(<a> & <b>)`. Eighteen `fil_*`
  cases and `feat_fillet_faces` from `tools/gen_fillets.py`; `feat_fillet_variable` is computed
  independently and asserts which end has which radius.

- Point and curve patterns (format 0.2; #21, ADR 0044). `spec/patterns.md`:
  `point_pattern <name> of= on= points=` or `from=<sketch>` (instance k moved by P_k - P_1) and
  `curve_pattern <name> of= path= count= spacing=equal|<length> start= orient=fixed|tangent` along a
  sketch line, arc, circle or chain, a 3D curve, a helix or one of their pieces; `orient=tangent` carries
  the instance with the path's rotation-minimizing frame. Both take `skip=`; instances are named
  `<pattern>.i<k>`. Thirteen `pat_*` cases from `tools/gen_point_patterns.py`.

- Grooves and keyways (format 0.2; #19, #20, ADR 0043). `spec/grooves.md`: `groove
  <name> on=<cylindrical face> from= at= width= depth= r= break=` (a radial groove on a shaft or in a
  bore, with corner radii and 45 deg mouth chamfers), the flag `undercut` (from a shoulder, with a corner
  radius and a run-out cone at `runout=`), `groove <name> on=<planar face> center= d= width= depth=`
  (a face groove), and `keyway <name> on= from= at= length= width= depth= end=round|square|sled
  cutter_d= angle=` (a keyseat) or `keyway <name> on=<bore face> width= depth= angle=` (a hub keyway
  through the bore). Every shape is given by its dimensions; a model that follows a standard carries
  its values. Exact regions, face roles (`floor`, `flank_near`, `corner_near`, `break_near`,
  `runout`, `side_a`, `end_near` and the rest) and errors. `groove` is a soft keyword, `keyway` a
  keyword. Twenty-six `grv_*` and `key_*` cases from `tools/gen_grooves.py`.

- The drawings of the hydraulic parts, the Phase 4 gate (format 0.2; #84). `hdw_*` cases from
  `tools/gen_drawing_hyd.py`: a drawing of each `hyd_*` part (title block, views, a section through
  its main bore, a detail where one helps, functional dimensions with the tolerances of its PMI, hole
  callouts, chamfers of round edges, notes; ISO A3 first angle and ASME B third angle) and of the
  basic cylinder (a parts list
  and balloons); each swept over ten or more parameter sets with no diagnostic and every dimension in
  closed form. A drawing case's `expected.json` gains `dimensions` (`{name: value}`, 1e-6 mm or
  1e-6 deg) and `sweeps` with `set` and `config` (spec/conformance.md, corpus/README.md). The drawing
  chapter becomes normative; ADRs 0055 to 0058 are accepted.
- Drawing files, sheets, templates and title blocks (format 0.2; #77, ADR 0055). New
  `spec/drawing.md`: `drawing <name> "<title>" of=part("...")|assembly("...") config= standard=iso|asme
  projection=first_angle|third_angle { ... }` in a `.pdldrw` file, with `sheet <name> size= orientation=
  scale= template=` (ISO A0 to A4, ANSI A to E, or `(w, h)`; sheet coordinates in mm on paper),
  `title_block` (fields by name: strings or bindings such as `model.meta.number`, `model.mass`,
  `sheet.scale`) and `revision_table { rev "A" date= text= by= }`. A `template` (border, zones, lines,
  rectangles, texts, fields with default bindings, the projection symbol, the revision table) is a
  `.pdldrw` file of its own; the standard library gains `templates/iso_a3.pdldrw` and
  `templates/ansi_b.pdldrw`. `drawing` leaves the reserved list in format 0.2 and `template` is a new
  top-level keyword; diagnostics `E9001` to `W9009`; a drawing's source hash covers its model and
  templates. The conformance scopes gain "every case", with the drawings. Forty-seven `drw_*` cases
  from `tools/gen_drawings.py`.
- Dimensions and annotations (format 0.2; #80, ADR 0058). `spec/drawing.md`
  § Dimensions and annotations: driven dimensions `dim <name> in=<view> linear|diameter|radius|angle|
  ordinate|chamfer ...` measured between the elements of faces, axes, edges, vertices and connectors
  in a view, placed and stacked by rule, with `pm=`, `dev=`, `limits=`, `class=` (or the size item of
  the model's PMI), `basic`, `reference` and `text=` with `{value}`; the drawing's `units=`, `dual=`,
  `decimals=` and `decimal=` and the number writing of ISO 129-1 and ASME Y14.5; `show_pmi` (sizes,
  angles, feature control frames, datum symbols, surface texture symbols and flag notes on leaders),
  `note` with bindings, `leader` with the fields of its target, `hole_callout` and `weld_symbol`.
  Nominal lettering (3.5 mm, boxes of 0.6 h per character), orphans (`E9017`), measuring errors
  (`E9018`), text overrides (`W9019`) and collisions (`W9020`). Annotation results; the longest
  visible piece of a reference breaks ties by its middle. A chamfer dimension takes the chamfer of a
  round edge, a conical face seen side on, on its outline, its leader out of the material (#148).
  Thirty-seven `ddm_*` cases from `tools/gen_drawing_dims.py`.
- Tables and balloons (format 0.2; #81, ADR 0058). `spec/drawing.md` § Tables and
  balloons: `bom_table` (a parts list, indented or flat, or with `weldment=` a cut list; columns with
  ISO and ASME headers; `rows=` and `continues=` to run a list over several tables; `grow=up|down`),
  `weld_table`, `balloon ... item_of=|items=auto` and `stack_balloon`. Codes `W9021` to `W9023` and
  `E9024`; tables take part in the placement checks `E9010` and `E9011`. Table and balloon results.
  Twenty-three `dtb_*` cases from `tools/gen_drawing_tables.py`.
- Sections and derived views (format 0.2; #79, ADR 0057). `spec/drawing.md`
  § Derived views: `section <name> of=<view> cut=line(p0, p1)|<ref>|steps([...])|aligned([p0, c, p1])`
  (full, plane, stepped, half and aligned sections, `flip`, `no_section=` for assemblies), `detail`
  (a circle or rectangle of its parent at a larger scale), `auxiliary ... normal_to=<ref>`,
  `breakout <name> in=<view> boundary=circle(...)|polygon([...]) depth=<length>|to(<ref>)`, and
  `breaks=`, `break_direction=` and `break_gap=` on views. The shape calls `line(...)`, `steps(...)`,
  `aligned(...)`, `circle(...)` and `polygon(...)` are values of `cut=` and `boundary=` (the grammar's
  `shape_call`). Kept material by a viewing-direction rule, cut faces named `cut(<view>)` with
  ordinals by centroid, hatching by angle and spacing with assembly instances alternating,
  labels without I, O and Q, captions after ISO 128-44 or ASME Y14.3, cutting lines and arrows in the
  parent. Codes `E9014`, `E9015` and `W9016`; view results gain cut faces, cutting lines, arrows,
  labels, captions, break lines and breakouts. A conformance request names the views it compares.
  Thirty-nine `dsc_*` cases from `tools/gen_drawing_sections.py`, the areas checked against
  build123d by `compare_reference.py`.
- Drawing views (format 0.2; #78, ADR 0056). `spec/drawing.md` § Views: `view <name>
  on=<sheet> orient=front|back|top|bottom|left|right|iso|dimetric|trimetric|normal_to(<ref>) at=(x, y)
  [up=] [scale=]` and projected views `projected_from=<view> direction=up|down|left|right [gap=]`,
  placed by first- or third-angle projection; `hidden=`, `tangent_edges=`, `centers=`, and for
  assemblies `exclude=` and `explode=`. A view shows every edge and the silhouettes of curved faces,
  visible or hidden by a ray rule, drawn once where they lie on one another; tangent edges, centre
  lines and marks, and cosmetic threads after ISO 6410-1 or ASME Y14.6. Every curve names its source
  (`edge(a & b)`, `silhouette(face)`, with the instance path in assemblies). Views keep within the
  frame and clear of each other and of the title block (`E9010` to `E9013`). Results `views`; the
  runner compares them at 1e-4 mm, and `compare_reference.py` cross-checks each view's totals with
  build123d. Twenty-nine `dvw_*` cases from `tools/gen_drawing_views.py`.
- Threads by profile and dimensions (draft, format 0.2; #145, ADR 0054 proposed). `spec/threads.md`:
  `thread ... form=<profile> d=<length> pitch=<length>|tpi=<number> label="..."` instead of `spec=`,
  with optional `taper=`, `gauge=` (the gauge plane's distance from the start) and `starts=` (lead n P),
  for threads the table does not hold. § Profiles defines every profile by formula from d and P:
  `iso_60`, `whitworth_55`, and the flat-crested `npt_60`, `trapezoidal_30` (ISO 2904), `acme_29`
  (ASME B1.5), `stub_acme_29` (ASME B1.8) and `buttress_45_7` (ASME B1.9, its 7 deg load flank
  `flank_end` on either side). Modeled threads of every profile and of several starts; the class of a
  thread by profile is free text; the label is the designation in the result and in PMI. The result
  of every thread gains `form` and `starts`; `family` is `null` for a thread by profile. `W5009` also
  covers a cone whose taper is not `taper=`. Twenty-seven new `thr_*` cases.
- Threads (draft, format 0.2; #18, ADR 0042 proposed). `spec/threads.md`: `thread <name> on=<face>
  spec= length=<length>|full from= class= hand=` and the flag `modeled`, external or internal by the
  face's orientation; the thread's diameters, pitch, extent, start, taper and gauge plane listed with
  the part. Parallel threads on cylinders and tapered threads (taper 1:16, diameters at the gauge plane)
  on cones. `spec/tables/threads.toml` (version 1): ISO 261 metric, ASME B1.1 UNC/UNF/UNEF, ISO 228-1
  G, ASME B1.20.1 NPT and ISO 7-1 R, Rc and Rp designations, with the basic diameters by formula
  (the Whitworth form exactly from its 55 deg angle); tapped holes take the coarse metric pitch from
  it. A cosmetic thread changes no geometry; a modeled one cuts the screw motion of the basic profile's
  space (ISO 68-1, ASME B1.1, ISO 228-1) into the body, with the faces `root`, `flank_start`,
  `flank_end`, `crest_start`, `crest_end` and `end`. `connector from=<thread>` gives a frame at the thread's start.
  `thread` is the first soft keyword (spec/versioning.md): not reserved, so parts that name a
  parameter `thread` stay valid. New code `W5009` (a face that does not fit the thread: its diameter
  or its taper) and expected key `threads`. Twenty-nine `thr_*` cases from `tools/gen_threads.py`.

- 3D curves, helices and sweeps along them (format 0.2; #14, #15, ADR 0041).
  `spec/curves.md`: `curve3d polyline points= bend=` (straight legs joined by circular bends, one radius
  or one per corner; pieces `s1`, `b1`, `s2`, ...), `curve3d spline through=` (a C2 cubic through the
  points by chord length, with optional end tangents, else natural ends) and `helix` (`radius=` or
  `start=`, two of `pitch=`, `turns=`, `height=`, `hand=`, `taper=`). `sweep path=` takes a curve, a
  helix or one piece; `align=start` carries the profile's plane to the start of the path. The profile
  moves with a rotation-minimizing frame (the helical frame on a helix). Faces are named
  `side(<segment>, <curve>.<piece>)`. New code `E5008` (a curve that cannot be built) and the expected
  key `curves` (lengths). Nineteen `crv_*` and `hlx_*` cases from `tools/gen_curves.py`, by closed
  form and quadrature, cross-checked against build123d. A connector used as a point is evaluated where the curve is
  declared, so it must be declared before the curve (`E2103` otherwise).

- Vertex references are normative (format 0.2; #23, ADR 0040 accepted). `spec/vertices.md`: vertices are
  the ends of edges that are not closed; `vertex(a & b & c)` (the vertices on all the faces),
  `vertex(<face>)`, `vertex(<edge>)` and `vertex(<edge>, start|end)`, ordinals by position, and
  `query(vertices, created_by=, adjacent_to=, nearest=)`. A vertex has no history of its own: it is
  worked out from its faces or edge each time. It stands for a point in `point at=`, `plane through=`,
  `axis through=`/`from=` and connector `origin=`. Ten `vtx_*` cases from `tools/gen_vertices.py`.

- Hole extras (draft, format 0.2; #17, ADR 0039 proposed). `spec/holes.md`: `point_angle=` (a
  conical drill point on a blind hole, role `tip`), `thread_depth=` (thread metadata), `clearance=` with
  `fit=close|normal|loose` (ISO 273), `cbore_for="ISO 4762"` and `csk_for="ISO 10642"`, with explicit
  values overriding the table. The tables are part of the format: `spec/tables/holes.toml`, versioned,
  each with its source; unknown sizes and standards are `E2501`. Fifteen `hole_*` cases from
  `tools/gen_holes.py`, closed form and cross-checked against build123d.

- Extrude end conditions are normative (format 0.2; #16, ADR 0038 accepted). `spec/end-conditions.md`:
  `to=` any face of the body, `to_next` (the nearest face across the profile that the rays enter when
  adding, or leave when cutting), `to_body=` another body, `offset=` (the end moved along the direction,
  positive short of the target) and `reverse`. Each point of the profile ends where its own ray meets
  the target. New code `E5007` (a target not across the whole profile, with the share reached; no face
  next, or two). Fourteen `ext_*` cases from `tools/gen_end_conditions.py`, closed form and
  cross-checked against build123d.

- Multi-body parts are normative (format 0.2; #11, #12, ADR 0037 accepted). `spec/bodies.md`: named bodies
  (`main` by default), `new_body=` and `body=` on solid features, `body=` on detail features (which
  otherwise act on the body holding their references), and the statements `boolean` (with `keep`),
  `split` (by a plane, into `<split>.above` and `.below`), `delete_body` and `move` (translate, rotate
  about an axis, frame to frame, `copy=`). References resolve in one body (`E3002` for a name in
  several, `E3005` across bodies); the part's result is all its bodies, its mass properties their
  sums. Fourteen `body_*` cases from `tools/gen_bodies.py` with per-body `bodies` values; the
  build123d cross-check compares them.
- Materials are normative (format 0.2; #10, ADR 0036 accepted). `spec/materials.md`: `material` takes
  `youngs`, `poisson`, `yield`, `uts`, `thermal_expansion`, `conductivity`, `standard` and `finish`
  beside `density`, and `library=` names a material library, a TOML file of materials whose values the
  statement's arguments replace; a library is a reachable file in `bundle.lock` and part of the
  source hash. New units (spec/units.md § Units for material properties): time and temperature
  dimensions, `s K N kN Pa kPa MPa GPa psi ksi J W`, and negative unit exponents (`K^-1`). New codes
  `E2306` (a name not in the library) and `E2307` (an invalid library). The standard material library
  `library/std/materials.toml` (thirteen materials with cited values) and 19 `mat_*` cases from
  `tools/gen_materials.py`; the runner compares `material` to 1e-9 relative.
- Conformance levels, the runner protocol and governance (#85; ADRs 0034 and 0035 accepted). `spec/conformance.md` defines
  four cumulative levels (1 reader, 2 evaluator, 3 geometry, 4 naming) claimed for parts or for parts
  and assemblies; which cases count toward each; how results are compared (the tolerances of
  `corpus/README.md` in one table, the first error only after a syntax error, lines of diagnostics);
  and `pardl-conformance/1`, a JSON request and reply through which
  `corpus/tools/run_conformance.py` checks any tool and reports the levels it passes (with a
  self-test against a stand-in tool). Forty cases from `tools/gen_diagnostics.py`: `diag_*` for every
  diagnostic code that had none, with the line of each diagnostic, and `fmt_*` with the exact
  canonical text of files written out of canonical form. `GOVERNANCE.md`: the maintainer decides
  until two independent implementations reach Level 3, the change process, release tags
  (`spec/versioning.md` § Releases), extensions only as metadata keys `x_<vendor>_<name>`
  (`spec/features.md` § Part metadata; cases `meta_extension` and `meta_err_extension`), and the use
  of the name. ADRs 0034 and 0035 (proposed). CI runs the runner's self-test and checks that the new
  cases are reproducible.
- The excavator reference model (#55): `asm_excavator`, the large model of spec/assembly.md
  § Conformance, from `tools/gen_excavator.py`. An original, simplified excavator front laid out by a
  skeleton: base, boom and stick; two boom cylinders and a stick cylinder as flexible instances of one
  cylinder sub-assembly, each with library fastener stacks on its end-cap and gland bolt circles;
  grease pins, lugs, a hose clamp and two hoses; the boom and stick angles as driving parameters.
  331 leaf instances, three poses with their transforms, joint coordinates, BOM and mass properties,
  and a clearance sweep of the rod eye against the boom, all computed in closed form and checked
  against build123d.
- Checks are normative (#51): `spec/assembly.md` § Checks defines `check <name> interference` with
  `among=`, `ignore=` (instances, copies, patterns, fastener stacks, routes, welds and pairs) and
  `min_volume=` (default `1000 mm² · t`), measured by the volume of each pair's intersection, a weld's
  bead never paired with its instances; and `check <name> clearance(a, b) min=`, the exact minimum
  distance between two sets of bodies; both optionally over a sweep (`over=`, `from=`, `to=`,
  `steps=`) with everything placed after the solve placed again at each step. A failing check is
  `E6403`, reported with the whole check table while the assembly still builds. `check` is in
  `spec/grammar.ebnf` and the argument order; `spec/kernel.md` gains `distance`. ADR 0033 (accepted).
  Sixteen conformance cases `asm_clash` and `asm_err_check_*`, from `tools/gen_checks.py`.
- Welds are normative (#50): `spec/assembly.md` § Welds defines `weld` with `between=`, `type=`,
  `size=` or `throat=`, `length=` (all, or per common edge with `pitch=`), `side=`, `density=` and the
  flags `all_around`, `field` and `bead`; the common edges of two instances (the edges of their union
  where a face of each meets at a concave corner); the bead (a triangle with legs `s` on the two
  faces, swept along each edge) as an excluded part instance whose mass counts; `weldment=` on
  instances, which makes them one BOM line with its members as a cut list; and the weld table.
  `E6406` is defined (`E6403` stays with `check`); `weld` is in `spec/grammar.ebnf` and the argument order, `weldment` in the
  instance's. ADR 0032 (accepted). Eleven conformance cases `asm_welded_bracket`, `asm_weld_tube`
  and `asm_err_weld_*`, from `tools/gen_welds.py`.
- Routed parts are normative (#49): `spec/assembly.md` § Routed parts defines `route` with `from=`,
  `to=`, `via=` (connectors and points), `d=`, `wall=`, `bend=`, `lead=` and BOM fields: straight
  leads along the end connectors' z axes, every corner rounded to the bend radius, the centreline
  length in closed form, a round section swept along it. The route is a part instance of the
  assembly with a BOM line of its own and the new field `length_mm` (`null` on every other line; the
  BOM cases are regenerated). `E6402` is defined; `route` is in `spec/grammar.ebnf` and the argument
  order. ADR 0031 (accepted). Seven conformance cases `asm_hose_route` and `asm_err_route_*`, from
  `tools/gen_routes.py`. The grammar also gains the assembly features of #48.
- Assembly-level features are normative (#48): `spec/assembly.md` § Assembly-level features defines
  `hole`, subtracting `extrude` and linear and circular patterns of them in an assembly, on connector
  planes, published planar faces and the assembly's planes, cutting the instances in the required
  `affects=` after the solve. Other features are `E5003`; a listed instance the tool misses is the new
  `W6017`. A machined instance is a BOM line of its own, with the new field `machined` (`[]` on every
  other line; the BOM cases are regenerated). `affects` is added to the argument order of `hole` and
  `extrude`. ADR 0030 (accepted). Seven conformance cases `asm_match_drill`, `asm_cut_relief`,
  `asm_warn_feature_miss` and `asm_err_feature_*`, from `tools/gen_asm_features.py`.
- Libraries and the standard library are normative (#46): `spec/library.md` defines `[libraries]`
  in `bundle.toml` (a name to a directory), `lib:<name>/<path>` resolved inside the library's root,
  relative paths inside a library, and `std`, which need not be declared: a tool then uses the
  standard library it ships. Standard parts follow a convention a fastener stack reads: one
  configuration per purchasable item (`m8x30`), parameters `size`, `d`, `pitch`, `length`, `h`, `m`,
  connectors `head_seat`, `tip`, `seat_a`, `seat_b`, `meta kind=purchased` and a `meta.number` per
  item. `library/std/` holds ISO 4762 and ISO 4017 screws, ISO 4032 and ISO 7040 nuts, ISO 7089 and
  DIN 127 B washers, simplified, from `tools/gen_library.py`. ADR 0028 records the choices. Nine conformance
  cases `lib_*` and `asm_err_lib_*`.
- Fastener stacks are normative (#47): `spec/assembly.md` § Fastener stacks defines `fastener` with
  `at=`, `bolt=`, `size=`, `washer=`, `nut=` or `into=`, `through=` or `far=`, `length=`, `engage=`,
  `engage_depth=` and `depth=`: the parts picked by size, the near and far sides measured along four
  probe lines at `0.75 d` from the axis (or `far=` by hand), the shortest standard length giving the
  protrusion past the nut or the engagement within a tapped hole's depth, and the instances
  `<fastener>.i<k>.bolt`, `.washer1`, `.washer2`, `.nut`, placed after solving. New `E6404` and
  `E6405`; `E6401` defined; argument order added to spec/canonical-form.md; `fastener` is in `spec/grammar.ebnf`. ADR 0029
  records the choices. Eight
  conformance cases `asm_fastener_*` and `asm_err_fastener_*`, from `tools/gen_fasteners.py`.
- Exploded views are normative (#45): `spec/assembly.md` § Exploded views defines `explode
  <name> { step ... }`. A step moves instances, sub-assemblies (as a whole), pattern and mirror copies
  and patterns by name (each instance once per step), by `distance=` along a direction or a line, or
  away from a line through each instance's origin (`radial=`); directions are taken in the solved pose
  and do not follow earlier steps; steps add up as translations; suppressed instances stay; a
  sub-assembly's own views do not apply in its parent. New `E6701` (an origin on the radial line);
  argument order `move, along, radial, distance`; `explode` is in `spec/grammar.ebnf`. ADR 0027
  records the choices. Twelve
  conformance cases `asm_explode_*` and `asm_err_explode_*`, from `tools/gen_explode.py`.
- Rules for assembly mass properties (#43): `spec/assembly.md` § Mass properties defines an
  assembly's mass, centre of mass and inertia tensor about it (kg, mm, kg·mm²) in a configuration or a
  sweep step, from its bodies: part instances including pattern and mirror copies, excluded and phantom
  ones, not suppressed or skeleton instances. A part's `meta mass` scales its unit-density inertia to
  that mass, `meta com` moves its centre; a part with neither mass nor density counts as zero with new
  `W6601`; a sub-assembly with `meta mass` is one body, its inertia scaled. Bodies combine by rotation
  (reflections included) and the parallel-axis rule; the tensor has negated products. Principal moments
  ascend, the axes follow a sign rule and are right-handed; § Comparing gives the tolerances. ADR 0024
  records the choices. Conformance cases `asm_mass_blocks` and `asm_mass_slider`, from
  `tools/gen_mass.py`.
- Rules for bills of materials (#42): `spec/assembly.md` § BOM defines a BOM's content. Lines
  are members (instances and pattern and mirror copies, in source order, phantoms dissolved where
  they stand, suppressed and `bom=exclude` ones left out) with the same file, configuration,
  overrides, mirroring and kind; quantities count them. An indented BOM nests the lines of `made`
  sub-assemblies; a flat one lists parts and purchased assemblies with total quantities. Item numbers
  per list of lines, by `numbering=first_appearance|sorted_by_number`, with `item=<n>` pins that the
  other lines skip (`E6501` for a clash). Line fields (number, mirrored number with `W6503`,
  revision, description, material, mass, vendor) and a canonical JSON form. New `meta
  mirrored_number`; `bom` options `numbering=`, `structure=`, `columns=`. ADR 0023 records the
  choices. Eighteen conformance cases `asm_bom_*` and `asm_err_bom_*`, from `tools/gen_bom.py`.
- Rules for skeletons and `uses` (#41): `spec/assembly.md` § Skeleton lets a part read a
  skeleton's parameters, datums, sketches (as profiles and paths) and connectors (as coordinate
  systems) under an alias, in the skeleton's frame, from the skeleton file's own values in the
  configuration that `config=` or the part's `<alias>.config` chooses (`E6006`); nothing else of the
  skeleton is visible (`E2102`), and its parameters cannot be overridden from the part (`E2401`). A part
  with no solid feature is valid (`E5006` only where a statement needs a body). A skeleton instance takes
  no override block, `flexible` or `bom=` and cannot be patterned (`E5001`), and adds no geometry; new
  `W6016` reports a part built for another configuration of a skeleton than the one the assembly
  places. The source hash gains a `uses:<alias>` piece (spec/bundle.md); lock entries leave it out and
  list the skeleton itself. ADR 0022 records the choices. Conformance cases `asm_skeleton_frame`,
  `asm_skeleton_mismatch` and thirteen `asm_err_skeleton_*`, from `tools/gen_skeletons.py`.
- Rules for instance patterns and mirrored instances (#40): `spec/assembly.md` § Repetition and
  variation places copies after the solve, in source order, from the solved seeds: `pattern` with
  `follow=` (copy `k` at `F_k · F_1⁻¹ · P` over the connector's instances in connector order), with
  `dir= count= spacing=` or with `axis= count= [angle=]`, and `skip=`; `mirror_instance` as a mirror
  copy (a reflected transform, `mirrored: true`) or with `part=` as an opposite-hand part posed by
  its first connector (`E6013`, new `W6015`). Copies are named `<pattern>.i<k>.<seed>`, add no
  degrees of freedom, may be named by tags but not by mates, and a configuration may suppress one.
  ADR 0021 records the choices; the canonical argument orders of `pattern` and `mirror_instance` are
  added. Conformance cases `asm_bolted_flange`, `asm_instance_patterns`, `asm_mirror`,
  `asm_mirror_mismatch`, `asm_flexible_pattern` (copies inside a `flexible` sub-assembly are placed
  after the parent's solve), fifteen `asm_err_pattern_*` and three `asm_err_mirror_*`, from
  `tools/gen_patterns.py`.
- Draft rules for sub-assemblies and assembly configurations (#38, #39): `spec/assembly.md`
  § Sub-assemblies defines rigid sub-assemblies (solved alone, one body) and `flexible` ones, whose
  instances and mates join the parent's solve, named by path (`cyl.barrel`, `cyl.stroke_j`), with
  their own `ground` released and their pose solved alone as the start; a parent drives their joints
  through the override block and may couple them by path (`E6001` with a hint for a joint of a rigid
  one). § Configurations and suppression adds `<instance>.config = <name>` for the file's own
  instances (`E6001`, `E5001`, `E6006`) and requires a boolean `suppress if` (`E2601`). A parameter
  passed to a flexible instance may make a configuration a pose; one that chooses an instance
  configuration is not. ADR 0020 records the choices. Conformance cases `asm_boom_mini`,
  `asm_config_options` and eight error cases, from `tools/gen_subassemblies.py`.
- Draft rules for surface mates (#37): `spec/assembly.md` § Surface mates defines `tangent` (the
  analytic pairs of planes, cylinders and spheres, `outside`/`inside`), `path` (a point on a published
  chain of lines and arcs, a joint with the arc-length coordinate `s`, limited to the chain, and the
  flag `tangent`) and `cam` (a roller or ball follower on the offset of an extruded profile of lines and
  arcs, `outside`/`inside`), on published geometry placed with the instances, with the chain's start
  and the argument errors fixed (ADR 0019). The canonical flag order of `mate` adds `outside`,
  `inside` and `tangent`. Conformance cases `asm_cam_follower`, `asm_pin_in_slot`, `asm_tangent`,
  six `asm_err_surface_*` and three `asm_err_path_*` cases, from `tools/gen_surface.py`.
- Draft rules for couplings (#36): `spec/assembly.md` § Couplings defines `gear`, `rack_pinion`,
  `screw` and `couple` as one linear equation over joint coordinates, named by mate name or
  `<mate>.<coordinate>`, with their values, flags, argument errors and dimensions. An angle that a
  coupling uses is unwrapped: it counts whole turns, its drive and limits are not taken modulo 360 deg,
  and its turns are fixed by the drives through the couplings (ADR 0018). The canonical argument order
  of `mate` adds `ratio`, `offset`, `radius` and `lead`. Conformance cases `asm_gear_train`,
  `asm_rack_pinion`, `asm_lead_screw`, `asm_gear_free` and fourteen `asm_err_coupling_*`, from
  `tools/gen_couplings.py`.
- Rules for joints (#34, #35): `spec/assembly.md` § Joints defines `revolute`, `slider`,
  `cylindrical`, `planar`, `ball`, `universal` and `pin_slot` by the motion `J` that places `a` on `b`,
  their equations and named coordinates, the angle window (`(−180, 180]`, or centred on the limits),
  drives (`drive=`, `drive_<coordinate>=`), limits (`min=`, `max=` and per coordinate; solved as
  inequalities, `I6203` at a limit, `E6302` for a drive outside them, `E6102` when the equations hold
  only beyond a limit), poses and sweeps. ADR 0017 records the choices. The canonical argument order of
  `mate` places drives, then minimums, then maximums, each in coordinate order. Conformance cases
  `asm_joint_kinds`, `asm_cylinder_basic`, `asm_four_bar`, `asm_joint_limit` and eleven
  `asm_err_joint_*`, with new keys `joints`, `active`, `poses`, `configs` and `sweep`, from
  `tools/gen_joints.py`.
- Conformance cases for part metadata (#9): `meta_config` and `meta_none` list the resolved metadata
  (new `meta` key, also under `configs`), and ten `meta_err_*` cases cover E2303, E5001, E2202,
  E2301, E2501 and E2401. For keyword gating (#13), `ver_name_01`, `ver_err_name` (E1104) and
  `ver_err_statement` (E0103). For migration (#13), four `mig_*` cases with `before.pdlprt` and
  `after.pdlprt` or `refused`, a layout defined in `corpus/README.md`. All come from
  `tools/gen_format.py`.
- Rules for an instance's `@hint` (spec/assembly.md § Placement): it follows the override block
  (`instance_decl` in grammar.ebnf, canonical order), is the start of a mated instance without `at=`
  (in place of `rotate=`), is not used when `at=` is given, and is ignored for an instance that no mate
  refers to; the quaternion is normalized when read and written with `qw >= 0`; a malformed hint is
  `E5001`, even where it is not used. Conformance cases `asm_hint` and three `asm_err_hint_*`.
- Rules for the classic mates and solving (#33): `spec/assembly.md` § Classic mates gives, for
  `fastened`, `coincident`, `concentric`, `parallel`, `perpendicular`, `distance` and `angle`, the
  default primitive, every allowed pair with its equation and the degrees of freedom it removes, the
  orientation flags and their defaults, the signs (`distance` along `b`'s normal, `angle` right-handed
  about the required `about=`, `fastened` `rotate=`/`offset=` in `b`'s frame) and the argument errors
  (`E5001`, `E2202`, `E6101`). The set covers FreeCAD's Assembly constraints between points, lines and planes: `distance` also between two lines (parallel, apart) and between a line and a plane (parallel, offset), a zero distance is `coincident`, `fastened` takes `opposed` (z against z), and `angle` without `about=` is unsigned. § Solving: rigid bodies (a rigid sub-assembly solved first), tolerances,
  the nearest solution, degrees of freedom split into translations and rotations, `I6201`, `W6103`,
  `E6102`, `E6301`, `I6202`. 18 conformance cases from `tools/gen_mates.py`.
- Rules for `bundle.lock` (#30): which files it lists (everything reachable from the entry),
  their hashes (the source hash of PARDL source files, a plain SHA-256 of other files), its exact bytes,
  `W6003`/`E6003` and strict mode, `rev=` against the configured `meta revision` (`E6005`), and notes
  on storage (no particular version control assumed) and locking after a release. `spec/bundle.md`
  defines the source hash byte for byte. Conformance cases `asm_lock*` and `asm_err_rev`.
- Rules for assembly files (#29): resolving `part()`/`assembly()` paths (relative to the file,
  inside the bundle, or `lib:`), instances (`config=`, override blocks, name scope), reference paths
  into rigid and flexible sub-assemblies, and placement (`rotate=` in order about the fixed axes, then
  `at=`; nested placements composed); `ground` takes no arguments; `E6006`; canonical argument order
  for `instance`. Conformance cases `asm_placement` (cross-checked against build123d) and 15 invalid
  `asm_err_*` bundles (`tools/gen_assemblies.py`).
- Conformance cases for connectors (#28): `con_hole_frames`, `con_explicit`, `con_revolution`,
  `con_split_axis`, `con_mirror_holes` and `con_datum_hole` with expected frames cross-checked against
  build123d, and eight invalid parts (`con_err_*`).
- Conformance cases for `publish` (#28): `pub_surfaces`, `pub_edges`, `pub_split`, `pub_sphere`
  and `pub_torus` with entities cross-checked against build123d, and five invalid parts (`pub_err_*`).
- Connectors and published faces on the six hydraulic parts (pin joints, rod threads, ports, tie rods,
  mounting faces, bearing surfaces), cross-checked against their build123d models; the clevis also for
  its `heavy` configuration. `con_suppressed` and `con_err_connector_ref`.
  `compare_reference.py` also compares connector frames.
- `con_sweep_flange`, `con_sweep_pocket`, `con_sweep_shell`, `con_sweep_mirror`: the naming-robustness
  parts with connectors (on pattern instances, tagged faces, mirrored holes, chamfered bore walls),
  whose frames are listed for every swept parameter set (#28).

### Changed
- `spec/expressions.md` lists every kind that `type` takes in `query(...)`, for faces and for edges, as `spec/naming.md` does.
- `spec/canonical-form.md` no longer lists `depth` for `extrude`, which has no such argument.
- Guided lofts are specified in full (spec/features.md § Guided loft): one guide, a sketch `line` or
  `arc`; exactly two sections, both circles or both polygons with the same number of sides, in planes
  normal to the guide at its ends; the sections carried in the guide's rotation-minimizing frame, the
  points (1 - t) a + t b of corresponding points at the fraction t, polygons paired by the shift with
  the least sum of squared distances. `E5003` and `E5002` for the rest. `feat_loft_guided` now has
  every value computed independently (no `baseline`), and eleven `lft_*` cases come from
  `tools/gen_loft_guides.py`.
- The specification states what the format is and leaves out what it is not: no chapter has a "Not
  yet" section or defers a construct to a later version or phase any more. Ribs along arcs, patterns
  of several axes, splitting by a body, closed splines, a variable helix pitch and future hole tables
  are no longer mentioned; a spline enters sketch constraints through its points (spec/sketch.md);
  `E0001` reads "unsupported statement" and `E5003` names a construct the format does not allow there;
  a drafted extrusion up to a face is `E5003` as a rule of the format (case `ext_err_draft`).
- `E5004` has a case (`body_err_split_miss`), so spec/conformance.md § Codes without a case lists two
  codes.
- The format is named **PARDL**, the Parametric Assembly & Representation Design Language
  (ADR 0026, `spec/name.md`). The header is `pardl <major>.<minor>`; no other header keyword is read
  (`E1101`). Each file kind has its own extension: `.pdlprt` for parts (also skeletons and library
  parts), `.pdlasm` for assemblies, `.pdldrw` for drawings (Phase 4); archived bundles are `.pdlz`.
  The content decides a file's kind; a file whose extension does not match it gets the new warning
  `W2702` (case `asm_warn_extension`). The source-hash label is `pardl-source-v1`. Version numbers
  are unchanged. Every corpus file is renamed and its header changed, so the source hashes in
  `bundle.lock` and `expected.json` files change. The requirements document is now
  `docs/PARDL-Requirements.md`. Earlier entries in this file use the new name and extensions too.

### Fixed
- `drw_err_argument` used `units=` as an argument `drawing` does not have, but § Dimensions and
  annotations made `units=` an argument of `drawing`. It now writes a sheet's `size=` on the drawing.
- After the rename, `asm_gear_free` was not in canonical form: the longer extension took one
  instance line past 100 columns, so its override block now stands on its own lines. `.gitattributes`
  keeps `.pdlasm` and `.pdldrw` files at LF line endings, like `.pdlprt`.
- Topology counts no longer follow one modeller's storage (#119, ADR 0025). The primitives' expected
  `faces`, `edges` and `vertices` were the counts of a kernel that cuts periodic surfaces at a seam
  and stores poles as degenerate edges, so other conforming tools failed them. `corpus/README.md`
  § Topology now defines the counts: faces are connected pieces of one surface, edges maximal curves
  between two different faces (no seams, no degenerate edges), vertices the end points of edges that
  are not closed curves. New counts: `prim_cylinder` 3/2/0, `prim_cone` 2/1/0, `prim_sphere` 1/0/0,
  `prim_torus` 1/0/0, `prim_tube` 4/4/0 (faces/edges/vertices); the block, wedge and hexagonal prism
  are unchanged. The reference models count by the same rule and `compare_reference.py` now compares
  every count, not only `solids`.
- Nine assembly cases of #38 and #39 were not in canonical form (spec/canonical-form.md): the flag
  `flexible` came before `at=`, and some `config` blocks spanned several lines. Their generator now
  writes them canonically; their expected results are unchanged.
- `spec/diagnostics.md` said that a file with *any* error has no canonical form. That contradicted
  `spec/canonical-form.md` (syntax errors only) and the corpus, whose invalid cases are in canonical
  form. Both now say syntax errors only, and `canonical-form.md` defines them: the `E1xxx` codes,
  `E0101`, `E0103`, and `E0001` for a statement that starts with a reserved word.
  `corpus/README.md` says which cases are exempt from canonical form.
- `hyd_rod_clevis` (and `spec/examples/rod_clevis.pdlprt`): `pin_dia` ranges from 10 to 36 mm instead
  of 60 mm (#96): from 37 mm the bore's rim chamfer reaches the faces of the 40 mm jaw, and from 40 mm
  the bore leaves it. `expected.json` has a sweep over 10, 15, 20, 25 and 28 mm, where the topology
  stays the same, and a new `builds` list for 30, 34 and 36 mm, where it changes (the chamfer meets
  the nose fillets, the bore cuts the fillets) and the part must still build and match; values from
  the build123d model. The failure at 32 mm reported in #96 was a kernel artifact, see below.
- `spec/naming.md`: what a kernel stores as several faces or edges where geometry has one (cut at the
  seam of a periodic surface) is one face or one edge. Faces with the same ID on the same surface
  that share an edge are one face, and ordinals count these pieces. Edges that join the same faces
  and continue one another on one line or circle are one edge, and a reference selects all of them.
  Edges with the same faces are ordered by their halfway point (a closed circle by its centre)
  rather than "midpoint position", which a kernel's seam decides for a closed edge.
- § Degrees of freedom counts only the bodies that a mate refers to: an instance that no mate refers to
  stays where it is placed (§ Solving) and adds no degrees of freedom, as `asm_placement` already
  assumed.

### Clarified
- `spec/drawing.md` § Dimensions and annotations: a linear dimension whose elements' mean lies on the
  view's centre (as a symmetric part's do) is placed on the side `+n` (`(p − c) · n ≥ −ε`); the
  balloons of one statement are each an annotation for the collision check, so they keep clear of
  each other (#84).
- `spec/features.md` § Fillet geometry: a round's section in every plane normal to the edge is the
  arc of radius r tangent to both faces; `r=(start, end)` varies linearly in arc length from the end
  that sorts first by (x, y, z) (#22). Format 0.1 had left the start and the law to the kernel.
- `spec/features.md` § Published geometry: a tool may store a tessellation or sampled polyline of
  free-form entities at a resolution of its choosing (the fixed "modeling tolerance times 100" is
  removed); the accuracy that mates need is defined with the mates (#37).
- `spec/assembly.md` § `connector`: naming of single- and multi-position holes and skipped pattern
  instances; the order flip → rotate → offset and the sense of `rotate`; `origin_at` along the oriented
  axis; explicit directions keep their sign; diagnostics for wrong `from=`, zero directions and name
  clashes. Canonical argument order for `connector`.
- Connectors on a face of revolution split into pieces take all pieces (one axis) unless an ordinal
  picks one; `from=` accepts mirrors of holes (`.m1` original, `.m2` copy, nested outermost first);
  a hole on a datum plane gives a connector on the plane with z opposite to the drilling direction.
- `spec/assembly.md` § `publish`: faces or edges (not both), edge chains, split faces, the order of
  entities, and the kernel-independent parameters of each surface and curve type.
- Connectors and published entities that refer to a suppressed feature are suppressed with it
  (`I6014`); connectors may not refer to other connectors (`E5002`; share a frame through a `csys`).

### Changed
- Sub-assemblies and assembly configurations are normative (#38, #39): `spec/assembly.md`
  § Sub-assemblies (rigid and `flexible`) and § Configurations and suppression (`<instance>.config`,
  boolean `suppress if`); ADR 0020 is accepted. The status of § Statements now also lists `rev=` and
  `@hint(...)`, normative since #30 and #33, and every mate kind.
- Couplings and surface mates are normative (#36, #37): `spec/assembly.md` § Couplings and § Surface
  mates, with unwrapped angles and the surface mates in § Solving; ADR 0018 and ADR 0019 are accepted.
  Every mate kind in the table of the statement `mate` is now normative.
- Joints are normative (#34, #35): `spec/assembly.md` § Joints, with their drives, limits, poses and
  sweeps, and the joint kinds of the statement `mate`; `I6203` and `E6302` are in
  `spec/diagnostics.md`. ADR 0017 is accepted.
- The classic mates and solving are normative (#33): `spec/assembly.md` § Classic mates and § Solving
  (except joint limits and `drive`, #34), the statement `mate`; `mate_decl` is in `grammar.ebnf`;
  `E6101`, `E6102`, `W6103`, `I6201`, `I6202` and `E6301` are in `spec/diagnostics.md`.
- The version lock is normative (#30): `spec/assembly.md` § Version lock, with `W6003`, `E6003` and
  `E6005` in `spec/diagnostics.md`. Only the `[libraries]` table of § Files and bundles stays a draft.
- Assembly files are normative (#29): `spec/assembly.md` § Files and bundles (without the version lock
  and libraries), § Assembly file for `meta`, `param`, `instance`, `ground`, `config` and `tag`,
  § Instances, § References and § Placement before solving. `assembly_decl`, `instance_decl` and
  `ground_decl` are in `grammar.ebnf`; `E6001`, `E6002`, `E6004`, `E6006` and `E6012` are in
  `spec/diagnostics.md`. The other assembly statements stay drafts.
- Connectors and published geometry are normative: their rules moved from `spec/assembly.md` (draft)
  to `spec/features.md` § Connectors and § Published geometry, unchanged. `connector_decl` and
  `publish_decl` are in `grammar.ebnf`; `E6011` and `I6014` are in `spec/diagnostics.md`; the
  versioning table lists both keywords as normative. `spec/assembly.md` keeps summaries (#28).
- The specification describes the format only, not a particular program. `kernel.md` is now
  "Geometric semantics", with T2 as the conformance criterion between
  implementations; `bundle.md` keeps the layout, archive and source hash; `io.md` keeps only `import` (exports
  are a tool's concern); `diagnostics.md` defines validity and the standard codes;
  the requirements document is now about the format (section numbers unchanged).
- STEP is never required by the format; tools produce it on request.
- Phases may overlap; a phase is complete when its gate holds.

### Added
- Format 0.2: schema-evolution rules, keyword gating by the file header, `E0103`, migration rules
  (`spec/versioning.md`, ADR 0016).
- Part metadata (`meta`, `meta.<key>` overrides in configurations; `spec/features.md`); the hydraulic
  corpus parts and the rod clevis example carry part numbers.
- Draft Phase 2 specification: assemblies, connectors, mates, BOM (`spec/assembly.md`, ADR 0015).
- Roadmap (`docs/roadmap.md`).

## Format 0.1 (2026-10-19)

- Specification of single parametric parts: lexical structure, grammar, canonical form, diagnostics,
  reserved keywords, units, expressions, parameters and configurations, sketches and constraints,
  features (reference geometry, extrude, revolve, sweep, loft, holes, fillets, chamfers, shell, draft,
  rib, patterns, mirror, STEP import), persistent naming, geometric semantics, bundle layout.
- Conformance corpus of 43 parts (sketch stress, primitives, features, naming robustness with parameter
  sweeps, hydraulic components) with build123d reference models.
- ADRs 0001, 0004, 0006 and 0010.
