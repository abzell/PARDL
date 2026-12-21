# Assemblies

Status: **draft** (Phase 2 of the format). Source requirements: 13 (Phase 2). Decisions: ADR 0015.
Sections become *normative* one by one as they are reviewed and covered by conformance cases; changes
to this text are recorded in ADRs. **Normative so far:** § Files and bundles with § Version lock (#30) and
`[libraries]` (#46, spec/library.md), § Assembly file with § Statements (the rows `meta`, `param`, `instance`, `ground`,
`config` and `tag`), § Instances, § References and § Placement before solving (format 0.2, #29),
the row `mate` with § Classic mates and § Solving (#33), § Joints (#34, #35), § Couplings (#36),
§ Surface mates (#37), § Sub-assemblies (#38), § Configurations and suppression (#39), the rows
`pattern` and `mirror_instance` with § Repetition and variation (#40), § Skeleton (#41), the row `bom`
with § BOM (#42), § Mass properties (#43), the row `explode` with § Exploded views (#45), the row
`fastener` with § Fastener stacks (#47), § Assembly-level features (#48), the row `route` with
§ Routed parts (#49), the row `weld` with § Welds (#50), the row `check` with § Checks (#51), and the part side (§ `meta`, § `connector`, § `publish`, normative in spec/features.md). Every other section is a draft. The roadmap is in [`../docs/roadmap.md`](../docs/roadmap.md).

An assembly places instances of parts and other assemblies relative to each other and records the design
intent behind the placement: which frames meet, what may still move, which values drive the pose. Like
a part, it is a recipe: the resolved transforms are derived from it and are not part of the source
(apart from optional solver hints).

## Principles

1. **Parts publish, assemblies consume.** A part declares named **connectors** (coordinate frames) and
   **published** faces or edges. An assembly may refer only to those, to the part's datums
   (`plane`, `axis`, `point`, `csys`) and to its implicit `origin` connector. It never refers to a raw
   face, edge or kernel index of a part. A part edit that keeps its connector names never breaks an
   assembly.
2. **Everything resolves to a transform.** Every instance ends with one rigid transform relative to the
   assembly origin. Mates, joints, patterns and fastener stacks are intent that the assembly solver turns
   into those transforms.
3. **Determinism.** The same text gives the same transforms. Where a mate allows several solutions, the
   text chooses one with an explicit orientation flag; a solver never picks "the closest" by itself.
   Tools may write solved poses back as `@hint(...)`, as for sketches.
4. **Interfaces are enough to solve.** Mates use only the connectors and published geometry of the
   parts. An implementation can therefore check, solve, pose and list an assembly (BOM, mass) from each
   part's interface data and properties, without regenerating geometry in the assembly. Only geometry
   that the assembly creates itself (assembly features, routed parts) and geometric checks
   (interference, clearance) need the parts' regenerated shapes.
5. **References point backward.** An assembly may reference parts, sub-assemblies and its skeleton; a
   part may reference a skeleton; nothing may reference the assembly that contains it (`E6004`).

## Files and bundles

Status: **normative** (format 0.2), including § Version lock and the `[libraries]` table with `lib:`
paths (#46, spec/library.md).

```
excavator_boom/
  bundle.toml                 entry = "assemblies/boom.pdlasm"
  bundle.lock                 source hashes of every referenced file (written by tools)
  parts/        *.pdlprt      one part per file
  assemblies/   *.pdlasm      one assembly per file
  skeletons/    *.pdlprt      layout parts (optional)
  library/                    standard parts, or a path to a shared library bundle (see "Libraries")
```

- A source file holds exactly one `part` **or** one `assembly` (`E2701`): a part in a `.pdlprt` file,
  an assembly in a `.pdlasm` file (spec/name.md; a mismatch is `W2702`).
- Files that use any construct of this chapter declare `pardl 0.2` (spec/versioning.md). Under a
  `pardl 0.1` header, `assembly` and `instance` are reserved words (`E0001`, spec/reserved.md).
- `bundle.toml` gains `[libraries]`: a table of name to path (spec/library.md), so
  `part("lib:std/iso4762.pdlprt")` resolves without relative paths.

**Resolving a file.** The string in `part("...")`, `assembly("...")` and `skeleton("...")` is a path
with `/` separators:

- relative to the directory of the file that contains it (an assembly in `assemblies/` refers to
  `"../parts/rod.pdlprt"`); `..` is allowed, but the resolved path must stay inside the bundle root
  (the directory of `bundle.toml`, or of the entry file for a loose file);
- or `lib:<name>/<path>`, resolved inside the library `<name>` (spec/library.md § Resolving `lib:`
  paths; `std` need not be declared); nothing else reaches files outside the bundle.

A path that leaves the bundle, a file that does not exist, a library that is not declared, and a file
whose content is not what the call says (`part(...)` naming an assembly, `assembly(...)` naming a
part) are `E6002`. A file that refers back to itself, directly or through other files, is `E6004`;
the message lists the cycle (`assemblies/a.pdlasm -> assemblies/b.pdlasm -> assemblies/a.pdlasm`).
Referenced files are checked as files of their own: their diagnostics are reported against them,
and an assembly whose referenced file has errors does not build.

### Version lock

The requirement "reference part files by path and version hash" is met by **`bundle.lock`**, not by
hashes in the source text, so that editing a part does not rewrite every assembly that uses it. The
lock records which exact files were last verified together; tools write it on request (for example
after a review or a release) and check it on every build.

```toml
format = "0.1"

[files]
"assemblies/boom.pdlasm" = "sha256:9ab0..."
"imports/seal.step" = "sha256:41c7..."
"parts/rod.pdlprt" = "sha256:2f1c..."
```

**Content.** `bundle.lock` lies next to `bundle.toml`. It lists every file reachable from the bundle's
entry: the entry itself, every file named by `part(...)`, `assembly(...)` or `skeleton(...)`
(in an instance or a `uses`), recursively, every file named by `import` in any of them, and every
material library named by `material ... library=` (format 0.2, spec/materials.md). Files of the bundle that nothing reaches
are not listed. Each key is the file's path relative to the bundle root with `/` separators (a library
file: `lib:<name>/<path>`); each value is

- for a PARDL source file: its source hash (spec/bundle.md) with no configuration (an empty `config`
  piece), no imports, no skeletons and no material library (no `import:`, `uses:` or `material:`
  pieces). It
  covers the canonical text, so reformatting a file (spacing, line breaks, argument order) does not
  change it; comments are part of the canonical text, so editing one does;
- for any other file (an imported STEP file): `sha256:` and the SHA-256 of its bytes.

**Bytes.** UTF-8, LF line ends: the line `format = "0.1"`, an empty line, the line `[files]`, then one
line `"<key>" = "<value>"` per file, sorted by key in byte order, and a final line break. Equal content
gives equal bytes, so locks written by different tools can be compared directly.

**Checking.** Without `bundle.lock` nothing is checked. With it, a tool reports `W6003` for every
reachable file whose current hash differs from the lock or that the lock does not list (the message
names the file); entries for files that are no longer reachable are ignored. In a **strict mode** meant
for release builds, the same findings are `E6003`, and so is a missing or unreadable lock. How a tool
offers strict mode (a command-line option, a release step of a document management system) is the
tool's choice.

**Revisions.** An instance may pin a revision: `rev="B"` requires the referenced part's `meta revision`,
under the configuration the instance builds (spec/features.md § Part metadata), to be exactly `"B"`;
anything else, including a part without a revision, is `E6005`.

Notes:

- The lock assumes no particular version control. It is an ordinary file of the bundle; Git, a PDM
  system or plain directories store and version it like the source files. Rebuilding an older state is
  the job of that storage (an older commit, a PDM "as stored" retrieval); the lock tells whether the
  files at hand are the ones that were verified together.
- Write the lock after any step that changes the files. A document management system that writes the
  `meta revision` of a part when it releases it changes that file, and so its hash: lock after the
  release, not before, or every freshly released part reports `W6003`.

## Part side: metadata, connectors and published geometry

These statements are added to **parts**. They are normative in [features.md](features.md); the
summaries below show how assemblies use them.

### `meta`

**Normative in [features.md](features.md) § Part metadata** (implemented, #9); summary:

```
meta number="HC-110-014" revision="B" kind=made vendor="" mass=0.84 kg color=(0.7, 0.7, 0.72)
```

| Key | Value | Use |
| --- | --- | --- |
| `number` | string | part number (BOM, STEP product id) |
| `mirrored_number` | string | part number of the mirror image (BOM lines of mirror copies) |
| `revision` | string | revision (BOM, STEP product version, `rev=` pins) |
| `kind` | `made`, `purchased`, `phantom` | BOM classification (default `made`) |
| `vendor`, `vendor_number` | string | purchased parts |
| `mass` | mass | overrides the computed mass (purchased parts with simplified geometry) |
| `com` | `(x, y, z)` | overrides the center of mass, only together with `mass` |
| `color` | `(r, g, b)` in 0..1 | display colour (viewer, GLB, STEP presentation) |

The part's description is the string after its name (`part rod "Piston rod, 50 mm"`). `meta` may
appear once (`E2303`). Configurations may override `meta` keys: `config heavy { meta.number = "HC-110-015" }`.

### `connector`

**Normative in [features.md](features.md) § Connectors**; summary:

```
connector pin_axis from=pin_bore                 # hole: origin at the entry, z out of the material
connector mount    origin=base.cap_start z=base.cap_start x=+X
connector seat     csys=seat_csys rotate=90 deg offset=(0 mm, 0 mm, 2 mm)
```

A connector is a named right-handed frame owned by the part, evaluated after the last feature. It is
taken from a hole (one per position), a `csys`, or an origin and axes; the sign of an axis taken from
a face of revolution follows a fixed rule, so no frame depends on the kernel. A connector that refers
to a suppressed feature is suppressed with it (`I6014`).

Every part has the implicit connector `origin` (the part frame) and its datums are visible to
assemblies under their own names (`plate.plane.XY`, `plate.mid_plane`, `plate.pin_axis_a`).

### `publish`

**Normative in [features.md](features.md) § Published geometry**; summary:

```
publish cam_lobe  = cam.side(lobe.s1)
publish slot_path = edge(slot.side(g.top) & base.cap_end)
```

Makes faces or an edge chain visible to assemblies for mates that cannot be written with frames
(`tangent`, `cam`, `path`) and for named interference checks. Each entity is described by its type and
kernel-independent parameters.

## Assembly file

Status: **normative** (format 0.2) for the statements `meta`, `param`, `instance` (with `rev=`,
§ Version lock, `flexible`, § Sub-assemblies, and `@hint(...)`, § Classic mates), `ground`, `config`
(parameter overrides, `suppress` and `<instance>.config`, § Configurations and suppression), `tag` and
`mate` (every kind in the table, § Classic mates to § Surface mates), `pattern` and `mirror_instance`
(§ Repetition and variation), `bom` with the `instance` arguments `bom=` and `item=` (§ BOM),
`explode` (§ Exploded views), `fastener` (§ Fastener stacks) and `skeleton(...)` as an instance
source (§ Skeleton). The other
statements are drafts; a tool that does not implement one reports `E0001`.

```
pardl 0.2

assembly boom_cylinder "Boom cylinder, 110 bore, 900 stroke" {
  meta number="HC-110-900" revision="A"

  param stroke    = 900 mm
  param extension = 450 mm range(0 mm, 900 mm) doc "Rod extension, the driving value"

  instance barrel = part("parts/barrel.pdlprt")
  instance gland  = part("parts/gland.pdlprt")
  instance rod    = part("parts/rod.pdlprt") config=chromed
  instance eye    = part("parts/rod_eye.pdlprt")
  instance piston = part("parts/piston.pdlprt") { bore = 110 mm }

  ground barrel

  mate gland_seat fastened(gland.seat, barrel.head_end)
  mate rod_slide  slider(rod.axis, barrel.bore_axis) drive=extension min=0 mm max=stroke
  mate piston_on  fastened(piston.rod_seat, rod.piston_end)
  mate eye_thread fastened(eye.thread_seat, rod.thread_end) rotate=0 deg

  config default retracted { extension = 0 mm }
  config extended          { extension = stroke }
}
```

### Statements

| Statement | Form |
| --- | --- |
| `meta` | as for parts (`kind=phantom` makes the assembly transparent in the BOM) |
| `param` | as for parts; assembly parameters may be passed to instances and drive joints |
| `instance` | `instance <name> = part("<path>") \| assembly("<path>") \| skeleton("<path>")`, then optional `config=<name>`, `rev="<revision>"`, `at=(x, y, z)`, `rotate=[(axis, angle), ...]`, flag `flexible` (sub-assemblies), `bom=made\|purchased\|phantom\|exclude`, `item=<n>` (§ BOM), `suppress if <expr>`, an optional override block `{ param = expr; ... }` and an optional `@hint(...)` |
| `ground` | `ground <instance>`: fixes the instance where its `at=` and `rotate=` place it (at the assembly origin without them). `ground` takes no arguments (`E5001`): the placement is written once, on the instance. At least one instance is grounded (`E6012` otherwise); the first instance is **not** grounded implicitly. |
| `mate` | `mate <name> <kind>(<ref>, <ref>[, ...]) [= <value>] { <arg> } [suppress if <expr>]` (below) |
| `pattern` | component patterns (below) |
| `mirror_instance` | mirrored components (below) |
| `config` | as for parts, plus instance configuration overrides and instance suppression (below) |
| `bom` | BOM options (§ BOM) |
| `check` | interference and clearance checks (§ Checks) |
| `fastener` | fastener stacks (below) |
| `route` | routed tubes, hoses and cables (§ Routed parts) |
| `weld` | welds between components, and `weldment=` on instances (§ Welds) |
| `explode` | `explode <name> { step move=[<ref>, ...] along=<direction> \| radial=<line> distance=<length> ... }`: an exploded view (§ Exploded views) |
| assembly features | `sketch`, `hole`, `extrude ... op=subtract` with `affects=[...]`, and patterns of them (§ Assembly-level features) |
| `tag` | `tag <name> = <reference>`: a local name for an instance path |
| `fit` | `fit <name> hole=<instance>.pmi.<size> shaft=<instance>.pmi.<size>`: the clearance between a hole's and a shaft's size (draft, spec/pmi.md § Fits) |

### Instances

- Instance names share the assembly's name scope with its parameters, tags and other declared names
  (`E2101`), and may not be keywords (`E1104`).
- `config=<name>` builds the referenced file in that configuration; a name the file does not declare
  is `E6006`. Without `config=`, the file's default configuration is built.
- The override block `{ p = expr; ... }` sets parameters of the referenced part or assembly for this
  instance only, after `config=` is applied. The expressions are evaluated in the assembly's scope (they
  may use its parameters); a name that is not a parameter of the referenced file is `E2401`, a value
  of the wrong type or dimension `E2402`, and a value outside the parameter's `range` is checked as in
  configurations (spec/parameters.md).
- Each distinct (file, configuration, overrides) triple is built once and shared by all instances that
  use it; it is its own BOM line.

The conformance cases `corpus/asm_*` cover files, instances, references and placement.

### References

`<instance>[.<instance> ...].<connector | published | datum>` and, for frames, the derived primitives.
After the instance path, the next segment names a connector (including the implicit `origin`), a
published entity or a datum of that instance's part; a segment after that is one of the suffixes
below. So `rod.origin` is the rod's part frame and `rod.origin.origin` its origin point.

| Suffix | Denotes |
| --- | --- |
| *(none)* | the frame |
| `.origin` | its origin point |
| `.x`, `.y`, `.z` | the axis line through the origin along that direction |
| `.xy`, `.yz`, `.xz` | the plane through the origin with normal z, x, y respectively |

A path through a sub-assembly names the nested instance: `left_cyl.rod.thread_end`. This works for
rigid and for `flexible` sub-assemblies alike. In a rigid sub-assembly the nested instance's pose is
fixed relative to the sub-assembly, so the reference is a fixed frame of the sub-assembly as a whole,
and a mate on it moves the whole sub-assembly; `flexible` only decides whether the nested joints keep
their freedom (§ Sub-assemblies). A pattern copy is `<pattern>.i<k>` and its instance names follow:
`bolts.i3.head`. Unknown segments are `E6001` with the nearest names (did-you-mean), as in parts.
All references are evaluated in the assembly frame: a nested frame is carried through the placements
of every instance on its path (§ Placement).

### Placement before solving

An instance's placement is the rigid transform from its file's frame (the part frame, or the
sub-assembly's frame) to the frame of the assembly that contains it:

- `rotate=[(axis, angle), ...]` is a list of rotations applied **in the order written, each about an
  axis through the origin of the containing assembly's fixed frame**, by the right-hand rule (a positive
  angle turns counterclockwise looking against the axis). An axis is a direction: `+X`, `-Z`, or
  `(x, y, z)` (need not be unit length; a zero vector is `E6011`). `rotate=[(+Z, 90 deg), (+X, 30 deg)]`
  is R = Rx(30 deg) · Rz(90 deg).
- `at=(x, y, z)` then translates by that vector. Without `rotate=` the rotation is the identity;
  without `at=` the translation is zero.
- So a point p of the instance's file is at `R p + at` in the containing assembly. A nested instance
  is placed by composing: the assembly frame of `arm.link`'s point p is `T_arm (T_link p)`.

`at=` and `rotate=` are **starting values** (soft), like coordinates in a sketch: an instance with no
mate stays exactly there; a mated instance starts there. A grounded instance stays exactly there
(hard). `@hint(x, y, z, qw, qx, qy, qz)` (millimetres and a unit quaternion) is a solved pose written
by a tool. It follows the override block. When `at=` is absent it is the start of a mated instance,
in place of `rotate=` too; when `at=` is given it is not used, and an instance that no mate refers to
ignores it. The quaternion is normalized when read; a hint that is not three lengths and a non-zero
quaternion is `E5001`, even where it is not used. A tool writes the quaternion with `qw >= 0`, so the same pose always gives the
same text. A mated instance ends where the mates put it (§ Solving).

## Mates

A mate relates geometric primitives of two (or more) instances. The table gives the default primitive
when a bare frame is passed, the degrees of freedom removed and the orientation choice.

| Kind | Arguments (default primitive for a frame) | Removes | Orientation and options |
| --- | --- | --- | --- |
| `fastened(a, b)` | frame, frame | 6 | the frames coincide (same x, y, z), or with `opposed` meet z against z; `rotate=<angle>` about z and `offset=(x, y, z)` in `b`'s frame |
| `coincident(a, b)` | point/point 3, point/line 2, point/plane 1, line/line 4, line/plane 2, plane/plane 3 (frame: `.xy`) | as listed | planes: `opposed` (default, normals opposite: faces touching) or `aligned`; lines: `aligned` (default) or `opposed` |
| `concentric(a, b)` | line/line (frame: `.z`) | 4 | `aligned` (default) or `opposed` |
| `parallel(a, b)` | line or plane pairs (frame: `.z`) | 2 | `aligned` (default) or `opposed` |
| `perpendicular(a, b)` | line or plane pairs (frame: `.z`) | 1 | none |
| `distance(a, b) = d` | point, line or plane pairs (frame: `.xy`) | 1 to 3 (§ Classic mates) | signed where a plane is involved; lines and planes are kept parallel; line and plane pairs also take `opposed`/`aligned` |
| `angle(a, b) = t` | line or plane pairs (frame: `.z`), optional `about=<line>` | 1 | signed, right-handed about `about`; without it unsigned |
| `tangent(a, b)` | published face, and a published face or a plane | 1 to 3 (§ Surface mates) | `outside` (default) or `inside` for two curved surfaces |
| `revolute(a, b)` | frame, frame | 5 | frames' z axes coincide, origins coincide; coordinate: angle of `a.x` about `b.z` from `b.x` |
| `slider(a, b)` | frame, frame | 5 | z axes coincide, x axes parallel; coordinate: signed distance of `a.origin` from `b.origin` along `b.z` |
| `cylindrical(a, b)` | frame, frame | 4 | z axes coincide; coordinates: distance along and angle about `b.z` |
| `planar(a, b)` | frame, frame | 3 | xy planes coincide (opposed by default); coordinates: x, y, angle |
| `ball(a, b)` | frame, frame | 3 | origins coincide; coordinates: a rotation (reported as three angles, z-y-x) |
| `universal(a, b)` | frame, frame | 4 | origins coincide and the cross pins stay perpendicular (`a.y` perpendicular to `b.x`); coordinates: angle about `b.x`, angle about `a.y` |
| `pin_slot(a, b)` | frame (pin), frame (slot, x along the slot) | 4 | origins on `b`'s x axis, z axes aligned; coordinates: distance along `b.x`, angle |
| `path(a, b)` | point primitive (a frame: `.origin`), published edge chain | 2 | a joint with coordinate `s`, the arc length from the chain's start; `drive=`, `min=`, `max=`; flag `tangent` also aligns `a.x` with the chain |
| `cam(a, b)` | published face (a roller or ball follower), published faces (an extruded cam profile) | 1 | the follower's centre on the profile's offset; `outside` (default) or `inside` |
| `gear(j1, j2) = ratio` | two joints with an `angle` coordinate | 1 | `angle(j1) = ratio * angle(j2)`; flag `opposed` negates (§ Couplings) |
| `rack_pinion(jr, js)` | a joint with an angle (pinion) and one with a distance (rack), `radius=<length>` | 1 | `distance(js) = radius * angle(jr)`, the angle in radians; flag `opposed` negates |
| `screw(j)` | one `cylindrical` mate, `lead=<length per turn>` | 1 | `distance = lead * angle / 360 deg` |
| `couple(c1, c2)` | two joint coordinates, `ratio=<number or quantity>`, `offset=` | 1 | `c1 = ratio * c2 + offset` (linear-to-rotary uses a length per angle ratio) |

Arguments common to all mates: `= <value>` for kinds that take one; `suppress if <expr>`. Joints also
take `drive=` (a coordinate set from a value; it then removes that degree of freedom too) and `min=`
and `max=` (limits), per coordinate where a joint has several (§ Joints).

The kinds `revolute` ... `pin_slot` are **joints**: they leave named coordinates that a `drive=`,
`couple` or `gear` can use, that a pose can set, and that the viewer animates. Their coordinate is
reported in the manifest.

A mate whose primitives have the wrong kind is `E6101` (for example `concentric` on two planes); the
message lists the primitives each argument offers.

### Classic mates

Status: **normative** (format 0.2, #33). This section makes the rows `fastened` ... `angle` of the
table above precise; where the two differ, this section holds.

```
mate pin_seat fastened(pin.pin_axis, clevis.pin) rotate=90 deg
mate eye_on   concentric(eye.bearing, pin.pin_axis)
mate eye_mid  coincident(eye.bearing.xy, pin.pin_axis.xy) aligned
mate eye_tilt angle(eye.rod, clevis.rod) = 150 deg about=clevis.pin
mate gap      distance(top.bottom, base.top) = 2 mm
mate shafts   distance(gear_b.axis.z, gear_a.axis.z) = 60 mm
```

**Primitives.** An argument is a connector frame of an instance or one of its derived primitives
(§ References): a *point* (`.origin`), a *line* (`.x`, `.y`, `.z`: a point and a unit direction) or a
*plane* (`.xy`, `.yz`, `.xz`: a point and a unit normal). A bare frame stands for the kind's default
primitive below. Published entities and datums are not arguments of these kinds (`E6101`; the surface
mates take published geometry, § Surface mates; a datum is mated through a connector on it). The *direction* of a
line is its direction, of a plane its normal. In the equations, `a` and `b` are the two arguments in
the order written, `p` a primitive's point, `d` its direction, and `F` a frame (origin `o`, axes
`x`, `y`, `z`), all in the assembly frame.

| Kind | Default | Pairs and equations | Removes | Orientation |
| --- | --- | --- | --- | --- |
| `fastened(a, b)` | (frames only) | frame/frame: `F_a' = F_b · Trans(offset) · Rz(rotate)`: `a`'s origin is at `offset` in `b`'s frame, `a`'s axes are `b`'s turned by `rotate` about `b.z`; `F_a'` is `a`'s frame, or with `opposed` that frame turned a half turn about its x (its y and z reversed) | 6 | `aligned` (default: the frames coincide) or `opposed` (z against z: two face frames meeting face to face) |
| `coincident(a, b)` | `.xy` | point/point `p_a = p_b`; point/line, line/point: the point lies on the line; point/plane, plane/point: on the plane; line/line: collinear; line/plane, plane/line: the line lies in the plane; plane/plane: the same plane | 3, 2, 1, 4, 2, 3 | line/line `aligned` (default) or `opposed`; plane/plane `opposed` (default: faces touching) or `aligned`; the others none |
| `concentric(a, b)` | `.z` | line/line: collinear | 4 | `aligned` (default) or `opposed` |
| `parallel(a, b)` | `.z` | line/line, plane/plane: `d_a = ±d_b`; line/plane, plane/line: the line's direction is perpendicular to the normal | 2, 2, 1 | line/line and plane/plane: `aligned` (default, `+`) or `opposed` (`−`); line/plane none |
| `perpendicular(a, b)` | `.z` | line/line, plane/plane: `d_a · d_b = 0`; line/plane, plane/line: the line's direction is parallel to the normal (either sign) | 1, 1, 2 | none |
| `distance(a, b) = s` | `.xy` | point/point `\|p_a − p_b\| = s`; point/line, line/point: the point's distance from the line is `s`; point/plane, plane/point: the point's signed distance from the plane, positive on the side its normal points to, is `s`; line/line: the lines are parallel (`d_a = ±d_b`) and `s` apart; line/plane, plane/line: the line is parallel to the plane and its signed distance from it is `s`; plane/plane: the planes are parallel and `(p_a − p_b) · d_b = s` | 1, 1, 1, 3, 2, 3 | line/line `aligned` (default) or `opposed`, as for `coincident`; plane/plane `opposed` (default) or `aligned`, as for `coincident`; the others none |
| `angle(a, b) = t` | `.z` | line/line, plane/plane. With `about=<line>` (a frame: its `.z`): `t` is the angle from `b`'s direction to `a`'s, both projected onto the plane normal to `about`, right-handed about `about`'s direction. Without `about=`: `t` is the angle between the two directions, `0 deg < t < 180 deg` | 1 | none (with `about=` the sign of `t` chooses; without it the start chooses among the directions at that angle) |

- **Order.** For the mixed pairs either order is accepted. `distance` and the orientation flags are
  measured on `b` where the table says so; swapping the arguments of a `distance` between planes
  changes the sign of `s` only if the planes are aligned.
- **Signs.** `fastened`: `offset=(x, y, z)` (lengths) is in `b`'s frame and `rotate=<angle>` turns
  right-handed about `b.z`; both default to zero. `distance` between planes: with the default
  `opposed`, two plates stacked with a gap of 2 mm (`a` the upper plate's bottom face, normal down; `b`
  the lower plate's top face, normal up) are `= 2 mm`; `= -2 mm` puts `a` 2 mm *into* `b`. `angle`:
  looking against `about`'s direction (it points at the viewer), a positive `t` turns `b`'s direction
  counterclockwise onto `a`'s. `t` and `t + 360 deg` are the same mate. Without `about=` the angle has
  no sign and leaves a cone of directions; give `about=` where a hinge axis exists, so that the text
  fixes the side.
- **Zero distances.** `distance ... = 0 mm` between two points, a point and a line, or two lines is the
  same mate as `coincident` on that pair (so it removes 3, 2 or 4 degrees of freedom, not 1, 1 or 3).
  An `angle` without `about=` of 0 or 180 deg is `E5001` (use `parallel`, `aligned` or `opposed`).
- **Values.** `distance` and `angle` take `= <value>` (a length, an angle; an expression in the
  assembly's parameters); it is required for them and not allowed on the other kinds (`E5001`). A value
  of the wrong dimension is `E2202`. `distance` between two points, a point and a line, or two lines
  needs `s >= 0` (`E5001`).
- **Arguments.** `aligned` and `opposed` are flags, allowed only where the table lists an orientation
  choice, and not both (`E5001`). `about=` belongs to `angle` and must be a line (a frame: its `.z`;
  anything else is `E6101`). `rotate=` and `offset=` belong to `fastened`. `drive=`, `min=` and
  `max=` and their per-coordinate forms belong to joints (§ Joints). Any other argument, or one on the wrong kind, is `E5001`; an unknown
  kind is `E5001` with the nearest kind names.
- **Bodies.** A mate whose two arguments lie on the same rigid body (§ Solving) is `E5001`. A mate on
  a suppressed instance is suppressed with it (`I6202` lists such mates); `suppress if <expr>` on a
  mate suppresses it alone.
- **Names.** Mate names share the assembly's name scope (`E2101`) and may not be keywords (`E1104`).
- **Wrong kinds.** A pair the table does not list for the kind is `E6101`; the message names, for
  each argument, the primitive it resolved to and the primitives its frame offers.

### Joints

Status: **normative** (format 0.2, #34, #35). This section makes the rows `revolute` ... `pin_slot` of
the table above precise; where the two differ, this section holds.

```
mate hinge  revolute(eye.bearing, clevis.pin) min=-30 deg max=60 deg
mate rod_in slider(rod.axis, barrel.bore_axis) drive=extension min=0 mm max=stroke
mate piston cylindrical(piston.axis, barrel.bore_axis) drive_distance=extension
mate table  planar(block.bottom, base.top) drive_x=40 mm drive_y=10 mm drive_angle=0 deg
mate socket ball(arm.socket, frame.ball)
mate cross  universal(shaft_b.yoke, shaft_a.yoke)
mate guide  pin_slot(pin.axis, plate.slot) max_distance=80 mm
```

**Frames.** Both arguments of a joint are frames: connector frames of instances, or the implicit
`origin` (§ References). A derived primitive (`.z`, `.xy`, `.origin`) is `E6101`. In the table, `F_a`
and `F_b` are the two frames in the assembly frame (origin `o`, axes `x`, `y`, `z`), and
`p = o_a − o_b`. With the flag `opposed`, every equation and every coordinate uses `a`'s frame turned
a half turn about its own x axis (its y and z reversed) in place of `a`'s frame; `aligned` uses the
frame as it is. A joint **places** `a` relative to `b` by its coordinates: `F_a = F_b · J(coordinates)`
(with `opposed`, `F_a · Rx(180 deg) = F_b · J`), where `J` is the motion in the last column, `Rx`, `Ry`,
`Rz` are right-handed turns about `b`'s axes and `T(u, v, w)` a translation in `b`'s frame.

| Kind | Holds | Removes | Coordinates | `J` | Orientation |
| --- | --- | --- | --- | --- | --- |
| `revolute(a, b)` | `o_a = o_b`, `z_a = z_b` | 5 | `angle = atan2(x_a · y_b, x_a · x_b)` | `Rz(angle)` | `aligned` (default) or `opposed` |
| `slider(a, b)` | `o_a` on `b`'s z axis, `z_a = z_b`, `x_a = x_b` | 5 | `distance = p · z_b` | `T(0, 0, distance)` | `aligned` (default) or `opposed` |
| `cylindrical(a, b)` | `o_a` on `b`'s z axis, `z_a = z_b` | 4 | `distance = p · z_b`, `angle` as for `revolute` | `T(0, 0, distance) · Rz(angle)` | `aligned` (default) or `opposed` |
| `planar(a, b)` | `p · z_b = 0`, `z_a = z_b` | 3 | `x = p · x_b`, `y = p · y_b`, `angle` as for `revolute` | `T(x, y, 0) · Rz(angle)` | `opposed` (default: faces touching) or `aligned` |
| `ball(a, b)` | `o_a = o_b` | 3 | `rz`, `ry`, `rx` with `Rz(rz) · Ry(ry) · Rx(rx)` the rotation of `a` relative to `b`: `ry = asin(−x_a · z_b)`, `rz = atan2(x_a · y_b, x_a · x_b)`, `rx = atan2(y_a · z_b, z_a · z_b)` | `Rz(rz) · Ry(ry) · Rx(rx)` | none |
| `universal(a, b)` | `o_a = o_b`, `y_a · x_b = 0` | 4 | `angle1 = atan2(y_a · z_b, y_a · y_b)` (about `b.x`), `angle2 = atan2(z_a · x_b, x_a · x_b)` (about `a.y`) | `Rx(angle1) · Ry(angle2)` | none |
| `pin_slot(a, b)` | `o_a` on `b`'s x axis, `z_a = z_b` | 4 | `distance = p · x_b`, `angle` as for `revolute` | `T(distance, 0, 0) · Rz(angle)` | `aligned` (default) or `opposed` |

- **Coordinates.** A joint's coordinates are named `<mate>.<coordinate>` (`hinge.angle`,
  `table.x`). A distance is a length; every other coordinate is an angle. A rotation coordinate
  turns right-handed about its axis, so a positive `revolute` angle turns `a.x` from `b.x` towards
  `b.y`. `ball`: `ry` is in `[−90 deg, 90 deg]`; where `|x_a · z_b| = 1` (within 1e-12) `rz` and `rx`
  are not separate and `rx` is reported as 0. `universal`: the cross pins are `b`'s x axis and `a`'s y
  axis, kept perpendicular.
- **Angle range.** An angle coordinate is reported in a window 360 deg wide: without limits
  `(−180 deg, 180 deg]`; with both limits `[m − 180 deg, m + 180 deg)`, where `m` is the midpoint of
  `min` and `max`; with one limit `L`, `[L − 180 deg, L + 180 deg)`. A driving value or a limit is
  taken modulo 360 deg into that window before it is compared or used, so `drive=270 deg` without
  limits is the same as `drive=-90 deg`.
- **Driving.** `drive=<value>` makes a coordinate equal to the value; the joint then removes one
  more degree of freedom. On a joint with one coordinate (`revolute`, `slider`) `drive=` drives it;
  on any joint `drive_<coordinate>=` drives the named one (`drive_distance=`, `drive_x=`,
  `drive_rz=`). Several coordinates of one joint may be driven. The value is an expression in the
  assembly's parameters: a length for a distance, `x` and `y`, an angle otherwise (`E2202`).
- **Limits.** `min=` and `max=` (one coordinate) or `min_<coordinate>=` and `max_<coordinate>=` bound
  a coordinate: the solution keeps `min <= coordinate <= max` (§ Solving). The values are as for
  `drive`. `ball` takes no limits.
- **Argument errors.** `E5001` for: `drive=`, `min=` or `max=` on a joint with several coordinates;
  a coordinate name the joint does not have (the message lists its coordinates); the same coordinate
  driven or limited twice (`drive=` and `drive_angle=` on a `revolute`); `min` greater than `max`;
  angle limits more than 360 deg apart on a coordinate that is not unwrapped (§ Couplings);
  a limit on `ball`; `drive`, `min` or `max` on a mate that is not a joint. A driving value outside
  the coordinate's limits is `E6302`, naming the value and the limits.
- **Poses.** A configuration is a **pose** when every parameter it overrides is used only in `drive`
  arguments (`drive=`, `drive_<coordinate>=`) of the assembly and in the override blocks of its
  `flexible` instances (whose joints the value may drive, § Sub-assemblies), at least once in a
  `drive` argument or such a block, and it suppresses nothing, chooses no instance configuration
  (§ Configurations and suppression) and changes no metadata. Tools may offer the poses of an
  assembly as presets. A pose is solved as any configuration (§ Solving).
- **Sweeps.** A *sweep* of a driving parameter `p` from `v0` to `v1` in `n` steps (`n >= 1`) solves the
  assembly at `p = v0 + k · (v1 − v0) / n` for `k = 0, 1, ..., n`, in that order: step 0 starts where
  the assembly starts (§ Solving), and each later step starts from the solution of the step before,
  so a mechanism stays on the branch it starts on. Every step is a solution as defined in § Solving;
  a step whose driving value is outside the limits is `E6302` for that step. Clearance checks (§ Checks,
  #51) and the conformance cases use this definition.

### Couplings

Status: **normative** (format 0.2, #36). This section makes the rows `gear`, `rack_pinion`, `screw`
and `couple` of the table above precise; where the two differ, this section holds.

```
mate g1 gear(pinion_rev, wheel_rev) = 3 opposed
mate rp rack_pinion(pinion_rev, rack_slide) radius=20 mm
mate ls screw(nut_cyl) lead=5 mm
mate c1 couple(boom_rev.angle, bucket_rev.angle) ratio=-0.5 offset=10 deg
```

A **coupling** relates coordinates of joints (§ Joints) by one linear equation, so it removes one
degree of freedom. It refers to joints, not to instances, and has no coordinates of its own.

**Arguments.** An argument of a coupling names a joint by its mate name (`pinion_rev`), or one
coordinate of a joint as `<mate>.<coordinate>` (`boom_rev.angle`); a joint of a `flexible`
sub-assembly is named by its path (`cyl.stroke_j`, § Sub-assemblies). Mates may be referred to before
they are declared. A name that is no mate of the assembly is `E6001`; a mate that is not a joint (a
classic mate, another coupling), a joint without the coordinate the kind needs, or a coordinate the
joint does not have is `E6101`, and the message lists what the argument offers.

| Kind | Arguments | Equation | Values and flags |
| --- | --- | --- | --- |
| `gear(j1, j2) = r` | two joints with an `angle` coordinate (`revolute`, `cylindrical`, `planar`, `pin_slot`) | `angle(j1) = r · angle(j2)` | `r` a dimensionless number, not 0; `aligned` (default) or `opposed`, which uses `−r` |
| `rack_pinion(jr, js) radius=ρ` | a joint with an `angle` (the pinion) and a joint with a `distance` (`slider`, `cylindrical`, `pin_slot`; the rack) | `distance(js) = ρ · angle(jr)`, the angle in radians | `ρ` a positive length; `aligned` (default) or `opposed`, which uses `−ρ` |
| `screw(j) lead=λ` | one `cylindrical` joint | `distance(j) = λ · angle(j) / 360 deg` | `λ` a length, not 0; negative for a left-hand thread |
| `couple(c1, c2) ratio=k offset=c` | two joint coordinates; a joint with one coordinate may be named bare | `c1 = k · c2 + c` | `k` not 0, of the dimension of `c1` over that of `c2` (a number for like coordinates, `mm/deg` or `deg/mm` for mixed); `c` of the dimension of `c1`, default 0; no flags |

- **Argument errors.** `E5001` for: a missing value, `radius=`, `lead=` or `ratio=`; a value or
  argument the kind does not take (`drive`, `min` and `max` belong to joints); a ratio or lead of 0; a
  radius that is not positive; both arguments the same coordinate. A value of the wrong dimension is
  `E2202`. A joint named bare in `couple` that has several coordinates is `E6101` (the message lists
  them).
- **Unwrapped coordinates.** An angle coordinate that a coupling uses is **unwrapped**: its value
  counts whole turns (two turns is `720 deg`, not `0 deg`), so gears and screws work through any number
  of turns. The poses fix an unwrapped coordinate only up to whole turns; the turns are fixed by:
  1. its drive, which is not taken modulo 360 deg (`drive=720 deg` is two turns);
  2. the couplings, which hold for the unwrapped values exactly, so a drive fixes the turns of every
     coordinate coupled to it, through any chain of couplings;
  3. where no coordinate of a coupled set is driven, the start: each coordinate starts at its value
     at the start poses, in its window (§ Joints, Angle range), and the solution counts turns
     continuously from there (§ Solving, 3). A sweep step starts from the unwrapped values of the
     step before.
  Its limits are not taken modulo 360 deg either and may be more than 360 deg apart, and it is
  reported unwrapped. Nothing else about a joint changes: a coordinate that no coupling uses keeps its
  window.
- **Consistency.** Couplings and drives that cannot all hold (a loop of gears whose ratios do not
  multiply to 1 with a driven member, two drives of coupled coordinates that disagree) are `E6102`
  with a minimal set (§ Solving); a coupling that the mates before it already imply is `W6103`.
- **Suppression.** A coupling whose joint is suppressed is suppressed with it (`I6202`).

### Surface mates

Status: **normative** (format 0.2, #37). This section makes the rows `tangent`, `path` and `cam` of
the table above precise; where the two differ, this section holds.

```
mate ball_on  tangent(ball.surface, table.top)
mate ball_in  tangent(ball.surface, block.bore) inside
mate pin_run  path(pin.centre, plate.slot_path) drive=travel tangent
mate follow   cam(follower.roller, cam.lobe)
```

These mates take **published geometry** (spec/features.md § Published geometry): an argument
`<instance>.<published name>` names the faces or the edge chain that the instance's part publishes,
placed with the instance. In the equations below, published entities are the analytic surfaces and
curves of that section in the assembly frame: a plane by a point `p` and its outward unit normal `n`, a
cylinder by its axis (a point `c` and a unit direction `d`) and radius `r`, a sphere by its centre `c`
and radius `r`. The equations use the whole surface (an unbounded plane or cylinder), not the bounded
face: a contact point outside the face is not an error. A published name whose entities are of a type
a kind does not take (`cone`, `torus`, a free-form surface; an `ellipse` or free-form curve in a
chain), or a set of faces where a kind takes one, is `E6101`, and the message lists the types the
argument has.

**Tangent.** `tangent(a, b)` keeps two surfaces touching. `a` is a published face; `b` is a published
face or a plane (a frame: its `.xy`). A plane's side is its outward normal (a frame plane's: its
normal): the other surface lies on the side the normal points to.

| `a` / `b` | Equations | Removes |
| --- | --- | --- |
| sphere / plane, plane / sphere | `(c − p) · n = r` | 1 |
| cylinder / plane, plane / cylinder | `d · n = 0`, `(c − p) · n = r` | 2 |
| sphere / sphere | `\|c_a − c_b\| = r_a + r_b` (`outside`) or `\|r_a − r_b\|` (`inside`) | 1 |
| sphere / cylinder, cylinder / sphere | the distance from the sphere's centre to the cylinder's axis is `r_a + r_b` (`outside`) or `\|r_a − r_b\|` (`inside`) | 1 |
| cylinder / cylinder | the axes are parallel (`d_a = ±d_b`) and their distance is `r_a + r_b` (`outside`) or `\|r_a − r_b\|` (`inside`) | 3 |

- **Branch.** `outside` (default) and `inside` choose between the two contacts of two curved surfaces:
  outside each other, or one inside the other (a ball in a bore, a shaft in a ring). Plane and plane
  is `coincident` (§ Classic mates), not `tangent` (`E6101`). A flag on a pair with a plane is
  `E5001`.

**Path.** `path(a, b)` keeps a point on a curve. `a` is a point (a frame: its `.origin`); `b` is a
published edge chain of lines and circular arcs. The chain runs from its **start**: for a chain of
several edges, the end of the first edge (in the order written in `publish`) that it does not share
with the second; for one line, the end that comes first ordering by x, then y, then z in the part frame
(within 1e-9 mm); for one arc or circle, it runs right-handed about its axis (spec/features.md, sign
rule), from the end that starts that turn (a full circle: from its point in the direction of the part
frame's x axis projected onto its plane, or of the y axis where x is parallel to the axis). A chain
whose last edge ends where its first starts is **closed**.

- **Coordinate.** `path` is a joint with one coordinate, `s`, a length (`pin_run.s`): the arc length
  along the chain from its start to the point. It takes `drive=`, `min=` and `max=` as a joint with one
  coordinate does (§ Joints), and couplings may use it (§ Couplings). On an open chain, `s` is limited
  to `[0, L]`, `L` the chain's length, besides any `min` and `max`; on a closed chain it is taken into
  the window `[0, L)` as an angle is into its window, and a drive is taken modulo `L`.
- **Equations.** The point is on the chain: 2 equations (the point's offset from the curve, normal to
  it), so `path` removes 2, or 3 when `s` is driven. Beyond the ends of an open chain the first and last
  edges continue as their line or circle, and the limits of `s` keep the point on the chain.
- **`tangent`.** With the flag `tangent`, `a` is a frame and its x axis also points along the chain at
  the point, in the direction of increasing `s` (2 more equations: `path` removes 4).

**Cam.** `cam(a, b)` keeps a follower on a cam profile. `a`, the follower, is one published face, a
cylinder (a roller) or a sphere (a ball). `b`, the cam, is a set of published faces that are all
parallel to one direction `w`: planes whose normals are normal to `w` and cylinders whose axes are
along `w` (an extrusion of a profile of lines and arcs); their section by a plane normal to `w` must
form one closed loop, the **profile** (`E6101` otherwise; the message names the face that does not
fit).

- **Equation.** Let `q` be the follower's **centre** (a sphere's centre, a roller's axis point halfway
  along its span) projected along `w` onto the plane of the profile. Then `q` lies on the offset of the
  profile by the follower's radius: its distance from the profile is `r`, with `q` outside the loop
  (`outside`, default) or inside it (`inside`: a follower in a groove or inside a ring cam). `cam`
  removes 1; it does not keep a roller's axis along `w` (the follower's joints do that).
- **Accuracy.** The profile is exact for lines and arcs, so `cam` holds within the tolerances of
  § Solving like any other mate.
- **Branch.** `outside` and `inside` choose the side of the profile; where a follower can touch the
  profile at several places (a follower on a line through the cam), the joints' limits choose, not the
  start alone (the conformance cases do so).

**Argument errors.** `E5001` for: `drive`, `min` or `max` on `tangent` or `cam`; `inside` or
`outside` on `path`; `tangent` on `path` when `a` is not a frame. A reference to a published name on a
classic mate or a joint stays `E6101`.

### Solving

Status: **normative** (format 0.2, #33; joints, their drives and limits #34, #35; couplings #36; surface mates #37; flexible sub-assemblies #38). What a solution is (how a solver finds it is up to the implementation):

1. **Bodies.** Every top-level instance is a rigid body. A rigid sub-assembly is one body: it is solved
   on its own first, in its own frame, and then moves as a whole (§ Sub-assemblies); a reference into
   it is a fixed frame of that body. The instances of a `flexible` sub-assembly are bodies of the
   parent (§ Sub-assemblies). A grounded instance is fixed where it is placed. An instance that
   no mate refers to stays exactly where `at=` and `rotate=` place it.
2. **Equations.** Each mate is a set of scalar equations on the poses of its two bodies (above), and
   each driven joint coordinate one more (§ Joints), and each coupling one (§ Couplings). The
   assembly is solved when every equation holds within 1e-6 mm for positions and 1e-9 rad for
   directions and angles. Mates that share bodies, other than grounded ones, form a **cluster**;
   clusters are independent of each other.
3. **Nearest solution.** Of all solutions, the solver returns the one nearest to the starting pose
   (`at=` and `rotate=`, or `@hint` when `at=` is absent): the least change of each body, measured by
   how far its frame origin moves and how far it turns. How a tool weighs turning against moving is its
   choice; the conformance cases are built so that one solution moves *and* turns each body the least,
   so that every such weighting agrees. The orientation flags choose between mirror solutions; the
   start chooses only within them.
4. **Agreement.** Different solvers must agree within the T2 tolerances (spec/kernel.md): instance
   origins to 1e-5 mm and axis components to 1e-9; joint coordinates to 1e-5 mm and 1e-9 rad.
5. **Limits.** A solution also keeps every limited joint coordinate within its limits (§ Joints), and
   the nearest solution (3) is the nearest among those. A limit is **active** when its coordinate is
   at it within the tolerances of (2); a tool reports the active limits (`I6203`). Limits do not
   change the degrees of freedom. Equations that can be satisfied, but not within the limits, are
   `E6102`, and the set names the joints whose limits take part. Joint coordinates are part of the
   result, in the windows of § Joints, or unwrapped (§ Couplings).

#### Degrees of freedom and diagnostics

After solving, the null space of the mate equations' Jacobian (with respect to the six pose
variables of every body that a mate refers to and that is not grounded; an instance that no mate refers
to stays where it is placed, § Solving) gives the motions that remain; its dimension is the
assembly's degrees of freedom. An instance's degrees of freedom are the rank of the null space
projected onto its six variables (the motions it can still make, the other bodies moving along as they
must); its *rotations* are the rank of the projection onto its three angular variables, and its
*translations* the rest. So a pin in a bore (`concentric`) has 2: 1 translation, 1 rotation. Where a
remaining motion is a joint coordinate that is not driven, a tool should name the coordinate
(`rod: 1 (1 translation: rod_in.distance)`).

| Code | Severity | Meaning |
| --- | --- | --- |
| `I6201` | info | The assembly is under-constrained: the total degrees of freedom and, for every instance that a mate refers to and that has some left, its number, split into translations and rotations (`pin: 2 (1 translation, 1 rotation)`). A tool should name an axis when a remaining rotation or translation is along a primitive of a mate (`about clevis.pin.z`). This is normal and not a failure; a tool may offer a strict mode that makes it an error for release builds. |
| `W6103` | warning | A mate removes no degree of freedom that the mates before it (in source order) have not already removed, and is consistent with them. |
| `E6102` | error | Mates that cannot all be satisfied. The report is a *minimal* set: removing any one of the named mates makes the rest satisfiable. The last of them in source order is the primary location, the others are related locations. |
| `E6301` | error | The solver found no solution near the start, but no conflicting set; the message names the mates with the largest remaining residuals. Also for an `angle` whose directions are parallel to `about` at the solution, where the angle is undefined. |
| `I6202` | info | Mates suppressed with a suppressed instance. |
| `I6203` | info | Joint coordinates at a limit (`hinge.angle at max 60 deg`), per configuration. |
| `E6302` | error | A driving value is outside the joint's limits, after it is taken into the coordinate's window (§ Joints); for a sweep, the step. |

Configurations are solved separately, as sketches are; a problem that exists in the default
configuration is reported once.

## Sub-assemblies

Status: **normative** (format 0.2, #38).

```
instance cyl   = assembly("cylinder.pdlasm") flexible { extension = lift }
instance spare = assembly("cylinder.pdlasm") at=(0 mm, -200 mm, 0 mm) { extension = 40 mm }
mate cyl_base revolute(cyl.barrel.pin, base.cyl_pin)
```

An `assembly(...)` instance is a **sub-assembly**. Its file is solved with its configuration
(`config=`, or its default) and the parameter values of the override block, which may use the
parent's parameters (§ Instances), including parameters that drive its joints. Every instance of the
file is then placed by composing the sub-assembly's placement with its own (§ Placement before
solving).

**Rigid** (the default). The sub-assembly is solved alone, in its own frame, and its internal pose is
then fixed: it is one rigid body of the parent (§ Solving), placed by its `at=` and `rotate=` and moved
by the parent's mates as a whole. A reference into it (`spare.rod.eye`) is a fixed frame of that body.
Its joints are not joints of the parent: a coupling of the parent that names one (`spare.stroke_j`) is
`E6001`, and the message suggests `flexible`.

**Flexible** (the flag `flexible`). The sub-assembly's instances and mates join the parent's solve:

- **Bodies.** Every instance of the sub-assembly is a body of the parent (a rigid sub-assembly
  nested in it stays one body; a flexible one nested in it joins too, recursively).
- **Ground.** The sub-assembly's `ground` statements are released: its instances are positioned by
  its own mates and by the parent's. Only the parent's `ground` statements fix bodies.
- **Start.** Each nested instance starts where the sub-assembly solved alone (as if rigid) puts it,
  carried by the sub-assembly's placement; the parent's `@hint` and `at=` apply to the sub-assembly
  instance as a whole. The sub-assembly's own frame stays where its placement puts it (the results
  list it there); only its instances move.
- **Mates.** Its mates keep their drives, limits and couplings, with the parameter values the
  override block sets; the parent's mates may refer to its nested instances (`cyl.barrel.pin`).
- **Names.** Its mates, joints and bodies are named by path in the parent: the joint `stroke_j` of `cyl`
  is `cyl.stroke_j`, its coordinate `cyl.stroke_j.distance`. A coupling of the parent may name a joint
  of a flexible sub-assembly by that path. Diagnostics, degrees of freedom (`I6201`), active limits
  (`I6203`) and joint coordinates use these paths.
- **Errors.** `flexible` on a `part(...)` or `skeleton(...)` instance, or with a value, is `E5001`.

Diagnostics of a sub-assembly's own solve (a rigid one's, or a flexible one's solved alone for its
start) that are not errors (`I6201`, `I6202`, `I6203`, `W6103`) belong to its file and are not
repeated by the parent; a flexible sub-assembly's mates are diagnosed again, by path, in the parent's
solve; an error of its solve makes the
instance fail with the error's code, at the instance. Results list every leaf instance with its full
path (`cyl.rod`) and its transform in the top assembly's frame.

## Repetition and variation

Status: **normative** (format 0.2, #40). How a BOM lists a mirror copy is § BOM (#42).

```
pattern bolts of=[bolt, washer] follow=flange.seat                 # one copy per instance of the connector
pattern rails of=[rail] dir=+X count=4 spacing=250 mm skip=[3]
pattern spokes of=[spoke] axis=hub.bore count=6
mirror_instance right_arm of=left_arm plane=frame.mid.yz
mirror_instance right_bracket of=left_bracket plane=frame.mid.yz part=part("parts/bracket_rh.pdlprt")
```

Patterns and mirrors repeat **solved** instances. The assembly is solved first (§ Solving) without
them; then, in source order, each `pattern` and `mirror_instance` places its copies from the seed's
solved pose and the solved frames it names. Copies are not bodies of the solve: they add no degrees
of freedom, the mates of the seed are not copied, and a copy keeps the seed's solved relation to
everything it is placed from. A mate may not name a copy (`E5001`); tags may. In a `flexible`
sub-assembly (§ Sub-assemblies) the seeds are bodies of the solve that uses it, so its copies are
placed from where that solve puts them, after it.

**`pattern <name> of=[<instance>, ...]`** with exactly one of `follow=`, `dir=` and `axis=`, which
chooses how the copies are placed (`E5001` for none or several):

- **Following, `follow=<instance>.<connector>`**, names a connector that has several instances in its part
  (spec/features.md § Connectors: `<connector>.p<k>`, `.i<k>`, `.m<k>` and nested suffixes such as
  `.m2.i3.p1`). The instances are taken in **connector order**: their suffixes compared level by level,
  outermost first, by number. Copy `k` is placed so that the seed's relation to the first instance holds
  for the `k`-th: an instance of the seed set at pose `P` gets the pose `F_k · F_1⁻¹ · P` in copy `k`,
  where `F_j` is the `j`-th connector frame in the assembly frame after solving. This is what copying
  every mate between the seed set and the connector, with the argument re-bound to instance `k`, would
  give, without solving again. A connector with one frame is `E5001` (nothing to follow); an unknown
  one is `E6001`.
- **Linear, `dir=<direction> count=<n> spacing=<length>`**: copy `k` (`k = 1 ... n`) is the seed moved by
  `(k − 1) · spacing` along `dir`. `dir` is a direction in the assembly frame (`+X`, `(1, 1, 0)`) or a
  connector axis (`rail_bed.track.x`; a bare connector is its z axis), taken after solving.
- **Circular, `axis=<axis> count=<n> [angle=<angle>]`**: copy `k` is the seed turned about `axis` by
  `(k − 1) · step` (right-hand rule): `step = angle / n` for the default `angle=360 deg`, otherwise
  `angle / (n − 1)`, so that the last copy is at `angle`, as for part patterns (spec/features.md
  § Patterns). `axis` is a connector axis (`hub.bore` is its z axis through its origin; `hub.bore.x` its
  x axis), taken after solving.
- **`skip=[k, ...]`** leaves copies out, numbered as above (`follow` copies by connector order). Copy 1
  is the seed and cannot be skipped; an index outside `1 ... count` is `E5001`.
- **Seed set.** `of=` lists one or more instances of this file, each once: parts or sub-assemblies, not
  paths into them (`E5001`), not copies (`E5001`); an unknown name is `E6001`. An instance is the seed
  of at most one pattern or mirror (`E5001`).
- **Names.** Copy `k` of an instance `bolt` is `<pattern>.i<k>.bolt`, and a path through a copied
  sub-assembly continues as for the instance: `clamps.i3.clamp.jaw`. `<pattern>.i1.<instance>` is
  another name for the seed itself; results list the seed under its own name only. A copy builds the
  same file, configuration and overrides as its seed.
- **Errors.** `count` must be a whole number of at least 1 and `spacing` a length, `angle` an angle
  (`E2202`); a missing argument, or one the chosen kind does not take (`count=` with `follow=`,
  `spacing=` with `axis=`), is `E5001`; a zero `dir` is `E6011`. A connector primitive of the wrong
  kind (a plane for `axis=`, a line for `plane=`) is `E6101`, as for mates.

**`mirror_instance <name> of=<instance> plane=<plane>`** reflects one instance of this file (a part or
a sub-assembly; `E5001` for a path or a copy, `E6001` for an unknown name) in a plane, taken after
solving: a connector's plane (`frame.mid.yz`; a bare connector is its xy plane).

- **Mirror copy** (no `part=`): the same file in the same configuration, at the pose `M · P`, where
  `M` is the reflection in the plane and `P` the seed's pose: a reflected (left-handed) transform.
  Results list it under `<name>` (and its nested instances under `<name>.<path>`) with that transform
  and `mirrored: true`. Its connectors, for tags, are the seed's reflected frames made right-handed by
  reversing x. How a BOM lists it (the same part, mirrored, with `meta mirrored_number` or `W6503`) is
  § BOM (#42).
- **Opposite-hand part** (`part=part("<path>")`, an ordinary right-handed part, built in its default
  configuration): the seed must be a part (`E5001`), and every connector of the seed's part must
  exist by name in it (`E6013` lists the missing ones). Its pose `Q` is fixed by the seed's first
  connector `c` in declaration order (the implicit `origin` when the part declares none): `Q` puts
  its connector `c` on the seed's frame of `c` reflected in the plane with x reversed. Every other
  connector of the seed's part, carried the same way, should land on the opposite-hand part's
  connector of that name; where one is farther than 1e-6 mm or 1e-9 rad from it, `W6015` names the
  worst one and its distance.

A pattern or mirror that is suppressed (`suppress if`, or a configuration's `suppress`) places no
copies; a suppressed seed instance takes its copies with it. A configuration may suppress one copy of
a pattern by name (`suppress bolts.i4`), which suppresses every instance of that copy; suppressing
`<pattern>.i1` is `E5001` (suppress the seed, or use `skip=`).

### Configurations and suppression

Status: **normative** (format 0.2, #39, and #40 for pattern copies).

```
config default long {
  stroke = 1200 mm
  rod.config = long
  suppress guard, bolts.i4, guard_mate
}
instance guard = part("parts/guard.pdlprt") suppress if not with_guard
```

Configurations work as in parts (spec/parameters.md): at most one is `default` (`E2404`), `W2405`
without one, every configuration is checked, and `suppress if` conditions are evaluated under each
configuration and must be boolean (`E2601`). In an assembly they also take:

- **`<instance>.config = <name>`** builds that instance's file in the configuration `<name>`, in place of
  its `config=`. `<instance>` is an instance of this file (`E6001` with the nearest names otherwise; a
  path into a sub-assembly is `E5001`: choose the nested configuration in a configuration of the
  sub-assembly's file, and that one with `<instance>.config`). A name the file does not declare is
  `E6006` with the nearest names; a value that is not a name is `E5001`.
- **`suppress <name>, ...`** suppresses instances, pattern copies (`bolts.i4`) and mates of this
  file. `suppress if <expr>` on an `instance` or a `mate` suppresses it where the condition holds.

A suppressed instance is absent from the solve, the results, the BOM, mass properties and checks;
mates that refer to it are suppressed with it, and `I6202` lists them; suppressing a pattern's seed
suppresses the pattern. A suppressed mate is absent from the solve. A **pose** is a configuration that
only changes driving parameters (§ Joints); tools use poses to show or check the assembly in a given
state.

## Skeleton (top-down layout)

Status: **normative** (format 0.2, #41).

A **skeleton** holds the layout that several parts share: driving parameters, datums, layout sketches
and the frames where parts go. Parts read it with `uses` and build their geometry from it, so that
changing the layout changes every part that reads it. In an assembly, the skeleton is an instance
that other instances mate to.

```
pardl 0.2

part boom_layout "Boom layout" {
  param boom_len = 5600 mm
  param pivot_h  = 900 mm
  point boom_tip at=(boom_len, 0 mm, pivot_h)
  plane tip_plane from=plane.YZ offset=boom_len
  sketch side on plane.XZ { ... }                  # layout lines
  connector foot_pin origin=(0 mm, 0 mm, 0 mm) z=+Y
  connector tip origin=boom_tip z=+X
  config long { boom_len = 6200 mm }
}
```

```
pardl 0.2

part boom_web "Boom web plate" {
  uses layout = skeleton("../skeletons/boom_layout.pdlprt")
  param pin_span = layout.boom_len - 2 * 80 mm
  sketch outline on layout.tip_plane { ... }
  extrude web from layout.side.web distance=12 mm symmetric
  connector tip csys=layout.tip
  config long { layout.config = long }
}
```

**The skeleton file.** A skeleton is an ordinary part file; nothing in it marks it as a skeleton, and
the same file may also be used with `part("...")`. It usually holds parameters, datums, sketches and
connectors, and may hold solids. A part with no solid feature is valid, as a skeleton and as any part:
it has no body (no volume, no mass, no geometry to show). `E5006` applies as it does to every part,
only where a statement needs a body: a detail feature, a hole, a `publish`, a connector or reference
that names a face or edge, or a first solid feature that does not add. By convention skeletons lie in
`skeletons/`; nothing requires it.

**`uses`.** `uses <alias> = skeleton("<path>") [config=<name>]` in a part makes the skeleton readable
under the alias:

- **What it reads.** The skeleton is evaluated on its own, as a part, in the configuration that `config=`
  names (the skeleton's default configuration without it). The part sees, read-only and only through the
  alias:
  - its parameters, as values: `layout.boom_len` (`E2104` where a value is not allowed, as for any
    parameter);
  - its datums, `plane`, `axis`, `point` and `csys`, where a datum of the part is accepted
    (`layout.tip_plane`);
  - its sketches and their entities, as profiles and paths and wherever a sketch point is accepted
    (`from layout.side.web`, `path=layout.side.boom_line`, `origin=layout.side.web.start`);
  - its connectors, as coordinate systems: wherever a `csys` is accepted, and in `connector ... csys=`
    (`csys=layout.tip`), where the rule that a connector does not refer to another connector does not
    apply. A skeleton's suppressed connector (`I6014`) is not there.

  Nothing else of the skeleton is visible: its features, faces and edges, published entities, tags and
  imports. A name after the alias that is none of these is `E2102`, with the nearest names that are.
  The skeleton's built-in names (`layout.plane.XY`, `layout.origin`) are not visible either: they are
  the part's own.
- **One frame.** Everything is read in the skeleton's own frame, taken to be the part's frame: a skeleton
  point at `(100 mm, 0 mm, 0 mm)` is at `(100 mm, 0 mm, 0 mm)` in the part. A part that builds its geometry
  from the skeleton's datums and sketches therefore fits the layout when the assembly places the part's
  `origin` on the skeleton's `origin`; a part that only reads values may be placed anywhere.
- **Names.** The alias shares the part's name scope (`E2101` for a clash) and, like every name, may be used
  only after its declaration (`E2103`). A part may have several `uses`, of different skeletons or of the
  same one under different configurations.
- **Configurations.** A configuration of the part may choose the skeleton's configuration:
  `config long { layout.config = long }`. It replaces `config=` of that `uses` in that configuration. The
  skeleton's parameters cannot be overridden from the part: `layout.boom_len = 6 m` in a configuration is
  `E2401`, because the layout belongs to the skeleton; add a configuration to the skeleton instead.
  A configuration name that the skeleton does not declare, in `config=` or in `<alias>.config`, is `E6006`.
- **Files.** The path resolves as in § Files and bundles; a file that is missing, outside the bundle or not
  a part is `E6002`. A skeleton may itself use skeletons. A part that uses itself, directly or through
  skeletons, is `E6004`, and the message lists the cycle. Errors in the skeleton are reported against the
  skeleton's file, and a part whose skeleton has errors does not build.
- **No other references between parts.** A part may refer to another file's geometry only through `uses`;
  in-context references between parts (a part reading a face of the part next to it in an assembly) are
  not part of the format. Assemblies have no `uses`.
- **Hash and lock.** The source hash of a part (spec/bundle.md) includes, for each `uses`, the source
  hash of the skeleton under the configuration the part reads, so a cached result of the part is stale
  when the skeleton changes. The skeleton is reachable from the bundle's entry through the part and is
  listed in `bundle.lock` like any file (§ Version lock); the part's own lock entry does not include
  the skeleton's hash.

**Skeleton instances.** In an assembly, `instance <name> = skeleton("<path>")` places a skeleton:

- It takes `config=`, `rev=`, `at=`, `rotate=` and `suppress if`. An override block, `flexible` or `bom=` on
  a skeleton instance is `E5001`: like a part's `uses`, the assembly reads the layout and does not change it.
- It is a body of the solve like any part instance, normally grounded, and mates may refer to its
  connectors and datums (`fastened(rail.seat, layout.rail_seat)`). Patterns and mirrors may not copy it
  (`E5001`).
- It adds no geometry: an assembly's shape, its mass properties, its BOM and its interference checks
  leave skeleton instances out, even when the skeleton has solids. Results list it, with its placement,
  like any instance.
- **Consistency (`W6016`).** When a part instance's file uses a skeleton (directly) that the same
  assembly also places as an instance, the configuration the part reads should be the configuration of
  one of those skeleton instances, in every configuration of the assembly. Otherwise the part is built for
  another layout than the one it is mated to: the assembly is still solved and built, and `W6016` names the
  part instance, the skeleton and both configurations.

## Assembly-level features

Status: **normative** (format 0.2, #48). Decisions: ADR 0030.

```
sketch relief_s on frame.mid.xy {
  rect r corner=(0 mm, -10 mm) w=40 mm h=20 mm
}
hole dowel on=top.upper at=[(-30 mm, 0 mm), (30 mm, 0 mm)] d=8 mm depth=15 mm affects=[top, base]
extrude relief from relief_s.r op=subtract affects=[top, base] through_all
linear_pattern dowels of=dowel dir=+Y count=2 spacing=20 mm
```

An assembly may machine the instances it places: drill holes or cut pockets through several of them
at once, where they stand after solving (match drilling). The part files are not changed.

### Statements

| Statement | In an assembly |
| --- | --- |
| `sketch s on <plane> { ... }` | as in a part (spec/sketch.md); the plane is an assembly plane (below) |
| `hole h` | as in a part (spec/features.md § Detail features), with `on=<assembly plane>` (`from=<sketch>` takes the positions from an assembly sketch's points) and the required `affects=` |
| `extrude e` | as in a part, with `op=subtract` and the required `affects=`; the profile is an assembly sketch (or an inline `rect`/`circle` on an assembly plane); end conditions `distance`, `symmetric`, `distance2`, `through_all` |
| `linear_pattern p`, `circular_pattern p` | of an assembly `hole`, `extrude` or pattern of them, as in a part; `dir=` and `axis=` take a direction of the assembly's frame (`+Y`, `(1, 1, 0)`) or a connector axis (`frame.mid.x`, a bare connector for its z axis) |

Every other part statement in an assembly (`revolve`, `fillet`, `mirror`, ...), and an `extrude`
without `op=subtract`, is `E5003`. A pattern takes no `affects=`: its copies cut what the feature it
repeats cuts.

- **Assembly planes.** A connector plane (spec/assembly.md § References): `frame.mid` or
  `frame.mid.xy` is the plane with the connector's frame (origin, x, y, normal z); `frame.mid.yz` has
  the axes (y, z) and normal x; `frame.mid.xz` the axes (z, x) and normal y. Or a published planar
  face of an instance (`top.upper_face`), whose frame is the hole frame of spec/features.md § Detail
  features taken in the assembly's frame: origin where the plane is closest to the assembly's origin,
  z the outward normal, x along `Z cross n` (the assembly's X for a horizontal face), y `n cross x`.
  Or one of the assembly's own planes `plane.XY`, `plane.YZ`, `plane.XZ`, with the frames they have in
  a part. Anything else, such as a datum plane inside a part or a cylindrical published face, is
  `E5002`.
- **Where the tool is.** Planes, axes and directions are taken in the solved pose of this assembly
  (in each of its configurations). A hole drills along `-z` of its plane (`flip` reverses it); on a
  connector plane it starts exactly at the plane, on a published face 0.5 mm above it, as in a part.
  A hole without `depth=` and `through_all` reach past every instance in `affects=` (twice the
  diagonal of their common bounding box); `depth` is measured from the plane.
- **`affects=[...]`** lists what is cut: instances of this assembly, by name or path (`frame.plate`
  into a sub-assembly), pattern and mirror copies, or a sub-assembly or pattern as a whole (all their
  part instances). It is required, and every entry must exist (`E6001`; a suppressed one is skipped).
  Instances added by fastener stacks are not cut.
- **The cut.** Each affected part instance is regenerated as its own solid minus the tool (every
  `hole` position and every pattern copy), with the tool taken into the part's frame by the inverse of
  the instance's placement. Features apply in source order, after the level is solved and its patterns,
  mirrors and fastener stacks are placed. A feature whose tool does not meet an instance it affects
  reports `W6017` and leaves it unchanged. New faces are named by spec/naming.md with the assembly
  feature as the creator (`dowel.p1.wall`).
- **What does not change.** Placements, mates and connectors are those of the uncut parts: the solve
  comes first, and a connector of a cut instance (also one made `from=` a hole the cut removed)
  keeps its frame. A sub-assembly's features cut its own instances; the file that uses it sees the
  cut solids and may cut them further.
- **Configurations.** `suppress if` and a configuration's `suppress` remove a feature or a pattern;
  values are evaluated in the assembly's parameters.
- **Results.** The assembly's shape, mass properties, exports and interference checks use the cut
  solids. In the BOM (§ BOM) an instance cut by assembly features is **machined**: it is a line of its
  own that keeps the file, part number and other fields, its mass is that of the cut solid, and the
  field `machined` lists the features that cut it.

## Fastener stacks

Status: **normative** (format 0.2, #47). This section makes the row `fastener` of § Statements
normative. Decisions: ADR 0029. The library parts a stack uses follow spec/library.md § Standard
parts.

```
fastener cover_bolts at=cover.bolt_seat through=[cover, frame] bolt="lib:std/iso4762.pdlprt"
                     size="M8" washer="lib:std/iso7089.pdlprt" nut="lib:std/iso4032.pdlprt" engage=1.5
fastener lid_screws  at=lid.screw_seat through=[lid] into=housing bolt="lib:std/iso4017.pdlprt"
                     size="M6" washer="lib:std/iso7089.pdlprt" engage_depth=1.2
fastener clamp       at=jaw.bolt_seat far=jaw.nut_face bolt="lib:std/iso4762.pdlprt" size="M10"
                     nut="lib:std/iso7040.pdlprt" length=60 mm
```

A stack places a bolt (or screw), its washers and its nut at every connector instance that `at=` reaches,
and picks the bolt's length from the grip.

### Arguments

| Argument | Value | |
| --- | --- | --- |
| `at=` | a connector of an instance (`plate.seat`), or a patterned one, which gives one stack per connector instance (spec/features.md § Connectors: `seat.i1`, `seat.m2.i3.p1`, ...) | required |
| `bolt=` | a string, the path of the bolt or screw part (as in `part(...)`) | required |
| `size=` | a string, matched with the parts' `size` parameter | required |
| `washer=` | a string, the path of a washer part | optional |
| `nut=` | a string, the path of a nut part: the stack is **through-bolted** | one of `nut=` and `into=` |
| `into=` | an instance: the stack is **tapped** into it | one of `nut=` and `into=` |
| `through=` | a list of instances: the parts the bolt passes through (for a tapped stack, not the `into` instance) | one of `through=` and `far=` |
| `far=` | a connector: the far side given by hand, without geometry | one of `through=` and `far=` |
| `length=` | `auto` (the default) or a length: a fixed length, which must be one of the bolt's configurations | optional |
| `engage=` | a number, the thread protrusion past the nut in pitches (default 1.5) | through-bolted only |
| `engage_depth=` | a number, the thread engagement in the `into` instance in nominal diameters (default 1.0) | tapped only |
| `depth=` | a length: the usable depth of the tapped hole, from the far side | tapped only, optional |

A missing required argument, both or neither of a pair, an argument of the other kind of stack and a
value of the wrong type are `E5001`. An unknown instance or connector is `E6001`; a path is resolved
as in § Files and bundles (`E6002`).

### Picking the parts

For each of `bolt=`, `washer=` and `nut=`, the configurations of the part whose `size` parameter equals
`size=` are candidates. A washer or nut must have exactly one; a bolt must have at least one, and the
lengths of its candidates (their `length` parameter) are the **standard lengths**. A part that lacks
one of the parameters spec/library.md § Standard parts requires of it (`size`, `d`, `pitch` and `length`
for the bolt; `size` and `h` for a washer; `size` and `m` for a nut), or that has no candidate, or a
washer or nut with several, is `E6404`; the message lists the sizes the part offers. The values are
read in each configuration, in canonical units: `d` and `pitch` (the bolt's), `h` (the
washer's thickness, 0 without `washer=`) and `m` (the nut's height).

### The axis and the grip

Each stack works in the frame of its connector instance, the **seat**, after solving: a hole
connector's z points out of the material (spec/features.md § Connectors), so the bolt goes in along
-z. A point on the axis is given by its depth `t` along -z from the seat's origin.

**With `far=`** the near side is `n = 0` and the far side `f` is the depth of the `far` connector's
origin (its projection on the axis). The geometry is not needed.

**With `through=`** the near and far sides are measured on the regenerated solids. Four **probe lines**
run parallel to the axis at the distance `0.75 d` from it, in the directions +x, +y, -x, -y of the
seat's frame. Each line is intersected with the solid of every `through` instance; each intersection
is a set of segments of depth `[t0, t1]`. Then `n` is the smallest `t0` and `f` the largest `t1` over
all of them. (The probes pass through the material around a clearance hole, which is narrower than
`1.5 d`, and they meet a counterbore's floor, which is wider, so a head sunk in a counterbore seats
on its floor.) A `through` instance that no probe meets is `E6405`.

The **grip** is `g = f - n`, the thickness the stack clamps. Intersections are computed to the
modelling tolerance; a tool computes them with an exact line–solid intersection, not by sampling.

### The length

Through-bolted, the bolt's tip lies at depth `n - h + L` for a length `L`, the nut's outer face at
`f + h + m`, so the **protrusion** is

    p(L) = L - g - 2 h - m

and a length fits if `p(L) >= engage * pitch`. Tapped, there is one washer and the **engagement** is

    e(L) = L - g - h

and a length fits if `e(L) >= engage_depth * d` and, if the hole's depth is limited, `e(L) <= depth`.
The usable depth is `depth=` if given; else, with `through=`, it is measured: the axis line itself
(not a probe) is intersected with the `into` instance's solid, and the depth is `t0 - f` of the first
segment with `t0 > f` (plus the modelling tolerance); a tapped hole through the part, which the axis
never meets beyond `f`, does not limit it. With `far=` and no `depth=` it does not limit the length.

`length=auto` picks the shortest standard length that fits; a fixed `length=` must be a standard length
(`E6404` otherwise) and fit. If none fits, `E6401` gives the grip, the required range and the
nearest standard lengths below and above it.

### The instances

A stack at the seat `k`-th in connector order (1 for a single connector) adds the instances
`<fastener>.i<k>.bolt`, `.washer1`, `.washer2` (through-bolted with a washer) and `.nut`
(through-bolted), each in the configuration picked for it. In the seat's frame, as rigid placements
of their files' frames:

| Instance | Origin | Axes |
| --- | --- | --- |
| `washer1` | `(0, 0, -n)` | the seat's |
| `bolt` | `(0, 0, -n + h)` | the seat's |
| `washer2` | `(0, 0, -f)` | the seat's turned a half turn about its x axis |
| `nut` | `(0, 0, -f - h)` | the seat's turned a half turn about its x axis |

They are placed after solving, rigidly with the instance that owns the seat, and add no degrees of
freedom. Mates and patterns cannot refer to them (`E6001`); tags, exploded views, checks and the BOM
can. The BOM counts them as instances of their files (purchased, by their `meta`). `suppress if` on
the statement removes the whole stack.

Tools report, for each stack, the parts and configurations picked, `n`, `f`, the grip, the length and
the protrusion or engagement (and the usable depth, when limited).

## Routed parts

Status: **normative** (format 0.2, #49). Decisions: ADR 0031.

```
route p_hose from=pump.port_a to=cyl.port_b via=[frame.clip1, (150 mm, 30 mm, 110 mm)] d=12 mm
             wall=1.5 mm bend=20 mm material="EN 853 2SN" density=1.2 g/cm^3 number="H-12" kind=purchased
```

A route is a tube, hose, rod or cable that the assembly generates: a part that has no file, swept
along a path between two connectors.

### Arguments

| Argument | Value | |
| --- | --- | --- |
| `from=`, `to=` | a connector of an instance (`pump.port_a`), by path as in § References | required |
| `via=` | a list of connectors (their origins) and points (`(x, y, z)` in lengths, in the assembly's frame) the path passes through, in order | optional |
| `d=` | a length, the outer diameter | required |
| `wall=` | a length, the wall of a tube; without it the section is solid (a rod or cable) | optional |
| `bend=` | a length, the radius of every bend of the centreline | required |
| `lead=` | a length, the straight run along the end connectors' z axes | optional, `2 · bend` |
| `material=`, `number=`, `description=` | strings, for the BOM | optional |
| `density=` | a density (`1.2 g/cm^3`), for the mass | optional |
| `kind=` | `made` or `purchased` | optional, `made` |

A missing required argument, an unknown one and a value of the wrong type are `E5001`, and so are
`d=` not positive and `wall=` not between zero and half of `d`. An unknown instance or connector is
`E6001`.

### The path

The connectors and points are taken where the solve puts them (in each configuration). The path
starts at `from`'s origin `Q0` and leaves along its z axis: `Q1 = Q0 + lead · z_from`. It passes the
`via` points in order, then `Qn-1 = Q_to + lead · z_to` and ends at `to`'s origin `Qn`, entering
along `-z_to`. So the route leaves and enters each connector along the connector's z axis, which
points out of the port.

The **corners** are the points `Q1 ... Qn-1`. At a corner the path turns by the angle `θ` between
the incoming leg and the outgoing one. A corner with `θ = 0` (collinear legs) is no bend. Otherwise
the corner is rounded by a circular arc of radius `bend`, tangent to both legs, in their plane. The
arc starts and ends at distance `t = bend · tan(θ/2)` from the corner. The **centreline** is the
legs shortened by those distances, joined by the arcs, and its length is
`L = Σ |legs| − Σ (2 t − bend · θ)`.

A route cannot keep its bend radius, `E6402`, and the message names the corner or leg, when:
two consecutive points coincide; a corner turns back (`θ = 180°`); the two arcs at the ends of a
leg need more than its length (`t_i + t_i+1 > |leg|`, with `t = 0` at `Q0` and `Qn`); or `bend` is
not more than `d / 2`.

### The solid and the results

- The route's solid is its section swept along the centreline, normal to it: a disc of diameter `d`,
  less a concentric disc of `d − 2 wall` for a tube. Its volume is the section's area times `L`.
  Sections other than these wait for 3D curves (#14), which fix how a section turns along a path.
- The route is a part instance of the assembly where it is written, named by the statement (with the
  path of a sub-assembly before it, as instances are), with that assembly's file, no configuration,
  and the assembly's frame as its placement. It is placed after the solve, with patterns, mirrors
  and fastener stacks, and is not a body of any solve: a mate, pattern, mirror or assembly feature
  that names it is `E6001`. It has no connectors.
- In the BOM a route is a line of its own: `kind=`, the assembly's file, `config` `null`, no
  overrides, not mirrored, not machined, `number=`, `revision` `null`, `description=`, `material=`,
  the mass `density · volume` (`null` without `density=`), no vendor, and the new field `length_mm`,
  the centreline length `L` (the cut length).

## Welds

Status: **normative** (format 0.2, #50). Decisions: ADR 0032.

```
weld w1 between=[gusset, base] type=fillet size=6 mm side=both bead
weld w2 between=[tube, plate] type=fillet throat=4 mm all_around bead
weld w3 between=[lug, top] type=fillet size=8 mm length=60 mm pitch=150 mm field
```

A weld records a weld callout (after ISO 2553 and AWS A2.4) between two instances, along the edges
where they meet; with the flag `bead` it also adds a simplified bead solid to the assembly. It is
placed after the solve, after patterns, mirrors, fastener stacks, assembly features and routes, and is
no body of any solve.

| argument | value | default |
|---|---|---|
| `between=` | a list of two different part instances of the assembly (paths, copies included) | required |
| `type=` | `fillet`, `butt`, `plug` or `spot` | required |
| `size=` | a length: the leg of a fillet weld, the depth of a butt weld, the diameter of a plug or spot weld | required, except a fillet weld with `throat=` |
| `throat=` | a length: the throat of a fillet weld (`size = throat · √2`); not with `size=` | none |
| `length=` | `all`, or a length: the welded length on each common edge | `all` |
| `pitch=` | a length, not less than `length=`: an intermittent weld, with `length=` a length | none |
| `side=` | `arrow`, `other` or `both`: the side of the joint the callout's symbol stands for | `arrow` |
| `density=` | the bead's density | the density of the first instance's material |
| flags | `all_around` (the callout's circle), `field` (welded on site), `bead` | off |

`throat=` on any other type, `pitch=` without a length in `length=` or less than it, `bead` on a type
other than `fillet` or with `length=` other than `all`, a missing `size=`, and `between=` naming one
instance twice are `E5001`; an unknown instance is `E6001`. `side=`, `all_around` and `field` are
recorded for drawings and do not change the geometry.

### The common edges

The **common edges** of two instances `A` and `B` (their solids where the solve put them) are the
edges of the boundary of `A ∪ B` along which a face that lies on the boundary of `A` meets a face that
lies on the boundary of `B` at a **corner**: at each point of the edge, with `n_A`, `n_B` the outward
normals of the two faces and `d_A`, `d_B` the unit directions in each face perpendicular to the edge
and pointing into the face, `n_A ≠ n_B` (the faces are not tangent: two coplanar faces of a flush
joint have no corner) and `(d_A + d_B) · (n_A + n_B) > 0` (the corner is concave, an empty wedge of
angle `φ = angle(d_A, d_B)` below 180° that a fillet can fill). Where two solids touch on a face, these
are the edges of the contact area at which both solids continue; where a solid ends flush with the
other, that edge is not common. A weld whose instances have no common edge is `E6406`.

The **path length** `P` is the sum of the lengths of the common edges. The **welded length** is:

- `length=all`: `P`;
- `length=l` without `pitch=`: `l` on each common edge at least `l` long, `n · l` for `n` such edges;
- `length=l pitch=p`: on each common edge of length `E ≥ l`, `floor((E − l) / p) + 1` segments of
  length `l` (with `1e-9` mm of tolerance in the floor), and none on a shorter edge.

### The bead

With `bead`, every common edge gets a bead: the triangle with its corner on the edge and its two legs
of length `s` (`size=`, or `throat · √2`) along `d_A` and `d_B`, swept along the edge in the plane normal
to it. On a straight edge of length `E` it is a prism of volume `½ s² sin φ · E`; on a circular edge
(arc angle `α`), a ring of volume `½ s² sin φ · α · ρ`, where `ρ` is the distance of the triangle's
centroid from the arc's axis (Pappus). Beads of the edges of one weld are united; tools may build them
on any edge, and conformance cases use straight and circular edges with corners `φ` constant along
each edge.

A weld with a bead is a part instance of the assembly like a route (§ Routed parts): its path is the
weld's name (with the path of the sub-assembly it is in), its file the assembly, `config` `null`, the
assembly's frame as its placement, and its solid the united beads. Its BOM kind is `exclude`: it is
no member of the BOM, but its mass (density times volume) counts in the mass of the assembly and of a
weldment that holds both its instances. It is not checked for interference with the instances it
joins.

### Weldments

`weldment=<name>` on `instance` statements (an identifier; per assembly file) makes the instances
that carry the same name one welded item. In the BOM (§ BOM) the members of a level with the same
`weldment=` are replaced, where the first of them stands, by one **weldment member**: its line has
kind `made`, the assembly's file, `config` `null`, no overrides, not mirrored, `machined` the union of
its members' (in order of first appearance), `number`, `revision` and `material` `null`, the weldment's
name as `description`, the mass of its members (as their lines give it, a member without one counting
zero) plus the beads of the welds between two of them, and `length_mm` `null`. It is a line of its own,
and its **children** are the lines its members form (the **cut list**); in a flat BOM it is dissolved
into them, like any line with children. `weldment=` on an instance that has `bom=exclude` or
`bom=phantom` is `E5001`.

### The weld table

Every weld, sub-assemblies' included, in build order, is a row of the assembly's **weld table**
(part of its result, like the fastener stacks): `name` (with the sub-assembly's path), `type`,
`size_mm` (`s`), `throat_mm` (`s / √2` for a fillet weld, else `null`), `length_mm` (the welded
length), `path_mm` (`P`), `pitch_mm` (or `null`), `side`, `all_around`, `field`, `bead`, the bead's
`bead_volume_mm3` (or `null`) and `between` (the two instances' paths from the top assembly).

## BOM

Status: **normative** (format 0.2, #42).

```
assembly frame "Frame with posts and a motor" {
  meta number="FR-1" revision="A"
  bom numbering=first_appearance structure=indented columns=[item, number, description, quantity, mass]

  instance base = part("../parts/plate.pdlprt")
  instance motor = assembly("motor.pdlasm") at=(100 mm, 60 mm, 10 mm) item=7
  instance shim = part("../parts/label.pdlprt") bom=exclude
  ...
}
```

The format defines a BOM's **content**: its lines, their quantities, item numbers and fields, and a
canonical JSON form (below) in which tools and conformance cases compare BOMs exactly. How a BOM is
shown (a table, CSV, a drawing's parts list) is up to tools.

### Options

`bom` may appear once in an assembly (`E2303`). It takes:

| Argument | Values | Default |
| --- | --- | --- |
| `numbering=` | `first_appearance`, `sorted_by_number` | `first_appearance` |
| `structure=` | `indented`, `flat` | `indented` |
| `columns=` | a list of `item`, `quantity`, `number`, `revision`, `description`, `kind`, `material`, `mass`, `length`, `vendor`, `vendor_number`, `file`, `config` | `[item, number, description, quantity]` |

An unknown value is `E2501`; an unknown argument, a flag or a repeated argument is `E5001`.
`columns=` says which fields a table shows and in which order; it does not change the lines. The
options of the assembly a BOM is made for apply to the whole BOM; the `bom` statements of its
sub-assemblies apply only when the BOM is made for them.

### Instances

- `bom=made|purchased|phantom|exclude` on an instance overrides the BOM kind of its file (`meta
  kind` under the configuration it builds, `made` when unset). An unknown value is `E2501`.
- `item=<n>` pins the item number of the instance's line: a positive integer (`E2202` for another
  type, `E2301` for zero, a negative or a fractional number). An instance whose kind is `phantom`
  or that has `bom=exclude` has no line of its own, so `item=` on it is `E5001`; so is `item=` on a
  skeleton instance (§ Skeleton).

### Lines

A BOM is made for an assembly file in one of its configurations. Each assembly in it is a
**level**; the **members** of a level are, in the source order of the statements that make them:

- each instance of the assembly that is not suppressed (§ Configurations and suppression), is not a
  skeleton instance and does not have `bom=exclude`;
- the copies of each `pattern` (copy `i2`, `i3`, ... in order; within a copy, its seeds in `of=`
  order) and each `mirror_instance` (its seeds in `of=` order), except suppressed and skipped copies
  and copies of excluded seeds. The seeds themselves are members through their `instance`
  statements.

A member whose kind is `phantom` is replaced, where it stands, by the members of its own file's level
(none for a part), recursively: a phantom sub-assembly is dissolved into its parent. Members with
the same `weldment=` are replaced by their weldment (§ Welds).

Members with the same **key** form one **line**, ordered by their first member; the line's
**quantity** is the number of its members. The key is:

- the file (its path relative to the bundle root);
- the configuration the file is built in, by name (the file's default when the instance names
  none; none when the file declares no configuration);
- the values of the instance's override block, as evaluated (none without one);
- whether the member is **mirrored**: whether an odd number of mirror copies (not opposite-hand parts)
  lie on its path from the level, counting the dissolved phantoms between;
- for a **machined** member (one cut by assembly features, § Assembly-level features), or a
  sub-assembly with a machined member anywhere below it: the member itself. A cut depends on where
  the instance stands, so each machined instance, and each sub-assembly holding one, is a line of
  its own;
- the kind.

A line whose file is an assembly of kind `made` has the lines of that assembly's own level (built in
the line's configuration, with its overrides, mirrored when the line is) as its **children**; a part,
or an assembly of kind `purchased`, has none.

- **Indented** (`structure=indented`): the BOM is the lines of the top level, each with its
  children; quantities are per one of the parent line.
- **Flat** (`structure=flat`): only the lines without children (parts and purchased assemblies),
  from every level, joined by key. A flat line's quantity is the sum, over every path from the top
  level to it, of the product of the quantities along the path; flat lines are ordered by their
  first member in a depth-first walk of the members (descending into each `made` sub-assembly where
  its member stands).

Instances added by fastener stacks, routes and weldments, and their lines, are defined with those
statements (§ Fastener stacks, § Routed parts, § Welds). The line of a weldment part (spec/weldments.md,
draft) has its cut list's lines as children, and a flat BOM dissolves it into them
(spec/weldments.md § The cut list).

### Item numbers

Within each list of lines (each level of an indented BOM, the whole of a flat one), every line gets
an item number:

- A **pinned** line takes the number its members' `item=` gives. Two lines of the same list pinned
  to the same number, or one line whose members pin different numbers, are `E6501`. Copies made by
  `pattern` share their seed's line and so its pin; a mirror copy is on another line (mirrored) and
  takes no pin from its seed.
- The other lines take 1, 2, 3, ... in order, skipping the numbers that are pinned in the list. The
  order is the line order for `numbering=first_appearance`; for `numbering=sorted_by_number` the
  lines are sorted by their `number` field, compared by Unicode code points, lines without one
  after those with one, ties in line order.
- A flat BOM takes only the pins of the top level's lines; pins inside sub-assemblies number their
  level of an indented BOM only.
- The lines of a list are given in ascending item number.

### Fields

Each line has these fields, from its file under the line's configuration and overrides:

| Field | Value |
| --- | --- |
| `item` | the item number |
| `quantity` | the quantity |
| `kind` | `made` or `purchased` (a weldment's line: `made`, § Welds) |
| `file` | the file's path relative to the bundle root |
| `config` | the configuration's name, or `null` |
| `overrides` | the override block's values, by parameter name in code point order: numbers in base units (mm, rad, kg) or strings; `{}` without one |
| `mirrored` | `true` for a mirrored line |
| `machined` | the assembly features that cut its member, in the order they apply, each named from the top assembly (`dowel`, or `frame.dowel` for the feature `dowel` of the sub-assembly `frame`); a pattern's name after the feature it repeats; for a sub-assembly line, those of its machined members in order of first appearance; `[]` for none |
| `number` | `meta number`; for a mirrored line `meta mirrored_number`, else `meta number` with `W6503`; `null` if unset |
| `revision` | `meta revision`, or `null` |
| `description` | the string after the part's or assembly's name, or `null` |
| `material` | a part's material name, or `null` (and for assemblies) |
| `mass_kg` | the mass of one: `meta mass` if set; for a part, its density times its volume (as cut, for a machined line), `null` without a material; for an assembly, the sum of the masses of its part instances that are not suppressed and not skeletons (excluded and phantom ones included, a part without a mass counting zero), each sub-assembly's `meta mass` taking the place of its contents |
| `length_mm` | for a route (§ Routed parts), the centreline length in mm; for a weldment member's cut-list line (spec/weldments.md), its cut length; `null` on every other line |
| `vendor`, `vendor_number` | `meta vendor` and `meta vendor_number`, or `null` |
| `lines` | the children, in an indented BOM, for a `made` assembly, a weldment (§ Welds) and a weldment part (spec/weldments.md) only |

`W6503` is reported once per mirrored line without a mirrored number (spec/features.md § Part
metadata), when the BOM is made.

### Canonical JSON

```json
{
  "format": "0.2",
  "assembly": "assemblies/frame.pdlasm",
  "config": "full",
  "structure": "indented",
  "numbering": "first_appearance",
  "columns": ["item", "number", "description", "quantity", "mass"],
  "lines": [
    {"item": 1, "quantity": 1, "kind": "made", "file": "parts/plate.pdlprt", "config": null,
     "overrides": {}, "mirrored": false, "machined": [], "number": "BP-200", "revision": "B",
     "description": "Base plate", "material": "S235", "mass_kg": 1.57, "length_mm": null,
     "vendor": null, "vendor_number": null}
  ]
}
```

- `format` is the format version; `assembly` the top file; `config` its configuration (`null` when it
  declares none); `structure`, `numbering` and `columns` the options in effect.
- Keys appear in the order of this example and of the table above (`lines` last, where present);
  `item` and `quantity` are integers, other numbers the shortest decimal that reads back as the same
  binary64; strings as in RFC 8259 with only `"`, `\` and control characters escaped. Written out,
  the document is UTF-8 with two-space indentation, one key per line, and a final line feed.
- Two BOMs are the same when their documents are equal as JSON values, masses within a relative
  1e-9.

## Mass properties

Status: **normative** (format 0.2, #43).

The **mass properties** of an assembly, in one configuration and pose (a configuration's solution, or
a step of a sweep, § Joints), are its mass `M`, its centre of mass `C` and its inertia tensor `I`
about `C`, with axes parallel to the assembly's frame, and the principal moments and axes of `I`.
Units are kg, mm and kg·mm².

### Bodies

The **bodies** of a level are its part instances and the bodies of its sub-assemblies, including
pattern and mirror copies, excluded (`bom=exclude`) and phantom instances (mass is physical); not
suppressed instances or skeleton instances. Each body has a mass `m`, a centre `c` and an inertia
`I_c` about `c`, in its file's frame:

- **A part:** `m = ρ V`, `c` its centroid and `I_c = ρ J`, where `V`, the centroid and `J` (the
  unit-density inertia tensor about the centroid) are those of its result (spec/kernel.md § Mass
  properties) and `ρ` the material's density. With `meta mass` (spec/features.md § Part metadata),
  `m` is that mass, `I_c = (m / V) J`, and `c` is `meta com` if given, else the centroid.
- **A part without a mass:** neither `meta mass` nor a material with a density: `m = 0`, `I_c = 0`,
  and `W6601` is reported for the instance when the mass properties are made: once per such part
  instance (nested ones by path, depth first in source order), except inside a sub-assembly whose
  `meta mass` replaces its contents.
- **A sub-assembly:** its own mass properties `(M_s, C_s, I_s)` in its frame, by these rules in
  the configuration and with the overrides it is built in. With its `meta mass`, it is one body
  instead: `m` that mass, `c` its `meta com` if given, else `C_s`, and `I_c = (m / M_s) I_s` (`0`
  when `M_s = 0`).

### Combination

With `(R, t)` the placement of a body in the level's frame (its rotation, which is a reflection for a
mirror copy, and translation), the body contributes

```
c_w = R c + t          I_w = R I_c Rᵀ
```

and the level's mass properties are

```
M = Σ m        C = (Σ m c_w) / M        I = Σ ( I_w + m ((d · d) E − d dᵀ) ),   d = c_w − C
```

with `E` the identity. `I` is the tensor with the moments on its diagonal and the negated products
of inertia off it (`I_xy = −∫ x y dm`). When `M = 0`, `C` is the level's origin and `I = 0`. The
assembly's own `meta mass` and `meta com` replace its computed values in the same way as for a
sub-assembly; tools should report the computed values alongside.

### Principal moments and axes

The principal moments are the eigenvalues of `I` in ascending order, `I₁ ≤ I₂ ≤ I₃`; the
principal axes `a₁, a₂, a₃` are unit eigenvectors. `a₁` and `a₂` each have their component of
largest magnitude positive (the first such component, in x, y, z order, where two are equal within
1e-12); `a₃ = a₁ × a₂`, so that the axes are right-handed. Where two moments are equal (within a
relative 1e-9 of `I₃`), the axes in their plane are not determined; tools may give any that meet
these rules.

### Comparing

Two results are the same when the masses agree within a relative 1e-6, the centres within 1e-5 mm
(T2, spec/kernel.md), every component of the tensors and the principal moments within 1e-6 of the
largest principal moment, and each principal axis whose moment is separated from the others by more
than 1e-6 of the largest moment within 1e-6 (as unit vectors).

## Checks

Status: **normative** (format 0.2, #51). Decisions: ADR 0033.

```
check no_clash  interference among=all ignore=[[rod, gland], m8_stack]
check eye_clear clearance(eye, barrel) min=10 mm over=extension from=0 mm to=stroke steps=50
check hose_clear clearance(p_hose, boom) min=5 mm
```

A check states a geometric requirement of the assembly: that its solids do not overlap
(`interference`), or that two of its components stay a distance apart (`clearance`), in one pose or
along a sweep (§ Joints). Checks never change the assembly: its poses, BOM, mass properties and
exports are the same with them or without them. They are evaluated on the regenerated geometry when a
tool checks an assembly's geometry, in a configuration (the default configuration unless the tool is
asked for another), and only the checks of the assembly being checked are evaluated (a
sub-assembly's checks are evaluated when it is checked itself).

The name of a check is unique among the assembly's checks (`E2101`) and is in a namespace of its own.
After the kind come its arguments in the canonical order of spec/canonical-form.md; an unknown,
repeated or missing argument, or a flag, is `E5001`.

### Bodies

The **bodies** of an assembly in a configuration are its part instances that are not suppressed and
have a solid, at every depth, where the solve put them: copies of patterns and mirrors, the parts of
fastener stacks, routes and weld beads included; skeleton instances, which have no solid, are not
bodies. A **component reference** in a check names a set of bodies:

- an instance or a copy by its path (`left_cyl.rod`, `bolts.i3`): its body, or for a sub-assembly
  instance every body in it;
- a pattern or mirror by its name: the bodies of its seeds and of every copy;
- a fastener stack, a route or a weld by its name: the bodies it adds (a weld's bead).

An unknown name is `E6001`. A reference to an instance that is suppressed in the configuration names
no bodies.

### Interference

`check <name> interference [among=<set>] [ignore=[...]] [min_volume=<volume>]`

| argument | value | default |
|---|---|---|
| `among=` | `all`, or a list of component references | `all` |
| `ignore=` | a list whose items are component references and pairs `[<ref>, <ref>]` | none |
| `min_volume=` | a volume, not negative | `1000 mm² · t`: `1e-3 mm³` at the default tolerance |
| `over=`, `from=`, `to=`, `steps=` | a sweep (below) | none |

The **pairs** of the check are the unordered pairs of different bodies that both lie in `among=`
(every body, for `all`), without:

- a pair with a body that an item of `ignore=` names;
- a pair with one body in each side of a pair of `ignore=`;
- a weld's bead with either instance of `between=` of the weld (§ Welds).

The **overlap** of a pair is the volume of the intersection of the two solids (`boolean` intersect,
spec/kernel.md). A pair **interferes** when its overlap is more than `min_volume`. Parts placed to
touch by design (fastened, coincident or concentric faces) have no common volume: their overlap is zero
up to the tolerance, which `min_volume` absorbs (`t` is the modeling tolerance, spec/units.md; the
default is the sliver a contact of 1000 mm² misplaced by `t` would leave). The check fails when a pair
interferes, at any step.

### Clearance

`check <name> clearance(<a>, <b>) min=<length>`

`a` and `b` are component references whose sets of bodies have no body in common (`E5001`). The
**distance** of the check is the smallest Euclidean distance between a point of a body of `a` and a
point of a body of `b`: zero where they touch or overlap. The check fails when the distance is less
than `min` minus the modeling tolerance, at any step. `min=` is a length, not negative, and required;
a reference naming no body leaves nothing to measure: the distance is `null` and the check passes.

### Sweeps

`over=<parameter> from=<value> to=<value> steps=<n>` evaluates a check at every step of the sweep of
that parameter from `from` to `to` in `n` steps (§ Joints, Sweeps): at `n + 1` poses, each solved from
the one before. The parameter is one of the assembly's parameters that a pose may override: it is used
only in `drive` arguments and in override blocks of `flexible` instances (§ Joints, Poses), otherwise
`E5001`. `from=` and `to=` are expressions in the assembly's parameters, of the parameter's dimension
(`E2202`); `steps=` is a whole number, at least 1, default 10. `from=`, `to=` or `steps=` without
`over=`, or `over=` without `from=` and `to=`, is `E5001`; an unknown parameter is `E2102`. Without
`over=` a check is evaluated once, in the configuration's own pose (step `null`).

At each step the assembly is placed as in that pose: patterns, mirrors, fastener stacks, assembly
features, routes and welds are placed again from the step's solution, so a hose follows the joints
that move its ends. A step that cannot be solved, or whose driving value is outside its limits
(`E6302`), stops the sweep with that code.

### Results

Every check evaluated is a row of the assembly's **check table** in that configuration, in the order
of the statements: `name`, `kind` (`interference` or `clearance`), `ok`, and

- for `interference`: `pairs`, the interfering pairs, each with `between` (the two bodies' paths from
  the top assembly, in byte order), `volume_mm3` (its largest overlap over the steps) and `step` (the
  first step with that overlap, `null` without `over=`), sorted by `between`;
- for `clearance`: `min_mm` (the value of `min=`), `distance_mm` (the smallest distance over the steps,
  or `null`), `step` (the first step at which it occurs, within the modeling tolerance; `null` without
  `over=`) and `between` (the paths of a body of `a` and a body of `b` at that distance at that step,
  the first such pair in byte order; `null` when the distance is `null`).

Paths are compared in the byte order of their UTF-8 text, a list by its first path, then its second.

A failing check is `E6403`, one for each failing check, in the order of the table. Its message names
the check, the configuration, the pair, the step (and the parameter's value there) and the measured
volume or distance. `E6403` does not stop the assembly from building: a tool that checks geometry
reports it and still gives the whole check table.

## Exploded views

Status: **normative** (format 0.2, #45). This section makes the row `explode` of § Statements
normative.

```
explode service {
  step move=[cover, cover_bolts] along=+Z distance=120 mm
  step move=[rod, piston, eye] along=barrel.bore_axis.z distance=600 mm
  step move=[bolts] radial=hub.bore distance=40 mm
}
```

An **exploded view** is a named, ordered list of steps, each of which moves some instances by a
translation. Views are applied after solving and only to show the assembly: they never change the
solved transforms, the joint coordinates, the BOM, the mass properties or the checks. (`view` is
a reserved word, spec/reserved.md.)

- `explode <name> { step ...; ... }` declares a view. Its name is unique among the assembly's
  exploded views (`E2101`) and is in a namespace of its own. A view may have no steps (it shows the
  assembly unmoved).
- A step has the arguments `move=`, then `along=` or `radial=` (exactly one of them), then
  `distance=`, in that canonical order. A missing, unknown, repeated or conflicting argument is
  `E5001`.
- `move=[<ref>, ...]` names what the step moves: an instance (a sub-assembly instance moves with
  everything in it), a pattern or mirror copy by its path (`bolts.i3`, `bolts.i3.bolt`), a pattern by
  its name (all its members: the seeds and every copy), or an instance inside a sub-assembly by its
  path (`left_cyl.rod`). The **moved instances** of a step are the part instances and the skeleton
  instances these name, each once however often it is named; an unknown name is `E6001`. Suppressed
  instances are not moved.
- `along=<direction>` moves every moved instance by `distance` along a direction: `+X`, `-Y`, ...,
  `(x, y, z)` (as in `rotate=`; a zero vector is `E6011`) in the assembly frame, or a line: a frame
  (its `.z`) or a frame's `.x`, `.y` or `.z` (§ References). A point or a plane is `E6101`, as for
  a pattern's `axis=`.
- `radial=<line>` moves each moved instance away from a line (a frame, its `.z`, or a frame's
  `.x`, `.y` or `.z`) by `distance`, along the perpendicular from the line to the instance's
  **origin** (the origin of its file's frame, placed). Anything but a line is `E6101`. An instance
  whose origin is within 1e-9 mm of the line is `E6701`.
- `distance=` is a length expression (`E2202` otherwise); it must be positive (`E5001` otherwise).
- Directions and lines are evaluated in the **solved** pose of the configuration being shown, and
  never move with earlier steps: a step that moves along `barrel.bore.z` uses the barrel's solved
  axis even if an earlier step moved the barrel.
- Steps accumulate in order. A step's **displacement** of a moved instance is `distance · u`, with `u`
  the unit direction (for `radial=`, `u = (o − p − ((o − p)·d) d) / |…|`, where `o` is the instance's
  origin, `p` a point of the line and `d` its unit direction). An instance's **exploded placement** is
  its solved placement translated by the sum of its displacements over all steps; its rotation is
  unchanged. Displacements compare within 1e-9 mm.
- A view is evaluated in every configuration of the assembly (with that configuration's solution).
  An assembly's views apply only when it is the assembly shown: a sub-assembly's own views are not
  applied inside its parent.

## Diagnostics (E6xxx)

| Code | Meaning |
| --- | --- |
| E6001 | reference to an unknown instance, connector, published entity or datum (with nearest names) |
| E6002 | referenced file not found, or not a part / assembly as the call says |
| W6003 / E6003 | a reachable file differs from `bundle.lock` or is not listed in it (`E6003` in strict mode, also for a missing lock) (normative) |
| E6004 | reference cycle (an assembly, or a part through `uses`, that refers back to itself) |
| E6005 | the referenced part's `meta revision` does not match `rev=` (normative) |
| E6006 | `config=` (or `<alias>.config` of a `uses`) names a configuration the referenced file does not declare |
| E6011 | connector axes are parallel or degenerate (normative, spec/diagnostics.md) |
| E6012 | no grounded instance |
| E6013 | opposite-hand part lacks connectors of the seed |
| W6015 | an opposite-hand part's connector does not land on the seed's mirrored connector |
| W6016 | a part instance reads a skeleton in another configuration than the assembly places it in |
| I6014 | a connector or published entity is suppressed with the feature it refers to (normative) |
| E6101 | mate arguments have the wrong primitive kinds (normative) |
| E6102 | mates conflict (names a minimal conflicting set) (normative) |
| W6103 | redundant mate (normative) |
| I6201 | remaining degrees of freedom, per instance (normative) |
| I6202 | mates suppressed with a suppressed instance (normative) |
| E6301 | the solver found no solution near the start (normative) |
| I6203 | joint coordinates at a limit (normative) |
| E6302 | a driving value is outside the joint's limits (normative) |
| E6401 | no standard fastener length fits the grip (the message gives the grip, the required range and the nearest lengths) (normative) |
| E6402 | a route cannot keep its bend radius (normative) |
| E6403 | an interference or clearance check fails (normative) |
| E6404 | a fastener part lacks a required parameter or has no configuration of the size (one for a washer or nut), or a fixed `length=` is not a standard length (normative) |
| E6405 | a `through=` instance of a fastener stack is not met by its probe lines (normative) |
| E6406 | the instances of a weld have no common edge (normative) |
| E6501 | a BOM item number pinned twice in one list of lines, or one line pinned to two numbers |
| W6503 | a mirrored BOM line whose file has no `meta mirrored_number` |
| W6601 | a part instance without a mass (no `meta mass`, no material density): counted as zero |
| W6017 | an assembly feature's tool does not meet an instance it affects (normative) |
| E6701 | an exploded view's `radial=` step moves an instance whose origin lies on the line (normative) |

## Grammar (draft, to be merged into grammar.ebnf when implemented)

`meta`, `connector` and `publish` are already in [grammar.ebnf](grammar.ebnf), and so are `assembly_decl`
with `instance`, `ground`, `mate`, `param`, `tag`, `config`, `meta`, `pattern` and `mirror_instance`,
`skeleton(...)`, `bom`, `explode`, `fastener`, `route`, `weld`, `check`, the assembly features and the part
statement `uses` (normative). Every statement of this file is now in the grammar.

`assembly`, `instance`, `mate`, `skeleton` and `bom` leave the reserved list (spec/reserved.md) in format
0.2. The new contextual keywords are `meta`, `connector`, `publish`, `uses`, `ground`, `pattern`,
`mirror_instance`, `check`, `fastener`, `route`, `weld`, `explode`; they may not be used as declared names
in the scope where they are meaningful (ADR 0004).

## Conformance

Phase 2 is complete when the conformance corpus (`corpus/asm_*`) holds assemblies whose expected
transforms, joint coordinates, BOM lines and mass properties are computed independently, covering every
mate kind, sub-assemblies, patterns, mirroring, configurations, skeletons, fastener stacks, routes and
checks, and including a large reference model: an excavator boom with flexible hydraulic-cylinder
sub-assemblies (about 300 instances) with a clearance check through the full cylinder stroke.
