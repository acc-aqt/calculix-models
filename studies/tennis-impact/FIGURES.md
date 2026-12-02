# Tennis impact figures

Generated with cgx by `python plots.py` from the solver output of `python benchmark.py`, and by `python plots.py --stage 2` and `--stage 3` from that of `python benchmark.py --stage 2` and `--stage 3`. Do not edit by hand. The numbers are in [REPORT.md](REPORT.md), [REPORT-stage2.md](REPORT-stage2.md) and [REPORT-stage3.md](REPORT-stage3.md).

## Stage 1: string bed

### Figure 1. String bed

| coarse 1/bay | medium 2/bay | fine 4/bay |
|---|---|---|
| ![Figure 1, coarse 1/bay: String bed](figures/fig1-model-coarse.png) | ![Figure 1, medium 2/bay: String bed](figures/fig1-model-medium.png) | ![Figure 1, fine 4/bay: String bed](figures/fig1-model-fine.png) |

**coarse 1/bay.** The coarse 1/bay string bed seen from +z, x to the right along the head's long axis: 35 strings, the main strings along x and the cross strings along y, sharing a node at every crossing. Each bay is split into 1 segment, 555 SPRINGA segments in all between 330 nodes, drawn as black dots. Red: the 70 clamped ends, where the strings meet the head ellipse. Blue: the centre node, the crossing at (0, −7.29) mm nearest the head centre. cgx draws the springs from the .frd, where ccx writes them as 2-node lines.

**medium 2/bay.** The medium 2/bay string bed seen from +z, x to the right along the head's long axis: 35 strings, the main strings along x and the cross strings along y, sharing a node at every crossing. Each bay is split into 2 segments, 1110 SPRINGA segments in all between 885 nodes, drawn as black dots. Red: the 70 clamped ends, where the strings meet the head ellipse. Blue: the centre node, the crossing at (0, −7.29) mm nearest the head centre. cgx draws the springs from the .frd, where ccx writes them as 2-node lines.

**fine 4/bay.** The fine 4/bay string bed seen from +z, x to the right along the head's long axis: 35 strings, the main strings along x and the cross strings along y, sharing a node at every crossing. Each bay is split into 4 segments, 2220 SPRINGA segments in all between 1995 nodes, drawn as black dots. Red: the 70 clamped ends, where the strings meet the head ellipse. Blue: the centre node, the crossing at (0, −7.29) mm nearest the head centre. cgx draws the springs from the .frd, where ccx writes them as 2-node lines.

### Figure 2. Clamped-end reactions after the rest run

| coarse 1/bay | medium 2/bay | fine 4/bay |
|---|---|---|
| ![Figure 2, coarse 1/bay: Clamped-end reactions after the rest run](figures/fig2-reactions-coarse.png) | ![Figure 2, medium 2/bay: Clamped-end reactions after the rest run](figures/fig2-reactions-medium.png) | ![Figure 2, fine 4/bay: Clamped-end reactions after the rest run](figures/fig2-reactions-fine.png) |

**coarse 1/bay.** Reaction force magnitude |RF| at the clamped ends at the end of the rest run, t = 3.865 ms: all 70 clamped ends carry 250.0 N, the pre-tension T₀ = 250 N. The free nodes carry no reaction (0 N). The colour scale is cgx's, from the smallest to the largest value shown.

**medium 2/bay.** Reaction force magnitude |RF| at the clamped ends at the end of the rest run, t = 3.862 ms: all 70 clamped ends carry 250.0 N, the pre-tension T₀ = 250 N. The free nodes carry no reaction (0 N). The colour scale is cgx's, from the smallest to the largest value shown.

**fine 4/bay.** Reaction force magnitude |RF| at the clamped ends at the end of the rest run, t = 3.861 ms: all 70 clamped ends carry 250.0 N, the pre-tension T₀ = 250 N. The free nodes carry no reaction (0 N). The colour scale is cgx's, from the smallest to the largest value shown.

### Figure 3. Displacement after the rest run

| coarse 1/bay | medium 2/bay | fine 4/bay |
|---|---|---|
| ![Figure 3, coarse 1/bay: Displacement after the rest run](figures/fig3-displacement-coarse.png) | ![Figure 3, medium 2/bay: Displacement after the rest run](figures/fig3-displacement-medium.png) | ![Figure 3, fine 4/bay: Displacement after the rest run](figures/fig3-displacement-fine.png) |

**coarse 1/bay.** Displacement magnitude |U| on the strings at the end of the rest run, t = 3.865 ms: the largest |U| is 0 mm. With no load and the pre-tension in equilibrium at every crossing, the bed does not move.

