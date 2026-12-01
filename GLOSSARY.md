# CalculiX Models

CalculiX models, set up and inspected through the `calculix-mcp-rs` MCP server, in two tiers. The benchmarks are reproducible checks against known answers: closed-form beam theory for solid cantilevers (an IPE 200 I-beam and a CHS 168.3 × 8 tube with a tip load, and the IPE 200 I-beam with a tip torque), and a published reference value for the NAFEMS LE10 thick plate, whose stress state is fully three-dimensional. The studies are models built around an engineering question, verified where possible. The tennis-impact study is the first explicit-dynamics model: its stage 1 verifies a pre-tensioned racket string bed in `*DYNAMIC, EXPLICIT` against a tension-net reference. The lens-cap squeeze study rebuilds a hand-scripted elastomer squeeze model from the part's STEP file with MCP tools only. Terms shared by the benchmarks come first, then the terms of each benchmark, then those of the studies.

## Shared

### Repository

**Tier**:
One of the two top-level folders a model lives in, `benchmarks/` or `studies/`, chosen by whether the model has a known answer. Each tier has its own table in the root README.
_Avoid_: Category, group, level

**Benchmark**:
A model in `benchmarks/` with a known answer, from closed-form theory or a published reference value, that passes or fails against its targets on the fine mesh level.
_Avoid_: Test case, validation case, study

**Study**:
A model in `studies/` built around an engineering question rather than a known answer, verified or validated wherever a part of it can be. A study may be built in stages, each with its own verdict, such as the tennis-impact study's stage 1 against the tension-net reference.
_Avoid_: Benchmark, project, experiment

### Model

**Root face**:
The cross-section face at x = 0, where every degree of freedom is fixed to form the cantilever support.
_Avoid_: Clamped end, fixed face, support face

**Tip face**:
The cross-section face at x = L, through which the tip load is introduced into the solid.
_Avoid_: Free end, load face

**Reference node**:
A single node at the tip-face centroid that carries the tip load and whose vertical displacement is the measured tip deflection.
_Avoid_: Master node, pilot node, control node

**Distributing coupling**:
The CalculiX `*DISTRIBUTING COUPLING` constraint that spreads the reference node's load over the tip face without stiffening it, so there is no load singularity and no twisting.
_Avoid_: Kinematic coupling, rigid link, MPC

**Mesh level**:
One of three named meshes of a benchmark (coarse, medium, fine), each defined by element counts in three directions; each benchmark names its own directions.
_Avoid_: Mesh density, refinement, resolution

### Analytical solution

**Euler-Bernoulli deflection**:
The bending-only tip deflection δ_EB = PL³/(3EI), reported for information as the baseline.
_Avoid_: Classical deflection, beam-theory deflection

**Timoshenko deflection**:
The tip deflection including shear, δ = PL³/(3EI) + PL/(κ·G·A_s), which is the deflection target for pass/fail. Each benchmark sets its own shear coefficient κ and shear area A_s.
_Avoid_: Shear-corrected deflection

**Midspan stress**:
The bending stress σ_xx at the outer fibres at x = L/2, with analytical target σ = P·(L/2)·c/I, where c is the outer fibre distance (h/2 for the I-beam, r_o for the tube).
_Avoid_: Max stress, peak stress

**Root stress**:
The peak stress at the root face, reported for information only because the fixed end disturbs it.
_Avoid_: Support stress

### Results

**Target**:
The analytical value an FE result is checked against: the Timoshenko deflection for deflection and the midspan stress for stress.
_Avoid_: Reference value, expected value

**Error**:
The signed percentage difference (FE − analytical) / analytical × 100. Stress errors compare signed values: the analytical midspan stress is +σ at the top fibre (tension) and −σ at the bottom fibre (compression), so a fibre with the wrong sign has a large error. Deflection errors compare magnitudes.
_Avoid_: Deviation, discrepancy

**Verdict**:
PASS or FAIL for a full run, decided on the fine mesh level by the rule of each benchmark below.
_Avoid_: Status, outcome

## IPE 200 cantilever

