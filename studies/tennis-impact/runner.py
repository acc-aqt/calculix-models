"""Study runner: deck -> ccx -> .dat -> result records of the rest run, the quasi-static
run and the free-vibration run for one mesh level."""

import math
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from benchmark_parameters import FINE_REFERENCE, BenchmarkParameters, MeshLevel
from dat import History, read_printed_histories
from deck import (
    CENTRE_NODE,
    CLAMPED_ENDS,
    FREE_VIBRATION,
    QUASI_STATIC,
    REST,
    STRING_NODES,
    Deck,
    generate_deck,
)
from reference import point_load_deflection

TENSION_GUARD_TOLERANCE = 5e-3
"""Relative tolerance of the tension guard on the rest run. At rest every clamped-end tension
must stay at T₀; a spring curve that misses (T₀, 0), a missing support or an unstable time
increment moves it by far more than 0.5 %."""
ENERGY_DRIFT_TOLERANCE = 1e-2
"""Relative tolerance of the energy-drift guard on the free-vibration run. With nothing to add
or remove energy, kinetic plus spring energy must stay at its initial value; a stable run drifts
by about 10⁻⁵, while a time increment above the stability limit makes it grow without bound."""


class CcxError(RuntimeError):
    """ccx did not finish the job, so there are no results to trust."""


class GuardError(CcxError):
    """ccx finished, but a sanity guard found the model quietly wrong."""


@dataclass(frozen=True)
class RestRunResult:
    mesh_level: MeshLevel
    pre_tension: float
    node_count: int
    element_count: int
    """SPRINGA and MASS elements."""
    time_increment: float
    critical_time_increment: float
    clamped_end_tensions: dict[int, tuple[float, ...]]
    """|RF| in N at each clamped end, at each printed time of the rest run."""

    @property
    def tension_deviation(self) -> float:
        """The largest |T − T₀| / T₀ over every clamped end and printed time."""
        return max(
            abs(t - self.pre_tension) / self.pre_tension
            for history in self.clamped_end_tensions.values()
            for t in history
        )


@dataclass(frozen=True)
class FreeVibrationResult:
    mesh_level: MeshLevel
    reference_frequency: float
    """The tension-net reference's fundamental at the same discretisation, in Hz."""
    measured_frequency: float
    """From the zero crossings of the centre-node displacement, in Hz."""
    energy_drift: float
    """The largest |E − E₀| / E₀ over the printed times, E kinetic plus spring energy."""

    @property
    def frequency_error(self) -> float:
        """(measured − reference) / reference in %."""
        return (self.measured_frequency - self.reference_frequency) / self.reference_frequency * 100


@dataclass(frozen=True)
class QuasiStaticResult:
    mesh_level: MeshLevel
    centre_load: float
    """F in N."""
    reference_stiffness: float
    """F / w_centre of the tension-net reference at the same discretisation, in N/mm."""
    mean_deflection: float
    """The mean centre-node z-displacement over the printed times of the hold window, in mm."""
    hold_samples: int
    """How many printed times the mean is over."""

    @property
    def measured_stiffness(self) -> float:
        """F ÷ the mean centre deflection, in N/mm."""
        return self.centre_load / self.mean_deflection

    @property
    def stiffness_error(self) -> float:
        """(measured − reference) / reference in %."""
        return (self.measured_stiffness - self.reference_stiffness) / self.reference_stiffness * 100


@dataclass(frozen=True)
class LevelResult:
    rest: RestRunResult
    quasi_static: QuasiStaticResult
    free_vibration: FreeVibrationResult


def find_ccx() -> Path | None:
    """The ccx executable: $CCX if set, else ccx on PATH, else the running Python env's ccx.

    None when the chosen candidate doesn't exist.
    """
    if override := os.environ.get("CCX"):
        candidate = Path(override)
    elif on_path := shutil.which("ccx"):
        candidate = Path(on_path)
    else:
        candidate = Path(sys.prefix) / "bin" / "ccx"
    return candidate if candidate.is_file() else None


def ccx_version(ccx: Path) -> str:
    """The version line printed by `ccx -v`, e.g. "Version 2.24". ccx exits 201 here, so the
    exit code is ignored."""
    completed = _run([str(ccx), "-v"], cwd=None)
    match = re.search(r"Version \S+", completed.stdout)
    if match is None:
        raise CcxError(f"could not read the ccx version from `{ccx} -v`:\n{completed.stdout}")
    return match.group(0)


def run_ccx(deck: Deck, job_dir: Path, ccx: Path, threads: int | None = None) -> Path:
    """Write the deck into job_dir as job `deck.run`, solve it and return the .dat path.
    `threads` sets OMP_NUM_THREADS for the job; None leaves ccx its own choice. Raises
    CcxError."""
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / f"{deck.run}.inp").write_text(deck.text)
    env = None if threads is None else {**os.environ, "OMP_NUM_THREADS": str(threads)}
    completed = _run([str(ccx), "-i", deck.run], cwd=job_dir, env=env)
    output = completed.stdout + completed.stderr
    dat = job_dir / f"{deck.run}.dat"
    if completed.returncode != 0 or "Job finished" not in output or not dat.is_file():
        errors = [line for line in output.splitlines() if "ERROR" in line]
        detail = "\n".join(errors) or "\n".join(output.splitlines()[-20:])
        raise CcxError(f"ccx failed in {job_dir} (exit code {completed.returncode}):\n{detail}")
    return dat


