#!/usr/bin/env python3
"""Checks the table of cases in corpus/README.md against the case directories.

A case belongs to the row that names it most specifically: by its full name, or else by the longest
pattern (`asm_err_*`) that fits, the first row if two are equally long. Every case must belong to a
row, every row must count its cases, and the heading must give the total.

Usage: python3 corpus/tools/check_counts.py [corpus_dir]
"""
import fnmatch
import os
import re
import sys


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..")
    cases = sorted(d for d in os.listdir(root) if d != "tools" and os.path.isdir(os.path.join(root, d)))
    with open(os.path.join(root, "README.md"), encoding="utf-8") as f:
        text = f.read()
    head = re.search(r"^## The (\d+) cases$", text, re.M)
    rows = []
    for line in text[head.end():].split("\n"):
        m = re.match(r"\| (.+?) \((\d+)[^)]*\) \| (.*) \|$", line)
        if m:
            names = re.findall(r"`([a-z0-9]+_[a-z0-9_*]*|[a-z]+_<code>)`", m[3])
            rows.append((m[1], int(m[2]), [n.replace("<code>", "*") for n in names]))
    count = {r[0]: [] for r in rows}
    errors = []
    for c in cases:
        fits = [(p == c, len(p), -i) for i, (_, _, ps) in enumerate(rows) for p in ps if fnmatch.fnmatchcase(c, p)]
        if fits:
            count[rows[-max(fits)[2]][0]].append(c)
        else:
            errors.append(f"{c} is in no row")
    for name, n, _ in rows:
        if n != len(count[name]):
            errors.append(f"{name}: the row says {n}, there are {len(count[name])}: {' '.join(count[name])}")
    if int(head[1]) != len(cases):
        errors.append(f"the heading says {head[1]} cases, there are {len(cases)}")
    if errors:
        sys.exit("corpus/README.md § The cases:\n" + "\n".join(errors))
    print(f"{len(cases)} cases in {len(rows)} rows")


if __name__ == "__main__":
    main()