**Solid I-beam**:
The IPE 200 section (without fillet radii) modelled as 20-node C3D20R brick elements covering both flanges and the web, extruded along the beam length.
_Avoid_: Beam model, 3D beam

**Web-centreline tip node**:
The tip-face node on the web centreline at the section centroid (which is also the shear centre), whose deflection is compared with the reference node's to show the coupling is not distorting the result.
_Avoid_: Centre node, check node

**Midspan flange nodes**:
The nodes on the outer surfaces of the top and bottom flanges at x = L/2, where the bending stress is measured away from the St-Venant zones at either end.
_Avoid_: Stress nodes, midspan nodes

**IPE 200 mesh level**:
Element counts through the flange thickness, along the web height and along the length.

**Shear area**:
The effective area resisting transverse shear in the IPE 200 Timoshenko deflection, taken as the web area between flange mid-planes, A_s = (h − t_f)·t_w, with shear coefficient κ = 1.
_Avoid_: Effective area, web area

**IPE 200 verdict**:
PASS when the fine mesh level's deflection error and both midspan stress errors are within ±2 %, otherwise FAIL.

## Tube cantilever

**Solid tube**:
The CHS 168.3 × 8 section modelled as a mapped mesh of 20-node C3D20R brick elements around the circumference, through the wall and along the length, closed on itself with shared nodes and midside nodes on the true arcs.
_Avoid_: Pipe model, shell model

**Circumferential divisions**:
The number of elements around the circumference of the solid tube. It must be a multiple of 4 so that the top fibre, bottom fibre and neutral axis (0°, 90°, 180°, 270°) fall on nodes.
_Avoid_: Segments, sectors

**Tube mesh level**:
Circumferential divisions, element counts through the wall and along the length, e.g. coarse 8/1/10.

**Section discretisation error**:
The part of the FE error that comes from approximating the circular section with quadratic arcs over a finite number of circumferential divisions, measured because the targets use the exact annulus.
_Avoid_: Polygon error, geometry error

**Cowper shear coefficient**:
Cowper's (1966) shear coefficient for a hollow circle, κ = 6(1+ν)(1+m²)² / ((7+6ν)(1+m²)² + (20+12ν)m²) with m = r_i/r_o, used with the full annulus area as A_s in the tube's Timoshenko deflection. The thin-wall value κ = 0.5 is reported for information only.
_Avoid_: Shear factor, shear correction

**Tip-face mean deflection**:
The mean u_y of all tip-face nodes, compared with the reference node's deflection to show the coupling is not distorting the result (the tube has no material at its centroid, so there is no centreline node to compare with).
_Avoid_: Average tip deflection, centre deflection

**Midspan outer-surface nodes**:
Every node on the outer surface of the solid tube at x = L/2, corner and midside, used for the midspan stress fit.
_Avoid_: Stress nodes, midspan ring

**Top-fibre and bottom-fibre nodes**:
The midspan outer-surface nodes at y = r_o and y = −r_o, whose single-node σ_xx is shown next to the midspan stress fit.
_Avoid_: Top node, bottom node

**Midspan stress fit**:
The least-squares fit σ_xx = a·y + b over every midspan outer-surface node, giving the measured midspan stress a·r_o + b at the top fibre and −a·r_o + b at the bottom fibre. The intercept b lets the two fibres differ, so each is checked on its own.
_Avoid_: Mean stress, regression stress

**Observed order**:
The convergence order p = ln((e_c − e_m)/(e_m − e_f)) / ln 2 from the signed errors of the coarse, medium and fine mesh levels, reported for information and shown as not available when the ratio is not positive or a level is missing.
_Avoid_: Convergence rate

**Tube verdict**:
PASS when the fine mesh level's deflection error and the midspan stress fit errors at both fibres are within ±1 %, and the midspan stress fit error magnitude strictly decreases coarse → medium → fine at both fibres; otherwise FAIL. There is no verdict unless all three mesh levels were run.

## IPE 200 torsion

The solid I-beam, root face, tip face, mesh level, IPE 200 mesh level, error and target carry over from above. The reference node carries the torque instead of a tip load, and it is not measured (see **Distributing *COUPLING**).

