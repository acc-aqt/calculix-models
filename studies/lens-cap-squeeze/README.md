# Lens cap squeeze: the STEP route (draft)

> **In progress.** This README covers part 1 of the study
> ([#59](https://github.com/acc-aqt/calculix-models/issues/59)): mesh the STEP file and pick the
> faces by name. Part 2 ([#60](https://github.com/acc-aqt/calculix-models/issues/60)) builds the
> squeeze deck, solves it and compares it with the hand-scripted model. See the spec,
> [#52](https://github.com/acc-aqt/calculix-models/issues/52).

The slip-on lens cap for a 73 mm lens, squeezed between two fingers, rebuilt from its STEP file
with the calculix MCP tools only. There is no meshing script and no deck generator: `cad_mesh`
meshes the part with Gmsh and returns a face table, and the faces the squeeze needs are picked
from that table by name. The question is whether this route reproduces the hand-scripted
quarter-hex squeeze model in `lens-cap-design/fea/out-73`.

## The part

`slip-on-cap-73_0.step` is a copy of the file in `lens-cap-design`, so the study stands on its
own. It holds one solid: a cup of revolution about z with a 2 mm floor and a 2 mm wall, inner
diameter 73 mm, outer diameter 77 mm, height 20 mm, and four fillets (R 1 outer floor, R 0.8
inner floor, R 0.9 at both rim edges). The STEP file declares millimetres
(`SI_UNIT(.MILLI.,.METRE.)`).

## Mesh

One `cad_mesh` call, `size` 2 mm, writes `cap.inp`: 34065 nodes and 16989 C3D10 elements in
`Eall`, plus a node set `N_F<n>` and an element-face surface `S_F<n>` for each of the 9 CAD faces.

**Millimetres kept.** The mesh's bounding box is x, y ∈ [−38.5, 38.5], z ∈ [0, 20]: outer
diameter 77 mm and height 20 mm, as the cap profile (`inner_diameter` 73 + 2 × wall 2, height
20) gives. The face table agrees: F3 is a cylinder of radius 38.5 and F7 one of radius 36.5.

**`mesh_check` passes** (`mesh-check.inp`, the mesh wrapped with the TPU 95A section): one part,
no free nodes, no inverted elements, worst corner aspect 10.4. Its volume is 17579.0 mm³; the
exact volume of the revolved profile, fillets included, is 17693.4 mm³, so the mesh is 0.65 %
short. That is the expected size of the gap: `mesh_check` counts corner nodes only, so it sees
every curved face as flat facets.

### Choosing the element size

The squeeze in #60 is nonlinear (Neo-Hookean, `NLGEOM`, contact with two rigid pads), and should
take minutes. Four sizes were meshed; each face kept its name at every size (same type, area and
centroid). Each mesh was then given a short `NLGEOM` trial without contact: two 6 × 13 mm patches
of the outer wall at ±x (picked from `S_F3` with `mesh_select`) pushed 1 mm inward in 4 fixed
increments, on 4 threads.

| Size (mm) | Nodes | C3D10 | Volume vs CAD | ccx Jacobian check | 4-increment NLGEOM trial |
|---|---|---|---|---|---|
| 3 | 16029 | 8028 | −0.76 % | 12 elements fail | stops at the Jacobian check |
| 2 | 34065 | 16989 | −0.65 % | passes | 37 s, 23 iterations, 1.6 s per iteration |
| 1.5 | 58867 | 29536 | −0.71 % | 75 elements fail | not run |
| 1 | 177409 | 101138 | −0.12 % | passes | 473 s, 21 iterations, 22.5 s per iteration |

Size 2 is the choice. The hand-scripted quarter model (11717 nodes, 4096 C3D20R) takes about
5 minutes for its 22 increments. At 1.6 s per iteration, a squeeze of 25–40 increments at 6–10
iterations each comes to roughly 5–10 minutes before contact overhead. Size 1 would put about two
elements through the wall, but it is about 14 times slower per iteration, so one to two hours
for the full squeeze before contact. At size 2 the 2 mm wall is about one quadratic tetrahedron
thick, which is stiff in bending; #60 should keep that in mind when it compares the force with
the hexahedral model. The trials hint at the stiffening: the force on the +x patch after 1 mm was 6.39 N at size 2 and 5.79 N at size 1,
but the patches are not the same nodes, so this is no clean convergence measure.

### Two `cad_mesh` problems found here

Both stop `ccx` from reading the mesh as written. The size trials above used a trial-only copy
of each mesh (`trial/`, not committed) with the coordinates reformatted; `cap.inp` is the tool's
output unchanged. #60 needs both fixed in the MCP before it can solve.

1. **Coordinates longer than 20 characters.** `cad_mesh` writes each coordinate with Rust's
   `{}` format, which never uses an exponent, so floating-point noise near zero comes out as
   `0.0000000000000006661338147751`. `ccx` stops with `*ERROR reading *NODE. Nodal coefficient
   contains more than 20 characters` (271 such fields in `cap.inp`). The block-with-hole fixture
   of the MCP tests never produced such a value.
2. **Curved C3D10 elements with a nonpositive Jacobian.** Gmsh places the mid-side nodes on the
   CAD surface and warns about elements with a negative Jacobian at every size (55, 86, 83 and 64
   at sizes 3, 2, 1.5, 1). `ccx` rejects 12 of them at size 3 and 75 at size 1.5; sizes 2 and 1
   pass its check in the undeformed state. A direct Gmsh run shows that
   `Mesh.HighOrderOptimize = 2` does not clear all of them, while `Mesh.SecondOrderLinear = 1`
   (straight mid-side nodes) does. Size 2 works today, but a robust fix belongs in `cad_mesh`.

## Faces by name

`cad_mesh` returns this table (`cad_mesh.json` holds the full output):

| Face | Type | Area (mm²) | Centroid z (mm) | Normal, axis, radius | Nodes | What it is |
|---|---|---|---|---|---|---|
| F1 | plane | 4417.86 | 0 | normal (0, 0, −1) | 5327 | outside of the floor |
| F2 | torus | 376.39 | 0.37 | | 905 | outer floor-to-wall fillet, R 1 |
| F3 | cylinder | 4378.44 | 10.05 | axis z, R 38.5 | 5454 | **outer wall** |
| F4 | torus | 339.08 | 19.67 | | 876 | outer rim fillet, R 0.9 |
| F5 | plane | 47.12 | 20 | normal (0, 0, 1) | 711 | rim top |
| F6 | torus | 327.12 | 19.67 | | 855 | inner rim fillet, R 0.9 |
| F7 | cylinder | 3738.18 | 10.95 | axis −z, R 36.5 | 4806 | inner wall, over the lens |
| F8 | torus | 285.90 | 2.29 | | 800 | inner floor-to-wall fillet, R 0.8 |
| F9 | plane | 4003.93 | 2 | normal (0, 0, 1) | 4912 | inside of the floor |

Every centroid is on the z axis (the faces are full revolutions). The tori are told apart by
their centroid height and area: the profile's fillets are R 1 at the outer floor, R 0.8 at the
inner floor and R 0.9 at the rim.

- **Pad contact surface: `S_F3`.** The fingers press the outer wall, the only cylinder of radius
  38.5. The pads (15 mm tall, centred at z = 11.5) reach from z = 4 to 19, inside F3's straight
  part, z = 1 to 19.1.
- **Floor-centre spring node: node 4001 in `N_F1`**, at (0.291, −0.177, 0), 0.34 mm from the
  axis. F1 is the floor's outside, the plane with normal −z at z = 0; Gmsh puts no node exactly
  on the axis, so the spring goes on the `N_F1` node nearest (0, 0, 0). It is a mid-side node.
  `mesh_select` from `S_F1` near (0, 0, 0) within 1 mm finds the two element faces around it.

The face names come from the STEP file's OpenCASCADE face numbers, so they stay the same when
the cap is re-meshed. The node id holds only for this mesh: `cad_mesh` is deterministic (a second
run at size 2 wrote the same file byte for byte), but another size or Gmsh version numbers the
nodes differently.

![The cap meshed at size 2 mm](figures/fig1-mesh.png)

*The cap meshed at size 2 mm with 16989 C3D10 elements ([FIGURES.md](FIGURES.md), figure 1).*

## Tool calls

All paths are relative to the study folder, the MCP's models folder.

1. `models_folder` with this folder's absolute path.
2. `cad_mesh` with `step_path` `slip-on-cap-73_0.step`, `size` 3, 2, 1.5 and 1, each to
   `trial/cap-s<size>.inp`: the size study above. Each call returns the face table; the face
   names, types, areas and centroids are the same at every size.
3. `mesh_check` on a wrapper deck per size (`trial/check-s<size>.inp`): volume and quality.
4. `mesh_select` on `trial/check-s<size>.inp`, `from` `S_F3`, `box` x ∈ [30, 40] (and
   [−40, −30]), y ∈ [−3, 3], z ∈ [5, 18], saved as `nset`: the trial's pushed wall patches.
5. `ccx_solve` and `ccx_job_status` on the trial decks: the Jacobian check (one linear
   increment) and the 4-increment `NLGEOM` timing.
6. `cad_mesh` with `step_path` `slip-on-cap-73_0.step`, `output_path` `cap.inp`, `size` 2: the
   committed mesh and `cad_mesh.json`.
7. `mesh_check` on `mesh-check.inp`: verdict OK, as above.
8. `mesh_select` on `mesh-check.inp`, `from` `S_F1`, `near` (0, 0, 0) radius 1: the faces at
   the floor centre, around node 4001.
9. `inp_inspect` on `mesh-check.inp`: the nine `N_F<n>` sets and their sizes.

The spring node was read from `cap.inp` as the `N_F1` member nearest (0, 0, 0) with a few lines
of Python; the MCP has no "nearest node in a set" query.

## Figures

The images are rendered with a local cgx 2.24 build (the MCP's cgx is headless) from the scripts
in `cgx/`: from that folder, `DISPLAY=:0 cgx -b fig1-mesh.fbd` writes `hcpy_1.png`, moved to
`figures/`. See [FIGURES.md](FIGURES.md).

## Files

- `slip-on-cap-73_0.step`: the part, copied from `lens-cap-design`.
- `cap.inp`: the `cad_mesh` include at size 2 (mesh, `N_F<n>`, `S_F<n>`).
- `cad_mesh.json`: the call, the mesh summary and the face table it returned.
- `mesh-check.inp`: `cap.inp` with the TPU 95A section, for `mesh_check`.
- `cgx/`, `figures/`, `FIGURES.md`: the images.
