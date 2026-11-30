"""CalculiX input decks for the stage-2 ball runs: the squeeze run and the drop run.

The ball's centre is at the origin. In the squeeze run the fixed plate lies under it and
touches its pole, every node fixed; the pushing plate lies over it and touches its top pole,
and moves down in z through an *AMPLITUDE ramp, slowly, over many squeeze periods. In the drop
run the ball starts just above the fixed plate, moving down at the ITF drop speed. Every plate
is a master of a node-to-surface penalty contact with the ball's surface nodes as slaves.
"""

import math
from dataclasses import dataclass, replace

from ball import (
    BALL_ELEMENTS,
    BALL_NODES,
    BALL_SURFACE,
    BALL_SURFACE_NODES,
    Ball,
    Rubber,
    ball_cards,
    contact_time_increment,
    element_time_increment,
    generate_ball,
    hertz_contact_time,
    penalty_stiffness,
    rubber,
)
from benchmark_parameters import BallMeshLevel, BallParameters

SQUEEZE = "squeeze"
"""The ccx job name of the squeeze run."""
DROP = "drop"
"""The ccx job name of the drop run."""
DROP_FORCE = "dropforce"
"""The ccx job name of the drop run's force job: the same deck, printing only the fixed plate's
total force, at every increment."""
FIXED_PLATE = "FIXED"
PUSHING_PLATE = "PUSHER"
RAMP = "RAMP"

PLATE_HALF_WIDTH = 1.0
"""Each plate's half-width as a fraction of the ball's radius: wider than the contact patch,
about 0.4 R across at 80 N."""
PLATE_THICKNESS = 5.0
PLATE_ELEMENTS = 4
"""Elements along each plate edge; one through the thickness."""
CONTACT_TENSION = 1e-3
"""σ∞ in MPa, the small tension ccx's linear pressure-overclosure keeps for a large clearance,
about 0.25 % of the ball's peak contact pressure at 80 N, as ccx's manual advises."""
OUTPUT_FRAMES = 200
"""About how many times the squeeze run prints its results, the force-deformation curve's
points. ccx 2.24 keeps one output frequency for every *NODE PRINT and *NODE FILE card, so the
.frd holds only the ball's surface nodes and the plates, and the stresses only at the
surface nodes: every node of the fine ball at every frame would be about 150 MB."""
WRITTEN_NODES = "FRDNODES"
"""The nodes the squeeze run writes to the .frd: the ball's surface and both plates, so the
figures show the pushing plate where it has moved to."""
DROP_GAP = 1.0
"""How far in mm the ball's pole starts above the fixed plate: 0.14 ms of flight."""
DROP_OUTPUT_FRAMES = 100
"""About how many times the drop run prints its results. The kinetic energy needs the velocity
of every ball node at every frame, about 50 MB of .dat on the fine ball. The .frd holds only the
displacements and stresses of the ball's surface nodes, for the figures, as in the squeeze
run."""

_NUMBER = ".12e"
"""ccx reads at most 20 characters per number and silently cuts a longer one."""


@dataclass(frozen=True)
class BallDeck:
    """What the squeeze and drop decks share: the ball, its contact and its time increment."""

    text: str
    ball: Ball
    material: Rubber
    penalty: float
    """K in N/mm³ of the linear pressure-overclosure contact."""
    plate_nodes: dict[str, tuple[int, ...]]
    """The nodes of each plate, by its node set name."""
    plate_elements: tuple[int, ...]
    """The elements of every plate, numbered after the ball's."""
    element_time_increment: float
    """The ball's elements' limit in s."""
    contact_time_increment: float
    """The contact springs' limit in s."""
    time_increment: float
    """Δt in s, the safety factor times the critical time increment."""
    step_time: float
    output_interval: float

    @property
    def critical_time_increment(self) -> float:
        """Δt_crit in s, the smaller of the element and the contact limits."""
        return min(self.element_time_increment, self.contact_time_increment)

    @property
    def increments(self) -> int:
        return math.ceil(self.step_time / self.time_increment)

    @property
    def node_count(self) -> int:
        return len(self.ball.nodes)

    @property
    def element_count(self) -> int:
        return len(self.ball.elements)


