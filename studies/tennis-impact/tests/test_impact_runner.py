import pytest
from broken_variants import over_critical_impact_variant, soft_penalty_impact_variant
from test_cli_stage3 import recording_ccx

from benchmark_parameters import BALL_COARSE, MEDIUM
from impact_deck import generate_impact_deck
from impact_runner import contact_force_history, run_impact, run_impact_deck
from runner import CcxError, GuardError, find_ccx

CCX = find_ccx()

needs_ccx = pytest.mark.skipif(
    CCX is None,
    reason="ccx not found: set CCX or run inside the calculix-bench environment",
)


@needs_ccx
def test_centre_impact_keeps_its_energy_and_holds_the_strings_out_of_the_ball(centre_impact):
    # The probe: a drift of 0.11 %, the deepest string node 0.62 mm into the coarse ball against
    # 0.15 × its 12.05 mm surface element.
    result = centre_impact.result
    assert 0 < result.energy_drift < 0.01
    assert 0 < result.penetration < result.penetration_tolerance
    assert result.penetration_tolerance == pytest.approx(0.15 * 12.05, rel=1e-3)


@needs_ccx
def test_centre_impact_rebounds_with_a_lossless_cor_below_1_and_a_loss_corrected_one_below_it(
    centre_impact,
):
    # The probe: a lossless apparent COR of 0.984. What is missing rings on in the strings and
    # the ball.
    result = centre_impact.result
    assert result.speed == 30000.0
    assert 0.95 < result.cor < 1.0
    assert result.rebound_speed == pytest.approx(result.cor * 30000.0)
    assert 0 < result.loss_corrected_cor < result.cor
    # e_est² = e² − (1 − e_ball²) · U_ball,peak / KE_in, KE_in = ½ · 57.7 g · (30 m/s)².
    assert result.initial_kinetic_energy == pytest.approx(25965.0, rel=1e-6)
    assert result.peak_ball_strain_energy > 0
    assert result.loss_corrected_cor**2 == pytest.approx(
        result.cor**2 - (1 - 0.75**2) * result.peak_ball_strain_energy / 25965.0
    )


@needs_ccx
def test_centre_impact_energy_split_at_lift_off_adds_up_to_the_incoming_kinetic_energy(
    centre_impact,
):
    result = centre_impact.result
    split = result.rebound_energy + result.ball_energy + result.string_energy

    assert split == pytest.approx(result.initial_kinetic_energy, rel=0.01)
    assert result.rebound_energy == pytest.approx(
        result.cor**2 * result.initial_kinetic_energy, rel=1e-3
    )
    assert result.ball_energy > 0
    assert result.string_energy > 0
    assert result.lift_off_time > result.contact_time


@needs_ccx
def test_centre_impact_reports_its_contact_time_peaks_and_cost(centre_impact):
    # The probe: contact for about 3.75 ms, a peak of 1969 N summed over the contact springs,
    # the centre crossing 26.6 mm down. It ran 40 136 increments at 0.2500 µs, from a bound with
    # the contact springs added to the bed's; half the bed's own limit is 0.2521 µs.
    result = centre_impact.result
    assert 3.5e-3 < result.contact_time < 4.0e-3
    assert 1700 < result.peak_force < 2200
    assert 24 < result.peak_bed_deflection < 29
    assert 5 < result.peak_ball_compression < 30
    assert result.increments == 39803
    assert result.wall_time > 0
    assert result.bed_level == MEDIUM
    assert result.ball_level == BALL_COARSE


@needs_ccx
def test_centre_contact_time_is_counted_in_increments_not_printed_times(centre_impact):
    # Prototype: 14 983 increments, 3.777 ms. The run prints every 199th increment, 50 µs
    # apart, and its printed times put the ball on the bed for 3.75 ms; the force job prints the
    # contact at every increment.
    result = centre_impact.result
    increments = result.contact_time / result.time_increment

    assert increments == pytest.approx(round(increments), abs=1e-3)
    assert round(increments) == pytest.approx(14983, abs=2)


@needs_ccx
def test_centre_contact_force_history_rises_to_its_peak_and_falls_back_to_zero(centre_impact):
    deck = generate_impact_deck(MEDIUM, BALL_COARSE)
    dat = centre_impact.work_dir / "medium" / "impact" / "impact.dat"

    history = contact_force_history(deck, dat)

    times, forces = zip(*history, strict=True)
    assert list(times) == sorted(times)
    # The ball meets the bed after 33 µs, before the first printed time at 50 µs.
    assert 0 < forces[0] < 0.05 * max(forces)
    assert forces[-1] == 0.0
    assert max(forces) == centre_impact.result.peak_force
    touching = [t for t, force in history if force > 0]
    # The run prints every output interval; the force job times the contact per increment.
    assert touching[-1] - touching[0] == pytest.approx(
        centre_impact.result.contact_time, abs=2 * deck.output_interval
    )


@needs_ccx
def test_time_increment_well_above_the_critical_one_trips_the_energy_drift_guard(tmp_path):
    deck = over_critical_impact_variant(MEDIUM, BALL_COARSE, factor=2.0)

    with pytest.raises(GuardError, match="energy-drift guard"):
        run_impact_deck(deck, tmp_path, CCX)


@needs_ccx
def test_much_too_soft_penalty_trips_the_penetration_guard(tmp_path):
    deck = soft_penalty_impact_variant(MEDIUM, BALL_COARSE, factor=0.01)

    with pytest.raises(GuardError, match="penetration guard"):
        run_impact_deck(deck, tmp_path, CCX)


def test_an_impact_off_the_centre_crossing_runs_in_a_job_folder_of_its_own(tmp_path):
    ccx, log = recording_ccx(tmp_path)

    with pytest.raises(CcxError):
        run_impact(MEDIUM, BALL_COARSE, tmp_path / "work", ccx, crossing=260)

    assert log.read_text().splitlines() == [str(tmp_path / "work" / "medium" / "impact-260")]
