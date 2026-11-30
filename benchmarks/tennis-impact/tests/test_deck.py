import math
from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from benchmark_parameters import COARSE, STRING_BED, MeshLevel
from deck import (
    CENTRE_NODE,
    CLAMPED_ENDS,
    CROSSINGS,
    FREE_VIBRATION,
    QUASI_STATIC,
    REST,
    generate_deck,
)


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


def test_time_increment_is_half_the_per_node_critical_increment():
    params, deck = one_crossing_bed()
    # Bays of 165 mm (main) and 124 mm (cross). The only free node is the crossing, carrying
    # μ(165 + 124) on two main and two cross segments, each (EA + T₀)/L_e stiff. All four lead
    # to the clamped frame, so its Gershgorin row sum is just their stiffness.
    mu, k_l = params.mass_per_length, params.axial_stiffness + params.pre_tension
    row_sum = 2 * k_l / 165 + 2 * k_l / 124
    critical = 2 * math.sqrt(mu * (165 + 124) / row_sum)
    assert deck.critical_time_increment == pytest.approx(critical, rel=1e-12)
    assert deck.time_increment == pytest.approx(0.5 * critical, rel=1e-12)
    assert sum(deck.nodal_masses.values()) == pytest.approx(mu * (330 + 248), rel=1e-12)


def test_split_bays_shrink_the_critical_increment():
    params, deck = one_crossing_bed(segments_per_bay=2)
    # Half-bays of 82.5 mm (main) and 62 mm (cross). The crossing carries μ(82.5 + 62) on four
    # segments to free nodes, row sum 2·Σk; it just beats the cross mid-bay nodes, μ·62 on a
    # row sum of 3·k_l/62.
    mu, k_l = params.mass_per_length, params.axial_stiffness + params.pre_tension
    row_sum = 2 * (2 * k_l / 82.5 + 2 * k_l / 62)
    assert deck.critical_time_increment == pytest.approx(2 * math.sqrt(mu * (82.5 + 62) / row_sum))
    assert deck.node_count == 9
    assert len(deck.segments) == 8


def exact_critical_time_increment(deck, params):
    """2/ω_max of the assembled 3D tangent stiffness and lumped mass of the free nodes. A
    segment along unit vector n contributes (EA/L_e)·n⊗n + (T₀/L_e)·(I − n⊗n)."""
    clamped = set(deck.node_sets[CLAMPED_ENDS])
    free = [n for n in deck.nodes if n not in clamped]
    index = {n: i for i, n in enumerate(free)}
    stiffness = np.zeros((3 * len(free), 3 * len(free)))
    for a, b in deck.segments:
        d = np.subtract(deck.nodes[b], deck.nodes[a])
        length = np.linalg.norm(d)
        nn = np.outer(d, d) / length**2
        block = (params.axial_stiffness * nn + params.pre_tension * (np.eye(3) - nn)) / length
        for p, q, sign in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
            if p in index and q in index:
                i, j = 3 * index[p], 3 * index[q]
                stiffness[i : i + 3, j : j + 3] += sign * block
    scale = 1 / np.sqrt(np.repeat([deck.nodal_masses[n] for n in free], 3))
    omega_max = math.sqrt(np.linalg.eigvalsh(scale[:, None] * stiffness * scale[None, :])[-1])
    return 2 / omega_max


@pytest.mark.parametrize("segments_per_bay", [1, 2, 4])
def test_critical_increment_never_exceeds_the_exact_stability_limit(segments_per_bay):
    deck = generate_deck(STRING_BED, MeshLevel("test", segments_per_bay))
    assert deck.critical_time_increment <= exact_critical_time_increment(deck, STRING_BED)


def test_critical_increment_is_within_one_and_a_half_times_the_exact_limit_on_coarse(
    coarse_deck,
):
    exact = exact_critical_time_increment(coarse_deck, STRING_BED)
    # The issue's exact coarse limit: 5.16 µs.
    assert exact == pytest.approx(5.16e-6, rel=2e-3)
    assert coarse_deck.critical_time_increment > exact / 1.5


def test_reference_fundamental_of_one_crossing_is_its_single_spring_mass_frequency():
    params, deck = one_crossing_bed()
    # One free node of mass μ(165 + 124) on out-of-plane stiffness T₀(2/165 + 2/124).
    mu, t0 = params.mass_per_length, params.pre_tension
    omega = math.sqrt(t0 * (2 / 165 + 2 / 124) / (mu * (165 + 124)))
    assert deck.fundamental.frequency == pytest.approx(omega / (2 * math.pi), rel=1e-12)


def test_rest_run_lasts_the_set_number_of_reference_periods():
    params, deck = one_crossing_bed()
    mu, t0 = params.mass_per_length, params.pre_tension
    period = 2 * math.pi / math.sqrt(t0 * (2 / 165 + 2 / 124) / (mu * (165 + 124)))
    assert deck.step_time == pytest.approx(params.rest_periods * period)
    assert deck.initial_velocities == {}


@pytest.fixture(scope="module")
def free_vibration_deck():
    return generate_deck(STRING_BED, COARSE, FREE_VIBRATION)


def test_free_vibration_starts_from_the_reference_mode_with_the_set_peak_amplitude(
    free_vibration_deck,
):
    deck = free_vibration_deck
    shape = deck.fundamental.shape
    peak = max(deck.initial_velocities.values())
    # A mode starting from rest position with velocity ω·A·φ swings out to A·φ.
    omega = 2 * math.pi * deck.fundamental.frequency
    assert peak == pytest.approx(omega * STRING_BED.vibration_amplitude)
    clamped = set(deck.node_sets[CLAMPED_ENDS])
    assert set(deck.initial_velocities) == set(deck.nodes) - clamped
    for n, v in deck.initial_velocities.items():
        assert v == pytest.approx(peak * shape[n], abs=1e-12 * peak)
    assert all(shape[n] > 0 for n in deck.initial_velocities)


def test_free_vibration_runs_ten_periods_with_at_least_20_samples_each(free_vibration_deck):
    deck = free_vibration_deck
    period = 1 / deck.fundamental.frequency
    assert deck.step_time >= 10 * period
    assert deck.output_interval <= period / 20
    assert deck.output_interval >= deck.time_increment


def test_quasi_static_run_ramps_the_centre_load_over_ten_periods_then_holds_it_for_five():
    deck = generate_deck(STRING_BED, COARSE, QUASI_STATIC)
    period = 1 / deck.fundamental.frequency
    assert deck.centre_load == STRING_BED.centre_load > 0
    assert deck.ramp_time == pytest.approx(10 * period)
    assert deck.step_time - deck.ramp_time == pytest.approx(5 * period)
    assert deck.output_interval <= period / 20
    assert deck.initial_velocities == {}


def test_only_the_quasi_static_run_loads_the_bed():
    for run in (REST, FREE_VIBRATION):
        assert generate_deck(STRING_BED, COARSE, run).centre_load == 0.0
