# 0058. Dimensions, annotations, tables and balloons

- Status: accepted
- Date: 2026-12-15

## Context

#80 and #81 ask for a drawing's dimensions, notes, leaders, hole callouts, PMI shown in views, weld
symbols, parts lists, cut lists and weld tables, and balloons, after ISO 129-1, ISO 1101, ISO 6433,
ISO 7573, ASME Y14.5, ASME Y14.2 and ASME Y14.34. Each must follow its model when the model changes,
report an error where it no longer can (an **orphan**), and give results that two implementations
compute alike: the value, the text as written, and where its lines and text stand on the sheet.

## Options

1. **Values:** (a) driven only: measured from the model, with a text override that is flagged; (b)
   driving or free values.
2. **What a dimension measures to:** (a) the **element** of a model reference in the view, a point or
   a line found from the reference's geometry and the view's eye, with its extent from the view's
   visible pieces; (b) the view's curves picked one by one.
3. **Orphans:** (a) one error for a reference that does not resolve and for one with no visible piece
   in its view, with the nearest names; (b) separate codes, or a warning.
4. **Placement:** (a) a deterministic rule from the view's box, with stacking of parallel dimensions
   by value, and `offset=` or `at=` to override; (b) free placement only.
5. **Text and collisions:** (a) a nominal text box from the character count (0.6 h per character),
   collisions a warning; (b) font metrics; (c) no collision check.
6. **Number formatting:** (a) the drawing's unit, decimals and decimal sign, with the zero rules of
   ISO 129-1 and ASME Y14.5 (inch values without a leading zero and with their trailing zeros);
   (b) a format string.
7. **Tables:** (a) a fixed grid (7 mm rows, column widths by kind, headers per standard) from the
   BOM's canonical content, continued by later tables; (b) user-defined layouts.
8. **Balloons:** (a) item numbers of the parts list's lines, pointing at an instance's longest visible
   piece, placed radially outside the view's box; `items=auto` once per line on the first view that
   shows it; (b) manual placement only.

## Decision

- 1(a). A driven dimension cannot disagree with its model; a text that hides the value is still
  allowed, but `W9019` makes it visible to a checker.
- 2(a). An element is what a drafter means by "this face" or "this hole": a face seen edge on is a
  line, a hole is its axis. The view's visible pieces decide only whether the reference is shown and
  where the extension lines start, so the value never depends on hidden-line removal.
- 3(a). Whether a reference vanished or is hidden behind other material, the dimension cannot be
  read: one code (`E9017`) lets a sweep check "no orphans" with one rule.
- 4(a). A rule makes a drawing's layout a function of its model, so a parameter sweep keeps its
  dimensions in place and two tools agree on every point; the overrides cover the cases a rule
  places badly.
- 5(a). The box makes collisions checkable without a font, as the caption band of ADR 0057 does; a
  warning rather than an error, since a rule cannot avoid every collision.
- 6(a). These are the standards' own rules; a format string would let two drawings of one standard
  differ.
- 7(a). A parts list is the BOM's content (spec/assembly.md § BOM): the format fixes the grid so
  that tables compare as text; cut lists and weld tables reuse it.
- 8(a). Balloons carry what the parts list numbers; the radial rule keeps them outside the view
  without a search, and `items=auto` balloons every line once.

## Consequences

Drawings gain `dim`, `show_pmi`, `note`, `leader`, `hole_callout`, `weld_symbol`, `bom_table`,
`weld_table`, `balloon` and `stack_balloon`, and the drawing statement gains `units=`, `dual=`,
`decimals=` and `decimal=`. Results gain `annotations`, `tables` and `balloons`; the codes `E9017`,
`E9018`, `W9019` to `W9023` and `E9024` are added. The corpus checks dimension values against
closed forms, the texts of every formatting rule, an orphan made by a configuration that suppresses
a feature, and a parts list equal to its assembly's BOM with every line ballooned once.