def _run(
    command: list[str], cwd: Path | None, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True, check=False
        )
    except OSError as error:
        raise CcxError(f"could not run {command[0]}: {error}") from error


def run_level(
    level: MeshLevel, params: BenchmarkParameters, work_dir: Path, ccx: Path
) -> LevelResult:
    """The rest run, the quasi-static run, then the free-vibration run. Raises CcxError or
    GuardError."""
    return LevelResult(
        run_rest(level, params, work_dir, ccx),
        run_quasi_static(level, params, work_dir, ccx),
        run_free_vibration(level, params, work_dir, ccx),
    )


def fine_reference_frequency(params: BenchmarkParameters) -> float:
    """The tension-net reference's fundamental in Hz at the FINE_REFERENCE discretisation."""
    return generate_deck(params, FINE_REFERENCE, FREE_VIBRATION).fundamental.frequency


def run_rest(
    level: MeshLevel, params: BenchmarkParameters, work_dir: Path, ccx: Path
) -> RestRunResult:
    deck = generate_deck(params, level, REST)
    dat = run_ccx(deck, work_dir / level.name / REST, ccx)
    return rest_run_result(level, params, deck, dat)


def run_quasi_static(
    level: MeshLevel, params: BenchmarkParameters, work_dir: Path, ccx: Path
) -> QuasiStaticResult:
    deck = generate_deck(params, level, QUASI_STATIC)
    dat = run_ccx(deck, work_dir / level.name / QUASI_STATIC, ccx)
    return quasi_static_result(level, params, deck, dat)


def run_free_vibration(
    level: MeshLevel, params: BenchmarkParameters, work_dir: Path, ccx: Path
) -> FreeVibrationResult:
    deck = generate_deck(params, level, FREE_VIBRATION)
    dat = run_ccx(deck, work_dir / level.name / FREE_VIBRATION, ccx)
    return free_vibration_result(level, params, deck, dat)


def result_files(level: MeshLevel, work_dir: Path, run: str = REST) -> tuple[Path, Path]:
    """The .frd and .dat that a run of a mesh level leaves in work_dir."""
    job = work_dir / level.name / run / run
    return job.with_suffix(".frd"), job.with_suffix(".dat")


def rest_run_result(
    level: MeshLevel, params: BenchmarkParameters, deck: Deck, dat: Path
) -> RestRunResult:
    """The rest-run record of a mesh level from its deck and the .dat ccx wrote.

    Raises CcxError when the .dat has no clamped-end reactions, and GuardError when the
    tension guard trips.
    """
    history = read_printed_histories(dat).get(("forces", CLAMPED_ENDS), [])
    if not history:
        raise CcxError(f"ccx printed no clamped-end reactions to {dat}")
    tensions = {
        n: tuple(math.hypot(*values[n]) for _, values in history)
        for n in deck.node_sets[CLAMPED_ENDS]
    }
    result = RestRunResult(
        mesh_level=level,
        pre_tension=params.pre_tension,
        node_count=deck.node_count,
        element_count=deck.element_count,
        time_increment=deck.time_increment,
        critical_time_increment=deck.critical_time_increment,
        clamped_end_tensions=tensions,
    )
    _check_tension(result)
    return result


def _check_tension(result: RestRunResult) -> None:
    if result.tension_deviation > TENSION_GUARD_TOLERANCE:
        raise GuardError(
            f"tension guard: a clamped-end tension left T₀ = {result.pre_tension:g} N by "
            f"{result.tension_deviation:.2%} during the rest run (tolerance "
            f"{TENSION_GUARD_TOLERANCE:.1%}), so the pre-tension or the supports are wrong"
        )


def quasi_static_result(
    level: MeshLevel, params: BenchmarkParameters, deck: Deck, dat: Path
) -> QuasiStaticResult:
    """The quasi-static record of a mesh level from its deck and the .dat ccx wrote.

    Raises CcxError when the .dat has no centre-node displacements in the hold window.
    """
    (centre,) = deck.node_sets[CENTRE_NODE]
    history = read_printed_histories(dat).get(("displacements", CENTRE_NODE), [])
    hold = [values[centre][2] for time, values in history if time >= deck.ramp_time]
    if not hold:
        raise CcxError(f"ccx printed no centre-node displacements in the hold window to {dat}")
    clamped = set(deck.node_sets[CLAMPED_ENDS])
    reference = point_load_deflection(
        deck.nodes, deck.segments, clamped, params.pre_tension, centre, deck.centre_load
    )
    return QuasiStaticResult(
        mesh_level=level,
        centre_load=deck.centre_load,
        reference_stiffness=deck.centre_load / reference,
        mean_deflection=float(np.mean(hold)),
        hold_samples=len(hold),
    )