**Torque**:
The tip load of the torsion benchmark, T = 5·10⁵ N·mm about +x by the right-hand rule, applied as `*CLOAD` on DOF 4 of the reference node. It turns the top flange towards +z.
_Avoid_: Moment, twisting moment, torsional load

**Tip twist**:
The twist φ(L) at the tip face, the measured value checked against the Vlasov twist.
_Avoid_: Tip rotation, end rotation, rotation angle

**Twist**:
How far a cross-section turns about the x axis, φ(x) in rad, measured as φ = (u_z,top − u_z,bottom)/h_m from the flange mid-plane centre nodes at each x station; positive for the torque about +x.
_Avoid_: Rotation, angle of twist

**St-Venant torsion**:
Torsion carried by shear stresses circulating in the section alone, with the section free to warp everywhere; it gives the twist φ_SV = T·x/(GJ), reported for information.
_Avoid_: Uniform torsion, pure torsion, free torsion

**Warping**:
The axial displacement u_x of a twisted open section, varying linearly across each flange width and changing sign at the web. The fixed root face restrains it; the tip face is free to warp.
_Avoid_: Out-of-plane displacement, axial distortion

**Vlasov twist**:
The twist of mixed torsion with warping restrained at the root and free at the tip, φ(x) = T/(GJ)·[x − (sinh λL − sinh λ(L−x))/(λ·cosh λL)]. Its tip value is the twist target.
_Avoid_: Warping-torsion twist, non-uniform twist, Timoshenko torsion

**Torsion constant**:
The St-Venant torsion constant of the thin-walled section, J = (2·b·t_f³ + (h − 2t_f)·t_w³)/3.
_Avoid_: Polar moment, J_t, torsional inertia

**Warping constant**:
I_w = I_f·h_m²/2, with I_f = t_f·b³/12 the second moment of one flange about its own vertical axis and h_m = h − t_f the distance between the flange mid-planes.
_Avoid_: Sectorial moment of inertia, C_w, Γ

**Torsion parameter**:
λ = √(GJ/(E·I_w)). λL ≈ 3.7 for this beam says how far warping restraint reaches: it cuts the tip twist to about 73 % of St-Venant.
_Avoid_: Torsion coefficient, decay constant

**Sectorial coordinate**:
The thin-walled coordinate ω that gives the shape of the warping over the section, ω = y·z on the flange mid-planes, with magnitude h_m·b/4 at the four flange tips.
_Avoid_: Warping function, unit warping

**Warping stress**:
The normal stress σ_w = −E·y·z·φ''(x) from restrained warping, linear across each flange width and opposite in sign on the two edges of a flange and on the two flanges. Its flange-tip magnitude E·ω·φ'' at x = L/4 is the warping stress target.
_Avoid_: Bimoment stress, warping normal stress, σ_xx

**Bimoment**:
The stress resultant of the warping stress, B(x) = −E·I_w·φ''(x), signed so that σ_w = B·ω/I_w with ω = y·z, consistent with σ_w = −E·y·z·φ''(x). For the torque about +x, φ'' > 0, so B is negative; its magnitude is largest at the root and falls to zero at the tip face, which is free to warp.
_Avoid_: Warping moment, flange moment

**Flange-tip edges**:
The four edges along x at the outer ends of the flange widths (y = ±h/2 … ±(h/2 − t_f), z = ±b/2), where warping stress is largest.
_Avoid_: Flange corners, flange edges

**Flange mid-plane centre nodes**:
The nodes on each flange mid-plane (y = ±h_m/2) over the web footprint (|z| ≤ t_w/2), whose mean u_z at each x station gives the twist. Over the web footprint rather than only at z = 0, because a mesh level with an odd number of elements through the flange thickness has no node at the centre.
_Avoid_: Centre-line nodes, twist nodes

**Distributing *COUPLING**:
The CalculiX `*COUPLING` + `*DISTRIBUTING` (DOFs 1–6) constraint that spreads the reference node's torque over a face-based tip surface without stiffening it, so the tip face can warp. Unlike `*DISTRIBUTING COUPLING`, which silently drops a moment, it carries the torque. ccx reports the reference node's displacement as zero under it. See ADR 0003.
_Avoid_: Coupling, MPC, distributing coupling (that is the `*DISTRIBUTING COUPLING` card above)

