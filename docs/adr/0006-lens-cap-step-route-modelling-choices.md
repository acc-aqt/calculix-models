---
status: accepted
---

# Build the lens-cap squeeze from cad_mesh's straight-sided C3D10, as a whole cap on soft springs, without a Python harness

## Context

The lens-cap study (`studies/lens-cap-squeeze`, spec #52) asks whether the STEP route, a model built from a CAD part with the calculix MCP tools only, reproduces the hand-scripted quarter-hex squeeze model `out-73` in `lens-cap-design`. A reader of this repo will expect what the other models do: C3D20R bricks (ADR 0001), symmetry planes where the part allows them, and a Python harness that writes the deck and runs several mesh levels. The STEP route cannot give all of that, and the study is about the route as it is.

## Decision

- **C3D10 from `cad_mesh`, not C3D20R.** `cad_mesh` meshes a solid with Gmsh into 10-node tetrahedra only. ADR 0001's C3D20R would need a hand-written hex meshing script, which is the step the STEP route removes. The tetrahedra are a finding to measure against `out-73`, not a choice to hide.
- **Straight-sided elements (#67).** With mid-side nodes on the curved CAD surface, Gmsh reports elements with a negative Jacobian on this thin cap at every size (86 at size 2), and ccx rejects some of them at sizes 3 and 1.5. `straight_sided` puts the mid-side nodes at edge midpoints: no such elements, a geometry error of about 0.013 mm at size 2. The price is about 4 % more deflection than the curved mesh in a wall pressure test at size 2 (0.309 against 0.296 mm linear).
- **The whole cap on six soft springs, not symmetry planes.** `out-73` is a quarter with symmetry planes and one z spring at the floor centre. The STEP route meshes the part as the STEP file holds it, so the cap is whole, with both pads; six 0.01 N/mm springs on `N_F1` nodes (three nodes, x/y/z, y/z and z) remove the rigid-body motions before the pads grip. Cutting the part into a quarter would need a CAD edit or a mesh script outside the route.
- **No Python harness and a single mesh level.** The deck is built interactively with MCP calls (`cad_mesh`, `mesh_select`, `inp_edit`, `cgx_run_batch` for the pads) and committed, as the spec asks. There is one mesh level, size 2 mm: size 1 takes one to two hours per squeeze. The test reads the committed `.dat` (or re-solves the committed deck when `ccx` is there) and compares the end force with `out-73`.

## Considered options

- **Curved C3D10.** Rejected for the committed run: size 2 passes ccx's undeformed check, but a 10 mm squeeze could invert one of its 86 flagged elements mid-solve. It remains the cross-check if the gap needs one.
- **A quarter cap with symmetry planes.** Rejected: it needs a cut of the CAD part or a mesh script, and `cad_mesh` meshes one solid as given.
- **A harness that drives the MCP over several sizes.** Rejected: the study shows the interactive route an agent takes; a convergence study belongs to a later step (refinement per named face, #52).

## Consequences

- The end force is +1.0 % from `out-73`, but that is partly a balance of errors: about one C3D10 through the 2 mm wall stiffens the bending, the straight-sided mesh softens it by about 4 %. Along the curve the gap is −4.0 % to +6.7 %. The study README says so next to the result.
- The whole cap can drift sideways (0.8 mm in y at the floor centre), held only by friction and the springs; `out-73`'s symmetry planes forbid it.
- There is no mesh-converged answer; it needs size 1 or a locally refined wall, which `cad_mesh` cannot do yet.
- The study is the one model in the repo without a deck generator; the root README names the exception.
