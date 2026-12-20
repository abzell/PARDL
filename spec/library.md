# Libraries and the standard library

Status: **normative** (format 0.2, #46), except a `.pdlz` archive as a library. Decisions: ADR 0028.

A **library** is a directory of PARDL files that bundles share: standard purchased parts, a company's
catalogue of brackets. A bundle names the libraries it uses in `bundle.toml`; its files reach them
with `lib:` paths (spec/assembly.md § Files and bundles). The **standard library** `std` is a library
published with this specification.

## Declaring libraries

```toml
[libraries]
acme = "../acme-parts"          # a directory, relative to the bundle root
```

- `[libraries]` maps a name to a path. Names are identifiers (spec/lexical.md: lower case letters,
  digits and `_`, not starting with a digit). The path is relative to the bundle root, uses `/`, and
  may lead outside the bundle; it names a directory, the library's **root**. (A `.pdlz` archive as a
  library stays a draft.)
- A library has no `bundle.toml` of its own, or one that is ignored: its files are reached only
  through the bundle that uses it.

## Resolving `lib:` paths

- `lib:<name>/<path>` resolves `<path>` inside the root of the library `<name>`. `<path>` uses `/`;
  `..` is allowed but the resolved path must stay inside the library's root.
- A relative path in a library file resolves from that file's directory and must stay inside the
  same library's root. A `lib:` path in a library file resolves through the `[libraries]` of the
  bundle being built.
- The library `std` need not be declared. If `[libraries]` does not declare `std`, `lib:std/...`
  resolves inside the standard library that the tool ships: the one published with the newest
  format version the tool implements. A bundle that must not follow a tool's update declares `std`
  with a path to a copy of its own.
- An undeclared library (other than `std`), a path that leaves the library root, and a file that does
  not exist are `E6002`, as for any referenced file.
- `bundle.lock` records library files under the keys `lib:<name>/<path>` (spec/assembly.md
  § Version lock), the shipped `std` included, so a tool update that changes a standard part used by
  the bundle shows as `W6003`.

## Standard parts

A part meant for fastener stacks (spec/assembly.md § Fastener stacks) follows these conventions; the
standard library's do, and any library may.

- **Sizes and lengths are configurations.** Every configuration is one purchasable item: a nut or
  washer has one per size, a bolt one per size and length. Configuration names are the size and
  length in lower case, `m8` and `m8x30`; one is `default`.
- **Parameters**, overridden by every configuration:

  | Part | Parameter | Meaning |
  | --- | --- | --- |
  | all | `size` | the size as a string, `"M8"`: what `size=` of a stack matches |
  | all | `d` | the nominal (thread) diameter |
  | bolt, screw | `pitch` | the thread pitch |
  | bolt, screw | `length` | the nominal length: from the bearing face under the head to the tip |
  | washer | `h` | the thickness |
  | nut | `m` | the height |

- **Frames.** The part's z axis is the fastener's axis. A bolt's bearing face (under the head) lies in
  the plane z = 0, the head on the +z side and the shank down to z = -`length`; a washer or nut lies
  between z = 0 and z = `h` (`m`).
- **Connectors:** a bolt has `head_seat` (origin at the centre of the bearing face, z = +Z) and `tip`
  (origin at the tip, z = -Z); a washer and a nut have `seat_a` (the face z = 0, z = -Z) and `seat_b`
  (the opposite face, z = +Z).
- **Metadata:** `meta kind=purchased`, and in every configuration `meta.number` the item's
  designation (`"ISO 4762 M8x30"`).

## The standard library

`library/std/` of the format repository. One file per family, its sizes as configurations; the
geometry is simplified as the families' standards allow (threads are not modelled: the shank is a
cylinder of the nominal diameter), so a standard part's volume and mass are those of the simplified
solid. `docs/library.md` lists the families, the simplifications and the sources of the dimensions,
and `library/std/README.md` the dimension tables.

| File | Family | Sizes |
| --- | --- | --- |
| `iso4762.pdlprt` | socket head cap screw, ISO 4762 | M3 to M24 |
| `iso4017.pdlprt` | hex head screw, ISO 4017 | M5 to M30 |
| `iso4032.pdlprt` | hex nut, ISO 4032 | M3 to M30 |
| `iso7040.pdlprt` | prevailing torque (nylon insert) hex nut, ISO 7040 | M3 to M30 |
| `iso7089.pdlprt` | plain washer, ISO 7089 | M3 to M30 |
| `din127b.pdlprt` | spring lock washer, DIN 127 B | M3 to M30 |

The standard library also has the structural profiles of spec/weldments.md § Profiles
(`profiles.toml`, draft): IPE, HEA, HEB and UPE (EN 10365), equal angles (EN 10056-1), square,
rectangular and circular hollow sections (EN 10219-2, EN 10210-2), W shapes (ASTM A6) and HSS (ASTM
A500), reached as `lib:std/profiles.toml`.

The standard library also has the sheet templates of spec/drawing.md § Standard templates
(`templates/iso_a3.pdldrw` and `templates/ansi_b.pdldrw`, draft).

The standard library is versioned with the format: its families, sizes and dimensions change only
with a format version and a CHANGELOG entry.
