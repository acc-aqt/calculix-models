"""Render the figures with cgx and write FIGURES.md from the solver output benchmark.py left.

Each entry of FIGURES renders one PNG from a cgx script and captions it; the figures page lists
them in order. Exit codes: 0 figures written, 1 the rest run's results are missing, 2 cgx
missing or failed (nothing written in either case).
"""

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from benchmark_parameters import MESH_LEVELS, STRING_BED, MeshLevel
from deck import CENTRE_NODE, CLAMPED_ENDS, Deck, generate_deck
from frd import Dataset, last_dataset, read_frd_datasets
from renders import (
    CgxError,
    displacement_script,
    find_cgx,
    model_script,
    reaction_script,
    render,
)
from runner import result_files

HERE = Path(__file__).resolve().parent
LEVELS_BY_NAME = {level.name: level for level in MESH_LEVELS}


@dataclass(frozen=True)
class RestRunOutput:
    level: MeshLevel
    deck: Deck
    displacement: Dataset
    """The last DISP frame of the rest run."""
    reaction: Dataset
    """The last FORC frame of the rest run."""


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    level = LEVELS_BY_NAME[args.level]
    frd, dat = result_files(level, args.work_dir)
    missing = [path for path in (frd, dat) if not path.is_file()]
    if missing:
        listed = "\n".join(f"  {path}" for path in missing)
        print(
            f"Missing solver output:\n{listed}\nRun benchmark.py first; no figures written.",
            file=sys.stderr,
        )
        return 1
    cgx = find_cgx()
    if cgx is None:
        print("cgx not found (set CGX or put cgx on PATH); no figures written", file=sys.stderr)
        return 2

    datasets = read_frd_datasets(frd)
    numbers = {
        "displacement": last_dataset(datasets, "DISP"),
        "reaction": last_dataset(datasets, "FORC"),
    }
    output = RestRunOutput(
        level,
        generate_deck(STRING_BED, level),
        datasets[numbers["displacement"] - 1],
        datasets[numbers["reaction"] - 1],
    )
    staged = []
    try:
        for number, slug, title, script, caption in FIGURES:
            name = f"fig{number}-{slug}.png"
            png = frd.parent / name
            print(f"Rendering {name} ...", flush=True)
            render(script(frd.name, output.deck.node_sets, **numbers), frd, png, cgx)
            staged.append((png, _figure_section(number, title, name, caption(output))))
    except CgxError as error:
        print(f"{error}\nStopped; no figures written.", file=sys.stderr)
        return 2

    figures_dir = args.output_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    for png, _ in staged:
        png.replace(figures_dir / png.name)
    page = args.output_dir / "FIGURES.md"
    page.write_text(_figures_page([section for _, section in staged]))
    print(f"Figures written to {figures_dir} and {page}")
    return 0


def model_caption(output: RestRunOutput) -> str:
    deck = output.deck
    (centre,) = deck.node_sets[CENTRE_NODE]
    x, y = (f"{v:.2f}".rstrip("0").rstrip(".").replace("-", "−") for v in deck.nodes[centre][:2])
    clamped = len(deck.node_sets[CLAMPED_ENDS])
    return (
        f"The {output.level.label} string bed seen from +z, x to the right along the head's long "
        f"axis: {len(deck.strings)} strings, the main strings along x and the cross strings "
        f"along y, sharing a node at every crossing. They are {len(deck.segments)} SPRINGA "
        f"segments between {deck.node_count} nodes. Red: the {clamped} clamped ends, where the "
        f"strings meet the head ellipse. Blue: the centre node, the crossing at ({x}, "
        f"{y}) mm nearest the head centre. cgx draws the springs from the .frd, where ccx "
        "writes them as 2-node lines."
    )


def reaction_caption(output: RestRunOutput) -> str:
    clamped = output.deck.node_sets[CLAMPED_ENDS]
    magnitudes = [math.hypot(*output.reaction.values[n]) for n in clamped]
    low, high = min(magnitudes), max(magnitudes)
    carried = (
        f"all {len(clamped)} clamped ends carry {high:.1f} N"
        if f"{low:.1f}" == f"{high:.1f}"
        else f"the {len(clamped)} clamped ends carry {low:.1f} to {high:.1f} N"
    )
    return (
        f"Reaction force magnitude |RF| at the clamped ends at the end of the rest run, "
        f"t = {output.reaction.time * 1e3:.3f} ms: {carried}, the pre-tension "
        f"T₀ = {STRING_BED.pre_tension:g} N. The free nodes carry no reaction (0 N). The colour "
        "scale is cgx's, from the smallest to the largest value shown."
    )


def displacement_caption(output: RestRunOutput) -> str:
    largest = max(math.hypot(*u) for u in output.displacement.values.values())
    return (
        f"Displacement magnitude |U| on the strings at the end of the rest run, "
        f"t = {output.displacement.time * 1e3:.3f} ms: the largest |U| is {largest:.3g} mm. With "
        "no load and the pre-tension in equilibrium at every crossing, the bed does not move."
    )


FIGURES = (
    (1, "model", "String bed", model_script, model_caption),
    (2, "reactions", "Clamped-end reactions after the rest run", reaction_script, reaction_caption),
    (
        3,
        "displacement",
        "Displacement after the rest run",
        displacement_script,
        displacement_caption,
    ),
)
"""(number, file slug, title, cgx script, caption)."""


def _figure_section(number: int, title: str, name: str, caption: str) -> str:
    return (
        f"## Figure {number}. {title}\n\n![Figure {number}: {title}](figures/{name})\n\n{caption}\n"
    )


def _figures_page(sections: list[str]) -> str:
    header = [
        "# Tennis impact stage 1: string bed figures",
        "",
        "Generated by `python plots.py` with cgx from the solver output of "
        "`python benchmark.py`. Do not edit by hand. The numbers are in [REPORT.md](REPORT.md).",
        "",
    ]
    return "\n".join(header) + "\n" + "\n".join(sections)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--level",
        choices=list(LEVELS_BY_NAME),
        default=MESH_LEVELS[0].name,
        help="mesh level to render (default: coarse)",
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
