"""The stage-3 figures: cgx renders of the centre impact at first touch, at peak and at
lift-off, and the contact force over time of the centre and the edge impact on one plot.

Both impacts are the bed impact runs of benchmark.py --stage 3 on the medium bed with the
coarse ball. The frames come from the run's .dat, where the contact is printed: the first
printed time with a string node in the ball, the printed time of the largest contact force and
the first printed time after the contact. The .frd's DISP datasets are written at the same
times.
"""

import math
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import matplotlib

from ball import POLE, TOP_POLE
from benchmark_parameters import (
    EDGE_CROSSING,
    IMPACT,
    IMPACT_BALL_LEVEL,
    IMPACT_BED_LEVELS,
    MeshLevel,
)
from deck import CLAMPED_ENDS
from frd import Dataset, read_frd_datasets
from impact_deck import IMPACT_RUN, ImpactDeck, generate_impact_deck
from impact_renders import DEFLECTION_BOTTOM, IMPACT_TILT, impact_script
from impact_runner import contact_force_history, impact_job_dir
from renders import Figure, Panel

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FIRST_FIGURE = 10
"""Stage 3's figures are numbered on from stage 2's, which end at 9."""
FIGURE_BED = IMPACT_BED_LEVELS[0]
"""The bed of the figures' runs, the medium bed."""
PLOT_MARGIN = 0.5e-3
"""Seconds the force plot goes on after the later contact ends."""
FORCE_COLOURS = ("#257de0", "#f47230")
"""The two curves' colours, the first two slots of the dataviz default categorical palette,
which pass its colour-vision checks on a white surface."""


def draw_force_histories(curves: list[tuple[str, list[tuple[float, float]]]], png: Path) -> None:
    """Each (label, [(time in s, force in N)]) curve as a line over time in ms, into `png`, up
    to PLOT_MARGIN after the later contact ends. The peaks are labelled, the first curve's to
    the right and the second's to the left."""
    end = max(t for _, history in curves for t, force in history if force > 0) + PLOT_MARGIN
    figure, axes = plt.subplots(figsize=(7.5, 4.5), dpi=120)
    for n, ((label, history), colour) in enumerate(zip(curves, FORCE_COLOURS, strict=False)):
        times, forces = zip(*[(t, f) for t, f in history if t <= end], strict=True)
        axes.plot([t * 1e3 for t in times], forces, color=colour, linewidth=2, label=label)
        peak = max(range(len(forces)), key=forces.__getitem__)
        left = n % 2 == 1
        axes.annotate(
            f"{forces[peak]:.0f} N",
            (times[peak] * 1e3, forces[peak]),
            textcoords="offset points",
            xytext=(-8 if left else 8, 2),
            ha="right" if left else "left",
            color="#191919",
        )
    axes.set_xlabel("Time (ms)", color="#666666")
    axes.set_ylabel("Contact force (N)", color="#666666")
    axes.set_xlim(0, end * 1e3)
    axes.set_ylim(bottom=0)
    axes.grid(color="#e6e6e6", linewidth=0.8)
    axes.set_axisbelow(True)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color("#999999")
    axes.tick_params(colors="#666666")
    axes.legend(frameon=False)
    figure.tight_layout()
    png.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(png)
    plt.close(figure)


@dataclass(frozen=True)
class _Run:
    """A bed impact run's deck, its contact force history and its DISP datasets."""

    deck: ImpactDeck
    frd: Path
    history: list[tuple[float, float]]
    datasets: list[Dataset]

    @classmethod
    def of(cls, work_dir: Path, crossing: int | None) -> "_Run":
        deck = generate_impact_deck(FIGURE_BED, IMPACT_BALL_LEVEL, crossing)
        frd, dat = _files(work_dir, crossing)
        return cls(deck, frd, contact_force_history(deck, dat), read_frd_datasets(frd))

    @property
    def touching(self) -> list[int]:
        return [k for k, (_, force) in enumerate(self.history) if force > 0]

    def frames(self) -> dict[str, int]:
        """The index of the first touch, the peak and the lift-off in the printed times."""
        touching = self.touching
        peak = max(touching, key=lambda k: self.history[k][1])
        return {"first touch": touching[0], "peak": peak, "lift-off": touching[-1] + 1}

    def dataset(self, k: int) -> int:
        """The cgx `ds` number of the DISP dataset written at printed time k."""
        time = self.history[k][0]
        return min(
            (n for n, d in enumerate(self.datasets, start=1) if d.name == "DISP"),
            key=lambda n: abs(self.datasets[n - 1].time - time),
        )

    def displacement(self, k: int) -> dict[int, tuple[float, ...]]:
        return self.datasets[self.dataset(k) - 1].values

    def position(self) -> str:
        x, y, _ = self.deck.bed.nodes[self.deck.crossing]
        return f"({_mm(x)}, {_mm(y)}) mm"

    def contact_time(self) -> float:
        touching = self.touching
        return self.history[touching[-1]][0] - self.history[touching[0]][0]

    def frame_distance(self) -> float:
        """How far the crossing is from the nearest clamped end in mm."""
        x, y, _ = self.deck.bed.nodes[self.deck.crossing]
        return min(
            math.hypot(self.deck.bed.nodes[n][0] - x, self.deck.bed.nodes[n][1] - y)
            for n in self.deck.bed.node_sets[CLAMPED_ENDS]
        )


