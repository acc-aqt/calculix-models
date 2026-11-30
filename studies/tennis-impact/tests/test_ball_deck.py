import math
import re
from dataclasses import replace

import pytest

from ball_deck import generate_drop_deck, generate_squeeze_deck
from benchmark_parameters import BALL, BALL_COARSE, BALL_MESH_LEVELS


@pytest.fixture(scope="module")
def coarse_deck():
    return generate_squeeze_deck(BALL, BALL_COARSE)


def test_squeeze_deck_is_c3d8_only_with_node_to_surface_penalty_contact_in_one_explicit_step(
    coarse_deck,
):
    text = coarse_deck.text
    element_types = set(re.findall(r"^\*ELEMENT, TYPE=(\w+)", text, re.MULTILINE))
    assert element_types == {"C3D8"}
    pairs = re.findall(r"^\*CONTACT PAIR, .*$", text, re.MULTILINE)
    assert len(pairs) == 2
    assert all("TYPE=NODE TO SURFACE" in pair for pair in pairs)
    assert "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR" in text
    assert text.count("*STEP") == 1
    assert "*STEP, NLGEOM" in text
    assert "*DYNAMIC, EXPLICIT, DIRECT" in text
    assert "*HYPERELASTIC, NEO HOOKE" in text
    assert "*RIGID BODY" not in text
    assert "*EQUATION" not in text


def test_every_number_in_the_squeeze_deck_fits_in_ccx_s_20_characters(coarse_deck):
    numbers = re.findall(r"[-+.\deE]+", "\n".join(
        line for line in coarse_deck.text.splitlines() if not line.startswith("*")
    ))  # fmt: skip
    assert max(len(n) for n in numbers) <= 20


def test_pushing_plate_closes_by_1_5_times_the_target_over_10_squeeze_periods(coarse_deck):
    # The ball's mass on its Hertz squeeze stiffness at 80 N, 1.5 · 80 N / 6.5 mm:
    # 2π·√(57.7e-6 t / 18.46 N/mm) = 11.11 ms.
    assert coarse_deck.squeeze_period == pytest.approx(11.11e-3, rel=1e-3)
    assert coarse_deck.step_time == pytest.approx(10 * coarse_deck.squeeze_period)
    assert coarse_deck.plate_travel == pytest.approx(9.75)
    assert f"PUSHER, 3, 3, {-9.75:.12e}" in coarse_deck.text


def test_squeeze_deck_writes_the_ball_surface_and_both_plates_to_the_frd(coarse_deck):
    text = coarse_deck.text
    (written,) = re.findall(r"^\*NODE FILE, NSET=(\w+), FREQUENCY=\d+\nU$", text, re.MULTILINE)

    # The pushing plate moves, so the squeeze figure needs its displacement too.
    members = re.search(rf"^\*NSET, NSET={written}\n(.+)$", text, re.MULTILINE).group(1)
    assert {name.strip() for name in members.split(",")} == {"BALLSURF", "FIXED", "PUSHER"}


def test_contact_limit_takes_the_surface_nodes_masses_lumped_by_diagonal_scaling(coarse_deck):
    # Prototype: diagonal scaling (HRZ) leaves the coarse ball's surface nodes lighter than an
    # even eighth of each element would, 34.53 µs against 37.84 µs, while every level's nodal
    # masses still add up to the ball's 57.7 g.
    assert coarse_deck.model.contact_time_increment == pytest.approx(34.53e-6, rel=1e-3)
    for level in BALL_MESH_LEVELS:
        masses = generate_squeeze_deck(BALL, level).model.ball.nodal_masses()
        assert sum(masses.values()) == pytest.approx(57.7e-6, rel=1e-9)


@pytest.fixture(scope="module")
def coarse_drop():
    return generate_drop_deck(BALL, BALL_COARSE)


def deck_nodes(text):
    """Every *NODE line of a deck as {id: (x, y, z)}."""
    nodes, in_nodes = {}, False
    for line in text.splitlines():
        if line.startswith("*"):
            in_nodes = line == "*NODE"
        elif in_nodes:
            nid, *xyz = line.split(",")
            nodes[int(nid)] = tuple(float(c) for c in xyz)
    return nodes


def test_drop_deck_throws_the_ball_at_7_05_m_s_onto_one_fixed_plate_without_gravity(coarse_drop):
    text = coarse_drop.text
    assert set(re.findall(r"^\*ELEMENT, TYPE=(\w+)", text, re.MULTILINE)) == {"C3D8"}
    pairs = re.findall(r"^\*CONTACT PAIR, .*\n(.*)$", text, re.MULTILINE)
    assert pairs == ["BALLFACES, FIXEDFACES"]
    assert "*INITIAL CONDITIONS, TYPE=VELOCITY\nBALLN, 3, -7.050000000000e+03\n" in text
    assert "GRAV" not in text
    assert "*AMPLITUDE" not in text
    assert text.count("*STEP") == 1
    assert "*STEP, NLGEOM" in text
    assert "*DYNAMIC, EXPLICIT, DIRECT" in text
    assert "FIXED, 1, 3" in text


