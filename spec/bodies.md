# Bodies

Status: **normative** (format 0.2, #11 and #12). Decisions: ADR 0037.

A part may hold several solid **bodies**: a tool body that is united with the part later, a body
kept apart for a weldment member or a fixture, the two halves of a split. Each body has a name; solid
features add to a body, detail features change one, and four statements work on bodies as a whole:
`boolean`, `split`, `delete_body` and `move`. A part that never names a body has the one body `main`,
and means exactly what it meant before this chapter.

```
extrude base  from s.outline distance=10 mm                          # body main (the default)
extrude boss  from t.c distance=30 mm new_body=post                   # starts the body post
extrude cap   from u.r distance=5 mm body=post                        # adds to it
boolean join  target=main tools=[post] keep                           # unites; post stays, kept
boolean trim  op=subtract target=main tools=[cutter]                  # cutter is consumed
split   halves body=main plane=mid                                    # halves.above, halves.below
delete_body d body=halves.below
move    m1 body=post translate=(10 mm, 0 mm, 0 mm)
move    m2 body=post rotate=30 deg axis=axis.Z
move    m3 body=post from=csys_a to=csys_b
move    m4 body=post translate=(0 mm, 40 mm, 0 mm) copy=post_copy
```

## Body names

A body is **solid**, or a **sheet**: faces that enclose no volume, made by the statements of
spec/surfaces.md (format 0.2, draft), which say what a sheet takes part in and how it counts in the
part's result.

A body name is an identifier, or for the halves of a split `<split>.above` and `<split>.below`, or
for a weldment member's segment `<member>.<segment>` (format 0.2, spec/weldments.md, draft). Body
names are their own name scope: they appear only as the values of `body=`, `new_body=`, `target=`,
`tools=` and `copy=`, and a body may have the name of a feature without meaning it.

- `main` is the default body. It exists once a feature adds to it: the first solid feature without
  `body=` or `new_body=` starts it, as the first solid feature of a part always did.
- `new_body=<name>` on a solid feature, and `copy=<name>` on `move`, start a body. A name that has
  been given to a body before in the part, `main` included, is `E5001`.
- A body ends when it is consumed by a `boolean`, split or deleted. A reference to a body that does
  not exist, never existed or has ended, is `E3001`; the message says which statement ended it, or
  gives the nearest names of existing bodies.
- **Order.** The bodies of a part are kept in the order in which they were started. A split puts its
  halves where the split body stood, `above` then `below`; a copy is a new body, at the end.

## Which body a feature acts on

| Feature | Body |
| --- | --- |
| solid features (`extrude`, `revolve`, `sweep`, `loft`, `combine`) | `body=<name>` if given; `new_body=<name>` starts a new body with the feature's solid (the feature must add: `E5006` otherwise); neither: `main` |
| detail features (`hole`, `fillet`, `chamfer`, `shell`, `draft`, `rib`) | `body=<name>` if given; otherwise the body that holds the faces and edges they refer to (a `hole` on a datum plane or from a sketch refers to none, and acts on `main`) |
| `linear_pattern`, `circular_pattern`, `mirror` | the body that the feature of `of=` acted on |

`body=` and `new_body=` together are `E5001`. A solid feature with `body=` that adds to a body that
has ended or never existed is `E3001`; with `op=subtract` or `op=intersect` on a body that does not
exist yet it is `E5006`. `through_all` reaches past the whole body the feature acts on (twice its
bounding box diagonal). Every other rule of spec/features.md applies to that body alone: the other
bodies are neither cut nor joined.

## References in several bodies

Semantic IDs (spec/naming.md) are kept by each body for its own faces and edges. One ID can stand in
several bodies: both halves of a split keep the IDs of the faces that were cut, and a tool that is
united and kept leaves its faces in both bodies. A reference is therefore resolved **in one body**:

- in the body that the feature acts on, when it has `body=`, or is a solid feature;
- otherwise, in the one body that holds the names it gives. Where the faces and edges of one detail
  feature lie in different bodies, it is `E3005`; where a name stands in several bodies and the
  feature has no `body=`, it is `E3002`, and the message lists the bodies (the fix: add `body=`).

Sketch planes, `to=` and `plane=` arguments that name a face follow the same rule, without `body=`.

## `boolean`

`boolean <name> op=add|subtract|intersect target=<body> tools=[<body>, ...]`, flag `keep`.

Combines the target with each tool in turn, in the order of `tools=`, by the operation (`add` by
default; the names are those of the solid features' `op=`). The result is the target. The tools are
consumed, unless `keep` is given: then they stay as they were. A target that is also one of the
tools, or a tool named twice, is `E5001`. A result that holds no solid is `E5004`. The faces keep
their IDs (spec/naming.md § What later features do to IDs); a boolean makes no faces of its own.

## `split`

`split <name> body=<body> plane=<plane or planar face>`

Cuts a body in two by a plane: `<name>.above`, on the side the plane's normal points to (a face's
outward normal), and `<name>.below`. The split body ends. Each half may hold several solids. The
faces each half has on the plane are `<name>.cut`; every other face keeps its ID, and a face cut in
two is in both halves under the same ID. A plane that leaves either half without a solid is
`E5004`. `split <name> body=<body> with=<sheet>` cuts by a sheet body instead of a plane
(spec/surfaces.md § Sheets in other features, draft).

## `delete_body`

`delete_body <name> body=<body>`

Removes a body from the part. Its faces are gone; references to them are `E3001`.

## `move`

`move <name> body=<body>` with exactly one of:

| Arguments | Moves the body |
| --- | --- |
| `translate=(x, y, z)` | by the vector |
| `rotate=<angle> axis=<axis>` | about the axis (`axis.Z`, an `axis` feature, or a line of a sketch), right-handed: a positive angle turns counterclockwise seen from the tip of the axis direction looking back at its origin |
| `from=<csys or plane> to=<csys or plane>` | rigidly, so that it stands to `to=` as it stood to `from` |

None of them, or more than one, is `E5001`. A flag or argument of another statement is `E5001` too.
With `copy=<name>` the body stays where it is and the moved copy is a new body. The faces of a moved
body keep their IDs; the faces of a copy are named `<move>.<ID of the original face>`
(`m4.boss.cap_end`), with ordinals counted again in the copy. A move makes no other faces.

## The part's result

The part's result is every body that exists after the last feature, in order. Its mass properties
(volume, area, centre of mass, inertia, spec/kernel.md) are the sums over its bodies: where two bodies
overlap, the overlap counts once for each, as two solids of an assembly would. A tool also reports
them per body. The part's mass is the
density times the total volume (spec/features.md § Part metadata). A part that ends with no body has
no solid, like a part without solid features.

## Versions

`boolean`, `split`, `delete_body` and `move` are keywords from format 0.2 (spec/versioning.md); under a
`pardl 0.1` header a statement that starts with one is `E0103`. `body=` and `new_body=` under a 0.1
header are `E5001`.

## Conformance

`corpus/body_*` (corpus/tools/gen_bodies.py). Cases with several bodies give `bodies` in
`expected.json`: per body, its volume, centre of mass, bounding box and solid count.
