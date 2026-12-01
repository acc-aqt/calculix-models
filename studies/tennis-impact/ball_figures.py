"""The stage-2 figures: the ball between the plates, the squeeze run at the target force and the
drop run at maximum compression, one panel per mesh level, each with its caption.

The result figures pick their frame from the .dat, where the plate's force is printed, and
find the .frd datasets written at the same time: ccx prints and writes at the same increments.
They colour the ball by its von Mises stress, on one fixed scale per figure for all levels.
"""

import math
from dataclasses import dataclass
from pathlib import Path

from ball import POLE, TOP_POLE
from ball_deck import (
    DROP,
    FIXED_PLATE,
    PLATE_HALF_WIDTH,
    PLATE_THICKNESS,
    SQUEEZE,
    DropDeck,
    SqueezeDeck,
    generate_drop_deck,
    generate_squeeze_deck,
)
from ball_renders import BELOW, model_script, squashed_script
from benchmark_parameters import BallMeshLevel, BallParameters
from dat import TOTAL, read_printed_histories
from frd import Dataset, read_frd_datasets
from renders import Figure, Panel
from runner import result_files

FIRST_FIGURE = 7
"""Stage 2's figures are numbered on from stage 1's six."""
SQUEEZE_STRESS_TOP = 0.16
"""The top of the squeeze figure's von Mises scale in MPa, just above the coarse ball's peak,
the highest of the three levels (0.151 MPa); the fine ball's is 0.105 MPa."""
DROP_STRESS_TOP = 0.26
"""The top of the drop figure's von Mises scale in MPa, just above the coarse ball's peak, the
highest of the three levels (0.257 MPa); the fine ball's is 0.161 MPa."""


@dataclass(frozen=True)
class _Frame:
    """The .frd datasets a figure shows, the stresses' cgx `ds` number and the plate's force
    then."""

    number: int
    displacement: Dataset
    stress: Dataset
    force: float

    def closing(self, deck: SqueezeDeck | DropDeck) -> float:
        """How far the two poles have closed in mm."""
        return self.vertical(deck, POLE) - self.vertical(deck, TOP_POLE)

    def vertical(self, deck: SqueezeDeck | DropDeck, node_set: str) -> float:
        nodes = deck.model.ball.node_sets.get(node_set) or deck.plate_nodes[node_set]
        return self.displacement.values[nodes[0]][2]

    def peak_stress(self, deck: SqueezeDeck | DropDeck) -> tuple[float, int]:
        """The largest von Mises stress in MPa at the ball's surface and its node."""
        return max(
            (_von_mises(s), n) for n, s in self.stress.values.items() if n in deck.model.ball.nodes
        )


def required_files(levels: list[BallMeshLevel], work_dir: Path) -> list[Path]:
    """The solver output the figures read: the squeeze run's .inp, .frd and .dat and the drop
    run's .frd and .dat of every level."""
    files = []
    for level in levels:
        squeeze_frd, squeeze_dat = result_files(level, work_dir, SQUEEZE)
        files += [squeeze_frd.with_suffix(".inp"), squeeze_frd, squeeze_dat]
        files += result_files(level, work_dir, DROP)
    return files


def figures(levels: list[BallMeshLevel], params: BallParameters, work_dir: Path) -> list[Figure]:
    model, squeeze, drop = [], [], []
    for level in levels:
        squeeze_deck = generate_squeeze_deck(params, level)
        drop_deck = generate_drop_deck(params, level)
        squeeze_frd, squeeze_dat = result_files(level, work_dir, SQUEEZE)
        drop_frd, drop_dat = result_files(level, work_dir, DROP)
        inp = squeeze_frd.with_suffix(".inp")

        target = _target_frame(squeeze_frd, squeeze_dat, params.target_force)
        peak = _peak_frame(drop_frd, drop_dat)
        model.append(
            Panel(
                level.label,
                f"fig{FIRST_FIGURE}-ball-{level.name}.png",
                model_script(inp.name, squeeze_deck.model.ball),
                inp,
                model_caption(level, squeeze_deck, params),
            )
        )
        squeeze.append(
            Panel(
                level.label,
                f"fig{FIRST_FIGURE + 1}-squeeze-{level.name}.png",
                squashed_script(
                    squeeze_frd.name, target.number, squeeze_deck.plate_elements, SQUEEZE_STRESS_TOP
                ),
                squeeze_frd,
                squeeze_caption(level, squeeze_deck, params, target),
            )
        )
        drop.append(
            Panel(
                level.label,
                f"fig{FIRST_FIGURE + 2}-drop-{level.name}.png",
                squashed_script(
                    drop_frd.name, peak.number, drop_deck.plate_elements, DROP_STRESS_TOP
                ),
                drop_frd,
                drop_caption(level, drop_deck, peak),
            )
        )
    return [
        Figure(FIRST_FIGURE, "Ball between the plates", model),
        Figure(FIRST_FIGURE + 1, f"Squeeze run at {params.target_force:g} N", squeeze),
        Figure(FIRST_FIGURE + 2, "Drop run at maximum compression", drop),
    ]


def model_caption(level: BallMeshLevel, deck: SqueezeDeck, params: BallParameters) -> str:
    n = level.cube_elements
    width = 2 * PLATE_HALF_WIDTH * params.radius
    return (
        f"The {level.label} ball between the two plates of the squeeze run, cut in half through "
        f"its pole and seen from −y, z up: a spherified cube of {deck.element_count} C3D8 "
        f"elements and {deck.node_count} nodes, an inner cube of {n}×{n}×{n} elements wrapped "
        f"by six curved blocks of {level.layers} layers, every outer node on the sphere of "
        f"d = {params.diameter:g} mm. Black: the ball's surface nodes in this half, the slave "
        "nodes of its node-to-surface contact with each plate. Blue: the fixed plate's contact "
        "face, a master surface; the pushing plate's is its underside. Red: the pole, the "
        "lowest node, where the ball touches the fixed plate, and the two elements of this "
        f"half that meet there. The plates are {width:g} mm square and {PLATE_THICKNESS:g} mm "
        "thick."
    )


