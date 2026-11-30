---
status: accepted
---

# Model the string bed as SPRINGA chains with built-in pre-tension, not T3D2 trusses

## Context

The tennis-impact study (#39) is the first model in the repo to use `*DYNAMIC, EXPLICIT`. Stage 1 is a racket string bed: 16 main strings and 19 cross strings, each pre-tensioned to T₀ = 250 N and clamped at the frame, sharing a node at every crossing. A reader will expect each string to be a chain of T3D2 truss elements with a pre-stress, because that is how a string is usually modelled.

Probes on ccx 2.24 showed that this does not work in an explicit step:

- ccx expands every T3D2 truss into C3D20R bricks tied to the truss nodes by mean-rotation MPCs. The explicit procedure rejects them with "linear and nonlinear MPC's depend on each other", or stops on a `umpc_mean_rot` node that is not in the deck.
- The truss pre-stress, set with a thermal strain under NLGEOM, overshot T₀ by about 2 % at 3.8 % strain, and Poisson's ratio leaked into the truss unless ν = 0.

## Decision

- **Strings.** Each string segment is one SPRINGA element. Its `*SPRING, NONLINEAR` force–elongation curve passes through (T₀ − k·L_e, −L_e), (T₀, 0) and (T₀ + k·L_e, L_e), with k = EA/L_e. The pre-tension is in the curve, so it exists from time zero without a static step, and the string keeps its axial stiffness on both sides of zero elongation. Segments of different lengths get their own element set and curve.
- **Mass.** MASS elements at the string nodes carry half of μ·L_e from each segment a node touches, so the bed's mass equals the strings' mass.
- **Time increment.** ccx's automatic increment counts only solid elements, so without `DIRECT` it reports a volumetric Courant increment of about 6·10²⁹ s and takes a single step. The deck generator computes the critical time increment itself (a per-node Gershgorin bound on 2/ω_max, see GLOSSARY.md) and passes Δt = 0.5 × that with `*DYNAMIC, EXPLICIT, DIRECT`.

## Considered options

- **T3D2 trusses with a thermal or initial-stress pre-tension.** Rejected: the explicit step fails on the expanded MPCs, and the pre-tension was not exact even in a static step.
- **B31 beams.** Rejected: ccx expands beams into solids as well (see ADR 0001), so they meet the same problem.
- **Shell or solid strings.** Rejected: a 1.3 mm string in solid elements would need tiny elements and a tiny stable increment, and shells are expanded as well.

## Consequences

- The probe of a single 300 mm string of 30 SPRINGA segments, plucked with a sine velocity, gave f₁ = 675.7 Hz against (1/2L)·√(T/μ) = 677.5 Hz, and its end tension stayed at 250.0 N.
- A spring has no bending stiffness and no material; the string's EA enters only through the curve's slope. ccx warns "no elastic constants" once per MASS element set; the warning is harmless.
- ccx reads at most 20 characters per number and cuts a longer one without an error, so the deck writes its floats in a short fixed format.
- Later stages (ball, contact) build on these chains instead of retrying trusses.
