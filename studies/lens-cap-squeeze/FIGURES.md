# Lens cap squeeze: figures

Rendered by hand with a local cgx 2.24 from the scripts in `cgx/` (one per figure). Figures 1–6
are run from the study folder: figures 1–3 read `cap.inp`, figure 4 `squeeze.inp`, and figures 5
and 6 `results/squeeze.frd`, the solved run's result file (not committed: about 300 MB). Figures
7 and 8, of the quarter model, are run from `quarter/` (`cgx -b ../cgx/fig7-quarter-setup.fbd`)
and read `squeeze-s2.inp` and `results/squeeze-s2.frd` (not committed: about 80 MB).

## Figure 1. Mesh

![Figure 1: the cap meshed at size 2 mm](figures/fig1-mesh.png)

The whole cap meshed by `cad_mesh` at size 2 mm, seen from above at an angle: 34065 nodes and
16989 C3D10 elements, element edges drawn in black. Script: `cgx/fig1-mesh.fbd`.

## Figure 2. The pad contact surface

![Figure 2: the outer wall S_F3 in red](figures/fig2-faces.png)

The same view with the outer-wall surface `S_F3` (CAD face F3, the cylinder of radius 38.5 mm)
in red: the surface the two finger pads press on. The rim and floor fillets above and below it
(F4, F2) are separate faces and stay green. Script: `cgx/fig2-faces.fbd`.

## Figure 3. The floor-centre spring node

![Figure 3: the floor S_F1 in magenta and spring node 4001 in blue](figures/fig3-spring-node.png)

The cap seen from below at an angle: the outside of the floor, `S_F1` (CAD face F1, the plane
z = 0 with normal −z), in magenta, and the spring node 4001 of `N_F1`, at (0.291, −0.177, 0) mm,
as a blue square at the centre. Script: `cgx/fig3-spring-node.fbd`.

## Figure 4. The squeeze setup

![Figure 4: the cap with the two pads in magenta and the contact halves of S_F3 in yellow](figures/fig4-setup.png)

The squeeze deck before the solve: the two rigid finger pads at +x and −x in magenta, 0.05 mm
off the wall, and the outer wall `S_F3` in yellow, split at x = 0 into the slave surfaces
`Swallp` and `Swallm`, one per pad. The soft springs on the floor nodes (figure 3) are out of
sight below. Script: `cgx/fig4-setup.fbd`.

## Figure 5. The deformed cap

![Figure 5: the squeezed cap coloured by displacement magnitude](figures/fig5-deformed.png)

The cap at the end of the squeeze, each pad 5.05 mm in, true scale (displacement factor 1),
coloured by the displacement magnitude in mm. The cap ovalises: the wall between the pads bulges
out along y, and the largest displacement, 13.0 mm, is at the top of the wall on the y axis,
where the wall also leans out and down as the floor drops. Script: `cgx/fig5-deformed.fbd`.

## Figure 6. Von Mises stress

![Figure 6: the squeezed cap coloured by von Mises stress](figures/fig6-mises.png)

The same state coloured by von Mises stress in MPa. The highest value, 1.08 MPa, is on the outer
wall under the pads; the wall bends most there and at the bulges along y. The pads are rigid and
carry no stress. Script: `cgx/fig6-mises.fbd`.

## Figure 7. The quarter model

![Figure 7: the quarter cap with its cut faces in red and blue, the half pad in magenta](figures/fig7-quarter-setup.png)

The quarter squeeze deck before the solve, size 2, seen from inside the cap: the cut face `S_F3`
at x = 0 in red (fixed in x) and the cut face `S_F2` at y = 0 in blue (fixed in y), the half pad
at +x in magenta, and the floor-centre spring node 1 of `N_F1` at (0, 0, 0) as a black square
where the two cut faces meet. The outer wall `S_F11`, the contact surface, faces away from the
viewer. Script: `cgx/fig7-quarter-setup.fbd`.

## Figure 8. The quarter, von Mises stress

![Figure 8: the squeezed quarter coloured by von Mises stress](figures/fig8-quarter-mises.png)

The quarter at size 2 at the end of the squeeze, the pad 5.05 mm in, true scale, coloured by von
Mises stress in MPa, from the same view. The wall folds in under the pad and leans out towards
the y axis, and the floor bends down; the highest value, 1.15 MPa, is on the inner floor fillet
under the pad. Script: `cgx/fig8-quarter-mises.fbd`.
