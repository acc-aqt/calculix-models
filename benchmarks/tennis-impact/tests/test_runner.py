import pytest
from broken_variants import offset_tension_variant

from benchmark_parameters import COARSE, STRING_BED
from deck import generate_deck
from runner import GuardError, find_ccx, rest_run_result, run_ccx, run_rest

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
    dat = run_ccx(deck.text, tmp_path, CCX)

    with pytest.raises(GuardError, match="tension guard"):
        rest_run_result(COARSE, STRING_BED, deck, dat)
