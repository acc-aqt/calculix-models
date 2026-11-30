import math

import pytest

from reference import fundamental_mode, point_load_deflection

TENSION = 250.0
MASS_PER_LENGTH = 1.5e-9
LENGTH = 300.0


def single_string(segments):
    """A straight string along x from 0 to LENGTH, clamped at both ends, with the deck's lumped
    masses: half of μ·L_e from each segment at each of its end nodes."""
    nodes = {n + 1: (LENGTH * n / segments, 0.0, 0.0) for n in range(segments + 1)}
    pairs = [(n, n + 1) for n in range(1, segments + 1)]
    segment_mass = MASS_PER_LENGTH * LENGTH / segments
    masses = dict.fromkeys(nodes, 0.0)
    for a, b in pairs:
        masses[a] += segment_mass / 2
        masses[b] += segment_mass / 2
    return nodes, pairs, masses, {1, segments + 1}


def test_a_single_string_with_many_segments_vibrates_at_the_string_formula():
    mode = fundamental_mode(*single_string(60), pre_tension=TENSION)

    # f₁ = (1/2L)·√(T/μ); 60 segments lower it by about (π/120)²/6 ≈ 0.01 %.
    expected = math.sqrt(TENSION / MASS_PER_LENGTH) / (2 * LENGTH)
    assert mode.frequency == pytest.approx(expected, rel=5e-4)
    assert mode.frequency < expected


def test_the_fundamental_mode_of_a_single_string_is_a_half_sine_peaking_at_one():
    nodes, *rest = single_string(60)
    mode = fundamental_mode(nodes, *rest, pre_tension=TENSION)

    assert set(mode.shape) == set(nodes)
    for n, (x, _, _) in nodes.items():
        assert mode.shape[n] == pytest.approx(math.sin(math.pi * x / LENGTH), abs=1e-9)


@pytest.mark.parametrize("segments", [2, 10])
def test_a_single_string_under_a_centre_load_deflects_by_the_string_formula(segments):
    nodes, pairs, _, clamped = single_string(segments)
    centre = segments // 2 + 1
    force = 5.0

    deflection = point_load_deflection(nodes, pairs, clamped, TENSION, centre, force)

    # δ = FL/(4T): exact for the discrete string too, since it is straight between the load
    # and the clamped ends. 5 N × 300 mm / (4 × 250 N) = 1.5 mm.
    assert deflection == pytest.approx(1.5, rel=1e-12)