def squeeze_caption(
    level: BallMeshLevel, deck: SqueezeDeck, params: BallParameters, frame: _Frame
) -> str:
    target = params.target_force
    return (
        f"The {level.label} ball in the squeeze run at t = {frame.stress.time * 1e3:.3f} ms, "
        f"the first printed time at which the fixed plate's reaction reaches {target:g} N: "
        f"F = {frame.force:.1f} N. The poles have closed by d = {frame.closing(deck):.2f} mm; "
        f"REPORT-stage2.md interpolates the deformation at exactly {target:g} N between this "
        f"and the printed time before. {_stress_sentence(deck, frame, SQUEEZE_STRESS_TOP, gap=0.0)}"
    )


def drop_caption(level: BallMeshLevel, deck: DropDeck, frame: _Frame) -> str:
    pole = -frame.vertical(deck, POLE)
    return (
        f"The {level.label} ball in the drop run at t = {frame.stress.time * 1e3:.3f} ms, the "
        f"printed time of the largest contact force, F = {frame.force:.0f} N: maximum "
        "compression. The peak contact force in REPORT-stage2.md can be a little higher: it "
        "reads the force at every increment, from a separate force-only run, while this run "
        "prints only every few increments. "
        f"The poles have closed by {frame.closing(deck):.2f} mm. The pole has "
        f"moved down by {pole:.2f} mm from {deck.gap:g} mm above the fixed plate, so it is "
        f"{_against_plate(pole - deck.gap)}. "
        f"{_stress_sentence(deck, frame, DROP_STRESS_TOP, deck.gap)}"
    )


def _target_frame(frd: Path, dat: Path, target: float) -> _Frame:
    forces = [
        (time, sum(values[2] for values in table.values()))
        for time, table in read_printed_histories(dat)[("forces", FIXED_PLATE)]
    ]
    time, force = next((t, f) for t, f in forces if f >= target)
    return _frame_at(frd, time, force)


def _peak_frame(frd: Path, dat: Path) -> _Frame:
    forces = read_printed_histories(dat)[("total force", FIXED_PLATE)]
    time, force = max(((t, table[TOTAL][2]) for t, table in forces), key=lambda tf: tf[1])
    return _frame_at(frd, time, force)


def _frame_at(frd: Path, time: float, force: float) -> _Frame:
    datasets = read_frd_datasets(frd)

    def nearest(name: str) -> int:
        return min(
            (n for n, dataset in enumerate(datasets, start=1) if dataset.name == name),
            key=lambda n: abs(datasets[n - 1].time - time),
        )

    displacement, stress = nearest("DISP"), nearest("STRESS")
    return _Frame(stress, datasets[displacement - 1], datasets[stress - 1], force)


def _stress_sentence(deck: SqueezeDeck | DropDeck, frame: _Frame, top: float, gap: float) -> str:
    """How the figure is coloured and where the surface's von Mises stress peaks, measured
    against the lower contact patch: the ball's nodes below the fixed plate's surface, `gap`
    mm under the pole's starting point."""
    (pole,) = deck.model.ball.node_sets[POLE]
    plate_surface = deck.model.ball.nodes[pole][2] - gap
    peak, node = frame.peak_stress(deck)
    x, y, z = deck.model.ball.nodes[node]
    patch = max(
        math.hypot(*deck.model.ball.nodes[n][:2])
        for n, u in frame.displacement.values.items()
        if n in deck.model.ball.nodes and deck.model.ball.nodes[n][2] + u[2] < plate_surface
    )
    off_axis = math.hypot(x, y)
    where = (
        ("at the pole" if z < 0 else "at the top pole")
        if off_axis < 1e-6
        else f"on the ball's {'lower' if z < 0 else 'upper'} half {off_axis:.1f} mm from its "
        "vertical axis"
    )
    return (
        f"The colour is the von Mises stress σ_vM in MPa on a fixed scale from 0 to {top:g} MPa "
        "for all three levels, drawn on the ball at true scale and seen from −y, "
        f"{BELOW}° from below, with the plates hidden so the contact patch shows. The surface's "
        f"von Mises stress peaks at {peak:.3f} MPa, {where}; the nodes in contact with the "
        f"fixed plate reach {patch:.1f} mm out. These are ccx's nodal stresses, extrapolated "
        "from each element's integration points and averaged over the elements at a node. "
        "Only a few elements span the contact patch, so the peak depends on the mesh level, "
        "and on a coarse ball the colour bands follow the element edges."
    )


def _von_mises(s: tuple[float, ...]) -> float:
    xx, yy, zz, xy, yz, zx = s
    return math.sqrt(
        0.5 * ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) + 3 * (xy**2 + yz**2 + zx**2)
    )


def _against_plate(depth: float) -> str:
    """Where a node `depth` mm below the plate's surface is. The pole need not be the deepest
    node: on the fine ball it sits just above the plate in the middle of the contact patch."""
    if depth > 0:
        return f"{depth:.2f} mm into the plate, the penalty contact's penetration"
    return (
        f"{-depth:.2f} mm above the plate's surface, in the middle of the contact patch, while "
        "the nodes around it press into the plate"
    )
