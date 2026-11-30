import pytest
from broken_variants import offset_tension_variant, over_critical_variant

from benchmark_parameters import COARSE, STRING_BED
from deck import generate_deck
from runner import (
    GuardError,
    find_ccx,
    fine_reference_frequency,
    free_vibration_result,
    rest_run_result,
    run_ccx,
    run_free_vibration,
    run_quasi_static,
    run_rest,
)

CCX = find_ccx()

needs_ccx = pytest.mark.skipif(
    CCX is None,
    reason="ccx not found: set CCX or run inside the calculix-bench environment",
)


@pytest.fixture(scope="module")
def coarse(tmp_path_factory):
    return run_rest(COARSE, STRING_BED, tmp_path_factory.mktemp("work"), CCX)


@needs_ccx
def test_coarse_rest_run_holds_every_clamped_end_at_the_pre_tension(coarse):
    assert len(coarse.clamped_end_tensions) == 70
    for history in coarse.clamped_end_tensions.values():
        assert len(history) > 20
        assert history == pytest.approx([250.0] * len(history), rel=1e-5)
    assert coarse.tension_deviation < 1e-5


@needs_ccx
def test_coarse_rest_run_record_carries_the_deck_counts_and_time_increments(coarse):
    deck = generate_deck(STRING_BED, COARSE)
    assert (coarse.node_count, coarse.element_count) == (deck.node_count, deck.element_count)
    assert coarse.time_increment == deck.time_increment
    assert coarse.critical_time_increment == deck.critical_time_increment


@needs_ccx
def test_spring_curve_offset_from_the_pre_tension_trips_the_tension_guard(tmp_path):
    # 2.5 N is 1 % of T₀, twice the guard's tolerance.
    deck = offset_tension_variant(generate_deck(STRING_BED, COARSE), shift=2.5)
    dat = run_ccx(deck, tmp_path, CCX)

    with pytest.raises(GuardError, match="tension guard"):
        rest_run_result(COARSE, STRING_BED, deck, dat)


@pytest.fixture(scope="module")
def coarse_free_vibration(tmp_path_factory):
    return run_free_vibration(COARSE, STRING_BED, tmp_path_factory.mktemp("work"), CCX)


@needs_ccx
def test_coarse_fundamental_frequency_is_within_1_percent_of_the_same_discretisation_reference(
    coarse_free_vibration,
):
    result = coarse_free_vibration
    # Prototype: the coarse tension-net reference's fundamental is 776.13 Hz.
    assert result.reference_frequency == pytest.approx(776.13, abs=0.01)
    assert result.measured_frequency == pytest.approx(result.reference_frequency, rel=1e-2)
    assert abs(result.frequency_error) < 1.0


@needs_ccx
def test_coarse_free_vibration_keeps_its_energy(coarse_free_vibration):
    # Prototype: about 2·10⁻⁵ of the initial energy, far inside the 1 % guard.
    assert 0 < coarse_free_vibration.energy_drift < 1e-3


@needs_ccx
def test_time_increment_above_the_critical_one_trips_the_energy_drift_guard(tmp_path):
    deck = over_critical_variant(STRING_BED, COARSE, factor=1.6)
    dat = run_ccx(deck, tmp_path, CCX)

    with pytest.raises(GuardError, match="energy-drift guard"):
        free_vibration_result(COARSE, STRING_BED, deck, dat)


@pytest.fixture(scope="module")
def coarse_quasi_static(tmp_path_factory):
    return run_quasi_static(COARSE, STRING_BED, tmp_path_factory.mktemp("work"), CCX)


@needs_ccx
def test_coarse_centre_stiffness_is_within_2_percent_of_the_same_discretisation_reference(
    coarse_quasi_static,
):
    result = coarse_quasi_static
    # Prototype: the coarse tension-net reference stiffness is 26.54 N/mm, so the 2.5 N load
    # deflects the centre by about 0.094 mm.
    assert result.reference_stiffness == pytest.approx(26.54, abs=0.01)
    assert result.measured_stiffness == pytest.approx(result.reference_stiffness, rel=2e-2)
    assert abs(result.stiffness_error) < 2.0
    assert result.mean_deflection == pytest.approx(2.5 / 26.54, rel=2e-2)
    assert result.hold_samples >= 5 * 20


def test_fine_reference_frequency_is_the_tension_net_fundamental_at_8_segments_per_bay():
    # Prototype: 776.13 Hz on coarse, 776.86 Hz on medium, 777.04 Hz on fine and 777.08 Hz at
    # 8 segments per bay.
    assert fine_reference_frequency(STRING_BED) == pytest.approx(777.08, abs=0.01)


@needs_ccx
def test_every_level_passes_the_guards_and_matches_its_same_discretisation_reference(all_levels):
    assert [r.rest.mesh_level.segments_per_bay for r in all_levels.results] == [1, 2, 4]
    for result in all_levels.results:
        assert result.rest.tension_deviation < 1e-3
        assert result.free_vibration.energy_drift < 1e-2
        assert abs(result.quasi_static.stiffness_error) < 2.0
        assert abs(result.free_vibration.frequency_error) < 1.0


@needs_ccx
def test_frequency_converges_towards_the_fine_reference_over_coarse_medium_and_fine(all_levels):
    fine_reference = fine_reference_frequency(STRING_BED)
    gaps = [abs(r.free_vibration.measured_frequency - fine_reference) for r in all_levels.results]

    assert gaps[0] > gaps[1] > gaps[2]
    # Prototype: coarse, medium and fine sit about 0.95, 0.23 and 0.05 Hz below it.
    assert gaps == pytest.approx([0.95, 0.23, 0.05], abs=0.02)
