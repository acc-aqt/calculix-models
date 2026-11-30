import re
from dataclasses import replace

import pytest

from ball_deck import generate_squeeze_deck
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


def test_contact_limit_takes_the_surface_nodes_masses_lumped_by_diagonal_scaling(coarse_deck):
    # Prototype: diagonal scaling (HRZ) leaves the coarse ball's surface nodes lighter than an
    # even eighth of each element would, 34.53 µs against 37.84 µs, while every level's nodal
    # masses still add up to the ball's 57.7 g.
    assert coarse_deck.contact_time_increment == pytest.approx(34.53e-6, rel=1e-3)
    for level in BALL_MESH_LEVELS:
        masses = generate_squeeze_deck(BALL, level).ball.nodal_masses()
        assert sum(masses.values()) == pytest.approx(57.7e-6, rel=1e-9)


def test_a_stiffer_penalty_gives_a_smaller_critical_time_increment():
    soft = generate_squeeze_deck(replace(BALL, penalty_factor=0.1), BALL_COARSE)
    usual = generate_squeeze_deck(BALL, BALL_COARSE)
    stiff = generate_squeeze_deck(replace(BALL, penalty_factor=1000.0), BALL_COARSE)

    assert stiff.critical_time_increment < usual.critical_time_increment
    # A soft enough penalty leaves the ball's elements in charge.
    assert soft.critical_time_increment == pytest.approx(soft.element_time_increment)
    assert soft.critical_time_increment >= usual.critical_time_increment
    # A contact spring's limit goes with 1/√k, so a 100× stiffer penalty gives a 10× smaller one.
    assert stiff.contact_time_increment == pytest.approx(usual.contact_time_increment / 10)
    assert stiff.critical_time_increment == stiff.contact_time_increment
    for deck in (soft, usual, stiff):
        assert deck.time_increment == pytest.approx(0.5 * deck.critical_time_increment)
