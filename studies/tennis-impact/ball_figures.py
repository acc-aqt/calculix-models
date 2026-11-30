"""The stage-2 figures: the ball between the plates, the squeeze run at the target force and the
drop run at maximum compression, one panel per mesh level, each with its caption.

The result figures pick their frame from the .dat, where the plate's force is printed, and
find the .frd dataset written at the same time: ccx prints and writes at the same increments.
"""

from dataclasses import dataclass
from pathlib import Path

from ball import POLE, TOP_POLE
from ball_deck import (
    DROP,
    FIXED_PLATE,
    PLATE_HALF_WIDTH,
    PLATE_THICKNESS,
    PUSHING_PLATE,
    SQUEEZE,
    DropDeck,
    SqueezeDeck,
    generate_drop_deck,
    generate_squeeze_deck,
)
from ball_renders import model_script, squashed_script
from benchmark_parameters import BallMeshLevel, BallParameters
from dat import TOTAL, read_printed_histories
from frd import Dataset, read_frd_datasets
from renders import Figure, Panel
from runner import result_files

FIRST_FIGURE = 7
"""Stage 2's figures are numbered on from stage 1's six."""


@dataclass(frozen=True)
class _Frame:
    """The .frd dataset a figure shows, its cgx `ds` number and the plate's force then."""

    number: int
    dataset: Dataset
    force: float

    def closing(self, deck: SqueezeDeck | DropDeck) -> float:
        """How far the two poles have closed in mm."""
        return self.vertical(deck, POLE) - self.vertical(deck, TOP_POLE)

    def vertical(self, deck: SqueezeDeck | DropDeck, node_set: str) -> float:
        nodes = deck.ball.node_sets.get(node_set) or deck.plate_nodes[node_set]
        return self.dataset.values[nodes[0]][2]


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
                model_script(inp.name, squeeze_deck.ball),
                inp,
                model_caption(level, squeeze_deck, params),
            )
        )
        squeeze.append(
            Panel(
                level.label,
                f"fig{FIRST_FIGURE + 1}-squeeze-{level.name}.png",
                squashed_script(squeeze_frd.name, target.number),
                squeeze_frd,
                squeeze_caption(level, squeeze_deck, params, target),
            )
        )
        drop.append(
            Panel(
                level.label,
                f"fig{FIRST_FIGURE + 2}-drop-{level.name}.png",
                squashed_script(drop_frd.name, peak.number),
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
        f"The {level.label} ball in the squeeze run at t = {frame.dataset.time * 1e3:.3f} ms, "
        f"the first printed time at which the fixed plate's reaction reaches {target:g} N: "
        f"F = {frame.force:.1f} N. The poles have closed by d = {frame.closing(deck):.2f} mm; "
        f"REPORT-stage2.md interpolates the deformation at exactly {target:g} N between this "
        "and the printed time before. Drawn at true scale, seen from −y; the colour is the "
        f"vertical displacement u_z, 0 on the fixed plate and "
        f"{_signed(frame.vertical(deck, PUSHING_PLATE))} mm on the pushing plate, which has "
        "moved down by the deformation plus the penalty contact's penetration at both plates. "
        "Squeezed from both sides, the ball as a whole moves down by about half as much, so "
        "its colour changes little except near the flattened poles."
    )


def drop_caption(level: BallMeshLevel, deck: DropDeck, frame: _Frame) -> str:
    pole = -frame.vertical(deck, POLE)
    return (
        f"The {level.label} ball in the drop run at t = {frame.dataset.time * 1e3:.3f} ms, the "
        f"printed time of the largest contact force, F = {frame.force:.0f} N: maximum "
        f"compression. The poles have closed by {frame.closing(deck):.2f} mm. The pole has "
        f"moved down by {pole:.2f} mm from {deck.gap:g} mm above the fixed plate, so it is "
        f"{_against_plate(pole - deck.gap)}. Drawn at true scale, seen from −y; the colour is "
        "the vertical displacement u_z since the start, which also counts the ball's flight: "
        f"{_signed(frame.vertical(deck, TOP_POLE))} mm at the top pole."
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
    number = min(
        (n for n, dataset in enumerate(datasets, start=1) if dataset.name == "DISP"),
        key=lambda n: abs(datasets[n - 1].time - time),
    )
    return _Frame(number, datasets[number - 1], force)


def _against_plate(depth: float) -> str:
    """Where a node `depth` mm below the plate's surface is. The pole need not be the deepest
    node: on the fine ball it sits just above the plate in the middle of the contact patch."""
    if depth > 0:
        return f"{depth:.2f} mm into the plate, the penalty contact's penetration"
    return (
        f"{-depth:.2f} mm above the plate's surface, in the middle of the contact patch, while "
        "the nodes around it press into the plate"
    )


def _signed(value: float) -> str:
    return f"{value:.2f}".replace("-", "−")
