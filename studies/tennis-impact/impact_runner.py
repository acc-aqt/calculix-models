"""Stage-3 runner: a bed impact deck -> ccx -> .dat -> the bed impact run's result."""

import math
import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ball import BALL_ELEMENTS, BALL_NODES, POLE, TOP_POLE, surface_element_size
from ball_runner import PENETRATION_TOLERANCE, increments_run
from benchmark_parameters import GRID, BallMeshLevel, MeshLevel
from dat import CONTACT_ELEMENTS, TOTAL, NodalValues, read_printed_histories
from deck import STRING_NODES
from impact_deck import IMPACT_RUN, ImpactDeck, generate_impact_deck, plan_grid
from runner import ENERGY_DRIFT_TOLERANCE, CcxError, GuardError, SpringEnergy, run_ccx

GRID_FOLDER = "grid"
"""The folder under the work folder that holds the grid's job folders."""
FORCE_JOB_MARGIN = 2
"""How many printed intervals past the run's last printed contact the force job goes on: the
contact cannot end later than the next printed time."""


@dataclass(frozen=True)
class ImpactResult:
    bed_level: MeshLevel
    ball_level: BallMeshLevel
    crossing: int
    """The bed node the ball hit."""
    crossing_position: tuple[float, float]
    """Its x and y in mm."""
    modulus_scale: float
    """The ball's E scale."""
    time_increment: float
    critical_time_increment: float
    bed_time_increment: float
    ball_time_increment: float
    contact_time_increment: float
    increments: int
    """How many increments ccx ran in the run."""
    wall_time: float
    """How long ccx took in s, the run and its force job together."""
    speed: float
    """The incoming speed in mm/s."""
    rebound_speed: float
    """The ball's mean z-velocity in mm/s at the end of the run, long after it left the bed."""
    initial_kinetic_energy: float
    """KE_in, ½·m·v² of the incoming ball in N·mm."""
    ball_restitution: float
    """e_ball of the loss correction."""
    peak_ball_strain_energy: float
    """U_ball,peak, the largest ELSE of the ball's elements in N·mm over the printed times."""
    contact_time: float
    """In s, from the first to the last increment with a string node in the ball."""
    peak_force: float
    """The largest total contact force in N over the printed times: K·A·δ summed over the
    string nodes in the ball, A the area of the deformed ball face each lies on."""
    peak_bed_deflection: float
    """The impact crossing's largest displacement in mm into the bed (−z)."""
    peak_ball_compression: float
    """How far the ball's two poles closed in mm at most."""
    lift_off_time: float
    """The first printed time in s with no string node in the ball after contact."""
    rebound_energy: float
    """½·m·v_z² of the ball at lift-off in N·mm, v_z its mean z-velocity."""
    ball_energy: float
    """The rest of the ball's kinetic energy and its ELSE at lift-off in N·mm: its ringing."""
    string_energy: float
    """The strings' kinetic energy and the springs' energy since rest at lift-off in N·mm."""
    energy_drift: float
    """The largest |E − KE_in| / KE_in over the printed times."""
    penetration: float
    """The deepest a string node went into the ball in mm."""
    penetration_tolerance: float
    """PENETRATION_TOLERANCE × the ball's surface element size, in mm."""

    @property
    def cor(self) -> float:
        """The lossless apparent COR: rebound speed ÷ incoming speed, as simulated."""
        return self.rebound_speed / self.speed

    @property
    def loss_corrected_cor(self) -> float:
        """The loss-corrected apparent COR, an estimate made after the run:
        e_est² = e² − (1 − e_ball²)·U_ball,peak / KE_in. It assumes a real ball loses the same
        share 1 − e_ball² of its peak strain energy in any impact as in the ITF drop."""
        loss = (1 - self.ball_restitution**2) * self.peak_ball_strain_energy
        return math.sqrt(max(0.0, self.cor**2 - loss / self.initial_kinetic_energy))


def run_impact(
    bed_level: MeshLevel,
    ball_level: BallMeshLevel,
    work_dir: Path,
    ccx: Path,
    crossing: int | None = None,
    modulus_scale: float = 1.0,
) -> ImpactResult:
    """One bed impact run in its job folder, impact_job_dir. Raises CcxError or GuardError."""
    deck = generate_impact_deck(bed_level, ball_level, crossing, modulus_scale)
    return run_impact_deck(deck, impact_job_dir(work_dir, bed_level, crossing), ccx)


