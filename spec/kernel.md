# Geometric semantics

Status: **normative** (format 0.1). Source requirements: 8.

This chapter defines what the geometric operations behind the features (spec/features.md) must
produce. It is independent of any geometry kernel: an implementation may use any B-rep modeler, and the
format never encodes behaviour specific to one.

## Conventions

- Lengths in millimetres, angles in radians.
- A **frame** is a right-handed orthonormal triple (x, y, z = x cross y) with an origin. A sketch lies
  in the x/y plane of its frame. The base planes: `plane.XY` has x = X, y = Y, normal +Z; `plane.YZ`
  has x = Y, y = Z, normal +X; `plane.XZ` has x = X, y = Z, normal **-Y**.
- A **profile** is a planar face: an outer loop and optional holes in a frame. **Every loop runs
  counterclockwise** seen from the frame's normal, holes included; the operation turns holes around.
  A loop is a chain of segments (line, arc given by start/middle/end, full circle, full ellipse,
  spline through or controlled by points) that share end points.
- A **path** is an open or closed chain of segments in a frame.

## Operations

| Operation | Inputs | Result | Failure |
| --- | --- | --- | --- |
| `extrude` | profile, unit direction, signed distance, draft | The profile swept along the direction by the distance (a negative distance sweeps the other way). A positive draft (radians) tapers the sides inward along the sweep; the distance is measured **along the direction**, not along the slanted sides. A draft needs the direction to be normal to the profile; its sides join as in spec/features.md § Draft geometry. | degenerate or open loops; drafted sides that cross |
| `extrude to` | profile, unit direction, a target face (or plane), offset | The profile swept along the direction, each point up to where its ray first meets the target, less the offset (spec/end-conditions.md); the end cap is a patch of the target's surface. | the target does not lie across the whole profile |
| `revolve` | profile, axis point and direction, angle | The profile turned about the axis; an angle of 2 pi or more is a full turn. | profile crosses the axis |
| `sweep` | profile, path, optional guide | The profile moved along the path, carried by the rotation-minimizing frame or turned by the guide (spec/features.md § Sweep geometry). | path not a smooth chain; a guide that gives no direction; a solid that would cut through itself |
| `loft` | two or more profiles (no holes), ruled flag, optional guides | A solid through the sections in order, their points paired by spec/features.md § Loft geometry: with straight sides for two sections or `ruled`, smooth otherwise. | incompatible sections |
| `boolean` | union / subtract / intersect, two shapes, modeling tolerance | The combined shape. Faces on the same surface are merged afterwards, so a union of two blocks with a common top has one top face. Disjoint results stay separate solids. | the operation fails |
| `fillet` | shape, edges with start and end radius | The edges rounded; faces next to them are trimmed and each edge gets a new face (spec/features.md § Fillet geometry says where rounds end and meet). | radius too large for the geometry |
| `chamfer` | shape, edges with a reference face and two distances | The edges beveled: `d1` on the reference face, `d2` on the other. | distances too large |
| `shell` | shape, faces to open, thickness, outward flag | The solid hollowed with constant walls, inward unless `outward`; the walls are extended until they meet, with sharp edges and no added faces (spec/features.md § Shell geometry). | walls that do not meet or cross |
| `draft` | shape, faces, pull direction, angle, neutral plane | The faces tilted about their intersection with the neutral plane; a positive angle narrows the body along the pull direction. The faces are extended until they meet (spec/features.md § Draft geometry). | a face cannot be drafted; drafted faces that cross |
| `transform` | shape, translate / rotate / mirror | A copy moved or reflected; a rotation is right-handed about its axis. | |
| `split` | shape, plane | The parts of the shape on each side of the plane (above: where the normal points), each an intersection with a half-space; the faces on the plane are new. | a side holds no solid |
| `distance` | two shapes | The smallest distance between a point of one and a point of the other (zero where they touch or overlap), and a pair of points at that distance. | |

Every operation must also report, for naming (spec/naming.md), which faces of its result came from
which faces of its inputs and which faces it created, with their role (cap, side of a profile segment,
from an input edge, from an input face). How an implementation obtains that history is its own
business; the names it produces are not.

## Implementation-defined results

Two conforming implementations build the same geometry from the same file (T2 below), except where this
section says otherwise. A result listed here is **implementation-defined**: the file is valid, the
guaranteed properties hold in every implementation, and the others may differ from one to the next.
Everything that is not listed is defined.

| Result | Where | Guaranteed | Open |
| --- | --- | --- | --- |
| **Smooth loft** of three or more sections | spec/features.md § Loft geometry | the pairing of the vertices; every section lies on the solid; two caps and one side face per segment of the first section, with their names | the sides between the sections, and so volume, area, centre of mass, inertia and box |
| **Corner patch** of a fillet or a chamfer | spec/features.md § Fillet geometry | which corners have one; the surface and the name of every round; the solid away from the corner; the patch touches only the rounds and faces of its corner, and its faces are `<feature>.extra` | the shape and the number of the patch's faces, and where the rounds end against it |
| **Round without room** on one of its faces | spec/features.md § Fillet geometry | the solid away from the place where the strip between the edge and the line of contact is broken | whether it is built or refused (`E5004`), the shape there, the number of faces and their ordinals |
| **Extension of a free-form face** by a shell or a draft: any surface but a plane, cylinder, cone, sphere and torus | spec/features.md § Shell geometry, § Draft geometry | the wall or face within the extent of the original one; the faces and their names | the surface past that extent, and so the edges on it |

- **In a file.** A tool that builds a listed result reports `I5011` at the feature, once per feature, with the result's
  name in the message. A feature whose result is refused has its error only.
- **What follows from one.** Whatever is measured on or built from the open part of the shape is open as
  well: a drawing's view of it, a mass with it, a feature that ends on it.
- **In the corpus.** Such values are marked, and never compared (spec/conformance.md § Implementation-defined
  values).

## Mass properties

Volume, area, center of mass and the inertia tensor about the center of mass (axes parallel to the
world axes) are properties of the exact result. Implementations integrate them to a relative precision
of at least 1e-9, so that differences between implementations stay well inside the T2 tolerances
below.

## Modeling tolerance

The modeling tolerance of the part (default 1e-6 mm, spec/units.md) is the fuzzy value of booleans and
the gap within which sketch end points join into profiles.

## Conformance and determinism

Two results of the same source and configuration are compared in tiers:

| Tier | Requirement |
| --- | --- |
| T1 Identical | the exact results are identical. **Required of one implementation**: the same implementation, version and platform must produce the identical result every time (no parallel reductions, fixed iteration orders, no hash-map order in outputs). Implementations should also reproduce it across platforms. |
| T2 Equivalent | same topology counts per feature role; volume and area within 1e-6 relative; center of mass and bounding box within 10 times the modeling tolerance; Hausdorff distance below 10 times the modeling tolerance. **This is the conformance criterion between different implementations**, and the one the conformance corpus (`corpus/`) uses. |
| T3 Failed | neither holds |

Kernel indices (the order in which a modeler enumerates faces and edges) are never part of the format:
persistent names (spec/naming.md) are built from history and from kernel-independent ordering rules.
