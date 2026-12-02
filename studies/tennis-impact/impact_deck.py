"""CalculiX input deck for a stage-3 bed impact run: the stage-2 ball hits the stage-1 string
bed, its frame clamped, normal to the bed at an impact crossing.

The bed and the ball come unchanged from their generators. The bed lies in z = 0 as in stage 1;
the ball is numbered after it and starts with its axis through the impact crossing and its pole
a small gap above the bed, moving in −z. Every string node except the clamped ends is a slave
of a node-to-surface penalty contact on the ball's faces: a node-based slave surface, so ccx
gives each string node's spring the area of the ball face it touches (the contact probe, #73).
The run is one explicit step with no gravity and no damping.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace

import numpy as np

from ball import (
    BALL_ELEMENTS,
    BALL_NODES,
    BALL_SURFACE,
    Ball,
    Rubber,
    ball_cards,
    contact_time_increment,
    element_time_increment,
    generate_ball,
    penalty_stiffness,
    rubber,
)
from benchmark_parameters import (
    BALL,
    GRID,
    IMPACT,
    STRING_BED,
    BallMeshLevel,
    BallParameters,
    BenchmarkParameters,
    Ellipse,
    ImpactParameters,
    MeshLevel,
)
from deck import CENTRE_NODE, CLAMPED_ENDS, CROSSINGS, STRING_NODES, Deck, generate_deck

IMPACT_RUN = "impact"
"""The ccx job name of a bed impact run."""
IMPACT_FORCE = "impactforce"
"""The ccx job name of its force job: the same deck, printing only the contact at every
increment."""
STRING_SLAVES = "STRINGFREE"
"""Every string node except the clamped ends: the contact's slave nodes."""
STRING_SLAVE_SURFACE = "STRINGSLAVE"
"""The node-based *SURFACE of the STRING_SLAVES."""
CONTACT_TENSION = 1e-3
"""σ∞ in MPa of the linear pressure-overclosure, as in stage 2."""
OUTPUT_FRAMES = 200
"""About how many times a bed impact run prints its results. The energy guard needs the
velocity of every ball and string node at every frame, and ccx 2.24 keeps one output frequency
for every print and file card.

The springs' ELSE is not printed: ccx counts it from the first point of each spring's force
curve, about 2.7e7 N·mm on the medium bed at rest, a thousand times the impact energy, and never
prints it at time zero. The springs' energy is computed from the string nodes' displacements
instead, as in stage 1."""

_NUMBER = ".12e"
"""ccx reads at most 20 characters per number and silently cuts a longer one."""


@dataclass(frozen=True)
class ImpactDeck:
    text: str
    bed_level: MeshLevel
    ball_level: BallMeshLevel
    bed: Deck
    """The stage-1 bed, its rest-run deck: the bed's nodes, segments, masses and sets."""
    ball: Ball
    material: Rubber
    """The ball's rubber, its E scaled by modulus_scale."""
    modulus_scale: float
    penalty: float
    """K in N/mm³ of the linear pressure-overclosure, from the unscaled rubber."""
    crossing: int
    """The bed node the ball's axis goes through."""
    slaves: tuple[int, ...]
    """The STRING_SLAVES."""
    bed_time_increment: float
    """The bed's Gershgorin limit in s."""
    ball_time_increment: float
    """The ball's element limit in s."""
    contact_time_increment: float
    """The contact springs' limit in s: the lightest string node on the ball's largest face."""
    time_increment: float
    """Δt in s, the safety factor times the critical time increment."""
    step_time: float
    output_interval: float
    params: ImpactParameters
    bed_params: BenchmarkParameters
    model_text: str
    """Every card before the step."""
    run: str = IMPACT_RUN

    @property
    def critical_time_increment(self) -> float:
        return min(self.bed_time_increment, self.ball_time_increment, self.contact_time_increment)

    @property
    def increments(self) -> int:
        """The planned increments, the step time over Δt."""
        return math.ceil(self.step_time / self.time_increment)

    @property
    def initial_kinetic_energy(self) -> float:
        """½·m·v² of the ball in N·mm."""
        return 0.5 * sum(self.ball.nodal_masses().values()) * self.params.speed**2

    def force_job(self, step_time: float) -> "ImpactDeck":
        """The run as its force job, cut to `step_time`: it prints only the contact, at every
        increment. ccx 2.24 keeps one output frequency for every print and file card, so the
        run itself cannot print the contact at every increment without printing every node
        too. The time increment is fixed, so the force job's increments are the run's."""
        outputs = ["*CONTACT PRINT, FREQUENCY=1", "CDIS"]
        text = self.model_text + _step(self.time_increment, step_time, outputs)
        return replace(self, text=text, step_time=step_time, output_interval=self.time_increment,
                       run=IMPACT_FORCE)  # fmt: skip


