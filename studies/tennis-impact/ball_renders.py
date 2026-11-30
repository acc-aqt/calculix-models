"""cgx batch scripts of the stage-2 ball, run by renders.render like stage 1's.

The model view reads the squeeze run's .inp, which carries the node sets and the contact
surfaces, and shows the ball cut in half through its pole, between the two plates. The result
views read a run's .frd, which holds the displacements of the ball's surface (and in the
squeeze run of the plates), and show the ball squashed at true scale, seen from the side.
"""

from ball import BALL_SURFACE_NODES, POLE, Ball
from ball_deck import FIXED_PLATE, PUSHING_PLATE
from renders import set_commands

VERTICAL = 3
"""cgx entity number of the z component of a DISP dataset."""
CUT_TOLERANCE = 1e-9
"""How far in mm a node may lie in front of the cut plane y = 0 and still be kept."""


def model_script(inp_name: str, ball: Ball) -> str:
    """The half of the ball behind the plane y = 0, seen from −y, its mesh drawn, between the
    plates: their contact faces in blue, the ball's surface nodes, its contact slaves, as black
    dots, and the pole, where it touches the fixed plate, in red with the two elements that meet
    there. cgx hides a node lying on the cut face, so the elements mark the pole too."""
    half = tuple(
        element
        for element, nodes in ball.elements.items()
        if all(ball.nodes[n][1] >= -CUT_TOLERANCE for n in nodes)
    )
    (pole,) = ball.node_sets[POLE]
    at_pole = tuple(element for element in half if pole in ball.elements[element])
    dots = tuple(
        n
        for n in ball.node_sets[BALL_SURFACE_NODES]
        if ball.nodes[n][1] >= -CUT_TOLERANCE and n != pole
    )
    lines = [
        f"read {inp_name} inp",
        *set_commands("HALF", half, "e"),
        *set_commands("POLEEL", at_pole, "e"),
        *set_commands("DOTS", dots),
        "rot y",
        "rot r 30",
        "rot u 10",
        "frame",
        "plot e HALF",
        "plus e PLATES",
        f"plus f {FIXED_PLATE}FACES b",
        f"plus f {PUSHING_PLATE}FACES b",
        "view elem",
        "plus n DOTS k 4",
        "plus e POLEEL r",
        f"plus n {POLE} r 14",
        "hcpy png",
        "quit",
    ]
    return "\n".join(lines) + "\n"


def squashed_script(frd_name: str, dataset: int) -> str:
    """The ball deformed by `dataset` at true scale, seen from the side, coloured by its
    vertical displacement u_z."""
    lines = [
        f"read {frd_name}",
        "rot y",
        "frame",
        f"ds {dataset} e {VERTICAL}",
        "view disp",
        "scal d 1",
        "frame",
        "hcpy png",
        "quit",
    ]
    return "\n".join(lines) + "\n"
