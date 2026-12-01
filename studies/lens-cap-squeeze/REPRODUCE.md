# Reproducing the lens cap squeeze yourself

A step-by-step guide to rebuilding the quarter model of this study from the STEP file, in your
own Claude Code session with the calculix MCP tools. Each step is a rough prompt, followed by
what to check before you move on. The exact values are in this folder: `quarter/squeeze-s2.inp`
(material, contact, boundary conditions, step), `quarter/pad.fbd` (the pad) and
`quarter/cad_mesh.json` (the `cad_mesh` calls). Paste them into the prompts, or leave them out to
test whether you get there on your own.

## Prerequisites

Tested on macOS (Apple Silicon).

### 1. `ccx` and the Python tools

The solver and the Python tools live in the micromamba environment `calculix-bench`, which every
model in this repo shares. Follow the IPE 200 README's
[Setup](../../benchmarks/ibeam-cantilever/README.md#setup). In short:

```sh
brew install micromamba
export MAMBA_ROOT_PREFIX="$HOME/micromamba"
micromamba create -y -f benchmarks/ibeam-cantilever/environment.yml
"$HOME/micromamba/envs/calculix-bench/bin/ccx" -v     # This is Version 2.24
```

### 2. `cgx`

cgx has no macOS package on conda-forge; build it from source with the Makefile in
[`docs/cgx-macos/`](../../docs/cgx-macos/README.md). That guide covers the Homebrew dependencies,
the build, a headless check and XQuartz. The binary ends up at
`~/src/cgx/CalculiX/cgx_2.24/src/cgx`. The images in step 11 need the cgx window, so install
XQuartz too.

### 3. Gmsh

`cad_mesh` meshes the STEP file with Gmsh (tested with 4.15):

```sh
brew install gmsh
gmsh --version
```

### 4. The calculix MCP server with `cad_mesh`

`cad_mesh` and its `cut_planes` are on the `feature/cad-mesh` branch of the fork
[acc-aqt/calculix-mcp-rs](https://github.com/acc-aqt/calculix-mcp-rs), not in the original
project. Build it with Rust (`brew install rustup`, then `rustup default stable`):

```sh
git clone -b feature/cad-mesh https://github.com/acc-aqt/calculix-mcp-rs ~/src/calculix-mcp-rs
cd ~/src/calculix-mcp-rs
cargo build --release -p calculix-mcp
```

### 5. A work folder, registered with the server

The server only reads and writes inside the folders it is given with `--root`, so make a fresh
folder and register it. From the repo root:

```sh
mkdir -p studies/lens-cap-repro/reference
cp studies/lens-cap-squeeze/slip-on-cap-73_0.step studies/lens-cap-repro/
cp studies/lens-cap-squeeze/reference/out-73-squeeze.dat studies/lens-cap-repro/reference/
printf '.calculix-mcp/\n*.frd\n' > studies/lens-cap-repro/.gitignore

claude mcp add calculix --scope local -- \
  "$HOME/src/calculix-mcp-rs/target/release/calculix-mcp" \
  --root "$PWD/studies/lens-cap-repro" \
  --ccx "ccx=$HOME/micromamba/envs/calculix-bench/bin/ccx" \
  --cgx "$HOME/src/cgx/CalculiX/cgx_2.24/src/cgx" \
  --gmsh /opt/homebrew/bin/gmsh
```

If a `calculix` server is already registered, add the new `--root` to its arguments instead
(`claude mcp get calculix` shows them). Start Claude Code in the repo and check with `/mcp` that
`calculix` is connected and lists `cad_mesh`.

## Steps

**1. Look at the part**

> Use the calculix MCP tools only. Set the models folder to `studies/lens-cap-repro`. Mesh
> `slip-on-cap-73_0.step` with `cad_mesh` at size 2, straight-sided, show me the face table, and
> tell me which faces are the floor, the outer wall, the inner wall and the fillets.

*Check:* the bounding box is x, y ∈ [−38.5, 38.5], z ∈ [0, 20], so the part is in mm. The outer
wall is the cylinder of radius 38.5.

**2. Cut to a quarter**

> Mesh it again as a quarter: `cut_planes` at the origin with normals (−1, 0, 0) and (0, −1, 0),
> keeping x ≥ 0 and y ≥ 0. Size 2, straight-sided, output `cap-s2.inp`. From the new face table,
> name the two cut faces, the outer wall and the node at the floor centre.

*Check:* the cut renumbers the faces. Two rows have `"cut": true`; the mesh has about 9657 nodes
and 4763 C3D10.

**3. Material and mesh check**

> Write `mesh-check-s2.inp`: include `cap-s2.inp` and give `Eall` TPU 95A as Neo-Hooke
> (C10 = 4.3919, D1 = 0.00923, density 1.2e-9). Run `mesh_check` and compare the volume with the
> exact quarter, 4423.4 mm³.

*Check:* one part, no inverted elements, volume within about 1 %.

**4. The finger pad**

> Write a cgx script `pad.fbd` for half a rigid finger pad at +x: a face curved in z with radius
> 10 mm, 15 mm tall and centred at z = 11.5, 12 mm wide (y from 0 to 12), 2 mm thick, 0.05 mm off
> the outer wall. Number it from node 100001 and element 50001, use HE8, and write the mesh and
> its sets. Run it with `cgx_run_batch`, then save the pad face that faces the cap as surface
> `Spad` with `mesh_select`.

**5. The squeeze deck**

> Build `squeeze-s2.inp`:
> - **Contact:** surface-to-surface between the outer wall `S_F<n>` (slave) and `Spad` (master),
>   linear penalty 1000, friction μ = 0.5 with stick slope 100.
> - **Pad:** a rigid body with its reference node at (38.55, 0, 11.5), held in y and z, rotation
>   fixed.
> - **Symmetry:** x fixed on the x = 0 cut face, y fixed on the y = 0 cut face.
> - **Spring:** one SPRING1 of 0.01 N/mm in z on the floor-centre node.
> - **Step:** one static `NLGEOM` step moving the pad −5.05 mm in x (initial 0.02, minimum 1e-6,
>   maximum 0.05, `INC=500`).
> - **Output:** U and RF of the pad's reference node at every increment; U, S and contact
>   results to the `.frd`.
>
> Check the deck with `inp_inspect`.

**6. Solve**

> Solve `squeeze-s2.inp` with `ccx_solve` and follow it with `ccx_job_status`. If it does not
> converge, run `ccx_diagnose`.

*Check:* about 2 minutes.

**7. Results**

> From the `.dat`, give me the pad's reaction force against its displacement, doubled because
> the pad is half a finger, and the force at 10 mm of squeeze. With `frd_summary` and
> `frd_query_set`, give me the peak von Mises stress and where it is.

*Check:* about 4.96 N at 10 mm.

**8. Compare with the reference**

> Compare the force curve with `reference/out-73-squeeze.dat` (node set `NREF`, also doubled) at
> every squeeze step, and give the gap at 10 mm.

*Check:* about +2.4 %.

**9. Refine the mesh**

> Repeat steps 2, 3, 5 and 6 at size 1 as `cap-s1.inp` and `squeeze-s1.inp`, and give the force
> change from size 2 to size 1. Then try size 1 without `straight_sided` (curved C3D10) and tell
> me whether `ccx` accepts it.

*Check:* size 1 takes about 17 minutes and ends near 4.87 N, +0.6 % from `out-73`.

**10. Mesh quality**

> For `cap-s2.inp` and `cap-s1.inp`, work out the tetrahedra's shape quality from their corner
> nodes: radius ratio, smallest dihedral angle and edge ratio, as median, worst 1 % and minimum,
> plus the share with a radius ratio below 0.3 and a dihedral angle below 10°. Then count how
> many elements there are through the wall thickness.

*Check:* the median radius ratio is above 0.8 at both sizes. Size 2 has about 2 % slivers and
one element through the wall; size 1 has 0.3 % and at least two.

**11. Images**

> Render with my local cgx in batch mode with XQuartz (`DISPLAY=:0`, `hcpy png`): the quarter
> model with the cut faces, the pad and the spring node marked, and the deformed cap at the end
> of the squeeze coloured by von Mises stress. Show me each PNG.

**12. Write it up**

> Write a short README: the tool calls in order, the force table (size 2, size 1, curved,
> `out-73`), the mesh-quality numbers and what they mean. Add a pytest that reads the `.dat` files
> and checks the forces stated in the README.

## Tips

- Ask Claude to record every MCP call as it goes, as `quarter/cad_mesh.json` does here. That is
  what makes the model repeatable.
- Each size-1 `.frd` is several hundred MB. Clear `.calculix-mcp/runs/` after big solves.
- Compare your numbers with the [quarter model results](README.md#quarter-model) only at the end,
  if you want to know whether you got there on your own.
