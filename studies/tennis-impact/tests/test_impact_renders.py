import pytest
from test_ball_renders import set_members

from benchmark_parameters import BALL_COARSE, MEDIUM
from impact_deck import generate_impact_deck
from impact_renders import impact_script


@pytest.fixture(scope="module")
def deck():
    return generate_impact_deck(MEDIUM, BALL_COARSE)


def test_impact_script_reads_the_frd_and_shows_the_bed_deflection_of_its_dataset_at_true_scale(
    deck,
):
    lines = impact_script("impact.frd", deck, dataset=38).splitlines()

    assert lines[0] == "read impact.frd"
    assert "ds 38 e 3" in lines
    assert "view disp" in lines
    assert "scal d 1" in lines
    assert ["min -30", "max 0"] == [line for line in lines if line.split()[0] in ("min", "max")]
    assert lines[-2:] == ["hcpy png", "quit"]


def test_impact_script_keeps_the_half_of_the_bed_and_the_ball_behind_the_impact_crossing(deck):
    _, crossing_y, _ = deck.bed.nodes[deck.crossing]

    script = impact_script("impact.frd", deck, dataset=38)

    ball = set_members(script, "BALLHALF", "e")
    assert len(ball) == len(deck.ball.elements) // 2
    elements = deck.ball.elements
    assert all(deck.ball.nodes[n][1] >= crossing_y - 1e-9 for e in ball for n in elements[e])
    bed = set_members(script, "BEDHALF", "e")
    segments = [deck.bed.segments[e - 1] for e in bed]
    assert all(deck.bed.nodes[n][1] >= crossing_y - 1e-9 for segment in segments for n in segment)
    assert 0 < len(bed) < len(deck.bed.segments)


def test_impact_script_colours_the_strings_and_draws_the_ball_plain_over_them(deck):
    lines = impact_script("impact.frd", deck, dataset=38).splitlines()

    drawn = [line for line in lines if line.startswith(("plot ", "plus "))]
    assert drawn == ["plot ev BEDHALF", "plus e BALLHALF k"]
