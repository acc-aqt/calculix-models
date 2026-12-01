# CalculiX models

I am learning the finite element method by building models in [CalculiX](http://www.calculix.de/)
and checking them. The benchmarks have a known answer, from closed-form beam theory or a
published NAFEMS reference value, and each one passes or fails against it on a coarse, medium and
fine mesh. The studies are my own models, built around an engineering question, and verified
wherever a part of them can be. The first study is a tennis racket impact in explicit dynamics.
Every model is a small Python harness that writes the deck, runs `ccx` and writes a committed
report with its figures.

![σ_xx on the IPE 200 cantilever in torsion, fine mesh: warping stresses in the flanges](benchmarks/ibeam-torsion/figures/fig5-stress-render.png)

*Warping normal stress σ_xx in the IPE 200 cantilever under a tip torque, fine mesh: the fixed
root face restrains warping, so the flanges bend laterally in opposite directions
([IPE 200 torsion figures](benchmarks/ibeam-torsion/FIGURES.md)).*

## Benchmarks

Models with a known answer. Every one passes its verdict rule; the headline errors are the fine
mesh level's, from each committed report.

| Model | Physics | Elements | Reference | Headline error, fine mesh | Details |
|---|---|---|---|---|---|
| IPE 200 cantilever | Static bending of a solid I-beam under a tip load | C3D20R | Timoshenko beam theory | δ -0.035 %, σ_xx -0.004 % | [README](benchmarks/ibeam-cantilever/README.md), [report](benchmarks/ibeam-cantilever/REPORT.md) |
| CHS 168.3 × 8 tube cantilever | Static bending of a solid tube under a tip load | C3D20R | Timoshenko beam theory with Cowper's κ | δ -0.007 %, σ_xx +0.076 % | [README](benchmarks/tube-cantilever/README.md), [report](benchmarks/tube-cantilever/REPORT.md) |
| IPE 200 cantilever in torsion | Static mixed torsion with restrained warping | C3D20R | Vlasov thin-walled torsion | φ(L) +5.73 %, σ_w +4.10 % | [README](benchmarks/ibeam-torsion/README.md), [report](benchmarks/ibeam-torsion/REPORT.md) |
| NAFEMS LE10 thick plate | Static 3D stress in a thick plate under pressure | C3D20R | Published NAFEMS reference value | σ_yy(D) -0.33 % | [README](benchmarks/le10-thick-plate/README.md), [report](benchmarks/le10-thick-plate/REPORT.md) |

The torsion errors are larger by design: the targets come from thin-walled theory and the model
is a solid section, and the report explains the gap.

## Studies

My own models, built around an engineering question, verified or validated where possible.

| Study | Physics | Stage and verdict | Details |
|---|---|---|---|
| Tennis impact | Explicit dynamics of a pre-tensioned racket string bed and a rubber ball, later hitting it | Stage 1 of 4, the string bed: verified against a tension-net reference, PASS. Stage 2, the ball: calibrated to the ITF forward-deformation band, PASS | [README](studies/tennis-impact/README.md), [stage-1 report](studies/tennis-impact/REPORT.md), [stage-2 report](studies/tennis-impact/REPORT-stage2.md) |

## What I learned

- **IPE 200 cantilever.** A solid model checked against 1D beam theory is a stronger test than a
  beam element checked against the theory it is built on, and ccx expands beam elements into
  solids anyway ([ADR 0001](docs/adr/0001-solid-c3d20r-over-beam-elements.md)). On a
  straight-edged section in linear bending, C3D20R bricks reproduce the field almost exactly, so
  the three mesh levels agree to within 0.01 % and the convergence study says little.
- **CHS tube cantilever.** A curved section makes refinement matter: the mesh approximates the
  circle while the targets use the exact annulus. Cowper's shear coefficient matched a prototype
  solve to 0.007 %, the thin-wall κ = 0.5 only to 0.30 %, and a stress fitted over every midspan
  node doesn't depend on where a single node sits
  ([ADR 0002](docs/adr/0002-tube-cantilever-benchmark.md)).
- **IPE 200 torsion.** `*DISTRIBUTING COUPLING` drops a moment in ccx 2.24 without a warning, so
  the torque goes in through `*COUPLING` + `*DISTRIBUTING` and a guard catches a zero twist
  ([ADR 0003](docs/adr/0003-torsion-coupling.md)). A solid section converges to its own answer,
  a few percent from thin-walled theory, mostly because Σbt³/3 has no end correction.
- **NAFEMS LE10 thick plate.** Without a closed-form target, a published reference value needs
  its provenance stated, and sanity guards on the mesh volume and the reaction balance stand in
  for the analytical cross-checks ([ADR 0004](docs/adr/0004-published-reference-value.md)).
- **Tennis impact, stage 1.** T3D2 trusses don't work in an explicit step, because ccx expands
  them into bricks tied by MPCs; spring chains with the pre-tension built into their curve do
  ([ADR 0005](docs/adr/0005-string-bed-as-springa-chains.md)). An explicit run needs its own
  stable time increment (`DIRECT`), a slow ramp and hold for a static answer, and an energy
  balance to trust it.
- **Tennis impact, stage 2.** A real ball is hollow, pressurised and lossy, and ccx 2.24
  explicit can model none of that: shells are expanded, there is no gas cavity, and the only
  damping, Rayleigh α, slows the ball in flight as much as in the contact. So the ball is a
  lossless solid sphere calibrated to the ITF squeeze test
  ([ADR 0006](docs/adr/0006-lossless-calibrated-solid-ball.md)). Calibrated statically, it still
  leaves the plate sooner than a real ball, because a solid sphere stiffens as it squashes.

## Workflow

Every model follows the same path:

1. A Python deck generator writes the CalculiX input deck (`.inp`) from a parameters module.
2. `ccx` solves it.
3. Python readers pull the results out of the `.frd` and `.dat` files.
4. The harness compares them with the reference and writes `REPORT.md`; a figures command writes
   `FIGURES.md` and `figures/`. Both are committed, so they render on GitHub.

Each model runs on three mesh levels, coarse, medium and fine, as a convergence study. A
benchmark's verdict is decided on the fine level; each report states its own rule. The terms are
defined in [GLOSSARY.md](GLOSSARY.md), and the design decisions are recorded in
[docs/adr/](docs/adr/).

## Setup

Tested on macOS (Apple Silicon) with CalculiX `ccx` 2.24, Python 3.12, numpy, PyVista,
matplotlib, pytest and ruff in one micromamba environment, `calculix-bench`, which every model
shares. The IPE 200 README's [Setup](benchmarks/ibeam-cantilever/README.md#setup) section walks
through installing it; each model's README then covers running it, its tests and its figures.

The models were set up and inspected through the
[calculix-mcp-rs](https://github.com/carlomontec/calculix-mcp-rs) MCP server in Claude Code.

The root tests check this README against the models and their reports. From the repository root:

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" pytest tests
```

## Repository layout

- [`benchmarks/`](benchmarks/): models with a known answer, one folder each.
- [`studies/`](studies/): my own models built around an engineering question.
- [`docs/adr/`](docs/adr/): architecture decision records, one per design decision.
- [`GLOSSARY.md`](GLOSSARY.md): the domain terms shared by every model.
- [`docs/upstream/`](docs/upstream/): findings about the `calculix-mcp-rs` server.
