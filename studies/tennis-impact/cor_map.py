"""Contour map of the loss-corrected apparent COR over the head, from the stage-3 grid."""

import math
from collections.abc import Mapping
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse as EllipsePatch  # noqa: E402

from benchmark_parameters import Ellipse  # noqa: E402
from deck import Deck  # noqa: E402
from impact_deck import mirror  # noqa: E402

MAP_FILE = "map-loss-corrected-cor.png"
"""The map's file name, in the figures folder next to the report."""


def draw_cor_map(
    values: Mapping[tuple[float, float], float],
    best: tuple[float, float],
    bed: Deck,
    head: Ellipse,
    path: Path,
) -> Path:
    """Draw the loss-corrected apparent COR at the grid's crossings of one quadrant, `values`,
    mirrored to the whole head, as filled contours inside the head outline, with the strings,
    the grid points and the best-bounce spot `best` and its mirror images. Returns `path`."""
    whole = mirror(values)
    xs, ys = zip(*whole, strict=True)
    cors = [whole[p] for p in whole]
    figure, axes = plt.subplots(figsize=(8, 5.2), dpi=150)
    for string in bed.strings:
        axes.plot(
            [bed.nodes[n][0] for n in string],
            [bed.nodes[n][1] for n in string],
            color="0.75",
            linewidth=0.5,
            zorder=1,
        )
    outline = EllipsePatch(
        (0, 0), 2 * head.semi_axis_x, 2 * head.semi_axis_y, fill=False, linewidth=1.5, zorder=4
    )
    axes.add_patch(outline)
    contours = axes.tricontourf(xs, ys, cors, levels=_levels(cors), cmap="Blues", zorder=2)
    contours.set_clip_path(outline)
    axes.scatter(xs, ys, s=8, color="black", zorder=3, label="grid points, mirrored")
    bx, by = best
    spots = sorted(set(mirror({(bx, by): 0})))
    axes.scatter(
        [x for x, _ in spots],
        [y for _, y in spots],
        s=160,
        marker="*",
        color="#e8590c",
        edgecolor="white",
        linewidth=0.8,
        zorder=5,
        label="best-bounce spot",
    )
    colour_bar = figure.colorbar(contours, ax=axes, shrink=0.8)
    colour_bar.set_label("loss-corrected apparent COR")
    margin = 10
    axes.set_xlim(-head.semi_axis_x - margin, head.semi_axis_x + margin)
    axes.set_ylim(-head.semi_axis_y - margin, head.semi_axis_y + margin)
    axes.set_aspect("equal")
    axes.set_xlabel("x (mm), along the head's long axis")
    axes.set_ylabel("y (mm)")
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, bbox_inches="tight")
    plt.close(figure)
    return path


def _levels(cors: list[float]) -> list[float] | int:
    """Twelve contour bands over the values, or one band when they are all alike."""
    low, high = min(cors), max(cors)
    if math.isclose(low, high, abs_tol=1e-9):
        return [low - 5e-4, high + 5e-4]
    return 12
