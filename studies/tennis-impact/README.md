# Tennis impact study: string bed and ball

A pre-tensioned racket string bed, solved in explicit time with CalculiX `ccx` 2.24
(`*DYNAMIC, EXPLICIT`). This is a study, not a benchmark: it is built around an engineering
question of its own, a tennis ball hitting a stringed racket, and the full impact has no known
answer to check against. Stage 1 has a verification step instead: the string bed is checked
against a tension-net reference, a small numpy model of the same string bed that doesn't use
`ccx`. It is the first explicit-dynamics model in this repo; the benchmarks are static solves.
This one has to deal with the critical time increment, ramped loads and energy balance, and the
sections below explain each of these choices. The study asks where on the strings of a free
racket the ball bounces best, and gets there in four stages. Stages 1 and 2 are done:

- **Stage 1, the string bed** (this page down to [Stage 2](#stage-2-the-ball)): verified
  against the tension-net reference, [REPORT.md](REPORT.md). See
  [issue #39](https://github.com/acc-aqt/calculix-models/issues/39) for the full spec and
  [ADR 0005](../../docs/adr/0005-string-bed-as-springa-chains.md) for why the strings are spring
  chains and not trusses.
- **Stage 2, the ball** ([Stage 2](#stage-2-the-ball)): a solid rubber ball calibrated to the
  ITF forward-deformation test, squeezed between two plates and dropped onto one,
  [REPORT-stage2.md](REPORT-stage2.md). See
  [issue #50](https://github.com/acc-aqt/calculix-models/issues/50) for the spec and
  [ADR 0006](../../docs/adr/0006-lossless-calibrated-solid-ball.md) for why the ball is solid
  and lossless.

## The model

- **Units.** N, mm, s, tonne (t), MPa, so densities are in t/mm³. Unlike the static benchmarks,
  this study has mass, so the tonne matters: 1 N = 1 t·mm/s².
- **String bed.** 16 main strings along the head's long axis (x) and 19 cross strings along y,
  each set evenly spaced across an elliptical head with semi-axes 165 mm (x) and 124 mm (y), in
  the z = 0 plane. Main and cross strings share a node at every crossing, so the string bed
  moves as one connected structure. The sliding and friction of a real woven bed are left out.
- **String.** Nylon-like: d = 1.3 mm, E = 5000 MPa, ρ = 1.14·10⁻⁹ t/mm³, so EA = 6636.6 N and
  μ = ρA = 1.5131·10⁻⁹ t/mm.
- **Springs with built-in pre-tension.** Each string is a chain of SPRINGA elements, one per
  segment. Each `*SPRING, NONLINEAR` force–elongation curve passes through
  (T₀ − k·L_e, −L_e), (T₀, 0) and (T₀ + k·L_e, L_e), with k = EA/L_e and T₀ = 250 N. A spring
  at zero elongation already pulls with T₀, so the bed is pre-tensioned from time zero without a
  static step, and the string keeps its axial stiffness on both sides of zero elongation.
  Segments of different lengths get their own element set and curve.
- **Lumped masses.** A MASS element at every string node carries half of μ·L_e from each segment
  the node touches, so the bed's mass equals the strings' mass.
- **Clamped frame.** Each string ends where its line meets the head ellipse, and those 70 end
  nodes are fixed in x, y and z. The frame is rigid in stage 1. The other nodes are free in all
  three directions.
- **Centre node.** The crossing nearest the head centre, at (0, −7.29) mm. There are 16 main
  strings, an even number, so none runs along y = 0 and there is no crossing at the centre
  itself. The generator picks the nearest crossing, and the lowest node id when two are equally
  near.
- **Mesh levels**, as spring segments per bay (the part of a string between neighbouring
  crossings, or between a crossing and the head ellipse): coarse 1, medium 2, fine 4. On coarse
  the bed has 330 nodes, 555 SPRINGA segments and 330 MASS elements. Splitting the bays doesn't
  change the stiffness at the crossings, but it does put more mass points along each string, so
  the frequency converges.

All parameters are in `benchmark_parameters.py`. The tension-net reference is in
`reference.py`. The deck generator, `deck.py`, also exposes the node sets (`CLAMPED`,
`CENTRE`, `CROSSING`, `NALL`) for the later stages.

![Figure 1, coarse 1/bay: String bed](figures/fig1-model-coarse.png)

*The coarse string bed seen from +z: the clamped ends are red and the centre node is blue
([FIGURES.md](FIGURES.md), figure 1).*

## The explicit-analysis choices

### The stability limit and the safety factor

An explicit solver (central differences) is only stable while the time increment is below
2/ω_max, where ω_max is the highest natural frequency of the discretised model. For a single
mass m on a spring k that limit is 2·√(m/k). Above it, any small error grows at every step and
the run blows up.

The deck generator computes the limit itself. Δt_crit is the smallest 2·√(m_n / R_n) over the
free nodes, where m_n is the nodal mass and R_n is the row sum of the node's stiffness. Every
attached segment adds (EA + T₀)/L_e, the axial and the pre-tension stiffness, and adds it once
more as the coupling to its other end, unless that end is clamped. This is a Gershgorin bound,
so it is never above the exact 2/ω_max. On coarse it gives 3.74 µs against the exact 5.16 µs.
The run then uses Δt = 0.5 × Δt_crit, a safety factor of 0.5 on a bound that is already
conservative:

| Mesh level | Δt_crit (s) | Δt (s) |
|---|---:|---:|
| coarse | 3.740e-06 | 1.870e-06 |
| medium | 5.042e-07 | 2.521e-07 |
| fine | 2.183e-07 | 1.092e-07 |

The limit is set by the stiffest, lightest node, and those are next to the frame. A short
segment is both stiff (k ∝ 1/L_e) and light (m ∝ L_e). So splitting the bays shrinks Δt
faster than the segment count grows, and the fine level needs about 17 times more increments
per period than coarse.

### Why `DIRECT`

Every run uses `*DYNAMIC, EXPLICIT, DIRECT` with the computed Δt. Without `DIRECT`, ccx picks the
increment itself, but its automatic increment counts only solid elements. A bed of springs and
point masses has none. In the probes ccx then reported a "volumetric Courant" increment of
about 6·10²⁹ s and took a single step across the whole run. `DIRECT` makes ccx use the given Δt
as it is. Every step also uses `NLGEOM`.

### A static answer from an explicit solver: ramp and hold

An explicit solver has no static step. To get the centre stiffness, the quasi-static run
applies a centre load F = 2.5 N in +z through an `*AMPLITUDE` that ramps it up linearly over
10 periods of the reference fundamental, then holds it for 5 more. A load that rises slowly
compared with the bed's lowest period barely excites it, so the bed follows the load almost
statically. F is small, giving a deflection of about 0.1 mm, so the response stays linear.

There is no damping, so the small oscillation the ramp leaves behind never dies out. The centre
stiffness is therefore F ÷ the **mean** centre-node deflection over the hold window, which
averages that oscillation out. It is compared with F / w_centre from the tension-net
reference's linear solve K·w = F·e_centre.

![Figure 6, coarse 1/bay: Quasi-static run during the hold](figures/fig6-hold-coarse.png)

*The coarse bed at the end of the hold, displacements 300× enlarged: the bed tents to a point
under the load ([FIGURES.md](FIGURES.md), figure 6).*

### A frequency from a mode-shaped initial velocity

The free-vibration run starts the undeformed bed with a z-velocity at every free node in the
shape of the reference's fundamental mode, scaled so that the bed swings out to 0.1 mm. A bed
started like this vibrates mainly in that one mode. Plucking it at one point would excite many
modes at once. So the centre node's displacement is close to a clean sine, and the frequency is
simply 1 / (2 × the mean time between its zero crossings) over 10 periods. U and V are printed
at least 20 times per period (25 by default), which is enough to resolve each crossing.

![Figure 4, coarse 1/bay: Initial velocity of the free-vibration run](figures/fig4-initial-velocity-coarse.png)

*The initial velocity field on coarse: largest in the middle and falling to 0 at the clamped
ends, with no node line ([FIGURES.md](FIGURES.md), figure 4).*

### Sanity guards and the broken variants that trip them

A quietly wrong explicit run can still produce a plausible frequency, so two sanity guards check
every run and stop `benchmark.py` with exit code 2 and no report:

- **Tension guard (rest run).** The rest run applies no load for 3 reference periods. Every
  clamped-end tension, |RF| printed to the `.dat`, must stay within 0.5 % of T₀ at every printed
  time. A spring curve that misses (T₀, 0), a missing support or an unstable increment moves it
  far more than that.
- **Energy-drift guard (free-vibration run).** Nothing adds or removes energy, so the kinetic
  plus spring energy must stay within 1 % of its initial value. ccx has no energy print card, so
  both energies are computed in Python from the printed U and V and the known spring curves. In the
  committed report the drift is 0.0024 % on coarse and 0.0000 % on medium and fine. A time
  increment above the stability limit makes the energy grow without bound.

The tests solve broken variants of the deck (`tests/broken_variants.py`). One shifts every
spring curve up by 2.5 N, 1 % of T₀, so the strings sit at 252.5 N, and this trips the tension
guard. The other runs the coarse free vibration at Δt = 1.6 × Δt_crit. Δt_crit is within 1.5×
of the exact limit on coarse, so this steps past it, and the energy-drift guard trips.

## Results

From the committed [REPORT.md](REPORT.md) (ccx 2.24, all three levels):

| Mesh level | Tension guard (%) | k (N/mm) | k reference (N/mm) | k error (%) | f (Hz) | f reference (Hz) | f error (%) | f fine reference (Hz) | Energy drift (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| coarse | 0.0000 | 26.54 | 26.54 | +0.0008 | 776.14 | 776.13 | +0.0001 | 777.08 | 0.0024 |
| medium | 0.0000 | 26.54 | 26.54 | +0.0004 | 776.86 | 776.86 | +0.0002 | 777.08 | 0.0000 |
| fine | 0.0000 | 26.54 | 26.54 | +0.0006 | 777.04 | 777.04 | +0.0002 | 777.08 | 0.0000 |

The tension-net check is the study's verification step, and its verdict is **PASS**: on every
level the centre stiffness is within ±2 % and the frequency within ±1 % of the tension-net
reference at the same discretisation. There is no verdict unless all three levels were run.
The **Fine reference frequency** (the "f fine reference" column) is the reference at 8 segments
per bay, for information only. The gap between f and it is mostly the level's discretisation
error, while the f error is the solver's. Published measurements put real string beds at
roughly 500–600 Hz. That range is a plausibility check for information only, not part of the
verdict.

The reference itself is checked on a single string. There it reproduces δ = FL/4T for a centre
load and f₁ = (1/2L)·√(T/μ) once the string has enough segments (`tests/test_reference.py`). In
the probes, a single 300 mm string of 30 SPRINGA segments in ccx gave f₁ = 675.7 Hz against the
formula's 677.5 Hz, and its end tension stayed at 250.0 N.

## Gotchas found probing ccx 2.24

These are why the model looks the way it does. Issue #39 records all three, and it is also
where the stage-2 ball is required to be solid elements. ADR 0005 records the first two, the
T3D2 expansion and the thermal pre-tension.

- **T3D2 trusses don't work in an explicit step.** ccx expands every T3D2 truss into C3D20R
  bricks tied to the truss nodes by mean-rotation MPCs. The explicit procedure rejects them with
  "linear and nonlinear MPC's depend on each other", or stops on a `umpc_mean_rot` node that is
  not in the deck. Shells and B31 beams are expanded too, so they hit the same problem, and the
  stage-2 ball will have to be solid elements.
- **A thermal pre-tension of a T3D2 is not exact.** Set with a thermal strain under NLGEOM, the
  truss pre-stress overshot T₀ by about 2 % at 3.8 % strain, and Poisson's ratio leaked into the
  truss unless ν = 0. The spring curve puts T₀ in exactly.
- **C3D8R hourglasses under node contact.** In the probes, C3D8R rubber under node-to-surface
  contact from string nodes went unstable through hourglassing, and a smaller increment did not
  help. C3D8 stayed stable. Stages 2 and 3 start from C3D8.

Two smaller ones from the deck generator:

- **ccx cuts long numbers.** ccx reads at most 20 characters per number and cuts a longer one
  without an error, so `1.381402374805496e-06` would become `1.381402374805496e-0`. The deck
  writes its floats as `.12e`.
- **One output frequency.** ccx 2.24 keeps one output frequency for `*NODE FILE` and
  `*NODE PRINT`: the last `FREQUENCY` given sets it for both. ccx also warns "no elastic
  constants" once per MASS element set. That warning is harmless.

## Setup

The tennis-impact study uses the same micromamba environment, `calculix-bench`, as the
benchmarks; its `environment.yml` is identical. If you already set it up, there is nothing to
install. Otherwise follow the IPE 200 README's
[Setup](../../benchmarks/ibeam-cantilever/README.md#setup) (install micromamba with Homebrew),
then create the environment from this folder:

```sh
export MAMBA_ROOT_PREFIX="$HOME/micromamba"
micromamba create -y -f environment.yml
"$HOME/micromamba/envs/calculix-bench/bin/ccx" -v
```

The last command prints `This is Version 2.24`. Run commands in the environment with
`micromamba run -p "$HOME/micromamba/envs/calculix-bench" <command>`; you don't need
`micromamba activate`.

## Lint and tests

From this folder:

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" pytest
micromamba run -p "$HOME/micromamba/envs/calculix-bench" ruff check
```

Configuration for both is in `pyproject.toml`, the same as for the benchmarks. The
end-to-end tests run the real `ccx`, mostly on the coarse level and once on all three levels
(about 8 minutes in total, most of it the fine level). They are skipped with a message when `ccx` isn't
found. `tests/test_readme.py` checks that the results quoted above match the committed
`REPORT.md`, so regenerating the report means updating this README too.

## Running the study

From this folder:

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" python benchmark.py
```

This runs the rest, quasi-static and free-vibration runs on the coarse, medium and fine mesh
levels and writes `REPORT.md`, which is committed. Options:

- `--levels coarse medium` runs only the levels you name. The verdict needs all three levels, so
  a run without one of them gives "verdict not evaluated". Coarse alone runs in seconds.
- `--report <path>` writes the report somewhere else.
- `--work-dir <dir>` changes where decks and solver output go. The default is
  `work/<mesh level>/<run>/<run>.inp` (and `.frd`, `.dat`, ...) in this folder, with `<run>`
  one of `rest`, `quasi-static` and `free`. Git ignores it.
- `--ccx <path or name>` sets the solver; a bare name is looked up on `PATH`. Without it, the
  command uses `$CCX`, then `ccx` on `PATH`, then the environment's `ccx`.

Exit codes: `0` PASS (or no verdict), `1` FAIL, `2` when `ccx` is missing, fails or doesn't
finish the job, or when a sanity guard trips. On exit code 2 the command prints the reason and
writes no report.

## Figures

The figures and their captions are on [FIGURES.md](FIGURES.md): the bed, the clamped-end
reactions and the displacement after the rest run, the initial velocity and a peak of the free
vibration, and the bed during the quasi-static hold, each for all three levels side by side.
Unlike the benchmarks' figures, they are cgx renders. To regenerate them, run the study first
(it leaves the solver output in `work/`) and then the figures command, from this folder:

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" python benchmark.py
micromamba run -p "$HOME/micromamba/envs/calculix-bench" python plots.py
```

`plots.py` reads the `.frd` of every run and mesh level and doesn't run `ccx`. It needs cgx,
found through `$CGX` or on `PATH`, and an X display. It uses `$DISPLAY`, or `:0` when that is
unset. It exits with code 1 and writes nothing when solver output is missing, and with code 2
when cgx is missing or writes no image. `--levels` renders only the levels you name,
`--work-dir <dir>` reads the solver output from somewhere other than `work/`, and
`--output-dir <dir>` writes `figures/` and `FIGURES.md` somewhere else. `--stage 2` renders
the ball, the squeeze run and the drop run from the output of `benchmark.py --stage 2` into
the stage-2 part of `FIGURES.md`, leaving stage 1's figures in place, and the other way round.

The reports embed animated GIFs under "Animations": the string bed's free vibration in
`REPORT.md`, the ball's squeeze and drop in `REPORT-stage2.md`. `animations.py` renders them
into `figures/` from the same solver output, with the same cgx and display, plus ImageMagick's
`magick`; `--stage 2` renders the ball's, and `--work-dir` and `--output-dir` work as for
`plots.py`:

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" python animations.py
micromamba run -p "$HOME/micromamba/envs/calculix-bench" python animations.py --stage 2
```

## Running `ccx`

```sh
"$HOME/micromamba/envs/calculix-bench/bin/ccx" -i <jobname>
```

`<jobname>` is the deck name without `.inp` (`rest`, `quasi-static` or `free` in each
`work/<mesh level>/<run>/` folder). Output files are written to the current directory.

## Next stages

Stage 1 is the string bed alone. Issue #39 lays out the rest:

2. A ball dropped onto a rigid plate.
3. The ball hitting the clamped string bed.
4. A free frame and off-centre impacts.

## Repository layout

Generated decks and solver output (`*.inp`, `*.frd`, `*.dat`, `*.sta`, `*.cvg`, `*.12d`,
`spooles.out`), the `work/` folder for solver runs and the MCP server's `.calculix-mcp/` folder
are ignored by git (see `.gitignore`). The generated `REPORT.md`, `FIGURES.md` and `figures/`
are committed so that they render on GitHub. `reference.py` holds the tension-net reference,
and `tests/broken_variants.py` the quietly wrong decks the guards are tested on.
