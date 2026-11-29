"""Benchmark runner: deck -> ccx -> .dat -> result record of the rest run for one mesh level."""

import math
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from benchmark_parameters import BenchmarkParameters, MeshLevel
from dat import read_printed_histories
from deck import CLAMPED_ENDS, Deck, generate_deck

JOB_NAME = "rest"
TENSION_GUARD_TOLERANCE = 5e-3
"""Relative tolerance of the tension guard on the rest run. At rest every clamped-end tension
must stay at T₀; a spring curve that misses (T₀, 0), a missing support or an unstable time
increment moves it by far more than 0.5 %."""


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


def run_ccx(deck_text: str, job_dir: Path, ccx: Path) -> Path:
    """Write the deck into job_dir, solve it and return the .dat path. Raises CcxError."""
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / f"{JOB_NAME}.inp").write_text(deck_text)
    completed = _run([str(ccx), "-i", JOB_NAME], cwd=job_dir)
    output = completed.stdout + completed.stderr
    dat = job_dir / f"{JOB_NAME}.dat"
    if completed.returncode != 0 or "Job finished" not in output or not dat.is_file():
        errors = [line for line in output.splitlines() if "ERROR" in line]
        detail = "\n".join(errors) or "\n".join(output.splitlines()[-20:])
        raise CcxError(f"ccx failed in {job_dir} (exit code {completed.returncode}):\n{detail}")
    return dat


def _run(command: list[str], cwd: Path | None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as error:
        raise CcxError(f"could not run {command[0]}: {error}") from error


def run_rest(
    level: MeshLevel, params: BenchmarkParameters, work_dir: Path, ccx: Path
) -> RestRunResult:
    deck = generate_deck(params, level)
    dat = run_ccx(deck.text, work_dir / level.name / JOB_NAME, ccx)
    return rest_run_result(level, params, deck, dat)


def result_files(level: MeshLevel, work_dir: Path) -> tuple[Path, Path]:
    """The .frd and .dat the rest run of a mesh level leaves in work_dir."""
    job = work_dir / level.name / JOB_NAME / JOB_NAME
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
