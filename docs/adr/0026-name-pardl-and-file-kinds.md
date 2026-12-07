# 0026. The name PARDL, its header and one extension per file kind

- Status: accepted
- Date: 2026-12-07

## Context

The format had a working name, and spec/name.md said it might change. It is now **PARDL**, the
Parametric Assembly & Representation Design Language. Its header keyword, its file extension, its
archive extension and its source-hash label carried the working name. All source files shared one
extension, although a file holds one part or one assembly (spec/assembly.md, `E2701`) and drawings
will follow (Phase 4). Requirements 4.1 (versioning) and 5 (bundle).

## Options

1. **Keep one extension, rename it.** Simplest, but a file browser, a tool's file filter or an agent
   cannot tell a part from an assembly without opening the file.
2. **One extension per kind**: `.pdlprt` for a part, `.pdlasm` for an assembly, `.pdldrw` for a
   drawing. Readers see the kind at a glance; tools can filter. The kind is said twice (extension
   and content), so the two can disagree.
3. **Compound suffixes** (`.prt.pdl`, `.asm.pdl`): one final extension, but many tools see only the
   last suffix, and a name with two dots is easy to get wrong.

For the header: keep reading the old keyword as an alias, or accept only `pardl`.

## Decision

Option 2, with these rules (spec/name.md):

- `.pdlprt` holds a part (also skeletons and library parts), `.pdlasm` an assembly, `.pdldrw` a
  drawing (reserved until Phase 4); an archived bundle is `.pdlz`.
- The **content decides** the kind. A file whose extension does not match is still read, with warning
  `W2702`; a hard error would make renaming a file in a file browser break a design, for no gain.
- The header keyword is `pardl`, and only `pardl`. No old keyword is read as an alias: an alias would
  have to be supported for ever, and the conversion below is mechanical.
- The source-hash label is `pardl-source-v1` (spec/bundle.md).

The version numbers stay as they are (`0.1`, `0.2`): the name is not a change to the language. A
file of the working name converts by renaming it to the extension of its kind and changing the first
word of its header to `pardl`.

## Consequences

- Every corpus file is renamed and its header changed; source hashes in `bundle.lock` files and in
  `expected.json` change because the header is part of the canonical text. `asm_warn_extension`
  covers `W2702`.
- Tools must recognise three extensions and the archive extension, and warn on a mismatch.
- Drawings get their extension now, so Phase 4 does not change the file layout.
