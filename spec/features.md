# Features

Status: **normative** (format 0.1; part metadata, connectors and published geometry format 0.2). Source requirements: 7.

Features are evaluated in declaration order. Regeneration **stops at the first feature that fails**,
with a diagnostic naming it; it never skips or substitutes. A feature suppressed by `suppress if` or by
the active configuration is skipped. Unknown or misplaced arguments are `E5001`; a reference that is
not the right kind of geometry is `E5002`.

## Part metadata

Format 0.2 (`spec/versioning.md`).

```
part rod "Piston rod, 50 mm" {
  material "AISI 1045" density=7.85 g/cm^3
  meta number="HC-110-014" revision="B" kind=made mass=0.84 kg com=(0 mm, 0 mm, 12 mm) color=(0.7, 0.7, 0.72)
  config heavy { meta.number = "HC-110-015" }
}
```

The description of a part is the string after its name. `meta` adds:

| Key | Value | Use |
| --- | --- | --- |
| `number` | string | part number: STEP product id, BOM, title blocks |
| `mirrored_number` | string | part number of the mirror image: the BOM line of a mirror copy (spec/assembly.md § BOM) |
| `revision` | string | revision: STEP product version, BOM, `rev=` pins (spec/assembly.md) |
| `kind` | `made` (default), `purchased`, `phantom` | BOM classification |
| `vendor`, `vendor_number` | string | for purchased parts |
| `mass` | mass, positive | overrides the computed mass (purchased parts modeled simplified) |
| `com` | `(x, y, z)` lengths | overrides the center of mass; only together with `mass` |
| `color` | `(r, g, b)`, numbers from 0 to 1 | display colour, **sRGB** |

- Values are literals or parameters of the right type (`number=num` with `param num = "HC-1"`);
  there is no string concatenation. Parameters must be declared before the `meta` statement.
- `meta` may appear once (`E2303`), anywhere in the part body; the canonical form does not move
  statements.
  The keys are written in the order of the table.
- A configuration overrides keys with `meta.<key> = <value>` (`E2401` for an unknown key). Keys
  it does not override keep their base values.
- Errors: unknown key, a flag, a repeated key or a key with several values `E5001`; `com` without
  `mass` `E5001`; a value of the wrong type `E2202`; a non-positive mass or a colour component
  outside 0..1 `E2301`; an unknown `kind` `E2501`.
- **Extension keys.** A key `x_<vendor>_<name>` (`x_acme_cost`), where `<vendor>` is a word of
  lowercase letters and digits that names the organization or tool that defines it, is an extension:
  tool-specific data that the format does not define. Its value is any expression a parameter could
  have. A tool that does not know the key reports nothing for it and keeps it when formatting
  (after the keys of the table, in alphabetical order, spec/canonical-form.md); a configuration may
  override it (`meta.x_acme_cost = 9`). Extension keys are not part of the part's metadata as the
  format defines it: they change no result of this specification (geometry, mass, BOM, exports). A
  key that starts with `x_` but names no vendor (`x_cost`) is an unknown key (`E5001`).
  Extensions are allowed only here (`GOVERNANCE.md` § Extensions).
- With `mass`, the part's mass properties are that mass (and `com` if given, else the computed
  center), and its inertia is the unit-density inertia scaled by `mass / volume`, i.e. that of a
  uniform body of that mass about the computed center of mass. Without `mass` the material density
  is used. Tools should report the computed values alongside an override.

## Connectors

Format 0.2 (`spec/versioning.md`). Connectors and published geometry are a part's interface to
assemblies (spec/assembly.md): assemblies refer to them, never to raw faces or edges.

A connector is a named right-handed frame (origin, x, y, z) owned by the part. It is evaluated after the
last feature, from references resolved by persistent naming (spec/naming.md), once per configuration (a
connector used as a point of a curve is evaluated where the curve is declared: spec/curves.md § Points).

```
connector pin_axis from=pin_bore                 # hole: origin at the entry, z out of the material
connector rod_tip  from=rod_thread               # thread: origin at its start, z out of the thread
connector mount    origin=base.cap_start z=base.cap_start x=+X
connector rod_end  origin=(0 mm, 0 mm, rod_len) z=+Z
connector bore     origin=barrel.side(s.c1) z=barrel.side(s.c1) origin_at=start
connector seat     csys=seat_csys rotate=90 deg offset=(0 mm, 0 mm, 2 mm)
```

