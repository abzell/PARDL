# Values and units

Status: **normative** (format 0.1). Source requirements: 4.4.

## Dimensions

A value has a dimension: integer exponents of **length**, **mass** and **angle**, and (format 0.2,
§ Units for material properties) **time** and **temperature**. Angle is a
dimension of its own, so `30 deg` and a bare `30` can never be mixed. A value with all exponents
zero is *dimensionless* (counts, ratios).

## Units

| Unit | Dimension | Canonical factor |
| --- | --- | --- |
| `mm` | length | 1 mm |
| `cm` | length | 10 mm |
| `m` | length | 1000 mm |
| `in` | length | 25.4 mm |
| `ft` | length | 304.8 mm |
| `um` | length (format 0.2, draft, spec/pmi.md) | 0.001 mm |
| `uin` | length (format 0.2, draft, spec/pmi.md) | 0.0000254 mm |
| `deg` | angle | pi/180 rad |
| `rad` | angle | 1 rad |
| `kg` | mass | 1 kg |
| `g` | mass | 0.001 kg |
| `lb` | mass | 0.45359237 kg |

### Units for material properties

Status: **normative** (format 0.2, #10; spec/materials.md). Temperature is a temperature *difference*:
there is no unit with an offset (no degrees Celsius or Fahrenheit), so `K` is the only one.

| Unit | Dimension | Canonical factor |
| --- | --- | --- |
| `s` | time | 1 s |
| `K` | temperature | 1 K |
| `N` | force (mass · length / time^2) | 1000 kg·mm/s^2 |
| `kN` | force | 1e6 kg·mm/s^2 |
| `Pa` | pressure (force / length^2) | 0.001 kg/(mm·s^2) |
| `kPa` | pressure | 1 kg/(mm·s^2) |
| `MPa` | pressure | 1000 kg/(mm·s^2) |
| `GPa` | pressure | 1e6 kg/(mm·s^2) |
| `psi` | pressure | 6.894757293168361 kg/(mm·s^2) (6894.757293168361 Pa) |
| `ksi` | pressure | 6894.757293168361 kg/(mm·s^2) |
| `J` | energy (force · length) | 1e6 kg·mm^2/s^2 |
| `W` | power (energy / time) | 1e6 kg·mm^2/s^3 |

`psi` is the pound-force (0.45359237 kg × 9.80665 m/s^2) per square inch (25.4 mm)^2, and `ksi` 1000
psi; the factors above are those quotients, rounded to the nearest binary64 number. A unit term may
have a negative exponent (`K^-1`, spec/lexical.md): a coefficient of thermal expansion is
`12e-6 K^-1`, a conductivity `53.3 W/m/K`.

Composite units are built with `*`, `/` and `^` (integer exponent) with no whitespace around the
operators (see [lexical.md](lexical.md)): `kg/m^3`, `g/cm^3`. Each operator applies to the term that
follows it, left to right. The dimension of `kg/m^3` is mass per length cubed, called *density*.

## Canonical storage

All quantities are stored and computed in **millimetres, kilograms and radians**, and seconds and
kelvins (format 0.2). A literal is
converted once, by multiplying by the factor above. A dimensionless number is stored as written.
Display units in messages are mm, degrees, kg and kg/m^3, and MPa for a pressure.

## Rules

- Every length, angle, mass and density literal carries a unit. A bare number is dimensionless.
- `+`, `-`, comparisons, `min`, `max` need operands of equal dimension; otherwise `E2201`.
- `*` adds and `/` subtracts exponents. Exponents outside the range -128..127 are `E2204`.
- A result must be finite; overflow, `NaN` and division by zero are `E2205`.
- The modeling tolerance is declared with `tolerance <length>` and defaults to `1e-6 mm`. It must be
  a positive length (`E2302`) and may be declared once (`E2303`).
- A material's density, `material "name" density=<density>`, must be a positive density (`E2305`);
  the other material properties are in spec/materials.md.

## Determinism

Arithmetic uses IEEE 754 binary64 with no fused operations; integer powers are exact repeated
multiplication. Implementations should evaluate `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`
and non-integer powers with a portable math library rather than the platform's C library, so that one
implementation gives bit-identical values on every platform (determinism tier T1, spec/kernel.md).
Different implementations must agree within the T2 tolerances.
