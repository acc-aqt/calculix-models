"""Run a stage of the tennis-impact study at the selected mesh levels and write its report.

Stage 1, the default, is the string bed and writes REPORT.md; stage 2 is the ball's squeeze and
drop runs and writes REPORT-stage2.md; stage 3 is the ball hitting the clamped string bed at
the centre crossing, and on the medium bed also at the figures' edge crossing, and writes
REPORT-stage3.md; with --grid it then runs the grid of impact points in parallel and adds the
grid, the best-bounce spot and the map of the loss-corrected apparent COR to the report.

Exit codes: 0 PASS (or no verdict because not all of the coarse, medium and fine levels were
run, or stage 3, which has no verdict yet), 1 FAIL, 2 ccx missing or failed, or a sanity guard
tripped (no report is written).
"""

import argparse
import shutil
import sys
from pathlib import Path

from ball_report import ball_verdict, render_ball_report
from ball_runner import run_ball_level
from benchmark_parameters import (
    BALL,
    BALL_MESH_LEVELS,
    EDGE_CROSSING,
    GRID,
    GRID_BED_LEVEL,
    IMPACT,
    IMPACT_BALL_LEVEL,
    IMPACT_BED_LEVELS,
    MEDIUM,
    MESH_LEVELS,
    STRING_BED,
    BallMeshLevel,
)
from cor_map import MAP_FILE, draw_cor_map
from deck import generate_deck
from impact_deck import plan_grid
from impact_report import NOT_EVALUATED, best_bounce, render_impact_report
from impact_runner import GridResult, ImpactResult, grid_jobs, run_grid, run_impact
from report import Verdict, render_report, verdict, verdict_text
from runner import CcxError, ccx_version, find_ccx, fine_reference_frequency, run_level

HERE = Path(__file__).resolve().parent
LEVELS_BY_NAME = {level.name: level for level in MESH_LEVELS}
BALL_LEVELS_BY_NAME = {level.name: level for level in BALL_MESH_LEVELS}
REPORTS = {1: HERE / "REPORT.md", 2: HERE / "REPORT-stage2.md", 3: HERE / "REPORT-stage3.md"}
DEFAULT_LEVELS = {
    1: list(LEVELS_BY_NAME),
    2: list(LEVELS_BY_NAME),
    3: [level.name for level in IMPACT_BED_LEVELS],
}


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    ccx = _given_ccx(args.ccx) if args.ccx else find_ccx()
    if ccx is None or not ccx.is_file():
        print(
            f"ccx not found ({ccx or 'set CCX or use --ccx'}); no report written", file=sys.stderr
        )
        return 2
    if args.stage == 2:
        return _stage_2(args, ccx)
    if args.stage == 3:
        return _stage_3(args, ccx)

    try:
        version = ccx_version(ccx)
        results = []
        for name in args.levels:
            print(
                f"Running mesh level {name}, rest, quasi-static and free-vibration runs ...",
                flush=True,
            )
            results.append(run_level(LEVELS_BY_NAME[name], STRING_BED, args.work_dir, ccx))
    except CcxError as error:
        print(f"{error}\nStopped; no report written.", file=sys.stderr)
        return 2

    fine_reference = fine_reference_frequency(STRING_BED)
    args.report.write_text(render_report(results, STRING_BED, version, fine_reference))
    evaluated = verdict(results)
    print(f"Report written to {args.report}\nVerdict: {verdict_text(evaluated)}")
    return 1 if evaluated is Verdict.FAIL else 0


def _stage_2(args: argparse.Namespace, ccx: Path) -> int:
    try:
        version = ccx_version(ccx)
        results = []
        for name in args.levels:
            print(f"Running mesh level {name}, squeeze and drop runs ...", flush=True)
            result = run_ball_level(BALL_LEVELS_BY_NAME[name], BALL, args.work_dir, ccx)
            for run, record in result.runs():
                print(
                    f"  {run} run: {record.increments} increments in {record.wall_time:.1f} s",
                    flush=True,
                )
            results.append(result)
    except CcxError as error:
        print(f"{error}\nStopped; no report written.", file=sys.stderr)
        return 2

    args.report.write_text(render_ball_report(results, BALL, version))
    evaluated = ball_verdict(results, BALL)
    print(f"Report written to {args.report}\nVerdict: {verdict_text(evaluated)}")
    return 1 if evaluated is Verdict.FAIL else 0


