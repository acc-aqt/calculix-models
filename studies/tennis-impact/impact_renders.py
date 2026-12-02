"""cgx batch scripts of the stage-3 bed impact run, run by renders.render like the earlier
stages'.

They read the run's .frd, which holds the displacements of the bed and the ball. It has no sets,
so each script rebuilds the half of the bed and the half of the ball behind the impact plane,
y = the impact crossing's y, and shows them from −y, tilted down a little: the ball's cut face
shows how it is squashed, and the strings behind it how far the bed gives. The strings are
coloured by their z-displacement on a fixed scale, the ball is drawn plain over them, both at
true scale.
"""

from impact_deck import ImpactDeck
from renders import OUT_OF_PLANE, set_commands

IMPACT_TILT = 20
"""Degrees the impact views look down from the side, so the bed's strings spread out."""
IMPACT_ZOOM = 2
"""How far the impact views zoom in from the whole bed, onto the ball."""
DEFLECTION_BOTTOM = -30
"""The bottom of the strings' z-displacement scale in mm, just below the centre crossing's
deepest point (26.6 mm on the medium bed). The top is 0: strings that swing above the bed's
plane show in the top colour."""
CUT_TOLERANCE = 1e-9
"""How far in mm a node may lie in front of the impact plane and still be kept."""
BED_HALF = "BEDHALF"
BALL_HALF = "BALLHALF"


def impact_script(frd_name: str, deck: ImpactDeck, dataset: int) -> str:
    """The run at DISP `dataset`."""
    lines = [
        f"read {frd_name}",
        *impact_view(deck, dataset),
        f"min {DEFLECTION_BOTTOM}",
        "max 0",
        "hcpy png",
        "quit",
    ]
    return "\n".join(lines) + "\n"


def impact_view(deck: ImpactDeck, dataset: int) -> list[str]:
    """The lines of an impact view after the .frd is read and before its image: the sets, the
        view and the coloured dataset. cgx resets the colour scale with every `ds`, so the scale
    comes after."""
    _, plane, _ = deck.bed.nodes[deck.crossing]

    def behind(nodes, coordinates) -> bool:
        return all(coordinates[n][1] >= plane - CUT_TOLERANCE for n in nodes)

    bed = tuple(
        number
        for number, segment in enumerate(deck.bed.segments, start=1)
        if behind(segment, deck.bed.nodes)
    )
    ball = tuple(
        element for element, nodes in deck.ball.elements.items() if behind(nodes, deck.ball.nodes)
    )
    return [
        *set_commands(BED_HALF, bed, "e"),
        *set_commands(BALL_HALF, ball, "e"),
        "rot y",
        f"rot u {IMPACT_TILT}",
        "frame",
        f"zoom {IMPACT_ZOOM}",
        f"ds {dataset} e {OUT_OF_PLANE}",
        "view disp",
        "scal d 1",
        f"plot ev {BED_HALF}",
        f"plus e {BALL_HALF} k",
    ]
