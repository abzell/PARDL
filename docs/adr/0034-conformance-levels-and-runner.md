# 0034. Conformance levels and the runner protocol

- Status: accepted
- Date: 2026-12-09

## Context

Requirement §1 goal 6 asks for an open standard with a conformance suite that any number of
implementations can run. The corpus holds cases with expected results, but nothing said what an
implementation must pass to claim conformance, how a tool other than the one that helped write the
cases can be checked, or how syntax errors and the canonical form are tested (#85).

## Options

1. **Levels:** (a) one pass/fail over the whole corpus; (b) cumulative levels by capability (reader,
   evaluator, geometry, naming), so that an editor or a linter can conform without a kernel.
2. **Assigning cases to levels:** (a) a `level` key written into every `expected.json`; (b) a rule
   the runner applies to a case's content (which statements it uses, whether it is an assembly).
3. **Assemblies:** (a) a fifth level; (b) a scope beside the level ("parts" or "parts and
   assemblies"), since an assembly tool needs every part level too and a part tool may never do
   assemblies.
4. **Interface:** (a) a library API per language; (b) a command line per verb (`check`, `props`,
   ...); (c) one command that reads a JSON request and writes a JSON reply, with the results in the
   form `corpus/README.md` already defines for `expected.json`.
5. **Hiding the answers:** (a) give the tool the case folder as it is; (b) give it a copy without
   `expected.json` and the reference model, and send in the request only the inputs a key needs
   (parameter sets, configuration names, sweep ranges), never the expected values.
6. **Errors after a syntax error:** (a) compare every code; (b) compare only the first, since the
   specification does not fix how a parser recovers.
7. **Spans:** (a) compare byte ranges; (b) compare the line where each span starts, for the cases
   that list `lines`; which token a span covers is not fixed by the specification.
8. **Geometry tier:** (a) T1; (b) T2.

## Decision

1(b), 2(b), 3(b), 4(c), 5(b), 6(b), 7(b), 8(b).

- Levels by capability let small tools conform honestly and say what they do. A rule that reads the
  case's content (a part with a feature, connector or published geometry, and every assembly, is
  Level 3) needs no change to the generated cases and cannot drift from them; the runner and
  spec/conformance.md state it once.
- A JSON request and reply keep the protocol independent of languages, command-line conventions and
  operating systems, and reusing the `expected.json` forms means the corpus README is already the
  reply's schema. One process per case keeps a crash in one case from affecting others.
- Comparing the first error after a syntax error, and lines rather than byte ranges, tests what the
  specification fixes and leaves error recovery and span details to implementations.
- T2 is the criterion between implementations (spec/kernel.md); T1 depends on the kernel and the math
  library and would exclude independent implementations. A tool may state T1 beside its level.
- New cases (`corpus/tools/gen_diagnostics.py`) cover every diagnostic code that had none, with
  `lines`, and the canonical form of non-canonical input (`fmt_*`). Three codes depend on the solver
  or the kernel more than on the source (`E4301`, `E5004`, `E6301`) and have no case.

## Consequences

- Implementations add one command that speaks `pardl-conformance/1`; the open runner reports their
  level per scope. A protocol change gets a new version name, and the runner may support several.
- Conformance claims are self-declared with a published report (spec/conformance.md § Claims,
  `GOVERNANCE.md`).
- A case that turns out to need geometry at Level 2, or a tolerance that turns out too tight, is a
  corpus or specification bug: report it as an issue, do not work around it in a tool.