**Zero-twist guard**:
The check that stops a run whose |φ(L)| is below 1 % of the St-Venant tip twist with an error and no report, so a load introduction that drops the torque cannot pass quietly.
_Avoid_: Sanity check, zero check

## NAFEMS LE10 thick plate

Mesh level, error and verdict carry over from above. There is no root face, tip face or reference node; the target is a published reference value instead of an analytical one.

**Thick plate**:
The NAFEMS LE10 model: a quarter of an elliptic annulus between the inner ellipse x²/2000² + y²/1000² = 1 and the outer ellipse x²/3250² + y²/2750² = 1 (mm), 600 mm thick with the mid-plane at z = 0, under 1 MPa pressure on its top face (z = +300 mm), modelled as a mapped mesh of C3D20R bricks with midside nodes on the ellipses.
_Avoid_: Plate, slab, LE10 model

**Point D**:
The node at (2000, 0, 300) mm, on the hole edge, on the x axis, on the loaded top face, where σ_yy is checked against the published reference value. The plate's stress state is fully three-dimensional, but D's exact state is biaxial: it lies on the traction-free hole surface (normal −x) and the loaded top face, so σ_xx and every shear component vanish and σ_zz = −p.
_Avoid_: Check point, stress point

**Point A**:
The other end of the hole edge, at (0, 1000, 300) mm on the y axis.

**Hole edge**:
The inner ellipse on the top face, from point D to point A, along which σ_yy and u_z are plotted.
_Avoid_: Inner edge, hole boundary

**Line EE′**:
The outer elliptical face at mid-thickness (z = 0), every corner and midside node of it, on which u_z = 0 holds the plate up. The constraint is singular, so stresses near it depend on the mesh.
_Avoid_: Support line, edge support, outer edge

**LE10 mesh level**:
Element counts around the annulus × across it × through the thickness, e.g. coarse 6×4×2. Each line across the annulus joins the inner and outer ellipses at one parametric angle θ, (a cos θ, b sin θ), with uniform spacing. The thickness count is even so that line EE′ has nodes.

**Published reference value**:
A target taken from published verification documents rather than derived in the repo: σ_yy(D) = −5.38 MPa, compressive, from four vendor documents that agree on it. The primary NAFEMS source was not consulted. See ADR 0004.
_Avoid_: Reference solution, NAFEMS value, expected value

**Richardson estimate**:
The converged σ_yy(D) extrapolated from the coarse, medium and fine C3D20R levels at a constant refinement ratio of 2, reported beside the published reference value and flagged when more than 2 % from it. The flag is for information and does not affect the LE10 verdict.
_Avoid_: Extrapolated value, converged value

**LE10 verdict**:
PASS when the fine C3D20R level's σ_yy(D) is within ±3 % of the published reference value, with the same sign, and |fine − medium| < |medium − coarse|; otherwise FAIL. There is no verdict unless all three mesh levels were run.

**Sanity guard**:
A check on the solved model that stops a run with exit code 2 and no report when the deck is quietly wrong. The LE10 guards check the mesh volume against the exact quarter-annulus volume and the total reaction on line EE′ against the applied load. The zero-twist guard of the torsion benchmark is one too.
_Avoid_: Sanity check, assertion, validation

## Tennis-impact study

Mesh level, verdict and sanity guard carry over from above. Stage 1 is the string bed alone; the ball and the frame come in later stages. Units are N, mm, s, tonne (t) and MPa.

**String bed**:
The 16 main strings and 19 cross strings inside the elliptical head (semi-axes 165 mm along x and 124 mm along y), in the z = 0 plane, clamped where each string meets the head ellipse. Each string is a chain of SPRINGA elements with the pre-tension built into the spring curve, and MASS elements carry the string's mass. See ADR 0005.
_Avoid_: Racket, net, string grid, stringbed