| Argument | Accepts | Meaning |
| --- | --- | --- |
| `from=` | a `thread` (spec/threads.md) | origin at the thread's start S, z = −`a` (out of the thread at its start), x by the rule below |
| `from=` | a `hole` feature, or a pattern or mirror of one (also nested) | one connector per hole position: origin at the centre of the hole's entry (top of a counterbore or countersink; for a hole on a datum plane, the point on the plane), z **opposite to the drilling direction** (out of the material for a hole on a face without `flip`; for a hole on a datum plane, the plane's normal, reversed by `flip`), x by the rule below. A hole with one position gives the connector `<name>` itself; several positions give `<name>.p1`, `<name>.p2`, ... (and no bare `<name>`). A pattern gives `<name>.i<k>` for every instance that is not skipped, numbered as the pattern numbers them, and a `linear_pattern` in two directions `<name>.i<j>.i<i>` for its copy `(i, j)`; a mirror gives `<name>.m1` (its `of=`, the original) and `<name>.m2` (the mirrored copy). Nested repetitions give one suffix per level, outermost first, then the position: `<name>.m2.i3.p1`. The suffixes are the labels of semantic IDs (spec/naming.md § Nested patterns and mirrors), here all written. A mirrored copy's connector is built like any hole's from the mirrored position and drilling direction, so it stays right-handed. |
| `csys=` | a `csys` | copies its frame |
| `origin=` | `(x, y, z)`, a `point`, a vertex (format 0.2: [vertices.md](vertices.md)), a circular edge (its centre), a planar face (its centroid), a cylindrical, conical, spherical or toroidal face (a point on its axis or its centre; see `origin_at`), a sketch point | the origin |
| `z=` | a direction (`+Z`, `(0, 1, 1)`), an `axis`, a planar face (its outward normal), a face of revolution or circular edge (its axis) | the z axis |
| `x=` | a direction or an `axis` | the x axis, projected into the plane normal to z |
| `origin_at=` | `start`, `middle`, `end` | for a face of revolution: where along the axis (default `start`, the face's lowest point along z) |
| `rotate=` | angle | turns x and y about z after everything else |
| `offset=` | `(x, y, z)` | moves the origin in the connector's own frame |
| flag `flip` | | turns the frame 180 deg about its x axis (z and y reverse) |

Rules, so that no frame depends on the kernel:

- An axis taken from a face of revolution or circular edge has no inherent sign. It is oriented so that
  its first component that is not zero (x, then y, then z, with tolerance 1e-9) is positive; use `flip`
  or give `z=` as a direction to choose the other sense. A direction given explicitly (`z=(0, 0, -1)`)
  keeps its sign; directions need not be unit length.
- `origin_at` is measured along that oriented axis: `start` is the face's lowest point along it.
- A face of revolution that later features split into pieces (`pin_bore.wall#1`, `#2`) may be given
  without an ordinal in `origin=` and `z=`: it then means all of its pieces, which must share one axis
  (within the modeling tolerance; otherwise `E3002` as for any ambiguous reference), and `origin_at`
  is measured over all of them. With an ordinal it means that piece alone.
- Without `x=`, x is `world Z cross z` normalized, or world X when z is parallel to world Z (the hole
  frame rule). `x=` is projected into the plane normal to z and normalized; y is `z cross x`.
- The frame is built in this order: the base frame (from `from=`, `csys=`, or `origin=`/`z=`/`x=`);
  then `flip` (180 deg about x: y and z reverse, the origin stays); then `rotate` (about the current z,
  by the right-hand rule: positive turns x towards y); then `offset`, measured along the resulting axes.
- `origin=` and `z=` are required unless `from=` or `csys=` is given; `from=` and `csys=` exclude
  `origin=`, `z=` and `x=` and each other. A missing or contradictory argument is `E5001`; a `from=`
  that is not a hole, a pattern of one or a thread is `E5002`; x parallel to z, or a zero direction, is `E6011`.
- Connector names share the part's name scope with parameters, sketches, features, datums and tags
  (`E2101` for a clash).
- A connector refers to geometry, datums, points, holes and threads, never to another connector or to a
  published name (`E5002`). To share a frame, declare a `csys` and use it in both connectors.

**Suppression.** A connector or `publish` whose references name a feature that is suppressed in the
configuration being built (by the configuration's `suppress` list or by the feature's `suppress if`,
directly or through a tag) is suppressed with it. It is left out of that configuration's interface and
reported with the information `I6014`, not an error; an assembly that uses it in that configuration
follows the rules for suppressed references (spec/assembly.md, `I6202`). A connector can also be
suppressed on its own (`suppress if`).

The conformance cases `corpus/con_*` cover these rules.

Every part has the implicit connector `origin` (the part frame) and its datums are visible to
assemblies under their own names (`plate.plane.XY`, `plate.mid_plane`, `plate.pin_axis_a`).

## Published geometry

Format 0.2.

```
publish cam_lobe  = cam.side(lobe.s1)
publish roller    = roller_body.side(r.c1)
publish slot_path = edge(slot.side(g.top) & base.cap_end)
```

Makes a face, a set of faces or an edge chain of the part visible to assemblies, for mates that cannot
be written with frames (`tangent`, `cam`, `path`) and for named interference checks. Like connectors,
published entities are evaluated after the last feature, and their names share the part's name scope
(`E2101`).

- The references are faces or edges, not both (`E3005` for a mix). A face that later features split
  into pieces, given without an ordinal, means all its pieces, as for connectors.
- Edges must form one connected chain, each edge sharing an end point with the next in the order
  written (`E5002` otherwise).
- The entities are listed in the order of the references and, within one reference, in the order of
  their ordinals (`#1`, `#2`, spec/naming.md).

Each entity is described in the part frame by its type and, where it has them, analytic parameters
that do not depend on the kernel:

| Type | Parameters |
| --- | --- |
| `plane` | `normal` (outward unit normal), `point_mm` (the face's centroid), `area_mm2` |
| `cylinder` | `axis` (oriented by the sign rule of connectors), `axis_point_mm` (the point of the axis nearest the part origin), `radius_mm`, `span_mm` (`[start, end]` of the face along the axis, measured from `axis_point_mm`) |
| `cone` | `axis` (sign rule), `apex_mm`, `half_angle_deg`, `span_mm` (along the axis, from the apex) |
| `sphere` | `centre_mm`, `radius_mm` |
| `torus` | `centre_mm`, `axis` (sign rule), `major_radius_mm`, `minor_radius_mm` |
| `bspline` (any other surface) | `area_mm2` |
| `line` | `ends_mm` (the two end points) |
| `circle` (also an arc) | `centre_mm`, `axis` (sign rule), `radius_mm`, and `ends_mm` for an arc |
| `ellipse`, `bspline` (curves) | `length_mm` |

A face of revolution is described by its geometry, not by how it was made: a sphere made by revolving
an arc is a `sphere`. Tools may store more, such as a tessellation of a free-form face or a sampled
polyline of a free-form curve, at a resolution of their choosing; conformance checks only the
parameters above, at tier T2 for lengths and points and to 1e-9 for unit vectors. The accuracy that
assembly mates on free-form published geometry require is defined with those mates (spec/assembly.md
§ Mates). The conformance cases `corpus/pub_*` cover these
rules.

## Reference geometry

| Statement | Arguments | Result |
| --- | --- | --- |
| `plane p` | `from=<plane>` with `offset=<length>` and/or `angle=<angle> about=<axis>`; or `through=[p1, p2, p3]` | A plane. `offset` moves it along its normal; `angle` rotates it about the axis (after the offset). Three points give x along `p1 p2`, normal by the right-hand rule. |
| `point p` | `at=(x, y, z)` | A 3D point. |
| `axis a` | `through=[p1, p2]`; or `from=<point> direction=<(x, y, z) or axis>` | An axis. |
| `csys c` | `origin`, `x`, `y` (a point, and two direction tuples) | A coordinate system, usable as a plane. |
| `curve3d c`, `helix h` | format 0.2: [curves.md](curves.md) | A polyline with bends, a spline, a helix: paths in space. |

Built in: `plane.XY`, `plane.YZ`, `plane.XZ`, `axis.X`, `axis.Y`, `axis.Z`, `origin`. Points are
given as `(x, y, z)` lengths, the name of a `point`, or (format 0.2) a vertex reference
([vertices.md](vertices.md)). A sketch can lie on any plane or `csys`; sketches
on faces use persistent naming ([naming.md](naming.md)).

## Profiles

`from=` (and `sections=`) name a profile: a sketch (`from side`: every non-construction closed
loop), a sketch entity (`from side.outline`), or an inline `rect(on=<plane>, corner=|center=, w=, h=)` or
`circle(on=<plane>, center=, r=|d=)`. Closed entities (rectangles, circles, ellipses, polygons, slots,
closed splines) are loops; lines, arcs and open splines chain end to end within the modeling tolerance.
A chain that does not close is `E5005` and names the point where it breaks. Loops nest by containment:
an even depth is an outer boundary, an odd depth a hole in the loop around it.

## Solid features

All solid features take `op=add|subtract|intersect` (default `add`). The first solid feature must add
(`E5006` otherwise). A feature made of several profiles unites their solids before combining.

| Statement | Arguments |
| --- | --- |
| `extrude e` | `from=` profile; **one** end condition: `distance=<length>`, `through_all`, or `to=<plane>`; optional `symmetric`, `distance2=<length>` (a second distance the other way, used with `distance`), `draft=<angle>` |
| `revolve r` | `from=` profile; `axis=<axis>` (`axis.Z`, an `axis` feature, or a line of a sketch); `angle=<angle>` (default 360 deg) |
| `sweep s` | `from=` profile; `path=` sketch (or entity) holding a chain, or (format 0.2) a `curve3d`, `helix` or polyline piece; optional `guide=`; optional `align=start` (spec/curves.md) |
| `loft l` | `sections=[a, b, ...]` (two or more single profiles); optional flag `ruled`; optional `guides=[g]` (one guide that the loft follows; see Guided loft below) |

**End conditions.** A profile extrudes from its own plane along its normal. `distance` is signed; a
negative value goes the other way. `symmetric` centers the distance on the plane. `distance2` adds a
second distance on the other side. `through_all` reaches past the whole current body (twice its
bounding box diagonal). `to=<plane>` stops at a plane parallel to the profile. A `draft` tapers the
sides inward (§ Draft geometry) and cannot be combined with `symmetric` or `distance2`. Format 0.2 adds `to=` any face,
`to_next`, `to_body=`, `offset=` and `reverse` (format 0.2): [end-conditions.md](end-conditions.md).

**Sweep.** The profile must lie at the start of the path, in a plane perpendicular to the path there
(the kernel does not move it). A guide turns the profile about the path; without one the profile is
carried by the rotation-minimizing frame (§ Sweep geometry). Paths in space, `align=start` and the frame
along a helix: [curves.md](curves.md).

**Loft geometry.** A loft joins two or more sections `S_1 ... S_n` in the order of `sections=`. The rules
here are those of a loft without a guide; § Guided loft below has its own.

- **Sections.** Each is one closed profile without holes (`E5005` otherwise). All have the same number of
  segments (`E5003` otherwise, with the counts in the message); a circle, an ellipse and a closed spline
  have one. A circle that is lofted to a square is drawn as four arcs.
- **Direction.** The normal `n_k` of a section points to the side of its plane on which the centroid of
  the next section lies, the normal of the last section away from the section before it. Seen along these
  normals the loft only goes forward: the centroid of a section also lies on the side of `n_k` of the
  section before it. It is `E5002` where a centroid lies in the plane of the section before or after
  it (within ε), and where the loft turns back. Every section is read counterclockwise about its `n_k`.
- **Corresponding vertices.** Of two consecutive sections with m > 1 segments, vertex i of the first belongs
  to vertex i + j of the second, with j the shift that makes the sum of the squared distances of
  the m pairs least. It is `E5003` if two shifts make the same least sum (within 1e-9 of it), as for a
  square and the same square turned by 45 deg. Where a section's loop starts, in which direction it is drawn and which
  way its sketch is turned so do not matter.
- **Corresponding points.** A segment belongs to the segment between the corresponding vertices, and
  a point of it to the point at the same fraction of the length. Two sections of one segment have no
  vertices: the point at the fraction f of the length of the first loop belongs to the one at f + j of the second,
  with j in [0, 1) the shift that makes the mean of the squared distances least. For two circles in parallel
  planes these are the points at the same angle. Two loops with more than one such shift are `E5003`.
- **`ruled`, and every loft of two sections.** Each side is the surface of the straight lines between
  corresponding points of two consecutive sections. A loft of two sections is the same with and without `ruled`.
- **A smooth loft of three or more sections.** Let `P_1(f) ... P_n(f)` be points of the n sections that belong together,
  each to the one before. The side's curve through them is the cubic spline with natural ends of
  spec/curves.md § `curve3d <name> spline`, but with parameters that are the same for every f: `u_1 = 0`
  and `u_k = u_{k-1} + |c_k - c_{k-1}|`, c_k the centroid of the area of section k. So `s(u_k) = P_k(f)`, `s` and its
  first and second derivatives are continuous at `u_2 ... u_{n-1}`, and `s'' = 0` at `u_1` and `u_n`. The side is
  the surface of these curves, `S(f, u) = N_1(u) · P_1(f) + ... + N_n(u) · P_n(f)`, with `N_k` the
  spline of this kind that is 1 at `u_k` and 0 at the other parameters. With two sections it would be straight, as above.
- **No solid.** It is `E5004` where the sides cross each other, themselves or a cap. A smooth loft can overshoot
  where the size changes quickly between two sections that are close together; one more section, or `ruled`, helps.
- **Faces.** `cap_start` is the first section, `cap_end` the last. A side has the name of the segment of the
  first section it starts from; a ruled loft of more than two sections has one for each pair of
  sections, told apart by ordinals, less those that lie on one surface (spec/naming.md § One face, several
  kernel faces). A smooth loft has one side face per segment of the first section. It is a `plane` where all of
  the side lies in one plane, and `bspline` otherwise.

**Sweep geometry.** The path of a sketch is a chain `C(s)`, `s` its arc length from its start and `T(s)`
its unit tangent.

- **Start.** An open chain starts at the start of the first of its elements, in file order, whose start
  no other element shares (where every start is shared, at the end of the first whose end is not). The
  elements after it are read in the direction that continues the chain. A closed chain starts at the
  start of its first element. The start lies in the profile's plane (within ε), and the plane is normal to
  `T(0)` (within 1e-9 rad); `E5002` otherwise.
- **Joints.** Consecutive elements of a path, and of a guide, continue each other smoothly: their
  tangents at the joint agree within 1e-6 rad. A path or guide with a corner is `E5002`, with the corner
  in the message; an arc rounds it.
- **Without a guide** the profile is carried by the rotation-minimizing frame (spec/curves.md § The
  frame along the path). The path is plane, so the profile keeps its place relative to the normal of the
  path's sketch.
- **With a guide**, `guide=<sketch or entity>` holding a chain, open or closed, drawn in either
  direction, the point `G(s)` of the guide that belongs to `C(s)` is where the guide crosses the plane
  through `C(s)` normal to `T(s)`. `G(0)` is the crossing nearest to `C(0)`; from there `G(s)` follows the
  guide without a jump. The unit vector `U(s)` from `C(s)` towards `G(s)` is normal to `T(s)`, and with
  `V = T × U` it is the frame of the profile: a point of the profile at the start,
  `C(0) + x U(0) + y V(0)`, is at `C(s) + x U(s) + y V(s)`. The guide turns the profile and does nothing
  else: only its direction from the path counts, and the profile keeps its size and its place on the
  path. The guide may be longer than the path at both ends.
- **A guide that gives no direction** is `E5002`, with the point of the path in the message: the guide
  does not cross the plane at the start, or it ends before the path does; it meets the path
  (`G(s) = C(s)` within ε); it runs back, so that the crossing vanishes (the guide's tangent comes to lie
  in the plane); or the path is closed and `G` does not return to `G(0)`. A guide of a path in space is
  `E5003`.
- **The solid** is the set of the profile's positions, holes included. Where it would cut through itself
  it is `E5004`: a point of the profile lies beyond the path's centre of curvature, or the profile at one
  place of the path crosses the profile at another. A profile that only touches is allowed.
- **Faces.** Where the direction from the path to the guide keeps its angle to the frame of an unguided
  sweep (within 1e-9 rad), as for a guide parallel to the path in the path's own sketch, the solid is that of
  the sweep without the guide. Otherwise the side of a profile segment is one face along each stretch
  of the path between joints, counting the joints of the path and the places where `G(s)` passes a joint of
  the guide; pieces on one surface are one face as everywhere (spec/naming.md). The names are those of
  a sweep without a guide.

A section of area `A` sweeps the volume `A ∫ (1 - κ(s) n(s)) ds`, with κ the path's curvature and `n(s)` the
distance of the section's centroid from the path towards the centre of curvature; along a line, or with
the centroid on the path, that is `A L`, however the guide turns the section.

**Guided loft.** With `guides=[g]` a loft follows one guide, a `line` or an `arc` of a sketch, from
its first section to its last:

- It takes exactly two sections, one guide, and no `ruled` (`E5003` otherwise, and for a guide of
  another kind). Both sections are circles, or both are polygons of straight sides (`rect`,
  `polygon`, or closed chains of lines) with the same number of sides (`E5003` otherwise).
- The guide starts in the plane of the first section and ends in the plane of the last, and each plane
  is normal to the guide there (within ε and 1e-9 rad; `E5002` otherwise), as for a sweep.
- The **frame** `(T, N, B)` moves along the guide as in a sweep (spec/curves.md § The frame along the
  path): fixed along a line, turned about the arc's axis by the arc's angle along an arc. `T` is the
  tangent, `N` for an arc points to its centre and for a line is any fixed normal, and `B = T × N`.
  A point of a section has the coordinates (n, w) along `N` and `B` in the frame at its end of the
  guide.
- **Corresponding points.** For circles, the points at the same angle about `T` in the two frames,
  so that every section between is a circle. For polygons, vertex i of the first and vertex i + k of
  the last, with both read in the same sense about `T` and k the shift that makes the sum of
  |a_i − b_(i+k)|² in (n, w) least (`E5003` if two shifts make the same least sum); points of the
  sides correspond by the fraction of their side.
- At the fraction t of the guide's length the section is made of the points (1 − t) a + t b, for
  each corresponding pair (a, b), placed in the frame at t. The solid is swept by these sections.

The loft's faces are the two caps and one side face per side of the first section (one for a
circle), named as for any loft; a kernel may store a circle's side in pieces, which are still one
face (spec/naming.md § One face, several kernel faces).

## Detail features

Detail features modify the body. They need an existing body (`E5006`) and refer to faces and edges
by tag, semantic ID or query (`spec/naming.md`). Their results are named as listed there.

| Statement | Arguments |
| --- | --- |
| `hole h` | where: `on=<face or plane>` with `at=(x, y)` or `at=[(x, y), ...]` in the face's frame, or `from=<sketch>` whose `point` entities are the positions (and whose plane is used if `on` is left out); what: `d=<diameter>`, optional `type=simple\|counterbore\|countersink\|tapped` (inferred from the other arguments), `depth=<length>` or `end=through_all\|blind` (through if neither is given), `cbore_d`, `cbore_depth`, `csk_d`, `csk_angle` (included angle, default 90 deg), `thread="M8x1.25"`, flag `flip` |
| `fillet f` | `edges=[...]` (edges, or faces for all their edges); `r=<length>` constant, or `r=(start, end)` varying linearly along each edge from its start (§ Fillet geometry) |
| `chamfer c` | `edges=[...]`; `d=<length>`, then optionally `d2=<length>` or `angle=<angle>` (the second distance is `d * tan(angle)`) |
| `shell s` | `faces=[...]` to open (omit for a closed cavity), `thickness=<length>`, flag `outward` |
| `draft d` | `faces=[...]`, `angle=<angle>`, `pull=<direction>`, `neutral=<plane or face>` |
| `rib r` | `profile=<sketch>` (a chain of straight lines; format 0.2 adds arcs and splines), `thickness=<length>`, `direction=<in-plane direction>`, and `to=<plane or face>` or `reach=<length>` |

**Hole frames.** A planar face has the frame: origin where its plane is closest to the world
origin, z along the outward normal, x horizontal (`Z cross n`; world X for horizontal faces), y
`n cross x`. A hole drills along `-z` of its frame (into the material when `on` is a face); `flip`
reverses it. Through holes reach past the whole body; a blind hole's `depth` is measured from the
surface. A hole on a face starts 0.5 mm above the surface so the cut is clean; a hole on a datum plane starts exactly at the plane.

**Tapped holes** are drilled at the tap drill diameter (`d` if given, otherwise from the thread:
`M8` / `M8x1.25` give `nominal - pitch`, `1/2-13 UNC` gives `nominal - 1/tpi`) and the thread
designation is stored as metadata in the manifest. A tapped hole may also have `cbore_d` and `cbore_depth`
(for example the seal face of an O-ring port). A tapped hole's thread is cosmetic. Format 0.2 adds the
`thread` feature on any cylindrical or conical face, outside or inside, parallel or tapered, cosmetic or
modeled, and the table of designations (draft): [threads.md](threads.md).

Format 0.2 adds `groove` (seal and ring grooves, undercuts at shoulders, face grooves) and `keyway`
(keyseats on shafts, keyways through bores), given by their dimensions: [grooves.md](grooves.md).

Format 0.2 adds a drill point (`point_angle=`), `thread_depth=`, clearance holes by screw size and fit
(`clearance=`, `fit=`) and counterbores and countersinks by screw standard (`cbore_for=`, `csk_for=`),
from tables that are part of the format (draft): [holes.md](holes.md).

**Fillet geometry.** In every plane normal to a rounded edge, the round's section is the circular
arc of radius `r` tangent to the traces of the edge's two faces in that plane; the round is the
surface those arcs sweep, and the body loses (or, at a concave edge, gains) the material between the
arc and the edge. With `r=(start, end)` the radius at the arc length `s` from the edge's start is
`start + (end − start) · s / L`, L the edge's length. The start is the end of the edge that comes
first when the coordinates (x, y, z) of its two ends in the part's frame, each rounded to 1e-6 mm, are
compared in that order. Format 0.2 adds `start_at=` to choose the start, a radius given at several
points, blends between faces that need not share an edge, and full rounds:
[fillets.md](fillets.md).

**Where rounded edges end and meet.** The same holds for `fillet edges=` with a circular section and for
`chamfer`; "round" stands for the new face of either. Other sections have the rules of spec/surfaces.md.

- **Smooth continuation.** Where another edge continues a rounded edge at its end (the two tangents
  agree there within 0.01 rad, and so do the normals of the faces on each side), it is rounded too, with the
  same radius or distances, and so on along the chain. Naming one edge of a chain is enough. Each edge of the chain has its
  own face, `face(<generator of the edge>)`.
- **An end where no other rounded edge arrives.** The round is extended or trimmed to the surfaces of the
  other faces at that corner. No face is added.
- **Two rounds at a corner of three edges**, both at convex edges or both at concave ones: the two rounds
  are extended or trimmed to where their surfaces meet, and to the surfaces of the faces at the
  corner. They meet in an edge, a mitre; no face is added.
- **Three equal rounds at a corner of three plane faces**, all three edges convex or all three concave, each
  with the same constant radius r of one `fillet` (circular section): the corner is closed by a piece of the
  **ball** of radius r that touches the three planes, on the inside of the material at a convex corner and outside it
  at a concave one. The faces may meet at any angles. The axes of the three rounds meet in the ball's centre c; each round ends in the
  plane through c normal to its edge, where it meets the ball in an arc of radius r without a crease.
  The corner has one face, a `sphere` bounded by the three arcs, called `<feature>.extra`.
- **Any other corner** where rounded edges meet (all three edges with different or varying radii, with a chamfer,
  or with a face that is not a plane; a convex edge with a concave one; a corner of more than three edges) is
  closed by a **corner patch**, which is implementation-defined (spec/kernel.md § Implementation-defined
  results). Its faces are `<feature>.extra`.
- **Room.** A round touches each of its two faces along a line, and takes the strip of the face between that
  line and the edge. Where the strip is not whole, because the line leaves the face or a hole, a slot or
  another edge reaches into the strip, the result is implementation-defined too, and a tool may refuse it (`E5004`). A
  hole that is made after the round has no such limit.

**Chamfer distances.** `d` is measured on the adjacent face whose name sorts first, so the choice
never depends on kernel numbering; `d2` on the other face.

**Shell geometry.** The faces in `faces=` are **opened**; the others **stay**. Each face that stays gets
a **wall**: its surface moved by the thickness along its normal, into the material, or away from it
with `outward`.

- Along an edge between two faces that stay, the two walls are extended (or trimmed) to where their
  surfaces meet. The walls so have sharp edges wherever the body has them, at convex and at concave
  edges, inward and `outward`; they are not rounded, and no face is added between them.
- Along an edge between a face that stays and an opened one, the wall ends on the opened face's
  surface, extended if need be.
- The walls and the opened faces' surfaces bound a solid. An inward shell is the body less that solid; an
  `outward` shell is that solid less the body. Without `faces=` nothing is opened, and the shell
  has a closed cavity: the moved solid inward, the body itself with `outward`.
- What is left of an opened face is its **rim**, on the same surface.

So a shell has every face that stayed, one wall for each, and one rim for each opened face. It is
`E5010` where this gives no solid with walls of the full thickness: a wall vanishes or turns over (a
shell inside a convex round with a radius that is not larger than the thickness, or in an arm that is not wider than
twice the thickness), or a point of a wall is closer than the thickness to a face that stayed. The
message gives the limit of the thickness.

**Draft geometry.** `angle=` is measured from the pull direction, not from where the face was: a leaning face that is
drafted gets the angle, not the sum. With the unit vector **p** along `pull`:

- A plane turns about the line in which it meets the neutral plane, until its outward normal **n** has
  `n · p = sin(angle)`; of the two planes through the line that do, it is the one whose normal is nearer
  to the face's own. A cylinder or cone whose axis is parallel to **p** and normal to the neutral plane
  becomes the cone about that axis, through the circle in which it meets the neutral plane, with
  the same condition on **n**. A positive angle so makes the body narrower along `pull` and a hole
  wider; 0 makes the faces parallel to `pull`. The angle lies between −90 deg and 90 deg (`E5001`).
- A face that joins a drafted face smoothly (their normals agree along the whole edge) is drafted
  with it, and so are its smooth neighbours in turn.
- Any other kind of face, a plane parallel to the neutral plane and a plane that no turn about its line brings
  to the angle cannot lean: `E5002`, also when it is a smooth neighbour.
- Every other face keeps its surface. All faces are extended or trimmed to where their surfaces meet,
  as for a shell: edges stay sharp and no face is added.

How a face of a shell or a draft is extended is defined for a plane, cylinder, cone, sphere and torus, which
go on past the face's edges. For any other surface it is implementation-defined (spec/kernel.md
§ Implementation-defined results).