**medium 2/bay.** Displacement magnitude |U| on the strings at the end of the rest run, t = 3.862 ms: the largest |U| is 0 mm. With no load and the pre-tension in equilibrium at every crossing, the bed does not move.

**fine 4/bay.** Displacement magnitude |U| on the strings at the end of the rest run, t = 3.861 ms: the largest |U| is 0 mm. With no load and the pre-tension in equilibrium at every crossing, the bed does not move.

### Figure 4. Initial velocity of the free-vibration run

| coarse 1/bay | medium 2/bay | fine 4/bay |
|---|---|---|
| ![Figure 4, coarse 1/bay: Initial velocity of the free-vibration run](figures/fig4-initial-velocity-coarse.png) | ![Figure 4, medium 2/bay: Initial velocity of the free-vibration run](figures/fig4-initial-velocity-medium.png) | ![Figure 4, fine 4/bay: Initial velocity of the free-vibration run](figures/fig4-initial-velocity-fine.png) |

**coarse 1/bay.** Out-of-plane velocity v_z on the strings at the first output of the free-vibration run, t = 50.5 µs: the initial velocity field, the reference fundamental mode (f = 776.13 Hz) scaled to ω·A = 487.7 mm/s for a 0.1 mm swing. By this time it has decayed with cos(ωt) to a peak of 473.0 mm/s without changing shape: largest in the middle of the bed and falling to 0 at the clamped ends, with no node line. The colour scale is cgx's, from the smallest to the largest value shown.

**medium 2/bay.** Out-of-plane velocity v_z on the strings at the first output of the free-vibration run, t = 51.4 µs: the initial velocity field, the reference fundamental mode (f = 776.86 Hz) scaled to ω·A = 488.1 mm/s for a 0.1 mm swing. By this time it has decayed with cos(ωt) to a peak of 472.8 mm/s without changing shape: largest in the middle of the bed and falling to 0 at the clamped ends, with no node line. The colour scale is cgx's, from the smallest to the largest value shown.

**fine 4/bay.** Out-of-plane velocity v_z on the strings at the first output of the free-vibration run, t = 51.4 µs: the initial velocity field, the reference fundamental mode (f = 777.04 Hz) scaled to ω·A = 488.2 mm/s for a 0.1 mm swing. By this time it has decayed with cos(ωt) to a peak of 472.9 mm/s without changing shape: largest in the middle of the bed and falling to 0 at the clamped ends, with no node line. The colour scale is cgx's, from the smallest to the largest value shown.

### Figure 5. Free-vibration run at a peak

| coarse 1/bay | medium 2/bay | fine 4/bay |
|---|---|---|
| ![Figure 5, coarse 1/bay: Free-vibration run at a peak](figures/fig5-peak-coarse.png) | ![Figure 5, medium 2/bay: Free-vibration run at a peak](figures/fig5-peak-medium.png) | ![Figure 5, fine 4/bay: Free-vibration run at a peak](figures/fig5-peak-fine.png) |

**coarse 1/bay.** The string bed at t = 6.765 ms, the printed time at which the centre node swings furthest, w = 0.1000 mm. The displacements are drawn 300× enlarged and the view is tilted 60° from the top view; the colour is the out-of-plane displacement w. The bed bulges as one dome, the shape of the fundamental mode.

**medium 2/bay.** The string bed at t = 9.976 ms, the printed time at which the centre node swings furthest, w = -0.0996 mm. The displacements are drawn 300× enlarged and the view is tilted 60° from the top view; the colour is the out-of-plane displacement w. The bed bulges as one dome, the shape of the fundamental mode.

**fine 4/bay.** The string bed at t = 9.974 ms, the printed time at which the centre node swings furthest, w = -0.0996 mm. The displacements are drawn 300× enlarged and the view is tilted 60° from the top view; the colour is the out-of-plane displacement w. The bed bulges as one dome, the shape of the fundamental mode.

### Figure 6. Quasi-static run during the hold

| coarse 1/bay | medium 2/bay | fine 4/bay |
|---|---|---|
| ![Figure 6, coarse 1/bay: Quasi-static run during the hold](figures/fig6-hold-coarse.png) | ![Figure 6, medium 2/bay: Quasi-static run during the hold](figures/fig6-hold-medium.png) | ![Figure 6, fine 4/bay: Quasi-static run during the hold](figures/fig6-hold-fine.png) |

