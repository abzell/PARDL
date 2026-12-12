# Grooves and keyways

Status: **normative** (format 0.2, #19, #20). Decisions: ADR 0043.

A groove is a ring cut into a cylindrical face (a seal or retaining-ring groove, an undercut at a
shoulder) or into a planar face around a centre (a face seal groove). A keyway is the slot for a
parallel key: a keyseat along a shaft or a keyway through a bore. Both are given by their
dimensions, and both cut an exact region from the body. Format 0.1 makes these shapes with a
revolve or an extrude of a sketch; the features keep the intent and name their faces.

```
groove seal   on=piston.side(p.c) from=piston.cap_start at=12 mm width=4.8 mm depth=2.9 mm r=0.4 mm
groove port   on=bore.wall from=block.cap_end at=10 mm width=3.6 mm depth=2.4 mm r=0.2 mm break=0.2 mm
groove relief on=shaft.side(s.c) from=collar.cap_start width=2.5 mm depth=0.4 mm r=0.3 mm undercut
groove face   on=cover.cap_end center=(0 mm, 0 mm) d=52 mm width=3.8 mm depth=2.1 mm r=0.3 mm
keyway k1     on=shaft.side(s.c) from=shaft.cap_end at=10 mm length=40 mm width=10 mm depth=5 mm
keyway k2     on=hub.wall width=12 mm depth=3.3 mm angle=90 deg
keyway k3     on=shaft.side(s.c) from=shaft.cap_end at=8 mm length=30 mm width=8 mm depth=4 mm end=sled cutter_d=50 mm
```

Lengths are positive unless stated otherwise; a value out of its range is `E5001`, and the message
names the range. Every argument a form does not take is `E5001`.

## The cylindrical face

A radial groove and a keyway go on one cylindrical face, `on=` (`E5002` for anything else). Its
axis, its oriented direction `dir`, its extent and its side (outside or inside) are those of a thread
(spec/threads.md § Arguments): the axis is oriented so that its first nonzero component is positive,
the extent is the interval of positions along it that the face's boundary covers, and the face is
**external** when its outward normal points away from the axis (a shaft) and **internal** when it
points toward it (a bore). R is the face's radius.

`from=` is a planar face normal to the axis or a circular edge on it, at one end of the face's extent
within ε (`E5002` for another kind of reference, `E5001` for a plane or circle elsewhere). Every
comparison with the face's extent below allows ε. It gives
the start S and the direction `a` into the face, as for a thread. ζ is the position along `a` from
S, ρ the distance from the axis.

## Radial grooves

```
groove <name> on=<cylindrical face> from=<face or edge> at=<length> width=<length> depth=<length>
              [r=<length>] [break=<length>]
```

`on=`, `from=`, `at=`, `width=` and `depth=` are required. The groove is the ring
at ≤ ζ ≤ at + `width` (`at` ≥ 0, from S to the groove's near flank), cut to `depth` from the face:
its floor is the cylinder ρ = R − `depth` on an external face and ρ = R + `depth` on an internal
one. `at` + `width` must not pass the face's extent, and on an external face `depth` < R.

**Profile.** In the half-plane (ρ, ζ) the groove is the rectangle between its flanks ζ = at and
ζ = at + width and between the floor and the face, with:

- `r=`: both corners at the floor rounded by arcs of radius r tangent to the floor and the flank,
  0 < r ≤ `width`/2 and r ≤ `depth`. With r = `width`/2 the two arcs meet: the floor is one half circle, and the groove has no corner faces.
- `break=`: both edges at the mouth chamfered at 45 deg, b along the face and b along the flank, so
  the groove is `width` + 2b wide at the face. b > 0, r + b ≤ `depth`, and the chamfers stay in the
  face's extent: at − b ≥ 0 and at + `width` + b ≤ the extent.

The body loses every point whose (ρ, ζ) lies in the profile, on the side of the face where the body
is: ρ ≤ R for an external face, ρ ≥ R for an internal one.

## Undercuts

```
groove <name> on=<cylindrical face> from=<face or edge> width=<length> depth=<length> r=<length>
              [runout=<angle>] undercut
```

With the flag `undercut` the groove starts at S (`at=` and `break=` are `E5001`): an undercut at a
shoulder, where a grinding wheel runs out. Its profile is bounded by:

- the plane ζ = 0, from the face down to the corner;
- the corner: an arc of radius `r` tangent to the plane ζ = 0 and to the floor, 0 < `r` ≤ `depth`;
- the floor, at `depth` from the face as for a radial groove;
- the run-out: a cone at the angle `runout` to the axis (0 < `runout` < 90 deg, default 15 deg) from
  the floor back to the face, which it meets at ζ = `width`.

The floor runs from ζ = `r` to ζ = `width` − `depth` / tan(`runout`); `width` must be at least
`r` + `depth` / tan(`runout`). The body loses the points of the profile on its side of the face, as
for a radial groove.

## Face grooves

```
groove <name> on=<planar face> center=(<x>, <y>) d=<length> width=<length> depth=<length>
              [r=<length>] [break=<length>]
```

On a planar face (or a datum plane) a groove is a ring around the axis through `center=`, a point in
the face's frame (spec/features.md § Hole frames), along the face's normal. `d` is the diameter of
its inner flank; the outer flank is at `d` + 2 `width`. The groove goes `depth` into the material,
along −z of the frame. `r=` and `break=` round the floor corners and chamfer the mouth edges as for a
radial groove, with the same ranges, and an inner chamfer must leave a diameter above zero:
`d` − 2b > 0. In the half-plane (ρ, ζ) of the ring's axis, ζ measured along −z from the face, the
body loses the points of the profile with ζ ≥ 0. `from=` and `at=` are `E5001` on a planar face, and
`center=` and `d=` on a cylindrical one; `undercut` needs a cylindrical face (`E5001`).

## Keyways

```
keyway <name> on=<shaft face> from=<face or edge> at=<length> length=<length> width=<length>
              depth=<length> [end=round|square|sled] [cutter_d=<length>] [angle=<angle>]
keyway <name> on=<bore face> width=<length> depth=<length> [angle=<angle>]
```

**The keyway's plane.** Let `x` be the direction from the axis by the hole-frame rule for `dir`
(spec/features.md § Connectors) and `y` = `dir` × `x`. The keyway's middle plane contains the axis and
the direction `u` = cos(`angle`) `x` + sin(`angle`) `y` (`angle` default 0 deg); `v` = `dir` × `u`
is normal to it. A point has the coordinates u and v along them, measured from the axis. The
**crest line** is the line of the face in the middle plane, at u = R; `depth` is measured from it.
`width` < 2R.

**On an external face** (a keyseat) `from=`, `at=`, `length=`, `width=` and `depth=` are required,
R − √(R² − (`width`/2)²) < `depth` < R (the floor spans the width, below the face). The body loses the points with |v| ≤ `width`/2 and ρ ≤ R in the keyseat's region,
which `end=` shapes:

| `end=` | Region |
| --- | --- |
| `round` (default) | the slot of an end mill: u ≥ R − `depth`, and (ζ, v) in the rectangle at ≤ ζ ≤ at + `length` with its two ends replaced by half circles of radius `width`/2, so that the slot is `length` long overall; `length` ≥ `width` |
| `square` | u ≥ R − `depth` and at ≤ ζ ≤ at + `length` |
| `sled` | the cut of a disc cutter of diameter `cutter_d` (required with `sled`, `cutter_d` > `depth`): (ζ, u) within `cutter_d`/2 of the segment from (at, c) to (at + `length`, c), c = R − `depth` + `cutter_d`/2, the path of the cutter's centre. The floor runs from ζ = at to at + `length`, and beyond each end the cutter's circle rises to the face. |

`cutter_d=` without `end=sled` is `E5001`. `at` ≥ 0, and `at` + `length` may not pass the face's
extent; for `sled` these bound the floor, and the run-outs may pass the face's ends.

**On an internal face** (a hub keyway) the keyway runs through the face's whole extent: `width=` and
`depth=` are required (`depth` > 0) and `from=`, `at=`, `length=`, `end=` and `cutter_d=` are
`E5001`. The body loses the points with |v| ≤ `width`/2, 0 ≤ u ≤ R + `depth` and ρ ≥ R, within the
extent.

## Names

The faces a groove or keyway makes take these roles (spec/naming.md):

| Feature | Roles |
| --- | --- |
| radial groove | `floor`; `flank_near` and `flank_far` (the flanks nearer S and farther); `corner_near`, `corner_far` (the arcs of `r`); `break_near`, `break_far` (the chamfers) |
| undercut | `floor`, `flank_near` (the strip in the plane ζ = 0; see below), `corner_near`, `runout` |
| face groove | `floor`, `flank_inner`, `flank_outer`, `corner_inner`, `corner_outer`, `break_inner`, `break_outer` |
| keyway | `floor`; `side_a` and `side_b` (the sides at v = +`width`/2 and −`width`/2); `end_near` and `end_far` (the ends nearer S and farther: half cylinders for `round`, planes for `square`, the cutter's cylinders for `sled`; a hub keyway has none) |

A face that is not there has no ID: the corners when r = `width`/2 (the half circle is the `floor`), a flank that the corner and break use up, an undercut's `flank_near` when r = `depth`. Where the body has a face in the plane ζ = 0 next to an undercut (the shoulder, or an end cap), the strip `flank_near` becomes part of that face, which keeps its ID, and `flank_near` has none.
What is left of `on=` keeps its ID, as do the faces the feature cuts through. A groove or keyway that
removes the whole body or splits it is `E5004`.

## Canonical form

`groove`: `on`, `center`, `d`, `from`, `at`, `width`, `depth`, `r`, `break`, `runout`, then the flag
`undercut`. `keyway`: `on`, `from`, `at`, `length`, `width`, `depth`, `end`, `cutter_d`, `angle`
(spec/canonical-form.md § Argument order table).

## Versions

`groove` and `keyway` are part-level keywords from format 0.2 (spec/versioning.md): under a
`pardl 0.1` header a statement starting with either is `E0103`. `groove` is **soft**: parts already
name features `groove`, so it is not reserved and may be declared as a name in any version. `keyway`
may not be declared as a name in a `pardl 0.2` file (`E1104`).

## Conformance

`corpus/grv_*` and `corpus/key_*` (corpus/tools/gen_grooves.py): radial grooves outside and inside,
with corner radii and mouth chamfers; an undercut at a shoulder; a face groove; keyseats with round,
square and sled ends, at an angle; a hub keyway; faces used by role; and the errors above. Volumes,
areas and centres of mass come from the profiles in closed form, or by quadrature where the plan meets
a cylinder, and every case is cross-checked against build123d.