def impact_job_dir(work_dir: Path, bed_level: MeshLevel, crossing: int | None = None) -> Path:
    """work_dir/<bed level>/impact for the centre crossing, the default, and
    work_dir/<bed level>/impact-<crossing> for any other."""
    folder = IMPACT_RUN if crossing is None else f"{IMPACT_RUN}-{crossing}"
    return work_dir / bed_level.name / folder


def run_impact_deck(
    deck: ImpactDeck, job_dir: Path, ccx: Path, threads: int | None = None
) -> ImpactResult:
    """Solve the run, check its guards, then solve its force job, cut short after the contact,
    for the contact time. `threads` sets ccx's OMP_NUM_THREADS. Raises CcxError or
    GuardError."""
    started = time.perf_counter()
    dat = run_ccx(deck, job_dir, ccx, threads)
    frames = _Frames.of(deck, dat)
    frames.check_guards()
    force_dat = run_ccx(deck.force_job(frames.contact_ended_by()), job_dir, ccx, threads)
    wall_time = time.perf_counter() - started
    return frames.result(dat, force_dat, wall_time)


def contact_force_history(deck: ImpactDeck, dat: Path) -> list[tuple[float, float]]:
    """(time in s, total contact force in N) at every printed time of the run `deck` that left
    `dat`: K·A·δ summed over the string nodes in the ball. Raises CcxError."""
    frames = _Frames.of(deck, dat)
    return list(zip(frames.times, frames.contact_forces, strict=True))


@dataclass(frozen=True)
class GridResult:
    results: tuple[ImpactResult, ...]
    """One bed impact run per grid point, from the centre outwards."""
    spacing: int
    patch_radius: float
    jobs: int
    """How many ccx jobs ran at once, one thread each."""
    wall_time: float
    """The whole grid's wall time in s."""


def grid_jobs() -> int:
    """How many grid points run at once: every core but two, at least one."""
    return max(1, (os.cpu_count() or 1) - 2)


def run_grid(
    bed_level: MeshLevel,
    ball_level: BallMeshLevel,
    work_dir: Path,
    ccx: Path,
    spacing: int = GRID.spacing,
    patch_radius: float = GRID.patch_radius,
    on_result: Callable[[ImpactResult], None] | None = None,
) -> GridResult:
    """A bed impact run at every crossing plan_grid picks, each in
    work_dir/grid/<bed level>/impact-<crossing> as its own single-threaded ccx job, apart from
    the centre and edge impacts' folders, grid_jobs() at
    once. `on_result` hears of each run as it finishes. The first CcxError or GuardError stops
    the grid: no more runs start, those running finish, and the error is raised."""
    crossings = plan_grid(bed_level, spacing, patch_radius)
    jobs = min(grid_jobs(), len(crossings))
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {
            pool.submit(_run_grid_point, bed_level, ball_level, crossing, work_dir, ccx): crossing
            for crossing in crossings
        }
        results = {}
        try:
            for future in as_completed(futures):
                result = future.result()
                results[futures[future]] = result
                if on_result:
                    on_result(result)
        except CcxError:
            pool.shutdown(wait=True, cancel_futures=True)
            raise
    return GridResult(
        results=tuple(results[c] for c in crossings),
        spacing=spacing,
        patch_radius=patch_radius,
        jobs=jobs,
        wall_time=time.perf_counter() - started,
    )


def _run_grid_point(
    bed_level: MeshLevel, ball_level: BallMeshLevel, crossing: int, work_dir: Path, ccx: Path
) -> ImpactResult:
    deck = generate_impact_deck(bed_level, ball_level, crossing)
    job_dir = impact_job_dir(work_dir / GRID_FOLDER, bed_level, crossing)
    return run_impact_deck(deck, job_dir, ccx, threads=1)


