# Threads

Status: **draft** (format 0.2, #18, #145). Decisions: ADR 0042, ADR 0054.

Format 0.1 knows threads only on tapped holes (spec/features.md). This chapter adds a thread on any
cylindrical or conical face, outside (a rod, a stud, a pipe end) or inside (a bore, a port), and makes
the table of thread designations part of the format. A thread is given either by a **designation**
from that table (`spec=`, § Designations) or **by its profile and dimensions** (`form=`, § Threads by
profile), for the threads the table does not hold: trapezoidal, ACME and buttress threads, special
pitches, multi-start and in-house threads.

```
thread rod_end on=rod.side(s.c2) spec="M24x2" length=30 mm from=rod.cap_end class="6g"
thread port_t  on=port.wall spec="3/4-16 UNF" length=14 mm from=block.cap_end class="2B"
thread stud    on=stud.side(s.c1) spec="G1/2" length=full hand=left
thread inlet   on=nipple.side(s.taper) spec="1/2-14 NPT" length=full
thread screw   on=bolt.side(s.c) spec="M10" length=20 mm from=bolt.cap_end modeled
thread lead    on=screw.side(s.c) form=trapezoidal_30 d=20 mm pitch=4 mm length=120 mm from=screw.cap_end label="Tr20x4" modeled
thread fine    on=pin.side(p.c) form=iso_60 d=12 mm pitch=0.5 mm length=10 mm from=pin.cap_end label="M12x0.5"
thread plug    on=plug.side(c.k) form=iso_60 d=21.3 mm tpi=14 taper=0.0625 gauge=8 mm length=full label="special 1/2-14"
```

A thread is **cosmetic** by default: it does not change the solid. Its result is the body as it was,
with the same faces and the same names, and the thread is part data, listed with the part (§ Result)
so that drawings, PMI and checks can show and use it. With the flag `modeled` the thread's form is
cut into the solid as well (§ Modeled threads).

## Arguments

| Argument | Value |
| --- | --- |
| `on=` | one face: cylindrical for a parallel thread, conical for a tapered one (§ Designations); `E5002` otherwise (a face of the other kind, a plane, an edge, or several faces) |
| `spec=` | a designation from the table (§ Designations); one the table does not have is `E2501` |
| `form=`, `d=`, `pitch=` or `tpi=`, `taper=`, `gauge=`, `starts=`, `label=` | the thread by its profile and dimensions, instead of `spec=` (§ Threads by profile) |
| `length=` | a length, or `full` |
| `from=` | a planar face normal to the face's axis, or a circular edge on that axis: where the thread starts (`E5002` for anything else) |
| `class=` | optional: the tolerance class (§ Classes) |
| `hand=` | optional: `right` (the default) or `left`; another value is `E2501` |
| flag `modeled` | optional: the form is cut into the solid (§ Modeled threads) |

`on=` and `length=` are required, and exactly one of `spec=` and `form=` (`E5001` otherwise: neither,
or both).

**Outside or inside.** The face's outward normal (spec/kernel.md) points away from the axis on a
rod and toward it in a bore: the thread is `external` in the first case and `internal` in the second.
A designation made for one side only (§ Designations) on a face of the other side is `E5001`; a thread
by profile fits either side.

**The axis.** The face's axis, oriented so that its first nonzero component (x, then y, then z) is
positive, measures positions along the face; the face's extent is the interval of positions its
boundary covers.

**Where it runs.** The plane of `from=` (the face's plane, or the plane of the edge's circle) meets the
axis at the thread's start S. S must be at one end of the face's extent, within ε (`E5001` otherwise,
naming the face's ends). The thread runs from S along the axis into the face, its direction `a` the
unit vector along the axis from that end toward the other. With `length=<L>`, 0 < L ≤ the face's
extent, within ε (`E5001` otherwise). With `length=full` the thread covers the whole face and `from=`
may be left out: S is then the lower end of the extent for a parallel thread, and for a tapered one
the end where a thread of its side starts (§ Tapered threads). `from=` is required with a length
(`E5001`).

**The diameter.** The face's diameter D (for a cone, its diameter at the gauge plane, § Tapered
threads) should lie between the thread's basic diameters: for an external thread between the pitch
diameter d2 and the major diameter d, for an internal thread between the minor diameter d1 and d2,
each within ε. Outside that range a cosmetic thread is still listed and `W5009` names the face's
diameter and the range; a modeled thread is `E5001`.

## Designations

`spec/tables/threads.toml` is part of the format. It has a `version` (an integer) and five tables,
each with the `source` it is taken from. A designation is written exactly as one of these forms
(`"m8"` is not `"M8"`; no spaces but the one before the series):

| Family | Form | Thread | From the table |
| --- | --- | --- | --- |
| `metric` (ISO metric) | `M<size>` (coarse pitch) or `M<size>x<pitch>` | parallel, both sides | `metric."M<size>"`: `coarse` and the `fine` pitches (mm); the pitch must be one of them. The major diameter d is the size in mm. |
| `unified` (UNC, UNF, UNEF) | `<size>-<tpi> UNC`, `UNF` or `UNEF`, size `#4` to `#10` or a fraction (`1/4`, `1-1/2`) | parallel, both sides | `unified."<size>"`: `d_in` (the major diameter in inches) and the threads per inch of each series; `<tpi>` must be that of the series. d = 25.4 `d_in`, P = 25.4 / tpi. |
| `pipe` (G, ISO 228) | `G<size>` (`G1/8`, `G1-1/2`) | parallel, both sides | `pipe."G<size>"`: `d` (the major diameter, mm) and `tpi`; P = 25.4 / tpi. |
| `npt` (ASME B1.20.1) | `<size>-<tpi> NPT` (`1/2-14 NPT`, `1-1/4-11.5 NPT`) | tapered, both sides | `npt."<size>"`: `D_in` (the pipe's outside diameter, inches), `tpi`, and `L1_in` (the hand-tight engagement, inches); `<tpi>` must be the table's. P = 25.4 / tpi. |
| `iso7` (ISO 7-1) | `R<size>` (external, tapered), `Rc<size>` (internal, tapered), `Rp<size>` (internal, parallel) | as the form says | `iso7."<size>"`: `d` (the major diameter at the gauge plane, mm), `tpi`, and `gauge_length` (mm); P = 25.4 / tpi. |

Each family has the profile of its standard (§ Profiles), which gives the basic diameters from the
pitch P and the major diameter d (for a tapered thread, at the gauge plane):

| Family | Profile |
| --- | --- |
| `metric`, `unified` | `iso_60` |
| `pipe`, `iso7` | `whitworth_55` |
| `npt` | `npt_60` |

For `npt` the table gives the pitch diameter rather than d: in inches, the pitch diameter at the small
end of the external thread is E0 = D − (0.05 D + 1.1) / tpi, D = `D_in`, and at the gauge plane
E1 = E0 + `L1_in` / 16. In mm, d2 = 25.4 E1, and d = d2 + 0.8 P, d1 = d2 − 0.8 P by the profile.

A designation the table does not have, or a pitch or tpi the table does not list for that size and
series, is `E2501`, and the message lists the size's pitches or the table's sizes.

Tapped holes (spec/features.md) read the same table for the coarse pitch of `thread="M<size>"`; their
other rules are unchanged.

## Profiles

A profile fixes the shape of the thread in a half-plane bounded by the axis, from the pitch P and the
major diameter d alone: its basic diameters d2 (pitch) and d1 (minor), and its **basic profile**, the
outline of the external thread's teeth, periodic along the axis with period P, between ρ = d1/2 and
ρ = d/2 (ρ is the distance from the axis). New profiles are added to the format by formula, never by
table rows. `form=` names one:

- **`iso_60`** (ISO 68-1, ASME B1.1; the `metric` and `unified` families): d2 = d − (3√3/8) P,
  d1 = d − (5√3/8) P. Straight flanks at 30 deg to the normal of the axis; the tooth has a flat crest
  P/8 wide on ρ = d/2, and the space between two teeth a flat root P/4 wide on ρ = d1/2.
- **`whitworth_55`** (ISO 228-1, ISO 7-1; the `pipe` and `iso7` families): the sharp V has the height
  H = P / (2 tan 27.5 deg), the basic height is h = 2H/3, and d2 = d − h, d1 = d − 2h (the standards
  print H = 0.960491 P and h = 0.640327 P, these values rounded). Straight flanks at 27.5 deg to the
  normal of the axis, on the sharp V; crest and root are arcs tangent to both flanks that touch
  ρ = d/2 and ρ = d1/2, the truncations H/6 of the V. Their radius is
  r = (H/6) / (1/sin 27.5 deg − 1), printed as 0.137329 P.
- **Flat crests and roots.** The other profiles have straight flanks and flat crests and roots of
  equal width, so the pitch line lies halfway up the basic height h: d2 = d − h, d1 = d − 2h. The
  flank on the side of `flank_start` (§ Modeled threads) makes the angle β1 with the normal of the
  axis, the other flank β2; at ρ the space between two teeth is
  P/2 + (ρ − d2/2)(tan β1 + tan β2) wide, and the crest and the root are each
  P/2 − (h/2)(tan β1 + tan β2) wide.

  | Profile | Standard | β1 | β2 | h | Crest and root |
  | --- | --- | --- | --- | --- | --- |
  | `npt_60` | ASME B1.20.1 (the `npt` family) | 30 deg | 30 deg | 0.8 P | 0.0381 P |
  | `trapezoidal_30` | ISO 2904 (Tr) | 15 deg | 15 deg | 0.5 P | 0.3660 P |
  | `acme_29` | ASME B1.5 (ACME) | 14.5 deg | 14.5 deg | 0.5 P | 0.3707 P |
  | `stub_acme_29` | ASME B1.8 (Stub ACME) | 14.5 deg | 14.5 deg | 0.3 P | 0.4224 P |
  | `buttress_45_7` | ASME B1.9 (buttress) | 45 deg | 7 deg | 0.6 P | 0.1632 P |

  The last column is rounded; the formula above defines it. These are the standards' basic profiles:
  the clearances and root radii of their design profiles belong to the tolerance class, which a
  thread by profile carries as text (§ Classes). The 7 deg flank of `buttress_45_7` is the load
  flank, `flank_end` on either side: an external and an internal thread that mate, each starting
  where the other enters, bear on their load flanks.

## Threads by profile

A thread the table does not hold is given by its profile and dimensions, with `form=` in place of
`spec=`:

| Argument | Value |
| --- | --- |
| `form=` | a profile (§ Profiles); another name is `E2501` |
| `d=` | the major diameter, a length greater than 0; for a tapered thread at the gauge plane |
| `pitch=` or `tpi=` | the pitch P, a length greater than 0, or the threads per inch, a number greater than 0 (P = 25.4 / tpi mm); one of them, not both |
| `taper=` | optional: a number greater than 0 and less than 1, the change of diameter per length (`taper=0.0625`, or `taper=1 / 16`, for 1:16); the thread is then tapered (§ Tapered threads). Without it the thread is parallel |
| `gauge=` | optional, only with `taper=`: the distance g ≥ 0 of the gauge plane from the start S along `a` (§ Tapered threads), default 0 |
| `starts=` | optional: the number of starts n, an integer of at least 1, default 1; the lead is n P (§ Modeled threads) |
| `label=` | a string, not empty: the thread's designation, which the result, PMI and drawings show |

With `form=`, the arguments `d=`, a pitch and `label=` are required. A missing one; any of `d=`,
`pitch=`, `tpi=`, `taper=`, `gauge=`, `starts=` and `label=` with `spec=`; `gauge=` without `taper=`;
both `pitch=` and `tpi=`; and a value outside its rule are `E5001`. A profile whose minor diameter d1 is not greater than 0 does not fit
its pitch and diameter: `E5001`, naming d1.

The thread's d, P and profile give d2 and d1 (§ Profiles). The rest of this chapter applies to both
ways of giving a thread: the face, the start and the length, the diameter range and `W5009`, modeled
threads, the result and connectors. A thread by profile has no family: it fits either side, its
class is free text (§ Classes), and `label=` is not checked against the other arguments.

## Tapered threads

An `npt` thread, the `R` and `Rc` threads of `iso7` and a thread by profile with `taper=` are
**tapered**: their diameters change by T times the distance along the axis, T the thread's taper:
1/16 for the designations (a taper of 1:16 on the diameter), `taper=` for a thread by profile. They go
on a conical face (a cylinder is `E5002`), whose taper, `2 tan` of its half angle, should be T within
1e-4; otherwise `W5009` names the face's taper and T.

An external tapered thread starts at the face's small end, and an internal one at its large end, where
the mating thread enters; a start at the other end is `E5001`. The **gauge plane** is normal to the
axis, at the distance g from S along `a`:

| Thread | g |
| --- | --- |
| `npt`, external | 25.4 `L1_in` |
| `R` | `gauge_length` |
| `npt` internal, `Rc` | 0: the plane of the start |
| by profile | `gauge=` (0 if left out), on either side |

The diameters of § Designations and § Threads by profile are those at the gauge plane. At the distance
t from S the thread's diameters differ from them by T (t − g): larger with t for an external thread,
smaller for an internal one. D is the face's diameter at the gauge plane (where the gauge plane lies
beyond the face, the diameter of the face's cone there).

## Classes

`class=` is a string checked against the family and the side; a class that does not fit is `E5001`:

- `metric`: one or two tolerance classes, each a grade digit 3 to 9 and a position letter, lowercase
  (`e`, `f`, `g`, `h`) for an external thread and uppercase (`G`, `H`) for an internal one: `"6g"`,
  `"4h6h"`, `"6H"`, `"5H6H"`;
- `unified`: `"1A"`, `"2A"`, `"3A"` external, `"1B"`, `"2B"`, `"3B"` internal;
- `pipe`: `"A"` or `"B"` external; an internal G thread has one class and takes no `class=`;
- `npt` and `iso7`: one tolerance each; they take no `class=`.

A thread by profile takes any `class=` string, not empty, and carries it into the result and the PMI
unchecked: the classes of trapezoidal, ACME and buttress threads (`"7e"`, `"2G"`, `"3C"`) and of
special threads follow their own standards or drawings.

## Modeled threads

With `modeled`, the thread's form is cut into the body along the thread's length. A tapered thread is
always cosmetic (`modeled` on one is `E5001`): its standards fix the form at the gauge plane, and the
mating parts seal on the taper, which a cosmetic thread shows.

**The basic profile.** In a half-plane bounded by the axis, a point has the coordinates ρ (its
distance from the axis) and ζ (its position along `a`, from S). The thread's profile (§ Profiles:
`iso_60` for `metric` and `unified`, `whitworth_55` for `pipe` and `Rp`, or `form=`) is periodic in ζ
with period P and lies in the band d1/2 ≤ ρ ≤ d/2.

The **space** is what the thread removes from the band. For an external thread it is the space
between two teeth of the basic profile, its root on ρ = d1/2. For an internal thread it is the shape
of one tooth of that profile, its crest on ρ = d/2: the root of the internal thread. Either way the
middle of the root lies at ζ = 0 and at every multiple of P, and the flank of the space at ζ > 0
(`flank_start`, below) makes the angle β1 of § Profiles with the normal of the axis, the one at ζ < 0
the angle β2; for an internal thread of an asymmetric profile the space is therefore the mirror image
of a tooth, so that mating threads bear on the same flanks.

**The helix.** Let `x` be the direction from the axis by the hole-frame rule for `a`
(spec/features.md § Connectors) and `y = a × x`; a point's angle θ about `a` is measured from `x`
toward `y`. With `h = +1` for a right-hand thread and `−1` for a left-hand one, and the lead λ = n P
(n the number of starts, 1 for a designation), the thread removes from the body every point with
0 ≤ ζ ≤ L whose profile coordinates (ρ, ζ − h λ θ / 2π), the second taken modulo P, lie in the space.
The space moves along the axis by λ per turn, counter-clockwise seen from the tip of `a` for a
right-hand thread: a screw motion, as a profile follows a helix in spec/curves.md § Sweeping along a
curve. With n starts the region is n such helical grooves, each turned by 360/n deg from the last.

The region removed is exact: its flanks and roots are helicoidal surfaces. An implementation
represents it within ε. Where the body fills the band along the thread, the region's volume is
`(L / P) ∫ 2π ρ w(ρ) dρ`, w(ρ) the width of the space at ρ, whatever the number of starts, and its area
follows from the same screw motion; the conformance cases use these. A thread that would remove the
whole body, or split it, is `E5004`.

**Names.** The faces the thread makes take these roles:

- `root`: the space's root;
- `flank_start` and `flank_end`: the flanks whose outward normals point toward S and away from it;
- `crest_start` and `crest_end`: the arcs of a Whitworth crest that the face's diameter leaves, on
  the side of `flank_start` and of `flank_end`;
- `end`: the planar face where the thread stops inside the face, at ζ = L. There is none when the
  thread reaches the face's other end.

What is left of the face `on=` keeps its ID, as do the faces the thread cuts through, such as the
cap at the start.

## Result

Each thread is listed with the part (in the manifest, as tapped holes are, and in the conformance
reply) by its name:

| Key | Value |
| --- | --- |
| `designation` | the `spec=` string, or the `label=` string of a thread by profile |
| `family` | `metric`, `unified`, `pipe`, `npt` or `iso7`; `null` for a thread by profile |
| `form` | the profile (§ Profiles): the family's, or `form=` |
| `kind` | `external` or `internal` |
| `major_diameter_mm`, `pitch_diameter_mm`, `minor_diameter_mm`, `pitch_mm` | d, d2, d1, P (for a tapered thread, at the gauge plane) |
| `starts` | the number of starts: 1 for a designation, `starts=` for a thread by profile |
| `length_mm` | the thread's length (the face's extent for `full`) |
| `start_mm`, `axis` | S and `a` |
| `taper` | the change of diameter per length T: `0` for a parallel thread, `0.0625` for a tapered designation, `taper=` for a thread by profile |
| `gauge_mm` | the point where the gauge plane meets the axis; `null` for a parallel thread |
| `class` | the `class=` string, or `null` |
| `hand` | `right` or `left` |
| `modeled` | `true` or `false` |

