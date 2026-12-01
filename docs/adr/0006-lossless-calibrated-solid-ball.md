---
status: accepted
---

# Model the ball as a lossless, calibrated, solid C3D8 sphere

## Context

Stage 2 of the tennis-impact study (#50) needs a tennis ball that later stages can fire at the string bed in `*DYNAMIC, EXPLICIT`. A real ball is a hollow rubber shell about 3 mm thick, filled with gas at about 1 bar over ambient (or none, for a pressureless ball) and covered in felt. It is stiffer in an impact than in a slow squeeze, and it loses about 45 % of its energy in a bounce (ITF rebound 135–147 cm from 254 cm, a COR of 0.73–0.76). A reader will expect the model to be hollow and to lose energy.

ccx 2.24 rules out the obvious models in an explicit step:

- It expands shells, like trusses and beams, into C3D20R bricks tied by MPCs, which the explicit procedure rejects (see ADR 0005).
- It has no viscoelastic material, no dashpots and no contact damping in an explicit step, and allows only mass-proportional Rayleigh damping (β = 0).
- The damping probe (#65) found that `*DAMPING` is not a step setting in explicit: the last card sets α for the whole run, so α also slows the ball in free flight, by a fraction α per second.

## Decision

- **Solid.** The ball is a full solid sphere, d = 67 mm and m = 57.7 g (ITF nominal), meshed as a spherified cube of C3D8 elements: full integration, because C3D8R hourglassed under node contact in the stage-1 probes.
- **Calibrated.** The rubber is a compressible Neo-Hooke with ν = 0.45. Its Young's modulus comes from Hertz for two rigid plates squeezing a sphere, set so the ball closes by 6.5 mm under 80 N, the middle of the ITF forward-deformation band of 5.6–7.4 mm. The squeeze run checks that calibration in ccx, and it is the stage-2 verdict. The density is set per mesh level so the meshed volume carries the ball's mass.
- **Lossless.** No damping of any kind. The drop run's COR is close to 1, and its energy-drift guard holds the ball to that.

## Considered options

- **Hollow shell.** Rejected: shells are expanded into MPC-tied bricks, which the explicit procedure rejects.
- **Hollow wall of solid elements.** Rejected: a 3 mm wall needs several elements through its thickness, so tiny elements and a tiny stable increment, and a pressurised ball would still need the gas below.
- **Gas pressure.** Rejected: ccx 2.24 has no gas-filled cavity whose pressure follows the enclosed volume. A fixed `*DLOAD` pressure on the inner wall doesn't stiffen as the ball squashes, which is what the gas does.
- **Rayleigh damping.** Rejected: β is forbidden in explicit, and α applies to the whole run. The probe's α ≈ 110 /s gave a COR of 0.75 at lift-off on coarse, but the ball loses 10 % of its speed per millisecond in flight, so the COR depends on when it is read.
- **A viscoelastic UMAT.** Rejected: it means compiling a Fortran user material into ccx, while the repo runs the conda-forge build of ccx 2.24 unchanged.

## Consequences

- The ball matches the static test but not the shape of a real ball's force–deformation curve. A real ball is about three times stiffer in an impact than in the squeeze (Cross 1999), while a solid sphere stiffens with compression as Hertz's d^1.5. In the drop run the model's ball closes by about 10 mm and stays on the plate for 3.4–3.5 ms, shorter than Cross's 4–4.5 ms. Contact time and peak force are reported for information only.
- The drop run's COR sits near 1, far above the ITF band; the README says what a real ball loses.
- In stage 4 the losses come only from the frame's recoil and the energy left in the strings and frame. The apparent COR map keeps its shape but sits higher than measured values.
- A lossy ball would need α switched on and off between separate runs, for example through `*RESTART`. That was not tried.
