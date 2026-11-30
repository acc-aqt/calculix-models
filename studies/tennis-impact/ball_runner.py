"""Stage-2 runner: squeeze deck -> ccx -> .dat -> the squeeze-run record of one mesh level."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ball import POLE, TOP_POLE
from ball_deck import FIXED_PLATE, SQUEEZE, SqueezeDeck, generate_squeeze_deck
from benchmark_parameters import BallMeshLevel, BallParameters
from dat import read_printed_histories
from runner import CcxError, run_ccx


@dataclass(frozen=True)
class SqueezeResult:
    mesh_level: BallMeshLevel
    node_count: int
    """The ball's nodes."""
    element_count: int
    """The ball's C3D8 elements."""
    time_increment: float
    critical_time_increment: float
    element_time_increment: float
    contact_time_increment: float
    safety_factor: float
    increments: int
    forces: tuple[float, ...]
    """The fixed plate's total z-reaction in N at each printed time."""
    deformations: tuple[float, ...]
    """How far the two poles have closed in mm at each printed time."""
    target_force: float
    deformation_at_target: float
    """The deformation in mm where the force first reaches target_force, interpolated linearly
    between the two printed times around it."""


def run_squeeze(
    level: BallMeshLevel, params: BallParameters, work_dir: Path, ccx: Path
) -> SqueezeResult:
    """Raises CcxError."""
    deck = generate_squeeze_deck(params, level)
    dat = run_ccx(deck, work_dir / level.name / SQUEEZE, ccx)
    return squeeze_result(level, params, deck, dat)


def squeeze_result(
    level: BallMeshLevel, params: BallParameters, deck: SqueezeDeck, dat: Path
) -> SqueezeResult:
    """The squeeze-run record of a mesh level from its deck and the .dat ccx wrote.

    The deformation is the closing of the ball's two poles, the change of its diameter along
    the squeeze, rather than the pushing plate's travel, which also counts the penalty
    contact's penetration at both plates.

    Raises CcxError when the .dat lacks the fixed-plate reactions or the pole displacements, or
    when the force never reaches target_force.
    """
    histories = read_printed_histories(dat)
    reactions = histories.get(("forces", FIXED_PLATE), [])
    bottom = histories.get(("displacements", POLE), [])
    top = histories.get(("displacements", TOP_POLE), [])
    if not reactions or not (len(reactions) == len(bottom) == len(top)):
        raise CcxError(f"ccx printed no matching fixed-plate reactions and poles to {dat}")
    forces = tuple(sum(values[2] for values in table.values()) for _, table in reactions)
    deformations = tuple(
        _z(lower) - _z(upper) for (_, lower), (_, upper) in zip(bottom, top, strict=True)
    )
    return SqueezeResult(
        mesh_level=level,
        node_count=deck.node_count,
        element_count=deck.element_count,
        time_increment=deck.time_increment,
        critical_time_increment=deck.critical_time_increment,
        element_time_increment=deck.element_time_increment,
        contact_time_increment=deck.contact_time_increment,
        safety_factor=params.safety_factor,
        increments=deck.increments,
        forces=forces,
        deformations=deformations,
        target_force=params.target_force,
        deformation_at_target=_deformation_at(forces, deformations, params.target_force, dat),
    )


def _z(table: dict[int, tuple[float, ...]]) -> float:
    (values,) = table.values()
    return values[2]


def _deformation_at(forces, deformations, target: float, dat: Path) -> float:
    f, d = np.asarray(forces), np.asarray(deformations)
    above = np.nonzero(f >= target)[0]
    if len(above) == 0:
        raise CcxError(
            f"the squeeze never reached {target:g} N (largest force {f.max():.1f} N) in {dat}; "
            "is the ball too soft for the pushing plate's travel?"
        )
    i = above[0]
    if i == 0:
        return float(d[0])
    return float(d[i - 1] + (target - f[i - 1]) * (d[i] - d[i - 1]) / (f[i] - f[i - 1]))