**Main string**:
A string parallel to the head's long axis (x). The main strings are evenly spaced across the head in y.
_Avoid_: Long string, vertical string, main

**Cross string**:
A string parallel to the head's short axis (y). The cross strings are evenly spaced across the head in x.
_Avoid_: Short string, horizontal string, cross

**Crossing**:
A point where a main string and a cross string meet. Both strings share one node there; stage 1 has no sliding or friction between them.
_Avoid_: Intersection, junction, knot

**Bay**:
The part of a string between two neighbouring crossings, or between a crossing and the head ellipse. A tennis-impact mesh level splits each bay into the same number of spring segments: 1 on coarse, 2 on medium and 4 on fine.
_Avoid_: Span, segment (a segment is one spring element)

**Pre-tension**:
T₀ = 250 N, the tension in every string at rest. It is built into each spring's force–elongation curve, which passes through (T₀, 0) with slope EA/L_e, so it exists from time zero without a separate static step.
_Avoid_: Prestress, string tension, initial tension

**Tension-net reference**:
The pure-numpy linear model of the string bed that the measured stiffness and frequency are checked against: shared crossing nodes, clamped ends, out-of-plane stiffness T₀/L_e per segment and the same lumped masses as the deck.
_Avoid_: Analytical solution, membrane model, reference solution

**Critical time increment**:
Δt_crit, the smallest 2·√(m_n / R_n) over the free nodes, with m_n the nodal mass and R_n the row sum of the node's stiffness: every attached segment adds (EA + T₀)/L_e, and once more for its coupling to a free neighbour. It is a Gershgorin bound, so it never exceeds the exact stability limit 2/ω_max. The explicit run uses Δt = 0.5 × Δt_crit, set with `DIRECT` because ccx's automatic increment counts only solid elements.
_Avoid_: Stable time step, Courant limit, CFL step

**Energy drift**:
How far the total energy (kinetic plus spring) of an unloaded explicit run moves from its initial value, as a fraction of it. Energies are computed in Python from the nodal output, because ccx has no energy print card.
_Avoid_: Energy error, energy loss

**Rest run**:
The explicit run with no load, over a few periods of the tension-net reference's fundamental. The tension guard checks that every clamped-end tension stays within 0.5 % of T₀ throughout.
_Avoid_: Idle run, zero-load run, equilibrium check

**Quasi-static run**:
The explicit run that ramps a small +z load F at the centre node up linearly over at least 10 periods of the tension-net reference's fundamental, through an `*AMPLITUDE`, and then holds it for at least 5 periods: the hold window. The slow ramp barely excites the bed, so the explicit solver gives a static answer.
_Avoid_: Static run, load run, ramp test

**Centre stiffness**:
F ÷ the mean centre-node deflection over the hold window of the quasi-static run; the mean averages out the remaining undamped oscillation. Its reference is F / w_centre from the tension-net reference's linear solve K·w = F·e_centre.
_Avoid_: Bed stiffness, string-bed stiffness, spring rate

**Free-vibration run**:
The explicit run that starts the undeformed bed with a z-velocity shaped like the reference fundamental mode and lets it swing for at least 10 periods. Its fundamental frequency comes from the zero crossings of the centre-node displacement; the energy-drift guard checks that the total energy stays within 1 % of its initial value.
_Avoid_: Pluck test, modal run, eigenvalue run

**Fine reference frequency**:
The tension-net reference's fundamental at 8 segments per bay, twice the fine level's, shown beside every level's measured frequency for information: the gap to it is mostly that level's discretisation error, while the gap to its same-discretisation reference is the solver's. It is never solved with ccx.
_Avoid_: Converged frequency, exact frequency

**Tennis-impact verdict**:
PASS when, on every one of the coarse, medium and fine levels, the centre stiffness is within ±2 % and the fundamental frequency within ±1 % of the tension-net reference at the same discretisation; otherwise FAIL. There is no verdict unless all three levels were run. The published frequency range of real string beds, roughly 500–600 Hz, is shown for information only.
_Avoid_: Stage-1 result, pass criteria

## Lens-cap squeeze study

