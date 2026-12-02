"""Render a stage's figures with cgx and write them into FIGURES.md from the solver output
benchmark.py left.

Stage 1, the default, renders the string bed; stage 2 renders the ball; stage 3 the ball hitting
the bed. Each figure has one PNG per mesh level (stage 3: per moment of the impact), rendered
from a cgx script, or drawn with matplotlib for the contact force plot, and captioned; the
figures page lists them in order, the mesh levels side by side, and keeps each stage's figures
under its own "## Stage n:" heading, so rendering one stage leaves the other's in place. Exit
codes: 0 figures written, 1 the results of a run are missing, 2 cgx missing or failed (nothing
written in either case).
"""

import argparse
import math
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import ball_figures
import impact_figures
from benchmark_parameters import (
    BALL,
    BALL_MESH_LEVELS,
    MESH_LEVELS,
    STRING_BED,
    BallMeshLevel,
    MeshLevel,
)
from deck import (
    CENTRE_NODE,
    CLAMPED_ENDS,
    FREE_VIBRATION,
    QUASI_STATIC,
    REST,
    RUNS,
    Deck,
    generate_deck,
)
from frd import Dataset, first_dataset, last_dataset, read_frd_datasets
from renders import (
    DEFORMATION_SCALE,
    TILT,
    CgxError,
    Figure,
    Panel,
    displacement_script,
    find_cgx,
    hold_script,
    model_script,
    peak_script,
    reaction_script,
    render,
    velocity_script,
)
from runner import result_files

HERE = Path(__file__).resolve().parent
LEVELS_BY_NAME = {level.name: level for level in MESH_LEVELS}


@dataclass(frozen=True)
class RunOutput:
    level: MeshLevel
    deck: Deck
    frd: Path
    datasets: dict[str, int]
    """The cgx `ds` number of each dataset the figures show, by name: for the rest run the last
    DISP ("displacement") and FORC ("reaction") frames, for the quasi-static run its last DISP
    frame, at the end of the hold ("hold"), for the free-vibration run the first VELO frame
    ("velocity") and the DISP frame where the centre node swings furthest ("peak")."""
    frames: list[Dataset]

    def dataset(self, name: str) -> Dataset:
        return self.frames[self.datasets[name] - 1]


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    stage = STAGES[args.stage]
    levels = [stage.levels[name] for name in args.levels or stage.levels]
    missing = [path for path in stage.required_files(levels, args.work_dir) if not path.is_file()]
    if missing:
        listed = "\n".join(f"  {path}" for path in missing)
        print(
            f"Missing solver output:\n{listed}\nRun {stage.command} first; no figures written.",
            file=sys.stderr,
        )
        return 1
    cgx = find_cgx()
    if cgx is None:
        print("cgx not found (set CGX or put cgx on PATH); no figures written", file=sys.stderr)
        return 2

    staged, sections = [], []
    try:
        for figure in stage.figures(levels, args.work_dir):
            for panel in figure.panels:
                png = panel.source.parent / panel.name
                print(f"Rendering {panel.name} ...", flush=True)
                if panel.draw:
                    panel.draw(png)
                else:
                    render(panel.script, panel.source, png, cgx)
                staged.append(png)
            sections.append(_figure_section(figure))
    except CgxError as error:
        print(f"{error}\nStopped; no figures written.", file=sys.stderr)
        return 2

    figures_dir = args.output_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    for png in staged:
        png.replace(figures_dir / png.name)
    page = args.output_dir / "FIGURES.md"
    parts = _stage_parts(page.read_text()) if page.is_file() else {}
    parts[args.stage] = f"## Stage {args.stage}: {stage.title}\n\n" + "\n".join(sections)
    page.write_text(_figures_page(parts))
    print(f"Figures written to {figures_dir} and {page}")
    return 0


def _stage_1_files(levels: list[MeshLevel], work_dir: Path) -> list[Path]:
    return [path for level in levels for run in RUNS for path in result_files(level, work_dir, run)]


def _stage_1_figures(levels: list[MeshLevel], work_dir: Path) -> list[Figure]:
    outputs = {
        (level, run): _run_output(level, run, result_files(level, work_dir, run)[0])
        for level in levels
        for run in RUNS
    }
    return [
        Figure(
            number,
            title,
            [
                Panel(
                    level.label,
                    f"fig{number}-{slug}-{level.name}.png",
                    script(output.frd.name, output.deck.node_sets, **output.datasets),
                    output.frd,
                    caption(output),
                )
                for level in levels
                for output in [outputs[level, run]]
            ],
        )
        for number, slug, title, run, script, caption in FIGURES
    ]


