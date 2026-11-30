"""Run a stage of the tennis-impact study at the selected mesh levels and write its report.

Stage 1, the default, is the string bed and writes REPORT.md; stage 2 is the ball's squeeze and
drop runs and writes REPORT-stage2.md.

Exit codes: 0 PASS (or no verdict because not all of the coarse, medium and fine levels were
run), 1 FAIL, 2 ccx missing or failed, or a sanity guard tripped (no report is written).
"""

import argparse
import shutil
import sys
from pathlib import Path

from ball_report import ball_verdict, render_ball_report
from ball_runner import run_ball_level
from benchmark_parameters import BALL, BALL_MESH_LEVELS, MESH_LEVELS, STRING_BED
from report import Verdict, render_report, verdict, verdict_text
from runner import CcxError, ccx_version, find_ccx, fine_reference_frequency, run_level

HERE = Path(__file__).resolve().parent
LEVELS_BY_NAME = {level.name: level for level in MESH_LEVELS}
BALL_LEVELS_BY_NAME = {level.name: level for level in BALL_MESH_LEVELS}
REPORTS = {1: HERE / "REPORT.md", 2: HERE / "REPORT-stage2.md"}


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
            for run, record in (("squeeze run", result.squeeze), ("drop run", result.drop)):
                print(
                    f"  {run}: {record.increments} increments in {record.wall_time:.1f} s",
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
        help="1: the string bed (default); 2: the ball's squeeze and drop runs",
    )
    parser.add_argument(
        "--levels",
        nargs="+",
        choices=list(LEVELS_BY_NAME),
        default=list(LEVELS_BY_NAME),
        help="mesh levels to run (default: all)",
    )
    parser.add_argument(
        "--report", type=Path, help="default: REPORT.md for stage 1, REPORT-stage2.md for stage 2"
    )
    parser.add_argument("--work-dir", type=Path, default=HERE / "work")
    parser.add_argument(
        "--ccx",
        help="ccx executable, a path or a name on PATH (default: $CCX, PATH, then the env's ccx)",
    )
    args = parser.parse_args(argv)
    args.report = args.report or REPORTS[args.stage]
    return args


if __name__ == "__main__":
    sys.exit(main())