The squeeze of the slip-on cap for a 73 mm lens between two fingers, rebuilt from `slip-on-cap-73_0.step` and compared with the hand-scripted model in `lens-cap-design`. Units are N, mm and MPa.

**STEP route**:
Building a model from a CAD part with the calculix MCP tools only: `cad_mesh` meshes the STEP file with Gmsh, the faces the model needs are picked from the face table by name, the deck is put together with `inp_edit`, and `ccx_solve` and the `frd_*` tools solve and query it. There is no meshing script for the part and no deck generator; small helper parts such as the lens cap's finger pads may still be meshed by a short cgx script run with `cgx_run_batch`.
_Avoid_: CAD import, Gmsh route, automatic meshing

**Face table**:
The table `cad_mesh` returns with one row per CAD face `F<n>`: surface type (plane, cylinder, cone, sphere, torus, other), area, centroid, plane normal or cylinder axis and radius, and node count. It is how a face in words ("the outer wall") is found by name; it is returned, not saved, and `cad_mesh.json` keeps a copy.
_Avoid_: Face list, surface report, geometry table

**Face sets**:
The node set `N_F<n>` and the element-face surface `S_F<n>` that `cad_mesh` writes for CAD face `F<n>`. The numbers come from the STEP file's OpenCASCADE face order, so they stay the same when the part is re-meshed; node ids do not.
_Avoid_: Face groups, physical groups, named selections

**Straight-sided C3D10**:
A 10-node tetrahedron whose mid-side nodes are the midpoints of its edges, not points on the CAD surface (`cad_mesh` with `straight_sided`). It avoids the negative Jacobians of curved elements on the thin cap wall, at a geometry error of about 0.013 mm at size 2, and was about 4 % softer than the curved mesh in a wall-pressure test at size 2; in the squeeze at size 1 the two agree within 0.6 %.
_Avoid_: Linear-geometry tet, subparametric element

**Finger pad**:
A rigid body with a face curved in z (radius 10 mm), 15 mm tall and 24 mm wide, that stands for a fingertip and presses the outer wall `S_F3` through frictional contact (μ = 0.5). The whole-cap STEP route has one at +x and one at −x; `out-73` and the quarter model have half of one and symmetry planes.
_Avoid_: Finger, indenter, platen

**Squeeze**:
The reduction of the cap's outer diameter between the pads: twice the pad travel after the 0.05 mm initial gap has closed. Each run goes to 10 mm.
_Avoid_: Deflection, compression, travel (travel is one pad's motion)

**Finger force**:
The force one finger pushes with: the x reaction at its pad's reference node, doubled in `out-73` and the quarter model because their pad is half a finger. Read from the `.dat` file by `force_curve.py`, with the rules of `force_deflection.py`.
_Avoid_: Squeeze force, reaction, load

**out-73**:
The hand-scripted reference run in `lens-cap-design/fea/out-73`: a quarter of the cap in C3D20R hexahedra meshed with cgx, with symmetry planes at x = 0 and y = 0. Its `.dat` file is copied to `reference/out-73-squeeze.dat`.
_Avoid_: Hex model, reference solution, baseline

**Quarter model**:
The STEP route on a quarter of the cap (x ≥ 0, y ≥ 0), as `out-73` is: `cad_mesh` cuts the part with `cut_planes` before meshing, the cut faces get symmetry conditions, one soft z spring holds the floor centre, and half a pad presses the outer wall. It costs about a quarter of the whole cap, which makes a size-1 mesh affordable.
_Avoid_: Symmetry model, reduced model

**Cut face**:
A face `cad_mesh` makes where a cut plane meets the part, marked `"cut": true` in the face table, with its own `N_F<n>` and `S_F<n>`. In the quarter model, F3 (x = 0) is fixed in x and F2 (y = 0) in y. The cut renumbers the part's faces, so the outer wall is F11 there, not F3.
_Avoid_: Symmetry face, section face

**End-force gap**:
The finger force of the STEP route at 10 mm squeeze over `out-73`'s, minus one. Within ±5 % means the STEP route reproduces the hand-scripted model; a larger gap is reported and explained, not hidden.
_Avoid_: Error, deviation, verdict
