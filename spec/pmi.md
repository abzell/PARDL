# Product and manufacturing information (PMI)

Status: **draft** (format 0.2, #56). Decisions: ADR 0049.

PMI is what a part needs besides its shape to be made and inspected: tolerances, datums, geometric
tolerances, surface finish and notes. In PARDL it lives in the part file, in one `pmi` block, and every
item is attached to the part's geometry through persistent names (spec/naming.md), never through a
kernel's numbering. Because the attachments re-resolve on every regeneration, a parameter change
keeps every item on its faces, or stops with an error that names the item.

```
part plate "Mounting plate" {
  ...
  hole bolts on=base.cap_end at=[(10 mm, 10 mm), (70 mm, 10 mm)] d=6.6 mm end=through_all
  connector seat origin=base.cap_start z=-Z

  pmi standard=iso_1101_2017 {
    note burrs text="Remove all burrs and sharp edges"
    note top text="Machined after welding" on=base.cap_end
    note holes text="Drilled together with the frame" on=bolts
    note datum text="Inspection origin" on=seat
  }
}
```

## The block

`pmi standard=<standard> { <items> }` is a statement of a part. A part has at most one (`E7002`); it may
stand anywhere in the part's body, and the canonical form does not move it.

`standard=` is required (`E7001`) and names the system the PMI is written in:

| Value | System |
| --- | --- |
| `asme_y14_5_2018` | ASME Y14.5-2018 and the ASME standards it builds on |
| `iso_1101_2017` | ISO 1101:2017 and the ISO GPS standards it builds on (ISO 8015, ISO 5459, ISO 14405-1) |

Any other value is `E2501`. The standard decides the rules on which the two systems differ; each
section of this chapter names them where they apply.

The block is evaluated **after the last feature and after the connectors**, once for each
configuration that is built, wherever it stands in the part. Its expressions may use the part's
parameters (with the configuration's values) and its references may name any feature, tag, datum or
connector of the part.

## Items

Every item is one line inside the block: `<kind> <name> <arguments>`.

- `<name>` is an identifier, unique within the block (`E7004`). Item names have a scope of their own:
  they do not clash with the part's names (a parameter, a feature or a connector may have the same
  name) and expressions cannot refer to them.
- Every argument an item kind does not take, a missing required argument, an argument given twice and a
  flag where a value is needed are `E7001`.
- A word that is not an item kind is `E1201`. An implementation that does not implement a kind of a
  draft section reports the item as `E0001`, as for any statement of a draft chapter.

| Kind | Arguments | Section |
| --- | --- | --- |
| `note` | `text=`, optional `on=` | § Notes |

## Targets

`on=` attaches an item to the part's geometry. Each kind says which of these forms it accepts; a form
it does not accept is `E7003`.

| `on=` | Denotes |
| --- | --- |
| omitted | the whole part |
| a face reference: a semantic ID, a tag or a query (spec/naming.md), or a list of them | **faces** |
| a `hole`, or a pattern or mirror of one (also nested), or a list of them | **features of size**: one for each position of each hole, and for each copy |
| a connector (spec/features.md § Connectors), or a list of them | **frames** |

- **Faces.** Each reference denotes the faces it resolves to: a query all the faces it selects (at
  least one; it may select several), a face split into pieces (spec/naming.md § What later features do
  to IDs) without an ordinal all of its pieces, and with an ordinal that piece. A reference to an edge
  or a vertex is `E3005`; one that does not resolve fails as any reference does (`E3001` to `E3004`).
- **Features of size.** A hole with one position is one feature, a hole with several positions one per
  position, and a pattern or mirror one per instance and position that it makes (instances it skips
  are not there). They come in the order connectors number them (spec/features.md § Connectors): a
  pattern's instances in its order, a mirror's original before its copy, a hole's positions in the
  order written. Each feature is the hole's `wall` at that position (all its pieces, if later features
  split it). A feature that is not a hole, a pattern of one or a mirror of one is `E7003`.
- **Frames.** A connector name as connectors are named: `seat`, `bolts.p2`, `row.i3`. A name that is not
  a connector of the part is `E3001`.
- **Lists.** A list must hold references of one form (`E7003` for a mix of faces, holes and
  connectors). The targets keep the order of the list, each reference expanded in its own order. A face,
  feature or connector that the list names twice (also through a tag, a query or a pattern) is `E7005`.

### Names of targets

A tool reports a target by the persistent names of what it resolved to, so that two tools can compare
them: faces as spec/conformance.md § Names writes them (the semantic ID, with its ordinal where several
faces carry it: `base.cap_end#2`; aliases are not used), a feature of size as the list of its faces, a
frame by the connector's name. A tag or a query is never reported as written: `on=top`, where
`tag top = base.cap_end`, is the face `base.cap_end`.

### Configurations

An item whose `on=` names a feature that the configuration suppresses (by its `suppress` list or a
feature's `suppress if`), directly, through a tag, or through a pattern or mirror of it, or a
connector that is suppressed (spec/features.md § Connectors), is suppressed with it: it is left out of
that configuration's PMI and reported with the information `I7001`, not an error.

### Robustness

Targets are resolved again on every regeneration. A parameter change that keeps the topology keeps
every target on the same names (the conformance cases sweep parameters and compare the PMI of every
parameter set); a change after which a target no longer resolves stops with the reference's error, at
the item.

## Notes

```
note burrs  text="Remove all burrs and sharp edges"
note hard   text=hardness on=pin.wall
note pocket text="Leave as cast" on=[cast.side(s.r.left), cast.side(s.r.right)]
```

A note is text attached to the whole part, to faces, to features of size or to frames (every form of
§ Targets). `text=` is a string literal or a string parameter, not empty (`E7001`; a value of another
type is `E2202`). The text is reported as written, after the string's escapes are read
(spec/lexical.md).

## Grammar (draft)

```
pmi_decl  = "pmi" , { named_arg } , "{" , { pmi_item } , "}" ;   (* a part_item *)
pmi_item  = pmi_kind , IDENT , { arg } ;
pmi_kind  = "note" ;
```

`pmi` is a keyword of format 0.2 (spec/versioning.md); the item kinds are keywords only inside the
block.

## Canonical form

The block is written like a sketch: `pmi standard=<standard> {`, one item per line indented one
level more, and `}`. Items keep their order. The arguments of an item follow the order of its kind:

| Item | Order |
| --- | --- |
| `note` | text, on |

## Diagnostics

| Code | Meaning |
| --- | --- |
| `E7001` | an invalid PMI argument: unknown, missing, given twice, a flag where a value is needed, or a value outside its rule (the message names the rule) |
| `E7002` | a part with more than one `pmi` block |
| `E7003` | a target of a form the item does not accept, a list that mixes forms, or a feature that is not a hole or a pattern or mirror of one |
| `E7004` | a PMI item name used twice in the block |
| `E7005` | an item's targets name the same face, feature of size or connector twice |
| `I7001` | a PMI item is suppressed with the feature or connector it refers to (information) |

## Versions

`pmi` is a keyword from format 0.2; under a `pardl 0.1` header it stays a reserved word
(spec/reserved.md, `E0001`). The units `um` and `uin` are format 0.2 (spec/units.md).

## Conformance

The cases `corpus/pmi_*` give every target form with the names it must resolve to, the PMI of each
configuration and of each parameter set of a sweep, and one case per diagnostic.
