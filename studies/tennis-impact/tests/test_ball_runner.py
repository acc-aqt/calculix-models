import pytest
from broken_variants import over_critical_drop_variant, soft_penalty_drop_variant

from ball_runner import drop_result, run_drop
from benchmark_parameters import BALL, BALL_COARSE
from runner import GuardError, find_ccx, run_ccx

CCX = find_ccx()

needs_ccx = pytest.mark.skipif(
    CCX is None,
    reason="ccx not found: set CCX or run inside the calculix-bench environment",
)


@pytest.fixture(scope="module")
def coarse_drop(tmp_path_factory):
    return run_drop(BALL_COARSE, BALL, tmp_path_factory.mktemp("work"), CCX)


@needs_ccx
def test_coarse_lossless_ball_rebounds_at_close_to_its_drop_speed(coarse_drop):
    # Prototype: 6.77 m/s, a COR of 0.96; what is missing rings on in the ball.
    assert coarse_drop.drop_speed == 7050.0
    assert 0.9 < coarse_drop.cor <= 1.0
    assert coarse_drop.rebound_speed == pytest.approx(coarse_drop.cor * 7050.0)


@needs_ccx
def test_coarse_drop_keeps_its_energy_and_holds_the_ball_out_of_the_plate(coarse_drop):
    # Prototype: about 0.4 % drift, and 0.7 mm into the plate against a 12 mm surface element.
    assert 0 < coarse_drop.energy_drift < 0.01
    assert 0 < coarse_drop.penetration < coarse_drop.penetration_tolerance
    assert coarse_drop.penetration_tolerance == pytest.approx(0.25 * 12.05, rel=1e-3)


@needs_ccx
def test_coarse_drop_reports_its_contact_time_peak_force_and_cost(coarse_drop):
    # Prototype: about 3.5 ms on the plate and a peak of about 480 N, in about 470 increments.
    assert 3e-3 < coarse_drop.contact_time < 4e-3
    assert 400 < coarse_drop.peak_force < 560
    assert coarse_drop.increments == pytest.approx(470, abs=5)
    assert coarse_drop.wall_time > 0


@needs_ccx
def test_time_increment_well_above_the_critical_one_trips_the_energy_drift_guard(tmp_path):
    deck = over_critical_drop_variant(BALL, BALL_COARSE, factor=2.0)
    dat = run_ccx(deck, tmp_path, CCX)

    with pytest.raises(GuardError, match="energy-drift guard"):
        drop_result(BALL_COARSE, BALL, deck, dat, wall_time=0.0)


@needs_ccx
def test_much_too_soft_penalty_trips_the_penetration_guard(tmp_path):
    deck = soft_penalty_drop_variant(BALL, BALL_COARSE, factor=0.01)
    dat = run_ccx(deck, tmp_path, CCX)

    with pytest.raises(GuardError, match="penetration guard"):
        drop_result(BALL_COARSE, BALL, deck, dat, wall_time=0.0)
