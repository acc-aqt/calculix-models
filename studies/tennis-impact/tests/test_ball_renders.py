import pytest

from ball import generate_ball
from ball_renders import model_script, squashed_script
from benchmark_parameters import BALL, BALL_MESH_LEVELS


def set_members(script: str, name: str, kind: str) -> list[int]:
    return [
        int(n)
        for line in script.splitlines()
        if line.startswith(f"seta {name} {kind} ")
        for n in line.split()[3:]
    ]


@pytest.mark.parametrize("level", BALL_MESH_LEVELS, ids=lambda level: level.name)
def test_model_script_cuts_the_ball_in_half_through_its_pole(level):
    ball = generate_ball(BALL, level)

    script = model_script("squeeze.inp", ball)

    assert script.splitlines()[0] == "read squeeze.inp inp"
    kept = set_members(script, "HALF", "e")
    assert len(kept) == len(ball.elements) // 2
    assert all(ball.nodes[n][1] >= -1e-9 for e in kept for n in ball.elements[e])
    dots = set_members(script, "DOTS", "n")
    assert set(dots) <= set(ball.node_sets["BALLSURF"])
    assert all(ball.nodes[n][1] >= -1e-9 for n in dots)
    assert "hcpy png" in script


def test_model_script_marks_the_plates_contact_faces_and_the_pole_last():
    script = model_script("squeeze.inp", generate_ball(BALL, BALL_MESH_LEVELS[0]))
    lines = script.splitlines()

    assert "plus f FIXEDFACES b" in lines
    assert "plus f PUSHERFACES b" in lines
    plus = [line for line in lines if line.startswith("plus ")]
    assert plus[-2:] == ["plus e POLEEL r", "plus n POLE r 14"]


@pytest.mark.parametrize("level", BALL_MESH_LEVELS, ids=lambda level: level.name)
def test_model_script_colours_the_two_kept_elements_that_meet_at_the_pole(level):
    ball = generate_ball(BALL, level)
    (pole,) = ball.node_sets["POLE"]

    script = model_script("squeeze.inp", ball)

    # cgx hides a node lying on the cut face, so the elements around the pole mark it too.
    marked = set_members(script, "POLEEL", "e")
    assert len(marked) == 2
    assert set(marked) <= set(set_members(script, "HALF", "e"))
    assert all(pole in ball.elements[e] for e in marked)


def test_squashed_script_shows_the_von_mises_stress_of_its_dataset_at_true_scale():
    script = squashed_script("drop.frd", dataset=89, plates=tuple(range(257, 273)), top=0.3)
    lines = script.splitlines()

    assert lines[0] == "read drop.frd"
    assert "ds 89 e 7" in lines
    assert "view disp" in lines
    assert "scal d 1" in lines
    assert ["min 0", "max 0.3"] == [line for line in lines if line.split()[0] in ("min", "max")]
    assert "hcpy png" in lines


def test_squashed_script_hides_the_plates_so_the_contact_patch_shows_from_below():
    script = squashed_script("drop.frd", dataset=89, plates=tuple(range(257, 273)), top=0.3)

    assert set_members(script, "PLATES", "e") == list(range(257, 273))
    assert "zap PLATES" in script.splitlines()
