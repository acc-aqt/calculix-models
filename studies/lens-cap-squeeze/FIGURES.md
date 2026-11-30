# Lens cap squeeze: figures

Rendered by hand with a local cgx 2.24 from the scripts in `cgx/` (one per figure), reading
`cap.inp`. The study is in progress; the boundary-condition and result images come with #60.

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
