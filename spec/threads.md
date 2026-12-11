# Cosmetic threads

Status: **draft** (format 0.2, #18). Decisions: ADR 0042.

Format 0.1 knows threads only on tapped holes (spec/features.md). This chapter adds a thread on any
cylindrical face, outside (a rod, a stud) or inside (a bore, a port), and makes the table of thread
designations part of the format.

```
thread rod_end on=rod.side(s.c2) spec="M24x2" length=30 mm from=rod.cap_end class="6g"
thread port_t  on=port.wall spec="3/4-16 UNF" length=14 mm from=block.cap_end class="2B"
thread stud    on=stud.side(s.c1) spec="G1/2" length=full hand=left
```

A thread is **cosmetic**: it does not change the solid. Its result is the body as it was, with the
same faces and the same names, and the thread is part data, listed with the part (§ Result) so that
drawings, PMI and checks can show and use it.

## Arguments

| Argument | Value |
| --- | --- |
| `on=` | one cylindrical face (`E5002` otherwise: a face of another kind, an edge, or several faces) |
| `spec=` | a designation from the table (§ Designations); one the table does not have is `E2501` |
| `length=` | a length, or `full` |
| `from=` | a planar face normal to the cylinder's axis, or a circular edge on the cylinder's axis: where the thread starts (`E5002` for anything else) |
| `class=` | optional: the tolerance class (§ Classes) |
| `hand=` | optional: `right` (the default) or `left`; another value is `E2501` |

`on=`, `spec=` and `length=` are required (`E5001` otherwise).

**Outside or inside.** The face's outward normal (spec/kernel.md) points away from the axis on a
rod and toward it in a bore: the thread is `external` in the first case and `internal` in the second.

**Where it runs.** The plane of `from=` (the face's plane, or the plane of the edge's circle) meets the
axis at the thread's start S. S must be at one end of the face's extent along the axis, within ε
(`E5001` otherwise, naming the face's ends). The thread runs from S along the axis into the face, its
direction `a` the unit vector along the axis from that end toward the other. With `length=<L>`, 0 < L
≤ the face's extent along the axis, within ε (`E5001` otherwise). With `length=full` the thread covers
the whole face; `from=` may then be left out, and S is the end with the lower coordinate along the
axis oriented so that its first nonzero component (x, then y, then z) is positive. `from=` is required
with a length (`E5001`).

**The diameter.** D, the diameter of the face, should lie between the thread's basic diameters: for
an external thread between the pitch diameter d2 and the major diameter d, for an internal thread
between the minor diameter d1 and d2 (§ Designations), each within ε. Outside that range the thread
is still made and `W5009` names the face's diameter and the range.

## Designations

`spec/tables/threads.toml` is part of the format. It has a `version` (an integer) and three tables, each
with the `source` it is taken from. A designation is written exactly as one of these forms (`"m8"` is
not `"M8"`; no spaces but the one before a Unified series):

| Family | Form | From the table |
| --- | --- | --- |
| `metric` (ISO metric) | `M<size>` (coarse pitch) or `M<size>x<pitch>` | `metric."M<size>"`: `coarse` and the `fine` pitches (mm); the pitch must be one of them. The major diameter d is the size in mm. |
| `unified` (UNC, UNF, UNEF) | `<size>-<tpi> UNC`, `UNF` or `UNEF`, size `#4` to `#10` or a fraction (`1/4`, `1-1/2`) | `unified."<size>"`: `d_in` (the major diameter in inches) and the threads per inch of each series; `<tpi>` must be that of the series. d = 25.4 `d_in`, P = 25.4 / tpi. |
| `pipe` (G, ISO 228) | `G<size>` (`G1/8`, `G1-1/2`) | `pipe."G<size>"`: `d` (the major diameter, mm) and `tpi`; P = 25.4 / tpi. |

The basic diameters follow from d and the pitch P:

- `metric` and `unified` (60 deg profile, ISO 68-1 and ASME B1.1): d2 = d − (3√3/8) P,
  d1 = d − (5√3/8) P;
- `pipe` (55 deg Whitworth profile, ISO 228-1): h = 0.640327 P, d2 = d − h, d1 = d − 2h.

A designation the table does not have, or a pitch or tpi the table does not list for that size and
series, is `E2501`, and the message lists the size's pitches or the nearest sizes.

Tapped holes (spec/features.md) read the same table for the coarse pitch of `thread="M<size>"`; their
other rules are unchanged.

## Classes

`class=` is a string checked against the family and the side; a class that does not fit is `E5001`:

- `metric`: one or two tolerance classes, each a grade digit 3 to 9 and a position letter, lowercase
  (`e`, `f`, `g`, `h`) for an external thread and uppercase (`G`, `H`) for an internal one: `"6g"`,
  `"4h6h"`, `"6H"`, `"5H6H"`;
- `unified`: `"1A"`, `"2A"`, `"3A"` external, `"1B"`, `"2B"`, `"3B"` internal;
- `pipe`: `"A"` or `"B"` external; an internal G thread has one class and takes no `class=`.

## Result

The thread changes nothing in the body: the feature's result has the same faces, edges and names as
the body before it, and later features see the same body. Each thread is listed with the part (in
the manifest, as tapped holes are, and in the conformance reply) by its name:

| Key | Value |
| --- | --- |
| `designation` | the `spec=` string |
| `family` | `metric`, `unified` or `pipe` |
| `kind` | `external` or `internal` |
| `major_diameter_mm`, `pitch_diameter_mm`, `minor_diameter_mm`, `pitch_mm` | d, d2, d1, P |
| `length_mm` | the thread's length (the face's extent for `full`) |
| `start_mm`, `axis` | S and `a` |
| `class` | the `class=` string, or `null` |
| `hand` | `right` or `left` |

A thread's name is in the part's name scope (`E2101`). It names no geometry: a reference to it, or a
`.role` of it, is `E5002`.

## Canonical form

`thread`: `on`, `spec`, `length`, `from`, `class`, `hand` (spec/canonical-form.md § Argument order
table).

## Versions

`thread` is a part-level keyword from format 0.2 (spec/versioning.md): under a `pardl 0.1` header a
statement starting with it is `E0103`. It is a **soft** keyword: parts already name parameters
`thread` (the designation of a tapped hole), so it is not reserved and may be declared as a name in
any version; it starts a statement only where a statement starts.

## Not yet

Tapered threads (NPT, R and Rc of ISO 7), connectors at a thread's start (`connector from=<thread>`),
and **modeled threads** (the flag `modeled`, a thread profile swept along a helix, spec/curves.md) are
not yet part of the format. Tapped holes are not listed among the threads.

## Conformance

`corpus/thr_*` (corpus/tools/gen_threads.py): an external metric thread from a cap, an internal
Unified thread in a hole from an edge, a full-length left-hand G thread, a diameter outside the
range (`W5009`), and the errors above. The geometry of the valid cases is that of the body without
the thread, by closed form, cross-checked against build123d; the thread data comes from the table and
the formulas above.