def _stage_3(args: argparse.Namespace, ccx: Path) -> int:
    ball_level = BALL_LEVELS_BY_NAME[args.ball_level]
    try:
        version = ccx_version(ccx)
        results = []
        for name in args.levels:
            print(
                f"Running the centre impact on the {name} bed with the {ball_level.name} ball ...",
                flush=True,
            )
            result = run_impact(LEVELS_BY_NAME[name], ball_level, args.work_dir, ccx)
            print(
                f"  {result.increments} increments in {result.wall_time:.1f} s, "
                f"lossless apparent COR {result.cor:.3f}",
                flush=True,
            )
            results.append(result)
        if MEDIUM.name in args.levels:
            print(
                f"Running the edge impact of the figures on the medium bed with the "
                f"{ball_level.name} ball ...",
                flush=True,
            )
            results.append(run_impact(MEDIUM, ball_level, args.work_dir, ccx, EDGE_CROSSING))
        grid = _grid(args, ball_level, ccx) if args.grid else None
    except CcxError as error:
        print(f"{error}\nStopped; no report written.", file=sys.stderr)
        return 2

    cor_map = None
    if grid is not None:
        cor_map = f"figures/{MAP_FILE}"
        bed = generate_deck(STRING_BED, GRID_BED_LEVEL)
        values = {r.crossing_position: r.loss_corrected_cor for r in grid.results}
        best = best_bounce(grid).crossing_position
        draw_cor_map(values, best, bed, STRING_BED.head, args.report.parent / cor_map)
    args.report.write_text(
        render_impact_report(results, IMPACT, STRING_BED, BALL, version, grid, cor_map)
    )
    print(f"Report written to {args.report}\nVerdict: {NOT_EVALUATED}")
    return 0


def _grid(args: argparse.Namespace, ball_level: BallMeshLevel, ccx: Path) -> GridResult:
    points = len(plan_grid(GRID_BED_LEVEL, args.grid_spacing))
    print(
        f"Running the grid, {points} grid points at spacing {args.grid_spacing} on the "
        f"{GRID_BED_LEVEL.name} bed with the {ball_level.name} ball, "
        f"{min(grid_jobs(), points)} at once ...",
        flush=True,
    )

    def done(result: ImpactResult) -> None:
        x, y = result.crossing_position
        print(
            f"  ({x:.1f}, {y:.1f}): {result.increments} increments in {result.wall_time:.1f} s, "
            f"loss-corrected apparent COR {result.loss_corrected_cor:.3f}",
            flush=True,
        )

    grid = run_grid(
        GRID_BED_LEVEL, ball_level, args.work_dir, ccx, args.grid_spacing, on_result=done
    )
    print(f"  grid done in {grid.wall_time:.0f} s", flush=True)
    return grid


def _given_ccx(given: str) -> Path:
    """The --ccx value as a path, or looked up on PATH when it isn't an existing file."""
    path = Path(given)
    if path.is_file():
        return path
    on_path = shutil.which(given)
    return Path(on_path) if on_path else path


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--stage",
        type=int,
        choices=sorted(REPORTS),
        default=1,
        help="1: the string bed (default); 2: the ball's squeeze and drop runs; 3: the ball on "
        "the string bed",
    )
    parser.add_argument(
        "--levels",
        nargs="+",
        choices=list(LEVELS_BY_NAME),
        help="mesh levels to run; in stage 3 the bed's (default: all; stage 3: "
        f"{' '.join(DEFAULT_LEVELS[3])})",
    )
    parser.add_argument(
        "--ball-level",
        choices=list(BALL_LEVELS_BY_NAME),
        default=IMPACT_BALL_LEVEL.name,
        help=f"stage 3 only: the ball's mesh level (default: {IMPACT_BALL_LEVEL.name})",
    )
    parser.add_argument(
        "--grid",
        action="store_true",
        help=f"stage 3 only: after the centre runs, run the grid on the {GRID_BED_LEVEL.name} "
        "bed, one quadrant of crossings as parallel single-threaded ccx jobs (hours)",
    )
    parser.add_argument(
        "--grid-spacing",
        type=int,
        default=GRID.spacing,
        help="stage 3 only: every how many crossings a grid point lies along x and along y "
        f"(default: {GRID.spacing})",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="default: REPORT.md for stage 1, REPORT-stage<n>.md for stages 2 and 3",
    )
    parser.add_argument("--work-dir", type=Path, default=HERE / "work")
    parser.add_argument(
        "--ccx",
        help="ccx executable, a path or a name on PATH (default: $CCX, PATH, then the env's ccx)",
    )
    args = parser.parse_args(argv)
    if args.grid_spacing < 1:
        parser.error(f"--grid-spacing must be at least 1, got {args.grid_spacing}")
    args.report = args.report or REPORTS[args.stage]
    args.levels = args.levels or DEFAULT_LEVELS[args.stage]
    return args


if __name__ == "__main__":
    sys.exit(main())