**coarse 1/bay.** The string bed at t = 19.327 ms, the end of the quasi-static run, under the centre load F = 2.5 N in +z: ramped up over 12.884 ms (10 reference periods) and held since. Red: the load point, the centre node. At this time the centre node deflects by w = 0.0941 mm; the centre stiffness in REPORT.md comes from its mean over the hold. The displacements are drawn 300× enlarged and the view is tilted 60° from the top view; the colour is the out-of-plane displacement w. The bed tents to a point under the load, the deflection falling off towards the clamped ends.

**medium 2/bay.** The string bed at t = 19.308 ms, the end of the quasi-static run, under the centre load F = 2.5 N in +z: ramped up over 12.872 ms (10 reference periods) and held since. Red: the load point, the centre node. At this time the centre node deflects by w = 0.0942 mm; the centre stiffness in REPORT.md comes from its mean over the hold. The displacements are drawn 300× enlarged and the view is tilted 60° from the top view; the colour is the out-of-plane displacement w. The bed tents to a point under the load, the deflection falling off towards the clamped ends.

**fine 4/bay.** The string bed at t = 19.304 ms, the end of the quasi-static run, under the centre load F = 2.5 N in +z: ramped up over 12.869 ms (10 reference periods) and held since. Red: the load point, the centre node. At this time the centre node deflects by w = 0.0942 mm; the centre stiffness in REPORT.md comes from its mean over the hold. The displacements are drawn 300× enlarged and the view is tilted 60° from the top view; the colour is the out-of-plane displacement w. The bed tents to a point under the load, the deflection falling off towards the clamped ends.

## Stage 2: ball

### Figure 7. Ball between the plates

| coarse 4/edge | medium 8/edge | fine 12/edge |
|---|---|---|
| ![Figure 7, coarse 4/edge: Ball between the plates](figures/fig7-ball-coarse.png) | ![Figure 7, medium 8/edge: Ball between the plates](figures/fig7-ball-medium.png) | ![Figure 7, fine 12/edge: Ball between the plates](figures/fig7-ball-fine.png) |

**coarse 4/edge.** The coarse 4/edge ball between the two plates of the squeeze run, cut in half through its pole and seen from −y, z up: a spherified cube of 256 C3D8 elements and 321 nodes, an inner cube of 4×4×4 elements wrapped by six curved blocks of 2 layers, every outer node on the sphere of d = 67 mm. Black: the ball's surface nodes in this half, the slave nodes of its node-to-surface contact with each plate. Blue: the fixed plate's contact face, a master surface; the pushing plate's is its underside. Red: the pole, the lowest node, where the ball touches the fixed plate, and the two elements of this half that meet there. The plates are 67 mm square and 5 mm thick.

**medium 8/edge.** The medium 8/edge ball between the two plates of the squeeze run, cut in half through its pole and seen from −y, z up: a spherified cube of 2048 C3D8 elements and 2273 nodes, an inner cube of 8×8×8 elements wrapped by six curved blocks of 4 layers, every outer node on the sphere of d = 67 mm. Black: the ball's surface nodes in this half, the slave nodes of its node-to-surface contact with each plate. Blue: the fixed plate's contact face, a master surface; the pushing plate's is its underside. Red: the pole, the lowest node, where the ball touches the fixed plate, and the two elements of this half that meet there. The plates are 67 mm square and 5 mm thick.

**fine 12/edge.** The fine 12/edge ball between the two plates of the squeeze run, cut in half through its pole and seen from −y, z up: a spherified cube of 6912 C3D8 elements and 7393 nodes, an inner cube of 12×12×12 elements wrapped by six curved blocks of 6 layers, every outer node on the sphere of d = 67 mm. Black: the ball's surface nodes in this half, the slave nodes of its node-to-surface contact with each plate. Blue: the fixed plate's contact face, a master surface; the pushing plate's is its underside. Red: the pole, the lowest node, where the ball touches the fixed plate, and the two elements of this half that meet there. The plates are 67 mm square and 5 mm thick.

### Figure 8. Squeeze run at 80 N

| coarse 4/edge | medium 8/edge | fine 12/edge |
|---|---|---|
| ![Figure 8, coarse 4/edge: Squeeze run at 80 N](figures/fig8-squeeze-coarse.png) | ![Figure 8, medium 8/edge: Squeeze run at 80 N](figures/fig8-squeeze-medium.png) | ![Figure 8, fine 12/edge: Squeeze run at 80 N](figures/fig8-squeeze-fine.png) |