def _run_output(level: MeshLevel, run: str, frd: Path) -> RunOutput:
    deck = generate_deck(STRING_BED, level, run)
    frames = read_frd_datasets(frd)
    if run == REST:
        datasets = {
            "displacement": last_dataset(frames, "DISP"),
            "reaction": last_dataset(frames, "FORC"),
        }
    elif run == QUASI_STATIC:
        datasets = {"hold": last_dataset(frames, "DISP")}
    else:
        (centre,) = deck.node_sets[CENTRE_NODE]
        datasets = {
            "velocity": first_dataset(frames, "VELO"),
            "peak": max(
                (n for n, frame in enumerate(frames, start=1) if frame.name == "DISP"),
                key=lambda n: abs(frames[n - 1].values[centre][2]),
            ),
        }
    return RunOutput(level, deck, frd, datasets, frames)


def model_caption(output: RunOutput) -> str:
    deck = output.deck
    (centre,) = deck.node_sets[CENTRE_NODE]
    x, y = (f"{v:.2f}".rstrip("0").rstrip(".").replace("-", "−") for v in deck.nodes[centre][:2])
    clamped = len(deck.node_sets[CLAMPED_ENDS])
    count = output.level.segments_per_bay
    segments = "1 segment" if count == 1 else f"{count} segments"
    return (
        f"The {output.level.label} string bed seen from +z, x to the right along the head's long "
        f"axis: {len(deck.strings)} strings, the main strings along x and the cross strings "
        f"along y, sharing a node at every crossing. Each bay is split into {segments}, "
        f"{len(deck.segments)} SPRINGA segments in all between {deck.node_count} nodes, drawn "
        f"as black dots. Red: the {clamped} clamped ends, where the "
        f"strings meet the head ellipse. Blue: the centre node, the crossing at ({x}, "
        f"{y}) mm nearest the head centre. cgx draws the springs from the .frd, where ccx "
        "writes them as 2-node lines."
    )


def reaction_caption(output: RunOutput) -> str:
    reaction = output.dataset("reaction")
    clamped = output.deck.node_sets[CLAMPED_ENDS]
    magnitudes = [math.hypot(*reaction.values[n]) for n in clamped]
    low, high = min(magnitudes), max(magnitudes)
    carried = (
        f"all {len(clamped)} clamped ends carry {high:.1f} N"
        if f"{low:.1f}" == f"{high:.1f}"
        else f"the {len(clamped)} clamped ends carry {low:.1f} to {high:.1f} N"
    )
    return (
        f"Reaction force magnitude |RF| at the clamped ends at the end of the rest run, "
        f"t = {reaction.time * 1e3:.3f} ms: {carried}, the pre-tension "
        f"T₀ = {STRING_BED.pre_tension:g} N. The free nodes carry no reaction (0 N). The colour "
        "scale is cgx's, from the smallest to the largest value shown."
    )


def displacement_caption(output: RunOutput) -> str:
    displacement = output.dataset("displacement")
    largest = max(math.hypot(*u) for u in displacement.values.values())
    return (
        f"Displacement magnitude |U| on the strings at the end of the rest run, "
        f"t = {displacement.time * 1e3:.3f} ms: the largest |U| is {largest:.3g} mm. With "
        "no load and the pre-tension in equilibrium at every crossing, the bed does not move."
    )


def velocity_caption(output: RunOutput) -> str:
    velocity = output.dataset("velocity")
    fundamental = output.deck.fundamental
    omega = 2 * math.pi * fundamental.frequency
    largest = max(v[2] for v in velocity.values.values())
    amplitude = STRING_BED.vibration_amplitude
    return (
        f"Out-of-plane velocity v_z on the strings at the first output of the free-vibration "
        f"run, t = {velocity.time * 1e6:.1f} µs: the initial velocity field, the reference "
        f"fundamental mode (f = {fundamental.frequency:.2f} Hz) scaled to ω·A = "
        f"{omega * amplitude:.1f} mm/s for a {amplitude:g} mm swing. By this time it has "
        f"decayed with cos(ωt) to a peak of {largest:.1f} mm/s without changing shape: "
        "largest in the middle of the bed and falling to 0 at the "
        "clamped ends, with no node line. The colour scale is cgx's, from the smallest to the "
        "largest value shown."
    )


def peak_caption(output: RunOutput) -> str:
    peak = output.dataset("peak")
    (centre,) = output.deck.node_sets[CENTRE_NODE]
    return (
        f"The string bed at t = {peak.time * 1e3:.3f} ms, the printed time at which the centre "
        f"node swings furthest, w = {peak.values[centre][2]:.4f} mm. The displacements are drawn "
        f"{DEFORMATION_SCALE}× enlarged and the view is tilted {TILT}° from the top view; the "
        "colour is the out-of-plane displacement w. The bed bulges as one dome, the shape of the "
        "fundamental mode."
    )


