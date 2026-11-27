# 0006. Canonical units and the angle dimension

- Status: accepted
- Date: 2026-10-18

## Context

Requirements 4.4 demands explicit units and unit mismatches found before any geometry is built.
Section 4.4 does not say how angles behave.

## Options

1. Treat angles as dimensionless (radians), so `sin(0.5)` is legal.
2. Make angle a dimension, so `sin(30)` is an error and `sin(30 deg)` is required.

## Decision

- Angle is its own dimension (option 2): it catches the commonest unit slip in CAD, a bare number
  where degrees were meant.
- Values are stored in canonical units (mm, kg, rad). Conversion happens once when a literal is read.
- Parameter expressions are constant, so evaluating them also checks their units; every
  configuration is checked.
- Reference-valued parts of an expression (`outline.right`) have no value until geometry is built;
  that is an error in a parameter and allowed elsewhere.

## Consequences

A checker finds unit and range errors in all variants without any geometry. Specs for angle
arguments must say whether a dimensionless number is allowed; the default is that it is not.
