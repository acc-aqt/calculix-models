import pytest
from broken_variants import over_critical_drop_variant, soft_penalty_drop_variant

from ball_deck import generate_drop_deck
from ball_runner import drop_result, run_drop, solve_drop
from benchmark_parameters import BALL, BALL_COARSE
from runner import GuardError, find_ccx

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
    # Prototype: about 0.4 % drift, and 0.65 mm into the plate against a 12 mm surface element,
    # 5.4 % of it.
    assert 0 < coarse_drop.energy_drift < 0.01
    assert 0 < coarse_drop.penetration < coarse_drop.penetration_tolerance
    assert coarse_drop.penetration_tolerance == pytest.approx(0.15 * 12.05, rel=1e-3)


@needs_ccx
def test_coarse_drop_reports_its_contact_time_peak_force_and_cost(coarse_drop):
    # Prototype: 3.49 ms on the plate and a peak of 479 N, in 470 increments.
    assert 3e-3 < coarse_drop.contact_time < 4e-3
    assert 400 < coarse_drop.peak_force < 560
    assert coarse_drop.increments == 470
    assert coarse_drop.wall_time > 0


@needs_ccx
def test_coarse_contact_time_is_counted_in_increments_not_printed_times(coarse_drop):
    # Prototype: 208 increments, 3.49 ms. The drop run prints every 4th increment on coarse, and
    # its printed times put the ball on the plate for 204 increments only.
    deck = generate_drop_deck(BALL, BALL_COARSE)
    increments = coarse_drop.contact_time / deck.model.time_increment

    assert increments == pytest.approx(round(increments), abs=1e-3)
    assert round(increments) == pytest.approx(208, abs=2)


@needs_ccx
def test_time_increment_well_above_the_critical_one_trips_the_energy_drift_guard(tmp_path):
    deck = over_critical_drop_variant(BALL, BALL_COARSE, factor=2.0)
    dat, force_dat = solve_drop(deck, tmp_path, CCX)

    with pytest.raises(GuardError, match="energy-drift guard"):
        drop_result(BALL_COARSE, BALL, deck, dat, force_dat, wall_time=0.0)


@needs_ccx
@pytest.mark.parametrize("factor", [0.1, 0.01])
def test_much_too_soft_penalty_trips_the_penetration_guard(tmp_path, factor):
    # Prototype: a 10× too soft penalty lets the ball 32 % of h into the plate, a 100× one 116 %.
    deck = soft_penalty_drop_variant(BALL, BALL_COARSE, factor=factor)
    dat, force_dat = solve_drop(deck, tmp_path, CCX)

    with pytest.raises(GuardError, match="penetration guard"):
        drop_result(BALL_COARSE, BALL, deck, dat, force_dat, wall_time=0.0)