def free_vibration_result(
    level: MeshLevel, params: BenchmarkParameters, deck: Deck, dat: Path
) -> FreeVibrationResult:
    """The free-vibration record of a mesh level from its deck and the .dat ccx wrote.

    Raises CcxError when the .dat has no U and V histories of the string nodes, and GuardError
    when the energy-drift guard trips.
    """
    histories = read_printed_histories(dat)
    displacements = histories.get(("displacements", STRING_NODES), [])
    velocities = histories.get(("velocities", STRING_NODES), [])
    if not displacements or len(displacements) != len(velocities):
        raise CcxError(f"ccx printed no matching U and V histories of the string nodes to {dat}")
    drift = energy_drift(deck, params, displacements, velocities)
    if not drift <= ENERGY_DRIFT_TOLERANCE:
        raise GuardError(
            f"energy-drift guard: the total energy of the free-vibration run drifted by "
            f"{drift:.2%} from its initial value (tolerance {ENERGY_DRIFT_TOLERANCE:.0%}), so "
            f"the run is unstable; is Δt = {deck.time_increment:.3e} s above the stability limit?"
        )
    (centre,) = deck.node_sets[CENTRE_NODE]
    return FreeVibrationResult(
        mesh_level=level,
        reference_frequency=deck.fundamental.frequency,
        measured_frequency=zero_crossing_frequency(
            [time for time, _ in displacements], [values[centre][2] for _, values in displacements]
        ),
        energy_drift=drift,
    )


def zero_crossing_frequency(times: list[float], values: list[float]) -> float:
    """1 / (2 × the mean time between sign changes), each crossing interpolated linearly
    between the two samples around it. Raises CcxError with fewer than two crossings."""
    t, w = np.asarray(times), np.asarray(values)
    i = np.nonzero(np.signbit(w[:-1]) != np.signbit(w[1:]))[0]
    if len(i) < 2:
        raise CcxError("the centre node crossed zero fewer than twice, so it has no period")
    crossings = t[i] - w[i] * (t[i + 1] - t[i]) / (w[i + 1] - w[i])
    return (len(crossings) - 1) / (2 * (crossings[-1] - crossings[0]))


def energy_drift(
    deck: Deck, params: BenchmarkParameters, displacements: History, velocities: History
) -> float:
    """The largest |E − E₀| / E₀, E = kinetic + spring energy at each printed time and E₀ the
    kinetic energy of the initial velocities, the bed starting undeformed. inf when ccx
    printed a non-finite value.
    """
    nodes = list(deck.nodes)
    masses = np.array([deck.nodal_masses[n] for n in nodes])
    spring_energy = SpringEnergy(deck, params)
    initial = 0.5 * sum(deck.nodal_masses[n] * v**2 for n, v in deck.initial_velocities.items())
    largest = 0.0
    for (_, u_at), (_, v_at) in zip(displacements, velocities, strict=True):
        v = np.array([v_at[n] for n in nodes])
        kinetic = 0.5 * np.sum(masses * np.sum(v**2, axis=1))
        drift = abs(kinetic + spring_energy(u_at) - initial) / initial
        if not math.isfinite(drift):
            return math.inf
        largest = max(largest, drift)
    return largest


class SpringEnergy:
    """The energy stored in the bed's springs in N·mm since the bed was at rest, from the
    string nodes' displacements.

    A spring at elongation Δ carries T₀ + k·Δ with k = EA/L_e, so it stores T₀·Δ + k·Δ²/2.
    Δ is computed as (2·d·δ + |δ|²) / (|d + δ| + L), d the segment and δ the change of its end
    displacements: |d + δ| − L without the cancellation, so the tiny elongations of an
    out-of-plane swing stay exact."""

    def __init__(self, deck: Deck, params: BenchmarkParameters):
        self.nodes = list(deck.nodes)
        index = {n: i for i, n in enumerate(self.nodes)}
        self.a = np.array([index[p] for p, _ in deck.segments])
        self.b = np.array([index[q] for _, q in deck.segments])
        positions = np.array([deck.nodes[n] for n in self.nodes])
        self.d = positions[self.b] - positions[self.a]
        self.lengths = np.linalg.norm(self.d, axis=1)
        self.stiffness = params.axial_stiffness / self.lengths
        self.pre_tension = params.pre_tension

    def __call__(self, displacements: dict[int, tuple[float, ...]]) -> float:
        u = np.array([displacements[n] for n in self.nodes])
        delta = u[self.b] - u[self.a]
        current = np.linalg.norm(self.d + delta, axis=1)
        elongation = np.sum(delta * (2 * self.d + delta), axis=1) / (current + self.lengths)
        return float(np.sum(self.pre_tension * elongation + 0.5 * self.stiffness * elongation**2))
