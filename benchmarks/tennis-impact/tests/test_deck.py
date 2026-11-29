import math
from collections import Counter
from dataclasses import replace

import pytest

from benchmark_parameters import COARSE, STRING_BED, MeshLevel
from deck import CENTRE_NODE, CLAMPED_ENDS, CROSSINGS, generate_deck


@pytest.fixture(scope="module")
def coarse_deck():
    return generate_deck(STRING_BED, COARSE)


def strings_along(deck, axis):
    """The strings whose nodes all share one coordinate across `axis` (0 for x, 1 for y)."""
    across = 1 - axis
    return [s for s in deck.strings if len({deck.nodes[n][across] for n in s}) == 1]


def test_string_bed_has_16_main_strings_along_x_and_19_cross_strings_along_y(coarse_deck):
    assert len(coarse_deck.strings) == 35
    assert len(strings_along(coarse_deck, 0)) == 16
    assert len(strings_along(coarse_deck, 1)) == 19


def test_every_string_is_clamped_at_both_ends_on_the_head_ellipse(coarse_deck):
    clamped = coarse_deck.node_sets[CLAMPED_ENDS]
    assert len(set(clamped)) == 2 * 35
    a, b = STRING_BED.head.semi_axis_x, STRING_BED.head.semi_axis_y
    for n in clamped:
        x, y, _ = coarse_deck.nodes[n]
        assert (x / a) ** 2 + (y / b) ** 2 == pytest.approx(1.0)


def test_centre_node_is_a_crossing_nearest_the_head_centre(coarse_deck):
    (centre,) = coarse_deck.node_sets[CENTRE_NODE]
    crossings = coarse_deck.node_sets[CROSSINGS]
    assert centre in crossings
    distance = {n: math.hypot(*coarse_deck.nodes[n][:2]) for n in crossings}
    assert distance[centre] == pytest.approx(min(distance.values()))
    # 19 cross strings put one at x = 0; 16 main strings put the nearest at y = ±124/17.
    assert coarse_deck.nodes[centre][0] == 0.0
    assert abs(coarse_deck.nodes[centre][1]) == pytest.approx(124 / 17)


def test_crossings_are_the_nodes_shared_by_a_main_and_a_cross_string(coarse_deck):
    on_strings = Counter(n for string in coarse_deck.strings for n in string)
    shared = {n for n, count in on_strings.items() if count == 2}
    assert shared == set(coarse_deck.node_sets[CROSSINGS])
    assert len(shared) > 16 * 15


def test_total_lumped_mass_equals_the_string_mass(coarse_deck):
    string_length = sum(
        math.dist(coarse_deck.nodes[s[0]], coarse_deck.nodes[s[-1]]) for s in coarse_deck.strings
    )
    total = sum(coarse_deck.nodal_masses.values())
    assert total == pytest.approx(STRING_BED.mass_per_length * string_length, rel=1e-9)
    # μ = ρ·π·d²/4 = 1.14e-9 t/mm³ × 1.3273 mm² = 1.5132e-9 t/mm.
    assert STRING_BED.mass_per_length == pytest.approx(1.5132e-9, rel=1e-4)


def one_crossing_bed(segments_per_bay=1):
    """One main string along y = 0 and one cross string along x = 0, crossing at the origin."""
    params = replace(STRING_BED, strings=replace(STRING_BED.strings, main_count=1, cross_count=1))
    return params, generate_deck(params, MeshLevel("test", segments_per_bay))


def test_time_increment_is_half_the_critical_increment_of_the_stiffest_lightest_pair():
    params, deck = one_crossing_bed()
    # Bays of 165 mm (main) and 124 mm (cross). The only free node is the crossing, carrying
    # μ(165 + 124); the stiffest spring is a cross bay, k = EA/124.
    mu, ea = params.mass_per_length, params.axial_stiffness
    critical = math.sqrt(mu * (165 + 124) * 124 / ea)
    assert deck.critical_time_increment == pytest.approx(critical, rel=1e-12)
    assert deck.time_increment == pytest.approx(0.5 * critical, rel=1e-12)
    assert sum(deck.nodal_masses.values()) == pytest.approx(mu * (330 + 248), rel=1e-12)


def test_split_bays_shrink_the_critical_increment():
    params, deck = one_crossing_bed(segments_per_bay=2)
    # Cross half-bays of 62 mm; the node between the frame and the crossing carries μ·62.
    mu, ea = params.mass_per_length, params.axial_stiffness
    assert deck.critical_time_increment == pytest.approx(math.sqrt(mu * 62 * 62 / ea))
    assert deck.node_count == 9
    assert len(deck.segments) == 8


def test_rest_run_lasts_the_set_number_of_single_string_periods_of_the_longest_main_string():
    params, deck = one_crossing_bed()
    # The main string along y = 0 is 330 mm, so f₁ = √(T₀/μ) / 660 mm.
    period = 660 / math.sqrt(params.pre_tension / params.mass_per_length)
    assert deck.step_time == pytest.approx(params.rest_periods * period)
