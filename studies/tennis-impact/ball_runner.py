"""Stage-2 runner: squeeze and drop decks -> ccx -> .dat -> the squeeze-run and drop-run records
of one mesh level."""

import math
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ball import BALL_ELEMENTS, BALL_NODES, POLE, TOP_POLE, surface_element_size
from ball_deck import (
    DROP,
    FIXED_PLATE,
    SQUEEZE,
    DropDeck,
    SqueezeDeck,
    generate_drop_deck,
    generate_squeeze_deck,
)
from benchmark_parameters import BallMeshLevel, BallParameters
from dat import CONTACT_ELEMENTS, TOTAL, read_printed_histories
from runner import ENERGY_DRIFT_TOLERANCE, CcxError, GuardError, run_ccx

PENETRATION_TOLERANCE = 0.25
"""How deep a ball node may go into the plate, as a fraction of the ball's surface element size
h. A sound penalty holds the deepest node to about 6 % of h on coarse and 8 % on medium; a
penalty a hundred times too soft lets it in by more than h."""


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
    wall_time: float
    """How long ccx took in s."""


@dataclass(frozen=True)
class DropResult:
    mesh_level: BallMeshLevel
    increments: int
    wall_time: float
    """How long ccx took in s."""
    drop_speed: float
    """In mm/s."""
    rebound_speed: float
    """The ball's mean z-velocity in mm/s once it has left the plate: its momentum over its
    mass at the last printed time."""
    contact_time: float
    """In s, from the first to the last printed time with a nonzero contact force."""
    hertz_contact_time: float
    peak_force: float
    """The largest total contact force on the fixed plate in N."""
    energy_drift: float
    """The largest |E − E₀| / E₀ over the printed times."""
    penetration: float
    """The deepest a ball node went into the plate in mm."""
    penetration_tolerance: float
    """PENETRATION_TOLERANCE × the ball's surface element size, in mm."""

    @property
    def cor(self) -> float:
        """Rebound speed ÷ drop speed."""
        return self.rebound_speed / self.drop_speed


@dataclass(frozen=True)
class BallLevelResult:
    squeeze: SqueezeResult
    drop: DropResult


def run_ball_level(
    level: BallMeshLevel, params: BallParameters, work_dir: Path, ccx: Path
) -> BallLevelResult:
    """The squeeze run, then the drop run. Raises CcxError or GuardError."""
    return BallLevelResult(
        run_squeeze(level, params, work_dir, ccx), run_drop(level, params, work_dir, ccx)
    )


def run_squeeze(
    level: BallMeshLevel, params: BallParameters, work_dir: Path, ccx: Path
) -> SqueezeResult:
    """Raises CcxError."""
    deck = generate_squeeze_deck(params, level)
    started = time.perf_counter()
    dat = run_ccx(deck, work_dir / level.name / SQUEEZE, ccx)
    return squeeze_result(level, params, deck, dat, wall_time=time.perf_counter() - started)


def run_drop(level: BallMeshLevel, params: BallParameters, work_dir: Path, ccx: Path) -> DropResult:
    """Raises CcxError or GuardError."""
    deck = generate_drop_deck(params, level)
    started = time.perf_counter()
    dat = run_ccx(deck, work_dir / level.name / DROP, ccx)
    return drop_result(level, params, deck, dat, wall_time=time.perf_counter() - started)


def squeeze_result(
    level: BallMeshLevel, params: BallParameters, deck: SqueezeDeck, dat: Path, wall_time: float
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
        wall_time=wall_time,
    )


def drop_result(
    level: BallMeshLevel, params: BallParameters, deck: DropDeck, dat: Path, wall_time: float
) -> DropResult:
    """The drop-run record of a mesh level from its deck and the .dat ccx wrote.

    The energy is the ball's kinetic energy, from every node's velocity and its lumped mass,
    plus its internal energy, ccx's ELSE total, plus the energy in the contact springs,
    ½·K·A·δ² for each slave node δ into the plate. ccx's own ELKE takes a consistent mass and
    misses about 2 % of the energy of the ringing ball, and its contact energy stays zero in
    an explicit step, so neither is used.

    Raises CcxError when the .dat lacks the tables, the ball never touched the plate or had
    not left it at the end, and GuardError when the energy-drift or the penetration guard
    trips.
    """
    histories = read_printed_histories(dat)
    forces = histories.get(("total force", FIXED_PLATE), [])
    internal = histories.get(("total internal energy", BALL_ELEMENTS), [])
    velocities = histories.get(("velocities", BALL_NODES), [])
    gaps = histories.get(("relative contact displacement", CONTACT_ELEMENTS), [])
    if not forces or not (len(forces) == len(internal) == len(velocities) == len(gaps)):
        raise CcxError(f"ccx printed no matching drop-run tables to {dat}")

    ball = deck.ball
    masses = ball.nodal_masses()
    areas = ball.surface_areas()
    initial = 0.5 * params.mass * params.drop_speed**2
    drift, penetration = 0.0, 0.0
    for (_, v), (_, energy), (_, contact) in zip(velocities, internal, gaps, strict=True):
        kinetic = sum(0.5 * masses[n] * (vx**2 + vy**2 + vz**2) for n, (vx, vy, vz) in v.items())
        depths = {n: max(0.0, -values[0]) for n, values in contact.items()}
        springs = sum(0.5 * deck.penalty * areas[n] * d**2 for n, d in depths.items())
        drift = max(drift, abs(kinetic + energy[TOTAL][0] + springs - initial) / initial)
        penetration = max(penetration, *depths.values(), 0.0)
        if not math.isfinite(drift):
            drift = math.inf
            break

    tolerance = PENETRATION_TOLERANCE * surface_element_size(ball)
    if not drift <= ENERGY_DRIFT_TOLERANCE:
        raise GuardError(
            f"energy-drift guard: the ball's total energy in the drop run drifted by {drift:.2%} "
            f"from its initial kinetic energy (tolerance {ENERGY_DRIFT_TOLERANCE:.0%}), so the "
            f"run is unstable; is Δt = {deck.time_increment:.3e} s above the stability limit?"
        )
    if not penetration <= tolerance:
        raise GuardError(
            f"penetration guard: a ball node went {penetration:.2f} mm into the plate in the drop "
            f"run, more than {PENETRATION_TOLERANCE:.0%} of the ball's surface element size "
            f"({tolerance:.2f} mm); is the penalty K = {deck.penalty:.3g} N/mm³ too soft?"
        )

    times = np.array([t for t, _ in forces])
    contact_force = np.array([table[TOTAL][2] for _, table in forces])
    touching = np.nonzero(contact_force > 0)[0]
    if len(touching) == 0:
        raise CcxError(f"the ball never touched the plate in the drop run, {dat}")
    if contact_force[-1] > 0:
        raise CcxError(f"the ball had not left the plate when the drop run ended, {dat}")
    _, last = velocities[-1]
    momentum = sum(masses[n] * values[2] for n, values in last.items())
    return DropResult(
        mesh_level=level,
        increments=deck.increments,
        wall_time=wall_time,
        drop_speed=params.drop_speed,
        rebound_speed=float(momentum / sum(masses[n] for n in last)),
        contact_time=float(times[touching[-1]] - times[touching[0]]),
        hertz_contact_time=deck.hertz_contact_time,
        peak_force=float(contact_force.max()),
        energy_drift=float(drift),
        penetration=penetration,
        penetration_tolerance=tolerance,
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