def hold_caption(output: RunOutput) -> str:
    hold = output.dataset("hold")
    (centre,) = output.deck.node_sets[CENTRE_NODE]
    deck = output.deck
    return (
        f"The string bed at t = {hold.time * 1e3:.3f} ms, the end of the quasi-static run, "
        f"under the centre load F = {deck.centre_load:g} N in +z: ramped up over "
        f"{deck.ramp_time * 1e3:.3f} ms ({STRING_BED.ramp_periods:g} reference periods) and "
        f"held since. Red: the load point, the centre node. At this time the centre node "
        f"deflects by w = {hold.values[centre][2]:.4f} mm; the centre stiffness in REPORT.md "
        "comes from its mean over the hold. The displacements are drawn "
        f"{DEFORMATION_SCALE}× enlarged and the view is tilted {TILT}° from the top view; the "
        "colour is the out-of-plane displacement w. The bed tents to a point under the load, "
        "the deflection falling off towards the clamped ends."
    )


FIGURES = (
    (1, "model", "String bed", REST, model_script, model_caption),
    (
        2,
        "reactions",
        "Clamped-end reactions after the rest run",
        REST,
        reaction_script,
        reaction_caption,
    ),
    (
        3,
        "displacement",
        "Displacement after the rest run",
        REST,
        displacement_script,
        displacement_caption,
    ),
    (
        4,
        "initial-velocity",
        "Initial velocity of the free-vibration run",
        FREE_VIBRATION,
        velocity_script,
        velocity_caption,
    ),
    (
        5,
        "peak",
        "Free-vibration run at a peak",
        FREE_VIBRATION,
        peak_script,
        peak_caption,
    ),
    (6, "hold", "Quasi-static run during the hold", QUASI_STATIC, hold_script, hold_caption),
)
"""(number, file slug, title, run, cgx script, caption)."""


@dataclass(frozen=True)
class Stage:
    title: str
    command: str
    """The command that leaves the solver output the figures read."""
    levels: dict[str, MeshLevel | BallMeshLevel]
    required_files: Callable[[list, Path], list[Path]]
    figures: Callable[[list, Path], list[Figure]]


STAGES = {
    1: Stage("string bed", "benchmark.py", LEVELS_BY_NAME, _stage_1_files, _stage_1_figures),
    2: Stage(
        "ball",
        "benchmark.py --stage 2",
        {level.name: level for level in BALL_MESH_LEVELS},
        ball_figures.required_files,
        lambda levels, work_dir: ball_figures.figures(levels, BALL, work_dir),
    ),
    3: Stage(
        "ball on the string bed",
        "benchmark.py --stage 3",
        {impact_figures.FIGURE_BED.name: impact_figures.FIGURE_BED},
        impact_figures.required_files,
        impact_figures.figures,
    ),
}
_STAGE_HEADING = re.compile(r"^## Stage (\d+):", re.MULTILINE)


def _figure_section(figure: Figure) -> str:
    """One figure with the image of every mesh level side by side, then each level's caption."""
    panels = figure.panels
    header = "| " + " | ".join(panel.label for panel in panels) + " |"
    rule = "|" + "---|" * len(panels)
    images = (
        "| "
        + " | ".join(
            f"![Figure {figure.number}, {panel.label}: {figure.title}](figures/{panel.name})"
            for panel in panels
        )
        + " |"
    )
    captions = [f"**{panel.label}.** {panel.caption}" for panel in panels]
    return (
        "\n\n".join(
            [
                f"### Figure {figure.number}. {figure.title}",
                f"{header}\n{rule}\n{images}",
                *captions,
            ]
        )
        + "\n"
    )


def _stage_parts(page: str) -> dict[int, str]:
    """Each stage's part of an existing figures page, from its "## Stage n:" heading on."""
    starts = [(m.start(), int(m.group(1))) for m in _STAGE_HEADING.finditer(page)]
    ends = [start for start, _ in starts[1:]] + [len(page)]
    return {
        stage: page[start:end].rstrip("\n") + "\n"
        for (start, stage), end in zip(starts, ends, strict=True)
    }


def _figures_page(parts: dict[int, str]) -> str:
    header = [
        "# Tennis impact figures",
        "",
        "Generated with cgx by `python plots.py` from the solver output of "
        "`python benchmark.py`, and by `python plots.py --stage 2` and `--stage 3` from that "
        "of `python benchmark.py --stage 2` and `--stage 3`. Do not edit by hand. The numbers "
        "are in [REPORT.md](REPORT.md), [REPORT-stage2.md](REPORT-stage2.md) and "
        "[REPORT-stage3.md](REPORT-stage3.md).",
        "",
    ]
    return "\n".join(header) + "\n" + "\n".join(parts[stage] for stage in sorted(parts))


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--stage",
        type=int,
        choices=sorted(STAGES),
        default=1,
        help="1: the string bed (default); 2: the ball's squeeze and drop runs; 3: the ball on "
        "the string bed, the centre and the edge impact",
    )
    parser.add_argument(
        "--levels",
        nargs="+",
        choices=list(LEVELS_BY_NAME),
        help="mesh levels to render side by side (default: all)",
    )
    parser.add_argument("--work-dir", type=Path, default=HERE / "work")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=HERE,
        help="where figures/ and FIGURES.md go (default: this folder)",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
