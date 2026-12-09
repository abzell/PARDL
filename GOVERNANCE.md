# Governance

Status: **draft** (#85), awaiting the maintainer's approval. Decisions: ADR 0035.

PARDL is meant to be an open standard: an open specification, an open conformance suite, and any
number of implementations (requirements §1, goal 6). This file says who decides what goes into the
format, how a change is made, how versions are released, what implementations may add, and how the
name may be used.

## Roles

- **Maintainer**: the owner of this repository. Approves every change to `spec/`, `corpus/`,
  `library/` and this file, tags releases, and settles disagreements. Gives reasons for decisions in
  the issue or the ADR.
- **Contributors**: anyone who opens an issue or a pull request. Contributions are accepted under
  Apache-2.0 with a Developer Certificate of Origin sign-off (`CONTRIBUTING.md`).
- **Implementers**: authors of tools that read, check, regenerate or export PARDL files. They have no
  special rights in this repository; their reports of ambiguities and bugs are how the specification
  gets better, and they are asked to file them as issues rather than work around them.

### Toward a steering group

While one person maintains the format, the maintainer decides. Once **two independent
implementations** (by different authors, not sharing the code that reads, evaluates or regenerates
files) have each published a Level 3 conformance claim for the same format version
(spec/conformance.md § Claims), the maintainer proposes, in an ADR, a steering group to take over the
maintainer's decisions: its members, how they are chosen, and how it decides. This file changes when
that ADR is accepted.

## How the format changes

1. **Issue.** A proposal starts as an issue: the need, an example, and what a second implementation
   would need to know.
2. **Draft.** The section is written into the specification with `Status: **draft**`, and the
   decisions into an ADR with status *proposed* (`DEVELOPMENT.md` § The cycle for a feature).
3. **Cases.** A generator writes conformance cases whose expected values are computed independently
   of any implementation.
4. **Implementation feedback.** At least one implementation passes the new cases through the runner
   protocol (spec/conformance.md). Ambiguities found on the way are fixed in the specification and the
   cases, not in a tool.
5. **Review.** For a change to a normative chapter, the pull request stays open for comment for at
   least 14 days after a release of the format exists; the maintainer may shorten this for
   corrections that change no valid file's meaning.
6. **Approval.** The maintainer approves and merges; the section becomes normative and the ADR
   *accepted*.

Decisions locked in `docs/PARDL-Requirements.md` §2 are not reopened by an ADR. Every non-trivial
decision is recorded as an ADR, including the options that were not chosen.

## Versions and releases

What a minor version may add, what needs a major version, and how files are migrated are in
spec/versioning.md. A format version is released by tagging this repository `format-<major>.<minor>`;
corrections after a release are tagged `format-<major>.<minor>.<n>` (spec/versioning.md § Releases).
Each release lists its changes in `CHANGELOG.md`.

## Extensions

Implementations may add to the format in one place only: **metadata extension keys**,
`meta x_<vendor>_<name>=<value>` (spec/features.md § Part metadata). They carry tool-specific data,
change no result the specification defines, and are ignored by tools that do not know them.

Everything else is reserved to the format: statements, arguments, enum values, units, file kinds and
diagnostic codes in the ranges of spec/diagnostics.md (tools may use codes outside those ranges).
A tool that needs more keeps it outside PARDL source files, or proposes it here as a change to the
format. A `<vendor>` word should name the organization or tool that defines the key, so that two
vendors do not pick the same one; an extension that proves generally useful can be proposed for the
format, under a name without `x_`.

## Name

The format's name is **PARDL** (spec/name.md).

- Anyone may use the name to refer to the format: "reads PARDL files", "PARDL support for an
  editor", a book or a course about PARDL.
- An implementation may state a conformance level as spec/conformance.md § Claims says, with its
  published report. No one certifies implementations; a claim is its authors' statement.
- Without the maintainer's written permission, the name may not be used in a way that suggests that a
  product, organization or service is the official one or is endorsed ("Official PARDL ...", "PARDL
  Foundation", a product named PARDL), nor for a modified specification. A changed or extended copy of
  the specification must use another name; it may say that it is based on PARDL.
- The file extensions (`.pdlprt`, `.pdlasm`, `.pdldrw`, `.pdlz`) and the header keyword `pardl` may
  be used by any tool that reads or writes the format.

Whether the name is registered as a trademark is decided separately; this policy applies either way.

## Licence and patents

The specification, the corpus, the standard library and the tools in this repository are licensed
under Apache-2.0 (`LICENSE`), which includes a patent licence from each contributor for their
contributions. No further patent commitment is made at this time.
