# Lens cap squeeze: the STEP route

The slip-on lens cap for a 73 mm lens, squeezed between two fingers, rebuilt from its STEP file
with the calculix MCP tools only. There is no meshing script for the part and no deck generator:
`cad_mesh` meshes the part with Gmsh and returns a face table, the faces the squeeze needs are
picked from that table by name, and the deck is put together with `inp_edit`. Only the two rigid
finger pads are meshed by a script, the small cgx script `pads.fbd`, run with `cgx_run_batch`. The question is whether this
route reproduces the hand-scripted quarter-hex squeeze model in `lens-cap-design/fea/out-73`.

**Result.** At the end of the squeeze (10 mm off the cap's diameter) each finger pushes with
4.8925 N, against 4.8440 N in `out-73`: a gap of **+1.0 %**, inside the 5 % threshold. The STEP
route gets close to the hand-scripted model, but the agreement at the end is closer than the
mesh deserves. Along the curve the gap stays between −4.0 % and +6.7 %, because both curves
step unevenly as the wall sticks and slips under the pads. When it was solved, the close
agreement at the end was read as partly a balance of errors, straight sides soft and one
tetrahedron through the wall stiff; the quarter model below measured both, and the straight
sides cost under 1 % at size 1 ([Comparison](#comparison-with-out-73)).

**Quarter model and mesh refinement.** Cut to a quarter with `cad_mesh`'s cut planes, as
`out-73` is, and meshed at the same size 2, the cap gives 4.9587 N (+2.4 % from `out-73`); the
whole cap ends 1.3 % below it and stays within about 2 % of it along the curve, so the symmetry
planes hold through the stick-slip. The quarter is cheap enough to refine: at size 1 the force
drops 1.7 % to 4.8746 N, **+0.6 %** from `out-73`. With two sizes this is a trend, not a
converged value, and `out-73`'s C3D20R mesh has its own error; but refining moves the STEP route
towards the hand-scripted model, not away from it ([Quarter model](#quarter-model)).

The study was built in three parts, [#59](https://github.com/acc-aqt/calculix-models/issues/59)
(mesh and faces), [#60](https://github.com/acc-aqt/calculix-models/issues/60) (squeeze and
comparison) and [#69](https://github.com/acc-aqt/calculix-models/issues/69) (quarter model and
mesh convergence), from the spec [#52](https://github.com/acc-aqt/calculix-models/issues/52). Why it
uses C3D10 from `cad_mesh` instead of C3D20R, straight-sided elements, the whole cap on soft
springs and no Python harness is recorded in
[ADR 0006](../../docs/adr/0006-lens-cap-step-route-modelling-choices.md).

![The squeezed cap, coloured by von Mises stress](figures/fig6-mises.png)

*The cap at the end of the squeeze, true scale, von Mises stress in MPa: the wall folds in at
the pads and the cap ovalises ([FIGURES.md](FIGURES.md), figure 6).*

## The part

`slip-on-cap-73_0.step` is a copy of the file in `lens-cap-design`, so the study stands on its
own. It holds one solid: a cup of revolution about z with a 2 mm floor and a 2 mm wall, inner
diameter 73 mm, outer diameter 77 mm, height 20 mm, and four fillets (R 1 outer floor, R 0.8
inner floor, R 0.9 at both rim edges). The STEP file declares millimetres
(`SI_UNIT(.MILLI.,.METRE.)`).

## Mesh

One `cad_mesh` call, `size` 2 mm with `straight_sided`, writes `cap.inp`: 34065 nodes and 16989
C3D10 elements in `Eall`, plus a node set `N_F<n>` and an element-face surface `S_F<n>` for each
of the 9 CAD faces. Gmsh reports no warnings.

**Millimetres kept.** The mesh's bounding box is x, y ∈ [−38.5, 38.5], z ∈ [0, 20]: outer
diameter 77 mm and height 20 mm, as the cap profile (`inner_diameter` 73 + 2 × wall 2, height
20) gives. The face table agrees: F3 is a cylinder of radius 38.5 and F7 one of radius 36.5.

**`mesh_check` passes** (`mesh-check.inp`, the mesh wrapped with the TPU 95A section): one part,
no free nodes, no inverted elements, worst corner aspect 10.4. Its volume is 17579.0 mm³; the
exact volume of the revolved profile, fillets included, is 17693.4 mm³, so the mesh is 0.65 %
short. That is the expected size of the gap: `mesh_check` counts corner nodes only, so it sees
every curved face as flat facets.

**Straight-sided elements.** By default Gmsh puts the mid-side nodes of the boundary edges on
the CAD surface. On this thin curved part that leaves elements with a negative Jacobian at every
size (86 at size 2), and `ccx` rejects some of them at sizes 3 and 1.5; under a 10 mm squeeze
any of them could invert. With `straight_sided` the mid-side nodes are edge midpoints: no
warnings, and the geometry error is the sagitta of a 2 mm chord on R 38.5, about 0.013 mm.
Node ids, elements and all face sets are the same as in the curved mesh. The price: in a wall
pressure test at size 2 ([#67](https://github.com/acc-aqt/calculix-models/issues/67)) the
straight-sided mesh deflected about 4 % more than the curved one (0.309 against 0.296 mm
linear, 0.622 against 0.608 mm with `NLGEOM`), while straight sizes 3 and 2 agreed within 1 %.
In the squeeze the difference is gone at size 1: the curved quarter at size 1 is within 0.6 % of
the straight-sided one along the whole curve ([Quarter model](#quarter-model)).

### Choosing the element size

The squeeze is nonlinear (Neo-Hookean, `NLGEOM`, contact with two rigid pads), and should take
minutes. Four sizes were meshed (curved, before `straight_sided` existed); each face kept its
name at every size (same type, area and centroid). Each mesh was then given a short `NLGEOM`
trial without contact: two 6 × 13 mm patches of the outer wall at ±x (picked from `S_F3` with
`mesh_select`) pushed 1 mm inward in 4 fixed increments, on 4 threads.

| Size (mm) | Nodes | C3D10 | Volume vs CAD | ccx Jacobian check (curved) | 4-increment NLGEOM trial |
|---|---|---|---|---|---|
| 3 | 16029 | 8028 | −0.76 % | 12 elements fail | stops at the Jacobian check |
| 2 | 34065 | 16989 | −0.65 % | passes | 37 s, 23 iterations, 1.6 s per iteration |
| 1.5 | 58867 | 29536 | −0.71 % | 75 elements fail | not run |
| 1 | 177409 | 101138 | −0.12 % | passes | 473 s, 21 iterations, 22.5 s per iteration |

Size 2 is the choice. The full squeeze at size 2 took 576 s; size 1 is about 14 times slower
per iteration, so one to two hours. At size 2 the 2 mm wall is about one quadratic tetrahedron
thick, which is stiff in bending. The trials hint at the stiffening: the force on the +x patch
after 1 mm was 6.39 N at size 2 and 5.79 N at size 1, though the patches are not the same nodes,
so this is no clean convergence measure.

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

The face names come from the STEP file's OpenCASCADE face numbers, so they stay the same when
the cap is re-meshed. The node id holds only for this mesh: `cad_mesh` is deterministic, but
another size or Gmsh version numbers the nodes differently.

## The squeeze model

`squeeze.inp` is the `out-73` squeeze on the whole cap instead of a quarter:

- **Material:** TPU 95A, Neo-Hookean, C10 = 4.3919 MPa, D1 = 0.00923 /MPa (E = 26 MPa,
  ν = 0.48), as in `out-73`.
- **Fingers:** two rigid pads (`*RIGID BODY`) at +x and −x with `out-73`'s shape: the face
  curved in z with radius 10 mm, 15 mm tall centred at z = 11.5, 24 mm wide, 2 mm thick,
  starting 0.05 mm off the outer wall. `out-73` holds half of one pad (y ≥ 0); here both pads
  are whole. Each pad's reference node moves 5.05 mm towards the axis in one `*STATIC` step
  (`0.02, 1., 1e-6, 0.05`, as `out-73`), so the diameter shrinks by 10 mm once the gap closes.
- **Contact:** surface to surface, linear pressure-overclosure 1000 MPa/mm, friction μ = 0.5
  with stick slope 100, as `out-73`. The slaves are the halves of `S_F3` at x > 0 and x < 0,
  each paired with the pad on its side.
- **Support:** none apart from soft 0.01 N/mm springs. `out-73` needs only one, in z at the floor
  centre, because its symmetry planes fix x and y. The whole cap has no symmetry planes, so six
  springs remove its six rigid-body motions before the pads grip: node 4001 in x, y and z, the
  `N_F1` node 4501 near (20, 0, 0) in y and z, and the `N_F1` node 4289 near (0, 20, 0) in z.
  At the end they carry 0.14 N in z (the floor drops 4.3 to 5.7 mm under them) and 0.015 N in
  y, and almost nothing in x, the direction of the finger force.
- `NLGEOM`.

The force per finger is the x reaction at the +x pad's reference node, read from the `.dat` file
by `force_curve.py` with the same rules as `force_deflection.py` in `lens-cap-design`. That script
doubles the reaction because the quarter model's pad is half a finger; here the pad is a whole
finger, so the reaction is not doubled.

## Comparison with out-73

`ccx` solves the deck in 576 s on 4 threads: 22 increments, 178 iterations, no cutbacks. Both
runs take the same increments, so the curves compare point by point (`results/squeeze.dat`
against `reference/out-73-squeeze.dat`):

| Squeeze (mm) | STEP route (N) | out-73 (N) | Gap |
|---|---|---|---|
| 1.06 | 0.3886 | 0.3758 | +3.4 % |
| 3.08 | 1.2658 | 1.1951 | +5.9 % |
| 5.10 | 2.2933 | 2.1488 | +6.7 % |
| 7.12 | 3.3282 | 3.2624 | +2.0 % |
| 9.14 | 4.3254 | 4.3636 | −0.9 % |
| 10.00 | 4.8925 | 4.8440 | **+1.0 %** |

The two pads push with the same force to within 0.01 %. The cap ovalises and its floor drops:
the largest displacement is 13.0 mm, at the rim on the y axis, and the floor centre moves 5.7 mm
down (5.5 mm in `out-73`). The highest von Mises stress is 1.08 MPa, on the outer wall at the −x
pad (`frd_query_set`).

**Why the gap is small at the end and up to 7 % on the way.**

- **Wall sticking and slipping.** Both curves rise in uneven steps as parts of the wall stick to
  the pads and then slip, and the steps fall at slightly different squeezes in the two meshes.
  The gap swings with them, from +6.7 % at 5.1 mm to −0.9 % at 9.1 mm. The mean gap from 1 mm on
  is +3.5 %; the 5 % threshold is met at the end of the squeeze, where it is defined.
- **Tetrahedra against hexahedra.** At size 2 the wall is one C3D10 thick, which is stiffer
  in bending than `out-73`'s C3D20R hexahedra; this pushes the STEP route's force up.
- **Straight against curved elements.** In #67's wall-pressure test at size 2 the straight-sided
  mesh was about 4 % softer than the curved one, so #60 expected a curved size-2 squeeze to land
  a few percent higher and read the +1.0 % as partly cancelling errors. The quarter could not
  check this at size 2 (`ccx` rejects the curved size-2 quarter), but at size 1 curved and
  straight agree within 0.6 % along the whole curve ([Quarter model](#quarter-model)), so the
  straight sides are not what keeps the whole cap's force low.
- **Whole cap against quarter.** The whole cap has no symmetry planes, so it can drift: the
  floor centre moves 0.8 mm in y, held only by friction and the soft springs. In `out-73` the
  symmetry planes forbid this. The drift is small next to the 10 mm squeeze.

A trustworthy answer needs a finer mesh. Size 1 on the whole cap takes one to two hours, so
the refinement is done on the quarter below.

## Quarter model

`cad_mesh` can cut the part before meshing (`cut_planes`, added in
[#68](https://github.com/acc-aqt/calculix-models/issues/68)), so the STEP route can build the
same quarter as `out-73` without a CAD edit or a mesh script. The quarter (in `quarter/`) is the
squeeze above on x ≥ 0, y ≥ 0:

- **Mesh:** `cad_mesh` with `cut_planes` (0, 0, 0) normal (−1, 0, 0) and (0, 0, 0) normal
  (0, −1, 0): each plane keeps the side its normal points away from. At size 2, straight-sided:
  9657 nodes, 4763 C3D10; at size 1: 46648 nodes, 26299 C3D10. No Gmsh warnings, and
  `mesh_check` passes both (volume 4391.4 and 4417.9 mm³, against the exact quarter 4423.4 mm³:
  −0.72 % and −0.12 %).
- **Faces by name:** the cut renumbers the faces (`quarter/cad_mesh.json`). The cut faces are
  the two rows with `"cut": true`: **F3**, the plane with normal (−1, 0, 0) at x = 0, and **F2**,
  normal (0, −1, 0) at y = 0. The outer wall is **F11**, the cylinder of radius 38.5; the floor's
  outside is F1, the plane z = 0 with normal −z.
- **Symmetry:** `N_F3` fixed in x and `N_F2` fixed in y, as `out-73`'s `Nsymx` and `Nsymy`.
- **Support:** one soft 0.01 N/mm z spring at the floor centre, as in `out-73`. The cut puts a
  node exactly on the axis: node 1 of `N_F1`, at (0, 0, 0), at both sizes.
- **Pad:** half a finger pad (y from 0 to 12 mm) at +x, 48 C3D8 from `quarter/pad.fbd` through
  `cgx_run_batch`, the shape, friction and travel of the whole-cap pads. Contact pair `S_F11`
  against the pad's curved face `Spad`. Its reaction is half a finger, so `force_curve.py`
  doubles it, as `force_deflection.py` does for `out-73`.

Size 2 solves in 97 s on 3 threads (22 increments, 138 iterations), size 1 in 17 min on 4
threads (22 increments, 165 iterations). Both follow `out-73`'s increments, so the curves compare
point by point (`quarter/results/`):

| Squeeze (mm) | Quarter size 2 (N) | Quarter size 1 (N) | Whole cap size 2 (N) | out-73 (N) |
|---|---|---|---|---|
| 1.06 | 0.3878 | 0.3800 | 0.3886 | 0.3758 |
| 3.08 | 1.2605 | 1.2327 | 1.2658 | 1.1951 |
| 5.10 | 2.3055 | 2.2470 | 2.2933 | 2.1488 |
| 7.12 | 3.3524 | 3.2722 | 3.3282 | 3.2624 |
| 9.14 | 4.3682 | 4.2986 | 4.3254 | 4.3636 |
| 10.00 | 4.9587 | 4.8746 | 4.8925 | 4.8440 |

At 10 mm the quarter at size 2 is +2.4 % from `out-73`, the whole cap is −1.3 % from the quarter,
size 1 is −1.7 % from size 2, and the quarter at size 1 is +0.6 % from `out-73`. The curved
size 1 is −0.4 % from straight, and the curved quarter at size 1 is +0.2 % from `out-73`.

**Why the quarter and the whole cap agree, and what the refinement shows.**

- **Symmetry holds.** Meshed at the same size 2 (two separate Gmsh meshes, so their elements
  differ), the whole cap and the quarter stay within −2.2 % and +1.2 % of each other along the
  whole curve, through every stick and slip; at the end the whole cap is 1.3 % softer. The floor centre drops 5.54 mm in the quarter, 5.52 mm in `out-73`
  and 5.71 mm in the whole cap, which also drifts 0.8 mm in y on its springs. The largest
  displacement, at the rim on the y axis, is 10.86 mm in the quarter and 10.80 mm in `out-73`.
  The whole cap's 13.0 mm is larger: it drifts and its floor drops further, and it may also
  tilt on its springs (its `.frd` was not kept, so the rest is not traced). The 1.3 % is the
  whole cap's extra freedom and the difference between the two meshes together; the runs do not
  separate them.
- **Size 2 is stiff.** From size 2 to size 1 the force drops by 1.3 to 3.4 % at every point of
  the curve from 0.3 mm on, 1.7 % at the end. At size 2 the wall is one C3D10 thick: 95 % of the
  quarter's wall elements (centroid between the wall faces, 5 < z < 17) touch both the inner
  wall `N_F7` and the outer wall `N_F11`. At size 1 none of them does, so there are at least
  two. One quadratic tetrahedron through the wall is too stiff in bending, as #60 suspected.
  How much of the remaining +0.6 % is still mesh error, two sizes cannot tell.
- **The gap to `out-73` closes.** The quarter at size 1 is +0.6 % from `out-73` at the end and
  between −1.7 % and +4.6 % along the curve, against −1.8 % to +7.3 % at size 2. The rest of the
  swing is the stick-slip steps, which fall at slightly different squeezes in the two meshes.
- **Straight against curved.** The curved quarter at size 2 does not solve: Gmsh flags 6
  elements with a negative Jacobian and `ccx` stops at the first increment (nonpositive jacobian
  in element 4263). At size 1 Gmsh flags 19, but `ccx` accepts them and the squeeze runs through
  in 16 min (22 increments, 164 iterations) to 4.8553 N: curved size 1 is −0.4 % from straight,
  and between −0.6 % and −0.1 % of it from 0.6 mm on. So the curved quarter at size 1 is +0.2 %
  from `out-73`. The 4 % that straight sides cost at size 2 in the wall pressure test of #67
  shrinks to under 1 % at size 1, and straight-sided C3D10 stays the right default for this
  part.

The peak von Mises stress is not converged: 1.15 MPa at size 2 (on the inner floor fillet under
the pad, `frd_query_set`), 1.29 MPa at size 1 and 1.45 MPa in `out-73`. The force is the study's
measure; the peak sits on fillets that each mesh resolves differently.

![The quarter squeezed, coloured by von Mises stress](figures/fig8-quarter-mises.png)

*The quarter at size 2 at the end of the squeeze, true scale, von Mises stress in MPa
([FIGURES.md](FIGURES.md), figure 8).*

## Tool calls

All paths are relative to the study folder, the MCP's models folder.

**Mesh and faces**

1. `models_folder` with this folder's absolute path.
2. `cad_mesh` with `step_path` `slip-on-cap-73_0.step`, `size` 3, 2, 1.5 and 1, each to
   `trial/cap-s<size>.inp`: the size study above. Each call returns the face table; the face
   names, types, areas and centroids are the same at every size.
3. `mesh_check` on a wrapper deck per size (`trial/check-s<size>.inp`): volume and quality.
4. `mesh_select` on `trial/check-s<size>.inp`, `from` `S_F3`, `box` x ∈ [30, 40] (and
   [−40, −30]), y ∈ [−3, 3], z ∈ [5, 18], saved as `nset`: the trial's pushed wall patches.
5. `ccx_solve` and `ccx_job_status` on the trial decks: the Jacobian check (one linear
   increment) and the 4-increment `NLGEOM` timing.
6. `cad_mesh` with `step_path` `slip-on-cap-73_0.step`, `output_path` `cap.inp`, `size` 2,
   `straight_sided` true, `overwrite` true: the committed mesh and `cad_mesh.json`.
7. `mesh_check` on `mesh-check.inp`: verdict OK, as above.
8. `mesh_select` on `mesh-check.inp`, `from` `S_F1`, `near` (0, 0, 0) radius 1: the faces at
   the floor centre, around node 4001.

The spring nodes were read from `cap.inp` as the `N_F1` members nearest (0, 0, 0), (20, 0, 0)
and (0, 20, 0) with a few lines of Python; the MCP has no "nearest node in a set" query.

**Squeeze deck**

9. `cgx_run_batch` with `script_path` `pads.fbd`: the two pads as 192 C3D8 bricks, nodes from
   40001 and elements from 20001 (clear of `cap.inp`), and the node sets `Npad1`, `Npad2`. The
   run's `all.msh`, `pad1.nam` and `pad2.nam` were copied out of `.calculix-mcp/cgx/<run>/`,
   `all.msh` to `trial/pads-cgx.inp`, since `inp_edit` reads `.inp` files only.
10. `inp_edit` on `trial/pads-cgx.inp`, `set_param` `NSET=Npads` on `*NODE` and `ELSET=Epads` on
    `*ELEMENT`, to `pads.inp`: cgx names them `Nall` and `Eall`, which would add the pads to the
    cap's TPU section.
11. `mesh_select` on `pads.inp`, `normal` (−1, 0, 0) within 60° and `box` x ∈ [0, 45], saved as
    surface `Spadp` in `pad1.sur`; the same with normal (1, 0, 0) and x ∈ [−45, 0] as `Spadm` in
    `pad2.sur`: the curved face of each pad, 96 faces each.
12. `mesh_select` on `mesh-check.inp`, `from` `S_F3`, `box` x ∈ [0, 40], saved as surface
    `Swallp` in `wall-p.sur`; x ∈ [−40, 0] as `Swallm` in `wall-m.sur`: 1344 + 1262 = 2606
    faces, all of `S_F3`.
13. `inp_edit` on `mesh-check.inp` to `squeeze.inp`: `insert_after` the `*SOLID SECTION` card
    with the includes, the pad reference nodes, the pad material and `*RIGID BODY` cards, the
    springs, the contact cards and the model-level `*BOUNDARY`; `append_step` with the squeeze
    step and its output requests. The deck's first comment line was then edited by hand: the
    one edit made outside the MCP tools.
14. `mesh_check` on `squeeze.inp`: verdict OK, three parts joined by `*RIGID BODY` and
    `*CONTACT PAIR`, four reference nodes.

**Solve and results**

15. `ccx_solve` on `squeeze.inp` with 4 threads, then `ccx_job_status` with `wait_s` 30 to 50
    until it finished: 576 s.
16. `frd_summary` on the job's `squeeze.frd` (296 MB, not committed): 22 increments, largest
    displacement 13.0 mm, largest von Mises stress 1.08 MPa.
17. `frd_query_set` on `+C3D10`, `stress` and `displacement`, last increment, `top_n`: the
    peaks and where they are.

The job's `squeeze.dat` is committed as `results/squeeze.dat`; the force curve comes from it.

**Quarter model** ([#69](https://github.com/acc-aqt/calculix-models/issues/69)). The runs were
made in a scratch folder inside the models folder and the files copied to `quarter/`.

18. `cad_mesh` with `step_path` `slip-on-cap-73_0.step`, `size` 2 and 1, `straight_sided` true,
    `cut_planes` `[{"point": [0, 0, 0], "normal": [-1, 0, 0]}, {"point": [0, 0, 0], "normal":
    [0, -1, 0]}]`, to `cap-s2.inp` and `cap-s1.inp`: the quarter meshes and the face table in
    `quarter/cad_mesh.json`. The same calls without `straight_sided` gave the curved meshes of
    the cross-check (`cap-s2-curved.inp` is not committed: `ccx` rejects it).
19. `mesh_check` on `mesh-check-s2.inp` and `mesh-check-s1.inp`: verdict OK, as above.
20. `cgx_run_batch` with `script_path` `pad.fbd`: half a pad as 48 C3D8 bricks, nodes from
    100001 and elements from 50001 (clear of both meshes). Its `all.msh` was copied to
    `pad-cgx.inp`, and `inp_edit` with `set_param` `NSET=Npad` on `*NODE` and `ELSET=Epad` on
    `*ELEMENT` wrote `pad.inp`.
21. `mesh_select` on `pad.inp`, `normal` (−1, 0, 0) within 60°, saved as surface `Spad` in
    `pad.sur`: the pad's curved face, 48 faces.
22. `inp_edit` on `mesh-check-s2.inp` to `squeeze-s2.inp`: `insert_after` the `*SOLID SECTION`
    card with the pad, the spring on node 1, the contact cards and the `*BOUNDARY` on `N_F3`
    (x), `N_F2` (y) and the pad nodes; `append_step` with the squeeze step. Then `inp_edit`
    `set_param` `INPUT=cap-s1.inp` on the first `*INCLUDE` to `squeeze-s1.inp` (and
    `cap-s1-curved.inp` to `squeeze-s1-curved.inp`). Outside the MCP tools, by hand: the decks'
    first comment lines, as for the whole cap, and the `mesh-check-s<n>.inp` wrappers the edits
    start from (an `*INCLUDE` of the mesh and the material and section cards, nothing else).
23. `mesh_check` on `squeeze-s2.inp`: verdict OK, two parts joined by `*RIGID BODY` and
    `*CONTACT PAIR`.
24. `ccx_solve` on each deck, `ccx_job_status` with `wait_s` 30 to 50, then `frd_summary` and
    `frd_query_set` on `+C3D10` for the peaks. The jobs' `.dat` files are committed in
    `quarter/results/`.

## Tests

`tests/test_squeeze.py` solves the committed deck with `ccx` (about ten minutes), or reads
`results/squeeze.dat` when `ccx` is not found, and checks that:

- the `out-73` `.dat` read with `force_curve.py` gives its published `force_deflection.csv`;
- the STEP route reaches the full 10 mm squeeze, and both pads push with the same force;
- this README states the gap of the force per finger at 10 mm to `out-73`'s 4.8440 N (the test
  prints it), gives the verdict on the 5 % threshold that matches the gap, and explains it in the
  comparison section. A gap above 5 % is reported and explained, not a test failure
  (spec #52).

`tests/test_quarter.py` does the same for the quarter's three runs (`ccx` takes about two minutes
for size 2 and twenty for each size-1 run, or it reads `quarter/results/`) and checks that:

- every quarter run reaches the full 10 mm squeeze;
- this README states the quarter's force per finger at size 2, its gap to `out-73` and the
  whole cap's gap to it, and explains them;
- this README states the size-1 force, how far it moved from size 2 and its gap to `out-73`;
- this README states the curved size-1 force, how far it is from the straight one and its gap to
  `out-73`.

From this folder:

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" pytest -s
micromamba run -p "$HOME/micromamba/envs/calculix-bench" ruff check
```

The environment has `ccx`, so this re-solves every deck (about half an hour). To read the
committed results instead, point `CCX` at a missing file: `CCX=none pytest -s`.

## Figures

The images are rendered with a local cgx 2.24 build (the MCP's cgx is headless) from the scripts
in `cgx/`: from this folder, `DISPLAY=:0 cgx -b cgx/fig1-mesh.fbd` writes `hcpy_1.png`, moved to
`figures/`. The result figures read `results/squeeze.frd`, a copy of the job's `.frd`. The
quarter's figures 7 and 8 are run from `quarter/` and read `quarter/results/squeeze-s2.frd`. See
[FIGURES.md](FIGURES.md).

## Files

- `slip-on-cap-73_0.step`: the part, copied from `lens-cap-design`.
- `cap.inp`: the `cad_mesh` include at size 2 (mesh, `N_F<n>`, `S_F<n>`).
- `cad_mesh.json`: the call, the mesh summary and the face table it returned.
- `mesh-check.inp`: `cap.inp` with the TPU 95A section, for `mesh_check`.
- `pads.fbd`: the cgx script for the two pads; `pads.inp`, `pad1.nam`, `pad2.nam`: its mesh and
  sets.
- `pad1.sur`, `pad2.sur`, `wall-p.sur`, `wall-m.sur`: the contact surfaces from `mesh_select`.
- `squeeze.inp`: the squeeze deck.
- `results/squeeze.dat`: the solved run's node prints (pad forces and displacements).
- `reference/out-73-squeeze.dat`: the same prints from `lens-cap-design/fea/out-73`.
- `quarter/`: the quarter model. `cap-s2.inp`, `cap-s1.inp`: the cut `cad_mesh` includes at sizes
  2 and 1; `cad_mesh.json`: the calls and the face table; `mesh-check-s<n>.inp`: the meshes with
  the TPU 95A section; `pad.fbd`, `pad.inp`, `pad.sur`: the half pad; `squeeze-s2.inp`,
  `squeeze-s1.inp`: the squeeze decks; `results/`: their `.dat` files. `mesh-check-s1-curved.inp`,
  `squeeze-s1-curved.inp` and `results/squeeze-s1-curved.dat`: the curved size-1 cross-check. Its
  mesh, `cap-s1-curved.inp` (about 5 MB), is not committed: make it again with the third call in
  `cad_mesh.json`.
- `REPRODUCE.md`: setup and step-by-step prompts to rebuild the quarter model yourself.
- `force_curve.py`: the force-curve reader; `ccx_run.py`: solves a deck for the tests;
  `tests/`: the comparisons.
- `cgx/`, `figures/`, `FIGURES.md`: the images.
