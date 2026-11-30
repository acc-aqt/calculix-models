"""CalculiX input deck for the stage-2 squeeze run: the ball between two C3D8 plates.

The ball's centre is at the origin. The fixed plate lies under it and touches its pole, every
node fixed; the pushing plate lies over it and touches its top pole, and moves down in z
through an *AMPLITUDE ramp, slowly, over many squeeze periods. Both plates are masters of a
node-to-surface penalty contact with the ball's surface nodes as slaves.
"""

import math
from dataclasses import dataclass

from ball import (
    BALL_SURFACE,
    BALL_SURFACE_NODES,
    Ball,
    Rubber,
    ball_cards,
    contact_time_increment,
    element_time_increment,
    generate_ball,
    penalty_stiffness,
    rubber,
)
from benchmark_parameters import BallMeshLevel, BallParameters

SQUEEZE = "squeeze"
"""The ccx job name of the squeeze run."""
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
.frd holds only the ball's surface nodes: every node of the fine ball at every frame would be
about 150 MB."""

_NUMBER = ".12e"
"""ccx reads at most 20 characters per number and silently cuts a longer one."""


@dataclass(frozen=True)
class SqueezeDeck:
    text: str
    ball: Ball
    material: Rubber
    penalty: float
    """K in N/mm³ of the linear pressure-overclosure contact."""
    plate_nodes: dict[str, tuple[int, ...]]
    """The nodes of FIXED_PLATE and PUSHING_PLATE."""
    element_time_increment: float
    """The ball's elements' limit in s."""
    contact_time_increment: float
    """The contact springs' limit in s."""
    time_increment: float
    """Δt in s, the safety factor times the critical time increment."""
    squeeze_period: float
    """2π·√(m / k) in s, the ball's mass on its Hertz squeeze stiffness k = 1.5·F/d at the
    target: the slowest motion of the squeezed ball."""
    plate_travel: float
    """How far the pushing plate moves down in mm, linearly over the whole step."""
    step_time: float
    output_interval: float
    run: str = SQUEEZE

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


def generate_squeeze_deck(params: BallParameters, level: BallMeshLevel) -> SqueezeDeck:
    ball = generate_ball(params, level)
    material = rubber(params, ball)
    penalty = penalty_stiffness(params, ball, material)
    element_limit = element_time_increment(ball, material)
    contact_limit = contact_time_increment(ball.nodal_masses(), ball.surface_areas(), penalty)
    time_increment = params.safety_factor * min(element_limit, contact_limit)
    stiffness = 1.5 * params.target_force / params.target_deformation
    period = 2 * math.pi * math.sqrt(params.mass / stiffness)
    step_time = params.squeeze_periods * period
    travel = params.squeeze_depth * params.target_deformation
    increments = math.ceil(step_time / time_increment)
    frequency = max(1, increments // OUTPUT_FRAMES)
    plates = _Plates(params.radius, first_node=max(ball.nodes) + 1,
                     first_element=max(ball.elements) + 1)  # fmt: skip
    lines = [
        "*HEADING",
        "Tennis impact stage 2, ball squeeze run",
        *ball_cards(ball, material, _NUMBER),
        *plates.cards(),
        "*SURFACE INTERACTION, NAME=BALLCONTACT",
        "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR",
        f"{penalty:{_NUMBER}}, {CONTACT_TENSION:{_NUMBER}}",
        *(
            line
            for plate in (FIXED_PLATE, PUSHING_PLATE)
            for line in (
                "*CONTACT PAIR, INTERACTION=BALLCONTACT, TYPE=NODE TO SURFACE",
                f"{BALL_SURFACE}, {plate}FACES",
            )
        ),
        "*BOUNDARY",
        f"{FIXED_PLATE}, 1, 3",
        f"{PUSHING_PLATE}, 1, 2",
        f"*AMPLITUDE, NAME={RAMP}",
        f"0.0, 0.0, {step_time:{_NUMBER}}, 1.0",
        f"*STEP, NLGEOM, INC={increments + 100}",
        "*DYNAMIC, EXPLICIT, DIRECT",
        f"{time_increment:{_NUMBER}}, {step_time:{_NUMBER}}",
        f"*BOUNDARY, AMPLITUDE={RAMP}",
        f"{PUSHING_PLATE}, 3, 3, {-travel:{_NUMBER}}",
        f"*NODE FILE, NSET={BALL_SURFACE_NODES}, FREQUENCY={frequency}",
        "U",
        f"*NODE PRINT, NSET={FIXED_PLATE}, FREQUENCY={frequency}",
        "RF",
        f"*NODE PRINT, NSET={PUSHING_PLATE}, FREQUENCY={frequency}",
        "U",
        *(f"*NODE PRINT, NSET={name}, FREQUENCY={frequency}\nU" for name in ("POLE", "TOPPOLE")),
        "*END STEP",
    ]
    return SqueezeDeck(
        text="\n".join(lines) + "\n",
        ball=ball,
        material=material,
        penalty=penalty,
        plate_nodes=plates.node_sets,
        element_time_increment=element_limit,
        contact_time_increment=contact_limit,
        time_increment=time_increment,
        squeeze_period=period,
        plate_travel=travel,
        step_time=step_time,
        output_interval=frequency * time_increment,
    )


class _Plates:
    """Two square C3D8 slabs, one under the ball touching z = −R and one over it touching z = R.

    Every plate node is prescribed, so the plates' material never acts. It is a soft one all
    the same: ccx 2.24 checks every solid element's stable increment against Δt and mass-scales
    the ones below it, and steel plates got mass-scaled, which made the run slower."""

    def __init__(self, radius: float, first_node: int, first_element: int):
        self.radius = radius
        self.next_node, self.next_element = first_node, first_element
        self.lines: list[str] = []
        self.node_sets: dict[str, tuple[int, ...]] = {}
        self._slab(FIXED_PLATE, -radius - PLATE_THICKNESS, ball_side_face="S2")
        self._slab(PUSHING_PLATE, radius, ball_side_face="S1")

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