A cosmetic thread changes nothing in the body: the feature's result has the same faces, edges and
names as the body before it, and later features see the same body. A modeled thread's result is the
cut body, and later features see that.

A thread's name is in the part's name scope (`E2101`). It names the faces of a modeled thread by the
roles above; any other reference to it, or another role, is `E5002`. A connector may be built from a
thread (spec/features.md § Connectors): origin at S, z = −`a` (out of the thread at its start), x by
the hole-frame rule.

## Canonical form

`thread`: `on`, `spec`, `form`, `d`, `pitch`, `tpi`, `taper`, `gauge`, `starts`, `length`, `from`,
`class`, `hand`, `label`, then the flag `modeled` (spec/canonical-form.md § Argument order table).

## Versions

`thread` is a part-level keyword from format 0.2 (spec/versioning.md): under a `pardl 0.1` header a
statement starting with it is `E0103`. It is a **soft** keyword: parts already name parameters
`thread` (the designation of a tapped hole), so it is not reserved and may be declared as a name in
any version; it starts a statement only where a statement starts.

## Conformance

`corpus/thr_*` (corpus/tools/gen_threads.py): cosmetic metric, Unified and G threads on rods and in
bores; NPT, R and Rc threads on cones, outside and inside; an Rp thread; a connector at a thread's
start; modeled metric, Unified and G threads, outside and inside, of both hands; a diameter outside
the range (`W5009`); threads by profile: an `iso_60` thread equal to a designated one, modeled
trapezoidal, ACME, stub ACME and buttress threads, multi-start threads, a tapered thread of another
taper and its `W5009`; and the errors above. The geometry of a cosmetic case is that of the body
without the thread. A modeled case takes its volume, area and centre of mass from the screw motion of
the profile, worked out by quadrature, and for the profiles with straight flanks also in closed form.
Every case is cross-checked against build123d, and the thread data comes from the table and the
formulas above.
