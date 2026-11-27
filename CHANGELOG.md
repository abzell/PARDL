# Changelog

Changes to the TextCAD format, its specification and its conformance corpus. Format follows
[Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Changed
- The specification describes the format only, not a particular program. `kernel.md` is now
  "Geometric semantics", with T2 as the conformance criterion between
  implementations; `bundle.md` keeps the layout, archive and source hash; `io.md` keeps only `import` (exports
  are a tool's concern); `diagnostics.md` defines validity and the standard codes;
  the requirements document is now about the format (section numbers unchanged).
- STEP is never required by the format; tools produce it on request.
- Phases may overlap; a phase is complete when its gate holds.

### Added
- Format 0.2: schema-evolution rules, keyword gating by the file header, `E0103`, migration rules
  (`spec/versioning.md`, ADR 0016).
- Part metadata (`meta`, `meta.<key>` overrides in configurations; `spec/features.md`); the hydraulic
  corpus parts and the rod clevis example carry part numbers.
- Draft Phase 2 specification: assemblies, connectors, mates, BOM (`spec/assembly.md`, ADR 0015).
- Roadmap (`docs/roadmap.md`).

## Format 0.1 (2026-10-19)

- Specification of single parametric parts: lexical structure, grammar, canonical form, diagnostics,
  reserved keywords, units, expressions, parameters and configurations, sketches and constraints,
  features (reference geometry, extrude, revolve, sweep, loft, holes, fillets, chamfers, shell, draft,
  rib, patterns, mirror, STEP import), persistent naming, geometric semantics, bundle layout.
- Conformance corpus of 43 parts (sketch stress, primitives, features, naming robustness with parameter
  sweeps, hydraulic components) with build123d reference models.
- ADRs 0001, 0004, 0006 and 0010.
