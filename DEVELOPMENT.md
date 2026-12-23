# Developing the format

How a change to the format is made, from an issue to a normative section. `CONTRIBUTING.md` has the
rules (licence, sign-off, what may change); this file has the working method.

## Repository layout

| Path | What |
| --- | --- |
| `spec/` | The specification. Each section says whether it is **normative** or a **draft**; `spec/assembly.md` lists the normative sections at its head. `spec/grammar.ebnf` is the grammar, `spec/diagnostics.md` every code, `spec/canonical-form.md` the canonical text. |
| `docs/adr/` | Decisions (`0000-template.md`). A draft section's ADR is *proposed*; it becomes *accepted* when the section is promoted. |
| `corpus/` | The conformance corpus: one directory per case with its files and `expected.json`. `corpus/README.md` defines the expected-results keys of every group and counts the cases. |
| `corpus/tools/` | The generators (`gen_*.py`) that write the cases, `compare_reference.py`, which checks part and assembly cases against independent build123d models, and `run_conformance.py`, the open runner (spec/conformance.md). |
| `docs/roadmap.md`, `docs/PARDL-Requirements.md` | Phases and the locked decisions. |

## The cycle for a feature

Each format issue (for example "BOM: lines, quantities, item numbers") goes through these steps. The
issue body lists what the spec must decide and which cases the corpus needs.

1. **Draft the spec.** Write the section with `Status: **draft** (format 0.2, #<issue>)`. Settle every
   open point the issue lists, with the exact rules a second implementation needs: which inputs count,
   formulas, sign conventions, ordering, tolerances for comparing results, and the diagnostics (add
   each new code to the chapter's table and to `spec/diagnostics.md`; codes are only ever added).
   If the section adds syntax, give the grammar in the section; `spec/grammar.ebnf` changes on promotion.
2. **Record the decisions** in an ADR (status *proposed*): context, the options, the choice and why.
3. **Write the cases** with a generator, `corpus/tools/gen_<topic>.py`:
   - Generate every file and `expected.json`; never edit a case by hand. Re-running the generator must
     reproduce the committed files.
   - Compute expected values independently of any CAD kernel: closed forms, or a direct computation in
     numpy. Assert them inside the generator against a second, independent method (for example the mass
     properties are checked against a grid integration of every placed solid, and a sweep's centre of
     mass against its linear law).
   - Reuse the helpers: `gen_assemblies.bundle()` writes a bundle; `gen_mates.placement()`/`rot()` and
     `gen_patterns.entry()`/`compose()`/`reflect()` give poses in the expected form.
   - Cover the valid cases and one invalid case per diagnostic (`asm_err_<topic>_*`, `fails: true`,
     with the exact `codes`).
   - Every file must be in canonical form (`spec/canonical-form.md`) unless its expected codes include
     a syntax error. Typical slips: a blank line straight after `{`, arguments out of canonical order
     (flags after named arguments), a trailing space.
   - Document the new `expected.json` keys in a section of `corpus/README.md`, add the cases to the
     table there and update the case count.
4. **Add a CHANGELOG entry** under `[Unreleased]`.
5. **Check locally:**
   - `python3 -m py_compile corpus/tools/*.py`
   - `python3 corpus/tools/<generator>.py` (it asserts its own checks)
   - `python3 corpus/tools/compare_reference.py corpus` (needs `pip install build123d==0.14.0`)
   - `python3 corpus/tools/run_conformance.py --self-test corpus` if the runner or the expected keys
     changed (a new key needs a row in spec/conformance.md § Comparing and, if its value depends on an
     input, a line in the runner's `want_of`)
   - an implementation's conformance run of the new cases through the runner protocol
     (`run_conformance.py --tool "<command>" --case '<prefix>*' corpus`). Ambiguities found by implementing are fixed in the spec and the cases before promotion.
6. **Promote** when an implementation passes the cases: set the section to
   `Status: **normative** (format 0.2, #<issue>)`, add it to the list at the head of the chapter (and
   the statement table if it adds statements), move its syntax into `spec/grammar.ebnf`, set the ADR
   to *accepted*, and drop "draft" from the CHANGELOG entry and `corpus/README.md`.
7. **Pull request and merge:** open a pull request to `main`; CI (`.github/workflows/conformance.yml`)
   compiles the tools and runs the build123d cross-check. Squash-merge with the title
   `<summary> (#<pr>)`, then merge `main` back into the working branch so that the next pull request
   shows only new work. Close the issue with a comment naming the pull request.

## Conventions

- Sign off every commit (`git commit -s`).
- Identifiers in issue references are this repository's issue numbers (`#43`). The roadmap links each
  phase to its issues; epics (`Epic: ...`) group them.
- A bug found and not fixed in the same change gets an issue of its own.
- CI runs only on pull requests and on `main`. Run the checks above locally and push in batches.
- This repository holds the format only: no implementation code and no references to particular
  implementations.