@dataclass(frozen=True)
class SqueezeDeck(BallDeck):
    squeeze_period: float
    """2π·√(m / k) in s, the ball's mass on its Hertz squeeze stiffness k = 1.5·F/d at the
    target: the slowest motion of the squeezed ball."""
    plate_travel: float
    """How far the pushing plate moves down in mm, linearly over the whole step."""
    run: str = SQUEEZE


@dataclass(frozen=True)
class DropDeck(BallDeck):
    gap: float
    """How far in mm the ball's pole starts above the fixed plate."""
    hertz_contact_time: float
    """Hertz's estimate in s of how long the ball stays on the plate."""
    force_text: str
    """The force job's deck."""
    run: str = DROP

    @property
    def force_job(self) -> "DropDeck":
        """The drop run as its force job. ccx 2.24 keeps one output frequency for every print
        and file card, so the drop run itself cannot print the plate force at every increment
        without printing every ball node's velocity at every increment too."""
        return replace(self, text=self.force_text, run=DROP_FORCE)


def generate_squeeze_deck(params: BallParameters, level: BallMeshLevel) -> SqueezeDeck:
    model = _BallModel.of(params, level)
    stiffness = 1.5 * params.target_force / params.target_deformation
    period = 2 * math.pi * math.sqrt(params.mass / stiffness)
    step_time = params.squeeze_periods * period
    travel = params.squeeze_depth * params.target_deformation
    increments = math.ceil(step_time / model.time_increment)
    frequency = max(1, increments // OUTPUT_FRAMES)
    slabs = [
        (FIXED_PLATE, -params.radius - PLATE_THICKNESS, "S2"),
        (PUSHING_PLATE, params.radius, "S1"),
    ]
    plates = _Plates(params.radius, model.ball, slabs)
    lines = [
        "*HEADING",
        "Tennis impact stage 2, ball squeeze run",
        *model.cards(plates),
        "*BOUNDARY",
        f"{FIXED_PLATE}, 1, 3",
        f"{PUSHING_PLATE}, 1, 2",
        f"*AMPLITUDE, NAME={RAMP}",
        f"0.0, 0.0, {step_time:{_NUMBER}}, 1.0",
        f"*NSET, NSET={WRITTEN_NODES}",
        f"{BALL_SURFACE_NODES}, {FIXED_PLATE}, {PUSHING_PLATE}",
        f"*STEP, NLGEOM, INC={increments + 100}",
        "*DYNAMIC, EXPLICIT, DIRECT",
        f"{model.time_increment:{_NUMBER}}, {step_time:{_NUMBER}}",
        f"*BOUNDARY, AMPLITUDE={RAMP}",
        f"{PUSHING_PLATE}, 3, 3, {-travel:{_NUMBER}}",
        f"*NODE FILE, NSET={WRITTEN_NODES}, FREQUENCY={frequency}",
        "U",
        f"*EL FILE, NSET={BALL_SURFACE_NODES}, FREQUENCY={frequency}",
        "S",
        f"*NODE PRINT, NSET={FIXED_PLATE}, FREQUENCY={frequency}",
        "RF",
        f"*NODE PRINT, NSET={PUSHING_PLATE}, FREQUENCY={frequency}",
        "U",
        *(f"*NODE PRINT, NSET={name}, FREQUENCY={frequency}\nU" for name in ("POLE", "TOPPOLE")),
        "*END STEP",
    ]
    return SqueezeDeck(
        text="\n".join(lines) + "\n",
        plate_nodes=plates.node_sets,
        plate_elements=plates.elements,
        step_time=step_time,
        output_interval=frequency * model.time_increment,
        squeeze_period=period,
        plate_travel=travel,
        **model.deck_fields(),
    )


def generate_drop_deck(params: BallParameters, level: BallMeshLevel) -> DropDeck:
    """The ball, its centre at the origin, starts DROP_GAP above the fixed plate at the drop
    speed and runs for the flight over the gap and twice Hertz's contact time, long enough to
    leave the plate again. There is no gravity."""
    model = _BallModel.of(params, level)
    contact_time = hertz_contact_time(
        params.radius,
        params.poisson_ratio,
        model.material.youngs_modulus,
        params.mass,
        params.drop_speed,
    )
    step_time = DROP_GAP / params.drop_speed + 2 * contact_time
    increments = math.ceil(step_time / model.time_increment)
    frequency = max(1, increments // DROP_OUTPUT_FRAMES)
    plate_bottom = -params.radius - DROP_GAP - PLATE_THICKNESS
    plates = _Plates(params.radius, model.ball, [(FIXED_PLATE, plate_bottom, "S2")])
    setup = [
        "*HEADING",
        "Tennis impact stage 2, ball drop run",
        *model.cards(plates),
        "*BOUNDARY",
        f"{FIXED_PLATE}, 1, 3",
        "*INITIAL CONDITIONS, TYPE=VELOCITY",
        f"{BALL_NODES}, 3, {-params.drop_speed:{_NUMBER}}",
        f"*STEP, NLGEOM, INC={increments + 100}",
        "*DYNAMIC, EXPLICIT, DIRECT",
        f"{model.time_increment:{_NUMBER}}, {step_time:{_NUMBER}}",
    ]
    outputs = [
        f"*NODE PRINT, NSET={FIXED_PLATE}, FREQUENCY={frequency}, TOTALS=ONLY",
        "RF",
        f"*EL PRINT, ELSET={BALL_ELEMENTS}, FREQUENCY={frequency}, TOTALS=ONLY",
        "ELSE",
        f"*CONTACT PRINT, FREQUENCY={frequency}",
        "CDIS",
        f"*NODE PRINT, NSET={BALL_NODES}, FREQUENCY={frequency}",
        "V",
        f"*NODE FILE, NSET={BALL_SURFACE_NODES}, FREQUENCY={frequency}",
        "U",
        f"*EL FILE, NSET={BALL_SURFACE_NODES}, FREQUENCY={frequency}",
        "S",
    ]
    force_output = [f"*NODE PRINT, NSET={FIXED_PLATE}, FREQUENCY=1, TOTALS=ONLY", "RF"]
    return DropDeck(
        text="\n".join([*setup, *outputs, "*END STEP"]) + "\n",
        force_text="\n".join([*setup, *force_output, "*END STEP"]) + "\n",
        plate_nodes=plates.node_sets,
        plate_elements=plates.elements,
        step_time=step_time,
        output_interval=frequency * model.time_increment,
        gap=DROP_GAP,
        hertz_contact_time=contact_time,
        **model.deck_fields(),
    )


@dataclass(frozen=True)
class _BallModel:
    """The ball at the origin, its rubber, its penalty contact and the time increment they
    allow."""

    ball: Ball
    material: Rubber
    penalty: float
    element_time_increment: float
    contact_time_increment: float
    time_increment: float

    @classmethod
    def of(cls, params: BallParameters, level: BallMeshLevel) -> "_BallModel":
        ball = generate_ball(params, level)
        material = rubber(params, ball)
        penalty = penalty_stiffness(params, ball, material)
        element_limit = element_time_increment(ball, material)
        contact_limit = contact_time_increment(ball.nodal_masses(), ball.surface_areas(), penalty)
        return cls(
            ball=ball,
            material=material,
            penalty=penalty,
            element_time_increment=element_limit,
            contact_time_increment=contact_limit,
            time_increment=params.safety_factor * min(element_limit, contact_limit),
        )

    def cards(self, plates: "_Plates") -> list[str]:
        """The ball, the plates and a node-to-surface penalty contact pair with each plate."""
        return [
            *ball_cards(self.ball, self.material, _NUMBER),
            *plates.cards(),
            "*SURFACE INTERACTION, NAME=BALLCONTACT",
            "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR",
            f"{self.penalty:{_NUMBER}}, {CONTACT_TENSION:{_NUMBER}}",
            *(
                line
                for plate in plates.node_sets
                for line in (
                    "*CONTACT PAIR, INTERACTION=BALLCONTACT, TYPE=NODE TO SURFACE",
                    f"{BALL_SURFACE}, {plate}FACES",
                )
            ),
        ]

    def deck_fields(self) -> dict:
        return {
            "ball": self.ball,
            "material": self.material,
            "penalty": self.penalty,
            "element_time_increment": self.element_time_increment,
            "contact_time_increment": self.contact_time_increment,
            "time_increment": self.time_increment,
        }


class _Plates:
    """Square C3D8 slabs numbered after the ball, each given as (name, the z of its bottom, the
    face label of its ball side): S2 for a plate under the ball, S1 for one over it.

    Every plate node is prescribed, so the plates' material never acts. It is a soft one all
    the same: ccx 2.24 checks every solid element's stable increment against Δt and mass-scales
    the ones below it, and steel plates got mass-scaled, which made the run slower."""

    def __init__(self, radius: float, ball: Ball, slabs: list[tuple[str, float, str]]):
        self.radius = radius
        self.next_node, self.next_element = max(ball.nodes) + 1, max(ball.elements) + 1
        self.first_element = self.next_element
        self.lines: list[str] = []
        self.node_sets: dict[str, tuple[int, ...]] = {}
        for name, bottom, ball_side_face in slabs:
            self._slab(name, bottom, ball_side_face)

    @property
    def elements(self) -> tuple[int, ...]:
        return tuple(range(self.first_element, self.next_element))

    def cards(self) -> list[str]:
        return [
            *self.lines,
            "*MATERIAL, NAME=PLATE",
            "*ELASTIC",
            "1.0, 0.3",
            "*DENSITY",
            "1.0e-09",
            "*SOLID SECTION, ELSET=PLATES, MATERIAL=PLATE",
        ]

    def _slab(self, name: str, bottom: float, ball_side_face: str) -> None:
        n, half = PLATE_ELEMENTS, PLATE_HALF_WIDTH * self.radius
        ids = {}
        node_lines = ["*NODE"]
        for i, j, k in ((i, j, k) for k in range(2) for j in range(n + 1) for i in range(n + 1)):
            ids[i, j, k] = self.next_node
            x, y = (half * (2 * q / n - 1) for q in (i, j))
            node_lines.append(
                f"{self.next_node}, {x:{_NUMBER}}, {y:{_NUMBER}}, "
                f"{bottom + k * PLATE_THICKNESS:{_NUMBER}}"
            )
            self.next_node += 1
        element_lines = ["*ELEMENT, TYPE=C3D8, ELSET=PLATES"]
        faces = []
        for i, j in ((i, j) for j in range(n) for i in range(n)):
            corners = [(i, j, 0), (i + 1, j, 0), (i + 1, j + 1, 0), (i, j + 1, 0)]
            corners += [(a, b, 1) for a, b, _ in corners]
            element_lines.append(f"{self.next_element}, " + ", ".join(str(ids[c]) for c in corners))
            faces.append(f"{self.next_element}, {ball_side_face}")
            self.next_element += 1
        self.node_sets[name] = tuple(ids.values())
        self.lines += [
            *node_lines,
            *element_lines,
            f"*NSET, NSET={name}",
            *(", ".join(map(str, list(ids.values())[s : s + 16]))
              for s in range(0, len(ids), 16)),
            f"*SURFACE, NAME={name}FACES",
            *faces,
        ]  # fmt: skip
