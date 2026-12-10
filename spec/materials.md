# Materials

Status: **normative** (format 0.2, #10). Decisions: ADR 0036.

A part's `material` statement names its material and gives its properties: the density that its mass
comes from (spec/features.md § Part metadata, spec/assembly.md § Mass properties), and the
engineering properties a drawing, a bill of materials or a simulation needs. The properties can come
from a **material library**, a TOML file shared by many parts, so that they are written once.

```
part rod "Piston rod, 50 mm" {
  material "AISI 1045" density=7.85 g/cm^3 youngs=205 GPa poisson=0.29
  ...
}

part bracket "Bracket" {
  material "S355" library="lib:std/materials.toml"                  # every property from the library
  ...
}

part plate "Plate" {
  material "S355" library="../materials/shop.toml" yield=345 MPa     # the library, one value replaced
  ...
}
```

## The statement

`material "<name>" { <argument> }`, at most once per part (`E2303`). The name is a string: the
material's designation, shown in a bill of materials (spec/assembly.md § BOM) and, with `library=`,
the key of its entry in the library.

| Argument | Value | Rule |
| --- | --- | --- |
| `library=` | a string: the path of a material library | below |
| `density=` | density (mass / length^3) | positive |
| `youngs=` | pressure: Young's modulus | positive |
| `poisson=` | a number: Poisson's ratio | greater than -1 and less than 0.5 |
| `yield=` | pressure: yield strength (0.2 % proof strength where the material has no yield point) | positive |
| `uts=` | pressure: ultimate tensile strength | positive; not less than `yield` |
| `thermal_expansion=` | 1 / temperature: the linear coefficient of thermal expansion | finite (may be zero or negative) |
| `conductivity=` | power / (length · temperature): thermal conductivity | positive |
| `standard=` | a string: the standard that defines the material (`"EN 10025-2"`) | |
| `finish=` | a string: the surface finish or treatment (`"zinc plated"`) | |

- Format 0.1 has `density=` only: under a `pardl 0.1` header every other argument is unknown
  (`E5001`), and a unit of spec/units.md § Units for material properties or a negative unit exponent
  is `E0103` (requires format 0.2), like a keyword newer than the header (spec/versioning.md).
- Every argument is optional. A value is any expression of the right type (a parameter, or
  arithmetic), evaluated like any other (spec/expressions.md).
- A property with the wrong dimension, outside its rule, or a string where a number is needed (and
  the reverse) is `E2305`, naming the property. An unknown argument or a flag is `E5001`.
- The canonical form writes the arguments in the order of the table (spec/canonical-form.md).
- Properties are stored in the canonical units of spec/units.md: kg/mm^3, kg/(mm·s^2) (pressure),
  1/K, kg·mm/(s^3·K) (conductivity).
- The properties do not change the geometry. `density` gives the part its mass (unless `meta mass`
  overrides it); the others are reported by tools (below) and change nothing else in this
  specification.

## Material libraries

`library="<path>"` names a material library. The path is resolved like the path of a referenced file
(spec/assembly.md § Files and bundles): relative to the directory of the file that holds the
statement, or `lib:<name>/<path>` in a library (spec/library.md); it must stay inside the bundle or the
library. A path that cannot be resolved, or a file that does not exist, is `E6002`.

A material library is a TOML file (TOML 1.0):

```toml
format = "0.2"

[materials."S355"]
standard = "EN 10025-2"
density = "7850 kg/m^3"
youngs = "210 GPa"
poisson = 0.3
yield = "355 MPa"
uts = "470 MPa"
thermal_expansion = "12e-6 K^-1"
conductivity = "53.3 W/m/K"
source = "EN 10025-2:2019 Table 7 (t <= 16 mm); EN 1993-1-1 3.2.6; EN 1993-1-2 3.4.1.3"
```

- `format` is the string `"0.2"`. The table `materials` holds one table per material, keyed by the
  material's name (TOML quoted keys allow any name). Nothing else is allowed at the top level.
- A material's keys are the property names of the statement (not `library`), and `source`.
  - `density`, `youngs`, `yield`, `uts`, `thermal_expansion` and `conductivity` are strings that hold
    one number and its unit as a PARDL literal would write them (`"7850 kg/m^3"`, `"12e-6 K^-1"`):
    no expression, no parameter.
  - `poisson` is a TOML number (integer or float).
  - `standard`, `finish` and `source` are strings. `source` says where the values come from; it is
    for people and changes no result.
  - The rules of the statement's table apply to every value.
- A library that is not valid TOML, lacks `format` or has another one, has an unknown key at any
  level, or a value of the wrong type, unit or range, is `E2307`; the message names the library, the
  material and the key. A library is checked as a whole when a part names it, so a fault in an entry
  the part does not use is reported too.
- A name that is not a material of the library is `E2306`; the message lists the nearest names.
- **Precedence.** The material's properties are its library entry's, then each property argument of
  the statement replaces the value of that property. `standard` and `finish` are replaced the same
  way.

`bundle.lock` lists a material library as a reachable file of every part that names it
(spec/assembly.md § Version lock), and a part's source hash includes its bytes (spec/bundle.md
§ Source hash), so a changed library changes the hash of every part that uses it.

## The standard material library

`library/std/materials.toml`, reached as `lib:std/materials.toml` without declaring `std`
(spec/library.md). It holds common structural steels, steels for machining, stainless steels,
aluminium, brass, cast irons and two engineering plastics. Strengths are the minimum values of the
cited standard where the standard gives them, for the thinnest product range it lists; elastic and
thermal properties are the values the cited design standard uses or typical published values. Every
entry's `source` cites them. The values are for design and exchange, not a substitute for a material
certificate.

## What a tool reports

A tool that reports a part's material gives its name and every property that has a value, in these
units: density in kg/m^3, `youngs`, `yield` and `uts` in MPa, `thermal_expansion` in 1/K,
`conductivity` in W/(m·K), `poisson`, `standard` and `finish` as they are. The conformance corpus
compares them as `material` (corpus/README.md § Materials).