**coarse 4/edge.** The coarse 4/edge ball in the squeeze run at t = 81.385 ms, the first printed time at which the fixed plate's reaction reaches 80 N: F = 80.7 N. The poles have closed by d = 6.67 mm; REPORT-stage2.md interpolates the deformation at exactly 80 N between this and the printed time before. The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to 0.16 MPa for all three levels, drawn on the ball at true scale and seen from −y, 20° from below, with the plates hidden so the contact patch shows. The surface's von Mises stress peaks at 0.151 MPa, at the pole; the nodes in contact with the fixed plate reach 12.8 mm out. These are ccx's nodal stresses, extrapolated from each element's integration points and averaged over the elements at a node. Only a few elements span the contact patch, so the peak depends on the mesh level, and on a coarse ball the colour bands follow the element edges.

**medium 8/edge.** The medium 8/edge ball in the squeeze run at t = 72.017 ms, the first printed time at which the fixed plate's reaction reaches 80 N: F = 82.5 N. The poles have closed by d = 6.03 mm; REPORT-stage2.md interpolates the deformation at exactly 80 N between this and the printed time before. The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to 0.16 MPa for all three levels, drawn on the ball at true scale and seen from −y, 20° from below, with the plates hidden so the contact patch shows. The surface's von Mises stress peaks at 0.129 MPa, on the ball's lower half 6.5 mm from its vertical axis; the nodes in contact with the fixed plate reach 9.1 mm out. These are ccx's nodal stresses, extrapolated from each element's integration points and averaged over the elements at a node. Only a few elements span the contact patch, so the peak depends on the mesh level, and on a coarse ball the colour bands follow the element edges.

**fine 12/edge.** The fine 12/edge ball in the squeeze run at t = 70.056 ms, the first printed time at which the fixed plate's reaction reaches 80 N: F = 80.8 N. The poles have closed by d = 5.95 mm; REPORT-stage2.md interpolates the deformation at exactly 80 N between this and the printed time before. The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to 0.16 MPa for all three levels, drawn on the ball at true scale and seen from −y, 20° from below, with the plates hidden so the contact patch shows. The surface's von Mises stress peaks at 0.105 MPa, on the ball's upper half 9.6 mm from its vertical axis; the nodes in contact with the fixed plate reach 9.6 mm out. These are ccx's nodal stresses, extrapolated from each element's integration points and averaged over the elements at a node. Only a few elements span the contact patch, so the peak depends on the mesh level, and on a coarse ball the colour bands follow the element edges.

### Figure 9. Drop run at maximum compression

| coarse 4/edge | medium 8/edge | fine 12/edge |
|---|---|---|
| ![Figure 9, coarse 4/edge: Drop run at maximum compression](figures/fig9-drop-coarse.png) | ![Figure 9, medium 8/edge: Drop run at maximum compression](figures/fig9-drop-medium.png) | ![Figure 9, fine 12/edge: Drop run at maximum compression](figures/fig9-drop-fine.png) |

**coarse 4/edge.** The coarse 4/edge ball in the drop run at t = 2.013 ms, the printed time of the largest contact force, F = 469 N: maximum compression. The peak contact force in REPORT-stage2.md can be a little higher: it reads the force at every increment, from a separate force-only run, while this run prints only every few increments. The poles have closed by 9.98 mm. The pole has moved down by 1.55 mm from 1 mm above the fixed plate, so it is 0.55 mm into the plate, the penalty contact's penetration. The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to 0.26 MPa for all three levels, drawn on the ball at true scale and seen from −y, 20° from below, with the plates hidden so the contact patch shows. The surface's von Mises stress peaks at 0.257 MPa, on the ball's lower half 12.8 mm from its vertical axis; the nodes in contact with the fixed plate reach 16.9 mm out. These are ccx's nodal stresses, extrapolated from each element's integration points and averaged over the elements at a node. Only a few elements span the contact patch, so the peak depends on the mesh level, and on a coarse ball the colour bands follow the element edges.

**medium 8/edge.** The medium 8/edge ball in the drop run at t = 1.761 ms, the printed time of the largest contact force, F = 460 N: maximum compression. The peak contact force in REPORT-stage2.md can be a little higher: it reads the force at every increment, from a separate force-only run, while this run prints only every few increments. The poles have closed by 9.63 mm. The pole has moved down by 1.39 mm from 1 mm above the fixed plate, so it is 0.39 mm into the plate, the penalty contact's penetration. The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to 0.26 MPa for all three levels, drawn on the ball at true scale and seen from −y, 20° from below, with the plates hidden so the contact patch shows. The surface's von Mises stress peaks at 0.195 MPa, on the ball's lower half 14.0 mm from its vertical axis; the nodes in contact with the fixed plate reach 19.2 mm out. These are ccx's nodal stresses, extrapolated from each element's integration points and averaged over the elements at a node. Only a few elements span the contact patch, so the peak depends on the mesh level, and on a coarse ball the colour bands follow the element edges.