class _Frames:
    """What the run printed, frame by frame, with the energy balance and the contact."""

    def __init__(self, deck: ImpactDeck, dat: Path, histories: dict):
        self.deck, self.dat = deck, dat
        self.ball_u = histories[("displacements", BALL_NODES)]
        self.ball_v = histories[("velocities", BALL_NODES)]
        self.string_u = histories[("displacements", STRING_NODES)]
        self.string_v = histories[("velocities", STRING_NODES)]
        self.ball_else = histories[("total internal energy", BALL_ELEMENTS)]
        self.spring_energy = SpringEnergy(deck.bed, deck.bed_params)
        contact = dict(histories.get(("relative contact displacement", CONTACT_ELEMENTS), []))
        self.times = [t for t, _ in self.ball_u]
        self.depths = [_depths(contact.get(t, {})) for t in self.times]
        self.ball_masses = deck.ball.nodal_masses()
        self.ball_mass = sum(self.ball_masses.values())
        self._faces = _BallFaces(deck)
        self.contact_forces = []
        self.contact_energies = []
        for k, depths in enumerate(self.depths):
            force, energy = self._faces.springs(self.ball_u[k][1], self.string_u[k][1], depths)
            self.contact_forces.append(force)
            self.contact_energies.append(energy)

    @classmethod
    def of(cls, deck: ImpactDeck, dat: Path) -> "_Frames":
        """Raises CcxError when the .dat lacks a table the guards need."""
        histories = read_printed_histories(dat)
        needed = [
            ("displacements", BALL_NODES),
            ("velocities", BALL_NODES),
            ("displacements", STRING_NODES),
            ("velocities", STRING_NODES),
            ("total internal energy", BALL_ELEMENTS),
        ]
        lengths = {len(histories.get(key, [])) for key in needed}
        if lengths == {0} or len(lengths) != 1:
            raise CcxError(f"ccx printed no matching bed impact tables to {dat}")
        return cls(deck, dat, histories)

    def check_guards(self) -> None:
        drift = self.energy_drift()
        if not drift <= ENERGY_DRIFT_TOLERANCE:
            raise GuardError(
                f"energy-drift guard: the total energy of the bed impact run drifted by "
                f"{drift:.2%} from the ball's incoming kinetic energy (tolerance "
                f"{ENERGY_DRIFT_TOLERANCE:.0%}), so the run is unstable; is "
                f"Δt = {self.deck.time_increment:.3e} s above the stability limit?"
            )
        penetration, tolerance = self.penetration(), self.penetration_tolerance()
        if not penetration <= tolerance:
            raise GuardError(
                f"penetration guard: a string node went {penetration:.2f} mm into the ball, more "
                f"than {PENETRATION_TOLERANCE:.0%} of the ball's surface element size "
                f"({tolerance:.2f} mm); is the penalty K = {self.deck.penalty:.3g} N/mm³ too soft?"
            )

    def energy(self, k: int) -> tuple[float, float, float, float]:
        """The ball's kinetic energy, its ELSE, the strings' kinetic energy plus the springs'
        energy since rest, and the contact springs' energy at frame k, in N·mm. The ball starts
        unstrained, so its ELSE counts from zero."""
        ball_kinetic = _kinetic(self.ball_masses, self.ball_v[k][1])
        string_kinetic = _kinetic(self.deck.bed.nodal_masses, self.string_v[k][1])
        return (
            ball_kinetic,
            self.ball_else[k][1][TOTAL][0],
            string_kinetic + self.spring_energy(self.string_u[k][1]),
            self.contact_energies[k],
        )

    def energy_drift(self) -> float:
        """The largest |E − KE_in| / KE_in over the printed times; inf when ccx printed a
        non-finite value. ccx's ELKE and its contact energy are not used, as in stage 2."""
        initial = self.deck.initial_kinetic_energy
        largest = 0.0
        for k in range(len(self.times)):
            drift = abs(sum(self.energy(k)) - initial) / initial
            if not math.isfinite(drift):
                return math.inf
            largest = max(largest, drift)
        return largest

    def penetration(self) -> float:
        return max((max(d.values(), default=0.0) for d in self.depths), default=0.0)

    def penetration_tolerance(self) -> float:
        return PENETRATION_TOLERANCE * surface_element_size(self.deck.ball)

    def touching(self) -> list[int]:
        return [k for k, depths in enumerate(self.depths) if depths]

    def contact_ended_by(self) -> float:
        """A time in s by which the contact has ended: a little past the last printed time
        with a string node in the ball. Raises CcxError when the ball never touched the bed or
        had not left it at the end of the run."""
        touching = self.touching()
        if not touching:
            raise CcxError(f"the ball never touched the bed in the bed impact run, {self.dat}")
        if touching[-1] == len(self.times) - 1:
            raise CcxError(f"the ball had not left the bed when the run ended, {self.dat}")
        cut = self.times[touching[-1]] + FORCE_JOB_MARGIN * self.deck.output_interval
        return min(cut, self.deck.step_time)

    def result(self, dat: Path, force_dat: Path, wall_time: float) -> ImpactResult:
        deck = self.deck
        lift_off = self.touching()[-1] + 1
        ball_kinetic, ball_else, strings, _ = self.energy(lift_off)
        rebound_at_lift_off = self._rebound_speed(lift_off)
        rebound_energy = 0.5 * self.ball_mass * rebound_at_lift_off**2
        (pole,) = deck.ball.node_sets[POLE]
        (top,) = deck.ball.node_sets[TOP_POLE]
        x, y, _ = deck.bed.nodes[deck.crossing]
        return ImpactResult(
            bed_level=deck.bed_level,
            ball_level=deck.ball_level,
            crossing=deck.crossing,
            crossing_position=(x, y),
            modulus_scale=deck.modulus_scale,
            time_increment=deck.time_increment,
            critical_time_increment=deck.critical_time_increment,
            bed_time_increment=deck.bed_time_increment,
            ball_time_increment=deck.ball_time_increment,
            contact_time_increment=deck.contact_time_increment,
            increments=increments_run(dat),
            wall_time=wall_time,
            speed=deck.params.speed,
            rebound_speed=self._rebound_speed(len(self.times) - 1),
            initial_kinetic_energy=deck.initial_kinetic_energy,
            ball_restitution=deck.params.ball_restitution,
            peak_ball_strain_energy=max(table[TOTAL][0] for _, table in self.ball_else),
            contact_time=_contact_time(force_dat),
            peak_force=max(self.contact_forces),
            peak_bed_deflection=max(-table[deck.crossing][2] for _, table in self.string_u),
            peak_ball_compression=max(table[pole][2] - table[top][2] for _, table in self.ball_u),
            lift_off_time=self.times[lift_off],
            rebound_energy=rebound_energy,
            ball_energy=ball_kinetic - rebound_energy + ball_else,
            string_energy=strings,
            energy_drift=self.energy_drift(),
            penetration=self.penetration(),
            penetration_tolerance=self.penetration_tolerance(),
        )

    def _rebound_speed(self, k: int) -> float:
        """The ball's mean z-velocity in mm/s at frame k: its momentum over its mass."""
        momentum = sum(self.ball_masses[n] * v[2] for n, v in self.ball_v[k][1].items())
        return momentum / self.ball_mass


