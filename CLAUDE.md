# Notes for coding agents

Read `DEVELOPMENT.md` (the working method: draft, corpus, promote, merge) and `CONTRIBUTING.md` (the
rules) before changing anything. In short:

- This repository is the TextCAD format only: spec, ADRs and conformance corpus. Never add
  implementation code or mention particular implementations.
- Corpus cases come from `corpus/tools/gen_*.py`; change the generator and re-run it, never edit a case.
  Expected values are computed independently of any CAD kernel and asserted inside the generator.
- Before pushing: `python3 -m py_compile corpus/tools/*.py`, the generators you touched, and
  `python3 corpus/tools/compare_reference.py corpus`. Corpus files must be in canonical form.
- Commits are signed off (`git commit -s`). CI runs on pull requests and `main` only; push in batches.
- A bug found and not fixed in the same change gets its own issue.