It is `E5010` where a face or an edge vanishes, or two drafted faces cross. The message gives the limit of
the angle.

The sides of an extrusion with `draft=` lean in the same way: the pull direction is the direction of the extrusion
and the neutral plane is the profile's plane, so the outer sides close in and the sides of holes open up.
The profile has lines, arcs and circles only (`E5003` for any other segment).

**Rib.** The rib region is the polygon of the centerline and its projection along `direction` onto the
`to` plane (or moved by `reach`); it is extruded symmetrically by `thickness` about the sketch plane
and added to the body. A centerline that already touches the base contributes no closing edge there.
Format 0.2 adds centerlines with arcs and splines, webs (the centerline thickened in the sketch plane
and extruded along the sketch normal) and draft on a rib's sides: [ribs.md](ribs.md).

## Patterns

A pattern copies the tool of an earlier feature (the solid it added, subtracted or intersected) and
applies it again with the same operation. Instance 1 is the original; `skip=[3, 5]` leaves out
instances of a pattern (instance 1 cannot be skipped).

| Statement | Arguments |
| --- | --- |
| `linear_pattern p` | `of=<feature or pattern>`, `dir=<direction>`, `count=<n>` (including the original), `spacing=<length>`, optional `skip`; format 0.2: `dir2=`, `count2=`, `spacing2=` for a second direction (below) |
| `circular_pattern p` | `of=`, `axis=<axis>`, `count=<n>`, optional `angle=<angle>` (default 360 deg: `count` evenly spaced copies; otherwise the copies span the angle with the last at its end), optional `skip` |
| `mirror m` | `of=`, `plane=<plane or face>` (one mirrored copy) |

