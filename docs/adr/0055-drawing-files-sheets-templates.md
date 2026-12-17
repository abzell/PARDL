# 0055. Drawing files, sheets and templates

- Status: accepted
- Date: 2026-12-15

## Context

Phase 4 adds 2D drawings (#69). A drawing shows one model on sheets with a border, zones and a title
block, and its views, dimensions and tables must follow the model when it changes (requirements
§13). #77 asks for the drawing file, its sheets, templates and title block, and the `E9xxx`
diagnostics; views, sections, dimensions and tables (#78 to #81) build on it.

## Options

1. **Where a drawing lives:** (a) a `drawing` in a `.pdldrw` file of its own (ADR 0026); (b) a block
   inside the part or assembly.
2. **What it shows:** (a) one model, `of=part(...)` or `of=assembly(...)` with `config=`; (b) several
   models per drawing.
3. **Templates:** (a) a `template` statement in a `.pdldrw` file, with lines, texts and named fields
   in sheet coordinates; (b) an SVG or DXF file with placeholders; (c) built-in title blocks only.
4. **Title block values:** (a) the template names fields, the drawing's `title_block` fills them by
   name with strings or bindings (`model.meta.number`, `sheet.scale`), and a field may have a default
   binding; (b) a fixed list of title-block keys in the format.
5. **Scale:** (a) a dimensionless number (`1 / 2`), its text `1:2` derived; (b) a new token `1:2`.
6. **Sheet coordinates:** (a) millimetres on paper from the lower left corner, y up; (b) from the
   upper left, y down.
7. **Diagnostics:** (a) a range `E9xxx` of its own, reusing the general codes (`E2101`, `E2303`,
   `E2501`, `E6002`, `E6006`) where they fit; (b) codes in the assembly range.

## Decision

- 1(a). A drawing has its own author, revision and life cycle, and a model may have several
  drawings; ADR 0026 reserved `.pdldrw` for it. `drawing` leaves the reserved list in format 0.2
  (a top-level keyword cannot clash with names), `template` is a new top-level keyword.
- 2(a). One model per drawing is how drawings are released and numbered; a drawing of several parts
  is an assembly drawing. The model is resolved and built as an assembly builds an instance, so the
  rules for paths, libraries, configurations and errors are the same.
- 3(a). A template written in PARDL is checked, formatted, hashed and locked like any source, a
  library can ship it, and its fields are named so a drawing can be checked against it (`E9005`). An
  SVG or DXF file would need a second format and a placeholder syntax, and built-in title blocks
  would not fit a company's own. The statements are few (border, zones, line, rect, text, field,
  projection symbol, revision table) and exact enough for any writer (#48) to draw the same sheet.
- 4(a). Companies name title-block fields differently; the template defines them and the drawing
  fills them. Defaults in the template (`default=model.meta.number`) keep drawings short, and a
  binding written in a drawing that resolves to nothing is a warning (`W9006`), so a missing part
  number shows, while a default that cannot be filled does not.
- 5(a). A number is an ordinary expression, so the lexical grammar is unchanged and a scale can be
  computed; the text is derived by one rule.
- 6(a). Sheet coordinates follow the model's convention (x right, y up), and the lower left corner
  is where ISO 5457 places the frame's reference.
- 7(a). Drawing problems get their own range so the codes stay readable; the general codes keep
  their meaning wherever they apply.

## Consequences

`.pdldrw` files hold a drawing or a template; bundles gain `drawings/`, and the standard library
gains `templates/iso_a3.pdldrw` and `templates/ansi_b.pdldrw`. A drawing's source hash covers its
model and templates. Conformance cases for drawings (`drw_*`) need the model built (Level 3) and
count toward a third scope, every case. The chapter became normative with the Phase 4 gate (#84).