def required_files(levels: list[MeshLevel], work_dir: Path) -> list[Path]:
    """The centre impact's .frd and .dat and the edge impact's .dat on the medium bed."""
    return [*_files(work_dir, None), _files(work_dir, EDGE_CROSSING)[1]]


def figures(levels: list[MeshLevel], work_dir: Path) -> list[Figure]:
    centre = _Run.of(work_dir, None)
    edge = _Run.of(work_dir, EDGE_CROSSING)
    panels = [
        Panel(
            moment,
            f"fig{FIRST_FIGURE}-impact-{moment.replace(' ', '-')}.png",
            impact_script(centre.frd.name, centre.deck, centre.dataset(k)),
            centre.frd,
            _impact_caption(centre, moment, k),
        )
        for moment, k in centre.frames().items()
    ]
    curves = [(f"centre {centre.position()}", centre.history),
              (f"edge {edge.position()}", edge.history)]  # fmt: skip
    force = Panel(
        f"{FIGURE_BED.label} bed, {IMPACT_BALL_LEVEL.label} ball",
        f"fig{FIRST_FIGURE + 1}-contact-force.png",
        "",
        centre.frd,
        _force_caption(centre, edge),
        draw=partial(draw_force_histories, curves),
    )
    return [
        Figure(FIRST_FIGURE, "Centre impact", panels),
        Figure(FIRST_FIGURE + 1, "Contact force over time, centre and edge impact", [force]),
    ]


def _impact_caption(run: _Run, moment: str, k: int) -> str:
    deck = run.deck
    time, force = run.history[k]
    u = run.displacement(k)
    (pole,) = deck.ball.node_sets[POLE]
    (top,) = deck.ball.node_sets[TOP_POLE]
    w = u[deck.crossing][2]
    closing = u[pole][2] - u[top][2]
    what = {
        "first touch": f"the first printed time with a string node in the ball: F = {force:.0f} N. "
        f"The ball started with its pole {deck.params.gap:g} mm above the bed, moving at "
        f"{deck.params.speed / 1e3:g} m/s",
        "peak": f"the printed time of the largest contact force, F = {force:.0f} N. The centre "
        f"crossing is {-w:.1f} mm down and the ball's poles have closed by {closing:.1f} mm",
        "lift-off": "the first printed time after the contact, with no string node in the ball. "
        f"The centre crossing has swung back to w = {w:+.1f} mm",
    }[moment]
    return (
        f"The centre impact of the {IMPACT_BALL_LEVEL.label} ball on the {FIGURE_BED.label} bed "
        f"at the crossing {run.position()}, at t = {time * 1e3:.3f} ms, {what}. Seen from −y, "
        f"{IMPACT_TILT}° from above: the half of the bed and of the ball behind the plane "
        f"y = {_mm(deck.bed.nodes[deck.crossing][1])} mm through the crossing, at true scale. "
        "The strings are coloured by their z-displacement w in mm on a fixed scale from "
        f"−{-DEFLECTION_BOTTOM:g} to 0 mm; strings above the bed's plane show in the top colour. "
        "The ball is drawn plain; its cut face shows how it is squashed."
    )


def _force_caption(centre: _Run, edge: _Run) -> str:
    def numbers(run: _Run) -> str:
        peak = max(force for _, force in run.history)
        return (
            f"a peak of {peak:.0f} N and contact for {run.contact_time() * 1e3:.2f} ms, "
            f"{run.frame_distance():.0f} mm from the nearest clamped end"
        )

    interval = centre.deck.output_interval * 1e6
    return (
        f"The total contact force over time of two bed impact runs of the "
        f"{IMPACT_BALL_LEVEL.label} ball on the {FIGURE_BED.label} bed at "
        f"{IMPACT.speed / 1e3:g} m/s: at the centre crossing {centre.position()}, "
        f"{numbers(centre)}, and at the edge crossing {edge.position()} out along the head's "
        f"long axis, {numbers(edge)}. The edge crossing is the furthest out along that axis "
        "whose contact patch stays two bays inside the frame. The force is K·A·δ summed "
        f"over the string nodes in the ball at the run's printed times, {interval:.0f} µs "
        "apart, so the contact times here are counted in printed times; REPORT-stage3.md "
        "counts them in increments."
    )


def _files(work_dir: Path, crossing: int | None) -> tuple[Path, Path]:
    job = impact_job_dir(work_dir, FIGURE_BED, crossing) / IMPACT_RUN
    return job.with_suffix(".frd"), job.with_suffix(".dat")


def _mm(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace("-", "−")