**fine 12/edge.** The fine 12/edge ball in the drop run at t = 1.812 ms, the printed time of the largest contact force, F = 435 N: maximum compression. The peak contact force in REPORT-stage2.md can be a little higher: it reads the force at every increment, from a separate force-only run, while this run prints only every few increments. The poles have closed by 10.16 mm. The pole has moved down by 0.94 mm from 1 mm above the fixed plate, so it is 0.06 mm above the plate's surface, in the middle of the contact patch, while the nodes around it press into the plate. The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to 0.26 MPa for all three levels, drawn on the ball at true scale and seen from −y, 20° from below, with the plates hidden so the contact patch shows. The surface's von Mises stress peaks at 0.161 MPa, at the pole; the nodes in contact with the fixed plate reach 18.0 mm out. These are ccx's nodal stresses, extrapolated from each element's integration points and averaged over the elements at a node. Only a few elements span the contact patch, so the peak depends on the mesh level, and on a coarse ball the colour bands follow the element edges.

## Stage 3: ball on the string bed

### Figure 10. Centre impact

| first touch | peak | lift-off |
|---|---|---|
| ![Figure 10, first touch: Centre impact](figures/fig10-impact-first-touch.png) | ![Figure 10, peak: Centre impact](figures/fig10-impact-peak.png) | ![Figure 10, lift-off: Centre impact](figures/fig10-impact-lift-off.png) |

**first touch.** The centre impact of the coarse 4/edge ball on the medium 2/bay bed at the crossing (0, −7.29) mm, at t = 0.050 ms, the first printed time with a string node in the ball: F = 59 N. The ball started with its pole 1 mm above the bed, moving at 30 m/s. Seen from −y, 20° from above: the half of the bed and of the ball behind the plane y = −7.29 mm through the crossing, at true scale. The strings are coloured by their z-displacement w in mm on a fixed scale from −30 to 0 mm; strings above the bed's plane show in the top colour. The ball is drawn plain; its cut face shows how it is squashed.

**peak.** The centre impact of the coarse 4/edge ball on the medium 2/bay bed at the crossing (0, −7.29) mm, at t = 1.906 ms, the printed time of the largest contact force, F = 2001 N. The centre crossing is 26.6 mm down and the ball's poles have closed by 18.3 mm. Seen from −y, 20° from above: the half of the bed and of the ball behind the plane y = −7.29 mm through the crossing, at true scale. The strings are coloured by their z-displacement w in mm on a fixed scale from −30 to 0 mm; strings above the bed's plane show in the top colour. The ball is drawn plain; its cut face shows how it is squashed.

**lift-off.** The centre impact of the coarse 4/edge ball on the medium 2/bay bed at the crossing (0, −7.29) mm, at t = 3.812 ms, the first printed time after the contact, with no string node in the ball. The centre crossing has swung back to w = +1.8 mm. Seen from −y, 20° from above: the half of the bed and of the ball behind the plane y = −7.29 mm through the crossing, at true scale. The strings are coloured by their z-displacement w in mm on a fixed scale from −30 to 0 mm; strings above the bed's plane show in the top colour. The ball is drawn plain; its cut face shows how it is squashed.

### Figure 11. Contact force over time, centre and edge impact

| medium 2/bay bed, coarse 4/edge ball |
|---|
| ![Figure 11, medium 2/bay bed, coarse 4/edge ball: Contact force over time, centre and edge impact](figures/fig11-contact-force.png) |

**medium 2/bay bed, coarse 4/edge ball.** The total contact force over time of two bed impact runs of the coarse 4/edge ball on the medium 2/bay bed at 30 m/s: at the centre crossing (0, −7.29) mm, a peak of 2001 N and contact for 3.71 ms, 117 mm from the nearest clamped end, and at the edge crossing (99, −7.29) mm out along the head's long axis, a peak of 2085 N and contact for 3.36 ms, 65 mm from the nearest clamped end. The edge crossing is the furthest out along that axis whose contact patch stays two bays inside the frame. The force is K·A·δ summed over the string nodes in the ball at the run's printed times, 50 µs apart, so the contact times here are counted in printed times; REPORT-stage3.md counts them in increments.
