# 0066. Which results stay open, and how lofts and rounds are defined up to there

- Status: accepted; the list is shorter since 0067
- Date: 2026-12-23

## Context

Some shapes have no definition that every implementation could follow: the surface of a smooth loft
between its sections, the patch where several fillets meet, a fillet that runs off its face, a spline wall
that has to go on past its edges. Two tools may build them differently, and the specification said so
nowhere, so that nobody could tell a permitted difference from a mistake (#113). Next to these results
stood others that had one obvious answer and no rule: which points of two loft sections belong
together, where a fillet goes on along a chain of edges, how two fillets end at a corner.

## Options

For the results themselves:

1. **Define all of them.** It would take a surface construction for each, in more detail than anything else
   in the format, and no kernel builds it today (#108 for lofts, #110 for corner patches).
2. **Make them errors.** Files that build today, among them any block with every edge rounded, would stop building.
3. **List them**, with what holds in every implementation and what does not.

For the points of two loft sections that belong together:

1. **The order of the sketch**: first segment to first segment. A section drawn from another corner, or
   clockwise, twists the solid, and nothing shows why.
2. **The least sum of squared distances** between the vertices, in the direction of the loft.

For two rounds at a corner of three edges: a patch, or a mitre of the two surfaces.

## Decision

- **Option 3: a closed list** in spec/kernel.md § Implementation-defined results. What is not in it is
  defined. Each entry has guaranteed properties, which a corpus case tests.
- **A file that uses one is told**, by the information `I5011`, once per feature. It is no warning: the
  result is right, and only differs from tool to tool.
- **The corpus marks the values** (`implementation_defined` in `expected.json`). A runner asks for them and does not compare
  them, so that the case still shows that the shape can be built and measured.
- **Loft sections are paired by the least sum of squared distances**, and a tie is `E5003`. Where the loop of a
  section starts and how it is drawn then has no effect. Sections need equal numbers of segments: which segment to
  divide would be a guess.
- **Between corresponding points, two sections are joined by straight lines**, with or without `ruled`. A
  smooth surface through two sections has nothing else to go by.
- **A round goes on along a smooth chain**, and each edge gives a face of its own name.
- **Two rounds of the same kind meet in a mitre**, with no added face; only the other corners need a patch.

## Consequences

- Lofts of two sections, chains and mitres have expected values computed from the definition (`lft_*`, `fil_chain*`,
  `fil_miter*`); the four open results have the cases `imp_*`.
- Implementations keep the kernel's own patches and lofts, and may improve them without breaking a file.
- A definition of an entry can be added later: it narrows what is open and removes the row.