class _BallFaces:
    """The ball's surface faces, to find the deformed face each string node in contact lies on:
    ccx gives a node-based slave's spring the area of that master face (the probe, #73)."""

    def __init__(self, deck: ImpactDeck):
        ball = deck.ball
        self.nodes = list(ball.nodes)
        index = {n: i for i, n in enumerate(self.nodes)}
        self.positions = np.array([ball.nodes[n] for n in self.nodes])
        self.faces = np.array([[index[n] for n in face] for face in ball.surface_faces()])
        self.bed_nodes = deck.bed.nodes
        self.penalty = deck.penalty

    def springs(
        self, ball_u: NodalValues, string_u: NodalValues, depths: dict[int, float]
    ) -> tuple[float, float]:
        """The total contact force K·A·δ in N and energy ½·K·A·δ² in N·mm of the string nodes
        `depths` into the ball, A the area of the deformed ball face whose centroid is nearest
        each node."""
        if not depths:
            return 0.0, 0.0
        current = self.positions + np.array([ball_u[n] for n in self.nodes])
        corners = current[self.faces]
        centroids = corners.mean(axis=1)
        force = energy = 0.0
        for n, depth in depths.items():
            point = np.add(self.bed_nodes[n], string_u[n])
            a, b, c, d = corners[int(np.argmin(np.linalg.norm(centroids - point, axis=1)))]
            area = float(np.linalg.norm(np.cross(c - a, d - b)) / 2)
            force += self.penalty * area * depth
            energy += 0.5 * self.penalty * area * depth**2
        return force, energy


def _contact_time(force_dat: Path) -> float:
    """From the first to the last increment of the force job with a string node in the ball,
    in s. Raises CcxError when the force job printed no contact or ended in contact."""
    history = read_printed_histories(force_dat).get(
        ("relative contact displacement", CONTACT_ELEMENTS), []
    )
    touching = [t for t, table in history if _depths(table)]
    if not touching:
        raise CcxError(f"ccx printed no contact to {force_dat}")
    if _depths(history[-1][1]):
        raise CcxError(f"the ball had not left the bed when the force job ended, {force_dat}")
    return touching[-1] - touching[0]


def _depths(contact: NodalValues) -> dict[int, float]:
    """How far each string node in contact is into the ball in mm; ccx prints its normal
    relative displacement negative when it overcloses."""
    return {n: -values[0] for n, values in contact.items() if values[0] < 0}


def _kinetic(masses: dict[int, float], velocities: NodalValues) -> float:
    return sum(0.5 * masses[n] * (vx**2 + vy**2 + vz**2) for n, (vx, vy, vz) in velocities.items())