def test_drop_deck_starts_the_ball_1_mm_above_the_plate(coarse_drop):
    nodes = deck_nodes(coarse_drop.text)
    lowest_ball = min(nodes[n][2] for n in coarse_drop.model.ball.nodes)
    plate_top = max(nodes[n][2] for n in coarse_drop.plate_nodes["FIXED"])

    assert lowest_ball - plate_top == pytest.approx(1.0)
    assert coarse_drop.gap == 1.0


def test_drop_run_lasts_the_flight_over_the_gap_and_twice_the_hertz_contact_time(coarse_drop):
    # Hertz for a sphere on a rigid plate, t = 2.868 · (m² / (R · E*² · v))^(1/5) with
    # E* = E / (1 − ν²): 3.875 ms for the calibrated ball at 7.05 m/s.
    assert coarse_drop.hertz_contact_time == pytest.approx(3.875e-3, rel=2e-3)
    flight = 1.0 / 7050.0
    assert coarse_drop.step_time == pytest.approx(flight + 2 * coarse_drop.hertz_contact_time)


def test_drop_deck_prints_what_the_guards_need_about_100_times(coarse_drop):
    text = coarse_drop.text
    frequency = coarse_drop.output_interval / coarse_drop.model.time_increment
    # The frequency is the increments // 100, so between 100 and 200 frames.
    assert 100 <= coarse_drop.step_time / coarse_drop.output_interval < 200
    f = round(frequency)
    assert f"*NODE PRINT, NSET=FIXED, FREQUENCY={f}, TOTALS=ONLY\nRF\n" in text
    assert f"*EL PRINT, ELSET=BALL, FREQUENCY={f}, TOTALS=ONLY\nELSE\n" in text
    assert f"*CONTACT PRINT, FREQUENCY={f}\nCDIS\n" in text
    assert f"*NODE PRINT, NSET=BALLN, FREQUENCY={f}\nV\n" in text


def test_drop_force_job_is_the_drop_deck_printing_only_the_plate_force_at_every_increment(
    coarse_drop,
):
    # ccx 2.24 keeps one output frequency for every print and file card, so printing the plate
    # force at every increment in the drop run itself would print every ball node's velocity at
    # every increment too: about 600 MB of .dat on the fine ball.
    job = coarse_drop.force_job
    setup = coarse_drop.text.split("*NODE PRINT")[0]

    assert job.run == "dropforce"
    assert job.text == setup + "*NODE PRINT, NSET=FIXED, FREQUENCY=1, TOTALS=ONLY\nRF\n*END STEP\n"


def test_drop_deck_writes_the_surface_displacements_to_the_frd_at_every_printed_time(coarse_drop):
    f = round(coarse_drop.output_interval / coarse_drop.model.time_increment)

    # Only the ball's surface, about 4 MB on the fine ball: the figures need the squashed sphere,
    # and every node at every frame would be about 37 MB.
    assert f"*NODE FILE, NSET=BALLSURF, FREQUENCY={f}\nU\n" in coarse_drop.text


@pytest.mark.parametrize("run", ["coarse_deck", "coarse_drop"])
def test_both_decks_write_the_stresses_at_the_ball_surface_with_the_displacements(run, request):
    deck = request.getfixturevalue(run)
    f = round(deck.output_interval / deck.model.time_increment)

    # The figures colour the squashed ball by its von Mises stress. Only the surface shows, so
    # only the surface nodes are written, about 10 MB more on the fine ball's drop run.
    assert f"*EL FILE, NSET=BALLSURF, FREQUENCY={f}\nS\n" in deck.text


def test_plate_elements_are_numbered_after_the_ball(coarse_deck, coarse_drop):
    # Prototype: 256 ball elements, then 16 per plate.
    assert coarse_deck.plate_elements == tuple(range(257, 289))
    assert coarse_drop.plate_elements == tuple(range(257, 273))


def test_drop_deck_shares_the_squeeze_deck_s_ball_and_time_increment(coarse_deck, coarse_drop):
    assert coarse_drop.model.penalty == coarse_deck.model.penalty
    assert coarse_drop.model.time_increment == coarse_deck.model.time_increment
    assert coarse_drop.model.critical_time_increment == coarse_deck.model.critical_time_increment
    assert coarse_drop.increments == math.ceil(
        coarse_drop.step_time / coarse_drop.model.time_increment
    )


def test_a_stiffer_penalty_gives_a_smaller_critical_time_increment():
    soft = generate_squeeze_deck(replace(BALL, penalty_factor=0.1), BALL_COARSE)
    usual = generate_squeeze_deck(BALL, BALL_COARSE)
    stiff = generate_squeeze_deck(replace(BALL, penalty_factor=1000.0), BALL_COARSE)

    assert stiff.model.critical_time_increment < usual.model.critical_time_increment
    # A soft enough penalty leaves the ball's elements in charge.
    assert soft.model.critical_time_increment == pytest.approx(soft.model.element_time_increment)
    assert soft.model.critical_time_increment >= usual.model.critical_time_increment
    # A contact spring's limit goes with 1/√k, so a 100× stiffer penalty gives a 10× smaller one.
    assert stiff.model.contact_time_increment == pytest.approx(
        usual.model.contact_time_increment / 10
    )
    assert stiff.model.critical_time_increment == stiff.model.contact_time_increment
    for deck in (soft, usual, stiff):
        assert deck.model.time_increment == pytest.approx(0.5 * deck.model.critical_time_increment)
