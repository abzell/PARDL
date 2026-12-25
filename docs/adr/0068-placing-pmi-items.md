# 0068. Placing the PMI items of a view

- Status: accepted
- Date: 2026-12-24

## Context

ADR 0058 gives every annotation a place by rule and lets `offset=` and `at=` override it, except for the items of
`show_pmi`. Symbols of neighbouring faces, or several of one feature, often land on each other (`W9020`), and the
drawing could not say where else they go (#158).

## Options

1. **`at=` for a statement with one item**; several items stay with the rule.
2. **A list of places**, one for each item, with a word for those that stay with the rule.
3. **An argument in the model's `pmi` block.** The place would be the same in every view and drawing.

## Decision

Option 1. A place belongs to one symbol of one view, and a statement with one item already has a name and a
view. A list has to be kept in step with `items=` and reads badly. A symbol is placed like the dimension or leader
that it looks like, so there is no new rule of geometry.

## Consequences

An editor that moves one symbol out of a statement with several writes a second `show_pmi` for it. Files without
`at=` mean what they meant.
