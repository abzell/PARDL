# Name and file extensions

Status: **normative** (format 0.2). Decisions: ADR 0026.

The format is called **PARDL**, the Parametric Assembly & Representation Design Language. It is
written in capitals.

## File kinds

Each kind of source file has its own extension:

| Extension | Holds | Used for |
| --- | --- | --- |
| `.pdlprt` | one `part` | parts, skeletons (layout parts, spec/assembly.md § Skeleton) and library parts |
| `.pdlasm` | one `assembly` | assemblies and subassemblies |
| `.pdldrw` | one `drawing` or one `template` | drawings and sheet templates (format 0.2, draft, spec/drawing.md) |

An archived bundle (spec/bundle.md § Archive) uses `.pdlz`.

- Every source file starts with the header `pardl <major>.<minor>` (spec/versioning.md § Header).
  No other header keyword is read: a file that starts with any other word is `E1101`.
- **The content decides the kind**, not the extension. A reader reads a file by what it declares;
  a `part(...)` call that names an assembly is still `E6002` (spec/assembly.md § Files and bundles).
- A file whose extension does not match what it holds, or that has another extension, is read all
  the same and gets warning `W2702`; the message names the extension it should have. (A fix hint
  cannot rename a file, so the hint has no text edits.)
- Tools that create files use the extension of their kind.

## Where the name appears

To keep a rename cheap, this file is the single place the specification states the name; the header
keyword (`pardl`), the extensions and the source-hash label (`pardl-source-v1`, spec/bundle.md) are
the only other places the short name appears. Implementations are encouraged to define the name and
extensions in one place as well.

## Use of the name

How the name may be used, and how an implementation states its conformance level, is in
`GOVERNANCE.md` § Name and spec/conformance.md § Claims. They are policy, not part of the format: a
file's meaning never depends on them.
