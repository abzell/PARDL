# 0036. Material properties and material libraries

- Status: accepted
- Date: 2026-12-09

## Context

Format 0.1 gives a part's material a name and a density only (spec/features.md § Part metadata), so
its mass can be computed. Drawings, bills of materials and simulations also need the elastic, strength
and thermal properties, the standard that defines the material and its finish (#10). Written on every
part, these values are copied by hand and drift apart; a shop needs one place that holds them.
PARDL's units (spec/units.md) know only length, mass and angle, so a modulus or a conductivity cannot
be written as a quantity yet.

## Options

1. **Where properties live:** (a) on the statement only; (b) in a material library the statement
   names, with arguments on the statement replacing its values; (c) in a library only.
2. **Library format:** (a) a PARDL file of `material` declarations; (b) TOML, as `bundle.toml`.
3. **Values in a library:** (a) numbers in fixed units named by the key (`youngs_mpa = 210000`);
   (b) strings in PARDL literal form (`youngs = "210 GPa"`).
4. **Temperature:** (a) kelvin and degrees Celsius; (b) a temperature difference in kelvin only.
5. **Standard library:** (a) none, every shop writes its own; (b) a small `std` material library with
   cited values.

## Decision

- 1(b). One library serves many parts and a part can still state a value its supplier certifies
  (`yield=345 MPa`). Statement arguments win, property by property, so a library entry is a default,
  never a lock.
- 2(b). A material library is data, not a model: it has no parameters, configurations or geometry,
  and TOML is read by every language and spreadsheet tool a shop uses to keep such tables. A PARDL
  file of declarations would need a new kind of file and a reader for it.
- 3(b). The value says its unit, so a library can be written in the units of the datasheet it copies
  (`"50 ksi"`, `"7.85 g/cm^3"`), and one rule (PARDL's literal syntax and units) checks the statement
  and the library alike. A value that is not a literal (an expression, a parameter) is an error:
  a library is evaluated without a part's scope.
- 4(b). Every property here is per kelvin of difference (expansion, conductivity), where a degree
  Celsius equals a kelvin; an absolute temperature with an offset unit would need affine units, which
  nothing in the format yet needs. `K` is the only temperature unit, and unit exponents may be
  negative (`K^-1`).
- The new units are time and temperature dimensions and the units `s K N kN Pa kPa MPa GPa psi ksi J
  W`, stored in seconds and kelvins beside millimetres, kilograms and radians, so a pressure is stored
  in kg/(mm·s²).
- New codes: `E2306` for a name that is not in the library (with the nearest names) and `E2307` for
  an invalid library. `E2305` covers every property, and a missing library file is `E6002` like any
  other referenced file.
- A material library is a reachable file in `bundle.lock` and its bytes are part of the source hash
  of each part that names it, so a changed library is noticed like a changed part.
- 5(b). `lib:std/materials.toml` holds thirteen common materials: S235, S355, C45 (AISI 1045), 42CrMo4
  (AISI 4140), 1.4301 (304), 1.4401 (316), EN AW-6061-T6, EN AW-7075-T6, CW614N (C36000), PA66,
  POM, EN-GJL-250 and EN-GJS-400-15, each with a `source` that cites its values.

## Consequences

- Units become five-dimensional; tools that kept a three-exponent dimension extend it. Every format
  0.1 literal keeps its value and meaning.
- The corpus compares a part's material as `material` with a relative tolerance (ADR 0034's table
  gains a row); cases `mat_*` (corpus/tools/gen_materials.py) cover units, the standard library, a
  bundle-local library and each code.
- Properties change no geometry and no result of this specification but mass; a tool reports them.
  Later work (stress checks, thermal limits) can use them without a format change.
- Temperature-dependent properties, anisotropic materials and absolute temperatures are left for later
  ADRs.
