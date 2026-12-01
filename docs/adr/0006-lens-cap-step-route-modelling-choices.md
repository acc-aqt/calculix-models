---
status: accepted
---

# Build the lens-cap squeeze from cad_mesh's straight-sided C3D10, as a whole cap on soft springs, without a Python harness

## Context

The lens-cap study (`studies/lens-cap-squeeze`, spec #52) asks whether the STEP route, a model built from a CAD part with the calculix MCP tools only, reproduces the hand-scripted quarter-hex squeeze model `out-73` in `lens-cap-design`. A reader of this repo will expect what the other models do: C3D20R bricks (ADR 0001), symmetry planes where the part allows them, and a Python harness that writes the deck and runs several mesh levels. The STEP route cannot give all of that, and the study is about the route as it is.

## Decision

- **C3D10 from `cad_mesh`, not C3D20R.** `cad_mesh` meshes a solid with Gmsh into 10-node tetrahedra only. ADR 0001's C3D20R would need a hand-written hex meshing script, which is the step the STEP route removes. The tetrahedra are a finding to measure against `out-73`, not a choice to hide.
- **Straight-sided elements (#67).** With mid-side nodes on the curved CAD surface, Gmsh reports elements with a negative Jacobian on this thin cap at every size (86 at size 2), and ccx rejects some of them at sizes 3 and 1.5. `straight_sided` puts the mid-side nodes at edge midpoints: no such elements, a geometry error of about 0.013 mm at size 2. The price was about 4 % more deflection than the curved mesh in a wall pressure test at size 2 (0.309 against 0.296 mm linear). In the squeeze it is small: at size 1 the curved quarter's force is within 0.6 % of the straight-sided one along the whole curve (#69); at size 2 the curved quarter does not get past `ccx`'s Jacobian check, so the squeeze gives no size-2 comparison.
- **The whole cap on six soft springs, not symmetry planes.** `out-73` is a quarter with symmetry planes and one z spring at the floor centre. The STEP route meshes the part as the STEP file holds it, so the cap is whole, with both pads; six 0.01 N/mm springs on `N_F1` nodes (three nodes, x/y/z, y/z and z) remove the rigid-body motions before the pads grip. Cutting the part into a quarter needed a CAD edit or a mesh script outside the route when this was decided; `cad_mesh`'s `cut_planes` (#68) now does it, and the quarter is the study's second model (see Considered options).
- **No Python harness and a single mesh level.** The deck is built interactively with MCP calls (`cad_mesh`, `mesh_select`, `inp_edit`, `cgx_run_batch` for the pads) and committed, as the spec asks. The whole cap has one mesh level, size 2 mm: size 1 takes one to two hours per squeeze. The mesh check is done on the quarter (#69), at sizes 2 and 1 and curved at size 1, which costs about a quarter as much. The test reads the committed `.dat` (or re-solves the committed deck when `ccx` is there) and compares the end force with `out-73`.

## Considered options

- **Curved C3D10.** Rejected for the committed run: size 2 passes ccx's undeformed check, but a 10 mm squeeze could invert one of its 86 flagged elements mid-solve. It was used as the cross-check on the quarter (#69): the curved quarter at size 2 stops at the Jacobian check, and at size 1 it changes the end force by −0.4 %.
- **A quarter cap with symmetry planes.** Rejected at first: it needed a cut of the CAD part or a mesh script, and `cad_mesh` meshed one solid as given. Since #68 `cad_mesh` cuts the part itself (`cut_planes`), so #69 added the quarter next to the whole cap rather than in its place: the whole cap stays the committed demo of a part taken as the STEP file holds it, and the quarter carries the symmetry check and the mesh refinement.
- **A harness that drives the MCP over several sizes.** Rejected: the study shows the interactive route an agent takes; a convergence study belongs to a later step (refinement per named face, #52).

## Consequences

- The end force is +1.0 % from `out-73`. Along the curve the gap is −4.0 % to +6.7 %. #60 read the +1.0 % as partly a balance of errors (one C3D10 through the wall stiff, straight sides soft); the quarter (#69) measured both. The quarter's force drops 1.7 % from size 2 (one C3D10 through the wall) to size 1 (two or more), so the size-2 mesh is stiff. The whole cap ends 1.3 % below the quarter meshed at the same size (separate Gmsh meshes, so the 1.3 % mixes the whole cap's extra freedom with the mesh difference), which is why it lands closer to `out-73` than the quarter's +2.4 %. Straight sides cost under 1 % at size 1 (curved is −0.4 % from straight); the 4 % of the wall-pressure test at size 2 does not carry over to the squeeze at size 1.
- The whole cap can drift sideways (0.8 mm in y at the floor centre), held only by friction and the springs; `out-73`'s symmetry planes forbid it.
- The refined answer comes from the quarter at size 1 (two sizes, not a full convergence study): +0.6 % from `out-73` straight-sided, +0.2 % curved, so on a refined mesh the STEP route lands within 1 % of the hand-scripted model, whose C3D20R mesh has its own error. Curved C3D10 is still not the default: at size 2 the curved quarter stops at `ccx`'s Jacobian check, and at size 1 it changes the force by under 1 %.
- One mesh level is still the rule for the whole cap; size 1 there takes one to two hours, and the quarter carries the mesh check for a quarter of the cost.
- The study is the one model in the repo without a deck generator; the root README names the exception.
