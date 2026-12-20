# Extrude end conditions

Status: **normative** (format 0.2, #16). Decisions: ADR 0038.

Format 0.1 ends an extrusion at a distance, past the whole body (`through_all`), or at a plane parallel
to the profile (`to=<plane>`). This chapter lets an extrusion end at any face, a set distance short of
or past it, at the next face of its body, or at another body.

```
extrude boss from s.c to=housing.side(h.c)                    # up to a curved face
extrude pad  from s.r to=base.cap_end offset=2 mm             # stop 2 mm short (negative: past it)
extrude web  from s.r to_next                                 # up to the next face of the body
extrude cut  from s.r op=subtract reverse to_next             # down to where the material ends
extrude lug  from s.r to_body=roof                            # up to another body
```

## The rays of a profile

A profile lies in a plane with unit normal **n** (spec/kernel.md). The extrusion runs along a unit
direction **d**, which is **n** or **-n** as below. Each point **p** of the profile's region sends the
ray **p** + t **d**, t > 0. An end condition of this chapter gives every point an end, a length
T(**p**) > 0. The extrusion is then the set of points **p** + t **d** with **p** in the region and
0 ≤ t ≤ T(**p**). Its start cap is the profile; its end cap is the set of end points
**p** + T(**p**) **d**, a patch of the end surface, and is still `cap_end` (spec/naming.md); its sides
are the rays of the profile's boundary.

Lengths are compared at the modeling tolerance ε of the part (spec/kernel.md): a ray *meets* a face at
t when t > ε, and a hit at t ≤ ε does not count.

## `to=` a face

`to=` takes a plane (as before) or a face of the body the feature acts on (spec/bodies.md), of any
surface type, or a sheet body, whose faces together are the target (spec/surfaces.md, draft). T(**p**) is the least t at which the ray from **p** meets the face. For a plane, which is
unbounded, it is where the ray meets the plane.

- **Direction.** **d** is **n** when the ray of some point of the profile along **n** meets the
  target, and **-n** otherwise. A plane parallel to the profile is reached as in format 0.1.
- **Reach.** Every point of the profile must have an end: the target must lie across the whole
  profile along **d**. Otherwise the feature is `E5007`, and the message gives roughly the share
  of the profile's area whose rays meet the target.

## `to_next`

The end is the next face of the body the feature acts on. Along a ray, a hit on a face of that body
*enters* the body when **d** points against the face's outward normal there, and *leaves* it when
**d** points along it. A hit where **d** is tangent to the face counts as neither.

- `op=add`: the ray's qualifying hits are those that enter the body. `op=subtract` and
  `op=intersect`: those that leave it.
- A face lies *across* the profile when the ray of every point of the profile has a qualifying hit on
  it. For such a face F, T_F(**p**) is the least t of a qualifying hit of the ray from **p** on F.
- The next face is the face across the profile whose least T_F over the profile is the smallest.
  T(**p**) = T_F(**p**) for it.
- `E5007` when no face lies across the profile, or when two faces have that smallest value (equal
  within ε); the message names the faces it considered.
- **d** is **n**; the flag `reverse` makes it **-n**.

## `to_body=`

`to_body=<body>` ends at another body of the part (spec/bodies.md), with the rule of `to_next` applied to
that body's faces and with the hits that enter it as the qualifying hits, whatever `op=` is. The
extrusion still acts on its own body: it adds to it, or cuts it. `to_body=` naming the body the feature
acts on is `E5001`, and a body that does not exist or has ended is `E3001`. **d** is **n**; `reverse`
makes it **-n**.

## `offset=`

`offset=<length>` goes with `to=`, `to_next` and `to_body=`. The end surface is moved by the length
against the direction **d**: T(**p**) becomes T(**p**) - offset. A positive offset stops short of the
target, and a negative one goes past it. The move is a translation along **d**, not a parallel surface
of the face. The target or the next face is found first, without the offset. Every T(**p**) - offset
must still be greater than ε; otherwise the feature is `E5007`.

## Combinations

| Argument | Goes with |
| --- | --- |
| `distance=`, `through_all`, `to=`, `to_next`, `to_body=` | exactly one of them (`E5001`) |
| `symmetric`, `distance2=` | `distance=` (and `symmetric` with `through_all`), as before; not with the end conditions of this chapter (`E5001`) |
| `offset=` | `to=`, `to_next`, `to_body=` (`E5001` otherwise) |
| `reverse` | `to_next`, `to_body=` (`E5001` otherwise) |
| `draft=` | `distance=`, or `to=` a plane parallel to the profile; with a face, `to_next` or `to_body=` it is `E5003` |
| `op=`, `body=`, `new_body=` | all |

`to=` a face, `to_next` and `to_body=` need a body to act on: on a part's first solid feature they are
`E5006`.

## Versions

`to_next`, `to_body=`, `offset=` and `reverse` are arguments from format 0.2. Under a `pardl 0.1`
header they are `E5001`, and `to=` there takes only a plane parallel to the profile (`E5001`
otherwise, as in format 0.1).

## Conformance

`corpus/ext_*` (corpus/tools/gen_end_conditions.py). The valid cases end at a cylinder, closed form,
with and without an offset, at the next face for both adding and cutting, and at another body.