A pattern of a pattern repeats every instance of the first pattern, so patterns about several axes
are patterns of patterns.

**Two directions** (format 0.2). A `linear_pattern` with `dir2=<direction>`, `count2=<n>` and
`spacing2=<length>` is a grid:

```
linear_pattern grid of=bolt dir=+X count=5 spacing=20 mm dir2=+Y count2=4 spacing2=15 mm skip=[(3, 2), (4, 2)]
```

Copy `(i, j)`, `i` from 1 to `count` and `j` from 1 to `count2`, is the original moved by
`(i - 1) * spacing` along `dir` and `(j - 1) * spacing2` along `dir2`. The directions need not be
perpendicular. `(1, 1)` is the original. `skip=[(i, j), ...]` leaves out single copies, in the first row and
column too; `(1, 1)` cannot be skipped. The copies are in the order of `j`, then of `i`. They are named as those
of two patterns, the second a pattern of the first ([naming.md](naming.md) § Nested patterns and mirrors).

These are `E5001`:

- one or two of `dir2=`, `count2=` and `spacing2=` without the others;
- a `count` or `count2` below 1, and both 1;
- a `dir2` parallel to `dir`, in the same sense or the opposite one (the sine of the angle between them is at most 1e-9);
- in `skip=` of a grid, a plain number, a pair outside the grid, or `(1, 1)`; a pair in `skip=` of any other pattern;
- any of the three arguments in a file with a `pardl 0.1` header.

Format 0.2 adds `point_pattern` (at a list of points) and `curve_pattern`
(along a curve, by arc length): [patterns.md](patterns.md). Sketches may lie on a planar
face (`sketch s on boss.cap_end { ... }`), and `to=` accepts a planar face as well as a plane.

## Bodies

Format 0.2: a part may hold several named bodies; solid features take `body=` and
`new_body=`, detail features `body=`, and `boolean`, `split`, `delete_body` and `move` act on whole
bodies (spec/bodies.md). Without them a part has the one body `main` and everything above applies to it.

## Import

`import name = step("imports/x.step")` and `combine c with=name [at=(x, y, z)] [op=...]` bring a STEP
solid into the part (spec/io.md).

## Vertices

Format 0.2 names vertices and adds vertex queries ([vertices.md](vertices.md)).
