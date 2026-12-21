# Reserved keywords

Status: **normative** (format 0.1). Source requirements: 4.8.

These words are reserved: they start statements of chapters the format does not define, and no file
may use them as names, so files stay valid when such a chapter is added:

`assembly instance mate skeleton bom pmi datum_feature gdt drawing view section surface boundary fill
sheet_metal flange bend flat_pattern weldment direct_edit`

- A statement that starts with one of them, at the top level or inside a `part` or `sketch`, is
  parsed up to the end of its statement (or its balanced `{ }` block) and rejected with `E0001`
  ("unsupported statement"). The rest of the file is still checked.
- They may not be used as declared names (`E1104`).
- The list is extended only by a minor version bump; removing a word needs a major version
  (see [versioning.md](versioning.md)).
- A word leaves this list when the statement it starts is implemented, in a minor version; files with
  an older header keep reading it under the rules of their version. In format 0.2, `assembly`,
  `instance`, `mate`, `skeleton` and `bom` leave the list (spec/assembly.md): they become
  keywords, still never declared names (`E1104`); `assembly`, `instance` and `mate` are normative,
  the others drafts. `pmi` leaves the list too (normative, spec/pmi.md); `datum_feature` and `gdt` stay
  on it as part statements (inside a `pmi` block `datum_feature` and `gdt` are item kinds, spec/pmi.md). Under a `pardl 0.1` header they stay reserved. `drawing` leaves the list in format 0.2 too (normative,
  spec/drawing.md), as a top-level keyword; `view` and `section` are statements inside a drawing block
  (spec/drawing.md § Views, § Derived views) and stay on the list everywhere else; the other drawing
  statements are keywords inside a drawing block only and never reserved. `sheet_metal`, `flange`,
  `bend` and `flat_pattern` leave the list in format 0.2 too (normative, spec/sheet-metal.md), as part-level
  keywords, and so does `weldment` (normative, spec/weldments.md). `surface` leaves it in format 0.2 as a
  part-level keyword, and `boundary` and `fill` as words of its constructions (normative, spec/surfaces.md).
- Keywords added in later minor versions that are not reserved words (`meta`, `connector`, ...)
  are gated by the header instead: see [versioning.md](versioning.md) § Keywords added in a minor
  version.