def generate_impact_deck(
    bed_level: MeshLevel,
    ball_level: BallMeshLevel,
    crossing: int | None = None,
    modulus_scale: float = 1.0,
    params: ImpactParameters = IMPACT,
    bed_params: BenchmarkParameters = STRING_BED,
    ball_params: BallParameters = BALL,
) -> ImpactDeck:
    """One bed impact run at `crossing`, a node of the bed's CROSSING set, by default the
    crossing nearest the head centre. `modulus_scale` scales the ball's E and nothing else."""
    bed = generate_deck(bed_params, bed_level)
    if crossing is None:
        (crossing,) = bed.node_sets[CENTRE_NODE]
    if crossing not in bed.node_sets[CROSSINGS]:
        raise ValueError(f"node {crossing} is not a crossing of the {bed_level.name} bed")
    x, y, _ = bed.nodes[crossing]
    ball = generate_ball(
        ball_params,
        ball_level,
        centre=(x, y, ball_params.radius + params.gap),
        first_node=max(bed.nodes) + 1,
        first_element=bed.element_count + 1,
    )
    unscaled = rubber(ball_params, ball)
    material = replace(unscaled, youngs_modulus=modulus_scale * unscaled.youngs_modulus)
    penalty = penalty_stiffness(ball_params, ball, unscaled)
    clamped = set(bed.node_sets[CLAMPED_ENDS])
    slaves = tuple(n for n in bed.nodes if n not in clamped)
    largest_face = max(_face_areas(ball))
    contact_limit = contact_time_increment(
        {n: bed.nodal_masses[n] for n in slaves}, dict.fromkeys(slaves, largest_face), penalty
    )
    ball_limit = element_time_increment(ball, material)
    critical = min(bed.critical_time_increment, ball_limit, contact_limit)
    time_increment = params.safety_factor * critical
    step_time = params.gap / params.speed + params.tail
    frequency = max(1, math.ceil(step_time / time_increment) // OUTPUT_FRAMES)
    model_text = _model_text(bed, ball, material, penalty, slaves, params)
    outputs = [
        f"*EL PRINT, ELSET={BALL_ELEMENTS}, FREQUENCY={frequency}, TOTALS=ONLY",
        "ELSE",
        f"*CONTACT PRINT, FREQUENCY={frequency}",
        "CDIS",
        f"*NODE PRINT, NSET={BALL_NODES}, FREQUENCY={frequency}",
        "U, V",
        f"*NODE PRINT, NSET={STRING_NODES}, FREQUENCY={frequency}",
        "U, V",
        f"*NODE FILE, FREQUENCY={frequency}",
        "U",
    ]
    return ImpactDeck(
        text=model_text + _step(time_increment, step_time, outputs),
        bed_level=bed_level,
        ball_level=ball_level,
        bed=bed,
        ball=ball,
        material=material,
        modulus_scale=modulus_scale,
        penalty=penalty,
        crossing=crossing,
        slaves=slaves,
        bed_time_increment=bed.critical_time_increment,
        ball_time_increment=ball_limit,
        contact_time_increment=contact_limit,
        time_increment=time_increment,
        step_time=step_time,
        output_interval=frequency * time_increment,
        params=params,
        bed_params=bed_params,
        model_text=model_text,
    )


def plan_grid(
    bed_level: MeshLevel,
    spacing: int = GRID.spacing,
    patch_radius: float = GRID.patch_radius,
    bed_params: BenchmarkParameters = STRING_BED,
) -> tuple[int, ...]:
    """The grid's impact crossings: one quadrant of the head, x ≥ 0 and y ≤ 0 with the centre
    crossing in it, every `spacing`-th crossing along x and along y counted from the centre
    crossing, and only those whose contact patch, a circle of `patch_radius` around them, lies
    inside the head ellipse. Ordered from the centre outwards."""
    if spacing < 1:
        raise ValueError(f"spacing must be at least 1, got {spacing}")
    bed = generate_deck(bed_params, bed_level)
    (centre,) = bed.node_sets[CENTRE_NODE]
    cx, cy, _ = bed.nodes[centre]
    crossings = bed.node_sets[CROSSINGS]
    xs = sorted({bed.nodes[n][0] for n in crossings if bed.nodes[n][0] >= cx})
    ys = sorted({bed.nodes[n][1] for n in crossings if bed.nodes[n][1] <= cy}, reverse=True)
    picked_xs, picked_ys = set(xs[::spacing]), set(ys[::spacing])
    grid = [
        n
        for n in crossings
        if bed.nodes[n][0] in picked_xs
        and bed.nodes[n][1] in picked_ys
        and _patch_inside(bed_params.head, bed.nodes[n][0], bed.nodes[n][1], patch_radius)
    ]
    return tuple(sorted(grid, key=lambda n: (math.hypot(*bed.nodes[n][:2]), n)))


def mirror[V](values: Mapping[tuple[float, float], V]) -> dict[tuple[float, float], V]:
    """Values at points of one quadrant, mirrored about both axes to the whole head: each
    point (x, y) also stands for (−x, y), (x, −y) and (−x, −y). A point on an axis is its own
    mirror there."""
    whole = {}
    for (x, y), value in values.items():
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            whole[(sx * x + 0.0, sy * y + 0.0)] = value
    return whole


def _patch_inside(head: Ellipse, x: float, y: float, radius: float) -> bool:
    """Whether a circle of `radius` around (x, y) lies inside the head, checked at 360 points
    of its edge."""
    return all(
        (x + radius * math.cos(a)) ** 2 / head.semi_axis_x**2
        + (y + radius * math.sin(a)) ** 2 / head.semi_axis_y**2
        < 1
        for a in (2 * math.pi * k / 360 for k in range(360))
    )


def _model_text(bed, ball, material, penalty, slaves, params) -> str:
    bed_cards = bed.text.split("*STEP")[0].splitlines()[2:]
    lines = [
        "*HEADING",
        "Tennis impact stage 3, bed impact run",
        *bed_cards,
        *ball_cards(ball, material, _NUMBER),
        f"*NSET, NSET={STRING_SLAVES}",
        *_wrap(slaves),
        f"*SURFACE, NAME={STRING_SLAVE_SURFACE}, TYPE=NODE",
        STRING_SLAVES,
        "*SURFACE INTERACTION, NAME=BEDCONTACT",
        "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR",
        f"{penalty:{_NUMBER}}, {CONTACT_TENSION:{_NUMBER}}",
        "*CONTACT PAIR, INTERACTION=BEDCONTACT, TYPE=NODE TO SURFACE",
        f"{STRING_SLAVE_SURFACE}, {BALL_SURFACE}",
        "*INITIAL CONDITIONS, TYPE=VELOCITY",
        f"{BALL_NODES}, 3, {-params.speed:{_NUMBER}}",
    ]
    return "\n".join(lines) + "\n"


def _step(time_increment: float, step_time: float, outputs: list[str]) -> str:
    increments = math.ceil(step_time / time_increment)
    lines = [
        f"*STEP, NLGEOM, INC={increments + 100}",
        "*DYNAMIC, EXPLICIT, DIRECT",
        f"{time_increment:{_NUMBER}}, {step_time:{_NUMBER}}",
        *outputs,
        "*END STEP",
    ]
    return "\n".join(lines) + "\n"


def _face_areas(ball: Ball) -> list[float]:
    """The area of every face of the ball's surface in mm², undeformed."""
    areas = []
    for face in ball.surface_faces():
        a, b, c, d = (np.array(ball.nodes[n]) for n in face)
        areas.append(float(np.linalg.norm(np.cross(c - a, d - b)) / 2))
    return areas


def _wrap(ids, per_line: int = 16) -> list[str]:
    ids = list(ids)
    return [", ".join(map(str, ids[n : n + per_line])) for n in range(0, len(ids), per_line)]
