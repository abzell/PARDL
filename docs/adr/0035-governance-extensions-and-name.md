# 0035. Governance, extensions and the use of the name

- Status: proposed
- Date: 2026-12-09

## Context

Requirement §1 goal 6 asks for the format to be governed as an open standard. Nothing said who
approves a change, how versions are released, whether implementations may extend the format, or how
the name may be used, including in conformance claims (#85).

## Options

1. **Who decides:** (a) the maintainer alone; (b) a steering group now; (c) the maintainer now, with a
   stated trigger for moving to a steering group.
2. **Conformance claims:** (a) self-declared, with the runner's report published; (b) listed or
   certified by the maintainer.
3. **Extensions:** (a) none; (b) vendor-prefixed metadata keys only; (c) vendor-prefixed statements and
   arguments as well.
4. **Releases:** (a) tags only; (b) tags and a published website of the specification.
5. **Patents:** (a) rely on Apache-2.0's patent licence from contributors; (b) add a separate
   non-assertion commitment for implementers.

## Decision

1(c), 2(a), 3(b), 4(a), 5(a).

- One maintainer with one main implementation in view cannot staff a steering group; promising one
  once two independent implementations reach Level 3 makes the path to open governance concrete
  without inventing members.
- Self-declared claims with a published report cost no one anything and can be checked by anyone
  who runs the open runner; certification would need an organization that does not exist.
- Prefixed metadata keys (`x_<vendor>_<name>`) let tools carry their own data (costs, supplier
  codes, internal IDs) in the file without changing any result the specification defines. Vendor
  statements or arguments would split the format into dialects that only some tools read, which an
  open standard must avoid.
- Release tags (`format-0.2`, corrections `format-0.2.1`) fix the specification, corpus and library
  together and are enough for claims to name what they were run against. A published website is a
  later, separate step.
- Apache-2.0 already grants a patent licence from contributors; a further commitment is a legal
  question for the maintainer and can be added without changing anything else here.

## Consequences

- `GOVERNANCE.md` states the roles, the change process, releases, extensions and the name policy.
  spec/features.md § Part metadata defines extension keys, with the cases `meta_extension` and
  `meta_err_extension`; spec/versioning.md § Releases defines the tags.
- The maintainer approves the governance text (it stays a draft until then) and decides separately
  whether to register the name as a trademark.
