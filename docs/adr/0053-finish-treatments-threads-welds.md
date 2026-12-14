# 0053. Surface texture, treatments, flagged notes, threads and welds as PMI

- Status: accepted
- Date: 2026-12-12

## Context

Besides sizes and geometric tolerances, a drawing carries surface texture symbols, heat treatment and
coating requirements, flagged notes, thread callouts and weld symbols (#60). Exports to semantic PMI
(#61) need them as data, not as free text, and two tools must report them alike.

## Options

1. **Surface texture:** (a) a `finish` item with the values of the symbol (Ra, Rz, Rmax, the process
   symbol, the lay, the method, the allowance); (b) a note with the symbol's text.
2. **Part default:** (a) a `finish` without `on=` applies to the faces no other finish names, and a
   face may carry only one finish; (b) finishes may overlap, the last one wins.
3. **Treatments:** (a) a `treatment` item with a fixed list of processes in three groups (through,
   case, coating), hardness with its scale, case depth or coating thickness; (b) notes only.
4. **Threads:** (a) every thread feature and tapped hole is listed in the block's result without an
   item; (b) a `thread` item that repeats the feature.
5. **Welds:** (a) the assembly's weld table is its weld PMI; (b) weld items in a part's block.
6. **Flagged notes:** (a) `flag=` on a note, unique in the block; (b) a separate item kind.

## Decision

- 1(a): the values of a texture symbol are few and fixed by ISO 21920-1 and ASME Y14.36, which write
  the same symbol; as data they can be checked (Rmax not below Rz, an allowance only where material is
  removed) and exported. Values are reported in micrometres, the unit they are written in.
- 2(a): a drawing's "all over except" convention is exactly a default and its exceptions; overlap would
  make the requirement of a face depend on the order of items, so it is an error (`E7021`).
- 3(a): hardness, case depth and coating thickness are inspected values; a fixed list of processes
  makes the group, and with it the allowed values, a rule rather than a convention. `text=` keeps
  what the structure does not hold (a specification, a temperature).
- 4(a): a thread already carries its designation, class and length (spec/threads.md, tapped holes);
  repeating it in an item would let the two disagree.
- 5(a): welds are assembly statements between instances (spec/assembly.md § Welds), and their weld
  table already holds every value of the symbol.
- 6(a): a flag is a property of a note's presentation; its number must be unique for the drawing's list
  (`E7022`).

## Consequences

- `spec/pmi.md` § Notes (`flag=`), § Surface texture, § Treatments, § Threads and § Welds; the codes
  `E7021` and `E7022`; `finish` and `treatment` are item kinds of the block; the block's result gains
  `threads`, and a note `flag`.
- The cases `pmi_finish_rod` (ISO) and `pmi_finish_block` (ASME) and one case per rule from
  `corpus/tools/gen_pmi_finish.py`.
