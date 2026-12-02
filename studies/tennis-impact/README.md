# Tennis impact study: string bed and ball

A pre-tensioned racket string bed and a tennis ball, solved in explicit time with CalculiX
`ccx` 2.24 (`*DYNAMIC, EXPLICIT`). This is a study, not a benchmark: it is built around an engineering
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

## Stage 1: the string bed model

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

## Stage-1 results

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

## Stage 2: the ball

A tennis ball on its own, before it hits anything that moves: squeezed slowly between two
plates to calibrate it, and dropped onto one plate to see how it bounces. Both are explicit runs
of the same ball, with the same choices as stage 1: `DIRECT`, NLGEOM, a computed critical time
increment and sanity guards. The spec is
[issue #50](https://github.com/acc-aqt/calculix-models/issues/50), the numbers are in
[REPORT-stage2.md](REPORT-stage2.md), and
[ADR 0006](../../docs/adr/0006-lossless-calibrated-solid-ball.md) records why the ball is solid,
calibrated and lossless.

### The ball model

- **Ball.** A full solid sphere, d = 67 mm and m = 57.7 g, the middle of the ITF ranges
  (6.54–6.86 cm, 56.0–59.4 g). The density is set per mesh level so that the meshed volume
  carries exactly this mass.
- **Mesh.** A spherified cube of C3D8 elements: an inner cube of half-width 0.45 R, wrapped by
  six curved blocks whose outer nodes lie on the sphere. The mesh levels are named by the
  elements along the inner cube's edge: coarse 4/edge (256 elements, 321 nodes), medium 8/edge
  (2048, 2273) and fine 12/edge (6912, 7393). The elements are fully integrated, because C3D8R
  hourglassed under node contact in the stage-1 probes. The nodal masses are lumped by diagonal
  scaling.
- **Rubber.** Compressible Neo-Hooke, ν = 0.45, E = 1.411 MPa from the Hertz calibration below.
  No damping of any kind.
- **Plates.** Two C3D8 slabs, 67 mm square and 5 mm thick, with every node prescribed: the fixed
  plate under the ball is held, and the pushing plate over it moves down in the squeeze run.
- **Contact.** Node-to-surface penalty contact, the ball's surface nodes as slaves on the plate
  faces, with a linear pressure-overclosure K = 10 × E / h, h the mean edge of the ball's
  surface faces. Dividing by h keeps each node's contact spring of the same order as the
  element under it on every mesh level.
- **Time increment.** Δt_crit is the smaller of two limits: the element limit, the smallest
  L_e / c with c the rubber's dilatational wave speed, and the contact limit, the smallest
  2·√(m / 2k) over the surface nodes with k the node's penalty spring. The runs use
  Δt = 0.5 × Δt_crit:

| Mesh level | Nodes | Elements | Δt (s) | Δt_crit (s) | Element limit (s) | Contact limit (s) |
|---|---:|---:|---:|---:|---:|---:|
| coarse | 321 | 256 | 1.678e-05 | 3.355e-05 | 3.355e-05 | 3.453e-05 |
| medium | 2273 | 2048 | 6.959e-06 | 1.392e-05 | 1.392e-05 | 1.723e-05 |
| fine | 7393 | 6912 | 4.148e-06 | 8.295e-06 | 8.295e-06 | 1.147e-05 |

On every level the element limit is the smaller one, but on coarse the contact limit is only
3 % above it, so a stiffer penalty would take over there.

![Figure 7, fine 12/edge: Ball between the plates](figures/fig7-ball-fine.png)

*The fine ball between the plates of the squeeze run, cut through its pole
([FIGURES.md](FIGURES.md), figure 7).*

### Why a solid, calibrated sphere

A real ball is a hollow rubber shell about 3 mm thick, pressurised to about 1 bar over ambient
(or not at all, for a pressureless ball), under a felt cover. None of that fits in an explicit
ccx 2.24 run. Shells are expanded into C3D20R bricks tied by MPCs, like the stage-1 trusses, and
the explicit step rejects them. A hollow wall of solid elements would need several tiny elements
through 3 mm, so a tiny stable increment, and ccx has no gas-filled cavity whose pressure
follows the enclosed volume. So the ball is solid, and what it should match is calibrated in:
its static stiffness, through the ITF forward-deformation test.

### Why lossless

A real ball loses about 45 % of its energy in a bounce, mostly through hysteresis in the rubber.
ccx 2.24 explicit has no viscoelastic material, no dashpots and no contact damping, and allows
only mass-proportional Rayleigh damping: β must be 0. The α that is left damps the whole run,
not just the contact, so it also slows the ball in free flight (see the
[gotchas](#gotchas-found-probing-ccx-224)). So the ball has no losses at all, and the drop run
checks that it keeps its energy. In stage 4 the losses that matter come from the frame recoiling
and the energy left in the strings, which is what the apparent COR map is about; the map will
just sit higher than measured values.

### The Hertz calibration and the squeeze check

The ITF forward-deformation test squeezes the ball between two plates under 8.165 kg (80 N) and
allows 5.6–7.4 mm. The modulus is calibrated to the middle, 6.5 mm, with Hertz for a sphere
between two rigid plates: each contact closes by d/2, so F = 4/3 · E/(1 − ν²) · √R · (d/2)^1.5,
which gives E = 1.411 MPa.

The squeeze run checks that in ccx. The ball sits on the fixed plate, and the pushing plate
moves down at a constant speed over 10 squeeze periods, so the ball deforms quasi-statically.
The deformation is how far the ball's two poles have closed, read where the fixed plate's
reaction first reaches 80 N. This is the stage-2 verdict:

| Mesh level | Deformation at 80 N (mm) | ITF band (mm) | Inside |
|---|---:|---:|---|
| coarse | 6.66 | 5.6–7.4 | yes |
| medium | 5.99 | 5.6–7.4 | yes |
| fine | 5.93 | 5.6–7.4 | yes |

The coarse ball comes out slightly softer than Hertz's 6.5 mm and the medium and fine balls
stiffer, converging on about 5.9 mm. At 6.5 mm the contact radius is about 0.3 R, past Hertz's
small-contact assumption. The fine ball's 5.93 mm sits in the lower third of the band; scaling
E by about 0.87, (5.93 / 6.5)^1.5 if the deformation follows Hertz's E^−2/3, would centre it on
6.5 mm. It is inside
the band on every level, so the modulus is left as Hertz gives it, and the calibration stays a
formula rather than a fitted number.

One caveat on the comparison. The ITF rules give only the band. The test itself, on a Stevens
machine or its successors, is commonly described as the reading under 18 lb (8.165 kg) minus the
reading under a 3.5 lb preload (for example in US patent
[5,209,471](https://patents.google.com/patent/US5209471A/en)). The squeeze run measures from
first touch. Measured from the 15.6 N preload instead, the squeeze curve gives 4.14, 3.95 and 4.00 mm on
coarse, medium and fine, below the band: a solid Hertzian ball takes about a third of its 80 N
deformation under the first 15.6 N. A real hollow ball is closer to linear, so the preload takes
less off it. The verdict uses the deformation from first touch, as the spec does.

![Figure 8, fine 12/edge: Squeeze run at 80 N](figures/fig8-squeeze-fine.png)

*The fine ball at 80 N, coloured by von Mises stress and seen from below with the plates hidden
([FIGURES.md](FIGURES.md), figure 8).*

### The drop run: COR, contact time and peak force

The ITF rebound test drops the ball from 254 cm onto a granite block and asks for a rebound of
135–147 cm, a COR of 0.73–0.76. The drop run skips the fall: the ball starts 1 mm above the
fixed plate at 7.05 m/s, with no gravity, and runs until it has left the plate again. Its
numbers are for information only, outside the verdict:

| Mesh level | Rebound speed (m/s) | COR | Contact time (ms) | Peak contact force (N) | Energy drift (%) | Penetration (mm) | Penetration tolerance (mm) |
|---|---:|---:|---:|---:|---:|---:|---:|
| coarse | 6.78 | 0.961 | 3.49 | 479 | 0.37 | 0.65 | 1.81 |
| medium | 6.88 | 0.975 | 3.42 | 492 | 0.22 | 0.42 | 0.91 |
| fine | 6.90 | 0.979 | 3.40 | 440 | 0.20 | 0.26 | 0.61 |

- **COR.** The ball has no losses, so its COR is close to 1, far above the ITF band. It is not
  exactly 1 because the rebound speed is the speed of the ball's centre of mass, and some of the
  impact energy is still ringing in the ball as vibration when it lifts off. The energy-drift
  guard shows that the energy is all still there.
- **Contact time.** Cross measured about 4–4.5 ms for a real ball on a rigid surface. The spec
  expected the statically calibrated ball to stay on the plate longer, about 6–7 ms, because a
  real ball is about three times stiffer in an impact than in a slow squeeze: a linear spring of
  the static 12.3 N/mm would give π·√(m/k) = 6.8 ms. The model's ball is shorter instead,
  3.49, 3.42 and 3.40 ms on coarse, medium and fine. A solid sphere is not a linear spring: its force grows
  as d^1.5, and in the drop it closes by about 10 mm, well past the 6.5 mm it was calibrated
  at, so its stiffness during the impact is far above the static 12.3 N/mm. Hertz for the
  calibrated E predicts 3.87 ms at 7.05 m/s, and the meshed ball, which closes by up to 10 mm,
  far past Hertz's small-contact range, is shorter still. So the static calibration doesn't make the ball too slow; it gets
  the shape of the force–deformation curve wrong, and the contact time comes out
  about 15 % short of Cross's lower value.
- **Peak force.** The largest total contact force on the fixed plate, 479, 492 and 440 N on coarse, medium
  and fine. The report reads it at every increment, from a separate force-only job (see the
  [gotchas](#gotchas-found-probing-ccx-224)). Figure 9 shows the ball at the drop run's printed
  frame with the largest force, so its caption can quote a lower value, for example 469 N
  against the report's 479 N on coarse.
- **Penetration.** The penetration guard allows 0.15 h of penalty-contact penetration. On fine
  at the peak force, the pole node sits 0.06 mm above the plate while its neighbours press
  0.1–0.26 mm into it: the contact patch is flat and its pressure spread, and the pole does not
  have to be its deepest point.

![Figure 9, fine 12/edge: Drop run at maximum compression](figures/fig9-drop-fine.png)

*The fine ball at maximum compression in the drop run, coloured by von Mises stress
([FIGURES.md](FIGURES.md), figure 9).*

### Run cost, for sizing the stage-4 grid

Stage 4 solves one impact per point of a grid on the string bed, so the cost of one ball impact
sets how fine that grid can be. These are the increments and wall times of the committed run,
on an Apple M2 Pro running one ccx job at a time; the drop run's wall time includes its
force-only job. Wall times move by tens of percent with the machine's other load, so read them
as an order of magnitude:

| Mesh level | Run | Increments | Wall time (s) |
|---|---|---:|---:|
| coarse | squeeze | 6621 | 29.7 |
| coarse | drop | 470 | 5.2 |
| medium | squeeze | 15963 | 407.3 |
| medium | drop | 1133 | 72.5 |
| fine | squeeze | 26783 | 2162.9 |
| fine | drop | 1901 | 389.9 |

The drop run is the one to scale from: a stage-4 impact is the same ball hitting a bed of
springs, with Δt set by the ball and a contact a few milliseconds long, so it needs increments
of the same order as the drop run. One drop takes about 5 s on coarse, 1.2 minutes on medium and
6.5 minutes on fine. A grid of 30 impact points would take about 40 minutes with the medium ball
and about 3 hours with the fine one, before the cost of the string bed and frame. The medium
ball's squeeze deformation, COR and contact time are within 0.06 mm, 0.004 and 0.02 ms of the
fine ball's, so the medium ball is the likely choice for the grid, with the fine ball at a few
points to check it.

### Stage-2 verdict

The ITF forward-deformation check is the stage-2 verdict, and it is **PASS**: on every
level the squeeze deformation at 80 N is inside 5.6–7.4 mm. There is no verdict unless all three
levels were run. The drop run's guards held on every level; its COR, contact time and peak force
are for information.

The ITF values were checked against the current rules,
[the ITF Rules of Tennis 2026](https://www.itftennis.com/media/7221/2026-rules-of-tennis-english.pdf),
Appendix I, for a Type 2 (medium) ball: mass 56.0–59.4 g, size 6.54–6.86 cm, rebound 135–147 cm
and forward deformation 0.56–0.74 cm. The drop height of 254 cm onto a granite block is from the
ITF's [ball approval tests](https://www.itftennis.com/media/2100/balls-ball-approval-tests.pdf);
the 8.165 kg load and the preload are from secondary sources.

## Stage-3 contact probe: the ball on the string bed

Stage 3 puts the stage-2 ball on the stage-1 string bed. Before any deck generator was written,
a probe ([issue #73](https://github.com/acc-aqt/calculix-models/issues/73), for the stage-3
spec [#72](https://github.com/acc-aqt/calculix-models/issues/72)) built the decks by hand from
the two existing generators. The ball is centred over the centre crossing with its pole 1 mm
above the bed, and it moves at 30 m/s towards the bed. Each run is one explicit step of
gap/v + 10 ms. Every string node except the clamped ends is in a node-based slave surface
(`*SURFACE, TYPE=NODE`) on the ball's element faces, with a linear penalty. Neither the scripts
nor their decks are committed. They printed the ball's and the strings' U and V, the ball's and
the springs' ELSE totals and `*CONTACT PRINT` CDIS and CSTR about 200 times per run.

### Penalty units and value for a node-based slave

The ccx 2.24 source settles this. In `gencontelem_n2f.f` a slave node's contact area is the sum
of its shares of the slave faces around it, so a node-based slave gets an area of zero. In
`springforc_n2f.f` a spring with zero area takes the area of the **master** face it projects
onto instead: 4·|J| at the projection point for a quadrilateral, which is the face's area, or
|J|/2 for a triangle. The spring force is then K · A_master · δ. A two-node test confirmed this:
a point mass on a node-based slave, falling onto one fixed C3D8 face of side a, bounced with the
contact time of a spring k = K·a², within 1.4 % for a = 2 and 4 mm and with the node off the
face's centre.

- **Units.** The slope K stays a pressure per unit overclosure, N/mm³, as in stage 2. The area
  that multiplies it is the area of the ball's face under the string node, not an area of the
  string.
- **Value.** K = 10·E/h with the ball's h is kept: 2.315 N/mm³ for the medium ball
  (h = 6.10 mm, faces of 36.4 mm² on average and 42.3 mm² at most), 1.171 N/mm³ for the coarse
  ball (h = 12.0 mm, faces up to 159 mm²). A string node's spring is then K·A_face ≈ 10·E·h,
  85–98 N/mm on the medium ball and up to 186 N/mm on the coarse ball, the same per-node spring
  as stage 2's.
- **Contact energy.** The energy guard's contact term is ½·K·A_face·δ² per string node in
  contact, with A_face the area of the deformed ball face the node lies on. The probe took the
  face whose centroid is nearest the node.

### The time increment

ccx's spring between a slave of mass m_s and a master of mean nodal mass m_m has the limit
1.96·√(m_r/k), with m_r the reduced mass of m_s/2 and m_m/2 (`calcstabletimeinccont.f`). A
string node is much lighter than a ball node, so the bound against a fixed master,
2·√((m_s/2)/(K·A_face,max)), used by stage 2 already, is the one to use. With the lightest
string node and the medium ball's largest face, the limits are:

| Bed | Bed Δt_crit (s) | Ball (medium) Δt_crit (s) | Contact Δt_crit (s) | Bed and contact together (s) |
|---|---:|---:|---:|---:|
| coarse | 3.740e-06 | 1.392e-05 | 2.356e-05 | 3.693e-06 |
| medium | 5.042e-07 | 1.392e-05 | 5.364e-06 | 5.019e-07 |
| fine | 2.183e-07 | 1.392e-05 | 3.793e-06 | 2.179e-07 |

The bed governs on every level. The contact spring is about 98 N/mm, small next to a string
node's own row sum of several thousand N/mm. The last column is the Gershgorin bound with the
contact spring added to the string node's row (R_n + 2·k_c), and it is within 1.3 % of the
bed's own limit. Δt = 0.5 × the smallest of these, set with `DIRECT` as before. ccx does not
check this limit itself: it estimates the contact springs' limit right after it creates them,
while a node-based slave's area is still zero. So it sees no stiffness, never scales a spring
and prints nothing about it.

### Strings pass into the ball, and the runs go unstable

Only nodes are checked for contact. The probe measured how far string segments went into the
deformed ball at peak force: the quarter and mid points of every segment near the ball, against
the ball's deformed surface. It also tracked the stage-2 guards: the energy drift against the
incoming 25 965 N·mm (the ball's and the strings' kinetic energy, ΔELSE of the ball and the
springs since t = 0, and the contact springs), and the deepest string node in the ball against
0.15·h.

| Bed | Ball | Variant | Run (ms) | Max energy drift (%) | Deepest node (mm) | 0.15·h (mm) | Deepest segment point (mm) | Outcome |
|---|---|---|---:|---:|---:|---:|---:|---|
| coarse | medium | as specified | 10.03 | NaN after 1.4 ms | 3.42 | 0.91 | 8.7 | blows up |
| coarse | medium | Δt × 0.25 | 3.03 | NaN after 1.45 ms | 6.83 | 0.91 | 11.1 | blows up |
| coarse | medium | K × 10 | 6.03 | NaN after 1.0 ms | 2.55 | 0.91 | – | blows up |
| coarse | medium | K × 30 | 6.03 | NaN after 1.1 ms | 0.19 | 0.91 | 5.9 | blows up |
| coarse | coarse | as specified | 3.03 | 264 | 3.50 | 1.81 | 8.4 | fails |
| medium | medium | as specified | 10.03 | 35 | 1.69 | 0.91 | 6.6 | fails |
| medium | medium | K × 10 | 2.53 | 23 | 0.55 | 0.91 | 4.5 | fails |
| fine | medium | as specified | 2.53 | 1.8 | 0.69 | 0.91 | 0.7 | marginal |
| fine | medium | K × 3 | 2.53 | 1.3 | 0.41 | 0.91 | 0.6 | fails |
| medium | coarse | as specified | 10.03 | 0.11 | 0.62 | 1.81 | 1.1 | holds |
| fine | coarse | as specified | 10.03 | 0.05 | 0.37 | 1.81 | 1.4 | holds |

- **On the coarse bed the strings cut into the ball.** The string nodes are 14.6 and 16.5 mm
  apart, more than the medium ball's 6.1 mm faces, and the soft ball bulges between them. At
  peak force, points on the string segments were 6–11 mm inside the ball while the nodes
  themselves were 0.2–7 mm in. The energy starts to grow at about 0.5 ms, when the ball has
  wrapped around the first few nodes, and the run ends in NaN by 1.5 ms.
- **It is not the time increment and not the penalty.** A quarter of the Δt blew up the same
  way, and so did 10 and 30 times the penalty. K × 30 holds the nodes to 0.19 mm, but the
  segments still run 5.9 mm inside the ball. The ball's faces fold around the nodes, and a node
  on a folded, concave master surface jumps between faces of different area and normal from
  one increment to the next. Each jump changes its spring force, and that feeds energy in.
- **The ball's faces must be larger than the bed's bays.** The coarse ball, with faces of
  about 12 mm, held both guards over the whole run on the medium bed (nodes 7.3 and 8.25 mm
  apart, 0.11 % drift) and on the fine bed (0.05 %), with its segments about as deep as its
  nodes. The
  medium ball on the medium bed (6.1 mm faces over the same nodes) drifted by 35 %. On the fine
  bed (nodes 3.6 and 4.1 mm apart) its segments stayed clear of the ball, but the drift still
  passed 1 % after peak compression and was rising at 2.5 ms: 1.8 % with K, 1.3 % with 3·K.

### Cost of one centre impact

One job at a time, `OMP_NUM_THREADS=1`, on an Apple M2 Pro, with no other `ccx` process running
(checked with `pgrep` at the start of each run). The run is gap/v + 10 ms, 10.03 ms:

| Bed | Ball | Increments | Wall time (s) | Contact | Guards |
|---|---|---:|---:|---|---|
| coarse | medium | 5 434 | 107 | blew up at 1.4 ms | fail |
| medium | medium | 39 979 | 758 | ended at 4.05 ms | fail (35 % drift) |
| medium | coarse | 40 136 | 182 | ended at 3.80 ms | hold |
| fine | coarse | 92 210 | 674 | ended at 3.76 ms | hold |

The spec estimated about 6 minutes on the coarse bed and 40 on the medium bed. The medium bed
with the medium ball takes 12.6 minutes, about 19 ms per increment. The bed's increments cost
little: with the coarse ball the same 40 000 increments take 3 minutes. Contact had ended long
before the 10 ms tail ran out in every run that stayed finite, with contact times of 3.75 ms
(medium bed, coarse ball) and 4.0 ms (medium bed, medium ball) counted between printed frames
50 µs apart. The coarse-ball contact time is below the 4–6 ms string-bed band of #72.

With the coarse ball, the medium and the fine bed agree: a lossless apparent COR of 0.984
against 0.982 and a contact time of 3.75 against 3.71 ms. Both differences are inside the
bed-level tolerances of #72 (0.01 and 0.1 ms), though the contact times are read from frames
50 µs apart. Peak contact force, summed over the contact springs, was 1969 and 1887 N, and the centre crossing went 26.6 and 26.8 mm
down.

### What the probe means for stage 3

- The coarse bed cannot be a contact partner for either ball, so the bed-level study cannot
  pick it, and the "coarsest bed within tolerance of fine" rule starts at the medium bed.
- The medium ball fails the energy guard on the medium bed and on the fine bed. The coarse
  ball holds it on both. On the plate in stage 2, the coarse ball was within 0.014 of the
  medium ball's COR and 0.07 ms of its contact time.
- The probe proposes, for #72: run stage 3 with the coarse ball, which #72 had planned as the
  medium ball. The grid would use the medium bed at about 3 minutes per run, and the fine bed,
  at about 11 minutes, would be the bed-level check. A medium-ball run needs at least the
  fine bed and a fix for its drift. At the 22.8 ms per increment of the fine-bed probe (23 325
  increments in 531 s, alone), a full run of 92 000 increments would take about 35 minutes.

## Gotchas found probing ccx 2.24

These are why the model looks the way it does. Issue #39 records the first three, and it is
also where the stage-2 ball is required to be solid elements. ADR 0005 records the first two,
the T3D2 expansion and the thermal pre-tension; ADR 0006 records why the ball is lossless.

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
- **Rayleigh α can't be limited to the contact.** ccx 2.24 explicit allows only
  mass-proportional damping (`*DAMPING, ALPHA=α, BETA=0`), and the damping probe
  ([#65](https://github.com/acc-aqt/calculix-models/issues/65)) found that the card is not a
  step setting: the last `*DAMPING` card in the deck sets α for the whole run, from t = 0,
  whatever step it is in. With the coarse drop run split into a flight step, a contact step and
  a flight step, `*DAMPING` only in the contact step also slowed the ball in the first step, an
  `ALPHA=0` card in the last step switched the damping off everywhere, and α = 200 in the
  contact step with α = 50 after it ran exactly as α = 50 throughout. So α damps the whole run,
  and the ball loses a fraction α of its speed per second in free flight:

  | α (1/s) | COR at lift-off | Flight slowdown | Increments, wall time |
  |---|---|---|---|
  | 0 | 0.961 | 0 | 418, 3–5 s |
  | 25 | 0.907 | 2.4 % per ms | 418, 4–5 s |
  | 50 | 0.857 | 4.9 % per ms | 418, 4–5 s |
  | 110 | 0.750 | 10 % per ms | 418, 4–6 s |
  | 200 | 0.616 | 18 % per ms | 418, 4–5 s |

  α ≈ 110 /s puts the coarse ball's COR inside the ITF band of 0.73–0.76, but only when it is
  read right at lift-off: 3.3 ms later the same ball's speed is down to a COR of 0.53, and over
  the ITF test's 0.7 s fall the ball would keep only e^−79 of its speed. α changes neither Δt
  nor the cost (α·Δt ≤ 0.003), and every run stayed stable, with the penetration at 5 % of h and
  the energy never above its start. The contact time stayed at 3.4 ms; the peak force fell from
  443 N to 374 N at α = 110. So the committed ball stays lossless. A lossy ball would need α
  switched on and off between separate runs, for example through `*RESTART`, which wasn't
  tried. (The probe's deck had a slightly different set-up from the committed drop run, so its
  α = 0 row doesn't match REPORT-stage2.md exactly.)
- **ELSE jumps at an explicit step boundary.** In the probe's split run without damping, ccx's
  internal-energy total (ELSE) jumped by about 3 % of the impact energy at the start of the
  third step while every velocity stayed the same, so the drop run's energy-drift guard (1 %)
  would trip on a multi-step deck. The committed drop deck has a single step and is not
  affected.
- **A node-based slave takes the master face's area.** With `*SURFACE, TYPE=NODE` as the slave
  of a node-to-surface penalty contact, ccx multiplies the pressure slope K by the area of the
  master face under the node. Its own contact time-increment check sees no spring at all. See
  the [stage-3 contact probe](#stage-3-contact-probe-the-ball-on-the-string-bed).
- **A node with only a MASS element has no degrees of freedom.** In the probe's two-node test,
  a point mass with nothing but a MASS element kept its initial velocity straight through a
  contact face, with a contact pressure printed but no force acting on it. ccx warned "no
  degrees of freedom in the model". A very soft SPRINGA to a fixed node gave it its degrees of
  freedom back. String nodes always have springs, so the bed is not affected.

Two smaller ones from the deck generator:

- **ccx cuts long numbers.** ccx reads at most 20 characters per number and cuts a longer one
  without an error, so `1.381402374805496e-06` would become `1.381402374805496e-0`. The deck
  writes its floats as `.12e`.
- **One output frequency.** ccx 2.24 keeps one output frequency for every print and file card
  (`*NODE FILE`, `*NODE PRINT`, `*EL PRINT`, `*CONTACT PRINT`, ...): the last `FREQUENCY`
  given sets it for all of them. So the drop run can't print the plate force at every increment
  while it prints every ball node's velocity only now and then; at every increment that would
  be about 600 MB of `.dat` on the fine ball. The drop run therefore solves the same deck twice:
  `drop` prints everything every few increments, and `dropforce` prints only the fixed plate's
  total force, at every increment, for the contact time and the peak force. ccx also warns "no
  elastic constants" once per MASS element set. That warning is harmless.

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
`REPORT.md` and `REPORT-stage2.md`, so regenerating a report means updating this README too.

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

`--stage 2` runs stage 2 instead: the squeeze and drop runs of the ball on each level, into
`work/<mesh level>/squeeze/` and `work/<mesh level>/drop/`, and writes `REPORT-stage2.md`,
which is committed. The other options work as for stage 1. Coarse alone takes under a minute;
all three levels take about half an hour, most of it the fine squeeze run.

```sh
micromamba run -p "$HOME/micromamba/envs/calculix-bench" python benchmark.py --stage 2
```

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
`work/<mesh level>/<run>/` folder for stage 1; `squeeze`, or `drop` and `dropforce`, for
stage 2). Output files are written to the current directory.

## Next stages

Stages 1 and 2 are the string bed and the ball, each alone. Issue #39 and the stage-2 spec,
issue #50, sketch the rest:

3. The stage-2 ball hitting the clamped string bed: a centre impact first, then a grid of
   impact points.
4. A free frame and off-centre impacts: the apparent COR over a grid of impact points and the
   best-bounce spot, with the grid sized from stage 2's run cost.

## Repository layout

Generated decks and solver output (`*.inp`, `*.frd`, `*.dat`, `*.sta`, `*.cvg`, `*.12d`,
`spooles.out`), the `work/` folder for solver runs and the MCP server's `.calculix-mcp/` folder
are ignored by git (see `.gitignore`). The generated `REPORT.md`, `REPORT-stage2.md`,
`FIGURES.md` and `figures/` are committed so that they render on GitHub. `reference.py` holds the tension-net reference,
and `tests/broken_variants.py` the quietly wrong decks the guards are tested on.
